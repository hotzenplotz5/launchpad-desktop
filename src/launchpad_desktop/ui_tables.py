"""Render the existing result table without changing DTO order or action targets."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView

from .i18n import tr
from .table_state import column_key, restored_index, valid_widths
from .ui_layout import status_item


class ResultTable:
    def __init__(self, table, settings):
        self.table = table
        self.settings = settings
        self.keys = ()
        self.schema = None
        self.rendering = False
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

    def clear_selection(self):
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)

    def clear(self):
        self.keys = ()
        self.schema = None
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
        old_widths = self.widths() if self.schema == schema else None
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
            row_height = max(26, self.table.fontMetrics().height() + 10)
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
            widths = valid_widths(self.settings.value(schema), len(headers)) or old_widths
            if widths is None:
                self.auto_widths()
            else:
                for i, width in enumerate(widths):
                    self.table.setColumnWidth(i, width)
            if multiline:
                self.table.resizeRowsToContents()
            if selection is not None:
                self.table.selectRow(selection)
            else:
                self.clear_selection()
        finally:
            self.table.setUpdatesEnabled(True)
            self.rendering = False

    def widths(self):
        return valid_widths([self.table.columnWidth(i) for i in range(self.table.columnCount())],
                            self.table.columnCount())

    def auto_widths(self):
        self.table.resizeColumnsToContents()
        for i in range(self.table.columnCount()):
            self.table.setColumnWidth(i, min(520, max(80, self.table.columnWidth(i))))

    def remember_widths(self, *_):
        if not self.rendering and self.schema is not None:
            widths = self.widths()
            if widths is not None:
                self.settings.setValue(self.schema, widths)

    def reset_widths(self):
        if self.schema is None:
            return
        self.rendering = True
        try:
            self.settings.remove(self.schema)
            self.auto_widths()
        finally:
            self.rendering = False

    def filter_page(self, query, rows):
        query = query.strip().casefold()
        for i, row in enumerate(rows):
            self.table.setRowHidden(i, bool(query) and not any(query in str(cell).casefold() for cell in row))
        current = self.table.currentRow()
        if current >= 0 and self.table.isRowHidden(current):
            self.clear_selection()
