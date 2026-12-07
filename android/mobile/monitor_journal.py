"""App-private shared observations for foreground and Android scheduled polling."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import time
from uuid import uuid4

from launchpad_desktop.build_notices import BuildNoticeTracker
from launchpad_desktop.launchpad import Cancelled

FOREGROUND_LEASE = 300


def poll_pages(targets, reader, cancelled):
    pages = {}
    for target in targets:
        if cancelled.is_set():
            raise Cancelled()
        owner, ppa = target.split("/", 1)
        try:
            pages[target] = reader(owner, ppa, 0, cancelled).rows
        except Cancelled:
            raise
        except Exception:
            continue
    if cancelled.is_set():
        raise Cancelled()
    return pages


class MonitorJournal:
    """One bounded state per selected PPA; no private provider data or tokens."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.path = self.directory / "lpd-monitor.json"
        self.lock = self.directory / "lpd-monitor.lock"

    @contextmanager
    def _transaction(self, write=False):
        import fcntl
        self.directory.mkdir(parents=True, exist_ok=True)
        with self.lock.open("a+b") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            try:
                doc = json.loads(self.path.read_text(encoding="utf-8"))
                if not isinstance(doc, dict):
                    raise ValueError("Invalid monitor state")
            except (FileNotFoundError, ValueError):
                doc = {}
            yield doc
            if write:
                temporary = None
                try:
                    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.directory,
                                            prefix=".lpd-monitor-", delete=False) as out:
                        temporary = Path(out.name)
                        json.dump(doc, out, ensure_ascii=False, separators=(",", ":"))
                    os.replace(temporary, self.path)
                finally:
                    if temporary:
                        temporary.unlink(missing_ok=True)

    @staticmethod
    def _totals(doc):
        return int(doc.get("succeeded", 0)), int(doc.get("failed", 0))

    def configure(self, account, targets, enabled, active, german, notifications, now=None):
        now = time.time() if now is None else now
        key = [account, list(targets)] if enabled and account and targets else None
        with self._transaction(write=True) as doc:
            changed = "generation" not in doc or doc.get("key") != key
            if changed:
                doc.clear()
                doc.update(key=key, generation=uuid4().hex, states={}, succeeded=0, failed=0)
            doc.update(active_at=now if active else 0, german=bool(german), notifications=bool(notifications))
            return doc["generation"], *self._totals(doc), changed

    @staticmethod
    def _foreground_recent(doc, now):
        last = doc.get("active_at", 0)
        return bool(last and 0 <= now - last < FOREGROUND_LEASE)

    def background_request(self, now=None):
        now = time.time() if now is None else now
        with self._transaction() as doc:
            if not doc.get("key") or self._foreground_recent(doc, now):
                return None
            return dict(generation=doc["generation"], targets=tuple(doc["key"][1]),
                        german=doc.get("german", False), notifications=doc.get("notifications", False))

    def observe(self, generation, pages, foreground, now=None):
        now = time.time() if now is None else now
        with self._transaction(write=True) as doc:
            if not doc.get("key") or doc.get("generation") != generation:
                return None
            if not foreground and self._foreground_recent(doc, now):
                return None
            if foreground:
                doc["active_at"] = now
            account, targets = doc["key"]
            states = doc["states"]
            success = failure = 0
            for target, rows in pages.items():
                if target not in targets:
                    continue
                context = (account, target)
                tracker = BuildNoticeTracker()
                if target in states:
                    tracker.context = context
                    tracker.states = {(kind, link): value for kind, link, value in states[target]}
                notice = tracker.observe(context, rows)
                states[target] = [[kind, link, value] for (kind, link), value in tracker.states.items()]
                success += notice.succeeded
                failure += notice.failed
            doc["succeeded"] += success
            doc["failed"] += failure
            return (*self._totals(doc), success, failure)

    def acknowledge(self, generation):
        with self._transaction(write=True) as doc:
            if doc.get("generation") == generation:
                doc["succeeded"] = doc["failed"] = 0
