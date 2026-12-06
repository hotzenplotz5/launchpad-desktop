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

    def test_outside_and_oversized_frame_fits_screen(self):
        from PySide6.QtCore import QRect
        from launchpad_desktop.ui_layout import bounded_frame
        screen = QRect(0, 0, 1280, 720)
        for frame in (QRect(3000, 10, 800, 600), QRect(-1000, -1000, 2400, 1000),
                      QRect(20, 20, 500, 300)):
            self.assertTrue(screen.contains(bounded_frame(frame, screen)))
        self.assertEqual(bounded_frame(QRect(20, 20, 500, 300), screen),
                         QRect(20, 20, 500, 300))

    def test_reset_preserves_accounts_and_other_preferences(self):
        from launchpad_desktop.ui_layout import reset_window_settings
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            settings.setValue("account", "test")
            settings.setValue("github/connected_owner", "test-gh")
            settings.setValue("appearance/theme", "dark")
            settings.setValue("layout/geometry", "old")
            settings.setValue("desktop/keep_open", True)
            reset_window_settings(settings)
            self.assertFalse(settings.contains("layout/geometry"))
            self.assertFalse(settings.value("desktop/keep_open", type=bool))
            self.assertEqual(settings.value("account"), "test")
            self.assertEqual(settings.value("github/connected_owner"), "test-gh")
            self.assertEqual(settings.value("appearance/theme"), "dark")

    def test_navigation_click_does_not_hide_main_window(self):
        from PySide6.QtTest import QTest
        from launchpad_desktop.__main__ import MainWindow
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            window = MainWindow(None, settings)
            try:
                window.resize(900, 600)
                window.show()
                self.app.processEvents()
                before = window.width()
                for row in (2, 1, 0, 3, 5, 6, 7, 1):
                    item = window.navigation.item(row)
                    QTest.mouseClick(window.navigation.viewport(), Qt.MouseButton.LeftButton,
                                     pos=window.navigation.visualItemRect(item).center())
                    self.app.processEvents()
                    self.assertTrue(window.isVisible())
                    self.assertFalse(window.isMinimized())
                    self.assertEqual(window.width(), before)
            finally:
                window.close()
