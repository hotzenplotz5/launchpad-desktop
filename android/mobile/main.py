"""Independent native mobile composition root; local workspace slice."""
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from workspace import Workspace
from remote_views import RemoteViews


def main():
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("Launchpad Mobile")
    app.setApplicationName("Launchpad Mobile")
    settings = QSettings()
    workspace = Workspace(settings)
    remote = RemoteViews(workspace)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("workspace", workspace)
    engine.rootContext().setContextProperty("remote", remote)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("Main.qml"))))
    if not engine.rootObjects():
        return 1
    print("LPD_AND_MOBILE_WORKSPACE_START_OK", flush=True)
    if "--smoke" in sys.argv:
        QTimer.singleShot(100, app.quit)
    code = app.exec()
    remote.shutdown()
    return code


if __name__ == "__main__":
    sys.exit(main())
