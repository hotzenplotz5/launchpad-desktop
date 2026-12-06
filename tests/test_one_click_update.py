"""One explicit update request, queued behind the existing worker."""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf
from unittest.mock import patch

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@skipIf(QApplication is None, "PySide6 unavailable")
class OneClickUpdateTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.github_connection import GitHubConnection
        from launchpad_desktop.updates import AvailableUpdate
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        settings = QSettings(str(Path(self.temp.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.window = MainWindow(None, settings)
        self.addCleanup(self.window.close)
        self.window.github_connection.receive(GitHubConnection("test", "connected"))
        self.updates = self.window.updates
        self.updates.supported = True
        self.updates.timer.stop()
        self.update = AvailableUpdate("0.1.52", 1, 2, "a" * 40,
                                      datetime.now(timezone.utc) + timedelta(days=1), "sha256:" + "a" * 64)
        self.updates.receive("test", (self.update, ""))

    def test_explicit_click_queues_and_installs_without_second_dialog(self):
        from launchpad_desktop.update_download import DownloadedInstaller
        w, u = self.window, self.updates
        w.job = object()
        with patch.object(w, "start_pending") as start, patch.object(w, "close") as close, \
             patch("launchpad_desktop.update_download.verify_file") as verify, \
             patch("launchpad_desktop.ui_updates.os.startfile", create=True) as launch:
            u.start_download()
            self.assertEqual(u.requested, ("test", self.update))
            start.assert_not_called()
            self.assertFalse(u.integrated.isEnabled())
            w.job = None
            u.advance_update()
            start.assert_called_once()
            self.assertEqual(w.pending[4], "updates_download")
            w.pending = None
            w.job = object()
            item = DownloadedInstaller(self.update.version, Path(self.temp.name) / "setup.exe", "a" * 64)
            u.receive_download((item, ""))
            u.advance_update()
            launch.assert_not_called()
            w.job = None
            u.download_finished()
            u.advance_update()
            verify.assert_called_once_with(item.path, item.sha256)
            launch.assert_called_once_with(str(item.path), "open", "/SILENT /NORESTART /LPDUPDATE=1")
            close.assert_called_once()
            self.assertIsNone(u.requested)

    def test_failed_download_never_starts_installer(self):
        w, u = self.window, self.updates
        with patch.object(w, "start_pending"), patch("launchpad_desktop.ui_updates.os.startfile", create=True) as launch:
            u.start_download()
            w.pending = None
            u.receive_download((None, "HTTP 403"))
            u.download_finished()
            u.advance_update()
            self.assertIsNone(u.requested)
            self.assertTrue(u.integrated.isEnabled())
            self.assertIn("HTTP 403", w.status.text())
            launch.assert_not_called()
