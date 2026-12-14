"""Offscreen regression for visible Quilt actions in the existing editor."""
import os
from types import SimpleNamespace
from unittest import TestCase, skipIf

try:
    from PySide6.QtWidgets import QApplication, QWidget
except ImportError:
    QApplication = None


@skipIf(QApplication is None, "PySide6 unavailable")
class QuiltEditorUiTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_shared_project_tree_opens_exact_files_and_tracks_local_draft(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from PySide6.QtCore import QSettings
        from launchpad_desktop.project_profiles import profile
        from launchpad_desktop.ui_project_profiles import ProjectProfilesPanel
        from launchpad_desktop.packaging_draft import DraftFile
        from launchpad_desktop.ui_debian_editor import DebianEditor
        parent = QWidget()
        parent.authenticated = False
        parent.review_debian_editor = lambda editor: None
        parent.commit_debian_editor = lambda editor: None
        target = SimpleNamespace(github="owner/repo", branch="main",
                                 github_sha="a"*40, archive="ppa", series="noble")
        series, patch = "debian/patches/series", "debian/patches/a.patch"
        snapshot = SimpleNamespace(target=target, omitted=("debian/patches/large.patch",),
            files=(DraftFile(series, "a.patch\n", "a.patch\n", "100644"),
                   DraftFile(patch, "old\n", "old\n", "100644")))
        editor = DebianEditor(parent, snapshot, ())
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            panel = ProjectProfilesPanel(settings, lambda *_: None)
            try:
                panel.set_account("owner")
                project = profile("Project", repositories=("owner/repo",))
                panel.store([project], project)
                panel.set_home_mode(True)
                panel.set_workspace_editor(editor)
                root = panel.project_list.topLevelItem(0)
                self.assertEqual(root.text(0), "Project")
                self.assertEqual(root.child(0).text(0), "owner/repo")
                self.assertEqual(root.child(0).child(0).text(0), "debian")
                self.assertTrue(editor.file_sidebar.isHidden())
                self.assertTrue(panel.workspace_items["debian/patches/large.patch"].isDisabled())
                panel.activate_project_item(panel.workspace_items[patch])
                self.assertEqual(editor.path, patch)
                editor.editor.setPlainText("new\n")
                self.assertEqual(panel.workspace_items[patch].text(0), "a.patch *")
                self.assertEqual(editor.changes(), ((patch, "new\n"),))
                editor.open_file(series)
                self.assertIs(panel.project_list.currentItem(), panel.workspace_items[series])
                panel.set_workspace_editor(None)
                self.assertEqual(root.childCount(), 0)
                self.assertFalse(editor.file_sidebar.isHidden())
                self.assertEqual(editor.changes(), ((patch, "new\n"),))
                editor.set_context_valid(False)
                panel.set_workspace_editor(editor)
                self.assertEqual(root.childCount(), 0)
            finally:
                panel.set_workspace_editor(None)
                panel.close()
                editor.finished_write = True
                editor.close()
                parent.close()

    def test_series_actions_are_local_and_feed_the_original_review(self):
        from launchpad_desktop.packaging_draft import DraftFile
        from launchpad_desktop.ui_debian_editor import DebianEditor
        parent = QWidget()
        parent.authenticated = False
        parent.review_debian_editor = lambda editor: None
        parent.commit_debian_editor = lambda editor: None
        target = SimpleNamespace(github="owner/repo", branch="main",
                                 github_sha="a"*40, archive="ppa", series="noble")
        series = "debian/patches/series"
        files = tuple(DraftFile(path, text, text, "100644") for path, text in
                      ((series, "a.patch\nb.patch\n"),
                       ("debian/patches/a.patch", "Description: Fix build\n"),
                       ("debian/patches/b.patch", "b\n")))
        editor = DebianEditor(parent, SimpleNamespace(target=target, files=files, omitted=()), ())
        try:
            self.assertTrue(editor.quilt_button.isEnabled())
            self.assertFalse(editor.quilt_box.isWindow())
            editor.refresh_series()
            self.assertEqual(editor.patch_list.rowCount(), 2)
            self.assertEqual(editor.patch_list.columnCount(), 4)
            self.assertEqual(editor.patch_list.item(0, 2).text(), "Fix build")
            self.assertEqual(editor.workspace_split.count(), 3)
            self.assertEqual(editor.center_split.count(), 3)
            self.assertEqual(editor.code_split.count(), 2)
            self.assertFalse(editor.diff.isHidden())
            self.assertFalse(editor.build_details.isEnabled())
            editor.patch_list.setCurrentCell(1, 2)
            editor.modify_series("up")
            self.assertEqual(editor.changes(), ((series, "b.patch\na.patch\n"),))
            editor.update_local_preview()
            self.assertIn("--- a/debian/patches/series", editor.diff.toPlainText())
            self.assertIn("+b.patch", editor.diff.toPlainText())
            self.assertIsNone(editor.reviewed)
            self.assertFalse(editor.commit.isEnabled())
            editor.modify_series("toggle")
            self.assertIn("# launchpad-app-disabled: b.patch", editor.edits[series])
            self.assertEqual(editor.patch_list.item(0, 1).text(), "b.patch")
            self.assertEqual(editor.patch_list.item(0, 3).text(), "Deaktiviert")
            self.assertEqual(editor.selected_patch(), (0, "b.patch", False))
            self.assertTrue(editor.review.isEnabled())
            self.assertFalse(editor.commit.isEnabled())
            editor.set_context_valid(False)
            self.assertFalse(editor.review.isEnabled())
            self.assertTrue(editor.changes())
            editor.set_context_valid(True)
            self.assertTrue(editor.review.isEnabled())
            editor.busy(True)
            self.assertFalse(editor.quilt_button.isEnabled())
            self.assertFalse(editor.new_patch.isEnabled())
            editor.busy(False)
        finally:
            editor.finished_write = True
            editor.close()
            parent.close()
