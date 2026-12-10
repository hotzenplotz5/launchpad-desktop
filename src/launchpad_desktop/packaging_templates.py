"""Read-only public source package candidates for the existing package assistant."""
from dataclasses import dataclass, replace
import re
from time import monotonic
from urllib.parse import urlencode

from .launchpad import Cancelled, public_session
from .publication_chain import read_source_packaging

VDR_OWNERS = ("seahawk1986-hotmail", "yavdr")
DEFAULT_SOURCES = ", ".join(VDR_OWNERS)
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
class TemplateSearch:
    candidates: tuple
    checked: int
    incomplete: bool
    global_url: str = ""
    notes: tuple[str, ...] = ()


def preferred_sources(value):
    """Comma-separated public Launchpad owners or exact owner/PPA names."""
    result = []
    for part in re.split(r"[\s,;]+", str(value).strip().lower()):
        part = part.removeprefix("ppa:").removeprefix("~")
        if re.fullmatch(r"[a-z0-9][a-z0-9.+-]*(?:/[a-z0-9][a-z0-9.+-]*)?", part) and part not in result:
            result.append(part)
    return tuple(result[:4])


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
    lines.append(str(result.checked) + " Archive geprüft; keine Launchpad-weite Vollsuche." +
                 (" Suche unvollständig." if result.incomplete else ""))
    lines.extend(result.notes)
    return "\n".join(lines)
