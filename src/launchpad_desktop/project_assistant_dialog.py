"""Guided setup in the existing project dialog and single MainWindow worker."""
import json
import re
from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QInputDialog,
    QStackedWidget, QTextBrowser, QVBoxLayout, QWidget, QMessageBox,
)

from .project_assistant import ProjectPlan, recipe_template
from .packaging_draft import packaging_text, sync_text_editable
from .recipe_admin import CreateRecipe, RecipeSettings
from .ui_help import ASSISTANT_HELP, apply_help
from .i18n import tr


class ProjectAssistantDialog(QDialog):
    STEPS = ("GitHub-Repository", "Launchpad-Projekt", "Git-Import", "Rezept", "Zusammenfassung")

    def __init__(self, account, owner, repository, project, submit, parent=None, *,
                 import_name="", recipe_name="", preferred_target="", settings=None,
                 package_setup=False, description="", preferred_archive="", preferred_series=(),
                 preferred_branch=""):
        super().__init__(parent)
        self.account = account
        self.submit = submit
        self.settings = settings
        self.preferred_target = preferred_target
        self.preferred_archive = preferred_archive
        self.preferred_series = tuple(preferred_series)
        self.package_setup = package_setup
        self.package_identity = (owner + "/" + repository).casefold()
        self.state = None
        self.check_required = False
        self.advance_after_inspect = False
        self.recheck = False
        self.last_step = ""
        self.last_message = ""
        self.build_attempted = False
        self.saved_target = None
        self.saved_series = None
        self.options_loaded = False
        self.suggestion = self.suggest_name(repository)
        self.setWindowTitle(tr("Paket einrichten" if package_setup else "Projekt neu"))
        self.resize(820, 760)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        layout = QVBoxLayout(self)
        heading = QLabel(tr("Launchpad-Konto: {account}").format(account=account))
        heading.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(heading)
        self.progress = QLabel()
        self.progress.setStyleSheet("font-weight: bold;")
        layout.addWidget(self.progress)
        self.resume_button = QPushButton(tr("Entwurf fortsetzen"))
        self.resume_button.clicked.connect(self.restore_draft)
        self.resume_button.setVisible(bool(settings is not None and settings.value(self.draft_key(), "")))
        layout.addWidget(self.resume_button)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)

        page, form = self.add_page()
        self.owner = QLineEdit(owner)
        self.repository = QLineEdit(repository)
        self.description = QLineEdit(description)
        self.visibility = QComboBox()
        self.visibility.addItem(tr("Privat (nur GitHub)"), True)
        self.visibility.addItem(tr("Öffentlich (Git-Import möglich)"), False)
        self.initialize = QCheckBox(tr("Mit README initialisieren"))
        self.initialize.setChecked(not package_setup)
        if package_setup:
            self.owner.setReadOnly(True)
            self.repository.setReadOnly(True)
            self.visibility.setEnabled(False)
            self.initialize.setEnabled(False)
        for label, field in (("GitHub-Eigentümer", self.owner), ("GitHub-Repository", self.repository),
                             ("Beschreibung", self.description), ("Sichtbarkeit", self.visibility)):
            form.addRow(tr(label), field)
        page.addWidget(self.initialize)
        self.repo_button = QPushButton(tr("Repository erstellen"))
        self.repo_button.clicked.connect(lambda: self.send("repository"))
        page.addWidget(self.repo_button)
        self.add_note(page, "Vorhandene Repositories werden erkannt. Private Quellen werden nicht automatisch veröffentlicht.")
        page.addStretch()

        page, form = self.add_page()
        self.project = QLineEdit(project or self.suggestion)
        self.project_title = QLineEdit(project or self.suggestion)
        self.project_summary = QLineEdit(description or (repository if package_setup else ""))
        for label, field in (("Launchpad-Projekt", self.project), ("Titel", self.project_title),
                             ("Kurzbeschreibung", self.project_summary)):
            form.addRow(tr(label), field)
        self.project_button = QPushButton(tr("Öffentliches Launchpad-Projekt erstellen"))
        self.project_button.clicked.connect(lambda: self.send("project"))
        page.addWidget(self.project_button)
        self.add_note(page, "Ein vorhandenes Projekt kann unverändert übernommen werden. Dazu seinen Launchpad-Namen eintragen und den Status prüfen.")
        page.addStretch()

        page, form = self.add_page()
        self.import_name = QLineEdit(import_name or self.suggestion)
        form.addRow(tr("Import-Name"), self.import_name)
        self.import_button = QPushButton(tr("Git-Import erstellen"))
        self.import_button.clicked.connect(lambda: self.send("import"))
        page.addWidget(self.import_button)
        self.add_note(page, "Ein Import kann zunächst auf Review oder den ersten erfolgreichen Lauf warten. Private GitHub-Quellen werden vom anonymen Import nicht unterstützt.")
        page.addStretch()

        page, form = self.add_page()
        self.recipe_name = QLineEdit(recipe_name or self.suggestion)
        self.source_branch = QLineEdit(preferred_branch)
        self.version = QLineEdit("{debupstream}-0~{revtime}")
        self.packaging_source = QLineEdit()
        self.packaging_source.setPlaceholderText(tr("Optional; leer = derselbe Import"))
        self.packaging_ref = QLineEdit()
        self.target = QComboBox()
        self.target.addItem(tr("Kein Daily-Ziel"), "")
        self.series = QListWidget()
        self.series.setMaximumHeight(100)
        self.daily = QCheckBox(tr("Daily-Builds aktivieren"))
        for label, field in (("Rezeptname", self.recipe_name), ("Quellbranch / Ref", self.source_branch),
                             ("Versionsmuster", self.version), ("Packaging-Repository", self.packaging_source),
                             ("Packaging-Branch / Ref", self.packaging_ref), ("Ziel-PPA", self.target),
                             ("Ubuntu-Serien", self.series)):
            form.addRow(tr(label), field)
        page.addWidget(self.daily)
        self.template_button = QPushButton(tr("Einfache Rezeptvorlage einsetzen"))
        self.template_button.clicked.connect(self.use_template)
        page.addWidget(self.template_button)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText(tr("Vollständiger Rezepttext; Packaging und Versionsmuster vor dem Erstellen prüfen."))
        page.addWidget(self.editor, 1)
        self.recipe_button = QPushButton(tr("Rezept erstellen"))
        self.recipe_button.clicked.connect(lambda: self.send("recipe"))
        page.addWidget(self.recipe_button)

        page, form = self.add_page()
        self.build_target = QComboBox()
        self.build_series = QComboBox()
        form.addRow(tr("Ziel-PPA"), self.build_target)
        form.addRow(tr("Ubuntu-Serie"), self.build_series)
        self.summary = QTextBrowser()
        self.summary.setOpenExternalLinks(True)
        page.addWidget(self.summary, 1)
        self.build_button = QPushButton(tr("Ersten Build anfordern"))
        self.build_button.clicked.connect(lambda: self.send("build"))
        page.addWidget(self.build_button)
        self.add_note(page, "Der erste Build ist optional. Ein angeforderter Build ist noch kein erfolgreicher Build.")

        self.fields = (self.owner, self.repository, self.project, self.import_name, self.recipe_name, self.description)
        self.status = QLabel(tr("Status prüfen, um vorhandene Ressourcen zu erkennen. Keine automatische Erstellung."))
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        self.inspect_button = QPushButton(tr("Status prüfen / aktualisieren"))
        self.inspect_button.clicked.connect(lambda: self.send("inspect"))
        self.back_button = QPushButton(tr("Zurück"))
        self.back_button.clicked.connect(lambda: self.show_page(0 if self.private_only() else self.pages.currentIndex() - 1))
        self.next_button = QPushButton(tr("Weiter"))
        self.next_button.clicked.connect(self.next_step)
        actions.addWidget(self.inspect_button)
        actions.addStretch()
        actions.addWidget(self.back_button)
        actions.addWidget(self.next_button)
        layout.addLayout(actions)
        self.controls = (*self.fields, self.visibility, self.initialize, self.project_title,
                         self.project_summary, self.repo_button, self.project_button, self.import_button,
                         self.target, self.series, self.daily, self.source_branch, self.version,
                         self.packaging_source, self.packaging_ref, self.template_button, self.editor,
                         self.recipe_button, self.build_target, self.build_series, self.build_button,
                         self.inspect_button, self.back_button, self.next_button, self.resume_button)
        for field in self.fields[:-1]:
            field.textChanged.connect(self.invalidate)
        self.repository.textChanged.connect(self.default_names)
        self.project.textChanged.connect(self.default_title)
        self.description.textChanged.connect(self.default_summary)
        self.build_target.currentIndexChanged.connect(self.update_controls)
        self.build_series.currentIndexChanged.connect(self.update_controls)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.finished.connect(lambda _: self.save_draft())
        apply_help(vars(self), ASSISTANT_HELP)
        self.running = False
        self.show_page(0)

    def add_page(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        form = QFormLayout()
        layout.addLayout(form)
        self.pages.addWidget(widget)
        return layout, form

    @staticmethod
    def add_note(layout, message):
        note = QLabel(tr(message))
        note.setWordWrap(True)
        layout.addWidget(note)

    @staticmethod
    def suggest_name(repository):
        return re.sub(r"[^a-z0-9.+-]", "-", repository.lower()).strip(".+-")

    def default_names(self, value):
        new = self.suggest_name(value)
        for field in (self.project, self.import_name, self.recipe_name):
            if not field.text() or field.text() == self.suggestion:
                field.setText(new)
        self.suggestion = new

    def default_title(self, value):
        if not self.project_title.text() or self.project_title.text() == self.suggestion:
            self.project_title.setText(value)

    def default_summary(self, value):
        if not self.project_summary.text():
            self.project_summary.setText(value)

    def plan(self):
        return ProjectPlan(*(field.text().strip() for field in self.fields[:-1]))

    def invalidate(self):
        self.state = None
        self.last_message = ""
        self.build_attempted = False
        self.status.setText(tr("Auswahl geändert. Status erneut prüfen; vorhandenen Rezepttext gegebenenfalls anpassen."))
        self.update_controls()

    def use_template(self):
        try:
            self.editor.setPlainText(recipe_template(self.account, self.plan(),
                self.source_branch.text().strip(), self.version.text().strip(),
                self.packaging_ref.text().strip(), self.packaging_source.text().strip()))
        except ValueError:
            self.status.setText(tr("Bitte gültige Projekt- und Repository-Namen eingeben."))

    def show_page(self, index):
        self.pages.setCurrentIndex(max(0, min(index, len(self.STEPS) - 1)))
        current = self.pages.currentIndex()
        self.progress.setText(tr("Schritt {step} von {total} · {name}").format(
            step=current + 1, total=len(self.STEPS), name=tr(self.STEPS[current])))
        if current == 3 and not self.editor.toPlainText().strip():
            self.use_template()
        if current == 4:
            self.show_summary()
        self.update_controls()

    def ready_steps(self):
        s = self.state
        if s is None:
            return (False,) * 4
        return (s.github_exists, s.project_exists, s.github_public and s.import_matches,
                s.github_public and s.import_matches and s.recipe_matches)

    def private_only(self):
        return bool(self.state and self.state.github_exists and not self.state.github_public)

    def advance(self):
        if self.private_only():
            self.show_page(4)
            self.status.setText(self.status.text() + "\n" + tr("Privates Repository: GitHub-Teil abgeschlossen; kein öffentlicher Import angelegt."))
            return
        index = self.pages.currentIndex()
        ready = self.ready_steps()
        while index < len(ready) and ready[index]:
            index += 1
        self.show_page(index)
        if index < len(ready):
            self.status.setText(self.status.text() + "\n" + tr("Fehlenden Schritt ausführen oder Auswahl korrigieren."))

    def next_step(self):
        current = self.pages.currentIndex()
        if self.state is None or self.check_required or (self.package_setup and current == 0 and not self.ready_steps()[0]):
            self.send("inspect", advance=True)
        elif self.private_only() or current >= 4 or self.ready_steps()[current]:
            self.advance()
        else:
            self.send(("repository", "project", "import", "recipe")[current])

    def update_controls(self, *_):
        if getattr(self, "running", False):
            return
        ready = self.ready_steps()
        current = self.pages.currentIndex()
        self.back_button.setEnabled(current > 0)
        self.next_button.setVisible(current < 4)
        actions = (self.repo_button, self.project_button, self.import_button, self.recipe_button)
        checked = self.state is not None and not self.check_required
        if not checked:
            label = tr("Status prüfen und weiter")
        elif self.private_only():
            label = tr("Nur GitHub abschließen")
        elif current >= 4 or ready[current]:
            label = tr("Weiter")
        else:
            label = actions[current].text()
        self.next_button.setText(label)
        # One primary action after inspection; direct creation remains available before inspection.
        for button in actions:
            button.setVisible(not checked)
        if self.package_setup:
            self.visibility.setEnabled(False)
            self.initialize.setEnabled(False)
            self.repo_button.hide()
            if current == 0 and not ready[0]:
                self.next_button.setText(tr("GitHub-Repository erneut prüfen"))
        self.repo_button.setEnabled(not self.package_setup and not self.check_required and not ready[0])
        self.project_button.setEnabled(not self.check_required and not ready[1])
        self.import_button.setEnabled(not self.check_required and not ready[2])
        self.recipe_button.setEnabled(not self.check_required and not ready[3])
        self.build_button.setEnabled(not self.check_required and ready[3] and not self.build_attempted
                                     and bool(self.build_target.currentData()) and bool(self.build_series.currentData()))

    def busy(self, value):
        self.running = value
        for control in self.controls:
            control.setEnabled(not value)
        if not value:
            self.update_controls()

    def checked_series(self):
        return tuple(sorted(self.series.item(i).data(Qt.ItemDataRole.UserRole)
                            for i in range(self.series.count())
                            if self.series.item(i).checkState() == Qt.CheckState.Checked))

    def send(self, step, advance=False):
        if self.running:
            return
        if self.package_setup and step == "repository":
            self.status.setText(tr("Vorhandenes GitHub-Repository zuerst bestätigen; es wird nicht neu erstellt."))
            return
        plan = self.plan()
        if not all(field.text().strip() for field in self.fields[:-1]):
            self.status.setText(tr("Bitte die fünf Namen ausfüllen."))
            return
        payload = None
        if step == "repository":
            payload = (self.description.text(), self.visibility.currentData(), self.initialize.isChecked())
        elif step == "project":
            if not self.project_title.text().strip() or not self.project_summary.text().strip():
                self.status.setText(tr("Titel und Kurzbeschreibung des Projekts eingeben."))
                return
            payload = (self.project_title.text(), self.project_summary.text(), self.description.text())
        elif step == "recipe":
            if not self.editor.toPlainText().strip():
                self.status.setText(tr("Bitte vollständigen Rezepttext eingeben oder Vorlage einsetzen."))
                return
            series = self.checked_series()
            if self.daily.isChecked() and (not self.target.currentData() or not series):
                self.status.setText(tr("Für Daily-Builds Ziel-PPA und Ubuntu-Serien auswählen."))
                return
            payload = CreateRecipe(plan.recipe_name, self.editor.toPlainText(), self.target.currentData(),
                                   RecipeSettings(self.description.text(), self.daily.isChecked(), series))
        elif step == "build":
            if not self.build_target.currentData() or not self.build_series.currentData():
                return
            payload = (self.build_target.currentData(), self.build_series.currentData())
            self.build_attempted = True
        if step != "inspect":
            self.state = None if step != "build" else self.state
            self.check_required = step != "build"
        self.last_step = step
        self.advance_after_inspect = advance
        self.save_draft()
        self.busy(True)
        self.status.setText(tr("Abfrage läuft …") if step == "inspect" else tr("Auftrag läuft …"))
        self.submit(step, plan, payload)

    def show_status(self, state):
        self.state = state
        self.check_required = False
        if self.package_setup and state.github_exists:
            self.visibility.setCurrentIndex(max(0, self.visibility.findData(not state.github_public)))
        messages = ("GitHub: " + state.github, tr("Launchpad-Projekt: ") + state.project,
                    "Import: " + state.imported, tr("Rezept: ") + state.recipe,
                    tr("PPA-/Serienoptionen: ") + (state.options_error or (tr("geladen") if state.options else tr("nicht geladen"))))
        self.status.setText("\n".join(filter(None, (self.last_message, *messages))))
        if not self.source_branch.text() and state.default_branch:
            self.source_branch.setText(state.default_branch.removeprefix("refs/heads/"))
        if state.options is not None:
            self.load_options(state)
        if self.advance_after_inspect:
            self.advance_after_inspect = False
            self.advance()
        elif self.pages.currentIndex() == 4:
            self.show_summary()

    def load_options(self, state):
        target = (self.saved_target if self.saved_target is not None else
                  self.target.currentData() if self.options_loaded else state.recipe_target or None)
        selected = set(self.saved_series if self.saved_series is not None else
                       self.checked_series() if self.options_loaded else state.recipe_series)
        use_policy_target = (not self.options_loaded and self.saved_target is None
                             and not state.recipe_matches and not state.recipe_target and bool(self.preferred_archive))
        use_policy_series = (not self.options_loaded and self.saved_series is None
                             and not state.recipe_matches and not state.recipe_series and bool(self.preferred_series))
        previous_build_target = self.build_target.currentData()
        previous_build_series = self.build_series.currentData()
        self.target.clear()
        self.target.addItem(tr("Kein Daily-Ziel"), "")
        self.build_target.clear()
        self.build_target.addItem(tr("Bitte auswählen"), "")
        for archive in state.options.archives:
            self.target.addItem(archive.name, archive.link)
            self.build_target.addItem(archive.name, archive.name)
            from .package_overview import archive_policy_name
            if target is None and ((use_policy_target and archive_policy_name(archive.link) == self.preferred_archive)
                                   or (not self.preferred_archive and archive.name == self.preferred_target)):
                target = archive.link
        self.target.setCurrentIndex(max(0, self.target.findData(target)))
        self.build_target.setCurrentIndex(max(0, self.build_target.findData(previous_build_target or
            (self.target.currentText() if self.target.currentData() else ""))))
        self.series.clear()
        self.build_series.clear()
        self.build_series.addItem(tr("Bitte auswählen"), "")
        default_series = ""
        for series in state.options.series:
            if use_policy_series and series.name in self.preferred_series:
                selected.add(series.link)
            item = QListWidgetItem(series.name)
            item.setData(Qt.ItemDataRole.UserRole, series.link)
            item.setCheckState(Qt.CheckState.Checked if series.link in selected else Qt.CheckState.Unchecked)
            self.series.addItem(item)
            self.build_series.addItem(series.name, series.name)
            if not default_series and series.link in selected:
                default_series = series.name
        self.build_series.setCurrentIndex(max(0, self.build_series.findData(previous_build_series or default_series)))
        self.saved_target = None
        self.saved_series = None
        self.options_loaded = True

    def show_summary(self):
        state, plan = self.state, self.plan()
        links = []
        if state and state.github_exists:
            links.append(("GitHub", "https://github.com/" + plan.full_name))
        if state and not self.private_only():
            if state.project_exists:
                links.append(("Launchpad", "https://launchpad.net/" + plan.project))
            if state.import_matches:
                links.append(("Git-Import", "https://code.launchpad.net/" + plan.path(self.account)))
            if state.recipe_matches:
                links.append(("Rezept", "https://code.launchpad.net/~" + self.account + "/+recipe/" + plan.recipe_name))
        html = "".join("<p><b>" + escape(tr(label)) + "</b><br><a href=\"" + escape(url, quote=True) +
                       "\">" + escape(url) + "</a></p>" for label, url in links)
        if self.private_only():
            html += "<p>" + escape(tr("Privates Repository: GitHub-Teil abgeschlossen; kein öffentlicher Import angelegt.")) + "</p>"
        if state and state.recipe_matches and not self.private_only():
            if state.recipe_daily is not None:
                html += "<p>" + escape(tr("Daily-Builds")) + ": " + escape(tr("Ja" if state.recipe_daily else "Nein")) + "</p>"
            if state.recipe_target:
                html += "<p>" + escape(tr("Ziel-PPA")) + ": " + escape(state.recipe_target) + "</p>"
            if state.recipe_series:
                html += "<p>" + escape(tr("Ubuntu-Serien")) + ": " + escape(", ".join(link.rstrip("/").rsplit("/", 1)[-1] for link in state.recipe_series)) + "</p>"
            if state.recipe_text:
                html += "<pre>" + escape(state.recipe_text) + "</pre>"
        self.summary.setHtml(html or escape(tr("Noch keine bestätigte Projektkette.")))

    def show_message(self, message, success=False):
        self.last_message = message
        self.status.setText(message + "\n" + tr("Status aktualisieren, um den aktuellen Remote-Zustand zu prüfen."))
        self.recheck = self.last_step not in ("inspect", "build")
        self.advance_after_inspect = success

    def after_request(self):
        if self.recheck:
            self.recheck = False
            self.send("inspect", advance=self.advance_after_inspect)

    def draft_key(self):
        if self.package_setup:
            return "project_assistant/" + self.account + "/package/" + self.package_identity + "/draft"
        return "project_assistant/" + self.account + "/draft"

    def save_draft(self):
        if self.settings is None or not self.repository.text().strip():
            return
        data = {"names": [field.text() for field in self.fields],
                "visibility": self.visibility.currentData(), "initialize": self.initialize.isChecked(),
                "title": self.project_title.text(), "summary": self.project_summary.text(),
                "branch": self.source_branch.text(), "version": self.version.text(),
                "packaging_source": self.packaging_source.text(), "packaging_ref": self.packaging_ref.text(),
                "text": self.editor.toPlainText(), "daily": self.daily.isChecked(),
                "target": self.saved_target if self.saved_target is not None else self.target.currentData() if self.options_loaded else None,
                "series": self.saved_series if self.saved_series is not None else self.checked_series() if self.options_loaded else None, "build_attempted": self.build_attempted}
        self.settings.setValue(self.draft_key(), json.dumps(data, ensure_ascii=False))

    def restore_draft(self):
        if self.settings is None:
            return
        try:
            data = json.loads(self.settings.value(self.draft_key(), "", type=str))
            if self.package_setup and tuple(data["names"][:2]) != (self.owner.text(), self.repository.text()):
                raise ValueError("Draft repository mismatch")
            for field, value in zip(self.fields, data["names"]):
                field.setText(value)
            for field, key in ((self.project_title, "title"), (self.project_summary, "summary"),
                               (self.source_branch, "branch"), (self.version, "version"),
                               (self.packaging_source, "packaging_source"), (self.packaging_ref, "packaging_ref")):
                field.setText(data.get(key, ""))
            self.visibility.setCurrentIndex(max(0, self.visibility.findData(data.get("visibility", True))))
            self.initialize.setChecked(data.get("initialize", True))
            self.daily.setChecked(data.get("daily", False))
            self.editor.setPlainText(data.get("text", ""))
            self.saved_target = data.get("target")
            self.saved_series = tuple(data["series"]) if data.get("series") is not None else None
            self.options_loaded = False
            self.build_attempted = data.get("build_attempted", False)
        except (ValueError, KeyError, TypeError):
            self.status.setText(tr("Gespeicherter Entwurf konnte nicht gelesen werden."))
            return
        self.resume_button.hide()
        self.show_page(0)
        self.send("inspect", advance=True)



class PackageSetupDialog(QDialog):
    """Compact automatic mode of the same project assistant, using its worker."""
    def __init__(self, account, github, submit, parent=None, *, target="", branch="",
                 project="", recipe="", import_name="", preferred_series=(), preferred_archive="", codex=None,
                 german=True, open_sync_recipe=None):
        super().__init__(parent)
        self.open_sync_recipe = open_sync_recipe
        self.sync_receipt = None
        self.sync_pending = None
        self.account, self.github, self.submit = account, github, submit
        self.preferred_target, self.preferred_series = target, tuple(preferred_series)
        self.preferred_archive = preferred_archive
        self.preferred_branch = branch
        self.reviewed = None
        self.draft = None
        self.running = False
        self.recheck = False
        self.job_id = ""
        self.setWindowTitle(tr("Zu Launchpad hinzufügen"))
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.resize(690, 590)
        layout = QVBoxLayout(self)
        source = QLabel("GitHub · " + github + "\nLaunchpad · ~" + account)
        source.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(source)
        self.form_widget = QWidget()
        form = QFormLayout(self.form_widget)
        suggestion = ProjectAssistantDialog.suggest_name(github.split("/", 1)[1])
        self.project = QLineEdit(project or suggestion)
        self.branch = QComboBox()
        self.branch.setEditable(True)
        self.branch.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.branch.setEditText(branch)
        self.recipe_name = QLineEdit(recipe or suggestion)
        self.import_name = QLineEdit(import_name or suggestion)
        self.version = QLineEdit("{debupstream}-0~{revtime}")
        self.description = QLineEdit()
        self.target = QComboBox()
        self.series = QListWidget()
        self.series.setMaximumHeight(115)
        self.daily = QCheckBox(tr("Daily-Builds aktivieren"))
        self.first_build = QCheckBox(tr("Erste Builds für alle gewählten Serien anfordern"))
        self.first_build.setChecked(True)
        for label, field in (("Quellbranch / Ref", self.branch), ("Launchpad-Projekt", self.project),
                             ("Ziel-PPA", self.target), ("Ubuntu-Serien", self.series),
                             ("Rezeptname", self.recipe_name)):
            form.addRow(tr(label), field)
        form.addRow(self.daily)
        form.addRow(self.first_build)
        self.advanced = QCheckBox(tr("Erweiterte Einstellungen"))
        form.addRow(self.advanced)
        self.advanced_fields = QWidget()
        extra = QFormLayout(self.advanced_fields)
        extra.setContentsMargins(0, 0, 0, 0)
        for label, field in (("Import-Name", self.import_name), ("Versionsmuster", self.version),
                             ("Beschreibung", self.description)):
            extra.addRow(tr(label), field)
        self.packaging_repository = QLineEdit()
        self.packaging_repository.setPlaceholderText("owner/repository")
        self.packaging_branch = QLineEdit()
        self.packaging_import = QLineEdit()
        for label, field in (("Separates Packaging-Repository (optional)", self.packaging_repository),
                             ("Packaging-Branch (optional)", self.packaging_branch),
                             ("Packaging-Importname (optional)", self.packaging_import)):
            extra.addRow(tr(label), field)
        self.advanced_fields.hide()
        self.advanced.toggled.connect(self.advanced_fields.setVisible)
        form.addRow(self.advanced_fields)
        self.sync_button = QPushButton(tr("Fremdpaketierung auf Updates vergleichen …"))
        self.sync_button.setObjectName("compareAdoptedPackaging")
        self.sync_button.clicked.connect(self.compare_adopted_packaging)
        form.addRow(self.sync_button)
        layout.addWidget(self.form_widget)
        self.preview = QTextBrowser()
        self.preview.setOpenExternalLinks(True)
        self.preview.hide()
        layout.addWidget(self.preview, 1)
        self.adoption_result = None
        self.sync_review = None
        self.sync_edits = {}
        self.sync_choices = QListWidget()
        self.sync_choices.hide()
        layout.addWidget(self.sync_choices)
        self.sync_edit = QPushButton(tr("Ausgewählte Konfliktdatei bearbeiten …"))
        self.sync_edit.clicked.connect(self.edit_sync_file)
        self.sync_edit.hide()
        layout.addWidget(self.sync_edit)
        self.sync_prepare = QPushButton(tr("Synchronisierungsentwurf erstellen …"))
        self.sync_prepare.clicked.connect(self.prepare_sync)
        self.sync_prepare.hide()
        layout.addWidget(self.sync_prepare)
        self.sync_next = QPushButton(tr("Vorhandene Rezepte prüfen"))
        self.sync_next.setObjectName("syncNextRecipes")
        self.sync_next.clicked.connect(self.review_sync_recipes)
        self.sync_next.hide()
        layout.addWidget(self.sync_next)
        self.sync_recipes = QComboBox()
        self.sync_recipes.currentIndexChanged.connect(self.update_sync_import_actions)
        self.sync_recipes.hide()
        layout.addWidget(self.sync_recipes)
        self.sync_recipe_edit = QPushButton(tr("Rezept und Versionsmuster bearbeiten"))
        self.sync_recipe_edit.clicked.connect(lambda: self.follow_sync_recipe("edit"))
        self.sync_recipe_edit.hide()
        layout.addWidget(self.sync_recipe_edit)
        self.sync_imports = QComboBox()
        self.sync_imports.currentIndexChanged.connect(self.update_sync_request_actions)
        self.sync_imports.hide()
        layout.addWidget(self.sync_imports)
        self.sync_import_open = QPushButton(tr("Ausgewählten Git-Import öffnen / anfordern"))
        self.sync_import_open.clicked.connect(self.open_selected_sync_import)
        self.sync_import_open.hide()
        layout.addWidget(self.sync_import_open)
        self.sync_version_apply = QPushButton(tr("Versionsvorschlag übernehmen und speichern"))
        self.sync_version_apply.clicked.connect(lambda: self.request_sync_action("sync_version"))
        self.sync_version_apply.hide()
        layout.addWidget(self.sync_version_apply)
        self.sync_import_request = QPushButton(tr("Ausgewählten Import anfordern"))
        self.sync_import_request.clicked.connect(lambda: self.request_sync_action("sync_import"))
        self.sync_import_request.hide()
        layout.addWidget(self.sync_import_request)
        self.sync_build_request = QPushButton(tr("Build für geprüfte Serie anfordern"))
        self.sync_build_request.clicked.connect(lambda: self.request_sync_action(
            "sync_build" if getattr(self.sync_recipes.currentData(), "imports_ready", False) else "sync_continue"))
        self.sync_build_request.hide()
        layout.addWidget(self.sync_build_request)
        self.sync_build_observations = QComboBox()
        self.sync_build_observations.currentIndexChanged.connect(self.update_sync_build_details)
        self.sync_build_observations.hide()
        layout.addWidget(self.sync_build_observations)
        self.sync_build_detail = QPushButton(tr("Angeforderten Build öffnen"))
        self.sync_build_detail.clicked.connect(lambda: self.open_sync_build("build_details"))
        self.sync_build_detail.hide()
        layout.addWidget(self.sync_build_detail)
        self.sync_build_diagnose = QPushButton(tr("Fehler analysieren und beheben"))
        self.sync_build_diagnose.clicked.connect(lambda: self.open_sync_build("diagnose"))
        self.sync_build_diagnose.hide()
        layout.addWidget(self.sync_build_diagnose)
        self.sync_recipe_build = QPushButton(tr("Paketstatus / Import und Build prüfen"))
        self.sync_recipe_build.clicked.connect(lambda: self.follow_sync_recipe("status"))
        self.sync_recipe_build.hide()
        layout.addWidget(self.sync_recipe_build)
        self.sync_recipe_history = QPushButton(tr("Buildverlauf und Fehlerursache ansehen"))
        self.sync_recipe_history.clicked.connect(lambda: self.follow_sync_recipe("history"))
        self.sync_recipe_history.hide()
        layout.addWidget(self.sync_recipe_history)
        self.adoption_choices = QComboBox()
        self.adoption_choices.hide()
        layout.addWidget(self.adoption_choices)
        self.adoption_button = QPushButton(tr("Ausgewählte Debian-Paketierung übernehmen …"))
        self.adoption_button.clicked.connect(self.adopt_template)
        self.adoption_button.hide()
        layout.addWidget(self.adoption_button)
        self.adoption_version = QLineEdit()
        self.adoption_version.setPlaceholderText(tr("Eigene Debian-Version (leer: automatisch)"))
        self.adoption_version.hide()
        layout.addWidget(self.adoption_version)
        self.adoption_patch_button = QPushButton(tr("Quilt-Datei bearbeiten und erneut prüfen …"))
        self.adoption_patch_button.clicked.connect(self.edit_adopted_patch)
        self.adoption_patch_button.hide()
        layout.addWidget(self.adoption_patch_button)
        self.status = QLabel(tr("GitHub-Branches, PPAs und Ubuntu-Serien werden geladen …"))
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        self.reload = QPushButton(tr("Optionen laden"))
        self.reload.clicked.connect(self.load)
        self.review_button = QPushButton(tr("Paketierungsplan prüfen"))
        self.review_button.clicked.connect(lambda: self.review())
        from .ui_codex import AIActionButton
        ai_label = "KI-Paketierung vorschlagen …" if german else "Suggest packaging with AI …"
        ai_setup_note = ("KI erforderlich: optionale KI in den Einstellungen einrichten." if german else
                         "AI required: configure optional AI in Settings.")
        self.ai_review_button = (codex.action_button(ai_label,
                                 lambda config: self.review(use_ai=True), german=german, parent=self) if codex else
                                 AIActionButton(ai_label, lambda: None,
                                 lambda: self.status.setText(ai_setup_note),
                                 lambda config: None, german=german, parent=self))
        self.ai_review_button.setObjectName("packageSetupAIReview")
        layout.addWidget(self.ai_review_button)
        self.confirm_button = QPushButton(tr("Paketierung bestätigen und starten"))
        self.confirm_button.clicked.connect(self.confirm)
        self.confirm_button.hide()
        self.edit_button = QPushButton(tr("Zurück"))
        self.edit_button.clicked.connect(self.edit)
        self.edit_button.hide()
        self.check_button = QPushButton(tr("Auftrag erneut prüfen"))
        self.check_button.clicked.connect(lambda: self.request("advance", self.job_id))
        self.check_button.hide()
        self.cancel_button = QPushButton(tr("Auftrag anhalten"))
        self.cancel_button.clicked.connect(lambda: self.request("cancel", self.job_id))
        self.cancel_button.hide()
        for button in (self.reload, self.edit_button, self.review_button, self.confirm_button,
                       self.check_button, self.cancel_button):
            actions.addWidget(button)
        layout.addLayout(actions)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.review_button.setEnabled(False)

    def plan(self):
        owner, repository = self.github.split("/", 1)
        return ProjectPlan(owner, repository, self.project.text().strip(),
                           self.import_name.text().strip(), self.recipe_name.text().strip())

    def request(self, mode, payload):
        if self.running:
            return
        self.busy(True)
        self.status.setText(tr("Auftrag läuft …") if mode in ("commit_draft", "commit_sync", "confirm", "advance", "cancel", "sync_version", "sync_import", "sync_build", "sync_continue")
                            else tr("Abfrage läuft …"))
        self.submit(mode, payload)

    def load(self):
        self.request("options", self.plan())

    def review(self, *, use_ai=False):
        selected = tuple(self.series.item(i).data(Qt.ItemDataRole.UserRole)
                         for i in range(self.series.count())
                         if self.series.item(i).checkState() == Qt.CheckState.Checked)
        if not self.target.currentData() or not selected:
            self.status.setText(tr("Bitte Ziel-PPA und Ubuntu-Serien auswählen."))
            return
        p = self.plan()
        self.request("review_ai" if use_ai else "review", (p, self.branch.currentText().strip(), self.version.text().strip(),
                     (p.project, p.repository, self.description.text()), self.description.text(),
                     self.target.currentData(), selected, self.daily.isChecked(), self.first_build.isChecked(),
                     (self.packaging_repository.text(), self.packaging_branch.text(), self.packaging_import.text())))

    def show_choices(self, choices):
        old = self.branch.currentText().strip() or self.preferred_branch or choices.default_branch
        self.branch.clear()
        self.branch.addItems(list(dict.fromkeys((choices.default_branch, *choices.branches))))
        self.branch.setEditText(old)
        self.target.clear()
        self.target.addItem(tr("Bitte auswählen"), "")
        from .package_overview import archive_policy_name
        for archive in choices.options.archives:
            self.target.addItem(archive.name, archive.link)
            if archive.link == self.preferred_target or (not self.preferred_target
                    and archive_policy_name(archive.link) == self.preferred_archive):
                self.target.setCurrentIndex(self.target.count() - 1)
        self.series.clear()
        for series in choices.options.series:
            item = QListWidgetItem(series.name)
            item.setData(Qt.ItemDataRole.UserRole, series.link)
            item.setCheckState(Qt.CheckState.Checked if series.name in self.preferred_series
                               or series.link in self.preferred_series else Qt.CheckState.Unchecked)
            self.series.addItem(item)
        self.review_button.setEnabled(bool(choices.options.archives and choices.options.series))
        note = tr("Weitere Branches können über ihren exakten Namen eingegeben werden.") if choices.has_more else ""
        if self.preferred_target and self.target.currentData() != self.preferred_target:
            note += "\n" + tr("Drop-Ziel nicht verfügbar; bitte eine andere PPA ausdrücklich auswählen.")
        self.status.setText(note.strip() or tr("Quelle und Ziel konfigurieren."))

    def compare_adopted_packaging(self):
        if self.running:
            return
        repository = self.packaging_repository.text().strip() or self.github
        branch = self.packaging_branch.text().strip() or (self.branch.currentText().strip() if repository == self.github else "")
        if not branch:
            self.status.setText(tr("Bitte den exakten Packaging-Branch angeben."))
            return
        old, ok = QInputDialog.getText(self, tr("Bisherige Quellpublikation"), tr("Launchpad-Quellpublikationslink (leer: Changelog-Herkunft verwenden)"))
        if not ok:
            return
        new, ok = QInputDialog.getText(self, tr("Neue Quellpublikation"), tr("Launchpad-Quellpublikationslink (leer: neueste gefundene Version)"))
        if ok:
            self.request("compare_adoption", (repository, branch, old.strip(), new.strip(), (self.github, self.branch.currentText().strip())))

    def show_adoption_comparison(self, report):
        self.draft = self.reviewed = None
        self.sync_review = report
        self.sync_edits = {}
        self.sync_choices.clear()
        for f in report.files:
            if f.path == "debian/changelog" or f.new[0] is None or f.state not in ("donor-update", "conflict"):
                continue
            item = QListWidgetItem(f.path + (" · Konflikt" if f.state == "conflict" else " · übernehmbar"))
            item.setData(Qt.ItemDataRole.UserRole, f.path)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if f.state == "donor-update" else Qt.CheckState.Unchecked)
            self.sync_choices.addItem(item)
        self.sync_choices.show()
        self.sync_edit.show()
        self.sync_prepare.show()
        self.form_widget.hide()
        self.preview.setPlainText(report.report)
        self.preview.show()
        self.reload.hide()
        self.review_button.hide()
        self.ai_review_button.hide()
        self.confirm_button.hide()
        self.edit_button.show()
        self.status.setText(tr("Drei-Wege-Vergleich: Eigene Änderungen prüfen; noch keine Dateien geändert."))

    def edit_sync_file(self):
        item = self.sync_choices.currentItem()
        if self.running or not self.sync_review or not item:
            return
        path = item.data(Qt.ItemDataRole.UserRole)
        f = next(f for f in self.sync_review.files if f.path == path)
        if not sync_text_editable(f):
            self.status.setText(tr("Binärdatei oder Link: Fremdfassung übernehmen oder lokale Fassung behalten."))
            return
        text, ok = QInputDialog.getMultiLineText(self, tr("Datei zusammenführen"), path, self.sync_edits.get(path, f.local[0] or f.new[0]))
        if ok:
            self.sync_edits[path] = text
            item.setCheckState(Qt.CheckState.Unchecked)
            item.setText(path + " · eigener Entwurf")

    def prepare_sync(self):
        if self.running or not self.sync_review:
            return
        target = self.target.currentData()
        series = tuple(self.series.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.series.count())
                       if self.series.item(i).checkState() == Qt.CheckState.Checked)
        if not target or not series:
            self.status.setText(tr("Zurück: Ziel-PPA und Ubuntu-Serien für Versionsprüfung auswählen."))
            return
        author, ok = QInputDialog.getText(self, tr("Changelog-Autor"), tr("Name <E-Mail>"))
        if not ok or not author.strip():
            return
        version, ok = QInputDialog.getText(self, tr("Debian-Version"), tr("Leer: automatische höhere Version"))
        if not ok:
            return
        selected = tuple(self.sync_choices.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.sync_choices.count())
                         if self.sync_choices.item(i).checkState() == Qt.CheckState.Checked)
        self.request("prepare_sync", (self.sync_review, selected, tuple((p, v) for p, v in self.sync_edits.items() if p not in selected), author.strip(), version.strip(), target, series))

    def show_sync_draft(self, draft):
        self.draft = draft
        self.sync_choices.hide()
        self.sync_edit.hide()
        self.sync_prepare.hide()
        self.preview.setPlainText(draft.repository + " · " + draft.branch + " @ " + draft.head + "\n\n" + "\n".join(draft.quilt_evidence) + "\n\n" + draft.diff)
        self.confirm_button.setText(tr("Synchronisierung in GitHub committen"))
        self.confirm_button.show()
        self.status.setText(tr("Entwurf prüfen. Noch keine Änderungen in GitHub oder Launchpad."))

    def show_sync_commit(self, sha):
        self.sync_receipt = (self.sync_pending, sha) if self.sync_pending else None
        self.sync_pending = None
        self.preview.setPlainText(tr("GitHub-Commit bestätigt: ") + sha + "\n\n" + tr("Was möchtest du als Nächstes tun?"))
        self.status.setText(tr("Paketierung synchronisiert. Launchpad-Build noch nicht gestartet."))
        self.confirm_button.hide()
        self.sync_next.setVisible(self.sync_receipt is not None)
        self.edit_button.show()

    def restore_sync_commit(self, draft, sha):
        self.sync_pending = draft
        self.form_widget.hide()
        self.preview.show()
        self.reload.hide()
        self.review_button.hide()
        self.ai_review_button.hide()
        self.show_sync_commit(sha)
        self.edit_button.hide()

    def review_sync_recipes(self):
        if self.running or not self.sync_receipt:
            return
        self.sync_recipes.clear()
        for widget in (self.sync_recipes, self.sync_recipe_edit, self.sync_recipe_build, self.sync_recipe_history, self.sync_imports, self.sync_import_open, self.sync_version_apply, self.sync_import_request, self.sync_build_request, self.sync_build_observations, self.sync_build_detail, self.sync_build_diagnose):
            widget.hide()
        self.request("sync_recipes", self.sync_receipt)

    def show_sync_recipes(self, page):
        self.preview.setPlainText(page.summary)
        self.sync_recipes.clear()
        for row in page.rows:
            self.sync_recipes.addItem(row.cells[0] + " · " + row.cells[-1], row)
        available = bool(page.rows and self.open_sync_recipe)
        for widget in (self.sync_recipes, self.sync_recipe_edit, self.sync_recipe_build, self.sync_recipe_history, self.sync_imports, self.sync_import_open, self.sync_version_apply, self.sync_import_request, self.sync_build_request, self.sync_build_observations, self.sync_build_detail, self.sync_build_diagnose):
            widget.setVisible(available)
        self.update_sync_import_actions()
        self.status.setText(tr("Rezept auswählen oder erneut prüfen. Keine Remote-Änderung."))

    def update_sync_import_actions(self, *_):
        # The combo can emit during dialog initialization.
        if not hasattr(self, "sync_imports"):
            return
        self.sync_imports.clear()
        row = self.sync_recipes.currentData()
        for item in getattr(row, "imports", ()):
            label = item.github + " · " + item.branch + (" · aktuell" if item.ready else " · prüfen")
            self.sync_imports.addItem(label, item)
        available = bool(self.sync_imports.count() and self.open_sync_recipe)
        self.sync_imports.setVisible(available)
        self.sync_import_open.setVisible(available)
        self.update_sync_request_actions()
        self.update_sync_build_observations()

    def update_sync_request_actions(self, *_):
        if not hasattr(self, "sync_build_request"):
            return
        row = self.sync_recipes.currentData()
        item = self.sync_imports.currentData()
        self.sync_version_apply.setVisible(bool(getattr(row, "proposed_text", "")))
        self.sync_import_request.setVisible(bool(item and not item.ready))
        ready = bool(getattr(row, "imports_ready", False))
        self.sync_build_request.setText(tr("Build für geprüfte Serie anfordern") if ready else
                                        tr("Import aktualisieren und anschließend Build anfordern"))
        self.sync_build_request.setVisible(bool(getattr(row, "imports", ())))

    def update_sync_build_observations(self):
        if not hasattr(self, "sync_build_observations"):
            return
        self.sync_build_observations.clear()
        for observation in getattr(self.sync_recipes.currentData(), "builds", ()):
            self.sync_build_observations.addItem(observation.summary, observation)
        self.sync_build_observations.setVisible(bool(self.sync_build_observations.count()))
        self.update_sync_build_details()

    def update_sync_build_details(self, *_):
        if not hasattr(self, "sync_build_diagnose"):
            return
        observation = self.sync_build_observations.currentData()
        self.sync_build_detail.setVisible(bool(observation and observation.details and self.open_sync_recipe))
        self.sync_build_diagnose.setVisible(bool(observation and observation.failed and self.open_sync_recipe))

    def open_sync_build(self, action):
        observation = self.sync_build_observations.currentData()
        if not self.running and self.sync_receipt and self.open_sync_recipe and observation and observation.details:
            if action != "diagnose" or observation.failed:
                self.open_sync_recipe(action, observation)

    def request_sync_action(self, action):
        row = self.sync_recipes.currentData()
        if self.running or not self.sync_receipt or row is None:
            return
        extra = ()
        if action == "sync_version":
            if not getattr(row, "proposed_text", ""):
                return
            message = row.recipe_link + "\n\n" + row.previous_text + "\n→\n" + row.proposed_text
        elif action == "sync_import":
            item = self.sync_imports.currentData()
            if item is None or item.ready:
                return
            extra = (self.sync_imports.currentIndex(),)
            message = item.summary
        elif action in ("sync_build", "sync_continue"):
            if not getattr(row, "imports", ()) or (action == "sync_build" and not row.imports_ready):
                return
            series, ok = QInputDialog.getItem(self, tr("Ubuntu-Serie"), tr("Build-Ziel"),
                                              list(row.selected_series), 0, False)
            if not ok:
                return
            extra = (series,)
            message = row.recipe_link + "\n" + row.archive_link + "\n" + series + "\n\n" + "\n".join(i.summary for i in row.imports)
            if action == "sync_continue":
                message = tr("Fehlende Importe anfordern und nach bestätigten Ref-Ständen genau einen Build starten. Auftrag bleibt gespeichert und wird bei aktiver Anmeldung fortgesetzt; jederzeit anhaltbar.") + "\n\n" + message
        else:
            return
        if QMessageBox.question(self, tr("Aktion bestätigen"), message) == QMessageBox.StandardButton.Yes:
            self.request(action, (*self.sync_receipt, row, *extra))

    def show_sync_action(self, message):
        self.sync_recipes.clear()
        for widget in (self.sync_recipes, self.sync_recipe_edit, self.sync_recipe_build, self.sync_recipe_history,
                       self.sync_imports, self.sync_import_open, self.sync_version_apply, self.sync_import_request,
                       self.sync_build_request, self.sync_build_observations, self.sync_build_detail, self.sync_build_diagnose):
            widget.hide()
        self.preview.setPlainText(message + "\n\n" + tr("Vorhandene Rezepte erneut prüfen, um den Ablauf fortzusetzen."))
        self.status.setText(message)

    def open_selected_sync_import(self):
        item = self.sync_imports.currentData()
        if not self.running and item and self.sync_receipt and self.open_sync_recipe:
            self.open_sync_recipe("import", item)

    def follow_sync_recipe(self, action):
        row = self.sync_recipes.currentData()
        if not self.running and row and self.open_sync_recipe and self.sync_receipt:
            self.open_sync_recipe(action, row)

    def adopt_template(self):
        if self.running or not self.adoption_result or self.adoption_choices.currentData() is None:
            return
        author, ok = QInputDialog.getText(self, tr("Changelog-Autor"), tr("Name <E-Mail>"))
        if ok and author.strip():
            self.request("adopt_template", (self.adoption_result, self.adoption_choices.currentData(), author.strip(), self.adoption_version.text().strip()))

    def edit_adopted_patch(self):
        if self.running or not self.draft:
            return
        files = {item.path: item.after for item in self.draft.files
                 if item.path.startswith("debian/patches/") and packaging_text(item.after, item.mode)}
        if not files:
            return
        path, ok = QInputDialog.getItem(self, tr("Quilt-Datei auswählen"), tr("Datei"), sorted(files), 0, False)
        if not ok:
            return
        text, ok = QInputDialog.getMultiLineText(self, tr("Quilt-Datei bearbeiten"), path, files[path])
        if ok and text != files[path]:
            self.request("revise_adoption", (self.adoption_result, self.draft, path, text))

    def show_templates(self, message, result, draft=None):
        from .packaging_templates import template_summary
        self.reviewed = None
        self.draft = draft
        self.adoption_result = result
        self.adoption_choices.clear()
        if result.adoption_source and not draft:
            for candidate in result.candidates:
                self.adoption_choices.addItem(candidate.name + " " + candidate.version + " · " + candidate.archive, candidate)
        self.adoption_choices.setVisible(self.adoption_choices.count() > 0)
        self.adoption_button.setVisible(self.adoption_choices.count() > 0)
        self.adoption_version.setVisible(self.adoption_choices.count() > 0)
        self.adoption_patch_button.setVisible(bool(draft and result.adoption_source and not result.proposal_patch
            and any(item.path.startswith("debian/patches/") and packaging_text(item.after, item.mode)
                    for item in draft.files)))
        self.form_widget.hide()
        proposal = ("KI-Paketierungsvorschlag (ungeprüft)\n\n" + result.proposal + "\n\n" +
                    result.proposal_patch + "\n\n" if result.proposal else "")
        if draft:
            from .project_assistant import package_setup_summary
            proposal = ("Geprüfter Datei-Entwurf (Build noch nicht getestet)\nGitHub: " +
                        draft.repository + " · " + draft.branch + " @ " + draft.head +
                        "\n\n" + "\n".join(draft.quilt_evidence) + "\n\n" + draft.diff + "\n\n" + package_setup_summary(draft.setup).replace("Keine GitHub-Änderungen. ", "GitHub: oben angezeigte Debian-Dateien committen. ") +
                        "\n\n" + result.proposal + "\n\n")
        self.preview.setHtml("<pre style='white-space:pre-wrap'>" + escape(proposal + template_summary(result))
                             + "</pre><p><a href='" + escape(result.global_url, quote=True)
                             + "'>Weitere öffentliche PPAs auf Launchpad suchen</a></p>")
        self.preview.show()
        self.reload.hide()
        self.review_button.hide()
        self.ai_review_button.show()
        self.confirm_button.setVisible(draft is not None)
        self.confirm_button.setText(tr("Paketierung in GitHub committen") if draft else tr("Paketierung bestätigen und starten"))
        self.edit_button.show()
        self.status.setText("KI-Paketierungsvorschlag erstellt (noch nicht geprüft)." if result.proposal_patch else
                            "Paketierung fehlt. Vorlagenkandidaten gefunden." if result.candidates or result.github_candidates
                            else "Paketierung fehlt. Keine Vorlage in den geprüften Quellen gefunden.")
        if draft:
            self.status.setText("Dateien und Ziel geprüft. Commit bestätigen; Launchpad-Build folgt separat.")
        self.status.setToolTip(message)

    def show_draft_commit(self, sha, setup, error):
        self.draft = None
        if setup is not None:
            self.show_review(setup)
            self.status.setText("GitHub-Commit " + sha[:12] + " bestätigt. Launchpad-Paketierung jetzt starten.")
        else:
            self.edit()
            self.status.setText("GitHub-Commit " + sha[:12] + " bestätigt; Launchpad-Plan erneut prüfen: " + error)

    def show_review(self, setup):
        self.adoption_choices.hide()
        self.adoption_button.hide()
        self.adoption_version.hide()
        self.adoption_patch_button.hide()
        from .project_assistant import package_setup_summary
        self.draft = None
        self.reviewed = setup
        self.confirm_button.setText(tr("Paketierung bestätigen und starten"))
        self.form_widget.hide()
        self.preview.setPlainText(package_setup_summary(setup))
        self.preview.show()
        self.reload.hide()
        self.review_button.hide()
        self.ai_review_button.hide()
        self.edit_button.show()
        self.confirm_button.show()
        self.status.setText(tr("Noch keine Änderungen in Launchpad. Bitte den konkreten Plan bestätigen."))

    def edit(self):
        self.sync_receipt = self.sync_pending = None
        self.sync_recipes.clear()
        for widget in (self.sync_next, self.sync_recipes, self.sync_recipe_edit, self.sync_recipe_build, self.sync_recipe_history, self.sync_imports, self.sync_import_open, self.sync_version_apply, self.sync_import_request, self.sync_build_request, self.sync_build_observations, self.sync_build_detail, self.sync_build_diagnose):
            widget.hide()
        self.adoption_choices.hide()
        self.adoption_button.hide()
        self.adoption_version.hide()
        self.adoption_patch_button.hide()
        self.sync_choices.hide()
        self.sync_edit.hide()
        self.sync_prepare.hide()
        self.sync_review = None
        self.sync_edits = {}
        self.draft = None
        self.reviewed = None
        self.form_widget.show()
        self.preview.hide()
        self.reload.show()
        self.review_button.show()
        self.ai_review_button.show()
        self.edit_button.hide()
        self.confirm_button.hide()

    def confirm(self):
        if self.draft is not None and not self.running:
            draft = self.draft
            self.draft = None
            self.adoption_patch_button.hide()
            self.confirm_button.hide()
            if draft.setup is None:
                self.sync_pending = draft
            self.request("commit_sync" if draft.setup is None else "commit_draft", draft)
            return
        if self.reviewed is not None and not self.job_id:
            self.job_id = self.reviewed.job_id
            self.confirm_button.hide()
            self.edit_button.hide()
            self.request("confirm", self.reviewed)

    def show_progress(self, progress):
        self.job_id = progress.job_id
        if progress.job_id.startswith("sync-"):
            self.sync_recipes.clear()
            for widget in (self.sync_next, self.sync_recipes, self.sync_recipe_edit, self.sync_recipe_build,
                           self.sync_recipe_history, self.sync_imports, self.sync_import_open, self.sync_version_apply,
                           self.sync_import_request, self.sync_build_request, self.sync_build_observations,
                           self.sync_build_detail, self.sync_build_diagnose):
                widget.hide()
        self.form_widget.hide()
        self.reload.hide()
        self.review_button.hide()
        self.ai_review_button.hide()
        self.confirm_button.hide()
        self.edit_button.hide()
        self.preview.setHtml("".join("<p>" + escape(step + " · " + state) +
            ("<br><a href=\"" + escape(link, quote=True) + "\">" + escape(link) + "</a>" if link else "") +
            "</p>" for step, state, link in progress.steps))
        self.preview.show()
        self.status.setText(progress.message)
        active = progress.state not in ("complete", "cancelled")
        self.check_button.setVisible(active)
        self.cancel_button.setVisible(active)

    def show_error(self, message):
        self.status.setText(message)
        if self.job_id:
            self.check_button.show()
            self.cancel_button.show()

    def busy(self, value):
        self.running = value
        self.adoption_choices.setEnabled(not value)
        self.adoption_button.setEnabled(not value)
        self.adoption_version.setEnabled(not value)
        self.adoption_patch_button.setEnabled(not value)
        self.sync_choices.setEnabled(not value)
        self.sync_edit.setEnabled(not value)
        self.sync_prepare.setEnabled(not value)
        for widget in (self.sync_next, self.sync_recipes, self.sync_recipe_edit, self.sync_recipe_build, self.sync_recipe_history, self.sync_imports, self.sync_import_open, self.sync_version_apply, self.sync_import_request, self.sync_build_request, self.sync_build_observations, self.sync_build_detail, self.sync_build_diagnose):
            widget.setEnabled(not value)
        self.form_widget.setEnabled(not value)
        for button in (self.reload, self.edit_button, self.confirm_button, self.check_button, self.cancel_button):
            button.setEnabled(not value)
        self.review_button.setEnabled(not value and self.target.count() > 1 and self.series.count() > 0)
        self.ai_review_button.setEnabled(not value)
        self.ai_review_button.refresh()

    def after_request(self):
        pass
