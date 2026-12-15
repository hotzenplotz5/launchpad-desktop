from types import SimpleNamespace
from unittest import TestCase

from launchpad_desktop.table_state import column_key, detail_identity, restored_index, valid_widths


def row(**fields):
    return SimpleNamespace(action_id=0, action_attempt=0, **fields)


class TableStateTests(TestCase):
    def test_exact_identity_survives_reorder(self):
        a = detail_identity("builds", row(build_link="build/1"))
        b = detail_identity("builds", row(build_link="build/2"))
        self.assertEqual(restored_index([a, b], 0, [b, a]), 1)

    def test_missing_duplicate_or_unknown_never_selects_another(self):
        self.assertIsNone(restored_index(["a", "b"], 0, ["b"]))
        self.assertIsNone(restored_index(["a", "a"], 0, ["a"]))
        self.assertIsNone(restored_index(["a"], 0, ["a", "a"]))
        self.assertIsNone(restored_index([None], 0, [None]))
        self.assertIsNone(restored_index(["a"], -1, ["a"]))
        self.assertIsNone(detail_identity("binaries", row(cells=("same",))))

    def test_binary_publications_have_independent_identity_even_for_same_build(self):
        for mode in ("binaries", "profile_ppa_binaries", "source_chain_binaries"):
            with self.subTest(mode=mode):
                a = detail_identity(mode, row(build_link="build/1", publication_link="pub/1"))
                b = detail_identity(mode, row(build_link="build/1", publication_link="pub/2"))
                self.assertEqual(restored_index([a, b], 0, [b, a]), 1)
                self.assertIsNone(detail_identity(mode, row(build_link="build/1")))

    def test_actions_attempt_change_does_not_restore(self):
        a = detail_identity("github_runs", SimpleNamespace(action_id=8, action_attempt=1))
        b = detail_identity("github_runs", SimpleNamespace(action_id=8, action_attempt=2))
        self.assertIsNone(restored_index([a], 0, [b]))

    def test_repository_identity_case_and_link(self):
        self.assertEqual(detail_identity("github_repositories", row(github_name="Owner/Repo")),
                         detail_identity("github_repositories", row(github_name="owner/repo")))
        self.assertNotEqual(detail_identity("git_repositories", row(repository_link="LP/Repo")),
                            detail_identity("git_repositories", row(repository_link="lp/repo")))

    def test_column_preference_is_per_schema_and_mode(self):
        key = column_key("builds", ("Paket", "Status"))
        self.assertEqual(key, column_key("builds", ["Paket", "Status"]))
        self.assertNotEqual(key, column_key("recipes", ("Paket", "Status")))
        self.assertNotEqual(key, column_key("builds", ("Status", "Paket")))

    def test_width_validation(self):
        self.assertEqual(valid_widths(["100", 400], 2), [100, 400])
        for value in (None, "100,400", [100], [True, 400], [0, 400], [100, 2001], [100.5, 400], ["bad", 400]):
            with self.subTest(value=value):
                self.assertIsNone(valid_widths(value, 2))
