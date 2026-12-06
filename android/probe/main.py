"""LPD.AND.0 diagnostic QML application, not the production mobile UI."""
import sqlite3
import ssl
import sys
from threading import Event

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot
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
            self.result.emit(f"GitHub public read: {len(page.rows)} repositories")
        except Exception as exc:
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


QML = b"""
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
ApplicationWindow {
    width: 400
    height: 720
    visible: true
    title: "Launchpad Mobile - evaluation"
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16
        Label {
            text: "Launchpad Mobile"
            font.pixelSize: 24
        }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: "LPD.AND.0 - diagnostic build"
        }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: probeResult
        }
        Button {
            Layout.fillWidth: true
            text: "Read public GitHub repositories"
            onClicked: probe.readGithub()
        }
        Label {
            id: remoteStatus
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: "No API request yet"
        }
        Connections {
            target: probe
            function onStatus(message) { remoteStatus.text = message }
        }
        Item { Layout.fillHeight: true }
    }
}
"""


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Launchpad Mobile Evaluation")
    engine = QQmlApplicationEngine()
    probe = Probe()
    result = core_probe()
    engine.rootContext().setContextProperty("probeResult", result)
    engine.rootContext().setContextProperty("probe", probe)
    engine.loadData(QML)
    if not engine.rootObjects():
        return 1
    print("LPD_AND_QML_START_OK", flush=True)
    print(result, flush=True)
    if "--smoke" in sys.argv:
        QTimer.singleShot(100, app.quit)
    code = app.exec()
    if probe.job is not None:
        probe.job.wait()
    return code


if __name__ == "__main__":
    sys.exit(main())
