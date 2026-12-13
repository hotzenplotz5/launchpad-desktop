"""Exact Quilt replay evidence is advisory and uses the pinned tree."""
from threading import Event
from unittest import TestCase
from unittest.mock import Mock
from launchpad_desktop.packaging_draft import DraftFile
from launchpad_desktop.quilt_review import review_quilt
from launchpad_desktop.launchpad import Cancelled


class QuiltReviewTests(TestCase):
    def setUp(self):
        self.pinned = Mock(root="a"*40)
        self.table = {
            "a"*40: {"debian": {"type": "tree", "mode": "040000", "sha": "b"*40}},
            "b"*40: {"patches": {"type": "tree", "mode": "040000", "sha": "c"*40}},
            "c"*40: {"series": {"type": "blob", "mode": "100644"},
                      "fix.patch": {"type": "blob", "mode": "100644"}},
        }
        self.pinned._tree.side_effect = self.table.__getitem__
        self.patch = "--- a/foo\n+++ b/foo\n@@ -1 +1 @@\n-old\n+new\n"
        self.files = {"debian/patches/series": ("fix.patch\n", "100644"),
                      "debian/patches/fix.patch": (self.patch, "100644"),
                      "foo": ("old\n", "100644")}
        self.pinned.read.side_effect = lambda path, **kwargs: self.files.get(path, (None, None))
        self.edits = {"debian/patches/series": DraftFile("debian/patches/series",
                      "# old\n", "fix.patch\n", "100644")}

    def test_exact_context_and_conflict(self):
        self.assertIn("1 aktive Patches exakt anwendbar", review_quilt(self.pinned, self.edits, Event())[0])
        self.files["foo"] = ("different\n", "100644")
        self.assertIn("Exact hunk context differs", review_quilt(self.pinned, self.edits, Event())[0])

    def test_missing_patch_is_not_success(self):
        self.files.pop("debian/patches/fix.patch")
        self.assertIn("nicht bestätigt", review_quilt(self.pinned, self.edits, Event())[0])

    def test_unrelated_edit_and_cancel(self):
        self.assertEqual(review_quilt(self.pinned, {"debian/control": None}, Event()), ())
        cancel = Event()
        cancel.set()
        with self.assertRaises(Cancelled):
            review_quilt(self.pinned, self.edits, cancel)
