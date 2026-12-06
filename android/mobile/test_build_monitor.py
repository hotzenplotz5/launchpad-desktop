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
