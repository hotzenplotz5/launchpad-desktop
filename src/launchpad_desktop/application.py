"""PPA refresh use case, independent of Qt and safe for offline reads."""
from datetime import datetime, timezone
from threading import Event

from .cache import Cache, Snapshot
from .launchpad import Cancelled, list_public_archives, list_public_sources


def error_summary(exc: Exception) -> str:
    # Do not expose HTTP bodies, OAuth URLs or credentials in GUI diagnostics.
    status = getattr(getattr(exc, "response", None), "status", None)
    if isinstance(status, int) or (isinstance(status, str) and status.isdecimal()):
        return f"HTTP {status} ({type(exc).__name__})"
    return type(exc).__name__


def refresh_archives(account: str, cache: Cache, cancelled: Event, publish,
                     reader=list_public_archives):
    """Publish cached data first, then a confirmed complete live snapshot."""
    try:
        cached = cache.load(account)
        if cached is not None and not cancelled.is_set():
            publish("cache", cached)
    except Exception as exc:
        publish("warning", "Cache konnte nicht gelesen werden: " + error_summary(exc))
    if cancelled.is_set():
        return
    try:
        archives = reader(account, cancelled)
        if cancelled.is_set():
            return
    except Cancelled:
        return
    except Exception as exc:
        publish("error", "Launchpad-Abfrage fehlgeschlagen: " + error_summary(exc))
        return
    try:
        snapshot = cache.save(account, archives)
    except Exception as exc:
        snapshot = Snapshot(archives, datetime.now(timezone.utc).isoformat(timespec="seconds"))
        publish("warning", "Cache konnte nicht gespeichert werden: " + error_summary(exc))
    if not cancelled.is_set():
        publish("live", snapshot)


def fetch_sources(account, ppa, offset, cancelled, publish, reader=list_public_sources):
    try:
        page = reader(account, ppa, offset, cancelled)
        if not cancelled.is_set():
            publish("sources", page)
    except Cancelled:
        return
    except Exception as exc:
        if not cancelled.is_set():
            publish("source_error", "Paketabfrage fehlgeschlagen: " + error_summary(exc))
