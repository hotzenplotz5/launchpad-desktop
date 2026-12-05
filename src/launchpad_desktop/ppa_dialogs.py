"""Native PPA dialogs. No remote calls from the GUI thread."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout,
                               QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout)

from .ppa_admin import PPASettings
from .ui_help import set_help


def _label(text):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


def _buttons(dialog, layout, action=None):
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel if action
                               else QDialogButtonBox.StandardButton.Close)
    if action:
        buttons.addButton(action, QDialogButtonBox.ButtonRole.AcceptRole)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)


def create_ppa_dialog(parent, account):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Öffentliche Ubuntu-PPA erstellen")
    dialog.resize(640, 350)
    layout = QVBoxLayout(dialog)
    layout.addWidget(_label("Eigentümer: ~" + account + " · Ubuntu · öffentlich"))
    form = QFormLayout()
    name = QLineEdit()
    title = QLineEdit()
    description = QPlainTextEdit()
    set_help(name, "Kurzer PPA-Name für die URL; Kleinbuchstaben, Zahlen, Punkt, Bindestrich, Plus.")
    set_help(title, "Anzeigename der neuen PPA.")
    set_help(description, "Öffentlich sichtbare Beschreibung.")
    form.addRow("PPA-Name", name)
    form.addRow("Anzeigename", title)
    form.addRow("Beschreibung", description)
    layout.addLayout(form)
    layout.addWidget(_label("Es wird ausschließlich die neue öffentliche PPA angelegt. Kein Paket wird hochgeladen oder gebaut."))
    _buttons(dialog, layout, "Öffentliche PPA erstellen")
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return name.text().strip(), title.text().strip(), description.toPlainText()
    return None


def ppa_details_dialog(parent, account, info, authenticated):
    dialog = QDialog(parent)
    dialog.setWindowTitle("PPA-Einstellungen")
    dialog.resize(850, 680)
    layout = QVBoxLayout(dialog)
    layout.addWidget(_label(f"~{account}/{info.name} · Ubuntu · öffentlich · {info.status}"))
    form = QFormLayout()
    title = QLineEdit(info.settings.displayname)
    title.setReadOnly(not authenticated)
    description = QPlainTextEdit(info.settings.description)
    description.setReadOnly(not authenticated)
    description.setMaximumHeight(120)
    form.addRow("Anzeigename", title)
    form.addRow("Beschreibung", description)
    fields = []
    for label, field, hint in (
        ("Publishing aktiv", "publish", "Aktualisierung des APT-Repositorys. Deaktivieren verhindert neue Veröffentlichungen."),
        ("Debug-Symbole bauen", "build_debug_symbols", "Debug-Symbolpakete bei Builds erzeugen."),
        ("Debug-Symbole veröffentlichen", "publish_debug_symbols", "Debug-Symbolpakete im Repository veröffentlichen."),
    ):
        widget = QCheckBox(label)
        widget.setChecked(getattr(info.settings, field))
        widget.setEnabled(authenticated)
        set_help(widget, hint)
        form.addRow(widget)
        fields.append(widget)
    layout.addLayout(form)
    processors = "Nicht abrufbar" if info.processors is None else ", ".join(info.processors) or "Keine"
    layout.addWidget(_label("Aktivierte Architekturen: " + processors))
    layout.addWidget(_label("PPA-Abhängigkeiten · lesend · Archiv | Pocket | Komponente | Pin-Priorität"))
    dependencies = QPlainTextEdit()
    dependencies.setReadOnly(True)
    if info.dependencies is None:
        text = "Nicht abrufbar"
    else:
        text = "\n".join(" | ".join(row) for row in info.dependencies) or "Keine"
        if info.dependencies_more:
            text += "\nWeitere Abhängigkeiten vorhanden (Vorschau der ersten 50)."
    dependencies.setPlainText(text)
    layout.addWidget(dependencies, 1)
    layout.addWidget(_label("Architekturen und Abhängigkeiten sind in dieser Version nur lesbar. Name, Eigentümer und Sichtbarkeit bleiben unverändert."))
    _buttons(dialog, layout, "Änderungen speichern" if authenticated else None)
    if authenticated and dialog.exec() == QDialog.DialogCode.Accepted:
        return PPASettings(title.text().strip(), description.toPlainText(), *(w.isChecked() for w in fields))
    if not authenticated:
        dialog.exec()
    return None
