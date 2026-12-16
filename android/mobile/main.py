"""Independent native mobile composition root; local workspace slice."""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, QSysInfo, QTimer, QUrl, qInfo
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from shiboken6 import delete as delete_qt_object

from workspace import Workspace
from build_monitor import BuildMonitor, AndroidBuildNotifications, AndroidMonitorScheduler
from monitor_journal import MonitorJournal
from remote_views import RemoteViews
from mobile_auth import MobileAuth, SessionStore
from android_credentials import AndroidCredentialStore
from mobile_updates import MobileUpdates, AndroidInstaller, read_build
from launchpad_desktop import __version__, package_overview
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
    # Verify the actual packaged native codecs, not only host imports.
    # This diagnostic must not block unrelated application functions.
    for name in ("lzma", "bz2"):
        try:
            codec = __import__(name)
            sample = b"Launchpad source archive"
            if codec.decompress(codec.compress(sample)) != sample:
                raise ValueError("Codec round trip mismatch")
            qInfo("LPD_AND_MOBILE_CODEC " + name + " PASS")
        except Exception as exc:
            qInfo("LPD_AND_MOBILE_CODEC " + name + " FAIL " + type(exc).__name__)
    return context


def build_identity(directory):
    """Report the actual unpacked QML identity, never an assumed build number."""
    try:
        info = json.loads((directory / "build-info.json").read_text(encoding="utf-8"))
        commit = info["commit"]
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            return "unknown", "invalid"
        actual = hashlib.sha256((directory / "Main.qml").read_bytes()).hexdigest()
        return commit, "match" if actual == info["qml_sha256"] else "mismatch"
    except (OSError, ValueError, KeyError, TypeError):
        return "unknown", "unverified"


def main():
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Material")
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("Launchpad Mobile")
    # Keep the existing QSettings and storage identity.
    app.setApplicationName("Launchpad Mobile")
    app.setApplicationDisplayName("Launchpad App")
    commit, payload = build_identity(Path(__file__).resolve().parent)
    installed = read_build(Path(__file__).resolve().parent)
    native_version = os.environ.get("LPD_ANDROID_VERSION_CODE", "")
    package_match = not native_version or (installed is not None and
                                            native_version == str(installed.version_code))
    build_label = commit[:12] + (" !" if payload == "mismatch" or not package_match else "")
    if native_version:
        build_label += " · " + native_version
    app.setApplicationVersion(__version__)
    qInfo("LPD_AND_MOBILE_BUILD " + commit + " QML " + payload)
    qInfo("LPD_AND_MOBILE_PACKAGE " + (native_version or "host") + " " + ("match" if package_match else "mismatch"))
    # The import above is from the actual running package, not the host tree.
    qInfo("LPD_AND_MOBILE_OVERVIEW_IMPORT_OK " + str(callable(package_overview.overview_page_counts)))
    https_context = None
    if QSysInfo.productType() == "android":
        try:
            https_context = configure_android()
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
    notifier = AndroidBuildNotifications() if QSysInfo.productType() == "android" else None
    remote = RemoteViews(workspace, auth=auth, cache=cache, notifier=notifier)
    journal = MonitorJournal(private) if notifier is not None else None
    scheduler = AndroidMonitorScheduler() if notifier is not None else None
    monitor = BuildMonitor(workspace, settings, notifier=notifier, journal=journal, scheduler=scheduler)
    app.applicationStateChanged.connect(monitor.applicationStateChanged)
    monitor.applicationStateChanged(app.applicationState())
    installer = AndroidInstaller() if QSysInfo.productType() == "android" else None
    updates = MobileUpdates(auth, settings, installed, installer, https_context=https_context)
    app.applicationStateChanged.connect(updates.applicationStateChanged)
    updates.applicationStateChanged(app.applicationState())
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("mobileProductVersion", __version__)
    engine.rootContext().setContextProperty("mobileBuildLabel", build_label)
    engine.rootContext().setContextProperty("workspace", workspace)
    engine.rootContext().setContextProperty("remote", remote)
    engine.rootContext().setContextProperty("buildMonitor", monitor)
    engine.rootContext().setContextProperty("mobileAuth", auth)
    engine.rootContext().setContextProperty("mobileUpdates", updates)
    try:
        engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("Main.qml"))))
        if not engine.rootObjects():
            return 1
        qInfo("LPD_AND_MOBILE_WORKSPACE_START_OK")
        print("LPD_AND_MOBILE_WORKSPACE_START_OK", flush=True)
        QTimer.singleShot(0, auth.restore)
        if "--smoke" in sys.argv:
            QTimer.singleShot(100, app.quit)
        return app.exec()
    finally:
        # Destroy QML bindings while their Python context objects are still
        # alive. Otherwise interpreter teardown can null those objects first.
        delete_qt_object(engine)
        updates.shutdown()
        monitor.shutdown()
        remote.shutdown()
        auth.shutdown()
        configure_credential_store(None)


if __name__ == "__main__":
    sys.exit(main())
