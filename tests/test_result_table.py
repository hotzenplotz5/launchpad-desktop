"""Offscreen result-table integration; no real API calls."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QTableWidget
except ImportError:
    QApplication = None


@skipIf(QApplication is None, "PySide6 unavailable")
class ResultTableTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from launchpad_desktop.ui_tables import ResultTable
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = QSettings(str(Path(self.temp.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.table = QTableWidget()
        self.addCleanup(self.table.close)
        self.renderer = ResultTable(self.table, self.settings)

    def test_selection_reordered_removed_and_hidden(self):
        r = self.renderer
        r.render("builds", ("Paket",), [("a",), ("b",)], ["a", "b"])
        self.table.selectRow(0)
        r.render("builds", ("Paket",), [("b",), ("a",)], ["b", "a"])
        self.assertEqual(self.table.currentRow(), 1)
        r.filter_page("b", [("b",), ("a",)])
        self.assertEqual(self.table.currentRow(), -1)
        self.table.selectRow(0)
        r.render("builds", ("Paket",), [("a",)], ["a"])
        self.assertEqual(self.table.currentRow(), -1)

    def test_saved_columns_are_per_mode_and_resettable(self):
        r = self.renderer
        r.render("builds", ("Paket",), [("a",)], ["a"])
        self.table.setColumnWidth(0, 350)
        r.render("recipes", ("Paket",), [("a",)], ["a"])
        self.table.setColumnWidth(0, 200)
        r.render("builds", ("Paket",), [("a",)], ["a"])
        self.assertEqual(self.table.columnWidth(0), 350)
        key = r.schema
        r.reset_widths()
        self.assertIsNone(self.settings.value(key))

    def test_legacy_widths_remain_exact_until_reset(self):
        from launchpad_desktop.table_state import column_key
        key = column_key("binaries", ("Binärpaket", "Version"))
        self.settings.setValue(key, [180, 350])
        self.table.resize(1400, 500)
        self.table.show()
        self.renderer.render("binaries", ("Binärpaket", "Version"), [("a", "1")], ["a"])
        self.app.processEvents()
        self.renderer.fit_viewport()
        self.assertEqual(self.renderer.widths(), [180, 350])
        self.renderer.reset_widths()
        self.assertGreaterEqual(sum(self.renderer.widths()), self.table.viewport().width() - 2)

    def test_viewport_teardown_with_pending_fit(self):
        from PySide6.QtCore import QCoreApplication, QEvent
        from launchpad_desktop.ui_tables import ResultTable
        from shiboken6 import isValid
        table = QTableWidget()
        renderer = ResultTable(table, self.settings)
        table.show()
        renderer.render("builds", ("Paket",), [("a",)], ["a"])
        table.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.assertFalse(isValid(table))
        self.assertFalse(isValid(renderer))
        # Late callbacks must not dereference the deleted C++ table.
        renderer.fit_viewport()

    def test_clear_prevents_selection_across_accounts(self):
        r = self.renderer
        r.render("builds", ("Paket",), [("a",)], ["a"])
        self.table.selectRow(0)
        r.clear()
        r.render("builds", ("Paket",), [("a",)], ["a"])
        self.assertEqual(self.table.currentRow(), -1)

    def test_compact_rows_and_full_text_without_grid(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QAbstractItemView
        r = self.renderer
        value = "example-package-" * 20 + "<literal>"
        r.render("builds", ("Paket",), [(value,)], ["a"])
        self.assertFalse(self.table.showGrid())
        self.assertTrue(self.table.alternatingRowColors())
        self.assertFalse(self.table.wordWrap())
        self.assertEqual(self.table.textElideMode(), Qt.TextElideMode.ElideRight)
        self.assertEqual(self.table.horizontalScrollMode(), QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.assertEqual(self.table.item(0, 0).text(), value)
        self.assertIn("&lt;literal&gt;", self.table.item(0, 0).toolTip())
        self.assertEqual(self.table.rowHeight(0), self.table.verticalHeader().defaultSectionSize())

    def test_project_rows_wrap_then_reset_for_package_view(self):
        r = self.renderer
        r.render("project_overview", ("Paket",), [("one\ntwo\nthree\nfour",)], ["a"])
        self.assertTrue(self.table.wordWrap())
        self.table.setRowHeight(0, 160)
        r.render("sources", ("Paket",), [("a",)], ["b"])
        self.assertFalse(self.table.wordWrap())
        self.assertEqual(self.table.rowHeight(0), self.table.verticalHeader().defaultSectionSize())
