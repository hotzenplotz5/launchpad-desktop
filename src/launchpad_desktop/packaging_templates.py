"""Read-only public source package candidates for the existing package assistant."""
from base64 import b64decode
from dataclasses import dataclass, replace
import re
from time import monotonic
from urllib.parse import urlencode, quote
from urllib.error import HTTPError

from .git_discovery import _github_get, _repo_path

from .launchpad import Cancelled, public_session
from .publication_chain import read_source_packaging

VDR_OWNERS = ("seahawk1986-hotmail", "yavdr")
DEFAULT_SOURCES = ", ".join(VDR_OWNERS)
DEFAULT_GITHUB_SOURCES = "seahawk1986, yavdr"
API = "https://api.launchpad.net/devel/"
MAX_ARCHIVES = 12
MAX_RESULTS = 8


@dataclass(frozen=True)
class TemplateCandidate:
    name: str
    version: str
    archive: str
    series: str
    link: str
    status: str = "Published"
    build: str = "Nicht geprüft"
    upstream: str = "Nicht geprüft"
    files: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class GitHubTemplate:
    repository: str
    branch: str
    head: str
    upstream: str
    license_hint: str
    files: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class TemplateSearch:
    candidates: tuple
    checked: int
    incomplete: bool
    global_url: str = ""
    notes: tuple[str, ...] = ()
    github_candidates: tuple[GitHubTemplate, ...] = ()
    proposal: str = ""
    proposal_patch: str = ""


def preferred_sources(value):
    """Comma-separated public Launchpad owners or exact owner/PPA names."""
    result = []
    for part in re.split(r"[\s,;]+", str(value).strip().lower()):
        part = part.removeprefix("ppa:").removeprefix("~")
        if re.fullmatch(r"[a-z0-9][a-z0-9.+-]*(?:/[a-z0-9][a-z0-9.+-]*)?", part) and part not in result:
            result.append(part)
    return tuple(result[:4])


def preferred_github_sources(value):
    """Public GitHub owners or exact owner/repository references."""
    result = []
    for part in re.split(r"[\s,;]+", str(value).strip().lower()):
        if re.fullmatch(r"[a-z0-9][a-z0-9-]*(?:/[a-z0-9_.-]+)?", part) and part not in result:
            if not part.endswith(("/.", "/..")):
                result.append(part)
    return tuple(result[:4])


def _public_metadata(repository, cancelled):
    data, _ = _github_get(_repo_path(repository), cancelled)
    if not isinstance(data, dict) or data.get("private") is not False or str(data.get("full_name", "")).casefold() != repository.casefold():
        raise ValueError("Public GitHub identity not confirmed")
    return data


def _family(metadata):
    names = {str(metadata.get("full_name", "")).casefold()}
    for key in ("parent", "source"):
        entry = metadata.get(key)
        if isinstance(entry, dict) and entry.get("private") is False:
            name = str(entry.get("full_name", "")).casefold()
            if re.fullmatch(r"[a-z0-9-]+/[a-z0-9_.-]+", name):
                names.add(name)
    return names - {""}


def _read_public_file(repository, head, path, cancelled):
    if not re.fullmatch(r"[0-9a-f]{40}", head) or not re.fullmatch(r"[A-Za-z0-9._+/-]{1,240}", path):
        raise ValueError("Invalid source reference")
    if any(part in ("", ".", "..") for part in path.split("/")):
        raise ValueError("Invalid source path")
    try:
        item, _ = _github_get(_repo_path(repository) + "/contents/" + quote(path, safe="/"),
                              cancelled, {"ref": head})
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    if (not isinstance(item, dict) or item.get("type") != "file" or item.get("path") != path
            or item.get("encoding") != "base64" or not isinstance(item.get("size"), int)
            or not 0 < item["size"] <= 65536):
        return None
    raw = b64decode("".join(item["content"].split()), validate=True)
    if len(raw) != item["size"]:
        raise ValueError("Source file size mismatch")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def search_github_templates(result, source, configured, cancelled):
    """Check selected public repositories at confirmed commits, never copy files."""
    _check(cancelled)
    notes = list(result.notes)
    candidates = []
    references = []
    names = tuple(dict.fromkeys((source.github.rsplit("/", 1)[-1],
                                 source.package or source.github.rsplit("/", 1)[-1])))
    for entry in preferred_github_sources(configured):
        for reference in ((entry,) if "/" in entry else tuple(entry + "/" + name for name in names)):
            if (reference.casefold() != source.github.casefold()
                    and reference.casefold() not in {x.casefold() for x in references}):
                references.append(reference)
    if not references:
        return result
    deadline = monotonic() + 20
    try:
        family = _family(_public_metadata(source.github, cancelled))
    except Cancelled:
        raise
    except Exception:
        family = {source.github.casefold()}
    for repository in references[:6]:
        _check(cancelled)
        if monotonic() >= deadline:
            notes.append("GitHub-Vorlagensuche: weitere Quellen offen (Suchbudget).")
            break
        try:
            data = _public_metadata(repository, cancelled)
            branch = str(data.get("default_branch") or "")
            if not branch:
                continue
            ref, _ = _github_get(_repo_path(repository) + "/branches/" + quote(branch, safe=""), cancelled)
            head = str((ref.get("commit") or {}).get("sha") or "").lower()
            if ref.get("name") != branch or not re.fullmatch(r"[0-9a-f]{40}", head):
                raise ValueError("Unconfirmed template branch")
            files = {}
            for name in ("control", "rules", "changelog", "copyright", "source/format", "patches/series"):
                _check(cancelled)
                if monotonic() >= deadline:
                    break
                path = "debian/" + name
                value = _read_public_file(repository, head, path, cancelled)
                if value:
                    files[path] = value
                elif name in ("control", "rules", "changelog"):
                    break
            if not all("debian/" + name in files for name in ("control", "rules", "changelog")):
                continue
            license_data = data.get("license")
            license_hint = str(license_data.get("spdx_id", "")) if isinstance(license_data, dict) else ""
            upstream = ("Gemeinsame öffentliche GitHub-Fork-Herkunft; Lizenzprüfung offen."
                        if family & _family(data) else _upstream(files, source.github))
            candidates.append(GitHubTemplate(str(data["full_name"]), branch, head,
                              upstream, license_hint, tuple(files.items())))
            if len(candidates) >= 3:
                break
        except Cancelled:
            raise
        except HTTPError as exc:
            notes.append(repository + ": HTTP " + str(exc.code))
        except Exception as exc:
            notes.append(repository + ": " + type(exc).__name__)
    if len(references) > 6:
        notes.append("Weitere konfigurierte GitHub-Repositories nicht geprüft.")
    if not candidates:
        notes.append("Keine Debian-Vorlage in den geprüften öffentlichen GitHub-Standardbranches.")
    return replace(result, github_candidates=tuple(candidates), notes=tuple(notes))


def read_packaging_context(source, cancelled):
    """Inspect selected public source at the observed SHA; never execute build files."""
    _public_metadata(source.github, cancelled)
    entries, _ = _github_get(_repo_path(source.github) + "/contents", cancelled, {"ref": source.head})
    if not isinstance(entries, list):
        raise ValueError("Source root not confirmed")
    names = {str(item.get("name")) for item in entries if isinstance(item, dict) and item.get("type") == "file"}
    directories = {str(item.get("name")) for item in entries if isinstance(item, dict) and item.get("type") == "dir"}
    priority = ("CMakeLists.txt", "meson.build", "Makefile", "makefile", "GNUmakefile",
                "pyproject.toml", "setup.py", "Cargo.toml", "go.mod", "configure.ac",
                "package.json", "README.md", "README", "LICENSE", "COPYING")
    selected = [name for name in priority if name in names][:8]
    if "debian" in directories:
        selected.extend(("debian/control", "debian/rules", "debian/changelog", "debian/copyright"))
    files = []
    deadline = monotonic() + 20
    for name in selected:
        _check(cancelled)
        if monotonic() >= deadline:
            break
        try:
            value = _read_public_file(source.github, source.head, name, cancelled)
            if value:
                files.append((name, value))
        except Cancelled:
            raise
        except Exception:
            continue
    return tuple(files)


def _upstream(files, github):
    origins = []
    for path, field in (("debian/control", "Homepage"), ("debian/copyright", "Source")):
        for line in (files.get(path) or "").splitlines():
            if line.lower().startswith(field.lower() + ":"):
                origins.append(line.split(":", 1)[1].strip()[:300])
    refs = {m.lower().removesuffix(".git") for origin in origins for m in
            re.findall(r"https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", origin, re.I)}
    if github and github.lower() in refs:
        return "Homepage/Source nennt ausgewähltes Repository; Lizenz und Übernahme offen."
    return ("Upstream: " + " | ".join(origins[:3]) + " (Zuordnung offen)"
            if origins else "Nur Paketname bestätigt; Upstream-Zuordnung offen.")


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _archive_priority(archive):
    name = str(archive.name)
    match = re.match(r"^vdr-(\d+)\.(\d+)\.(\d+)$", name)
    return (0, *(-int(n) for n in match.groups()), name) if match else (1, 0, 0, 0, name)


def search_templates(package, series, cancelled, *, owners=None, session_factory=None, github=""):
    """Search exact source names in preferred public PPAs and Ubuntu.

    A name match is only a candidate, not confirmed upstream identity.
    Search is deliberately bounded and does not claim global PPA coverage.
    """
    package = package.casefold().replace("_", "-")
    global_url = "https://launchpad.net/ubuntu/+ppas?" + urlencode({"name_filter": package})
    if not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", package):
        return TemplateSearch((), 0, True, global_url)
    owners = tuple(owners if owners is not None else
                   (VDR_OWNERS if package == "vdr" or package.startswith("vdr-") else ()))
    _check(cancelled)
    deadline = monotonic() + 15
    archives = []
    incomplete = False
    checked = 0
    candidates = []
    records_by_link = {}
    notes = []
    seen = set()
    try:
        lp = (session_factory or public_session)()
    except Cancelled:
        raise
    except Exception:
        return TemplateSearch((), 0, True, global_url, ("Launchpad nicht erreichbar.",))
    # Reserve room for Ubuntu even when the preferred owner has many archives.
    try:
        ubuntu = lp.distributions["ubuntu"].main_archive
    except Cancelled:
        raise
    except Exception:
        ubuntu = None
        incomplete = True
    for owner in owners[:4]:
        _check(cancelled)
        if monotonic() >= deadline:
            incomplete = True
            break
        try:
            person, _, ppa = owner.partition("/")
            available = ([lp.people[person].getPPAByName(name=ppa)] if ppa else lp.people[person].ppas[:51])
            if len(available) > 50:
                incomplete = True
            public = [a for a in available[:50] if getattr(a, "private", True) is False
                      and str(a.self_link).startswith(API + "~" + person + "/+archive/ubuntu/")
                      and (not ppa or str(a.self_link) == API + "~" + owner.replace("/", "/+archive/ubuntu/", 1))
                      and getattr(a, "enabled", True)]
            public.sort(key=_archive_priority)
            # Each preferred owner has a fair share of the request budget.
            limit = max(1, (MAX_ARCHIVES - 1) // max(1, min(len(owners), 4)))
            archives.extend(public[:limit])
            incomplete |= len(public) > limit
        except Cancelled:
            raise
        except Exception as exc:
            notes.append(owner + ": " + type(exc).__name__)
            incomplete = True
    if ubuntu is not None:
        archives.insert(0, ubuntu)
    for archive in archives[:MAX_ARCHIVES]:
        _check(cancelled)
        if monotonic() >= deadline:
            incomplete = True
            break
        try:
            link = str(archive.self_link)
            if link in seen:
                continue
            seen.add(link)
            records = list(archive.getPublishedSources(source_name=package, exact_match=True,
                                                       status="Published")[:21])
            checked += 1
            incomplete |= len(records) > 20
            # Historical fallback is useful when an archive no longer publishes
            # the source. Never present it as current or guaranteed downloadable.
            if not records and monotonic() < deadline:
                records = list(archive.getPublishedSources(source_name=package, exact_match=True,
                                                           status="Superseded")[:6])
                incomplete |= len(records) > 5
                records = records[:5]
            for record in records[:20]:
                _check(cancelled)
                if (record.source_package_name != package
                        or record.archive_link != link
                        or record.status not in ("Published", "Superseded")):
                    continue
                candidate = TemplateCandidate(package, str(record.source_package_version),
                    link, str(record.distro_series_link), str(record.self_link), str(record.status))
                candidates.append(candidate)
                records_by_link[candidate.link] = record
        except Cancelled:
            raise
        except Exception as exc:
            notes.append(str(getattr(archive, "name", "Archiv")) + ": " + type(exc).__name__)
            incomplete = True
    _check(cancelled)
    selected = set(series)
    # Prefer matching target releases, then preferred PPA owners, then the
    # order returned by Launchpad. Do not compare Debian versions lexically.
    def key(candidate):
        owner = next((i for i, owner in enumerate(owners)
                      if ("/~" + owner + "/+archive/" in candidate.archive if "/" not in owner
                          else candidate.archive == API + "~" + owner.replace("/", "/+archive/ubuntu/", 1))), len(owners))
        target_names = {str(s).rsplit("/", 1)[-1] for s in selected}
        return (candidate.series.rsplit("/", 1)[-1] not in target_names,
                candidate.status != "Published", owner)
    candidates.sort(key=key)
    inspected = []
    for i, candidate in enumerate(candidates[:MAX_RESULTS]):
        _check(cancelled)
        if i < 2 and monotonic() < deadline:
            record = records_by_link[candidate.link]
            try:
                builds = record.getBuilds()[:17]
                candidate = replace(candidate, build=("Erfolgreicher Build beobachtet" if
                    any(b.buildstate == "Successfully built" for b in builds)
                    else "Kein erfolgreicher Build in geprüften Einträgen"))
                if monotonic() < deadline and not record.hasRestrictedFiles():
                    files = read_source_packaging(record, ("debian/control", "debian/rules",
                        "debian/copyright", "debian/patches/series"), cancelled)
                    candidate = replace(candidate, upstream=_upstream(files, github),
                        files=tuple((path, value) for path, value in files.items() if isinstance(value, str)))
            except Cancelled:
                raise
            except Exception as exc:
                notes.append(candidate.name + " " + candidate.version + ": Quell-/Buildbelege " + type(exc).__name__)
        inspected.append(candidate)
    return TemplateSearch(tuple(inspected), checked,
                          incomplete or len(candidates) > MAX_RESULTS, global_url, tuple(notes))


def template_summary(result):
    lines = ["Paketvorlagen (Namensübereinstimmung; Upstream noch nicht bestätigt):"]
    for candidate in result.candidates:
        archive = candidate.archive.replace("https://api.launchpad.net/devel/", "https://launchpad.net/", 1)
        lines.append(candidate.name + " " + candidate.version + " · " +
                     candidate.series.rsplit("/", 1)[-1] + " · " + archive +
                     " · " + candidate.status + " · " + candidate.build)
        lines.append(candidate.upstream)
        if candidate.files:
            lines.append("Archivdateien gelesen (Prüfsummen/Lizenz offen): " +
                         ", ".join(path for path, _ in candidate.files))
    if not result.candidates:
        lines.append("Keine passende Vorlage in den geprüften Archiven gefunden.")
    if result.github_candidates:
        lines.append("\nÖffentliche GitHub-Paketierungsvorlagen:")
        for candidate in result.github_candidates:
            lines.append(candidate.repository + " · " + candidate.branch + " @ " + candidate.head)
            lines.append(candidate.upstream)
            if candidate.license_hint:
                lines.append("Repository-Lizenzhinweis (keine Freigabe): " + candidate.license_hint)
            lines.append("Gelesen: " + ", ".join(path for path, _ in candidate.files))
    lines.append(str(result.checked) + " Archive geprüft; keine Launchpad-weite Vollsuche." +
                 (" Suche unvollständig." if result.incomplete else ""))
    lines.extend(result.notes)
    return "\n".join(lines)
