"""Native setup dialog; the existing MainWindow worker runs every remote call."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from .project_assistant import ProjectPlan, recipe_template
from .recipe_admin import CreateRecipe, RecipeSettings
from .ui_help import ASSISTANT_HELP, apply_help
from .i18n import tr


class ProjectAssistantDialog(QDialog):
    def __init__(self, account, owner, repository, project, submit, parent=None):
        super().__init__(parent)
        self.account = account
        self.submit = submit
        self.setWindowTitle(tr("Projektassistent · GitHub / Launchpad"))
        self.resize(820, 760)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        layout = QVBoxLayout(self)
        heading = QLabel(tr("Launchpad-Konto: {account} · Öffentliches GitHub-Repository und vorhandenes Launchpad-Projekt").format(account=account))
        heading.setTextFormat(Qt.TextFormat.PlainText)
        heading.setWordWrap(True)
        layout.addWidget(heading)
        form = QFormLayout()
        self.owner = QLineEdit(owner)
        self.repository = QLineEdit(repository)
        self.project = QLineEdit(project)
        self.import_name = QLineEdit(repository)
        self.recipe_name = QLineEdit(repository)
        self.description = QLineEdit()
        self.fields = (self.owner, self.repository, self.project, self.import_name, self.recipe_name, self.description)
        for label, field in zip(("GitHub-Eigentümer", "GitHub-Repository", "Launchpad-Projekt", "Import-Name", "Rezeptname", "Beschreibung"), self.fields):
            form.addRow(tr(label), field)
        layout.addLayout(form)
        self.status = QLabel(tr("Status prüfen, um vorhandene Ressourcen zu erkennen. Keine automatische Erstellung."))
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.inspect_button = QPushButton(tr("Status prüfen / aktualisieren"))
        self.inspect_button.clicked.connect(lambda: self.send("inspect"))
        layout.addWidget(self.inspect_button)
        actions = QHBoxLayout()
        self.repo_button = QPushButton(tr("1 · Öffentliches Repo mit README erstellen"))
        self.repo_button.clicked.connect(lambda: self.send("repository"))
        self.import_button = QPushButton(tr("2 · Import erstellen"))
        self.import_button.clicked.connect(lambda: self.send("import"))
        actions.addWidget(self.repo_button)
        actions.addWidget(self.import_button)
        layout.addLayout(actions)
        form2 = QFormLayout()
        self.target = QComboBox()
        self.target.addItem(tr("Kein Daily-Ziel"), "")
        form2.addRow(tr("Ziel-PPA"), self.target)
        self.series = QListWidget()
        self.series.setMaximumHeight(110)
        form2.addRow(tr("Ubuntu-Serien"), self.series)
        layout.addLayout(form2)
        self.template_button = QPushButton(tr("Einfache Rezeptvorlage einsetzen"))
        self.template_button.clicked.connect(self.use_template)
        layout.addWidget(self.template_button)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText(tr("Vollständiger Rezepttext; Packaging und Versionsmuster vor dem Erstellen prüfen."))
        layout.addWidget(self.editor, 1)
        note = QLabel(tr("Daily-Builds bleiben aus. Der Rezepttext wird unverändert übermittelt. Ein Import kann zunächst auf Review oder den ersten erfolgreichen Lauf warten."))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.recipe_button = QPushButton(tr("3 · Rezept erstellen (ohne Daily-Builds)"))
        self.recipe_button.clicked.connect(lambda: self.send("recipe"))
        layout.addWidget(self.recipe_button)
        self.controls = (*self.fields, self.inspect_button, self.repo_button, self.import_button,
                         self.target, self.series, self.template_button, self.editor, self.recipe_button)
        for field in self.fields[:-1]:
            field.textChanged.connect(self.invalidate)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        apply_help(vars(self), ASSISTANT_HELP)

    def plan(self):
        return ProjectPlan(*(field.text().strip() for field in self.fields[:-1]))

    def invalidate(self):
        self.status.setText(tr("Auswahl geändert. Status erneut prüfen; vorhandenen Rezepttext gegebenenfalls anpassen."))

    def use_template(self):
        try:
            self.editor.setPlainText(recipe_template(self.account, self.plan()))
        except ValueError:
            self.status.setText(tr("Bitte gültige Projekt- und Repository-Namen eingeben."))

    def busy(self, value):
        for control in self.controls:
            control.setEnabled(not value)

    def send(self, step):
        plan = self.plan()
        if not all(field.text().strip() for field in self.fields[:-1]):
            self.status.setText(tr("Bitte die fünf Namen ausfüllen."))
            return
        payload = None
        if step == "repository":
            payload = self.description.text()
        elif step == "recipe":
            if not self.editor.toPlainText().strip():
                self.status.setText(tr("Bitte vollständigen Rezepttext eingeben oder Vorlage einsetzen."))
                return
            series = tuple(sorted(self.series.item(i).data(Qt.ItemDataRole.UserRole)
                                  for i in range(self.series.count())
                                  if self.series.item(i).checkState() == Qt.CheckState.Checked))
            payload = CreateRecipe(plan.recipe_name, self.editor.toPlainText(), self.target.currentData(),
                                   RecipeSettings(self.description.text(), False, series))
        self.busy(True)
        self.status.setText(tr("Abfrage läuft …") if step == "inspect" else tr("Auftrag läuft …"))
        self.submit(step, plan, payload)

    def show_status(self, state):
        self.status.setText("\n".join(("GitHub: " + state.github, tr("Launchpad-Projekt: ") + state.project,
                                      "Import: " + state.imported, tr("Rezept: ") + state.recipe,
                                      tr("PPA-/Serienoptionen: ") + (state.options_error or (tr("geladen") if state.options else tr("nicht geladen"))))))
        if state.options is None:
            return
        target = self.target.currentData()
        selected = {self.series.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.series.count())
                    if self.series.item(i).checkState() == Qt.CheckState.Checked}
        self.target.clear()
        self.target.addItem(tr("Kein Daily-Ziel"), "")
        for archive in state.options.archives:
            self.target.addItem(archive.name, archive.link)
        self.target.setCurrentIndex(max(0, self.target.findData(target)))
        self.series.clear()
        for series in state.options.series:
            item = QListWidgetItem(series.name)
            item.setData(Qt.ItemDataRole.UserRole, series.link)
            item.setCheckState(Qt.CheckState.Checked if series.link in selected else Qt.CheckState.Unchecked)
            self.series.addItem(item)

    def show_message(self, message):
        self.status.setText(message + "\n" + tr("Status aktualisieren, um den aktuellen Remote-Zustand zu prüfen."))
