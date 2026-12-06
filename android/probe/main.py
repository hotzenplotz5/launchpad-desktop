"""LPD.AND.0 diagnostic QML application, not the production mobile UI."""
import sqlite3
import ssl
import sys
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QSysInfo, QThread, QTimer, QUrl, Signal, Slot, qInfo
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from launchpad_desktop.project_profiles import profile, resource_entries
from launchpad_desktop.git_discovery import github_repositories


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

    def run(self):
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

    def __init__(self):
        super().__init__()
        self.job = None

    @Slot()
    def readGithub(self):
        if self.job is not None and self.job.isRunning():
            return
        self.job = ReadJob(self)
        self.job.result.connect(self.status)
        self.job.start()


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Launchpad Mobile Evaluation")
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
    elif QSysInfo.productType() == "android":
        QTimer.singleShot(1000, probe.readGithub)
    code = app.exec()
    if probe.job is not None:
        probe.job.wait()
    return code


if __name__ == "__main__":
    sys.exit(main())
