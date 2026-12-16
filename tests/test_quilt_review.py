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


    def test_split_tree_reads_retained_patch_from_packaging_and_source_from_base(self):
        source = Mock(root="d"*40)
        source._tree.return_value = {}
        source.read.side_effect = lambda path, **kwargs: self.files.get(path, (None, None)) if path == "foo" else (None, None)
        result = review_quilt(source, self.edits, Event(), packaging=self.pinned)
        self.assertIn("1 aktive Patches exakt anwendbar", result[0])
        source.read.assert_called_once_with("foo", extra_read_paths=("foo",))
        self.pinned.read.assert_called_once_with("debian/patches/fix.patch")
        self.files["foo"] = ("different\n", "100644")
        result = review_quilt(source, self.edits, Event(), packaging=self.pinned)
        self.assertIn("Exact hunk context differs", result[0])

    def test_full_review_checks_retained_series_even_without_patch_edits(self):
        source = Mock(root="d"*40)
        source._tree.return_value = {}
        source.read.side_effect = lambda path, **kwargs: self.files.get(path, (None, None))
        result = review_quilt(source, {}, Event(), packaging=self.pinned, full=True)
        self.assertIn("1 aktive Patches exakt anwendbar", result[0])
        source._tree.return_value = {"debian": {"type": "tree", "mode": "040000"}}
        self.assertIn("überlappen", review_quilt(source, {}, Event(), packaging=self.pinned, full=True)[0])

    def test_projected_new_series_in_existing_patch_directory(self):
        edit = DraftFile("debian/patches/vendor.series", None, "fix.patch\n", "100644")
        evidence = review_quilt(self.pinned, {edit.path: edit}, Event())
        self.assertEqual(len(evidence), 2)
        self.assertTrue(any(line.startswith("vendor.series: 1 aktive Patches") for line in evidence))
