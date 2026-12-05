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


def list_public_archives(account: str, cancelled: Event) -> tuple[Archive, ...]:
    from launchpadlib.launchpad import Launchpad

    if cancelled.is_set():
        raise Cancelled()
    lp = Launchpad.login_anonymously(
        "Launchpad Desktop", "production", version=API_VERSION, timeout=30
    )
    person = lp.people[account]
    result = []
    for archive in person.ppas:
        if cancelled.is_set():
            raise Cancelled()
        result.append(Archive(archive.name, archive.displayname))
    if cancelled.is_set():
        raise Cancelled()
    return tuple(sorted(result, key=lambda a: a.name.casefold()))
