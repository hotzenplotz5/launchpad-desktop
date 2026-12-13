"""Android update discovery and explicit installation using existing GitHub adapters."""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from zipfile import ZipFile
import json
import os
import re
import time

from PySide6.QtCore import QObject, Property, QThread, QTimer, Qt, Signal, Slot

from launchpad_desktop.git_discovery import _github_get, _github_token
from launchpad_desktop.launchpad import Cancelled
from launchpad_desktop.updates import ROOT, artifact_identity, check_due
from launchpad_desktop.update_download import MAX_SETUP, check, fetch_artifact

MOBILE_WORKFLOW_ID = 443058416
VERSION_BASE = 100000
ABIS = ("arm64-v8a", "x86_64")


@dataclass(frozen=True)
class MobileBuild:
    head: str
    abi: str
    run_number: int

    @property
    def version_code(self):
        return VERSION_BASE + self.run_number


@dataclass(frozen=True)
class MobileUpdate:
    build: MobileBuild
    run_id: int
    artifact_id: int
    digest: str
    expires_at: datetime

    @property
    def filename(self):
        return f"LaunchpadMobile-0.1-{self.build.abi}-{self.build.head}-signed-test.apk"


def read_build(directory):
    try:
        info = json.loads((Path(directory) / "build-info.json").read_text(encoding="utf-8"))
        head, abi, number = info["commit"], info["abi"], info["run_number"]
        if (not isinstance(head, str) or not re.fullmatch(r"[a-f0-9]{40}", head)
                or abi not in ABIS or type(number) is not int or not 0 < number < 2000000000 - VERSION_BASE):
            return None
        return MobileBuild(head, abi, number)
    except (OSError, KeyError, ValueError, TypeError):
        return None


def reviewed_artifact(row, installed, now):
    identity = artifact_identity(row, now)
    if identity is None:
        return None
    rid, head, expires = identity
    if row["name"] != f"launchpad-mobile-{installed.abi}-{head}" or head == installed.head:
        return None
    digest, size = row.get("digest"), row.get("size_in_bytes")
    if (not isinstance(digest, str) or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest)
            or type(size) is not int or not 0 < size <= MAX_SETUP):
        return None
    return rid, head, expires, row["id"], digest


def _run_identity(run, rid, head, installed):
    number = run.get("run_number")
    return (run.get("id") == rid and run.get("workflow_id") == MOBILE_WORKFLOW_ID
            and run.get("head_sha") == head and run.get("head_branch") == "main"
            and run.get("status") == "completed"
            and type(number) is int and installed.run_number < number < 2000000000 - VERSION_BASE)


def eligible_run(run, rid, head, installed, *, jobs=None):
    if not _run_identity(run, rid, head, installed):
        return False
    if run.get("conclusion") == "success":
        return True
    # Narrow exception: the shared host regressions and phone APK passed;
    # only the unrelated x86_64 build failed, preventing its emulator job.
    # Do not accept cancelled/running runs, host failures or an x86 APK
    # without its existing successful-workflow requirement.
    if run.get("conclusion") != "failure" or installed.abi != "arm64-v8a":
        return False
    expected = {"mobile-workspace": "success",
                "android-mobile (aarch64, arm64-v8a)": "success",
                "android-mobile (x86_64, x86_64)": "failure",
                "emulator": "skipped"}
    if not isinstance(jobs, dict) or jobs.get("total_count") != len(expected):
        return False
    rows = jobs.get("jobs")
    if not isinstance(rows, list) or len(rows) != len(expected):
        return False
    seen = set()
    for job in rows:
        if not isinstance(job, dict):
            return False
        name = job.get("name")
        if (not isinstance(name, str) or name in seen or name not in expected
                or job.get("run_id") != rid or job.get("head_sha") != head
                or job.get("status") != "completed"
                or job.get("conclusion") != expected[name]):
            return False
        seen.add(name)
    return seen == set(expected)


def _verified_run(run, rid, head, installed, cancelled, token):
    if eligible_run(run, rid, head, installed):
        return True
    if (not _run_identity(run, rid, head, installed)
            or run.get("conclusion") != "failure" or installed.abi != "arm64-v8a"):
        return False
    # Latest jobs include successful jobs retained by GitHub on partial
    # reruns. Verify run/commit identity, not equality of attempt numbers.
    jobs, _ = _github_get(ROOT + f"/actions/runs/{rid}/jobs", cancelled,
                          {"per_page": 100, "filter": "latest"}, token)
    return eligible_run(run, rid, head, installed, jobs=jobs)


def discover_update(owner, installed, cancelled, now=None):
    token = _github_token(owner)
    now = now or datetime.now(timezone.utc)
    listing, _ = _github_get(ROOT + "/actions/artifacts", cancelled, {"per_page": 100}, token)
    rows = listing.get("artifacts")
    if not isinstance(rows, list):
        raise ValueError("Invalid artifact list")
    options = [item for row in rows if (item := reviewed_artifact(row, installed, now))]
    found = []
    # GitHub run IDs establish a bounded newest-first lookup order, but
    # run_number (not ID, artifact order or commit timestamp) is the version.
    for rid, head, expires, aid, digest in sorted(options, key=lambda x: (x[0], x[3]), reverse=True)[:5]:
        run, _ = _github_get(ROOT + f"/actions/runs/{rid}", cancelled, token=token)
        if _verified_run(run, rid, head, installed, cancelled, token):
            found.append(MobileUpdate(MobileBuild(head, installed.abi, run["run_number"]), rid, aid, digest, expires))
    return max(found, key=lambda x: (x.build.run_number, x.artifact_id), default=None)


def extract_apk(archive, filename, destination, cancelled):
    with ZipFile(archive) as source:
        entries = source.infolist()
        if (len(entries) != 1 or entries[0].filename != filename
                or not 0 < entries[0].file_size <= MAX_SETUP):
            raise ValueError("Expected maintainer-signed APK")
        with source.open(entries[0]) as inp, destination.open("xb") as out:
            count = 0
            while chunk := inp.read(65536):
                check(cancelled)
                count += len(chunk)
                if count > MAX_SETUP:
                    raise ValueError("APK exceeds limit")
                out.write(chunk)
            if count != entries[0].file_size:
                raise ValueError("Incomplete APK")
    check(cancelled)


def download_update(owner, installed, selected, bridge, cancelled, now=None, *, https_context=None):
    now = now or datetime.now(timezone.utc)
    if selected.expires_at <= now or selected.build.abi != installed.abi:
        raise ValueError("Update expired or wrong ABI")
    token = _github_token(owner)
    run, _ = _github_get(ROOT + f"/actions/runs/{selected.run_id}", cancelled, token=token)
    if (not _verified_run(run, selected.run_id, selected.build.head, installed, cancelled, token)
            or run["run_number"] != selected.build.run_number):
        raise ValueError("Update run no longer eligible")
    listing, _ = _github_get(ROOT + f"/actions/runs/{selected.run_id}/artifacts",
                             cancelled, {"per_page": 100}, token)
    expected = (selected.run_id, selected.build.head, selected.expires_at, selected.artifact_id, selected.digest)
    if sum(reviewed_artifact(row, installed, now) == expected for row in listing["artifacts"]) != 1:
        raise ValueError("Artifact identity changed")
    directory = Path(bridge.directory())
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="download-", dir=directory) as work:
        archive, apk = Path(work) / "artifact.zip", Path(work) / "candidate.apk"
        options = {"https_context": https_context} if https_context is not None else {}
        actual = fetch_artifact(selected.artifact_id, token, archive, MAX_SETUP, cancelled, **options)
        if "sha256:" + actual != selected.digest:
            raise ValueError("Artifact SHA-256 mismatch")
        extract_apk(archive, selected.filename, apk, cancelled)
        bridge.validate(str(apk), selected.build.version_code)
        check(cancelled)
        os.replace(apk, directory / "ready.apk")
    return selected


class AndroidInstaller:
    @staticmethod
    def _bridge():
        from jnius import autoclass
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        if activity is None:
            raise RuntimeError("Activity unavailable")
        return autoclass("org.kivy.android.LpdUpdateInstaller"), activity

    def directory(self):
        bridge, activity = self._bridge()
        return bridge.directory(activity)

    def validate(self, path, version_code):
        bridge, activity = self._bridge()
        if not bridge.validate(activity, path, version_code):
            raise ValueError("APK package, version or signer mismatch")

    def install(self, version_code):
        bridge, activity = self._bridge()
        return bridge.install(activity, version_code)

    def settings(self):
        bridge, activity = self._bridge()
        bridge.openSettings(activity)


class UpdateJob(QThread):
    completed = Signal(object, object, str)

    def __init__(self, owner, installed, selected, operation, bridge, parent, *, https_context=None):
        super().__init__(parent)
        self.owner, self.installed, self.selected = owner, installed, selected
        self.operation, self.bridge, self.cancelled = operation, bridge, Event()
        self.https_context = https_context

    def run(self):
        try:
            if self.operation == "check":
                result = discover_update(self.owner, self.installed, self.cancelled)
            elif self.operation == "download":
                result = download_update(self.owner, self.installed, self.selected, self.bridge,
                                         self.cancelled, https_context=self.https_context)
            else:
                check(self.cancelled)
                result = self.bridge.install(self.selected.build.version_code)
            if not self.cancelled.is_set():
                self.completed.emit(self, result, "")
        except Cancelled:
            pass
        except Exception as exc:
            status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            self.completed.emit(self, None, "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__)


class MobileUpdates(QObject):
    changed = Signal()

    def __init__(self, auth, settings, installed=None, bridge=None, *, https_context=None):
        super().__init__()
        self.auth, self.settings, self.installed, self.bridge = auth, settings, installed, bridge
        self.https_context = https_context
        self._job = self._selected = None
        self._ready = False
        self._owner = auth.githubAccount
        self._status, self._error = "", ""
        self._automatic = settings.value("mobile/updates_automatic", True, type=bool)
        self._active = False
        self._timer = QTimer(self)
        self._timer.setInterval(30000)
        self._timer.timeout.connect(self.tick)
        auth.identityChanged.connect(self.identityChanged)

    @Property(bool, constant=True)
    def supported(self):
        return self.installed is not None and self.bridge is not None

    @Property(bool, notify=changed)
    def busy(self):
        return self._job is not None

    @Property(bool, notify=changed)
    def automatic(self):
        return self._automatic

    @Property(bool, notify=changed)
    def ready(self):
        return self._ready

    @Property(str, notify=changed)
    def status(self):
        return self._status

    @Property(str, notify=changed)
    def error(self):
        return self._error

    @Property(str, notify=changed)
    def candidate(self):
        return (f"{self._selected.build.head[:12]} · #{self._selected.build.run_number}"
                if self._selected else "")

    @Property(str, constant=True)
    def installedVersion(self):
        return f"#{self.installed.run_number}" if self.installed else ""

    @Slot(bool)
    def setAutomatic(self, value):
        self._automatic = value
        self.settings.setValue("mobile/updates_automatic", value)
        self.changed.emit()
        self.tick()

    @Slot(Qt.ApplicationState)
    def applicationStateChanged(self, state):
        self._active = state == Qt.ApplicationState.ApplicationActive
        if self.supported and self._active:
            self._timer.start()
            self.tick()
        else:
            self._timer.stop()

    @Slot()
    def identityChanged(self):
        owner = self.auth.githubAccount
        if self._owner == owner:
            return
        if self._job:
            self._job.cancelled.set()
        self._owner = owner
        self._selected, self._ready = None, False
        self._status = self._error = ""
        self.changed.emit()
        self.tick()

    @Slot()
    def tick(self):
        if (self.supported and self._active and self._automatic and self._owner
                and not self.busy and not self._ready and self._selected is None):
            last = self.settings.value("mobile/updates_last/" + self._owner, 0, type=int)
            if check_due(last, int(time.time())):
                self.checkNow()

    def _start(self, operation):
        if not self.supported or self.busy or not self._owner:
            return
        self._status, self._error = operation, ""
        self._job = UpdateJob(self._owner, self.installed, self._selected, operation, self.bridge, self,
                              https_context=self.https_context)
        self._job.completed.connect(self._receive)
        self._job.finished.connect(self._finished)
        self._job.start()
        self.changed.emit()

    @Slot()
    def checkNow(self):
        if self.busy:
            return
        if not self.supported:
            self._status, self._error = "unsupported", ""
            self.changed.emit()
            return
        if not self._owner:
            self._status = ("store-unavailable" if self.auth.storeState == "unavailable"
                            else "login-required")
            self._error = ""
            self.changed.emit()
            return
        self._selected, self._ready = None, False
        self.settings.setValue("mobile/updates_last/" + self._owner, int(time.time()))
        self._start("check")

    @Slot()
    def download(self):
        if self._selected and not self._ready:
            self._start("download")

    @Slot()
    def install(self):
        if self._selected and self._ready:
            self._start("install")

    @Slot()
    def settingsPage(self):
        if self.supported and self._ready:
            try:
                self.bridge.settings()
            except Exception:
                self._error = "SettingsUnavailable"
                self.changed.emit()

    @Slot()
    def cancel(self):
        if self._job and self._job.operation != "install":
            self._job.cancelled.set()
            self._status = "cancelled"
            self.changed.emit()

    @Slot(object, object, str)
    def _receive(self, job, result, error):
        if job is not self._job or job.cancelled.is_set() or job.owner != self._owner:
            return
        self._error = error
        if error:
            self._status = "error"
        elif job.operation == "check":
            self._selected = result
            self._status = "available" if result else "current"
        elif job.operation == "download":
            self._ready = True
            self._status = "ready"
        else:
            self._status = str(result)
        self.changed.emit()

    @Slot()
    def _finished(self):
        job, self._job = self._job, None
        job.deleteLater()
        self.changed.emit()

    def shutdown(self):
        self._timer.stop()
        if self._job:
            self._job.cancelled.set()
            self._job.wait()
