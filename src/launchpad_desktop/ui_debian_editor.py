"""Native editor for a bounded, pinned Debian source snapshot."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontDatabase, QPalette, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import (QDialog, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QCheckBox, QHBoxLayout, QVBoxLayout, QSplitter,
                               QMessageBox, QInputDialog, QComboBox, QFrame, QGridLayout, QScrollArea,
                               QTableWidget, QTableWidgetItem, QHeaderView, QTabWidget)
import re
from difflib import unified_diff

from .i18n import tr
from .quilt_series import series_rows, change_series, append_patch, valid_patch_name
from .packaging_draft import editor_package_metadata


class DebianHighlight(QSyntaxHighlighter):
    def highlightBlock(self, text):
        fmt = QTextCharFormat()
        match = re.match(r"^(?:[A-Za-z][A-Za-z0-9-]*:|#.*)", text)
        if text.startswith(("+", "-", "@@")):
            from PySide6.QtWidgets import QApplication
            dark = QApplication.instance().palette().color(QPalette.ColorRole.Base).lightness() < 128
            color = ("#8bd9a7" if dark else "#167342") if text.startswith("+") else (
                "#ff9ba2" if dark else "#a32834") if text.startswith("-") else ("#91c5ff" if dark else "#0757b9")
            fmt.setForeground(QColor(color))
            self.setFormat(0, len(text), fmt)
        elif match:
            fmt.setFontWeight(700)
            self.setFormat(0, len(match.group()), fmt)


class DebianEditor(QDialog):
    file_tree_changed = Signal()
    section_changed = Signal()

    def __init__(self, window, snapshot, context):
        super().__init__(window)
        self.window, self.snapshot, self.context = window, snapshot, context
        self.edits = {f.path: f.before for f in snapshot.files}
        self.original = dict(self.edits)
        self.path = None
        self.revision = 0
        self.reviewed = None
        self.pending = False
        self.finished_write = False
        self.context_valid = True
        self.workspace_closed = None
        self.output_pages = {}
        self.editor_navigation_history = []
        self.editor_navigation_current = None
        self.editor_navigation_restoring = False
        self.setWindowTitle(tr("Debian-Paketierung bearbeiten"))
        self.setObjectName("debianEditor")
        self.resize(1000, 680)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        t = snapshot.target
        title = QLabel(t.github + "  /  " + tr("Debian-Paketierung bearbeiten"))
        title.setObjectName("inspectorTitle")
        title.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(title)
        title = QLabel(t.branch + " @ " + t.github_sha[:12] +
                       "  ·  " + t.archive + "  ·  " + t.series)
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        layout.addWidget(title)
        self.notice = QLabel(tr("Dateien auswählen und bearbeiten. Änderungen werden gemeinsam geprüft."))
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        if snapshot.omitted:
            omitted = QLabel(tr("Nicht geladene oder nicht unterstützte Dateien: ") + ", ".join(snapshot.omitted))
            omitted.setWordWrap(True)
            omitted.setTextFormat(Qt.TextFormat.PlainText)
            layout.addWidget(omitted)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setObjectName("debianWorkspaceSplit")
        self.workspace_split = splitter
        sidebar = self.file_sidebar = QFrame()
        sidebar.setObjectName("overviewCard")
        files_layout = QVBoxLayout(sidebar)
        files_layout.setContentsMargins(6, 6, 6, 6)
        files_heading = QLabel(tr("Debian-Dateien"))
        files_heading.setObjectName("packageCardHeading")
        files_layout.addWidget(files_heading)
        self.files = QListWidget()
        self.files.setObjectName("debianEditorFiles")
        self.editor = QPlainTextEdit()
        self.editor.setObjectName("debianEditorText")
        self.editor.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.highlighter = DebianHighlight(self.editor.document())
        self.files.setMinimumWidth(145)
        files_layout.addWidget(self.files, 1)
        splitter.addWidget(sidebar)
        center = QSplitter(Qt.Orientation.Vertical)
        center.setObjectName("debianCenterSplit")
        self.center_split = center
        splitter.addWidget(center)
        layout.addWidget(splitter, 1)
        self.series_path = QComboBox()
        self.series_path.setObjectName("quiltSeriesFile")
        self.series_path.addItems([f.path for f in snapshot.files
                                   if f.path == "debian/patches/series"
                                   or (f.path.startswith("debian/patches/") and f.path.endswith(".series"))])
        self.quilt_box = QFrame()
        self.quilt_box.setObjectName("quiltInlinePanel")
        quilt_layout = QVBoxLayout(self.quilt_box)
        quilt_layout.setContentsMargins(4, 6, 4, 4)
        quilt_layout.setSpacing(5)
        quilt_header = QHBoxLayout()
        quilt_heading = QLabel(tr("Quilt-Patch-Verwaltung"))
        quilt_heading.setObjectName("packageCardHeading")
        quilt_header.addWidget(quilt_heading, 1)
        quilt_header.addWidget(self.series_path)
        quilt_layout.addLayout(quilt_header)
        scope = QLabel(tr("Flache Patchnamen; verschachtelte oder nicht unterstützte Einträge bleiben unverändert."))
        scope.setWordWrap(True)
        quilt_layout.addWidget(scope)
        self.patch_list = QTableWidget(0, 4)
        self.patch_list.setObjectName("quiltPatchList")
        self.patch_list.setHorizontalHeaderLabels(["#", "Patch", tr("Beschreibung"), tr("Series-Zustand")])
        self.patch_list.verticalHeader().hide()
        self.patch_list.setShowGrid(False)
        self.patch_list.setAlternatingRowColors(True)
        self.patch_list.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.patch_list.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.patch_list.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.patch_list.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.patch_list.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.patch_list.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.patch_list.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        quilt_layout.addWidget(self.patch_list, 1)
        controls = QGridLayout()
        self.patch_actions = []
        for column, (label, tip, action) in enumerate((
                ("↑ " + tr("Hoch"), tr("Nach oben"), "up"),
                ("↓ " + tr("Runter"), tr("Nach unten"), "down"),
                (tr("Aktiv / inaktiv"), tr("Aktivieren / deaktivieren"), "toggle"))):
            button = QPushButton(label)
            button.setToolTip(tip)
            button.clicked.connect(lambda _checked=False, a=action: self.modify_series(a))
            controls.addWidget(button, 1, column)
            self.patch_actions.append(button)
        self.open_patch = QPushButton(tr("Bearbeiten"))
        self.open_patch.setToolTip(tr("Patch bearbeiten"))
        self.open_patch.clicked.connect(self.edit_selected_patch)
        controls.addWidget(self.open_patch, 0, 2)
        self.add_patch = QPushButton(tr("+ Vorhanden"))
        self.add_patch.setToolTip(tr("Vorhandenen Patch hinzufügen"))
        self.add_patch.clicked.connect(self.add_existing_patch)
        controls.addWidget(self.add_patch, 0, 1)
        self.new_patch = QPushButton(tr("+ Patch neu"))
        self.new_patch.setToolTip(tr("Neuen Patch anlegen"))
        self.new_patch.clicked.connect(self.create_patch)
        controls.addWidget(self.new_patch, 0, 0)
        quilt_layout.addLayout(controls)
        center.addWidget(self.quilt_box)
        self.series_path.currentIndexChanged.connect(self.refresh_series)
        self.patch_list.cellDoubleClicked.connect(lambda *_args: self.edit_selected_patch())
        self.patch_list.currentCellChanged.connect(lambda *_args: self.update_quilt_actions())
        self.quilt_button = QPushButton(tr("Quilt-Patches"))
        self.quilt_button.setObjectName("debianQuiltPatches")
        self.quilt_button.setCheckable(True)
        self.quilt_button.setChecked(bool(self.series_path.count()))
        self.quilt_button.toggled.connect(self.show_quilt)
        # Keep the Quilt toggle reachable when the shared project tree is used.
        layout.insertWidget(2, self.quilt_button)
        self.quilt_box.setVisible(bool(self.series_path.count()))
        self.diff = QPlainTextEdit()
        self.diff.setObjectName("debianEditorDiff")
        self.diff.setReadOnly(True)
        self.diff.setFont(self.editor.font())
        self.diff.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.diff_highlighter = DebianHighlight(self.diff.document())
        code_split = QSplitter(Qt.Orientation.Horizontal)
        code_split.setObjectName("debianCodeSplit")
        self.code_split = code_split
        def pane(title, widget):
            frame = QFrame()
            frame.setObjectName("overviewCard")
            column = QVBoxLayout(frame)
            column.setContentsMargins(5, 5, 5, 5)
            caption = QLabel(title)
            caption.setObjectName("inspectorEyebrow")
            caption.setTextFormat(Qt.TextFormat.PlainText)
            column.addWidget(caption)
            column.addWidget(widget, 1)
            return frame, caption
        code, self.file_caption = pane(tr("Datei"), self.editor)
        preview, self.diff_caption = pane(tr("Lokale Diff-Vorschau"), self.diff)
        self.editor.setMinimumWidth(155)
        self.diff.setMinimumWidth(155)
        code_split.addWidget(code)
        code_split.addWidget(preview)
        code_split.setSizes([340, 340])
        center.addWidget(code_split)

        output = QFrame()
        output.setObjectName("overviewCard")
        output_layout = QVBoxLayout(output)
        output_layout.setContentsMargins(6, 6, 6, 6)
        output_heading = QLabel(tr("Prüfung / Ausgabe"))
        output_heading.setObjectName("packageCardHeading")
        output_layout.addWidget(output_heading)
        notice_scroll = QScrollArea()
        notice_scroll.setWidgetResizable(True)
        notice_scroll.setFrameShape(QFrame.Shape.NoFrame)
        notice_scroll.setWidget(self.notice)
        self.output_tabs = QTabWidget()
        self.output_tabs.setObjectName("debianOutputTabs")
        self.output_tabs.setDocumentMode(True)
        self.output_tabs.setMinimumHeight(90)
        self.output_tabs.addTab(notice_scroll, tr("Prüfung"))
        self.output_tabs.currentChanged.connect(lambda *_: self.section_changed.emit())
        output_layout.addWidget(self.output_tabs, 1)
        center.addWidget(output)
        center.setStretchFactor(1, 3)
        center.setSizes([200, 320, 100])

        inspector = QFrame()
        inspector.setObjectName("overviewCard")
        facts_layout = QVBoxLayout(inspector)
        facts_layout.setContentsMargins(10, 8, 10, 8)
        facts_heading = QLabel(tr("Paketdetails"))
        facts_heading.setObjectName("packageCardHeading")
        facts_layout.addWidget(facts_heading)
        self.target_facts = QLabel()
        self.target_facts.setTextFormat(Qt.TextFormat.PlainText)
        self.target_facts.setWordWrap(True)
        self.target_facts.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.target_facts.setText("\n\n".join(label + ": " + str(value or "—") for label, value in (
            (tr("Paketname"), getattr(t, "name", "") or t.github.rsplit("/", 1)[-1]),
            ("GitHub", t.github), (tr("Branch"), t.branch),
            (tr("Quellcommit"), t.github_sha), (tr("Ziel-PPA"), t.archive),
            ("Ubuntu", t.series), (tr("PPA-Quellversion"), getattr(t, "publication_version_label", "")))))
        facts_layout.addWidget(self.target_facts)
        self.metadata_heading = QLabel(tr("Debian-Metadaten"))
        self.metadata_heading.setObjectName("packageCardHeading")
        facts_layout.addWidget(self.metadata_heading)
        self.metadata_origin = QLabel()
        self.metadata_origin.setWordWrap(True)
        self.metadata_origin.setTextFormat(Qt.TextFormat.PlainText)
        facts_layout.addWidget(self.metadata_origin)
        self.metadata_facts = QLabel()
        self.metadata_facts.setTextFormat(Qt.TextFormat.PlainText)
        self.metadata_facts.setWordWrap(True)
        self.metadata_facts.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        facts_layout.addWidget(self.metadata_facts)
        self.dependencies_heading = QLabel(tr("Deklarierte Abhängigkeiten"))
        self.dependencies_heading.setObjectName("packageCardHeading")
        facts_layout.addWidget(self.dependencies_heading)
        self.dependency_facts = QLabel()
        self.dependency_facts.setWordWrap(True)
        self.dependency_facts.setTextFormat(Qt.TextFormat.PlainText)
        self.dependency_facts.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        facts_layout.addWidget(self.dependency_facts)
        self.draft_summary = QLabel()
        self.draft_summary.setWordWrap(True)
        facts_layout.addWidget(self.draft_summary)
        self.build_details = QPushButton(tr("Beobachteten Build öffnen"))
        self.build_details.clicked.connect(lambda: self.window.open_project_observed_build(t.github, t, "details"))
        self.build_log = QPushButton(tr("Build-Log"))
        self.build_log.clicked.connect(lambda: self.window.open_project_observed_build(t.github, t, "log"))
        facts_layout.addWidget(self.build_details)
        facts_layout.addWidget(self.build_log)
        facts_layout.addStretch(1)
        inspector_scroll = QScrollArea()
        inspector_scroll.setWidgetResizable(True)
        inspector_scroll.setFrameShape(QFrame.Shape.NoFrame)
        inspector_scroll.setMinimumWidth(165)
        inspector_scroll.setWidget(inspector)
        splitter.addWidget(inspector_scroll)
        splitter.setStretchFactor(1, 4)
        splitter.setSizes([185, 660, 220])

        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.setInterval(180)
        self.preview_timer.timeout.connect(self.update_local_preview)
        bar = QHBoxLayout()
        self.review = QPushButton(tr("Änderungen prüfen"))
        self.review.setObjectName("debianEditorReview")
        self.review.clicked.connect(lambda: window.review_debian_editor(self))
        bar.addWidget(self.review)
        self.automatic = QCheckBox(tr("Danach Import und Build anfordern"))
        self.automatic.setChecked(bool(window.authenticated))
        self.automatic.setEnabled(bool(window.authenticated))
        bar.addWidget(self.automatic)
        self.commit = QPushButton(tr("Geprüfte Änderungen committen"))
        self.commit.setObjectName("debianEditorCommit")
        self.commit.clicked.connect(lambda: window.commit_debian_editor(self))
        bar.addWidget(self.commit)
        bar.addStretch()
        self.editor_back = QPushButton(tr("← Zurück"))
        self.editor_back.setToolTip(tr("Vorherige Datei, Quilt-Ansicht oder Ausgabe"))
        self.editor_back.setEnabled(False)
        self.editor_back.clicked.connect(self.navigate_back)
        bar.addWidget(self.editor_back)
        close = QPushButton(tr("Schließen"))
        close.clicked.connect(self.close)
        bar.addWidget(close)
        layout.addLayout(bar)
        for f in snapshot.files:
            item = QListWidgetItem(f.path)
            item.setData(Qt.ItemDataRole.UserRole, f.path)
            self.files.addItem(item)
        self.files.currentItemChanged.connect(self.select_file)
        self.editor.textChanged.connect(self.changed)
        self.files.setCurrentRow(0)
        self.refresh_series()
        self.refresh_metadata()
        self.update_actions()
        self.file_tree_changed.connect(self.remember_editor_navigation)
        self.section_changed.connect(self.remember_editor_navigation)
        self.series_path.currentIndexChanged.connect(self.remember_editor_navigation)
        self.remember_editor_navigation()

    def editor_navigation_state(self):
        return (self.path, self.quilt_button.isChecked(),
                self.series_path.currentText(), self.output_tabs.currentWidget())

    def editor_navigation_valid(self, state):
        path, quilt, series, output = state
        return (path in self.edits
                and (not quilt or bool(self.series_path.count()))
                and (not series or self.series_path.findText(series) >= 0)
                and any(output is self.output_tabs.widget(i)
                        for i in range(self.output_tabs.count())))

    def update_editor_back(self):
        current = self.editor_navigation_state()
        self.editor_back.setEnabled(self.context_valid and any(
            state != current and self.editor_navigation_valid(state)
            for state in self.editor_navigation_history))

    def remember_editor_navigation(self, *_):
        current = self.editor_navigation_state()
        previous = self.editor_navigation_current
        self.editor_navigation_current = current
        if not self.editor_navigation_restoring and self.context_valid and previous is not None and previous != current:
            if self.editor_navigation_valid(previous):
                self.editor_navigation_history.append(previous)
                del self.editor_navigation_history[:-32]
        self.update_editor_back()

    def navigate_back(self):
        if not self.context_valid:
            return False
        current = self.editor_navigation_state()
        while self.editor_navigation_history:
            state = self.editor_navigation_history.pop()
            if state == current or not self.editor_navigation_valid(state):
                continue
            path, quilt, series, output = state
            self.editor_navigation_restoring = True
            try:
                if series:
                    self.series_path.setCurrentIndex(self.series_path.findText(series))
                self.quilt_button.setChecked(quilt)
                self.open_file(path)
                self.output_tabs.setCurrentWidget(output)
                self.section_changed.emit()
            finally:
                self.editor_navigation_restoring = False
                self.remember_editor_navigation()
            return True
        self.update_editor_back()
        return False

    def matches_observed_build(self, context):
        if not self.context_valid or context is None:
            return False
        target = self.snapshot.target
        if (context.github, context.recipe, context.archive, context.series) != (
                target.github, getattr(target, "recipe", ""), target.archive, target.series):
            return False
        observed = {(build.kind, build.link) for build in getattr(target, "failed_builds", ())}
        if getattr(target, "observed_recipe_build", ""):
            observed.add(("recipe", target.observed_recipe_build))
        observed.update(("binary", link) for _arch, _state, link in getattr(target, "binary_builds", ()) if link)
        return bool(context.build.link and (context.build.kind, context.build.link) in observed)

    def attach_output_page(self, slot, dialog, title):
        # Replacement of the same output is a refresh, not a detour via
        # the default output tab. Suppress the transient removal selection.
        current = self.editor_navigation_state()
        previous = self.output_pages.get(slot)
        replacing = previous is not None and current[3] is previous[1]
        restoring = self.editor_navigation_restoring
        if replacing:
            self.editor_navigation_restoring = True
        self.dismiss_output_page(slot)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        dialog.setWindowFlags(Qt.WindowType.Widget)
        scroll.setWidget(dialog)
        self.output_pages[slot] = (dialog, scroll)
        dialog.finished.connect(lambda *_: self.detach_output_page(slot, dialog))
        self.output_tabs.addTab(scroll, title)
        self.output_tabs.setCurrentWidget(scroll)
        dialog.show()
        self.editor_navigation_restoring = restoring
        if replacing:
            self.remember_editor_navigation()

    def detach_output_page(self, slot, dialog):
        page = self.output_pages.get(slot)
        if page is None or page[0] is not dialog:
            return
        _, scroll = self.output_pages.pop(slot)
        index = self.output_tabs.indexOf(scroll)
        if index >= 0:
            self.output_tabs.removeTab(index)
        scroll.takeWidget()
        dialog.setParent(self, Qt.WindowType.Widget)
        scroll.deleteLater()
        dialog.deleteLater()

    def dismiss_output_page(self, slot):
        page = self.output_pages.get(slot)
        if page is not None:
            dialog, _ = page
            self.detach_output_page(slot, dialog)
            dialog.reject()

    def clear_output_pages(self):
        for slot in tuple(self.output_pages):
            self.dismiss_output_page(slot)

    def use_shared_tree(self, enabled):
        self.file_sidebar.setVisible(not enabled)

    def open_file(self, path):
        for row in range(self.files.count()):
            if self.files.item(row).data(Qt.ItemDataRole.UserRole) == path:
                self.files.setCurrentRow(row)
                return True
        return False

    def workspace_section(self):
        current = self.output_tabs.currentWidget()
        for slot, (_, page) in self.output_pages.items():
            if current is page:
                return "builds" if slot == "build_page" else "log"
        return "patches" if self.quilt_button.isChecked() else "source"

    def set_workspace_section(self, section):
        if section not in ("source", "patches"):
            return
        previous = self.editor_navigation_state()
        restoring = self.editor_navigation_restoring
        self.editor_navigation_restoring = True
        try:
            self.output_tabs.setCurrentIndex(0)
            self.quilt_button.setChecked(section == "patches" and bool(self.series_path.count()))
            self.section_changed.emit()
        finally:
            self.editor_navigation_restoring = restoring
            self.editor_navigation_current = previous
            self.remember_editor_navigation()

    def show_quilt(self, visible=True):
        self.quilt_box.setVisible(visible)
        if visible:
            self.refresh_series()
        self.section_changed.emit()

    def set_context_valid(self, valid):
        if valid == self.context_valid:
            return
        self.context_valid = valid
        if not valid:
            self.editor_navigation_history.clear()
            self.clear_output_pages()
        self.editor_navigation_current = self.editor_navigation_state()
        self.update_editor_back()
        self.reviewed = None
        self.invalidate_review_preview()
        self.notice.setText(tr("Projektkontext geändert. Entwurf erhalten; zum ursprünglichen Projekt zurückkehren oder Editor schließen.")
                            if not valid else tr("Änderungen noch nicht geprüft."))
        self.update_actions()

    def selected_patch(self):
        item = self.patch_list.item(self.patch_list.currentRow(), 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def refresh_series(self, *_args, selected=None):
        path = self.series_path.currentText()
        previous = self.selected_patch()
        rows = series_rows(self.edits.get(path, ""))
        blocked = self.patch_list.blockSignals(True)
        self.patch_list.clearContents()
        self.patch_list.setRowCount(len(rows))
        selection = 0
        for row, (index, name, enabled) in enumerate(rows):
            patch_path = "debian/patches/" + name
            loaded = patch_path in self.edits
            description = ""
            # Display only an actual DEP-3 Description or mail Subject header;
            # never infer a conflict or build result from the filename.
            for line in (self.edits.get(patch_path) or "")[:4096].splitlines()[:32]:
                if line.startswith(("diff --git ", "--- ", "@@")):
                    break
                match = re.match(r"^(?:Description|Subject):\s*(.+)", line, re.IGNORECASE)
                if match:
                    description = match.group(1).strip()
                    break
            state = tr("Aktiv") if enabled else tr("Deaktiviert")
            if not loaded:
                state += " · " + tr("Nicht geladen")
            for column, value in enumerate((str(row + 1), name, description or "—", state)):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, (index, name, enabled))
                self.patch_list.setItem(row, column, item)
            self.patch_list.setRowHeight(row, 26)
            if index == selected or (selected is None and previous and previous[1] == name):
                selection = row
        if rows:
            self.patch_list.setCurrentCell(selection, 0)
        self.patch_list.blockSignals(blocked)
        self.update_quilt_actions()

    def update_quilt_actions(self):
        selected = self.selected_patch()
        enabled = not self.pending and selected is not None
        row = self.patch_list.currentRow()
        self.patch_actions[0].setEnabled(enabled and row > 0)
        self.patch_actions[1].setEnabled(enabled and row + 1 < self.patch_list.rowCount())
        self.patch_actions[2].setEnabled(enabled)
        name = selected[1] if selected else ""
        self.open_patch.setEnabled(enabled and "debian/patches/" + name in self.edits)
        listed = {entry[1] for entry in series_rows(self.edits.get(self.series_path.currentText(), ""))}
        self.add_patch.setEnabled(not self.pending and bool(self.series_path.currentText())
                                  and bool(self.available_patches(listed)))
        self.new_patch.setEnabled(not self.pending and bool(self.series_path.currentText()))

    def available_patches(self, listed):
        prefix = "debian/patches/"
        return sorted(path[len(prefix):] for path in self.edits
                      if path.startswith(prefix) and valid_patch_name(path[len(prefix):])
                      and path[len(prefix):] not in listed)

    def set_series_text(self, text, selected=None):
        path = self.series_path.currentText()
        for row in range(self.files.count()):
            if self.files.item(row).data(Qt.ItemDataRole.UserRole) == path:
                self.files.setCurrentRow(row)
                self.editor.setPlainText(text)
                self.refresh_series(selected=selected)
                break

    def modify_series(self, action):
        selected = self.selected_patch()
        if self.pending or selected is None:
            return
        index = selected[0]
        text, index = change_series(self.edits[self.series_path.currentText()], index, action)
        self.set_series_text(text, index)

    def edit_selected_patch(self):
        selected = self.selected_patch()
        if self.pending or selected is None:
            return
        path = "debian/patches/" + selected[1]
        for row in range(self.files.count()):
            if self.files.item(row).data(Qt.ItemDataRole.UserRole) == path:
                self.files.setCurrentRow(row)
                self.editor.setFocus()
                break

    def add_existing_patch(self):
        if self.pending:
            return
        text = self.edits.get(self.series_path.currentText(), "")
        choices = self.available_patches({row[1] for row in series_rows(text)})
        if not choices:
            return
        name, ok = QInputDialog.getItem(self.quilt_box, tr("Vorhandenen Patch hinzufügen"),
                                       tr("Patch-Datei"), choices, 0, False)
        if ok and name in choices:
            self.set_series_text(append_patch(text, name))

    def create_patch(self):
        if self.pending or not self.series_path.currentText():
            return
        name, ok = QInputDialog.getText(self.quilt_box, tr("Neuen Patch anlegen"),
                                      tr("Dateiname (.patch oder .diff)"))
        if not ok:
            return
        name = name.strip()
        path = "debian/patches/" + name
        known = {p.casefold() for p in (*self.edits, *self.snapshot.omitted)}
        text = self.edits[self.series_path.currentText()]
        if (not valid_patch_name(name) or not name.endswith((".patch", ".diff"))
                or path.casefold() in known or any(row[1] == name for row in series_rows(text))):
            QMessageBox.warning(self.quilt_box, tr("Neuen Patch anlegen"),
                                tr("Ungültiger oder bereits vorhandener Patch-Dateiname."))
            return
        payload, ok = QInputDialog.getMultiLineText(self.quilt_box, tr("Neuen Patch anlegen"),
                                                  tr("Unified Diff einfügen"))
        if not ok:
            return
        if not payload.strip():
            return
        if not payload.endswith("\n"):
            payload += "\n"
        self.original[path] = None
        self.edits[path] = payload
        item = QListWidgetItem(path + " *")
        item.setData(Qt.ItemDataRole.UserRole, path)
        self.files.addItem(item)
        self.set_series_text(append_patch(text, name))
        self.files.setCurrentItem(item)
        self.editor.setFocus()

    def select_file(self, item, _previous):
        if item is None:
            return
        self.path = item.data(Qt.ItemDataRole.UserRole)
        blocked = self.editor.blockSignals(True)
        self.editor.setPlainText(self.edits[self.path])
        self.editor.blockSignals(blocked)
        self.file_caption.setText(self.path)
        if self.reviewed is None:
            self.update_local_preview()
        self.file_tree_changed.emit()

    def invalidate_review_preview(self):
        self.preview_timer.stop()
        self.diff.clear()
        self.diff_caption.setText(tr("Lokale Diff-Vorschau"))
        self.update_local_preview()

    def update_local_preview(self):
        if self.reviewed is not None:
            return
        self.diff_caption.setText(tr("Lokale Diff-Vorschau"))
        path = self.path
        before = self.original.get(path) or ""
        after = self.edits.get(path) or ""
        if before == after:
            self.diff.setPlainText(tr("Keine lokalen Änderungen an dieser Datei."))
        elif len(before) + len(after) > 160000 or before.count("\n") + after.count("\n") > 2400:
            self.diff.setPlainText(tr("Datei zu groß für die lokale Vorschau. Änderungen prüfen, um den vollständigen Diff zu erhalten."))
        else:
            self.diff.setPlainText("".join(unified_diff(before.splitlines(keepends=True),
                after.splitlines(keepends=True), fromfile=("a/" + path if self.original.get(path) is not None else "/dev/null"),
                tofile="b/" + path)))
        self.diff.show()

    def changes(self):
        return tuple((path, value) for path, value in self.edits.items() if value != self.original[path])

    def changed(self):
        if not self.path:
            return
        self.edits[self.path] = self.editor.toPlainText()
        item = self.files.currentItem()
        item.setText(self.path + (" *" if self.edits[self.path] != self.original[self.path] else ""))
        self.revision += 1
        self.reviewed = None
        self.diff.clear()
        self.diff_caption.setText(tr("Lokale Diff-Vorschau"))
        self.preview_timer.start()
        self.notice.setText(tr("Änderungen noch nicht geprüft."))
        if self.path in ("debian/control", "debian/changelog"):
            self.refresh_metadata()
        self.update_actions()
        if self.quilt_button.isChecked() and self.path.startswith("debian/patches/"):
            self.refresh_series()
        self.file_tree_changed.emit()

    def refresh_metadata(self):
        changed = any(self.edits.get(path) != self.original.get(path)
                      for path in ("debian/control", "debian/changelog"))
        self.metadata_origin.setText(tr("Lokaler Entwurf – nicht veröffentlicht") if changed
                                     else tr("Geladener Git-Quellstand"))
        result = editor_package_metadata(self.edits)
        if result is None:
            self.metadata_facts.setText(tr("debian/control nicht geladen oder nicht eindeutig lesbar."))
            self.dependency_facts.setText("—")
            return
        source, binaries, version = result
        lines = [("Source", source["source"]), (tr("Changelog-Version"), version or "—")]
        for field in ("maintainer", "uploaders", "homepage", "section", "priority", "standards-version"):
            if source.get(field):
                lines.append((field.title(), source[field]))
        for binary in binaries:
            lines.append(("Package", binary["package"]))
            for field in ("architecture", "section", "priority"):
                if binary.get(field):
                    lines.append((field.title(), binary[field]))
        self.metadata_facts.setText("\n".join(label + ": " + value for label, value in lines))
        dependency_lines = []
        groups = ((source["source"], source, ("build-depends", "build-depends-arch",
                    "build-depends-indep", "build-conflicts", "build-conflicts-arch",
                    "build-conflicts-indep")),)
        groups += tuple((row["package"], row, ("pre-depends", "depends", "recommends",
                        "suggests", "enhances", "breaks", "conflicts", "provides", "replaces"))
                        for row in binaries)
        for name, fields, keys in groups:
            present = [key.title() + ": " + fields[key] for key in keys if fields.get(key)]
            if present:
                dependency_lines.append(name + "\n" + "\n".join(present))
        self.dependency_facts.setText("\n\n".join(dependency_lines) if dependency_lines else
                                      tr("Keine Abhängigkeiten in den geladenen Feldern deklariert."))
        self.dependency_facts.setToolTip(tr("Deklarationen aus debian/control; keine Auflösung oder installierten Abhängigkeiten."))

    def update_actions(self):
        self.editor.setReadOnly(self.pending)
        self.review.setEnabled(self.context_valid and not self.pending and bool(self.changes()))
        self.commit.setEnabled(self.context_valid and not self.pending and self.reviewed is not None)
        self.quilt_button.setEnabled(not self.pending and self.series_path.count() > 0)
        self.draft_summary.setText(tr("Lokale Dateiänderungen") + ": " + str(len(self.changes())))
        t = self.snapshot.target
        observed = bool(getattr(t, "failed_builds", ()) or getattr(t, "observed_recipe_build", "") or getattr(t, "binary_builds", ()))
        self.build_details.setEnabled(self.context_valid and not self.pending and observed)
        self.build_log.setEnabled(self.context_valid and not self.pending and observed)
        self.update_quilt_actions()

    def busy(self, value, message=""):
        self.pending = value
        if message:
            self.notice.setText(message)
        self.update_actions()

    def receive_review(self, repair):
        self.preview_timer.stop()
        self.reviewed = repair
        self.diff_caption.setText(tr("Geprüfter Diff"))
        self.diff.setPlainText(repair.diff)
        self.diff.show()
        summary = str(len(repair.draft.files)) + " " + tr("Dateiänderungen geprüft. Diff ansehen und committen.")
        evidence = getattr(repair.draft, "quilt_evidence", ())
        if evidence:
            summary += "\n" + "\n".join(evidence)
        self.busy(False, summary)

    def closeEvent(self, event):
        if self.pending:
            event.ignore()
            return
        if self.changes() and not self.finished_write:
            if QMessageBox.question(self, tr("Änderungen verwerfen?"), tr("Nicht committete Änderungen verwerfen?"),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        if getattr(self.window, "debian_editor", None) is self:
            self.window.debian_editor = None
        self.clear_output_pages()
        self.quilt_box.hide()
        event.accept()
        if self.workspace_closed:
            callback, self.workspace_closed = self.workspace_closed, None
            callback()

    def reject(self):
        self.close()
