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
