"""Mobile workspace tests use isolated settings and the existing profile schema."""
import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QSettings

from workspace import Workspace


class MobileWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.settings = QSettings(str(Path(self.directory.name) / "settings.ini"),
                                  QSettings.Format.IniFormat)
        self.workspace = Workspace(self.settings)

    def test_create_requires_explicit_workspace(self):
        self.assertFalse(self.workspace.addProject("Example", "", "", ""))
        self.assertEqual(self.workspace.projects, [])

    def test_shared_profiles_roundtrip_and_selection(self):
        self.assertTrue(self.workspace.openWorkspace("example"))
        self.assertTrue(self.workspace.addProject("Example", "octocat/Hello-World",
                                                   "example-project", "example/ppa"))
        identity = self.workspace.projects[0]["id"]
        self.settings.sync()
        reopened = Workspace(self.settings)
        self.assertEqual(reopened.account, "example")
        self.assertEqual(reopened.selectedName, "Example")
        self.assertEqual(reopened.projects[0]["id"], identity)
        self.assertEqual([r["kind"] for r in reopened.resources], ["github", "project", "ppa"])

    def test_account_isolation(self):
        self.workspace.openWorkspace("one")
        self.workspace.addProject("One", "octocat/*", "", "")
        self.workspace.openWorkspace("two")
        self.assertEqual(self.workspace.projects, [])
        self.workspace.openWorkspace("one")
        self.assertEqual(self.workspace.resources[0]["kind"], "github_owner")

    def test_invalid_project_does_not_change_storage(self):
        self.workspace.openWorkspace("example")
        self.assertFalse(self.workspace.addProject("Bad", "invalid/repo/extra", "", ""))
        self.assertEqual(self.workspace.projects, [])
        self.assertEqual(Workspace(self.settings).projects, [])

    def test_unknown_selection_is_not_implicit(self):
        self.workspace.openWorkspace("example")
        self.assertFalse(self.workspace.selectProject("missing"))
        self.assertEqual(self.workspace.selectedName, "")


if __name__ == "__main__":
    unittest.main()
