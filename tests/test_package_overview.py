import unittest
from launchpad_desktop.launchpad import DetailPage, DetailRow
from launchpad_desktop.package_overview import overview_entries, overview_counts


class PackageOverviewTests(unittest.TestCase):
    def test_preview_counts_only_proven_nonstale_observations(self):
        rows = tuple(DetailRow((name,), github_name=name) for name in ("own/a", "own/b", "own/c", "own/d", "own/e"))
        page = DetailPage("Test", ("Repository",), rows, 0, True,
                          package_statuses=(("own/a", "package_current", "time", False),
                                            ("own/b", "available", "time", True),
                                            ("own/c", "import_current", "time", False),
                                            ("own/d", "failed", "time", False)))
        entries = overview_entries(page, "github")
        self.assertEqual(len(entries), 4)
        self.assertEqual(overview_counts(entries), dict(total=4, package_current=1,
                         available=0, building=0, failed=1, unknown=2))

    def test_recipe_identity_and_target_are_not_inferred_from_name(self):
        page = DetailPage("Test", ("Recipe", "PPA"), (DetailRow(("plugin", "stable"), recipe_link="recipe-id"),), 0, False)
        entry = overview_entries(page, "recipes")[0]
        self.assertEqual((entry["key"], entry["ppa"], entry["state"]), ("recipe-id", "stable", "unchecked"))


    def test_private_marker_does_not_infer_package_status(self):
        row = DetailRow(("own/private", "", "main", "Eigenständig", "Privat"), github_name="own/private")
        entry = overview_entries(DetailPage("Test", (), (row,), 0, False), "github")[0]
        self.assertTrue(entry["private"])
        self.assertEqual(entry["state"], "unchecked")
