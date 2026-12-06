"""Opt-in foreground polling using the common build reader and transition tracker."""
from threading import Event
from PySide6.QtCore import QObject, Property, QThread, QTimer, Qt, Signal, Slot
from launchpad_desktop.build_notices import BuildNoticeTracker
from launchpad_desktop.launchpad import list_public_builds, Cancelled


def targets_for(workspace):
    return tuple(dict.fromkeys(r["value"] for r in workspace.resources if r["kind"] == "ppa"))


class PollJob(QThread):
    received = Signal(object, object)

    def __init__(self, targets, reader, parent):
        super().__init__(parent)
        self.targets, self.reader, self.cancelled = targets, reader, Event()

    def run(self):
        pages = {}
        for target in self.targets:
            if self.cancelled.is_set():
                return
            owner, ppa = target.split("/", 1)
            try:
                pages[target] = self.reader(owner, ppa, 0, self.cancelled).rows
            except Cancelled:
                return
            except Exception:
                continue  # Failed reads are not observed transitions.
        if not self.cancelled.is_set():
            self.received.emit(self, pages)


class BuildMonitor(QObject):
    changed = Signal()

    def __init__(self, workspace, settings, reader=list_public_builds):
        super().__init__()
        self.workspace, self.settings, self.reader = workspace, settings, reader
        self._enabled = settings.value("mobile/monitor_builds", False, type=bool)
        self._active = False
        self._job = None
        self._targets = ()
        self._trackers = {}
        self._succeeded = self._failed = self._unavailable = 0
        self._timer = QTimer(self)
        self._timer.setInterval(120_000)
        self._timer.timeout.connect(self.poll)
        workspace.changed.connect(self.reset)
        self.reset()

    @Property(bool, notify=changed)
    def enabled(self):
        return self._enabled

    @Property(int, notify=changed)
    def succeeded(self):
        return self._succeeded

    @Property(int, notify=changed)
    def failed(self):
        return self._failed

    @Property(int, notify=changed)
    def unavailable(self):
        return self._unavailable

    @Property(int, notify=changed)
    def targetCount(self):
        return len(self._targets)

    @Slot(bool)
    def setEnabled(self, value):
        if self._enabled != value:
            self._enabled = value
            self.settings.setValue("mobile/monitor_builds", value)
            self.reset()

    @Slot()
    def acknowledge(self):
        self._succeeded = self._failed = 0
        self.changed.emit()

    @Slot()
    def reset(self):
        self._targets = targets_for(self.workspace)
        self._trackers.clear()
        self._succeeded = self._failed = self._unavailable = 0
        self._cancel()
        self._schedule()
        self.changed.emit()

    @Slot(Qt.ApplicationState)
    def applicationStateChanged(self, state):
        self._active = state == Qt.ApplicationState.ApplicationActive
        if not self._active:
            self._cancel()
        self._schedule()

    def _cancel(self):
        if self._job is not None:
            self._job.cancelled.set()

    def _schedule(self):
        self._timer.stop()
        if self._enabled and self._active and self._targets:
            self._timer.start()
            self.poll()

    @Slot()
    def poll(self):
        if not self._enabled or not self._active or not self._targets or self._job is not None:
            return
        self._job = PollJob(self._targets, self.reader, self)
        self._job.received.connect(self._receive)
        self._job.finished.connect(self._finished)
        self._job.start()

    @Slot(object, object)
    def _receive(self, job, pages):
        if job is not self._job or job.cancelled.is_set() or not self._active or not self._enabled:
            return
        self._unavailable = len(job.targets) - len(pages)
        for target, rows in pages.items():
            tracker = self._trackers.setdefault(target, BuildNoticeTracker())
            notice = tracker.observe((self.workspace.account, target), rows)
            self._succeeded += notice.succeeded
            self._failed += notice.failed
        self.changed.emit()

    @Slot()
    def _finished(self):
        job, self._job = self._job, None
        cancelled = job.cancelled.is_set()
        job.deleteLater()
        if cancelled and self._active and self._enabled:
            self.poll()

    def shutdown(self):
        self._active = False
        self._timer.stop()
        self._cancel()
        if self._job is not None:
            self._job.wait()
