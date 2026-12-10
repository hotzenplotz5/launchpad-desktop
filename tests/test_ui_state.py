from unittest import TestCase

from launchpad_desktop.ui_state import splitter_sizes, status_category


class UIStateTests(TestCase):
    def test_build_states_not_inferred_from_other_columns(self):
        self.assertEqual(status_category("builds", "Build-Status", "Failed to build"), "error")
        self.assertEqual(status_category("recipe_builds", "Build-Status", "Dependency wait"), "warning")
        self.assertEqual(status_category("dashboard", "Build-Status", "Currently building"), "running")
        self.assertEqual(status_category("profile_ppa", "Build-Status", "Failed to build"), "error")
        self.assertIsNone(status_category("builds", "Paket / Build", "Successfully built"))
        self.assertIsNone(status_category("builds", "Build-Status", "new server status"))

    def test_publishing_and_copy_completion_distinct(self):
        self.assertEqual(status_category("sources", "Status", "Published"), "success")
        self.assertEqual(status_category("source_chain_binaries", "Publikationsstatus", "Superseded"), "neutral")
        self.assertEqual(status_category("copies", "Status", "source_published"), "warning")
        self.assertEqual(status_category("copies", "Status", "published"), "success")
        self.assertIsNone(status_category("recipes", "Rezept", "Published"))

    def test_actions_completion_is_not_success(self):
        self.assertEqual(status_category("github_private_runs", "Status", "completed"), "neutral")
        self.assertEqual(status_category("github_runs", "Ergebnis", "success"), "success")
        self.assertEqual(status_category("github_jobs", "Ergebnis", "failure"), "error")
        self.assertIsNone(status_category("github_workflows", "Status", "active"))

    def test_layout_roundtrip(self):
        self.assertEqual(splitter_sizes(["200", "950"], (190, 900)), [200, 950])
        self.assertEqual(splitter_sizes((260, 800), (190, 900)), [260, 800])

    def test_layout_rejects_hidden_or_corrupt_sizes(self):
        for value in (None, "200,950", [0, 900], [-2, 1], [True, 2], [1.5, 2], ["bad", "2"], [1], [100001, 2]):
            with self.subTest(value=value):
                self.assertEqual(splitter_sizes(value, (190, 900)), [190, 900])
