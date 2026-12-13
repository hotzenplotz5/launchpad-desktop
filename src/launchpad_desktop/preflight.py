"""Advisory, bounded static checks of an already observed recipe target.

GitHub PinnedTree remains the file evidence owner. This is not dpkg-buildpackage,
recipe assembly, an APT resolver or permission to write.
"""
from dataclasses import dataclass, replace
from time import monotonic
import re
from urllib.parse import quote

from .launchpad import Cancelled
from .build_management import compare_debian_versions
from .project_assistant import packaging_identity
from .packaging_draft import PinnedTree, _path_ok
from .git_discovery import _repo_path


@dataclass(frozen=True)
class PreflightReport:
    target: object
    checks: tuple[tuple[str, str, str], ...]
    source: str = ""
    version: str = ""
    binaries: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()
    control_verified: bool = False
    provides: tuple[tuple[str, str, str], ...] = ()
    relationship_fields: tuple[tuple[str, str], ...] = ()


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _reason(exc):
    status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
    if str(status).isdigit():
        headers = getattr(exc, "headers", None)
        remaining = headers.get("X-RateLimit-Remaining") if headers is not None else None
        suffix = (" · API rate limit reached" if str(status) == "429" or
                  (str(status) == "403" and remaining == "0") else "")
        return "HTTP " + str(status) + suffix
    return type(exc).__name__


def control_paragraphs(text):
    """Conservative deb822 field reader, preserving alternatives and qualifiers."""
    paragraphs, current, previous = [], {}, ""
    for line in text.splitlines():
        if not line.strip():
            if current:
                paragraphs.append(current)
                current = {}
            previous = ""
        elif line.startswith("#"):
            continue
        elif line[0].isspace():
            if not previous:
                raise ValueError("Continuation without field")
            current[previous] += " " + line.strip()
        else:
            field, sep, value = line.partition(":")
            key = field.casefold()
            if not sep or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", key) or key in current:
                raise ValueError("Invalid or duplicate control field")
            current[key] = value.strip()
            previous = key
    if current:
        paragraphs.append(current)
    return tuple(paragraphs)


_BUILD_FIELDS = ("build-depends", "build-depends-arch", "build-depends-indep",
                 "build-conflicts", "build-conflicts-arch", "build-conflicts-indep")


def _relationship_fields(stanza):
    return tuple((field, stanza[field]) for field in _BUILD_FIELDS if stanza.get(field))


def _relationship_terms(report):
    """Deduplicate reads, not field scope or positive/negative semantics."""
    fields = report.relationship_fields or tuple(("build-depends", value) for value in report.dependencies)
    grouped = {}
    for field, value in fields:
        conflict = field.startswith("build-conflicts")
        for raw in value.split(","):
            term = raw.strip()
            if term:
                grouped.setdefault((conflict, term), []).append(field)
    return tuple((conflict, term, tuple(dict.fromkeys(names)))
                 for (conflict, term), names in grouped.items())


def control_metadata(text):
    paragraphs = control_paragraphs(text)
    if not paragraphs or not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", paragraphs[0].get("source", "")):
        raise ValueError("Source stanza missing")
    if any("source" in p for p in paragraphs[1:]):
        raise ValueError("Multiple source stanzas")
    binaries = tuple(p.get("package", "") for p in paragraphs[1:])
    if not binaries or len(set(binaries)) != len(binaries) or any(
            not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", p) for p in binaries):
        raise ValueError("Binary package stanzas missing or ambiguous")
    dependencies = tuple(paragraphs[0][field] for field in
                         ("build-depends", "build-depends-arch", "build-depends-indep")
                         if paragraphs[0].get(field))
    return paragraphs[0]["source"], binaries, dependencies


def _provides_field(value):
    entries = []
    for raw in value.split(","):
        match = re.fullmatch(r"([a-z0-9][a-z0-9+.-]+)(?:\s*\(=\s*([^()\s]+)\))?", raw.strip())
        if match:
            name, version = match.groups()
            entries.append((name, version or ""))
    return tuple(dict.fromkeys(entries))


def control_provides(text):
    """Literal declarations only, never evidence of published virtual packages."""
    return tuple(dict.fromkeys((stanza["package"], name, version)
                              for stanza in control_paragraphs(text)[1:]
                              for name, version in _provides_field(stanza.get("provides", ""))))


def target_candidates(rows):
    return tuple(dict.fromkeys(row[5] for row in rows if row[5] and row[5].github_sha
                               and row[5].recipe_check != "stale"))


def _composition(body):
    """Bounded flat non-overlapping component declarations, not recipe execution."""
    if not body or len(body[0].split()) not in (1, 2) or len(body) > 4:
        return None
    components, names, destinations = [], set(), set()
    for line in body[1:]:
        fields = line.split()
        if line != line.lstrip():
            return None
        if len(fields) == 5 and fields[0] == "nest":
            _, name, url, dest, ref = fields
            source = ""
        elif len(fields) == 6 and fields[0] == "nest-part":
            _, name, url, source, dest, ref = fields
            if (not re.fullmatch(r"[A-Za-z0-9._+/-]{1,240}", source)
                    or len(source.split("/")) > 4
                    or any(x.casefold() in ("", ".", "..", ".git", ".github", ".pc") for x in source.split("/"))):
                return None
        else:
            return None
        if (not re.fullmatch(r"[A-Za-z0-9._-]+", name)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", dest)
                or name.casefold() in names or dest.casefold() in destinations
                or (dest.casefold() == "debian" and (dest != "debian" or source != "debian"))):
            return None
        names.add(name.casefold())
        destinations.add(dest.casefold())
        components.append((name, url, source, dest, ref))
    return tuple(components)


def _component_directory(pinned, root, source):
    for part in source.split("/") if source else ():
        keys = [key for key in root if key.casefold() == part.casefold()]
        if keys != [part]:
            return False
        entry = root[part]
        if entry.get("type") != "tree" or entry.get("mode") != "040000":
            return False
        root = pinned._tree(entry["sha"])
    return True


def inspect_target(target, cancelled, *, getter=None, session_factory=None):
    """Inspect pinned trees for a bounded, disjoint static recipe composition."""
    from .package_refresh import _package_github_get, _resolve_recipe_component, recipe_branch
    from .launchpad import public_session, _api_link
    getter = getter or _package_github_get
    checks = []
    def add(state, subject, detail):
        checks.append((state, subject, detail))
    def report(**kwargs):
        return PreflightReport(target, tuple(checks), **kwargs)
    _check(cancelled)
    body = [line.rstrip() for line in target.text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    if (target.recipe_check == "stale" or not target.branch or
            not re.fullmatch(r"[a-f0-9]{40}", target.github_sha or "")):
        add("unknown", "Recipe / GitHub", "No current verified branch snapshot.")
        return report()
    composed = _composition(body)
    if composed is None:
        add("unknown", "Recipe composition", "Unsupported composition; assembled source has not been verified.")
        return report()
    if composed and target.recipe_check != "base_target_confirmed":
        add("unknown", "Recipe composition", "Base and target identity not confirmed.")
        return report()
    add("observed", "Recipe snapshot", target.recipe + " | " + target.branch + " @ " + target.github_sha)
    add("observed" if target.recipe_check == "base_target_confirmed" else "unknown",
        "Target snapshot", target.archive + " | " + target.series + " | " + target.recipe_check)
    add("observed" if target.imported_sha == target.github_sha else "warning",
        "Import snapshot", target.imported_sha or "Import commit unverified")
    try:
        base = _repo_path(target.github)
        metadata, _ = getter(base, cancelled)
        if str(metadata.get("full_name", "")).casefold() != target.github.casefold():
            raise ValueError("Repository identity")
        ref, _ = getter(base + "/branches/" + quote(target.branch, safe=""), cancelled)
        if ref.get("name") != target.branch or (ref.get("commit") or {}).get("sha") != target.github_sha:
            add("unknown", "GitHub HEAD", "Branch moved or could not be confirmed; refresh project first.")
            return report()
        pinned = PinnedTree(base, target.github_sha, cancelled, getter)
        add("observed", "GitHub HEAD", target.github_sha)
        root = pinned._tree(pinned.root)
        if composed:
            collisions = {name.casefold() for name in root}.intersection(
                dest.casefold() for _, _, _, dest, _ in composed)
            if collisions:
                add("warning", "Recipe composition", "Base checkout already contains destination: " + ", ".join(sorted(collisions)))
                return report()
            try:
                _check(cancelled)
                lp = (session_factory or public_session)()
                recipe = lp.load(_api_link(target.recipe))
                base_repo = lp.load(_api_link(target.repository))
                series = tuple(str(getattr(s, "self_link", s)) for s in recipe.distroseries)
                if (recipe.self_link != target.recipe or base_repo.self_link != target.repository
                        or recipe.base_git_repository_link != target.repository
                        or recipe.recipe_text != target.text or recipe.daily_build_archive_link != target.archive
                        or target.series not in series or base_repo.code_import_link != target.import_link
                        or recipe_branch(recipe.recipe_text, base_repo) != target.branch):
                    add("unknown", "Recipe composition", "Recipe, base or target changed; refresh project first.")
                    return report()
                resolved, snapshots = {}, {}
                for name, url, source, dest, explicit_ref in composed:
                    _check(cancelled)
                    key = (url, explicit_ref)
                    if key not in resolved:
                        resolved[key] = _resolve_recipe_component(lp, url, explicit_ref, cancelled)
                    component, github, branch = resolved[key]
                    if key not in snapshots:
                        component_base = _repo_path(github)
                        component_meta, _ = getter(component_base, cancelled)
                        component_ref, _ = getter(component_base + "/branches/" + quote(branch, safe=""), cancelled)
                        component_head = (component_ref.get("commit") or {}).get("sha") or ""
                        if (str(component_meta.get("full_name", "")).casefold() != github.casefold()
                                or component_ref.get("name") != branch or not re.fullmatch(r"[a-f0-9]{40}", component_head)):
                            add("unknown", "Component HEAD", "Component repository or branch not confirmed.")
                            return report()
                        _check(cancelled)
                        imported = getattr(component.getRefByPath(path="refs/heads/" + branch), "commit_sha1", "") or ""
                        tree = PinnedTree(component_base, component_head, cancelled, getter)
                        snapshots[key] = (component_head, imported, tree, tree._tree(tree.root))
                    component_head, imported, tree, component_root = snapshots[key]
                    label = "Packaging" if dest == "debian" else "Component"
                    add("observed", label + " HEAD", name + " · " + github + " · " + branch + " @ " + component_head + " → " + dest)
                    add("observed" if imported == component_head else "warning",
                        label + " import", imported or "Component import ref unverified.")
                    if not _component_directory(tree, component_root, source):
                        add("unknown", "Recipe composition", "Component source directory not verified: " + name)
                        return report()
                    if dest == "debian":
                        pinned, root = tree, component_root
                add("observed", "Recipe composition", "Disjoint pinned component trees: " + ", ".join(dest for _, _, _, dest, _ in composed))
                add("unknown", "Assembled source", "Recipe execution, generated files and resulting version not tested.")
            except Cancelled:
                raise
            except Exception as exc:
                add("unknown", "Packaging component read", _reason(exc))
                return report()
        debian = root.get("debian")
        if not debian:
            add("warning", "debian/", "Directory absent in this pinned checkout.")
            return report()
        if debian.get("type") != "tree" or debian.get("mode") != "040000":
            add("unknown", "debian/", "Not a regular directory.")
            return report()
        entries = pinned._tree(debian["sha"])
    except Cancelled:
        raise
    except Exception as exc:
        add("unknown", "GitHub read", _reason(exc))
        return report()

    def read(path, required=False):
        _check(cancelled)
        try:
            value, mode = pinned.read(path)
            if value is None:
                add("warning" if required else "unknown", path, "Absent in pinned checkout.")
            else:
                add("observed", path, "Verified text blob · " + mode)
            return value, mode
        except Cancelled:
            raise
        except Exception as exc:
            add("unknown", path, _reason(exc))
            return None, None

    files = {}
    for name in ("control", "changelog", "rules"):
        value, mode = read("debian/" + name, required=True)
        if value is not None:
            files[name] = value
        if name == "rules" and mode and mode != "100755":
            add("warning", "debian/rules", "Not executable in Git (mode " + mode + ").")
    issues = []
    package, version = packaging_identity(files, issues)
    for issue in issues:
        add("warning", "Debian identity", issue)
    if version:
        try:
            compare_debian_versions(version, version)
            add("observed", "Changelog version", version)
        except ValueError:
            add("warning", "Changelog version", "Invalid Debian version: " + version)
            version = ""
    else:
        add("unknown", "Changelog version", "No verified version.")
    source, binaries, deps, provides, relationship_fields = "", (), (), (), ()
    if "control" in files:
        try:
            source, binaries, deps = control_metadata(files["control"])
            provides = control_provides(files["control"])
            relationship_fields = _relationship_fields(control_paragraphs(files["control"])[0])
            if provides:
                add("unknown", "Virtual package declarations", "; ".join(
                    binary + " provides " + name + (" (= " + version + ")" if version else "")
                    for binary, name, version in provides[:24]) + " (declarations only; publication unverified)")
            add("observed", "Binary package names", ", ".join(binaries))
            add("observed" if deps else "unknown", "Build dependencies",
                " | ".join(deps) if deps else "No Build-Depends fields observed.")
            for field, value in relationship_fields:
                add("observed", field, value)
        except ValueError as exc:
            add("warning", "debian/control", str(exc))
    # Recipe template is evidence, not the evaluated Launchpad version.
    header = next((line for line in target.text.splitlines() if line.startswith("# git-build-recipe")), "")
    add("observed" if header else "unknown", "Recipe version template", header or "Not observed.")
    fmt, _ = read("debian/source/format")
    if fmt is not None:
        add("observed" if fmt.strip() in ("3.0 (native)", "3.0 (quilt)", "1.0") else "unknown",
            "Source format", fmt.strip()[:120])
    installs = sorted(name for name in entries if name == "install" or name.endswith(".install"))
    for name in installs[:8]:
        if _path_ok("debian/" + name):
            value, _ = read("debian/" + name)
            if value is not None:
                add("unknown", "Install destinations", "Manifest read; generated files, globs and staging paths need a build.")
    if len(installs) > 8:
        add("unknown", "Install manifests", "Additional manifests not checked: " + str(len(installs) - 8))
    if "patches" in entries or (fmt and fmt.strip() == "3.0 (quilt)"):
        series, _ = read("debian/patches/series")
        if series is not None:
            patches = [line.split("#", 1)[0].split() for line in series.splitlines()]
            patches = [parts[0] for parts in patches if parts]
            for name in patches[:8]:
                path = "debian/patches/" + name
                if _path_ok(path):
                    read(path, required=True)
                else:
                    add("unknown", "Quilt path", "Unsupported patch path.")
            if len(patches) > 8:
                add("unknown", "Quilt series", "Additional patches not checked: " + str(len(patches) - 8))
            add("unknown", "Quilt application", "Patch presence is not proof of successful application.")
    add("unknown", "APT / architecture / build", "Dependency resolution, virtual packages, architecture profiles and compilation not tested.")
    return report(source=source, version=version, binaries=binaries, dependencies=deps,
                  control_verified=bool(source and source == package and binaries), provides=provides,
                  relationship_fields=relationship_fields)


def inspect_targets(targets, cancelled, *, limit=8, getter=None, session_factory=None):
    """User-selected bounded scope, no background scans or mutation."""
    targets = tuple(targets)
    from .package_refresh import _package_github_get
    read = getter or _package_github_get
    cache = {}
    def cached(path, stop):
        _check(stop)
        if path not in cache:
            cache[path] = read(path, stop)
        return cache[path]
    lp = None
    def session():
        nonlocal lp
        if lp is None:
            from .launchpad import public_session
            lp = (session_factory or public_session)()
        return lp
    reports = []
    for target in targets[:limit]:
        _check(cancelled)
        reports.append(inspect_target(target, cancelled, getter=cached, session_factory=session))
    _check(cancelled)
    return tuple(reports), max(0, len(targets) - limit)


def run_preflight(targets, cancelled, github_account="", *, getter=None):
    """Shared desktop/mobile read operation; no UI or write authority."""
    from .package_refresh import package_github_reads
    with package_github_reads(github_account):
        reports, skipped = inspect_targets(targets, cancelled, **({"getter": getter} if getter else {}))
    return observe_dependency_publications(reports, cancelled), skipped


_RELATION = re.compile(r"([a-z0-9][a-z0-9+.-]+)(?:\s*\((<<|<=|=|>=|>>)\s*([^()\s]+)\))?")
_ARCH_RELATION = re.compile(
    r"([a-z0-9][a-z0-9+.-]+)(?::([a-z0-9][a-z0-9-]*))?"
    r"(?:\s*\((<<|<=|=|>=|>>)\s*([^()\s]+)\))?"
    r"(?:\s*\[([^\[\]]+)\])?((?:\s*<[^<>]+>)*)")

# Supported Ubuntu processors, checked against dpkg-architecture
# DEB_HOST_ARCH_OS/CPU. Do not equate armhf/armel with the CPU name.
_UBUNTU_CPU = {"amd64": "amd64", "i386": "i386", "arm64": "arm64",
               "armhf": "arm", "armel": "arm", "ppc64el": "ppc64el",
               "s390x": "s390x", "riscv64": "riscv64"}


def _literal_relation(text):
    match = _ARCH_RELATION.fullmatch(text.strip())
    if not match:
        return None
    name, qualifier, operator, requested, restriction, formula = match.groups()
    arches = tuple(restriction.split()) if restriction else ()
    if restriction and (not arches or any(
            not re.fullmatch(r"!?[a-z0-9]+(?:-[a-z0-9]+)*", arch) for arch in arches)
            or len({arch.startswith("!") for arch in arches}) != 1):
        return None
    profiles = tuple(tuple(group.split()) for group in re.findall(r"<([^<>]+)>", formula))
    if any(not group or any(not re.fullmatch(r"!?[a-z0-9][a-z0-9+.-]*", p) for p in group)
           for group in profiles):
        return None
    return name, operator, requested, arches, qualifier or "", profiles


def _architecture_matches(pattern, architecture):
    if not architecture or architecture == "all":
        return None
    if "any" not in pattern.split("-"):
        return pattern == architecture
    if pattern == "any":
        return True
    parts = pattern.split("-")
    if len(parts) != 2 or architecture not in _UBUNTU_CPU:
        return None
    os, cpu = parts
    return (os in ("any", "linux") and cpu in ("any", _UBUNTU_CPU[architecture]))


def _applies(arches, architecture):
    if not arches:
        return True
    negated = arches[0].startswith("!")
    matches = [_architecture_matches(a.lstrip("!"), architecture) for a in arches]
    if True in matches:
        return not negated
    if None in matches:
        return None
    return negated


def _profile_applies(formula, active):
    # Debian restriction lists are AND clauses, the formula is OR.
    return not formula or any(all((p[1:] not in active) if p.startswith("!")
                                  else (p in active) for p in group) for group in formula)


_PPA_PATH = re.compile(r"https://api\.launchpad\.net/devel/~([^/?#]+)/\+archive/ubuntu/([^/?#]+)")
_SERIES_PATH = re.compile(r"https://api\.launchpad\.net/devel/ubuntu/[a-z0-9-]+")


def _dependency_relation(version, operator, requested):
    if not operator:
        return True
    relation = compare_debian_versions(version, requested)
    return {"<<": relation < 0, "<=": relation <= 0, "=": relation == 0,
            ">=": relation >= 0, ">>": relation > 0}[operator]


def observe_dependency_publications(reports, cancelled, *, session_factory=None,
                                    ppa_reader=None, max_queries=32, seconds=20):
    """Bounded public publication observations, never a build or APT gate.

    Share archive configuration and exact publication reads within this run.
    Incomplete or unavailable data cannot establish absence or a conflict.
    The time budget prevents starting further reads, not in-flight HTTP.
    """
    from .launchpad import public_session, _api_link
    from .ppa_admin import read_ppa
    deadline = monotonic() + seconds
    lp = None
    ubuntu = None
    config_cache, archive_cache, binary_cache = {}, {}, {}
    records, controls = {}, {}
    queries = 0
    control_queries = 0
    reports = tuple(reports)
    declared = {}
    for report in reports:
        if report.control_verified and report.target.recipe_check == "base_target_confirmed":
            for binary, virtual, _ in report.provides:
                if binary != virtual:
                    declared.setdefault((report.target.archive, report.target.series, virtual), []).append(binary)

    def available():
        _check(cancelled)
        return monotonic() < deadline

    def configuration(target):
        if target.archive in config_cache:
            return config_cache[target.archive]
        if not available():
            return (), ("Time budget reached.",), ()
        match = _PPA_PATH.fullmatch(target.archive)
        if not match:
            return (), ("Public target PPA identity unverified.",), ()
        notes = []
        architectures = ()
        scopes = [(target.archive, "", "", "target PPA")]
        if ubuntu:
            scopes.append((ubuntu.self_link, "", "", "Ubuntu main archive"))
        else:
            notes.append("Ubuntu archive unavailable.")
        try:
            ppa = (ppa_reader or read_ppa)(*match.groups(), cancelled)
            if ppa.link != target.archive:
                raise ValueError("PPA identity changed")
            architectures = tuple(dict.fromkeys(ppa.processors or ()))
            notes.append("Configured architectures: " + (", ".join(architectures) or "unknown"))
            if ppa.dependencies is None:
                notes.append("PPA dependency configuration unavailable.")
            else:
                dependencies = tuple(dict.fromkeys(d for d in ppa.dependencies if d[0]))
                for link, pocket, component, priority in dependencies[:2]:
                    scopes.append((link, pocket, component, "configured dependency; pin " + priority))
                if len(dependencies) > 2 or ppa.dependencies_more:
                    notes.append("PPA dependency scope partial (at most two additional archives).")
        except Cancelled:
            raise
        except Exception as exc:
            notes.append("PPA configuration unavailable: " + _reason(exc))
        result = tuple(dict.fromkeys(scopes)), tuple(notes), architectures
        config_cache[target.archive] = result
        return result

    def publications(link, series, name):
        nonlocal queries
        key = (link, series, name)
        if key in binary_cache:
            return binary_cache[key]
        if not available() or queries >= max_queries:
            return (), "Query/time budget reached."
        queries += 1
        try:
            if link not in archive_cache:
                archive = lp.load(_api_link(link))
                if archive.self_link != link or archive.private is not False:
                    raise ValueError("Public archive identity not confirmed")
                archive_cache[link] = archive
            archive = archive_cache[link]
            if not available():
                return (), "Time budget reached."
            batch = archive.getPublishedBinaries(binary_name=name, exact_match=True,
                                                 status="Published", distro_series=series)[:11]
            rows = []
            for b in batch[:10]:
                _check(cancelled)
                arch = str(b.distro_arch_series_link or "")
                if (b.binary_package_name != name or b.archive_link != link
                        or b.status != "Published" or not arch.startswith(series + "/")):
                    continue
                publication = getattr(b, "self_link", "")
                if (isinstance(publication, str) and publication.startswith(link + "/+binarypub/")
                        and publication.removeprefix(link + "/+binarypub/").isdigit()):
                    records[publication] = b
                else:
                    publication = ""
                rows.append((str(b.binary_package_version), arch.rsplit("/", 1)[-1],
                             str(b.pocket or ""), str(getattr(b, "component_name", "") or ""), publication))
            result = tuple(dict.fromkeys(rows)), ("Partial publication list." if len(batch) > 10 else "")
        except Cancelled:
            raise
        except Exception as exc:
            result = (), "Publication lookup unavailable: " + _reason(exc)
        binary_cache[key] = result
        return result

    def binary_control(publication, name, version, arch):
        nonlocal control_queries
        if publication in controls:
            return controls[publication]
        record = records.get(publication)
        if record is None:
            return None, "", "Exact binary publication link unavailable."
        if control_queries >= 4 or not available():
            return None, "", "Binary metadata read budget reached."
        control_queries += 1
        try:
            from .publication_chain import read_published_binary_control
            raw, digest = read_published_binary_control(record, cancelled, deadline)
            paragraphs = control_paragraphs(raw)
            if len(paragraphs) != 1:
                raise ValueError("Ambiguous binary control")
            stanza = paragraphs[0]
            specific = getattr(record, "architecture_specific", None)
            expected_arch = "all" if specific is False else arch
            if (stanza.get("package") != name or stanza.get("version") != version
                    or stanza.get("architecture") != expected_arch):
                raise ValueError("Binary control identity mismatch")
            result = stanza, digest, ""
        except Cancelled:
            raise
        except Exception as exc:
            # Parser errors are fixed internal diagnostics; provider errors sanitized.
            result = None, "", ("Binary control unavailable: " + str(exc)
                                if isinstance(exc, ValueError) and type(exc) is ValueError
                                and str(exc).startswith(("Binary ", "Invalid ", "Unsupported ", "Missing ", "Zstandard ", "Incomplete ", "Oversized ", "Truncated ", "Ambiguous ", "Unexpected "))
                                else "Binary control unavailable: " + _reason(exc))
        controls[publication] = result
        return result

    output = []
    for report in reports:
        _check(cancelled)
        t = report.target
        if not report.control_verified or t.recipe_check != "base_target_confirmed" or not _SERIES_PATH.fullmatch(t.series):
            output.append(report)
            continue
        checks = list(report.checks)
        if lp is None:
            try:
                if not available():
                    raise TimeoutError()
                lp = (session_factory or public_session)()
                ubuntu = lp.distributions["ubuntu"].main_archive
                if ubuntu.private is not False:
                    ubuntu = None
                if ubuntu is not None:
                    archive_cache[ubuntu.self_link] = ubuntu
            except Cancelled:
                raise
            except Exception as exc:
                ubuntu = None
                checks.append(("unknown", "Ubuntu / Launchpad", _reason(exc)))
        if lp is None:
            output.append(replace(report, checks=tuple(checks)))
            continue
        scopes, notes, architectures = configuration(t)
        checks.extend(("observed" if architectures and note.startswith("Configured architectures:") else "unknown",
                       "Publication scope", note) for note in notes)
        terms = _relationship_terms(report)
        for conflict, term, fields in terms[:24]:
            _check(cancelled)
            subject = "Build-Conflicts: " + term if conflict else term
            scope = "Fields: " + ", ".join(fields) + ". "
            if all(field.endswith(("-arch", "-indep")) for field in fields):
                scope += "Build target (arch/indep) not confirmed. "
            alternatives = [_literal_relation(a) for a in term.split("|")]
            if not all(alternatives) or (conflict and len(alternatives) != 1):
                checks.append(("unknown", subject, scope + "Unsupported or malformed build relationship; not resolved."))
                continue
            if not architectures and any(a[3] for a in alternatives):
                checks.append(("unknown", subject, scope + "Configured architectures unknown; restrictions not resolved."))
                continue
            states, details = [], []
            for target_arch in (architectures[:8] or (None,)):
                _check(cancelled)
                matches, other, incomplete = [], [], []
                applicable = []
                for alternative in alternatives:
                    applies = _applies(alternative[3], target_arch)
                    if applies is None:
                        incomplete.append("Architecture wildcard or processor mapping unverified.")
                    elif applies:
                        applicable.append(alternative)
                label = target_arch or "Architecture scope unknown"
                if not applicable:
                    if incomplete:
                        states.append("unknown")
                        details.append(label + ": " + " ".join(dict.fromkeys(incomplete)))
                    else:
                        details.append(label + ": no applicable alternative (architecture restriction).")
                    continue
                conditional = []
                matched_names = set()
                for name, operator, requested, _, qualifier, profiles in applicable:
                    before_matches = len(matches)
                    if profiles:
                        incomplete.append("Active build profiles unverified; profile-free scenario only.")
                        if not _profile_applies(profiles, frozenset()):
                            continue
                    if qualifier == "native":
                        incomplete.append("Build architecture unverified for " + name + ":native.")
                    elif qualifier and qualifier != "any" and qualifier not in _UBUNTU_CPU:
                        incomplete.append("Explicit architecture qualifier unverified: " + qualifier)
                        continue
                    wanted_arch = (qualifier if qualifier in _UBUNTU_CPU else target_arch)
                    uncertain = bool(profiles or qualifier in ("any", "native"))
                    foreign = []
                    for link, pocket, component, context in scopes:
                        rows, issue = publications(link, t.series, name)
                        if issue:
                            incomplete.append(issue)
                        for version, arch, observed_pocket, observed_component, publication in rows:
                            if pocket and pocket != observed_pocket:
                                continue
                            if component and component != observed_component:
                                if not observed_component:
                                    incomplete.append("Publication component unverified.")
                                continue
                            evidence = (name + " " + version + " · " + arch + " · " + observed_pocket
                                        + " · " + link + " (" + context + ")"
                                        + (" · " + publication if publication else ""))
                            record = records.get(publication)
                            if getattr(record, "architecture_specific", None) is False:
                                evidence += " · architecture-independent binary (publication for " + arch + ")"
                            if wanted_arch and arch != wanted_arch and qualifier != "any":
                                if (not conflict and not qualifier and target_arch
                                        and arch in architectures and publication):
                                    foreign.append((version, arch, publication, evidence))
                                elif arch == "all":
                                    incomplete.append("Architecture-independent candidate eligibility unverified.")
                                continue
                            candidate_uncertain = uncertain
                            if qualifier == "any":
                                stanza, digest, reason = binary_control(publication, name, version, arch)
                                if stanza is None:
                                    incomplete.append("Multi-Arch metadata unverified: " + reason)
                                elif stanza.get("multi-arch") != "allowed":
                                    incomplete.append(evidence + " · verified control does not declare Multi-Arch: allowed.")
                                    continue
                                else:
                                    candidate_uncertain = bool(profiles)
                                    evidence += " · Multi-Arch: allowed · " + publication + " · SHA256 " + digest
                            try:
                                if _dependency_relation(version, operator, requested):
                                    (conditional if candidate_uncertain else matches).append(evidence)
                                elif not candidate_uncertain:
                                    other.append(evidence)
                            except ValueError:
                                incomplete.append("Invalid or unverified Debian version.")
                    # A foreign-architecture record is not a publication for the
                    # requested architecture. Inspect only when a direct match is absent;
                    # installation context remains conditional even with verified metadata.
                    if len(matches) == before_matches:
                        for version, arch, publication, evidence in foreign[:3]:
                            try:
                                if not _dependency_relation(version, operator, requested):
                                    continue
                            except ValueError:
                                incomplete.append("Invalid or unverified Debian version.")
                                continue
                            stanza, digest, reason = binary_control(publication, name, version, arch)
                            if stanza is None:
                                incomplete.append("Foreign architecture metadata unverified: " + reason)
                            elif stanza.get("multi-arch") == "foreign":
                                conditional.append(evidence + " · Multi-Arch: foreign · SHA256 " + digest
                                                   + " · installed foreign architecture / resolver context unverified.")
                        if len(foreign) > 3:
                            incomplete.append("Additional foreign architecture candidates not inspected.")
                    # Only known selected source declarations seed virtual lookup.
                    # They do not prove the actual published binary's Provides.
                    if len(matches) > before_matches:
                        matched_names.add(name)
                    if matches:
                        continue
                    providers = tuple(dict.fromkeys(declared.get((t.archive, t.series, name), ())))
                    if len(providers) > 3:
                        incomplete.append("Additional declared virtual providers not inspected.")
                    for provider in providers[:3]:
                        rows, issue = publications(t.archive, t.series, provider)
                        if issue:
                            incomplete.append(issue)
                        for version, arch, pocket, component, publication in rows:
                            foreign_arch = bool(wanted_arch and arch != wanted_arch and qualifier != "any")
                            if foreign_arch and (conflict or qualifier or not target_arch or arch not in architectures):
                                continue
                            stanza, digest, reason = binary_control(publication, provider, version, arch)
                            if stanza is None:
                                incomplete.append("Virtual provider " + provider + ": " + reason)
                                continue
                            if qualifier == "any" and stanza.get("multi-arch") != "allowed":
                                incomplete.append("Virtual provider " + provider + " has no verified Multi-Arch: allowed.")
                                continue
                            if foreign_arch and stanza.get("multi-arch") != "foreign":
                                continue
                            actual = tuple(v for virtual, v in _provides_field(stanza.get("provides", "")) if virtual == name)
                            if len(actual) != 1:
                                incomplete.append("Published binary " + provider + " has no unique verified Provides for " + name + ".")
                                continue
                            provided_version = actual[0]
                            evidence = (provider + " " + version + " · " + arch + " · " + pocket
                                        + " · Provides: " + name + (" (= " + provided_version + ")" if provided_version else "")
                                        + " · " + publication + " · SHA256 " + digest)
                            if foreign_arch:
                                evidence += " · Multi-Arch: foreign · installed foreign architecture / resolver context unverified."
                            try:
                                if (not operator or provided_version and
                                        _dependency_relation(provided_version, operator, requested)):
                                    (conditional if profiles or qualifier == "native" or foreign_arch else matches).append(evidence)
                                else:
                                    incomplete.append(evidence + " · does not meet requested virtual version.")
                            except ValueError:
                                incomplete.append("Invalid or unverified provided version.")
                    if len(matches) > before_matches:
                        matched_names.add(name)
                if conflict:
                    if matches or conditional:
                        state = "warning"
                        detail = "Published candidate matching a declared build conflict (not proof it is installed):\n" + "\n".join(dict.fromkeys((matches + conditional)[:12]))
                    else:
                        state = "unknown"
                        detail = "No matching conflict candidate observed; installed packages and APT resolution unverified."
                elif matches:
                    state, detail = "observed", "Matching published binary candidates (not APT solvability):\n" + "\n".join(dict.fromkeys(matches[:12]))
                    # Debian autobuilders can discard different-name alternatives.
                    # Launchpad's actual build resolver policy is not assumed.
                    if len({a[0] for a in applicable}) > 1:
                        first = applicable[0][0]
                        if first not in matched_names:
                            detail += "\nOnly a later alternative has a confirmed candidate; autobuilder acceptance of fallback is unverified."
                        else:
                            detail += "\nFirst applicable package name has a confirmed candidate; autobuilder selection remains unverified."
                    if not target_arch:
                        state = "unknown"
                        detail += "\nTarget architecture not confirmed."
                elif other and not conditional:
                    state, detail = "warning", "Possible version conflict; observed candidates do not match:\n" + "\n".join(dict.fromkeys(other[:12]))
                else:
                    state, detail = "unknown", "No matching publication observed in bounded scope; other virtual providers, sources and architecture eligibility unresolved."
                if conditional and not conflict:
                    detail += "\nConditional published candidates (eligibility unverified):\n" + "\n".join(dict.fromkeys(conditional[:12]))
                if incomplete:
                    detail += "\n" + " ".join(dict.fromkeys(incomplete))
                states.append(state)
                details.append(label + ": " + detail)
            if len(architectures) > 8:
                states.append("unknown")
                details.append("Additional configured architectures not inspected.")
            state = ("observed" if states and all(s == "observed" for s in states)
                     else "warning" if "warning" in states else "unknown")
            checks.append((state, subject, scope + "\n".join(details)))
        if len(terms) > 24:
            checks.append(("unknown", "Publication scope", str(len(terms) - 24) + " additional dependency groups omitted."))
        output.append(replace(report, checks=tuple(checks)))
    _check(cancelled)
    return tuple(output)


@dataclass(frozen=True)
class DependencyGraph:
    # Provider -> consumer; indices refer to the unchanged preflight report tuple.
    edges: tuple[tuple[int, int, str], ...]
    unresolved: tuple[tuple[int, str, str], ...]
    layers: tuple[tuple[int, ...], ...]
    cycles: tuple[int, ...]
    blocked: tuple[int, ...]


def preflight_findings(report, graph, index):
    """Pure presentation counts: evidence points, never a build success score."""
    return {"observed": sum(state == "observed" for state, _, _ in report.checks),
            "warnings": sum(state == "warning" for state, _, _ in report.checks),
            "unknown": sum(state == "unknown" for state, _, _ in report.checks),
            "unresolved": sum(node == index for node, _, _ in graph.unresolved)}


def project_dependency_graph(reports):
    """Advisory order of directly declared, unambiguous in-scope relationships.

    No APT solver: alternatives, qualifiers, restrictions, version constraints
    and virtual/unknown names do not establish mandatory graph edges.
    Changelog versions and target publications do not prove future binary versions.
    """
    reports = tuple(reports)
    nodes = {i for i, r in enumerate(reports) if r.control_verified
             and r.target.recipe_check == "base_target_confirmed"
             and r.target.archive and r.target.series}
    providers = {}
    virtuals = {}
    for i in sorted(nodes):
        r = reports[i]
        for name in r.binaries:
            key = (r.target.archive, r.target.series, name)
            providers.setdefault(key, []).append(i)
        for binary, name, version in r.provides:
            virtuals.setdefault((r.target.archive, r.target.series, name), []).append((binary, version))
    edges, unresolved = set(), []
    for i, report in enumerate(reports):
        if i not in nodes:
            unresolved.append((i, "", "Source or target identity unverified"))
            continue
        t = report.target
        for conflict, term, fields in _relationship_terms(report):
            if conflict:
                unresolved.append((i, "Build-Conflicts: " + term, "Conflict declaration; not an ordering edge or proof of installation"))
                continue
            if "build-depends" not in fields:
                unresolved.append((i, term, "Build target scope unverified: " + ", ".join(fields)))
                continue
            relation = _RELATION.fullmatch(term)
            if relation:
                name, operator, requested = relation.groups()
                declared = virtuals.get((t.archive, t.series, name), ())
                if declared:
                    evidence = []
                    for binary, version in declared[:12]:
                        label = binary + (" (= " + version + ")" if version else " (unversioned)")
                        if operator:
                            if not version:
                                label += " does not satisfy a versioned virtual dependency"
                            else:
                                try:
                                    label += " (declared version matches)" if _dependency_relation(version, operator, requested) else " (declared version does not match)"
                                except ValueError:
                                    label += " (declared version unverified)"
                        evidence.append(label)
                    unresolved.append((i, term, "Declared virtual providers, not published Provides: " + "; ".join(evidence)))
                    continue
            # Only simple required binary names. All other syntax stays advisory.
            match = re.fullmatch(r"([a-z0-9][a-z0-9+.-]+)", term)
            if not match:
                versioned = re.fullmatch(r"([a-z0-9][a-z0-9+.-]+)\s*\((<<|<=|=|>=|>>)\s*([^()\s]+)\)", term)
                reason = "Alternative, architecture/profile restriction or unsupported relationship"
                if versioned:
                    name, operator, requested = versioned.groups()
                    candidates = providers.get((t.archive, t.series, name), ())
                    reason = "Versioned dependency: future binary version / APT resolution unverified"
                    if len(candidates) == 1 and reports[candidates[0]].version:
                        try:
                            relation = compare_debian_versions(reports[candidates[0]].version, requested)
                            matches = {"<<": relation < 0, "<=": relation <= 0, "=": relation == 0,
                                       ">=": relation >= 0, ">>": relation > 0}[operator]
                            reason += " (changelog version matches)" if matches else " (possible version conflict with changelog)"
                        except ValueError:
                            reason += " (version syntax unverified)"
                unresolved.append((i, term, reason))
                continue
            candidates = providers.get((t.archive, t.series, match.group(1)), ())
            if len(candidates) != 1:
                unresolved.append((i, term, "Multiple selected providers" if candidates else
                                   "No selected direct provider; external/virtual/unobserved"))
                continue
            edges.add((candidates[0], i, term))
    incoming = {i: set() for i in nodes}
    outgoing = {i: set() for i in nodes}
    for provider, consumer, _ in edges:
        incoming[consumer].add(provider)
        outgoing[provider].add(consumer)
    remaining = set(nodes)
    layers = []
    while remaining:
        ready = tuple(sorted(i for i in remaining if not incoming[i].intersection(remaining)))
        if not ready:
            break
        layers.append(ready)
        remaining.difference_update(ready)
    def returns_to(start):
        seen, stack = set(), list(outgoing[start].intersection(remaining))
        while stack:
            node = stack.pop()
            if node == start:
                return True
            if node not in seen:
                seen.add(node)
                stack.extend(outgoing[node].intersection(remaining))
        return False
    cycles = {i for i in remaining if returns_to(i)}
    return DependencyGraph(tuple(sorted(edges)), tuple(dict.fromkeys(unresolved)), tuple(layers),
                           tuple(sorted(cycles)), tuple(sorted(remaining - cycles)))


def _chain_identity(target):
    import hashlib
    import json
    return hashlib.sha256(json.dumps(target.identity, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def package_chain_draft(reports, graph, skipped, scope):
    """Small local, advisory snapshot; contains no reviewed write DTO or credentials."""
    import json
    from datetime import datetime, timezone
    reports = tuple(reports)
    if not reports or len(reports) > 8:
        raise ValueError("Invalid chain selection")
    layers = {node: layer for layer, nodes in enumerate(graph.layers, 1) for node in nodes}
    steps = []
    for i, report in enumerate(reports):
        t = report.target
        steps.append(dict(name=report.source or t.name, github=t.github, repository=t.repository,
                          recipe=t.recipe, archive=t.archive, series=t.series, sha=t.github_sha,
                          branch=t.branch, identity=_chain_identity(t), layer=layers.get(i, 0),
                          needs=sorted({p for p, c, _ in graph.edges if c == i}),
                          unresolved=sum(node == i for node, _, _ in graph.unresolved)))
    return json.dumps(dict(schema=1, scope=scope, created=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           skipped=skipped, steps=steps), ensure_ascii=False, sort_keys=True)


def _chain_steps(raw):
    import json
    plan = json.loads(raw)
    if not isinstance(plan, dict) or plan.get("schema") != 1:
        raise ValueError("Invalid saved chain")
    steps = plan.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 8:
        raise ValueError("Invalid saved chain steps")
    for step in steps:
        if (not isinstance(step, dict) or
                any(not isinstance(step.get(k), str) for k in
                    ("name", "github", "repository", "recipe", "archive", "series", "sha", "branch", "identity")) or
                not re.fullmatch(r"[a-f0-9]{64}", step["identity"]) or
                type(step.get("layer")) is not int or not 0 <= step["layer"] <= 8 or
                type(step.get("unresolved")) is not int or step["unresolved"] < 0 or
                not isinstance(step.get("needs"), list) or
                any(type(i) is not int or not 0 <= i < len(steps) for i in step["needs"])):
            raise ValueError("Invalid saved chain target")
    return plan, steps


def package_chain_page(raw, cancelled=None, *, german=True, observations_out=None, changed_out=None):
    """Open saved intent offline; explicitly recheck through the existing read owner.

    No remote mutation, even when every predecessor is published.
    """
    from .launchpad import DetailPage, DetailRow, public_read_scope, RecipeChanged
    from .package_refresh import review_recipe, package_next_step
    def tr(de, en):
        return de if german else en
    title = tr("Paketkettenplan", "Package chain plan")
    headers = (tr("Paket", "Package"), tr("Ziel", "Target"), tr("Stand", "Status"),
               tr("Nächster Schritt", "Next step"))
    if not raw:
        return DetailPage(title, headers, (), 0, False,
                          tr("Noch kein Plan gespeichert. Öffne die Paket-Vorabprüfung und speichere die Auswahl.",
                             "No plan saved. Open package preflight and save the selection."))
    try:
        plan, steps = _chain_steps(raw)
    except (ValueError, TypeError, KeyError):
        return DetailPage(title, headers, (), 0, False,
                          tr("Gespeicherter Plan nicht lesbar. Erstelle ihn aus einer neuen Vorabprüfung.",
                             "Saved plan unreadable. Create a new plan from preflight."))
    observations, checked, state = {}, {}, {}
    if cancelled is not None:
        session = {}
        for i, step in enumerate(steps):
            _check(cancelled)
            # Derive the owner only from the canonical saved recipe identity;
            # review_recipe still checks ownership, source and target afresh.
            match = re.fullmatch(r"https://api\.launchpad\.net/devel/~([a-z0-9][a-z0-9.+-]*)/\+recipe/[a-z0-9][a-z0-9.+-]*", step["recipe"])
            if not match:
                state[i] = "unknown"
                continue
            key = (match.group(1), step["github"], step["repository"], step["recipe"])
            try:
                if key not in observations:
                    with public_read_scope(session, cancelled):
                        observations[key] = tuple(review_recipe(*key, cancelled))
                candidates = [t for t in observations[key] if t.archive == step["archive"] and t.series == step["series"]]
                if not candidates:
                    state[i] = "changed"
                elif len(candidates) != 1 or candidates[0].recipe_check != "base_target_confirmed":
                    state[i] = "unknown"
                elif _chain_identity(candidates[0]) != step["identity"]:
                    state[i] = "changed"
                    if changed_out is not None:
                        changed_out[i] = candidates[0]
                else:
                    t = candidates[0]
                    checked[i] = t
                    state[i] = ("published" if t.state == "package_current" and t.github_sha
                                and t.published_sha == t.github_sha and t.binary_publication_state == "observed"
                                else "checked")
            except Cancelled:
                raise
            except RecipeChanged:
                state[i] = "changed"
            except Exception:
                _check(cancelled)
                state[i] = "unknown"
        _check(cancelled)
    if observations_out is not None:
        observations_out.update({i: (state.get(i, "saved"), checked.get(i)) for i in range(len(steps))})
    rows = []
    for i in sorted(range(len(steps)), key=lambda i: (steps[i]["layer"] or 99, i)):
        s = steps[i]
        status = state.get(i, "saved")
        pending = [steps[p]["name"] for p in s["needs"] if state.get(p) != "published"]
        prefix = (str(s["layer"]) + ". " if s["layer"] else tr("Offen · ", "Unordered · "))
        if status == "published":
            label, advice = tr("Veröffentlicht", "Published"), tr("Der geplante Quellstand ist veröffentlicht.", "The planned source is published.")
        elif status == "changed":
            label, advice = tr("Plan geändert", "Plan changed"), tr("Quellstand, Rezept oder Ziel hat sich geändert. Neue Vorabprüfung durchführen.", "Source, recipe or target changed. Run a new preflight.")
        elif status == "unknown":
            label, advice = tr("Nicht bestätigt", "Unconfirmed"), tr("Paketstand erneut prüfen; kein neuer Bau empfohlen.", "Check the package again; no new build recommended.")
        elif status == "checked":
            label = tr("Geprüft", "Checked")
            advice = package_next_step(checked[i], german)
            if pending:
                advice = tr("Vor einem neuen Bau auf Veröffentlichung warten: ", "Before a new build, wait for publication: ") + ", ".join(pending) + ". " + advice
            elif not s["layer"]:
                advice = tr("Reihenfolge ungeklärt. Abhängigkeiten prüfen. ", "Order unresolved. Review dependencies. ") + advice
        else:
            label, advice = tr("Gespeichert · ungeprüft", "Saved · unchecked"), tr("Paketstände prüfen, um den Plan fortzusetzen.", "Check package status to resume the plan.")
        if s["unresolved"]:
            advice += tr(" Offene Abhängigkeiten: ", " Unresolved dependencies: ") + str(s["unresolved"]) + "."
        archive = s["archive"].split("/+archive/ubuntu/")[-1]
        if "/~" in s["archive"]:
            archive = s["archive"].split("/~", 1)[1].split("/", 1)[0] + "/" + archive
        rows.append(DetailRow((prefix + s["name"], archive + " · " + s["series"].rsplit("/", 1)[-1],
                               label, advice)))
    summary = tr("Gespeicherter Vorschlag, kein automatischer Bauauftrag. ", "Saved proposal, not an automatic build request. ")
    summary += str(plan.get("scope", "")) + " · " + str(plan.get("created", ""))
    if plan.get("skipped"):
        summary += tr(" · Nicht geprüfte Ziele: ", " · Uninspected targets: ") + str(plan["skipped"])
    return DetailPage(title, headers, tuple(rows), 0, False, summary)
