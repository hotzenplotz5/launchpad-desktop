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
