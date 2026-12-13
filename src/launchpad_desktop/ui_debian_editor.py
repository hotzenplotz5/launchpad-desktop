"""Native editor for a bounded, pinned Debian source snapshot."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontDatabase, QPalette, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import (QDialog, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QCheckBox, QHBoxLayout, QVBoxLayout, QSplitter,
                               QMessageBox, QInputDialog, QComboBox, QFrame, QGridLayout)
import re

from .i18n import tr
from .quilt_series import series_rows, change_series, append_patch, valid_patch_name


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
        layout.addWidget(self.notice)
        if snapshot.omitted:
            omitted = QLabel(tr("Nicht geladene oder nicht unterstützte Dateien: ") + ", ".join(snapshot.omitted))
            omitted.setWordWrap(True)
            omitted.setTextFormat(Qt.TextFormat.PlainText)
            layout.addWidget(omitted)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        sidebar = QSplitter(Qt.Orientation.Vertical)
        self.files = QListWidget()
        self.files.setObjectName("debianEditorFiles")
        self.editor = QPlainTextEdit()
        self.editor.setObjectName("debianEditorText")
        self.editor.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.highlighter = DebianHighlight(self.editor.document())
        self.files.setMinimumWidth(185)
        sidebar.addWidget(self.files)
        sidebar.setChildrenCollapsible(False)
        splitter.addWidget(sidebar)
        splitter.addWidget(self.editor)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([260, 740])
        layout.addWidget(splitter, 2)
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
        quilt_layout.addWidget(QLabel(tr("Quilt-Patches")))
        quilt_layout.addWidget(QLabel(tr("Patch-Reihenfolge in der ausgewählten series-Datei")))
        scope = QLabel(tr("Flache Patchnamen; verschachtelte oder nicht unterstützte Einträge bleiben unverändert."))
        scope.setWordWrap(True)
        quilt_layout.addWidget(scope)
        quilt_layout.addWidget(self.series_path)
        self.patch_list = QListWidget()
        self.patch_list.setObjectName("quiltPatchList")
        quilt_layout.addWidget(self.patch_list)
        controls = QGridLayout()
        self.patch_actions = []
        for label, action in ((tr("Nach oben"), "up"), (tr("Nach unten"), "down"),
                              (tr("Aktivieren / deaktivieren"), "toggle")):
            button = QPushButton(label)
            button.clicked.connect(lambda _checked=False, a=action: self.modify_series(a))
            index = len(self.patch_actions)
            controls.addWidget(button, index // 2, index % 2, 1, 2 if index == 2 else 1)
            self.patch_actions.append(button)
        quilt_layout.addLayout(controls)
        controls2 = QVBoxLayout()
        self.open_patch = QPushButton(tr("Patch bearbeiten"))
        self.open_patch.clicked.connect(self.edit_selected_patch)
        controls2.addWidget(self.open_patch)
        self.add_patch = QPushButton(tr("Vorhandenen Patch hinzufügen"))
        self.add_patch.clicked.connect(self.add_existing_patch)
        controls2.addWidget(self.add_patch)
        self.new_patch = QPushButton(tr("Neuen Patch anlegen"))
        self.new_patch.clicked.connect(self.create_patch)
        controls2.addWidget(self.new_patch)
        quilt_layout.addLayout(controls2)
        sidebar.addWidget(self.quilt_box)
        sidebar.setSizes([190, 360])
        self.series_path.currentIndexChanged.connect(self.refresh_series)
        self.patch_list.itemDoubleClicked.connect(lambda _item: self.edit_selected_patch())
        self.patch_list.currentItemChanged.connect(lambda *_args: self.update_quilt_actions())
        self.quilt_button = QPushButton(tr("Quilt-Patches"))
        self.quilt_button.setObjectName("debianQuiltPatches")
        self.quilt_button.setCheckable(True)
        self.quilt_button.setChecked(bool(self.series_path.count()))
        self.quilt_button.toggled.connect(self.show_quilt)
        layout.insertWidget(3, self.quilt_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.quilt_box.setVisible(bool(self.series_path.count()))
        self.diff = QPlainTextEdit()
        self.diff.setObjectName("debianEditorDiff")
        self.diff.setReadOnly(True)
        self.diff.setFont(self.editor.font())
        self.diff.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.diff_highlighter = DebianHighlight(self.diff.document())
        splitter.addWidget(self.diff)
        splitter.setStretchFactor(2, 2)
        self.diff.hide()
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
        self.update_actions()

    def show_quilt(self, visible=True):
        self.quilt_box.setVisible(visible)
        if visible:
            self.refresh_series()

    def set_context_valid(self, valid):
        if valid == self.context_valid:
            return
        self.context_valid = valid
        self.reviewed = None
        self.diff.hide()
        self.notice.setText(tr("Projektkontext geändert. Entwurf erhalten; zum ursprünglichen Projekt zurückkehren oder Editor schließen.")
                            if not valid else tr("Änderungen noch nicht geprüft."))
        self.update_actions()

    def refresh_series(self, *_args, selected=None):
        path = self.series_path.currentText()
        self.patch_list.clear()
        for index, name, enabled in series_rows(self.edits.get(path, "")):
            item = QListWidgetItem(("" if enabled else "[–] ") + name)
            item.setData(Qt.ItemDataRole.UserRole, (index, name, enabled))
            self.patch_list.addItem(item)
            if index == selected:
                self.patch_list.setCurrentItem(item)
        if self.patch_list.currentItem() is None and self.patch_list.count():
            self.patch_list.setCurrentRow(0)
        self.update_quilt_actions()

    def update_quilt_actions(self):
        item = self.patch_list.currentItem()
        enabled = not self.pending and item is not None
        row = self.patch_list.currentRow()
        self.patch_actions[0].setEnabled(enabled and row > 0)
        self.patch_actions[1].setEnabled(enabled and row + 1 < self.patch_list.count())
        self.patch_actions[2].setEnabled(enabled)
        name = item.data(Qt.ItemDataRole.UserRole)[1] if item else ""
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
        item = self.patch_list.currentItem()
        if self.pending or item is None:
            return
        index = item.data(Qt.ItemDataRole.UserRole)[0]
        text, index = change_series(self.edits[self.series_path.currentText()], index, action)
        self.set_series_text(text, index)

    def edit_selected_patch(self):
        item = self.patch_list.currentItem()
        if self.pending or item is None:
            return
        path = "debian/patches/" + item.data(Qt.ItemDataRole.UserRole)[1]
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
        self.diff.hide()
        self.notice.setText(tr("Änderungen noch nicht geprüft."))
        self.update_actions()
        if self.quilt_box.isVisible():
            self.refresh_series()

    def update_actions(self):
        self.editor.setReadOnly(self.pending)
        self.review.setEnabled(self.context_valid and not self.pending and bool(self.changes()))
        self.commit.setEnabled(self.context_valid and not self.pending and self.reviewed is not None)
        self.quilt_button.setEnabled(not self.pending and self.series_path.count() > 0)
        self.update_quilt_actions()

    def busy(self, value, message=""):
        self.pending = value
        if message:
            self.notice.setText(message)
        self.update_actions()

    def receive_review(self, repair):
        self.reviewed = repair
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
        self.quilt_box.hide()
        event.accept()
        if self.workspace_closed:
            callback, self.workspace_closed = self.workspace_closed, None
            callback()

    def reject(self):
        self.close()
