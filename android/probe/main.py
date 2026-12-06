"""LPD.AND.0 diagnostic QML application, not the production mobile UI."""
import os
import sqlite3
import ssl
import sys
from pathlib import Path
from threading import Event
from urllib.error import URLError

from PySide6.QtCore import QObject, QStandardPaths, QSysInfo, QThread, QTimer, QUrl, Signal, Slot, qInfo
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from launchpad_desktop.project_profiles import profile, resource_entries
from launchpad_desktop.git_discovery import github_repositories
from launchpad_desktop.launchpad import configure_public_cache, list_public_archives
from verified_https import android_system_ca_directory, https_proxy_configured, install_verified_opener, verified_context


def failure_code(exc):
    # No exception messages, request URLs, response bodies or credentials.
    reason = exc.reason if isinstance(exc, URLError) else exc
    details = [type(exc).__name__, type(reason).__name__]
    for attr in ("errno", "verify_code", "code"):
        value = getattr(reason, attr, None)
        if isinstance(value, int):
            details.append(f"{attr}={value}")
    return " ".join(details)


def configure_android_environment():
    qInfo("LPD_AND_CA_INIT")
    # Explicit asset path: independent of importlib.resources in p4a's
    # bytecode-only site-packages bundle.
    cafile = Path(__file__).resolve().with_name("ca-bundle.pem")
    if not cafile.is_file():
        qInfo("LPD_AND_CA_ASSET_MISSING")
        raise FileNotFoundError("Bundled CA asset missing")
    os.environ["SSL_CERT_FILE"] = str(cafile)
    system_directory = android_system_ca_directory()
    context, roots = verified_context(cafile, system_directory)
    qInfo(f"LPD_AND_CA_OK count={roots}")
    qInfo(f"LPD_AND_HTTPS_CONTEXT_OK roots={context.cert_store_stats()['x509_ca']} "
          f"default_roots={ssl.create_default_context().cert_store_stats()['x509_ca']} "
          f"system_roots_available={int(system_directory is not None)} "
          f"proxy_configured={int(https_proxy_configured())}")
    install_verified_opener(context)
    location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
    if not location:
        raise RuntimeError("Android cache location unavailable")
    cache = Path(location) / "launchpad"
    cache.mkdir(parents=True, exist_ok=True)
    configure_public_cache(cache)
    qInfo("LPD_AND_CACHE_OK")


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
                # httplib2 uses its own CA-file default, independent of SSL_CERT_FILE.
                if QSysInfo.productType() == "android":
                    import httplib2
                    httplib2.CA_CERTS = os.environ["SSL_CERT_FILE"]
                archives = list_public_archives("hotzenplotz5", Event())
                if not archives:
                    raise RuntimeError("Empty public Launchpad result")
                qInfo(f"LPD_AND_LAUNCHPAD_READ_OK count={len(archives)}")
                self.result.emit(f"Launchpad public read: {len(archives)} PPAs")
            except Exception as exc:
                qInfo("LPD_AND_LAUNCHPAD_READ_FAILED " + failure_code(exc))
                self.result.emit("Launchpad read failed: " + type(exc).__name__)
            return
        try:
            page = github_repositories("octocat", 0, Event())
            if not page.rows:
                raise RuntimeError("Empty public GitHub result")
            qInfo(f"LPD_AND_GITHUB_READ_OK count={len(page.rows)}")
            self.result.emit(f"GitHub public read: {len(page.rows)} repositories")
        except Exception as exc:
            qInfo("LPD_AND_GITHUB_READ_FAILED " + failure_code(exc))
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
    qInfo("LPD_AND_PYTHON_START")
    if android:
        try:
            configure_android_environment()
        except Exception as exc:
            qInfo("LPD_AND_ENV_FAILED " + failure_code(exc))
            return 1
    engine = QQmlApplicationEngine()
    probe = Probe()
    try:
        result = core_probe()
    except Exception as exc:
        qInfo("LPD_AND_CORE_FAILED " + failure_code(exc))
        return 1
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
