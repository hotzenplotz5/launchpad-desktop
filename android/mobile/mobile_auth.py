"""Mobile sign-in controller; shared core owns both provider protocols."""
from socket import gaierror
from threading import Event, RLock

from PySide6.QtCore import QObject, Property, QThread, QUrl, Signal, Slot, qInfo
from PySide6.QtGui import QDesktopServices

from launchpad_desktop.auth import SERVICE, connect_account, forget_account
from launchpad_desktop.git_discovery import GITHUB_SERVICE, _verified_token, connect_github, forget_github
from launchpad_desktop.launchpad import Cancelled


class SessionStore:
    """Host/session-only credential store; never writes to disk."""
    persistent = False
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

    close = clear


def auth_error(exc):
    """Fixed diagnostic categories only; never expose URLs, tokens or exception text."""
    seen = set()
    pending = [exc]
    while pending and len(seen) < 8:
        cause = pending.pop(0)
        if not isinstance(cause, BaseException) or id(cause) in seen:
            continue
        seen.add(id(cause))
        if isinstance(cause, gaierror) or type(cause).__name__ == "ServerNotFoundError":
            return "gaierror"
        if type(cause).__name__ == "IncompleteRead":
            return "IncompleteRead"
        pending.extend((cause.__cause__, cause.__context__, getattr(cause, "reason", None)))
    status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
    return "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__


class AuthJob(QThread):
    completed = Signal(object, bool, str)
    browserRequested = Signal(object, str, object, object)

    def __init__(self, provider, action, account, token, store, parent):
        super().__init__(parent)
        self.provider, self.action, self.account = provider, action, account
        self._token, self.store = token, store
        self.cancelled = Event()
        self._stage = "start"

    def _record_stage(self, stage):
        self._stage = stage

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
            success = True
            if self.provider == "store":
                phase = self.store.probe()
                if phase in ("WRITTEN", "RESTORED_AND_REMOVED"):
                    qInfo("LPD_AND_MOBILE_KEYSTORE_" + phase)
                qInfo("LPD_AND_MOBILE_KEYSTORE_READY")
            elif self.provider == "github":
                if self.action == "login":
                    connect_github(self.account, self._token, self.cancelled, self.store)
                elif self.action == "restore":
                    _verified_token(self.account, self.cancelled)
                else:
                    if self.store.persistent:
                        self.store.delete_password(GITHUB_SERVICE, self.account)
                    else:
                        forget_github(self.account, self.cancelled, self.store)
            elif self.action in ("login", "restore"):
                success = connect_account(self.account, self.action == "login", self.cancelled,
                                          self.store, self.open_browser, progress=self._record_stage)
            else:
                if self.store.persistent:
                    self.store.delete_password(SERVICE, self.account)
                else:
                    forget_account(self.account, self.store)
            self.completed.emit(self, success, "")
        except Cancelled:
            self.completed.emit(self, False, "Cancelled")
        except Exception as exc:
            if self.provider == "store":
                cause = exc
                classes = []
                while cause is not None and len(classes) < 4:
                    classes.append(type(cause).__name__)
                    cause = cause.__cause__
                qInfo("LPD_AND_MOBILE_KEYSTORE_FAILED " + "/".join(classes))
            category = auth_error(exc)
            # Fixed provider/action/stage/category only; no account or URL.
            qInfo("LPD_AND_MOBILE_AUTH_FAILED " + self.provider + " " + self.action
                  + " " + self._stage + " " + category)
            self.completed.emit(self, False, category)
        finally:
            self._token = ""


class MobileAuth(QObject):
    changed = Signal()
    identityChanged = Signal()

    def __init__(self, workspace, store):
        super().__init__()
        self.workspace, self.store = workspace, store
        self._github = ""
        self._github_saved = workspace.settings.value("mobile/github_account", "", type=str) if store.persistent else ""
        self._launchpad = ""
        self._errors = {}
        self._store_state = "checking" if store.persistent else "session"
        self._pending = []
        self._job = None
        self._workspace_account = workspace.account
        self._opening_for_login = False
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
    def githubStoredAccount(self):
        return self._github_saved or self._github

    @Property(str, notify=changed)
    def storeState(self):
        return self._store_state

    @Property(str, notify=changed)
    def githubError(self):
        return self._errors.get("github", "")

    @Property(str, notify=changed)
    def launchpadError(self):
        return self._errors.get("launchpad", "")

    @Property(str, notify=changed)
    def error(self):
        return " · ".join(provider + ": " + error for provider, error in self._errors.items() if error)

    @Slot()
    def restore(self):
        if self.store.persistent:
            self._pending.append(("store", "probe", "local"))
            if self._github_saved:
                self._pending.append(("github", "restore", self._github_saved))
            if self.workspace.account:
                self._pending.append(("launchpad", "restore", self.workspace.account))
            self._next()

    def _next(self):
        if not self.busy and self._pending:
            provider, action, account = self._pending.pop(0)
            self._start(provider, action, account)

    @Slot()
    def _workspace_changed(self):
        account = self.workspace.account
        if account == self._workspace_account:
            return
        self._workspace_account = account
        if self._job and self._job.provider == "launchpad":
            self._job.cancelled.set()
        if self._launchpad:
            self._launchpad = ""
            self.identityChanged.emit()
        self._pending = [item for item in self._pending if item[0] != "launchpad"]
        if account and not self._opening_for_login:
            self._pending.append(("launchpad", "restore", account))
        self._errors.pop("launchpad", None)
        self._next()
        self.changed.emit()

    def _start(self, provider, action, account, token=""):
        if self.busy or not account:
            return False
        self._errors.pop(provider, None)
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
        if self._github_saved and self._github_saved != account:
            return False
        if not account or not token.strip():
            return False
        return self._start("github", "login", account, token.strip())

    @Slot(result=bool)
    def retryGithub(self):
        if self._github or not self._github_saved:
            return False
        return self._start("github", "restore", self._github_saved)

    @Slot(result=bool)
    def retryStore(self):
        if not self.store.persistent:
            return False
        return self._start("store", "probe", "local")

    @Slot(str, result=bool)
    def loginLaunchpadAccount(self, account):
        if self.busy:
            return False
        # Workspace.changed is synchronous; suppress its automatic restore
        # for this explicit login so a second job cannot consume the click.
        self._opening_for_login = True
        try:
            if not self.workspace.openWorkspace(account):
                return False
        finally:
            self._opening_for_login = False
        if self._launchpad == self.workspace.account:
            return True
        return self._start("launchpad", "login", self.workspace.account)

    @Slot(result=bool)
    def loginLaunchpad(self):
        return self.loginLaunchpadAccount(self.workspace.account)

    @Slot(result=bool)
    def logoutGithub(self):
        return self._start("github", "logout", self.githubStoredAccount)

    @Slot(result=bool)
    def logoutLaunchpad(self):
        return self._start("launchpad", "logout", self.workspace.account)

    @Slot()
    def cancel(self):
        if self._job:
            self._job.cancelled.set()
        self._pending.clear()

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
        if job.provider == "launchpad" and job.account != self.workspace.account:
            return
        if job.provider == "store":
            self._store_state = "ready" if success else "unavailable"
        elif success:
            account = "" if job.action == "logout" else job.account
            if job.provider == "github":
                self._github = account
                self._github_saved = account
                if self.store.persistent:
                    self.workspace.settings.setValue("mobile/github_account", account)
            else:
                self._launchpad = account
            self.identityChanged.emit()
        self._errors[job.provider] = error
        self.changed.emit()

    @Slot()
    def _finished(self):
        job, self._job = self._job, None
        job.deleteLater()
        self._next()
        self.changed.emit()

    def shutdown(self):
        if self._job:
            self._job.cancelled.set()
            self._job.wait()
        self.store.close()
