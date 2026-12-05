"""Offscreen verification of the new Qt-only presentation helpers."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf

try:
    from PySide6.QtCore import Qt, QSettings
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@skipIf(QApplication is None, "PySide6 unavailable")
class LayoutWidgetTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_status_text_preserved_and_icon_only_for_status_column(self):
        from launchpad_desktop.ui_layout import status_item
        item = status_item("builds", "Build-Status", "Failed to build")
        self.assertEqual(item.text(), "Failed to build")
        self.assertFalse(item.icon().isNull())
        self.assertIn("Fehler", item.data(Qt.ItemDataRole.AccessibleDescriptionRole))
        other = status_item("builds", "Paket / Build", "Failed to build")
        self.assertTrue(other.icon().isNull())

    def test_hidden_ppa_sizes_not_overwritten_on_close(self):
        from launchpad_desktop.__main__ import MainWindow
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            window = MainWindow(None, settings)
            window.show()
            self.app.processEvents()
            window.ppa_splitter.setSizes([170, 400])
            window.window_layout.remember_ppa()
            saved = list(window.window_layout.ppa_sizes)
            window.set_view("recipes")
            self.assertTrue(window.ppa_pane.isHidden())
            window.close()
            self.assertEqual(settings.value("layout/ppa_sizes"), saved)
            restored = MainWindow(None, settings)
            self.addCleanup(restored.close)
            self.assertEqual(restored.window_layout.ppa_sizes, saved)
            self.assertFalse(restored.ppa_pane.isHidden())
