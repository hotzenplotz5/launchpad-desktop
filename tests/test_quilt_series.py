"""Lossless Quilt series editing regressions."""
from unittest import TestCase
from launchpad_desktop.quilt_series import series_rows, change_series, append_patch


class QuiltSeriesTests(TestCase):
    def test_move_preserves_comments_options_and_eof(self):
        original = "# header\na.patch -p1 # note\n# separator\nb.patch"
        moved, selected = change_series(original, 1, "down")
        self.assertEqual(selected, 3)
        self.assertEqual(moved, "# header\nb.patch\n# separator\na.patch -p1 # note")
        self.assertEqual(change_series(moved, selected, "up"), (original, 1))

    def test_toggle_only_explicit_marker(self):
        original = "# unrelated.patch\n  a.patch -p1 # reason\n"
        disabled, selected = change_series(original, 1, "toggle")
        self.assertEqual(series_rows(disabled), ((1, "a.patch", False),))
        self.assertEqual(change_series(disabled, selected, "toggle"), (original, 1))

    def test_append_existing_and_duplicate(self):
        self.assertEqual(append_patch("a.patch", "b.diff"), "a.patch\nb.diff\n")
        for name in ("a.patch", "../evil", "ubuntu.series", "series", ".hidden"):
            with self.assertRaises(ValueError):
                append_patch("a.patch\n", name)

    def test_boundaries_and_comments(self):
        text = "# header\na.patch\n# trailing\n"
        self.assertEqual(change_series(text, 1, "up"), (text, 1))
        self.assertEqual(change_series(text, 1, "down"), (text, 1))
        self.assertEqual(series_rows("# a.patch\n# comment\n"), ())
