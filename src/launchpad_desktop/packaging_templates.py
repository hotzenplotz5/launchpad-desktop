"""Read-only public source package candidates for the existing package assistant."""
from dataclasses import dataclass
import re
from time import monotonic

from .launchpad import Cancelled, public_session

VDR_OWNERS = ("seahawk1986-hotmail", "yavdr")
MAX_ARCHIVES = 12
MAX_RESULTS = 8


@dataclass(frozen=True)
class TemplateCandidate:
    name: str
    version: str
    archive: str
    series: str
    link: str


@dataclass(frozen=True)
class TemplateSearch:
    candidates: tuple
    checked: int
    incomplete: bool


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _archive_priority(archive):
    name = str(archive.name)
    match = re.match(r"^vdr-(\d+)\.(\d+)\.(\d+)$", name)
    return (0, *(-int(n) for n in match.groups()), name) if match else (1, 0, 0, 0, name)


def search_templates(package, series, cancelled, *, owners=None, session_factory=None):
    """Search exact source names in preferred public PPAs and Ubuntu.

    A name match is only a candidate, not confirmed upstream identity.
    Search is deliberately bounded and does not claim global PPA coverage.
    """
    package = package.casefold()
    if not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", package):
        return TemplateSearch((), 0, True)
    owners = tuple(owners if owners is not None else
                   (VDR_OWNERS if package == "vdr" or package.startswith("vdr-") else ()))
    _check(cancelled)
    deadline = monotonic() + 15
    archives = []
    incomplete = False
    checked = 0
    candidates = []
    seen = set()
    try:
        lp = (session_factory or public_session)()
    except Cancelled:
        raise
    except Exception:
        return TemplateSearch((), 0, True)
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
            available = lp.people[owner].ppas[:51]
            if len(available) > 50:
                incomplete = True
            public = [a for a in available[:50] if getattr(a, "private", True) is False
                      and getattr(a, "enabled", True)]
            public.sort(key=_archive_priority)
            # Each preferred owner has a fair share of the request budget.
            limit = max(1, (MAX_ARCHIVES - 1) // max(1, min(len(owners), 4)))
            archives.extend(public[:limit])
            incomplete |= len(public) > limit
        except Cancelled:
            raise
        except Exception:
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
            records = archive.getPublishedSources(source_name=package, exact_match=True,
                                                  status="Published")[:21]
            checked += 1
            incomplete |= len(records) > 20
            for record in records[:20]:
                _check(cancelled)
                if (record.source_package_name != package
                        or record.archive_link != link
                        or record.status != "Published"):
                    continue
                candidate = TemplateCandidate(package, str(record.source_package_version),
                    link, str(record.distro_series_link), str(record.self_link))
                candidates.append(candidate)
        except Cancelled:
            raise
        except Exception:
            incomplete = True
    _check(cancelled)
    selected = set(series)
    # Prefer matching target releases, then preferred PPA owners, then the
    # order returned by Launchpad. Do not compare Debian versions lexically.
    def key(candidate):
        owner = next((i for i, owner in enumerate(owners)
                      if "/~" + owner + "/+archive/" in candidate.archive), len(owners))
        return (candidate.series not in selected, owner)
    candidates.sort(key=key)
    return TemplateSearch(tuple(candidates[:MAX_RESULTS]), checked,
                          incomplete or len(candidates) > MAX_RESULTS)


def template_summary(result):
    lines = ["Paketvorlagen (Namensübereinstimmung; Upstream noch nicht bestätigt):"]
    for candidate in result.candidates:
        archive = candidate.archive.replace("https://api.launchpad.net/devel/", "https://launchpad.net/", 1)
        lines.append(candidate.name + " " + candidate.version + " · " +
                     candidate.series.rsplit("/", 1)[-1] + " · " + archive)
    if not result.candidates:
        lines.append("Keine passende Vorlage in den geprüften Archiven gefunden.")
    lines.append(str(result.checked) + " Archive geprüft; keine Launchpad-weite Vollsuche." +
                 (" Suche unvollständig." if result.incomplete else ""))
    return "\n".join(lines)
