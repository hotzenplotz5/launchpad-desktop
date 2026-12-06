from types import SimpleNamespace
from unittest import TestCase

from launchpad_desktop.build_notices import BuildNotice, BuildNoticeTracker


def row(link, state, kind="binary"):
    return SimpleNamespace(build_link=link, build_kind=kind,
                           cells=("",) * (4 if kind == "binary" else 3) + (state,))


class BuildNoticeTests(TestCase):
    def setUp(self):
        self.tracker = BuildNoticeTracker()
        self.context = ("owner", "dashboard", "ppa", 0)

    def observe(self, *rows):
        return self.tracker.observe(self.context, rows)

    def test_initial_history_and_repeated_refresh_are_silent(self):
        rows = (row("1", "Failed to build"), row("2", "Successfully built"))
        self.assertEqual(self.observe(*rows), BuildNotice())
        self.assertEqual(self.observe(*rows), BuildNotice())

    def test_success_and_failure_batched_once(self):
        self.observe(row("1", "Currently building"), row("2", "Needs building", "recipe"))
        rows = (row("2", "Failed to upload", "recipe"), row("1", "Successfully built"))
        self.assertEqual(self.observe(*rows), BuildNotice(1, 1))
        self.assertEqual(self.observe(*rows), BuildNotice())

    def test_new_and_disappearing_rows_do_not_notify(self):
        self.observe(row("1", "Currently building"))
        self.assertEqual(self.observe(row("2", "Failed to build")), BuildNotice())
        self.assertEqual(self.observe(row("1", "Successfully built")), BuildNotice())

    def test_page_account_and_reset_baseline(self):
        for context in (("owner", "dashboard", "ppa", 50), ("other", "dashboard", "ppa", 0)):
            self.observe(row("1", "Needs building"))
            self.assertEqual(self.tracker.observe(context, [row("1", "Successfully built")]), BuildNotice())
        self.observe(row("1", "Needs building"))
        self.tracker.reset()
        self.assertEqual(self.observe(row("1", "Failed to build")), BuildNotice())

    def test_duplicate_or_invalid_refs_do_not_notify(self):
        self.observe(row("1", "Needs building"), row("1", "Currently building"), row("", "Needs building"))
        self.assertEqual(self.observe(row("1", "Failed to build"), row("", "Successfully built")), BuildNotice())

    def test_dependency_wait_and_cancel_are_not_completion(self):
        self.observe(row("1", "Currently building"), row("2", "Currently building"))
        self.assertEqual(self.observe(row("1", "Dependency wait"), row("2", "Cancelled build")), BuildNotice())
        self.assertEqual(self.observe(row("1", "Chroot problem")), BuildNotice(0, 1))
