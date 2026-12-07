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


class AndroidBuildNotifications:
    """Native notification bridge; no extra polling or background service."""

    @staticmethod
    def _bridge():
        from jnius import autoclass
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        if activity is None:
            raise RuntimeError("Activity unavailable")
        return autoclass("org.kivy.android.LpdBuildNotifications"), activity

    def available(self):
        bridge, activity = self._bridge()
        return bool(bridge.available(activity))

    def request(self):
        bridge, activity = self._bridge()
        bridge.requestPermission(activity)

    def settings(self):
        bridge, activity = self._bridge()
        bridge.openSettings(activity)

    def post(self, succeeded, failed, german):
        bridge, activity = self._bridge()
        return bool(bridge.post(activity, succeeded, failed, german))

    def clear(self):
        bridge, activity = self._bridge()
        bridge.clear(activity)


class BuildMonitor(QObject):
    changed = Signal()

    def __init__(self, workspace, settings, reader=list_public_builds, notifier=None):
        super().__init__()
        self.workspace, self.settings, self.reader = workspace, settings, reader
        self._enabled = settings.value("mobile/monitor_builds", False, type=bool)
        self._notifier = notifier
        self._notifications = settings.value("mobile/native_notifications", False, type=bool)
        self._notification_state = "off"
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

    @Property(bool, constant=True)
    def notificationsSupported(self):
        return self._notifier is not None

    @Property(bool, notify=changed)
    def notificationsEnabled(self):
        return self._notifications

    @Property(str, notify=changed)
    def notificationState(self):
        return self._notification_state

    def _refresh_notification_state(self):
        if not self._notifications or not self._enabled or self._notifier is None:
            self._notification_state = "off"
            return False
        try:
            allowed = self._notifier.available()
            self._notification_state = "allowed" if allowed else "blocked"
            return allowed
        except Exception:
            self._notification_state = "error"
            return False

    def _clear_notification(self):
        if self._notifier is not None and self._notifications:
            try:
                self._notifier.clear()
            except Exception:
                self._notification_state = "error"

    @Slot(bool)
    def setNotificationsEnabled(self, value):
        if self._notifier is None or value == self._notifications:
            return
        if not value:
            self._clear_notification()
        self._notifications = value
        self.settings.setValue("mobile/native_notifications", value)
        if value and self._enabled and not self._refresh_notification_state():
            try:
                self._notifier.request()
            except Exception:
                self._notification_state = "error"
        else:
            self._refresh_notification_state()
        self.changed.emit()

    @Slot()
    def openNotificationSettings(self):
        if self._notifier is not None and self._notifications:
            try:
                self._notifier.settings()
            except Exception:
                self._notification_state = "error"
            self.changed.emit()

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
        self._clear_notification()
        self._succeeded = self._failed = 0
        self.changed.emit()

    @Slot()
    def reset(self):
        self._clear_notification()
        self._refresh_notification_state()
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
        elif self._notifications:
            self._refresh_notification_state()
            self.changed.emit()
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
        before = (self._succeeded, self._failed)
        for target, rows in pages.items():
            tracker = self._trackers.setdefault(target, BuildNoticeTracker())
            notice = tracker.observe((self.workspace.account, target), rows)
            self._succeeded += notice.succeeded
            self._failed += notice.failed
        if self._notifications and before != (self._succeeded, self._failed):
            if self._refresh_notification_state():
                try:
                    if not self._notifier.post(self._succeeded, self._failed, self.workspace.language == "de"):
                        self._notification_state = "blocked"
                except Exception:
                    self._notification_state = "error"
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
