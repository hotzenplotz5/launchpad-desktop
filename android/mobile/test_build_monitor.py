import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from PySide6.QtCore import QSettings
from build_monitor import BuildMonitor, targets_for
from launchpad_desktop.launchpad import DetailRow
from workspace import Workspace


class BuildMonitorTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.settings = QSettings(str(Path(self.directory.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.workspace = Workspace(self.settings)
        self.workspace.openWorkspace("example")
        self.workspace.addProject("Selected", "octocat/*", "project", "example/ppa")
        self.monitor = BuildMonitor(self.workspace, self.settings)

    def test_explicit_selected_ppa_and_opt_in(self):
        self.assertEqual(targets_for(self.workspace), ("example/ppa",))
        self.assertFalse(self.monitor.enabled)
        self.monitor.setEnabled(True)
        self.assertTrue(BuildMonitor(self.workspace, self.settings).enabled)
        self.assertIsNone(self.monitor._job)

    def test_observed_transitions_and_identity_reset(self):
        self.monitor.setEnabled(True)
        self.monitor._active = True
        job = Mock()
        job.cancelled.is_set.return_value = False
        job.targets = ("example/ppa",)
        self.monitor._job = job
        def row(state):
            return DetailRow(("pkg", "1", "noble", "amd64", state), build_kind="binary", build_link="build/1")
        self.monitor._receive(job, {"example/ppa": (row("Currently building"),)})
        self.assertEqual(self.monitor.succeeded, 0)
        self.monitor._receive(job, {"example/ppa": (row("Successfully built"),)})
        self.assertEqual(self.monitor.succeeded, 1)
        self.monitor._receive(job, {"example/ppa": (row("Successfully built"),)})
        self.assertEqual(self.monitor.succeeded, 1)
        self.monitor._active = False
        self.workspace.openWorkspace("other")
        self.assertEqual(self.monitor.succeeded, 0)
        self.assertEqual(self.monitor.targetCount, 0)
        job.cancelled.set.assert_called_once()
        self.monitor._job = None


    def test_native_notification_opt_in_permission_and_no_duplicate_transitions(self):
        notifier = Mock()
        notifier.available.return_value = True
        notifier.post.return_value = True
        monitor = BuildMonitor(self.workspace, self.settings, notifier=notifier)
        monitor.setEnabled(True)
        monitor._active = True
        job = Mock()
        job.cancelled.is_set.return_value = False
        job.targets = ("example/ppa",)
        monitor._job = job
        def row(state):
            return DetailRow(("pkg", "1", "noble", "amd64", state), build_kind="binary", build_link="build/1")
        monitor._receive(job, {"example/ppa": (row("Currently building"),)})
        monitor._receive(job, {"example/ppa": (row("Successfully built"),)})
        notifier.post.assert_not_called()
        monitor.setNotificationsEnabled(True)
        notifier.request.assert_not_called()
        monitor._receive(job, {"example/ppa": (row("Currently building"),)})
        monitor._receive(job, {"example/ppa": (row("Failed to build"),)})
        notifier.post.assert_called_once_with(1, 1, self.workspace.language == "de")
        monitor._receive(job, {"example/ppa": (row("Failed to build"),)})
        notifier.post.assert_called_once()
        monitor.acknowledge()
        notifier.clear.assert_called_once()
        monitor._job = None
        monitor._active = False

    def test_notification_denial_does_not_disable_build_monitoring(self):
        notifier = Mock()
        notifier.available.return_value = False
        monitor = BuildMonitor(self.workspace, self.settings, notifier=notifier)
        monitor.setEnabled(True)
        monitor.setNotificationsEnabled(True)
        notifier.request.assert_called_once()
        self.assertEqual(monitor.notificationState, "blocked")
        self.assertTrue(monitor.enabled)
        monitor.openNotificationSettings()
        notifier.settings.assert_called_once()
        monitor.setNotificationsEnabled(False)
        self.assertEqual(monitor.notificationState, "off")
        self.assertTrue(monitor.enabled)
