"""Public Launchpad adapter; all calls belong to the I/O worker."""
from dataclasses import dataclass
from threading import Event


API_VERSION = "devel"


@dataclass(frozen=True)
class Archive:
    name: str
    display_name: str


class Cancelled(Exception):
    """The caller superseded a read operation."""


def public_session():
    from launchpadlib.launchpad import Launchpad

    return Launchpad.login_anonymously(
        "Launchpad Desktop", "production", version=API_VERSION, timeout=30
    )


def list_public_archives(account: str, cancelled: Event) -> tuple[Archive, ...]:
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    person = lp.people[account]
    result = []
    for archive in person.ppas:
        if cancelled.is_set():
            raise Cancelled()
        result.append(Archive(archive.name, archive.displayname))
    if cancelled.is_set():
        raise Cancelled()
    return tuple(sorted(result, key=lambda a: a.name.casefold()))


PAGE_SIZE = 50


@dataclass(frozen=True)
class SourcePublication:
    name: str
    version: str
    series: str
    pocket: str
    status: str


@dataclass(frozen=True)
class SourcePage:
    rows: tuple[SourcePublication, ...]
    offset: int
    has_next: bool
    description: str


def list_public_sources(account: str, ppa: str, offset: int,
                        cancelled: Event) -> SourcePage:
    """Load at most one page plus lookahead, no per-package series lookup."""
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    archive = lp.people[account].getPPAByName(name=ppa)
    if cancelled.is_set():
        raise Cancelled()
    description = archive.description or ""
    publications = archive.getPublishedSources(status="Published")
    batch = publications[offset:offset + PAGE_SIZE + 1]
    rows = []
    for record in batch:
        if cancelled.is_set():
            raise Cancelled()
        series = record.distro_series_link
        rows.append(SourcePublication(
            record.source_package_name, record.source_package_version,
            series.rstrip("/").rsplit("/", 1)[-1] if series else "",
            record.pocket, record.status,
        ))
    if cancelled.is_set():
        raise Cancelled()
    return SourcePage(tuple(rows[:PAGE_SIZE]), offset, len(rows) > PAGE_SIZE, description)
