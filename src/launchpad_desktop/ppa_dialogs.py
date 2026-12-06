"""Native PPA dialogs. No remote calls from the GUI thread."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout,
                               QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout, QListWidget,
                               QListWidgetItem, QInputDialog, QMessageBox, QPushButton, QHBoxLayout, QSpinBox)

from .ppa_build_config import DependencyChange

from .ppa_admin import PPASettings
from .ui_help import set_help
from .i18n import tr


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
    dialog.setWindowTitle(tr("Öffentliche Ubuntu-PPA erstellen"))
    dialog.resize(640, 350)
    layout = QVBoxLayout(dialog)
    layout.addWidget(_label(tr("Eigentümer: ~{account} · Ubuntu · öffentlich").format(account=account)))
    form = QFormLayout()
    name = QLineEdit()
    title = QLineEdit()
    description = QPlainTextEdit()
    set_help(name, "Kurzer PPA-Name für die URL; Kleinbuchstaben, Zahlen, Punkt, Bindestrich, Plus.")
    set_help(title, "Anzeigename der neuen PPA.")
    set_help(description, "Öffentlich sichtbare Beschreibung.")
    form.addRow(tr("PPA-Name"), name)
    form.addRow(tr("Anzeigename"), title)
    form.addRow(tr("Beschreibung"), description)
    layout.addLayout(form)
    layout.addWidget(_label(tr("Es wird ausschließlich die neue öffentliche PPA angelegt. Kein Paket wird hochgeladen oder gebaut.")))
    _buttons(dialog, layout, tr("Öffentliche PPA erstellen"))
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return name.text().strip(), title.text().strip(), description.toPlainText()
    return None


def ppa_details_dialog(parent, account, info, authenticated):
    dialog = QDialog(parent)
    dialog.setWindowTitle(tr("PPA-Einstellungen"))
    dialog.resize(850, 680)
    layout = QVBoxLayout(dialog)
    layout.addWidget(_label(tr("~{account}/{name} · Ubuntu · öffentlich · {status}").format(account=account, name=info.name, status=info.status)))
    form = QFormLayout()
    title = QLineEdit(info.settings.displayname)
    title.setReadOnly(not authenticated)
    description = QPlainTextEdit(info.settings.description)
    description.setReadOnly(not authenticated)
    description.setMaximumHeight(120)
    form.addRow(tr("Anzeigename"), title)
    form.addRow(tr("Beschreibung"), description)
    fields = []
    for label, field, hint in (
        ("Publishing aktiv", "publish", "Aktualisierung des APT-Repositorys. Deaktivieren verhindert neue Veröffentlichungen."),
        ("Debug-Symbole bauen", "build_debug_symbols", "Debug-Symbolpakete bei Builds erzeugen."),
        ("Debug-Symbole veröffentlichen", "publish_debug_symbols", "Debug-Symbolpakete im Repository veröffentlichen."),
    ):
        widget = QCheckBox(tr(label))
        widget.setChecked(getattr(info.settings, field))
        widget.setEnabled(authenticated)
        set_help(widget, hint)
        form.addRow(widget)
        fields.append(widget)
    layout.addLayout(form)
    processors = tr("Nicht abrufbar") if info.processors is None else ", ".join(info.processors) or tr("Keine")
    layout.addWidget(_label(tr("Aktivierte Architekturen: {processors}").format(processors=processors)))
    layout.addWidget(_label(tr("PPA-Abhängigkeiten · lesend · Archiv | Pocket | Komponente | Pin-Priorität")))
    dependencies = QPlainTextEdit()
    dependencies.setReadOnly(True)
    if info.dependencies is None:
        text = tr("Nicht abrufbar")
    else:
        text = "\n".join(" | ".join(row) for row in info.dependencies) or "Keine"
        if info.dependencies_more:
            text += "\n" + tr("Weitere Abhängigkeiten vorhanden (Vorschau der ersten 50).")
    dependencies.setPlainText(text)
    layout.addWidget(dependencies, 1)
    layout.addWidget(_label(tr("Architekturen und Abhängigkeiten können über die separaten Schaltflächen der PPA-Liste geändert werden. Name, Eigentümer und Sichtbarkeit bleiben unverändert.")))
    _buttons(dialog, layout, tr("Änderungen speichern") if authenticated else None)
    if authenticated and dialog.exec() == QDialog.DialogCode.Accepted:
        return PPASettings(title.text().strip(), description.toPlainText(), *(w.isChecked() for w in fields))
    if not authenticated:
        dialog.exec()
    return None



def architectures_dialog(parent, account, info, authenticated):
    dialog = QDialog(parent)
    dialog.setWindowTitle(tr("PPA-Build-Architekturen"))
    dialog.resize(640, 480)
    layout = QVBoxLayout(dialog)
    layout.addWidget(_label(tr("~{account}/{name} · Ubuntu · öffentlich").format(account=account, name=info.name)))
    layout.addWidget(_label(tr("Aktive Architekturen auswählen. Launchpad entscheidet über die tatsächliche Verfügbarkeit und Berechtigung.")))
    choices = dict(info.choices)
    for name in info.enabled:
        choices.setdefault(name, False)
    listing = QListWidget()
    for name, available in sorted(choices.items()):
        item = QListWidgetItem(name + ("" if available else tr(" · eingeschränkt oder nicht virtualisiert")))
        item.setData(Qt.ItemDataRole.UserRole, name)
        item.setCheckState(Qt.CheckState.Checked if name in info.enabled else Qt.CheckState.Unchecked)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        listing.addItem(item)
    listing.setEnabled(authenticated)
    set_help(listing, "Die Auswahl ersetzt die aktivierte Architekturmenge der PPA; sie ist keine Anforderung einzelner Builds.")
    layout.addWidget(listing, 1)
    _buttons(dialog, layout, tr("Architekturen speichern") if authenticated else None)
    if dialog.exec() == QDialog.DialogCode.Accepted and authenticated:
        return tuple(sorted(listing.item(i).data(Qt.ItemDataRole.UserRole)
                            for i in range(listing.count()) if listing.item(i).checkState() == Qt.CheckState.Checked))
    return None


def dependencies_dialog(parent, account, info, authenticated):
    dialog = QDialog(parent)
    dialog.setWindowTitle(tr("PPA-Build-Abhängigkeiten"))
    dialog.resize(900, 520)
    layout = QVBoxLayout(dialog)
    layout.addWidget(_label(tr("Ziel: ~{account}/{name} · Ubuntu · öffentlich").format(account=account, name=info.name)))
    layout.addWidget(_label(tr("Abhängigkeiten betreffen nur die Launchpad-Build-Umgebung, nicht APT auf deinem Rechner. Standardpriorität: 500.")))
    if info.dependencies is None:
        layout.addWidget(_label(tr("Abhängigkeiten konnten nicht gelesen werden. Ansicht erneut öffnen.")))
    if info.dependencies_more:
        layout.addWidget(_label(tr("Erste 50 Abhängigkeiten; weitere sind in dieser Vorschau nicht sichtbar.")))
    listing = QListWidget()
    rows = info.dependencies or ()
    for row in rows:
        item = QListWidgetItem(" · ".join(row))
        item.setToolTip(" | ".join(row))
        listing.addItem(item)
    layout.addWidget(listing, 1)
    actions = QHBoxLayout()
    for label, code, hint in (
        ("Hinzufügen", 2, "Öffentliche Ubuntu-PPA als Build-Abhängigkeit hinzufügen (Release/main)."),
        ("Priorität ändern", 3, "Pin-Priorität der ausgewählten Abhängigkeit ändern."),
        ("Entfernen", 4, "Nur die ausgewählte Build-Abhängigkeit entfernen, keine Pakete löschen."),
    ):
        button = QPushButton(tr(label))
        button.setEnabled(authenticated and (code == 2 or bool(rows)))
        set_help(button, hint)
        if code != 2:
            button.setEnabled(authenticated and listing.currentRow() >= 0)
            listing.currentRowChanged.connect(lambda index, w=button: w.setEnabled(authenticated and index >= 0))
        button.clicked.connect(lambda checked=False, result=code: dialog.done(result))
        actions.addWidget(button)
    layout.addLayout(actions)
    _buttons(dialog, layout)
    result = dialog.exec()
    if not authenticated or result not in (2, 3, 4):
        return None
    if result == 2:
        add = QDialog(parent)
        add.setWindowTitle(tr("Build-Abhängigkeit hinzufügen"))
        form = QFormLayout(add)
        form.addRow(_label(tr("Ziel: ~{account}/{name} · Pocket Release · Komponente main").format(account=account, name=info.name)))
        source = QLineEdit()
        source.setPlaceholderText(tr("eigentümer/ppa"))
        priority = QSpinBox()
        priority.setRange(-2147483648, 2147483647)
        priority.setValue(500)
        set_help(priority, "APT-Pin-Priorität im Launchpad-Build. Werte über 1000 können ältere Versionen bevorzugen.")
        form.addRow(tr("Quell-PPA"), source)
        form.addRow(tr("Pin-Priorität"), priority)
        _buttons(add, form, tr("Abhängigkeit hinzufügen"))
        if add.exec() == QDialog.DialogCode.Accepted and source.text().strip():
            return DependencyChange(info.name, info.link, "add", source.text().strip(), priority=priority.value())
        return None
    index = listing.currentRow()
    if not 0 <= index < len(rows):
        return None
    row = rows[index]
    if result == 3:
        try:
            current = int(row[3])
        except ValueError:
            QMessageBox.information(parent, tr("Pin-Priorität"), tr("Aktuelle Priorität unbekannt; Ansicht erneut öffnen."))
            return None
        value, ok = QInputDialog.getInt(parent, tr("Pin-Priorität ändern"), f"~{account}/{info.name}\n{row[0]}\n" + tr("Neue Priorität"),
                                       current, -2147483648, 2147483647)
        if ok and value != current:
            return DependencyChange(info.name, info.link, "priority", row[0], priority=value, previous=row)
    elif QMessageBox.question(parent, tr("Build-Abhängigkeit entfernen"),
                              f"~{account}/{info.name}\n{row[0]}\n" + tr("Nur diese Abhängigkeit entfernen?")) == QMessageBox.StandardButton.Yes:
        return DependencyChange(info.name, info.link, "remove", row[0], previous=row)
    return None
