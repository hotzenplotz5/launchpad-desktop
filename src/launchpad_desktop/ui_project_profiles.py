"""Native tiles use the existing MainWindow worker for remote resources."""
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QToolButton,
                               QScrollArea, QComboBox, QDialog, QFormLayout, QLineEdit, QBoxLayout,
                               QPlainTextEdit, QFileDialog, QDialogButtonBox, QMessageBox, QStyle, QListWidget, QListWidgetItem, QInputDialog, QMenu, QTreeWidget, QTreeWidgetItem)
from .i18n import tr
from .project_profiles import load_profiles, save_profiles, profile, selected_profile, save_selection, move_profile, resource_entries

class WorkspaceProjectTree(QTreeWidget):
    """Prefer the height of visible rows, not an empty expanding viewport."""

    def sizeHint(self):
        hint = super().sizeHint()
        # A long project/file tree scrolls independently; a single project
        # consumes just one row. Keep the traversal bounded.
        row_height = max(36, self.fontMetrics().height() + 16,
                         self.iconSize().height() + 12)
        height = 0
        count = 0
        item = self.topLevelItem(0)
        while item is not None and count < 10:
            height += max(row_height, item.sizeHint(0).height())
            count += 1
            item = self.itemBelow(item)
        hint.setHeight(max(row_height, height) + 2 * self.frameWidth() + 6)
        return hint

    def minimumSizeHint(self):
        hint = super().minimumSizeHint()
        hint.setHeight(max(36, self.fontMetrics().height() + 16) + 2 * self.frameWidth())
        return hint


class ProjectProfilesPanel(QWidget):
    selection_changed = Signal(object)
    project_opened = Signal(object)
    sources_requested = Signal(object)
    inventory_changed = Signal(object, bool, str)
    launchpad_inventory_changed = Signal(object, object, bool, str)

    def __init__(self, settings, open_resource, parent=None):
        super().__init__(parent)
        self.settings, self.open_resource = settings, open_resource
        self.account, self.profiles, self.selected = "", (), None
        self.home_mode = False
        self.discovered_counts = {}
        self.tile_buttons = {}
        self.repository_choices = lambda: ()
        self.request_repository_choices = lambda: None
        self.request_launchpad_choices = lambda: None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        head = self.head = QHBoxLayout()
        heading = QLabel(tr("Meine Projekte"))
        heading.setObjectName("railHeading")
        head.addWidget(heading, 1)
        self.add = QPushButton(tr("+ Neues Projekt"))
        self.edit = QPushButton(tr("Projekt bearbeiten"))
        self.remove = QPushButton(tr("Projektkachel entfernen"))
        self.left = QPushButton("←")
        self.right = QPushButton("→")
        self.left.setToolTip(tr("Projekt nach links verschieben"))
        self.right.setToolTip(tr("Projekt nach rechts verschieben"))
        self.left.setAccessibleName(self.left.toolTip())
        self.right.setAccessibleName(self.right.toolTip())
        for button, callback in ((self.add, self.create_project),
                                 (self.edit, lambda: self.edit_profile(self.selected)),
                                 (self.remove, self.remove_profile),
                                 (self.left, lambda: self.move(-1)),
                                 (self.right, lambda: self.move(1))):
            button.clicked.connect(callback)
            head.addWidget(button)
        layout.addLayout(head)
        self.management_menu = QMenu(self.edit)
        self.manage_edit = self.management_menu.addAction(tr("Projekt bearbeiten"), lambda: self.edit_profile(self.selected))
        self.management_menu.addSeparator()
        self.manage_up = self.management_menu.addAction(tr("Projekt nach oben verschieben"), lambda: self.move(-1))
        self.manage_down = self.management_menu.addAction(tr("Projekt nach unten verschieben"), lambda: self.move(1))
        self.management_menu.addSeparator()
        self.manage_remove = self.management_menu.addAction(tr("Lokales Projekt entfernen"), self.remove_profile)
        self.empty_hint = QLabel(tr("Noch kein Projekt angelegt. Mit + Neues Projekt GitHub-Repositories und Launchpad-Rezepte zusammenfassen."))
        self.empty_hint.setWordWrap(True)
        layout.addWidget(self.empty_hint)
        scroll = self.project_scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMaximumHeight(180)
        self.tiles = QWidget()
        self.tile_layout = QHBoxLayout(self.tiles)
        self.tile_layout.setContentsMargins(0, 0, 0, 0)
        scroll.setWidget(self.tiles)
        layout.addWidget(scroll)
        self.workspace_editor = None
        self.workspace_items = {}
        self.workspace_folders = {}
        self.project_list = WorkspaceProjectTree()
        self.project_list.setRootIsDecorated(False)
        self.project_list.itemExpanded.connect(self.project_list.updateGeometry)
        self.project_list.itemCollapsed.connect(self.project_list.updateGeometry)
        self.project_list.setHeaderHidden(True)
        self.project_list.setUniformRowHeights(False)
        self.project_list.setObjectName("workspaceProjectList")
        self.project_list.itemClicked.connect(self.activate_project_item)
        self.project_list.itemActivated.connect(self.activate_project_item)
        layout.addWidget(self.project_list, 1)
        self.resource_row = QWidget()
        row = QHBoxLayout(self.resource_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.resources = QComboBox()
        row.addWidget(self.resources, 1)
        self.open = QPushButton(tr("Ressource öffnen"))
        self.actions = QPushButton("GitHub Actions")
        self.chain = QPushButton(tr("Projektverwaltung"))
        self.open.clicked.connect(lambda: self.activate(False))
        self.actions.clicked.connect(lambda: self.activate(True))
        self.chain.clicked.connect(self.open_chain)
        row.addWidget(self.open)
        row.addWidget(self.actions)
        row.addWidget(self.chain)
        layout.addWidget(self.resource_row)
        self.resources.currentIndexChanged.connect(self.update_buttons)
        self.render()

    def create_project(self):
        if not self.home_mode:
            self.edit_profile(None)
            return
        if not self.account:
            return
        name, accepted = QInputDialog.getText(self, tr("Neues Projekt"), tr("Projektname"))
        if accepted and name.strip():
            value = profile(name)
            self.store([*self.profiles, value], value)
            self.project_opened.emit(value)

    def set_home_mode(self, enabled):
        self.home_mode = enabled
        self.head.setDirection(QBoxLayout.Direction.TopToBottom if enabled else QBoxLayout.Direction.LeftToRight)
        self.edit.setText(tr("Projekt verwalten …") if enabled else tr("Projekt bearbeiten"))
        self.edit.setMenu(self.management_menu if enabled else None)
        self.update_visibility()

    def update_visibility(self):
        self.project_scroll.setVisible(bool(self.profiles) and not self.home_mode)
        self.project_list.setVisible(bool(self.profiles) and self.home_mode)
        self.empty_hint.setVisible(self.home_mode and not self.profiles)
        self.resource_row.setVisible(not self.home_mode and self.selected is not None)
        self.edit.setVisible(self.selected is not None)
        for control in (self.remove, self.left, self.right):
            control.setVisible(self.selected is not None and not self.home_mode)

    def activate_project_item(self, item, _column=0):
        if item.parent() is not None:
            path = item.data(0, Qt.ItemDataRole.UserRole)
            editor = self.workspace_editor
            if editor is not None and editor.context_valid and path in editor.edits:
                editor.open_file(path)
                editor.editor.setFocus()
            return
        identity = item.data(0, Qt.ItemDataRole.UserRole)
        value = next((p for p in self.profiles if p.id == identity), None)
        if value is not None:
            if value == self.selected:
                self.project_opened.emit(value)
            else:
                self.open_project(value)

    def set_account(self, account):
        if self.account != (account or ""):
            self.discovered_counts.clear()
        self.account = account or ""
        self.profiles = load_profiles(self.settings, self.account)
        self.selected = selected_profile(self.settings, self.account, self.profiles)
        self.render()
        self.selection_changed.emit(self.selected)

    def tile_text(self, value):
        counts = self.discovered_counts.get((value.id, value.repositories))
        suffix = (f"{counts[0]} Rezepte · {counts[1]} PPAs (gefunden)" if counts is not None else tr("Paketziele noch nicht geprüft"))
        return value.name + "\n" + str(len(value.repositories)) + " GitHub · " + suffix

    def set_discovered_counts(self, value, recipes, ppas, observed):
        key = (value.id, value.repositories)
        if observed:
            self.discovered_counts[key] = (recipes, ppas)
        if value.id in self.tile_buttons:
            self.tile_buttons[value.id].setText(self.tile_text(value))
        for index in range(self.project_list.topLevelItemCount()):
            item = self.project_list.topLevelItem(index)
            if item.data(0, Qt.ItemDataRole.UserRole) == value.id:
                item.setToolTip(0, self.tile_text(value))

    def render(self):
        self.tile_buttons.clear()
        self.set_workspace_editor(None)
        self.project_list.clear()
        for value in self.profiles:
            item = QTreeWidgetItem([value.name])
            item.setData(0, Qt.ItemDataRole.UserRole, value.id)
            item.setToolTip(0, self.tile_text(value))
            item.setSizeHint(0, QSize(0, 30))
            self.project_list.addTopLevelItem(item)
            if value == self.selected:
                self.project_list.setCurrentItem(item)
        while self.tile_layout.count():
            item = self.tile_layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        for value in self.profiles:
            button = QToolButton()
            button.setText(self.tile_text(value))
            self.tile_buttons[value.id] = button
            button.setStyleSheet("QToolButton { padding: 8px 14px; border: 1px solid palette(midlight); border-radius: 8px; background: palette(base); } QToolButton:checked { border: 2px solid #1264cf; }")
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            icon = QIcon(value.icon) if value.icon else QIcon()
            if icon.isNull():
                icon = self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon)
            button.setIcon(icon)
            button.setIconSize(QSize(36, 36))
            button.setMinimumWidth(100)
            button.setCheckable(True)
            button.setChecked(self.selected == value)
            button.clicked.connect(lambda checked=False, p=value: self.open_project(p))
            tile = QWidget()
            tile_row = QVBoxLayout(tile)
            tile_row.setContentsMargins(2, 2, 2, 2)
            tile_row.addWidget(button)
            add_source = QPushButton("+ GitHub")
            add_source.setToolTip(tr("GitHub-Repositories hinzufügen"))
            add_source.clicked.connect(lambda checked=False, p=value: self.sources_requested.emit(p))
            tile_row.addWidget(add_source)
            self.tile_layout.addWidget(tile)
        self.tile_layout.addStretch(1)
        self.add.setEnabled(bool(self.account))
        self.edit.setEnabled(self.selected is not None)
        self.remove.setEnabled(self.selected is not None)
        index = self.profiles.index(self.selected) if self.selected in self.profiles else -1
        self.left.setEnabled(index > 0)
        self.right.setEnabled(0 <= index < len(self.profiles) - 1)
        self.manage_edit.setEnabled(self.selected is not None)
        self.manage_remove.setEnabled(self.selected is not None)
        self.manage_up.setEnabled(self.left.isEnabled())
        self.manage_down.setEnabled(self.right.isEnabled())
        previous = self.resources.currentData()
        self.resources.clear()
        for label, kind, value in resource_entries(self.selected):
            self.resources.addItem(label, (kind, value))
        index = self.resources.findData(previous)
        if index >= 0:
            self.resources.setCurrentIndex(index)
        self.update_buttons()
        self.update_visibility()
        self.project_list.updateGeometry()
        self.updateGeometry()

    def selected_project_node(self):
        if self.selected is None:
            return None
        for index in range(self.project_list.topLevelItemCount()):
            item = self.project_list.topLevelItem(index)
            if item.data(0, Qt.ItemDataRole.UserRole) == self.selected.id:
                return item
        return None

    def set_workspace_editor(self, editor):
        root = self.selected_project_node()
        if root is None or (editor is not None and not editor.context_valid):
            editor = None
        if editor is self.workspace_editor:
            return
        previous = self.workspace_editor
        self.workspace_editor = None
        if previous is not None:
            previous.file_tree_changed.disconnect(self.refresh_workspace_files)
            previous.use_shared_tree(False)
        for index in range(self.project_list.topLevelItemCount()):
            item = self.project_list.topLevelItem(index)
            item.takeChildren()
            item.setExpanded(False)
        self.workspace_items.clear()
        self.workspace_folders.clear()
        self.project_list.setRootIsDecorated(editor is not None)
        if editor is None:
            if root is not None:
                self.project_list.setCurrentItem(root)
            self.project_list.updateGeometry()
            self.updateGeometry()
            return
        self.workspace_editor = editor
        target = editor.snapshot.target
        repo = QTreeWidgetItem(root, [target.github])
        repo.setToolTip(0, target.branch + " @ " + target.github_sha)
        self.workspace_folders[""] = repo
        root.setExpanded(True)
        repo.setExpanded(True)
        editor.file_tree_changed.connect(self.refresh_workspace_files)
        editor.use_shared_tree(True)
        self.refresh_workspace_files()

    def refresh_workspace_files(self):
        editor = self.workspace_editor
        if editor is None:
            return
        style = self.project_list.style()
        for path in (*editor.edits, *editor.snapshot.omitted):
            loaded = path in editor.edits
            item = self.workspace_items.get(path)
            if item is None:
                parts = path.split("/")
                parent = self.workspace_folders[""]
                for index, part in enumerate(parts[:-1], 1):
                    prefix = "/".join(parts[:index])
                    if prefix not in self.workspace_folders:
                        folder = QTreeWidgetItem(parent, [part])
                        folder.setIcon(0, style.standardIcon(QStyle.StandardPixmap.SP_DirIcon))
                        folder.setExpanded(True)
                        self.workspace_folders[prefix] = folder
                    parent = self.workspace_folders[prefix]
                item = QTreeWidgetItem(parent, [parts[-1]])
                item.setIcon(0, style.standardIcon(QStyle.StandardPixmap.SP_FileIcon))
                self.workspace_items[path] = item
            changed = loaded and editor.edits[path] != editor.original[path]
            item.setText(0, path.rsplit("/", 1)[-1] + (" *" if changed else ""))
            item.setData(0, Qt.ItemDataRole.UserRole, path if loaded else None)
            item.setToolTip(0, path if loaded else path + " · " + tr("Nicht geladen"))
            item.setDisabled(not loaded)
        selected = self.workspace_items.get(editor.path)
        if selected is not None:
            self.project_list.setCurrentItem(selected)
        self.project_list.updateGeometry()
        self.updateGeometry()

    def select(self, value):
        self.selected = value if value in self.profiles else None
        save_selection(self.settings, self.account, self.selected)
        self.render()
        self.selection_changed.emit(self.selected)

    def open_project(self, value):
        self.select(value)
        self.project_opened.emit(value)

    def move(self, delta):
        if self.selected is not None:
            self.store(move_profile(self.profiles, self.selected, delta), self.selected)

    def update_buttons(self, *_):
        target = self.resources.currentData()
        self.open.setEnabled(bool(target))
        self.actions.setEnabled(bool(target and target[0] == "github"))
        self.chain.setEnabled(bool(target and target[0] == "github"))

    def open_chain(self):
        target = self.resources.currentData()
        if target and target[0] == "github":
            self.open_resource("github_project", target[1], False)

    def activate(self, actions):
        target = self.resources.currentData()
        if target:
            self.open_resource(target[0], target[1], actions)

    def store(self, values, selected):
        save_profiles(self.settings, self.account, values)
        self.profiles, self.selected = tuple(values), selected
        save_selection(self.settings, self.account, self.selected)
        self.render()
        self.selection_changed.emit(self.selected)

    def edit_profile(self, existing, *, seed_repository=""):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Projekt bearbeiten") if existing else tr("Projekt hinzufügen"))
        dialog.resize(760, 760)
        form = QFormLayout(dialog)
        name = QLineEdit(existing.name if existing else seed_repository.rsplit("/", 1)[-1])
        repositories = QPlainTextEdit("\n".join(existing.repositories) if existing else seed_repository)
        projects = QPlainTextEdit("\n".join(existing.projects) if existing else "")
        ppas = QPlainTextEdit("\n".join(existing.ppas) if existing else "")
        icon = QLineEdit(existing.icon if existing else "")
        recipes = QPlainTextEdit("\n".join(existing.recipes) if existing else "")
        recipes.setMaximumHeight(65)
        recipes.setPlaceholderText(tr("Ausgewählte Launchpad-Rezepte"))
        repositories.setPlaceholderText("owner/repository\nowner/*")
        projects.setPlaceholderText("launchpad-project")
        ppas.setPlaceholderText("owner/ppa")
        for label, field in (("Projektname", name), ("GitHub-Repositories (eine Zeile je Ressource)", repositories),
                             ("Launchpad-Projekte (eine Zeile je Ressource)", projects),
                             ("PPAs (Eigentümer/Name)", ppas), ("Logo-Datei", icon)):
            form.addRow(tr(label), field)
        picker = QListWidget()
        picker.setMaximumHeight(160)
        search = QLineEdit()
        search.setPlaceholderText(tr("GitHub-Repositories suchen"))
        inventory_status = QLabel()
        inventory_status.setWordWrap(True)
        load_all = QPushButton(tr("Alle eigenen GitHub-Repositories laden"))
        def populate(choices, partial=False, error=""):
            picker.blockSignals(True)
            picker.clear()
            selected = {v.casefold() for v in repositories.toPlainText().splitlines()}
            for repo in choices:
                item = QListWidgetItem(repo)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if repo.casefold() in selected else Qt.CheckState.Unchecked)
                item.setHidden(search.text().casefold() not in repo.casefold())
                picker.addItem(item)
            picker.blockSignals(False)
            load_all.setEnabled(True)
            inventory_status.setText(error or (tr("Weitere Repositories möglich.") if partial else tr("Repositories geladen.")))
        populate(self.repository_choices(), True)
        def request_inventory():
            load_all.setEnabled(False)
            inventory_status.setText(tr("GitHub-Repositories werden geladen …"))
            self.request_repository_choices()
        load_all.clicked.connect(request_inventory)
        self.inventory_changed.connect(populate)
        dialog.finished.connect(lambda _: self.inventory_changed.disconnect(populate))
        def toggle(item):
            values = repositories.toPlainText().splitlines()
            values = [v for v in values if v.casefold() != item.text().casefold()]
            if item.checkState() == Qt.CheckState.Checked:
                values.append(item.text())
            repositories.setPlainText("\n".join(values))
        picker.itemChanged.connect(toggle)
        search.textChanged.connect(lambda text: [picker.item(i).setHidden(text.casefold() not in picker.item(i).text().casefold()) for i in range(picker.count())])
        form.insertRow(1, tr("Geladene GitHub-Repositories"), search)
        form.insertRow(2, picker)
        form.insertRow(3, load_all)
        form.insertRow(4, inventory_status)
        recipe_picker, ppa_picker = QListWidget(), QListWidget()
        recipe_picker.setMaximumHeight(110)
        ppa_picker.setMaximumHeight(85)
        lp_status = QLabel()
        lp_status.setWordWrap(True)
        lp_load = QPushButton(tr("Launchpad-Rezepte und PPAs laden"))
        def populate_lp(choices, archives, partial, error):
            for widget, values, field in ((recipe_picker, [(r["key"], r["name"] + " · " + (r["ppa"] or "—")) for r in choices], recipes),
                                          (ppa_picker, [(v, v) for v in sorted(set(archives) | {r["ppa"] for r in choices if r["ppa"]})], ppas)):
                widget.blockSignals(True)
                widget.clear()
                selected = set(field.toPlainText().splitlines())
                for key, label in values:
                    item = QListWidgetItem(label)
                    item.setData(Qt.ItemDataRole.UserRole, key)
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Checked if key in selected else Qt.CheckState.Unchecked)
                    widget.addItem(item)
                widget.blockSignals(False)
            lp_load.setEnabled(True)
            lp_status.setText(error or (tr("Weitere Rezepte möglich.") if partial else tr("Launchpad-Ressourcen geladen.")))
        def toggle_lp(item, field):
            key = item.data(Qt.ItemDataRole.UserRole)
            values = [v for v in field.toPlainText().splitlines() if v != key]
            if item.checkState() == Qt.CheckState.Checked:
                values.append(key)
            field.setPlainText("\n".join(values))
        recipe_picker.itemChanged.connect(lambda item: toggle_lp(item, recipes))
        ppa_picker.itemChanged.connect(lambda item: toggle_lp(item, ppas))
        def load_lp():
            lp_load.setEnabled(False)
            self.request_launchpad_choices()
        lp_load.clicked.connect(load_lp)
        self.launchpad_inventory_changed.connect(populate_lp)
        dialog.finished.connect(lambda _: self.launchpad_inventory_changed.disconnect(populate_lp))
        form.addRow(lp_load)
        form.addRow(lp_status)
        form.addRow(tr("Rezepte auswählen"), recipe_picker)
        form.addRow(tr("PPAs auswählen"), ppa_picker)
        form.addRow(tr("Gespeicherte Rezeptreferenzen"), recipes)
        browse = QPushButton(tr("Logo auswählen"))
        def choose():
            path, _ = QFileDialog.getOpenFileName(dialog, tr("Logo auswählen"), "", "Images (*.png *.svg *.jpg *.ico)")
            if path:
                icon.setText(path)
        browse.clicked.connect(choose)
        form.addRow(browse)
        error = QLabel()
        error.setTextFormat(Qt.TextFormat.PlainText)
        error.setWordWrap(True)
        form.addRow(error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        def save():
            try:
                value = profile(name.text(), repositories.toPlainText().splitlines(), projects.toPlainText().splitlines(),
                                ppas.toPlainText().splitlines(), icon.text(), existing.id if existing else None, recipes.toPlainText().splitlines())
            except ValueError as exc:
                error.setText(str(exc))
                return
            values = [value if p.id == value.id else p for p in self.profiles] if existing else [*self.profiles, value]
            self.store(values, value)
            dialog.accept()
            self.project_opened.emit(value)
        buttons.accepted.connect(save)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        dialog.exec()

    def remove_profile(self):
        if self.selected and QMessageBox.question(self, tr("Projektkachel entfernen"),
                tr("Nur die lokale Projektkachel entfernen? Remote-Ressourcen bleiben unverändert.")) == QMessageBox.StandardButton.Yes:
            self.store([p for p in self.profiles if p.id != self.selected.id], None)
            self.project_opened.emit(None)
