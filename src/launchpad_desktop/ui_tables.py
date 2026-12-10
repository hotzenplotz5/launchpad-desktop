"""Render the existing result table without changing DTO order or action targets."""
from PySide6.QtCore import QEvent, QObject, QTimer, Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView
from shiboken6 import isValid

from .i18n import tr
from .table_state import column_key, restored_index, valid_widths, fit_column_widths
from .ui_layout import status_item


class ResultTable(QObject):
    def __init__(self, table, settings):
        super().__init__(table)
        self.table = table
        self.settings = settings
        self.keys = ()
        self.schema = None
        self.rendering = False
        self.preferred_widths = []
        self.natural_widths = []
        self.flex_columns = ()
        self.manual_columns = set()
        self.fit_timer = QTimer(self)
        self.fit_timer.setSingleShot(True)
        self.fit_timer.timeout.connect(self.fit_viewport)
        table.viewport().installEventFilter(self)
        font = table.font()
        if 0 < font.pointSize() < 10:
            font.setPointSize(10)
            table.setFont(font)
        header = table.horizontalHeader()
        header.setMinimumSectionSize(60)
        header.setMaximumSectionSize(2000)
        header.setStretchLastSection(False)
        header.sectionResized.connect(self.remember_widths)
        table.setSortingEnabled(False)
        table.setShowGrid(False)
        table.setAlternatingRowColors(True)
        table.setTextElideMode(Qt.TextElideMode.ElideRight)
        table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        table.verticalHeader().hide()

    def eventFilter(self, watched, event):
        # Installed only on the viewport. Qt may dispatch teardown events
        # after the owning QTableWidget has already been deleted.
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            timer = getattr(self, "fit_timer", None)
            if timer is not None and isValid(timer):
                timer.start(0)
        return False

    def clear_selection(self):
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)

    def clear(self):
        self.keys = ()
        self.schema = None
        self.fit_timer.stop()
        self.preferred_widths = []
        self.natural_widths = []
        self.flex_columns = ()
        self.manual_columns.clear()
        self.clear_selection()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)

    def render(self, mode, headers, rows, keys, raw_statuses=None):
        headers, rows, keys = tuple(headers), tuple(rows), tuple(keys)
        if len(rows) != len(keys) or any(len(row) != len(headers) for row in rows):
            raise ValueError("Invalid table dimensions")
        schema = column_key(mode, headers)
        previous_row = self.table.currentRow()
        selection = restored_index(self.keys, previous_row, keys) if self.schema == schema else None
        old_widths = self.preferred_widths if self.schema == schema else None
        old_manual = set(self.manual_columns) if self.schema == schema else set()
        self.rendering = True
        self.table.setUpdatesEnabled(False)
        try:
            self.clear_selection()
            self.table.clearContents()
            self.table.setColumnCount(len(headers))
            self.table.setHorizontalHeaderLabels([tr(header) for header in headers])
            self.table.setRowCount(len(rows))
            multiline = mode in ("project_overview", "repository_recipe_project")
            self.table.setWordWrap(multiline)
            row_height = max(34, self.table.fontMetrics().height() + 14)
            self.table.verticalHeader().setDefaultSectionSize(row_height)
            for i, cells in enumerate(rows):
                self.table.setRowHidden(i, False)
                self.table.setRowHeight(i, row_height)
                for j, value in enumerate(cells):
                    raw = raw_statuses[i] if raw_statuses is not None and headers[j] == "Status" else None
                    self.table.setItem(i, j, status_item(mode, headers[j], value, raw))
            self.schema, self.keys = schema, keys
            header = self.table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
            self.flex_columns = tuple(i for i, name in enumerate(headers) if name in (
                "Repository", "GitHub-Repository", "Quellpaket", "Binärpaket", "Paket / Build", "Version",
                "Beschreibung", "Name", "Paket", "Launchpad-Paket", "Geprüfte Ziele / Version")) or (0,)
            self.measure_widths(headers)
            saved = valid_widths(self.settings.value(schema), len(headers))
            widths = saved or old_widths
            self.preferred_widths = list(widths) if widths else self.default_widths()
            if saved:
                # A legacy saved width vector has no per-column metadata:
                # treat every saved width as explicit, preserving its contract.
                locks = self.settings.value(schema + "/manual", None)
                try:
                    parsed = {int(i) for i in locks} if isinstance(locks, (list, tuple)) else None
                except (TypeError, ValueError):
                    parsed = None
                self.manual_columns = (parsed if parsed and all(0 <= i < len(headers) for i in parsed)
                                       else set(range(len(headers))))
            else:
                self.manual_columns = old_manual if old_widths else set()
            if "Launchpad-Paket" in headers:
                index = headers.index("Launchpad-Paket")
                if index not in self.manual_columns:
                    self.preferred_widths[index] = max(180, self.preferred_widths[index])
            self.apply_fit()
            if multiline:
                self.table.resizeRowsToContents()
            if selection is not None:
                self.table.selectRow(selection)
            else:
                self.clear_selection()
        finally:
            self.table.setUpdatesEnabled(True)
            self.rendering = False
            self.fit_timer.start(0)

    def widths(self):
        return valid_widths([self.table.columnWidth(i) for i in range(self.table.columnCount())],
                            self.table.columnCount())

    def measure_widths(self, headers):
        # Size hints do not resize columns or persist automatic widths.
        self.natural_widths = [min(2000, max(80, self.table.sizeHintForColumn(i),
                                self.table.horizontalHeader().sectionSizeHint(i),
                                180 if headers[i] == "Launchpad-Paket" else
                                150 if headers[i] == "Buildlog" else 80))
                               for i in range(self.table.columnCount())]

    def default_widths(self):
        return [min(520, width) for width in self.natural_widths]

    def apply_fit(self):
        widths = fit_column_widths(self.preferred_widths, self.natural_widths,
                                  tuple(i for i in self.flex_columns if i not in self.manual_columns),
                                  self.table.viewport().width())
        for i, width in enumerate(widths):
            if self.table.columnWidth(i) != width:
                self.table.setColumnWidth(i, width)

    def fit_viewport(self):
        table = getattr(self, "table", None)
        if table is None or not isValid(table) or self.schema is None or self.rendering or not table.isVisible():
            return
        self.rendering = True
        try:
            self.apply_fit()
        finally:
            self.rendering = False

    def remember_widths(self, index, _old, width):
        if not self.rendering and self.schema is not None and 0 <= index < len(self.preferred_widths):
            if 60 <= width <= 2000:
                self.preferred_widths[index] = width
                self.manual_columns.add(index)
                self.settings.setValue(self.schema, self.preferred_widths)
                self.settings.setValue(self.schema + "/manual", sorted(self.manual_columns))

    def reset_widths(self):
        if self.schema is None:
            return
        self.rendering = True
        try:
            self.settings.remove(self.schema)
            self.manual_columns.clear()
            self.preferred_widths = self.default_widths()
            self.apply_fit()
        finally:
            self.rendering = False

    def filter_page(self, query, rows):
        query = query.strip().casefold()
        for i, row in enumerate(rows):
            self.table.setRowHidden(i, bool(query) and not any(query in str(cell).casefold() for cell in row))
        current = self.table.currentRow()
        if current >= 0 and self.table.isRowHidden(current):
            self.clear_selection()
