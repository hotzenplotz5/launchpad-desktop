"""Native editor for a bounded, pinned Debian source snapshot."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import (QDialog, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QCheckBox, QHBoxLayout, QVBoxLayout, QSplitter,
                               QMessageBox)
import re

from .i18n import tr


class DebianHighlight(QSyntaxHighlighter):
    def highlightBlock(self, text):
        match = re.match(r"^(?:[A-Za-z][A-Za-z0-9-]*:|#.*)", text)
        if match:
            fmt = QTextCharFormat()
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
        self.setWindowTitle(tr("Debian-Paketierung bearbeiten"))
        self.setObjectName("debianEditor")
        self.resize(1000, 680)
        layout = QVBoxLayout(self)
        t = snapshot.target
        title = QLabel(t.github + " · " + t.branch + " @ " + t.github_sha[:12] +
                       "\n" + t.archive + " · " + t.series)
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
        splitter = QSplitter()
        self.files = QListWidget()
        self.files.setObjectName("debianEditorFiles")
        self.editor = QPlainTextEdit()
        self.editor.setObjectName("debianEditorText")
        self.editor.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.highlighter = DebianHighlight(self.editor.document())
        splitter.addWidget(self.files)
        splitter.addWidget(self.editor)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([220, 780])
        layout.addWidget(splitter, 2)
        self.diff = QPlainTextEdit()
        self.diff.setObjectName("debianEditorDiff")
        self.diff.setReadOnly(True)
        self.diff.setFont(self.editor.font())
        self.diff.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.diff.hide()
        layout.addWidget(self.diff, 1)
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
        self.update_actions()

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
        self.update_actions()

    def update_actions(self):
        self.editor.setReadOnly(self.pending)
        self.review.setEnabled(not self.pending and bool(self.changes()))
        self.commit.setEnabled(not self.pending and self.reviewed is not None)

    def busy(self, value, message=""):
        self.pending = value
        if message:
            self.notice.setText(message)
        self.update_actions()

    def receive_review(self, repair):
        self.reviewed = repair
        self.diff.setPlainText(repair.diff)
        self.diff.show()
        self.busy(False, str(len(repair.draft.files)) + " " + tr("Dateiänderungen geprüft. Diff ansehen und committen."))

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
        event.accept()

    def reject(self):
        self.close()
