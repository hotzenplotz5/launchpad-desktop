"""Mobile workspace tests use isolated settings and the existing profile schema."""
import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtGui import QImage

from workspace import Workspace


class MobileWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.settings = QSettings(str(Path(self.directory.name) / "settings.ini"),
                                  QSettings.Format.IniFormat)
        self.workspace = Workspace(self.settings, Path(self.directory.name) / "logos")

    def test_preferences_persist_without_workspace_change(self):
        changes = []
        self.workspace.changed.connect(lambda: changes.append(True))
        self.workspace.setLanguage("de")
        self.workspace.setTheme("dark")
        self.workspace.setTheme("invalid")
        reopened = Workspace(self.settings)
        self.assertEqual((reopened.language, reopened.theme), ("de", "dark"))
        self.assertEqual(changes, [])

    def test_template_preferences_persist_and_reset_without_workspace_reload(self):
        from launchpad_desktop.packaging_templates import DEFAULT_SOURCES, DEFAULT_GITHUB_SOURCES
        changes = []
        self.workspace.changed.connect(lambda: changes.append(True))
        self.assertEqual(self.workspace.templateSources, DEFAULT_SOURCES)
        self.assertEqual(self.workspace.githubTemplateSources, DEFAULT_GITHUB_SOURCES)
        self.workspace.saveTemplateSources("alice/daily", "alice/plugin")
        reopened = Workspace(self.settings)
        self.assertEqual((reopened.templateSources, reopened.githubTemplateSources), ("alice/daily", "alice/plugin"))
        reopened.saveTemplateSources("", "")
        self.assertEqual((self.workspace.templateSources, self.workspace.githubTemplateSources), ("", ""))
        reopened.resetTemplateSources()
        self.assertEqual((self.workspace.templateSources, self.workspace.githubTemplateSources),
                         (DEFAULT_SOURCES, DEFAULT_GITHUB_SOURCES))
        self.assertEqual(changes, [])

    def test_logo_is_copied_and_preserved_on_edit(self):
        source = Path(self.directory.name) / "source.png"
        image = QImage(512, 256, QImage.Format.Format_RGB32)
        image.fill(0xff114422)
        self.assertTrue(image.save(str(source)))
        self.workspace.openWorkspace("example")
        self.assertTrue(self.workspace.addProject("Logo", "", "", "", QUrl.fromLocalFile(str(source))))
        item = self.workspace.selectedProject
        stored = Path(item["icon"])
        self.assertTrue(stored.is_file())
        self.assertEqual(QImage(str(stored)).width(), 256)
        source.unlink()
        self.assertTrue(self.workspace.editProject(item["id"], "Renamed", "", "", ""))
        self.assertEqual(self.workspace.selectedProject["icon"], str(stored))
        self.assertTrue(self.workspace.editProject(item["id"], "Renamed", "", "", "", QUrl(), True))
        self.assertEqual(self.workspace.selectedProject["icon"], "")

    def test_remote_logo_rejected(self):
        self.workspace.openWorkspace("example")
        self.assertFalse(self.workspace.addProject("Logo", "", "", "", QUrl("https://example.com/image.png")))
        self.assertEqual(self.workspace.projects, [])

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

    def test_edit_preserves_identity_and_selection(self):
        self.workspace.openWorkspace("example")
        self.workspace.addProject("Before", "octocat/Hello-World", "", "")
        identity = self.workspace.selectedProject["id"]
        self.assertTrue(self.workspace.editProject(identity, "After", "octocat/*", "project", "example/ppa"))
        self.assertEqual(self.workspace.selectedProject["id"], identity)
        self.assertEqual(self.workspace.selectedName, "After")
        reopened = Workspace(self.settings)
        self.assertEqual(reopened.selectedProject["id"], identity)
        self.assertEqual(reopened.selectedName, "After")
        self.assertEqual([r["kind"] for r in reopened.resources], ["github_owner", "project", "ppa"])

    def test_invalid_edit_keeps_profile(self):
        self.workspace.openWorkspace("example")
        self.workspace.addProject("Valid", "", "", "")
        identity = self.workspace.selectedProject["id"]
        self.assertFalse(self.workspace.editProject(identity, "", "", "", ""))
        self.assertEqual(self.workspace.selectedName, "Valid")

    def test_move_and_remove_roundtrip(self):
        self.workspace.openWorkspace("example")
        self.workspace.addProject("First", "", "", "")
        self.workspace.addProject("Second", "", "", "")
        identity = self.workspace.selectedProject["id"]
        self.assertTrue(self.workspace.canMoveEarlier)
        self.assertFalse(self.workspace.canMoveLater)
        self.assertTrue(self.workspace.moveProject(-1))
        self.assertFalse(self.workspace.moveProject(-1))
        self.assertEqual([p["name"] for p in Workspace(self.settings).projects], ["Second", "First"])
        self.assertTrue(self.workspace.removeProject(identity))
        self.assertFalse(self.workspace.removeProject(identity))
        reopened = Workspace(self.settings)
        self.assertEqual(reopened.selectedName, "")
        self.assertEqual([p["name"] for p in reopened.projects], ["First"])

    def test_remove_other_profile_keeps_selection(self):
        self.workspace.openWorkspace("example")
        self.workspace.addProject("First", "", "", "")
        first = self.workspace.selectedProject["id"]
        self.workspace.addProject("Second", "", "", "")
        self.assertTrue(self.workspace.removeProject(first))
        self.assertEqual(Workspace(self.settings).selectedName, "Second")


if __name__ == "__main__":
    unittest.main()
