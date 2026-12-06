"""Mobile sign-in controller; shared core owns both provider protocols."""
from threading import Event, RLock

from PySide6.QtCore import QObject, Property, QThread, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from launchpad_desktop.auth import SERVICE, connect_account, forget_account
from launchpad_desktop.git_discovery import connect_github, forget_github
from launchpad_desktop.launchpad import Cancelled


class SessionStore:
    """Explicit interim memory-only credential store; never writes to disk."""
    def __init__(self):
        self._values = {}
        self._lock = RLock()

    def get_password(self, service, account):
        with self._lock:
            return self._values.get((service, account.casefold()))

    def set_password(self, service, account, value):
        with self._lock:
            self._values[(service, account.casefold())] = value

    def delete_password(self, service, account):
        with self._lock:
            self._values.pop((service, account.casefold()), None)

    def clear(self):
        with self._lock:
            self._values.clear()


class AuthJob(QThread):
    completed = Signal(object, bool, str)
    browserRequested = Signal(object, str, object, object)

    def __init__(self, provider, action, account, token, store, parent):
        super().__init__(parent)
        self.provider, self.action, self.account = provider, action, account
        self._token, self.store = token, store
        self.cancelled = Event()

    def open_browser(self, url):
        ready, result = Event(), []
        self.browserRequested.emit(self, url, ready, result)
        for _ in range(150):
            if self.cancelled.is_set():
                raise Cancelled()
            if ready.wait(0.1):
                return bool(result and result[0])
        return False

    def run(self):
        try:
            if self.provider == "github":
                if self.action == "login":
                    connect_github(self.account, self._token, self.cancelled, self.store)
                else:
                    forget_github(self.account, self.cancelled, self.store)
            elif self.action == "login":
                connect_account(self.account, True, self.cancelled, self.store, self.open_browser)
            else:
                forget_account(self.account, self.store)
            self.completed.emit(self, True, "")
        except Cancelled:
            self.completed.emit(self, False, "Cancelled")
        except Exception as exc:
            status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            self.completed.emit(self, False, "HTTP " + str(status)
                                if str(status).isdigit() else type(exc).__name__)
        finally:
            self._token = ""


class MobileAuth(QObject):
    changed = Signal()
    identityChanged = Signal()

    def __init__(self, workspace, store):
        super().__init__()
        self.workspace, self.store = workspace, store
        self._github = ""
        self._launchpad = ""
        self._error = ""
        self._job = None
        self._workspace_account = workspace.account
        workspace.changed.connect(self._workspace_changed)

    @Property(bool, notify=changed)
    def busy(self):
        return self._job is not None

    @Property(str, notify=changed)
    def githubAccount(self):
        return self._github

    @Property(str, notify=changed)
    def launchpadAccount(self):
        return self._launchpad

    @Property(str, notify=changed)
    def error(self):
        return self._error

    @Slot()
    def _workspace_changed(self):
        account = self.workspace.account
        if account == self._workspace_account:
            return
        self._workspace_account = account
        if self._job and self._job.provider == "launchpad":
            self._job.cancelled.set()
        if self._launchpad:
            self.store.delete_password(SERVICE, self._launchpad)
            self._launchpad = ""
            self.identityChanged.emit()
        self.changed.emit()

    def _start(self, provider, action, account, token=""):
        if self.busy or not account:
            return False
        self._error = ""
        self._job = AuthJob(provider, action, account, token, self.store, self)
        self._job.browserRequested.connect(self._browser)
        self._job.completed.connect(self._receive)
        self._job.finished.connect(self._finished)
        self._job.start()
        self.changed.emit()
        return True

    @Slot(str, str, result=bool)
    def loginGithub(self, account, token):
        if self._github:
            return False
        account = account.strip().casefold()
        if not account or not token.strip():
            return False
        return self._start("github", "login", account, token.strip())

    @Slot(result=bool)
    def loginLaunchpad(self):
        return self._start("launchpad", "login", self.workspace.account)

    @Slot(result=bool)
    def logoutGithub(self):
        return self._start("github", "logout", self._github)

    @Slot(result=bool)
    def logoutLaunchpad(self):
        return self._start("launchpad", "logout", self._launchpad)

    @Slot()
    def cancel(self):
        if self._job:
            self._job.cancelled.set()

    @Slot(object, str, object, object)
    def _browser(self, job, url, ready, result):
        try:
            if job is self._job and not job.cancelled.is_set():
                result.append(QDesktopServices.openUrl(QUrl(url)))
        finally:
            ready.set()

    @Slot(object, bool, str)
    def _receive(self, job, success, error):
        if job is not self._job:
            return
        if job.cancelled.is_set() and job.action == "login":
            # A cancellation arriving just after the core saved a credential must
            # not leave an invisible signed-in session.
            if job.provider == "github":
                forget_github(job.account, Event(), self.store)
            else:
                forget_account(job.account, self.store)
            success, error = False, "Cancelled"
        if success:
            account = job.account if job.action == "login" else ""
            if job.provider == "github":
                self._github = account
            else:
                self._launchpad = account
            self.identityChanged.emit()
        self._error = error
        self.changed.emit()

    @Slot()
    def _finished(self):
        job, self._job = self._job, None
        job.deleteLater()
        self.changed.emit()

    def shutdown(self):
        if self._job:
            self._job.cancelled.set()
            self._job.wait()
        self.store.clear()
