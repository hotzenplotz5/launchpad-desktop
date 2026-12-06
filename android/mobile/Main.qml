import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    width: 430
    height: 800
    visible: true
    title: "Launchpad Mobile"
    property bool german: Qt.locale().name.startsWith("de")
    property int page: 0
    function tr(en, de) { return german ? de : en }

    header: ToolBar {
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 12
            Label {
                text: "Launchpad Mobile"
                font.pixelSize: 20
                font.bold: true
                Layout.fillWidth: true
            }
            ToolButton {
                text: root.german ? "DE" : "EN"
                onClicked: root.german = !root.german
                Accessible.name: root.tr("Change language", "Sprache ändern")
            }
        }
    }

    ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth
        ColumnLayout {
            width: parent.width
            spacing: 16

            ColumnLayout {
                Layout.fillWidth: true
                Layout.margins: 16
                Label {
                    text: root.tr("Local workspace", "Lokaler Arbeitsbereich")
                    font.pixelSize: 22
                    font.bold: true
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: root.tr("Choose a Launchpad account name for local project profiles. This is not a sign-in.",
                                  "Launchpad-Kontoname für lokale Projektprofile. Dies ist keine Anmeldung.")
                }
                RowLayout {
                    Layout.fillWidth: true
                    TextField {
                        id: accountField
                        Layout.fillWidth: true
                        text: workspace.account
                        placeholderText: root.tr("Account name", "Kontoname")
                        onAccepted: workspace.openWorkspace(text)
                    }
                    Button {
                        text: root.tr("Open", "Öffnen")
                        onClicked: workspace.openWorkspace(accountField.text)
                    }
                }
                Label {
                    visible: workspace.error !== ""
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: palette.brightText
                    text: workspace.error === "invalid_account"
                          ? root.tr("Invalid account name", "Ungültiger Kontoname")
                          : root.tr("Check the project name and resource formats.", "Projektnamen und Ressourcenformate prüfen.")
                }
            }

            ColumnLayout {
                visible: root.page === 0
                Layout.fillWidth: true
                Layout.margins: 16
                Label {
                    text: root.tr("Projects", "Projekte")
                    font.pixelSize: 22
                    font.bold: true
                }
                Button {
                    text: root.tr("Add project", "Projekt hinzufügen")
                    enabled: workspace.account !== ""
                    onClicked: editor.open()
                }
                Label {
                    visible: workspace.projects.length === 0
                    text: root.tr("No local projects yet.", "Noch keine lokalen Projekte.")
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                GridLayout {
                    Layout.fillWidth: true
                    columns: root.width >= 700 ? 3 : root.width >= 450 ? 2 : 1
                    Repeater {
                        model: workspace.projects
                        delegate: Button {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.minimumHeight: 88
                            text: modelData.name + "\n" + modelData.resourceCount + " " + root.tr("resources", "Ressourcen")
                            highlighted: modelData.selected
                            onClicked: {
                                if (workspace.selectProject(modelData.id))
                                    root.page = 1
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                visible: root.page === 1
                Layout.fillWidth: true
                Layout.margins: 16
                Label {
                    text: workspace.selectedName || root.tr("Resources", "Ressourcen")
                    font.pixelSize: 22
                    font.bold: true
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                Label {
                    visible: workspace.resources.length === 0
                    text: root.tr("Select a project with resources.", "Projekt mit Ressourcen auswählen.")
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }
                Repeater {
                    model: workspace.resources
                    delegate: Frame {
                        required property var modelData
                        Layout.fillWidth: true
                        Label {
                            width: parent.width
                            text: modelData.label
                            wrapMode: Text.Wrap
                        }
                    }
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: root.tr("Local resource overview. Remote views and authentication follow.",
                                  "Lokale Ressourcenübersicht. Remote-Ansichten und Anmeldung folgen.")
                }
            }
        }
    }

    footer: ToolBar {
        RowLayout {
            anchors.fill: parent
            TabButton {
                Layout.fillWidth: true
                text: root.tr("Projects", "Projekte")
                checked: root.page === 0
                onClicked: root.page = 0
            }
            TabButton {
                Layout.fillWidth: true
                text: root.tr("Resources", "Ressourcen")
                checked: root.page === 1
                onClicked: root.page = 1
            }
        }
    }

    Dialog {
        id: editor
        title: root.tr("New project", "Neues Projekt")
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Cancel
        onOpened: { projectName.text = ""; repos.text = ""; lpProjects.text = ""; ppas.text = "" }
        contentItem: ColumnLayout {
            TextField {
                id: projectName
                Layout.fillWidth: true
                placeholderText: root.tr("Project name", "Projektname")
            }
            Label { text: root.tr("One resource per line", "Eine Ressource pro Zeile") }
            TextArea {
                id: repos
                Layout.fillWidth: true
                Layout.preferredHeight: 64
                placeholderText: "GitHub: owner/repo"
            }
            TextArea {
                id: lpProjects
                Layout.fillWidth: true
                Layout.preferredHeight: 64
                placeholderText: "Launchpad: project-name"
            }
            TextArea {
                id: ppas
                Layout.fillWidth: true
                Layout.preferredHeight: 64
                placeholderText: "PPA: owner/ppa"
            }
            Label {
                visible: workspace.error !== ""
                text: root.tr("Check name and resource formats.", "Name und Ressourcenformate prüfen.")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            Button {
                Layout.fillWidth: true
                text: root.tr("Save project", "Projekt speichern")
                onClicked: {
                    if (workspace.addProject(projectName.text, repos.text, lpProjects.text, ppas.text))
                        editor.close()
                }
            }
        }
    }
    Shortcut {
        sequence: "Back"
        enabled: root.page !== 0
        onActivated: root.page = 0
    }
}
