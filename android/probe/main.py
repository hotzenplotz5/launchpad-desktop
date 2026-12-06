"""LPD.AND.0 diagnostic QML application, not the production mobile UI."""
import os
import sqlite3
import ssl
import sys
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QStandardPaths, QSysInfo, QThread, QTimer, QUrl, Signal, Slot, qInfo
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from launchpad_desktop.project_profiles import profile, resource_entries
from launchpad_desktop.git_discovery import github_repositories
from launchpad_desktop.launchpad import configure_public_cache, list_public_archives


def configure_android_environment():
    import certifi

    # The embedded OpenSSL runtime has no guaranteed desktop CA path.
    # Use the packaged Mozilla roots, never disable verification.
    os.environ["SSL_CERT_FILE"] = certifi.where()
    if ssl.create_default_context().cert_store_stats()["x509_ca"] == 0:
        raise RuntimeError("Android CA bundle is empty")
    cache = Path(QStandardPaths.writableLocation(QStandardPaths.CacheLocation)) / "launchpad"
    cache.mkdir(parents=True, exist_ok=True)
    configure_public_cache(cache)


def core_probe():
    selected = profile("Compatibility probe", repositories=("octocat/Hello-World",))
    if resource_entries(selected) != (("GitHub · octocat/Hello-World", "github", "octocat/Hello-World"),):
        raise RuntimeError("Shared profile contract failed")
    with sqlite3.connect(":memory:") as db:
        if db.execute("SELECT 1").fetchone() != (1,):
            raise RuntimeError("SQLite probe failed")
    if ssl.create_default_context().verify_mode != ssl.CERT_REQUIRED:
        raise RuntimeError("TLS verification is not enabled")
    return "Shared profile / SQLite / TLS context: OK"


class ReadJob(QThread):
    result = Signal(str)

    def __init__(self, service, parent):
        super().__init__(parent)
        self.service = service

    def run(self):
        if self.service == "launchpad":
            try:
                archives = list_public_archives("hotzenplotz5", Event())
                if not archives:
                    raise RuntimeError("Empty public Launchpad result")
                qInfo(f"LPD_AND_LAUNCHPAD_READ_OK count={len(archives)}")
                self.result.emit(f"Launchpad public read: {len(archives)} PPAs")
            except Exception as exc:
                qInfo("LPD_AND_LAUNCHPAD_READ_FAILED " + type(exc).__name__)
                self.result.emit("Launchpad read failed: " + type(exc).__name__)
            return
        try:
            page = github_repositories("octocat", 0, Event())
            if not page.rows:
                raise RuntimeError("Empty public GitHub result")
            qInfo(f"LPD_AND_GITHUB_READ_OK count={len(page.rows)}")
            self.result.emit(f"GitHub public read: {len(page.rows)} repositories")
        except Exception as exc:
            qInfo("LPD_AND_GITHUB_READ_FAILED " + type(exc).__name__)
            self.result.emit("GitHub read failed: " + type(exc).__name__)


class Probe(QObject):
    status = Signal(str)
    launchpadStatus = Signal(str)

    def __init__(self):
        super().__init__()
        self.job = None
        self.launchpad_job = None

    @Slot()
    def readGithub(self):
        if self.job is not None and self.job.isRunning():
            return
        self.job = ReadJob("github", self)
        self.job.result.connect(self.status)
        self.job.start()

    @Slot()
    def readLaunchpad(self):
        if self.launchpad_job is not None and self.launchpad_job.isRunning():
            return
        self.launchpad_job = ReadJob("launchpad", self)
        self.launchpad_job.result.connect(self.launchpadStatus)
        self.launchpad_job.start()


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Launchpad Mobile Evaluation")
    android = QSysInfo.productType() == "android"
    if android:
        configure_android_environment()
    engine = QQmlApplicationEngine()
    probe = Probe()
    result = core_probe()
    engine.rootContext().setContextProperty("probeResult", result)
    engine.rootContext().setContextProperty("probe", probe)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("Main.qml"))))
    if not engine.rootObjects():
        return 1
    qInfo("LPD_AND_QML_START_OK")
    qInfo("LPD_AND_CORE_SQLITE_TLS_OK")
    print("LPD_AND_QML_START_OK", flush=True)
    print(result, flush=True)
    if "--smoke" in sys.argv:
        QTimer.singleShot(100, app.quit)
    elif android:
        QTimer.singleShot(1000, probe.readGithub)
        QTimer.singleShot(1000, probe.readLaunchpad)
    code = app.exec()
    if probe.job is not None:
        probe.job.wait()
    if probe.launchpad_job is not None:
        probe.launchpad_job.wait()
    return code


if __name__ == "__main__":
    sys.exit(main())
