"""Offscreen desktop preference test, without claiming native Windows delivery."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf
from unittest.mock import patch

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QMainWindow
except ImportError:
    QApplication = None


@skipIf(QApplication is None, "PySide6 unavailable")
class DesktopTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_unavailable_tray_does_not_hide_window_even_if_preferred(self):
        from launchpad_desktop.ui_desktop import DesktopIntegration
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            window = QMainWindow()
            with patch("launchpad_desktop.ui_desktop.QSystemTrayIcon.isSystemTrayAvailable", return_value=False):
                integration = DesktopIntegration(window, settings)
                self.assertFalse(integration.keep_open.isChecked())
                self.assertFalse(integration.notices.isChecked())
                integration.keep_open.setChecked(True)
                self.assertFalse(integration.should_hide())
                self.assertTrue(settings.value("desktop/keep_open", type=bool))
                integration.close()
            window.close()

    def test_original_icon_render_and_ico(self):
        from launchpad_desktop.app_brand import app_icon, ICON_SIZES, write_windows_icon
        icon = app_icon()
        self.assertFalse(icon.isNull())
        self.assertEqual({(s.width(), s.height()) for s in icon.availableSizes()},
                         {(s, s) for s in ICON_SIZES})
        with TemporaryDirectory() as directory:
            path = Path(directory) / "app.ico"
            write_windows_icon(path)
            self.assertGreater(path.stat().st_size, 1000)
