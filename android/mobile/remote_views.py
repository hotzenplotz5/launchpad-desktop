"""Read-only mobile navigation; existing core adapters own all remote calls."""
from dataclasses import dataclass
from threading import Event

from PySide6.QtCore import QObject, Property, QThread, Signal, Slot

from launchpad_desktop.git_discovery import github_branches, github_repositories
from launchpad_desktop.github_actions import actions_page
from launchpad_desktop.launchpad import Cancelled, DetailPage, DetailRow, PAGE_SIZE, list_public_sources, list_public_builds
from launchpad_desktop.recipe_admin import list_project_repositories


@dataclass(frozen=True)
class Request:
    kind: str
    value: str
    view: str
    offset: int = 0


def read_page(request, cancelled):
    """One explicit, bounded public read; no local account implies authentication."""
    kind, value, view, offset = request.kind, request.value, request.view, request.offset
    if cancelled.is_set():
        raise Cancelled()
    if kind == "github_owner" and view == "repositories":
        return github_repositories(value, offset, cancelled)
    if kind == "github" and view == "branches":
        return github_branches(value, offset, cancelled)
    if kind == "github" and view == "workflows":
        return actions_page("workflows", (None, value), offset, cancelled)
    if kind == "project" and view == "repositories":
        return list_project_repositories(value, offset, cancelled)
    if kind == "ppa":
        owner, ppa = value.split("/", 1)
        if view == "builds":
            return list_public_builds(owner, ppa, offset, cancelled)
        if view == "packages":
            page = list_public_sources(owner, ppa, offset, cancelled)
            return DetailPage(value, ("Package", "Version", "Series", "Pocket", "Status"),
                              tuple(DetailRow((r.name, r.version, r.series, r.pocket, r.status))
                                    for r in page.rows), offset, page.has_next, page.description)
    raise ValueError("Unsupported public resource view")


class ReadJob(QThread):
    completed = Signal(object, object, str)

    def __init__(self, request, reader, parent):
        super().__init__(parent)
        self.request = request
        self.reader = reader
        self.cancelled = Event()

    def run(self):
        try:
            page = self.reader(self.request, self.cancelled)
            if not self.cancelled.is_set():
                self.completed.emit(self, page, "")
        except Cancelled:
            pass
        except Exception as exc:
            if not self.cancelled.is_set():
                status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
                error = "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__
                self.completed.emit(self, None, error)


class RemoteViews(QObject):
    changed = Signal()

    def __init__(self, workspace, reader=read_page):
        super().__init__()
        self.workspace = workspace
        self.reader = reader
        self._request = None
        self._pending = None
        self._job = None
        self._page = None
        self._error = ""
        workspace.changed.connect(self.clear)

    @Property(bool, notify=changed)
    def busy(self):
        return self._request is not None and (self._job is not None or self._pending is not None)

    @Property(str, notify=changed)
    def title(self):
        return self._page.title if self._page else (self._request.value if self._request else "")

    @Property(str, notify=changed)
    def summary(self):
        return self._page.summary if self._page else ""

    @Property(str, notify=changed)
    def error(self):
        return self._error

    @Property(bool, notify=changed)
    def loaded(self):
        return self._page is not None

    @Property("QVariantList", notify=changed)
    def rows(self):
        if self._page is None:
            return []
        return [{"heading": row.cells[0] if row.cells else "",
                 "fields": [{"label": label, "value": cell}
                            for label, cell in zip(self._page.headers[1:], row.cells[1:])]}
                for row in self._page.rows]

    @Property(bool, notify=changed)
    def hasNext(self):
        return bool(self._page and self._page.has_next)

    @Property(int, notify=changed)
    def offset(self):
        return self._request.offset if self._request else 0

    @Slot()
    def clear(self):
        self._request = self._pending = self._page = None
        self._error = ""
        if self._job:
            self._job.cancelled.set()
        self.changed.emit()

    @Slot(str, str, str, result=bool)
    def open(self, kind, value, view):
        allowed = {"github_owner": ("repositories",), "github": ("branches", "workflows"),
                   "project": ("repositories",), "ppa": ("packages", "builds")}
        if view not in allowed.get(kind, ()) or not any(
                r["kind"] == kind and r["value"] == value for r in self.workspace.resources):
            return False
        self._submit(Request(kind, value, view))
        return True

    def _submit(self, request):
        self._request = self._pending = request
        self._page = None
        self._error = ""
        if self._job:
            self._job.cancelled.set()
        else:
            self._start_pending()
        self.changed.emit()

    def _start_pending(self):
        if self._pending is None:
            return
        request, self._pending = self._pending, None
        self._job = ReadJob(request, self.reader, self)
        self._job.completed.connect(self._receive)
        self._job.finished.connect(self._finished)
        self._job.start()

    @Slot(object, object, str)
    def _receive(self, job, page, error):
        if job is self._job and not job.cancelled.is_set() and job.request == self._request:
            self._page, self._error = page, error
            self.changed.emit()

    @Slot()
    def _finished(self):
        job, self._job = self._job, None
        job.deleteLater()
        self._start_pending()
        self.changed.emit()

    @Slot()
    def refresh(self):
        if self._request and not self.busy:
            self._submit(self._request)

    @Slot(int)
    def turnPage(self, direction):
        if not self._request or self.busy or direction not in (-1, 1):
            return
        if direction == 1 and not self.hasNext:
            return
        offset = self.offset + direction * PAGE_SIZE
        if offset >= 0:
            self._submit(Request(self._request.kind, self._request.value, self._request.view, offset))

    def shutdown(self):
        self.clear()
        if self._job:
            self._job.wait()
