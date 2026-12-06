"""Independent native mobile composition root; local workspace slice."""
import os
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, QSysInfo, QTimer, QUrl, qInfo
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from workspace import Workspace
from build_monitor import BuildMonitor
from remote_views import RemoteViews
from mobile_auth import MobileAuth, SessionStore
from android_credentials import AndroidCredentialStore
from launchpad_desktop.auth import configure_credential_store
from launchpad_desktop.cache import Cache


def configure_android():
    # Use the same verified TLS helpers and bundled CA as the accepted probe.
    import httplib2
    from launchpad_desktop.launchpad import configure_public_cache
    from verified_https import android_system_ca_directory, install_verified_opener, verified_context

    cafile = Path(__file__).resolve().with_name("ca-bundle.pem")
    os.environ["SSL_CERT_FILE"] = str(cafile)
    context, _ = verified_context(cafile, android_system_ca_directory())
    install_verified_opener(context)
    httplib2.CA_CERTS = str(cafile)
    location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
    if not location:
        raise RuntimeError("Android cache location unavailable")
    cache = Path(location) / "launchpad"
    cache.mkdir(parents=True, exist_ok=True)
    configure_public_cache(cache)
    qInfo("LPD_AND_MOBILE_TRANSPORT_READY")


def main():
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Material")
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("Launchpad Mobile")
    app.setApplicationName("Launchpad Mobile")
    if QSysInfo.productType() == "android":
        try:
            configure_android()
        except Exception as exc:
            qInfo("LPD_AND_MOBILE_INIT_FAILED " + type(exc).__name__)
            return 1
    settings = QSettings()
    workspace = Workspace(settings)
    if QSysInfo.productType() == "android":
        # p4a sets ANDROID_PRIVATE to Context.getFilesDir(). Keystore keys
        # never leave Android; this private directory holds ciphertext only.
        private = Path(os.environ["ANDROID_PRIVATE"])
        fixture = private / "lpd-keystore-selftest"
        phase = ""
        if fixture.is_file():
            with fixture.open("rb") as source:
                requested = source.read(32)
            fixture.unlink()
            if requested in (b"write", b"restore"):
                phase = requested.decode("ascii")
        store = AndroidCredentialStore(private / "launchpad-credentials", selftest=phase)
    else:
        store = SessionStore()
    configure_credential_store(lambda: store)
    auth = MobileAuth(workspace, store)
    data_location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    cache = Cache(Path(data_location) / "mobile.sqlite") if data_location else None
    remote = RemoteViews(workspace, auth=auth, cache=cache)
    monitor = BuildMonitor(workspace, settings)
    app.applicationStateChanged.connect(monitor.applicationStateChanged)
    monitor.applicationStateChanged(app.applicationState())
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("workspace", workspace)
    engine.rootContext().setContextProperty("remote", remote)
    engine.rootContext().setContextProperty("buildMonitor", monitor)
    engine.rootContext().setContextProperty("mobileAuth", auth)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("Main.qml"))))
    if not engine.rootObjects():
        return 1
    qInfo("LPD_AND_MOBILE_WORKSPACE_START_OK")
    print("LPD_AND_MOBILE_WORKSPACE_START_OK", flush=True)
    QTimer.singleShot(0, auth.restore)
    if "--smoke" in sys.argv:
        QTimer.singleShot(100, app.quit)
    code = app.exec()
    monitor.shutdown()
    remote.shutdown()
    auth.shutdown()
    configure_credential_store(None)
    return code


if __name__ == "__main__":
    sys.exit(main())
