"""Advisory, bounded static checks of an already observed recipe target.

GitHub PinnedTree remains the file evidence owner. This is not dpkg-buildpackage,
recipe assembly, an APT resolver or permission to write.
"""
from dataclasses import dataclass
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


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _reason(exc):
    status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
    return "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__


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


def target_candidates(rows):
    return tuple(dict.fromkeys(row[5] for row in rows if row[5] and row[5].github_sha
                               and row[5].recipe_check != "stale"))


def inspect_target(target, cancelled, *, getter=None):
    """Inspect a single pinned, simple base recipe. Composed recipes stay unknown."""
    from .package_refresh import _package_github_get
    getter = getter or _package_github_get
    checks = []
    def add(state, subject, detail):
        checks.append((state, subject, detail))
    def report(**kwargs):
        return PreflightReport(target, tuple(checks), **kwargs)
    _check(cancelled)
    body = [line.strip().split() for line in target.text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    if (target.recipe_check == "stale" or not target.branch or
            not re.fullmatch(r"[a-f0-9]{40}", target.github_sha or "")):
        add("unknown", "Recipe / GitHub", "No current verified branch snapshot.")
        return report()
    if len(body) != 1 or len(body[0]) not in (1, 2):
        add("unknown", "Recipe composition", "Composed recipe: assembled source has not been verified.")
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
    source, binaries, deps = "", (), ()
    if "control" in files:
        try:
            source, binaries, deps = control_metadata(files["control"])
            add("observed", "Binary package names", ", ".join(binaries))
            add("observed" if deps else "unknown", "Build dependencies",
                " | ".join(deps) if deps else "No Build-Depends fields observed.")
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
                  control_verified=bool(source and source == package and binaries))


def inspect_targets(targets, cancelled, *, limit=8, getter=None):
    """User-selected bounded scope, no background scans or mutation."""
    targets = tuple(targets)
    reports = []
    for target in targets[:limit]:
        _check(cancelled)
        reports.append(inspect_target(target, cancelled, getter=getter))
    _check(cancelled)
    return tuple(reports), max(0, len(targets) - limit)
