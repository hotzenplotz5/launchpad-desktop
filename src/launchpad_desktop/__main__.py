"""Native composition root and first real PPA workflow."""
import sys
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QRunnable, QSettings, QStandardPaths, QThreadPool, QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QApplication, QHeaderView, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    QComboBox, QDialog, QPlainTextEdit,
)

from . import __version__
from .application import refresh_archives, fetch_sources, fetch_detail
from .cache import Cache
from .launchpad import PAGE_SIZE


class WorkerSignals(QObject):
    result = Signal(int, str, object)
    finished = Signal(int)


class RefreshJob(QRunnable):
    def __init__(self, generation, account, cache, ppa=None, offset=0,
                 mode='sources', source_name='', build_state=''):
        super().__init__()
        self.generation = generation
        self.account = account
        self.cache = cache
        self.ppa = ppa
        self.offset = offset
        self.mode = mode
        self.source_name = source_name
        self.build_state = build_state
        self.cancelled = Event()
        self.signals = WorkerSignals()

    def run(self):
        try:
            def publish(kind, data):
                self.signals.result.emit(self.generation, kind, data)
            if self.mode == "archives":
                refresh_archives(self.account, self.cache, self.cancelled, publish)
            elif self.mode == "sources":
                fetch_sources(self.account, self.ppa, self.offset, self.cancelled, publish)
            else:
                fetch_detail(self.mode, self.account, self.ppa, self.offset,
                             self.source_name, self.build_state, self.cancelled, publish)
        finally:
            self.signals.finished.emit(self.generation)


class MainWindow(QMainWindow):
    def __init__(self, cache, settings):
        super().__init__()
        self.cache = cache
        self.settings = settings
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.job = None
        self.pending = None
        self.generation = 0
        self.active_account = None
        self.closing = False
        self.data_stamp = None
        self.cache_warning = None
        self.detail_ppa = None
        self.detail_query = None
        self.detail_rows = ()
        self.detail_offset = 0
        self.detail_has_next = False
        self.setWindowTitle(f"Launchpad Desktop {__version__}")
        self.resize(1160, 800)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)
        title = QLabel("Launchpad Desktop")
        font = title.font()
        font.setPointSize(22)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)
        layout.addWidget(QLabel("Meine PPAs · Öffentlicher API-Zugriff"))

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Launchpad-Konto:"))
        self.account = QLineEdit(str(settings.value("account", "")))
        self.account.setPlaceholderText("Launchpad-Benutzername")
        self.account.returnPressed.connect(self.refresh)
        controls.addWidget(self.account, 1)
        button = QPushButton("Aktualisieren")
        button.clicked.connect(self.refresh)
        controls.addWidget(button)
        layout.addLayout(controls)

        self.count = QLabel("Noch keine Daten geladen")
        layout.addWidget(self.count)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["PPA", "Bezeichnung"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        layout.addWidget(self.table, 1)
        self.table.cellDoubleClicked.connect(lambda row, column: self.open_packages())
        detail_controls = QHBoxLayout()
        self.open_button = QPushButton("Pakete anzeigen")
        self.open_button.clicked.connect(self.open_packages)
        detail_controls.addWidget(self.open_button)
        self.detail_title = QLabel("Veröffentlichte Quellpakete")
        self.detail_title.setTextFormat(Qt.TextFormat.PlainText)
        detail_controls.addWidget(self.detail_title, 1)
        self.previous_button = QPushButton("Zurück")
        self.next_button = QPushButton("Weiter")
        self.previous_button.clicked.connect(lambda: self.turn_page(-1))
        self.next_button.clicked.connect(lambda: self.turn_page(1))
        detail_controls.addWidget(self.previous_button)
        detail_controls.addWidget(self.next_button)
        layout.addLayout(detail_controls)
        build_controls = QHBoxLayout()
        recipes_button = QPushButton("Rezepte")
        recipes_button.clicked.connect(lambda: self.request_detail("recipes", None, 0))
        build_controls.addWidget(recipes_button)
        builds_button = QPushButton("Binär-Builds")
        builds_button.clicked.connect(self.open_builds)
        build_controls.addWidget(builds_button)
        self.source_filter = QLineEdit()
        self.source_filter.setPlaceholderText("Exakter Paketname (optional)")
        self.source_filter.returnPressed.connect(self.open_builds)
        build_controls.addWidget(self.source_filter, 1)
        self.state_filter = QComboBox()
        self.state_filter.addItem("Alle Build-Zustände", "")
        for state in ("Needs building", "Successfully built", "Failed to build",
                      "Dependency wait", "Chroot problem", "Build for superseded Source",
                      "Currently building", "Failed to upload", "Uploading build",
                      "Cancelling build", "Cancelled build", "Gathering build output"):
            self.state_filter.addItem(state, state)
        build_controls.addWidget(self.state_filter)
        layout.addLayout(build_controls)
        row_actions = QHBoxLayout()
        history_button = QPushButton("Rezept-Builds anzeigen")
        history_button.clicked.connect(self.open_recipe_builds)
        row_actions.addWidget(history_button)
        log_button = QPushButton("Build-Log anzeigen")
        log_button.clicked.connect(self.open_log)
        row_actions.addWidget(log_button)
        copy_button = QPushButton("Log-Link kopieren")
        copy_button.clicked.connect(self.copy_log_link)
        row_actions.addWidget(copy_button)
        row_actions.addStretch()
        layout.addLayout(row_actions)
        self.description = QLabel()
        self.description.setTextFormat(Qt.TextFormat.PlainText)
        self.description.setWordWrap(True)
        layout.addWidget(self.description)
        self.sources = QTableWidget(0, 5)
        self.sources.setHorizontalHeaderLabels(["Quellpaket", "Version", "Ubuntu-Serie", "Pocket", "Status"])
        self.sources.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sources.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.sources.setAlternatingRowColors(True)
        self.sources.verticalHeader().hide()
        self.sources.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.sources.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.sources, 2)
        self.update_page_buttons()
        self.status = QLabel("Konto eingeben und aktualisieren.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.setCentralWidget(central)
        if self.account.text().strip():
            QTimer.singleShot(0, self.refresh)

    @Slot()
    def refresh(self):
        account = self.account.text().strip().removeprefix("~").lower()
        if not account:
            self.status.setText("Bitte einen Launchpad-Benutzernamen eingeben.")
            return
        self.account.setText(account)
        self.settings.setValue("account", account)
        if self.job is not None and self.job.mode == "archives" and account == self.active_account and self.pending is None:
            return  # Coalesce duplicate refreshes, keep the UI responsive.
        self.generation += 1
        if account != self.active_account:
            self.table.setRowCount(0)
            self.count.setText("Noch keine Daten für dieses Konto geladen")
        if account != self.active_account:
            self.data_stamp = None
        self.active_account = account
        self.clear_details()
        self.cache_warning = None
        self.status.setText("Aktualisiere öffentliche PPA-Daten …")
        self.pending = (self.generation, account, None, 0, "archives", "", "")
        if self.job is not None:
            self.job.cancelled.set()
        else:
            self.start_pending()

    def clear_details(self):
        self.detail_ppa = None
        self.detail_query = None
        self.detail_rows = ()
        self.detail_offset = 0
        self.detail_has_next = False
        self.sources.setRowCount(0)
        self.description.clear()
        self.detail_title.setText("Veröffentlichte Quellpakete")
        self.update_page_buttons()

    def update_page_buttons(self):
        busy = self.job is not None or self.pending is not None
        self.previous_button.setEnabled(not busy and self.detail_query is not None and self.detail_offset > 0)
        self.next_button.setEnabled(not busy and self.detail_query is not None and self.detail_has_next)

    @Slot()
    def open_packages(self):
        row = self.table.currentRow()
        item = self.table.item(row, 0)
        if item is None or self.active_account is None:
            self.status.setText("Bitte eine PPA auswählen.")
            return
        self.request_sources(item.text(), 0)

    def request_sources(self, ppa, offset):
        self.request_detail("sources", ppa, offset)

    def request_detail(self, mode, target, offset, source_name="", build_state=""):
        if self.active_account is None:
            self.status.setText("Bitte zuerst ein Launchpad-Konto laden.")
            return
        query = (mode, target, source_name, build_state)
        if query != self.detail_query:
            self.clear_details()
            self.detail_query = query
            self.detail_ppa = target if mode == "sources" else None
            self.detail_title.setText("Lade neue Ansicht …")
        self.enqueue_detail(mode, target, offset, source_name, build_state)

    def enqueue_detail(self, mode, target, offset=0, source_name="", build_state=""):
        self.generation += 1
        self.pending = (self.generation, self.active_account, target, offset,
                        mode, source_name, build_state)
        self.status.setText("Launchpad-Abfrage läuft …")
        self.update_page_buttons()
        if self.job is not None:
            self.job.cancelled.set()
        else:
            self.start_pending()

    def turn_page(self, direction):
        if self.detail_query is None:
            return
        mode, target, source_name, build_state = self.detail_query
        self.request_detail(mode, target, max(0, self.detail_offset + direction * PAGE_SIZE),
                            source_name, build_state)

    @Slot()
    def open_builds(self):
        item = self.table.item(self.table.currentRow(), 0)
        if item is None:
            self.status.setText("Bitte eine PPA auswählen.")
            return
        self.request_detail("builds", item.text(), 0,
                            self.source_filter.text().strip(), self.state_filter.currentData())

    def selected_detail(self):
        row = self.sources.currentRow()
        return self.detail_rows[row] if 0 <= row < len(self.detail_rows) else None

    @Slot()
    def open_recipe_builds(self):
        row = self.selected_detail()
        if row is None or not row.recipe_link:
            self.status.setText("Bitte ein Rezept in der Rezeptliste auswählen.")
            return
        self.request_detail("recipe_builds", row.recipe_link, 0)

    @Slot()
    def open_log(self):
        row = self.selected_detail()
        if row is None or not row.log_url:
            self.status.setText("Für die ausgewählte Zeile ist kein Log verfügbar.")
            return
        self.enqueue_detail("log", row.log_url)

    @Slot()
    def copy_log_link(self):
        row = self.selected_detail()
        if row is None or not row.log_url:
            self.status.setText("Für die ausgewählte Zeile ist kein Log verfügbar.")
            return
        QApplication.clipboard().setText(row.log_url)
        self.status.setText("Log-Link kopiert.")

    def show_log(self, preview):
        dialog = QDialog(self)
        dialog.setWindowTitle("Launchpad Build-Log")
        dialog.resize(1000, 700)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Vorschau begrenzt auf 2 MiB" if preview.truncated else "Vollständiger geladener Log"))
        editor = QPlainTextEdit()
        editor.setReadOnly(True)
        editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        editor.setPlainText(preview.text)
        layout.addWidget(editor)
        copy_button = QPushButton("Angezeigten Log kopieren")
        copy_button.clicked.connect(lambda: QApplication.clipboard().setText(editor.toPlainText()))
        layout.addWidget(copy_button)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()

    def start_pending(self):
        if self.pending is None or self.closing:
            return
        generation, account, ppa, offset, mode, source_name, build_state = self.pending
        self.pending = None
        job = RefreshJob(generation, account, self.cache, ppa, offset, mode, source_name, build_state)
        job.signals.result.connect(self.on_result, Qt.ConnectionType.QueuedConnection)
        job.signals.finished.connect(self.on_finished, Qt.ConnectionType.QueuedConnection)
        self.job = job
        self.pool.start(job)
        self.update_page_buttons()

    @Slot(int, str, object)
    def on_result(self, generation, kind, data):
        if generation != self.generation or self.closing:
            return
        if kind == "source_error":
            self.status.setText(str(data))
            return
        if kind == "log":
            self.show_log(data)
            self.status.setText("Build-Log geladen.")
            return
        if kind == "detail":
            self.detail_offset = data.offset
            self.detail_has_next = data.has_next
            self.detail_rows = data.rows
            self.description.clear()
            self.sources.clearContents()
            self.sources.setColumnCount(len(data.headers))
            self.sources.setHorizontalHeaderLabels(data.headers)
            self.sources.setRowCount(len(data.rows))
            for row, record in enumerate(data.rows):
                for column, value in enumerate(record.cells):
                    self.sources.setItem(row, column, QTableWidgetItem(value))
            self.sources.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            self.detail_title.setText(f"{data.title} · Seite {data.offset // PAGE_SIZE + 1} · {len(data.rows)} Einträge")
            self.status.setText("Live · Öffentliche Launchpad-Daten")
            return
        if kind == "sources":
            self.detail_rows = ()
            self.sources.clearContents()
            self.sources.setColumnCount(5)
            self.sources.setHorizontalHeaderLabels(["Quellpaket", "Version", "Ubuntu-Serie", "Pocket", "Status"])
            self.sources.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            self.sources.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            self.detail_offset = data.offset
            self.detail_has_next = data.has_next
            self.description.setText(data.description)
            self.sources.setRowCount(len(data.rows))
            for row, publication in enumerate(data.rows):
                for column, value in enumerate((publication.name, publication.version, publication.series, publication.pocket, publication.status)):
                    self.sources.setItem(row, column, QTableWidgetItem(str(value)))
            self.detail_title.setText(f"{self.detail_ppa} · Seite {data.offset // PAGE_SIZE + 1} · {len(data.rows)} Einträge")
            self.status.setText("Live · Veröffentlichte Quellpakete")
            return
        if kind == "warning":
            self.cache_warning = str(data)
            self.status.setText(self.cache_warning)
            return
        if kind == "error":
            suffix = f" · Letzter Datenstand {self.data_stamp}" if self.data_stamp else ""
            self.status.setText(str(data) + suffix)
            return
        self.data_stamp = data.fetched_at
        self.table.setRowCount(len(data.archives))
        for row, archive in enumerate(data.archives):
            self.table.setItem(row, 0, QTableWidgetItem(archive.name))
            self.table.setItem(row, 1, QTableWidgetItem(archive.display_name))
        self.count.setText(f"{len(data.archives)} öffentliche PPAs · {self.active_account}")
        if kind == "cache":
            self.status.setText(f"Cache · Stand {data.fetched_at} · Aktualisierung läuft")
        else:
            suffix = f" · {self.cache_warning}" if self.cache_warning else ""
            self.status.setText(f"Live · Stand {data.fetched_at}" + suffix)

    @Slot(int)
    def on_finished(self, generation):
        self.job = None
        if self.closing:
            QTimer.singleShot(0, self.close)
        else:
            self.start_pending()
            self.update_page_buttons()

    def closeEvent(self, event):
        if self.job is not None:
            self.closing = True
            self.pending = None
            self.job.cancelled.set()
            self.hide()
            event.ignore()
        else:
            event.accept()


def main():
    app = QApplication(sys.argv)
    app.setOrganizationName("LaunchpadDesktop")
    app.setApplicationName("Launchpad Desktop")
    app.setApplicationVersion(__version__)
    settings = QSettings()
    directory = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    window = MainWindow(Cache(directory / "cache.sqlite3"), settings)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
