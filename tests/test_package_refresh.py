from dataclasses import replace
from types import SimpleNamespace
from threading import Event
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from launchpad_desktop.package_refresh import (RefreshTarget, RefreshRow, advance_refresh, recipe_branch, _state, comparison_from_page, refresh_page)
from launchpad_desktop.launchpad import DetailPage, DetailRow
from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed
from launchpad_desktop.cache import Cache


class PackageRefreshTests(unittest.TestCase):
    def test_branch_from_recipe_not_repository_default(self):
        repo = SimpleNamespace(unique_name="~owner/project/+git/project", default_branch="refs/heads/main")
        base = "lp:" + repo.unique_name
        self.assertEqual(recipe_branch(base + " stable", repo), "stable")
        self.assertEqual(recipe_branch(base, repo), "main")
        self.assertEqual(recipe_branch(base + " " + "a"*40, repo), "")
        self.assertEqual(recipe_branch(base + "\nnest packaging lp:other debian", repo), "")
        self.assertEqual(recipe_branch("lp:other main", repo), "")

    def test_states_do_not_claim_publication(self):
        self.assertEqual(_state("a", "a", "", False, False, False), "import_current")
        self.assertEqual(_state("a", "b", "ahead", False, False, False), "import_available")
        self.assertEqual(_state("a", "b", "diverged", True, False, False), "diverged")
        self.assertEqual(_state("a", "a", "", True, False, False), "build_available")
        self.assertEqual(_state("a", "a", "", True, True, False), "building")
        self.assertEqual(_state("", "", "", True, False, False), "unknown")

    def target(self, state):
        return RefreshTarget("owner/project", "repo", "recipe", "project", "text",
                             "import", "stable", "a", "a",
                             "https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily",
                             "https://api.launchpad.net/devel/ubuntu/noble", state)

    def test_existing_build_not_requested_twice(self):
        t = self.target("building")
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)), patch("launchpad_desktop.package_refresh.request_recipe_build") as build:
            self.assertIn("bereits", advance_refresh("owner", t, Event()))
            build.assert_not_called()

    def test_stale_recipe_uses_explicit_target(self):
        t = self.target("build_available")
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)), patch("launchpad_desktop.package_refresh.request_recipe_build", return_value=("build", "Needs building")) as build:
            cancel = Event()
            self.assertIn("Veröffentlichung noch nicht bestätigt", advance_refresh("owner", t, cancel))
            build.assert_called_once_with("owner", ("recipe", "daily", "noble"), cancel)

    def test_source_change_never_builds(self):
        t = self.target("build_available")
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(replace(t, github_sha="b"),)), patch("launchpad_desktop.package_refresh.request_recipe_build") as build:
            with self.assertRaises(RecipeChanged):
                advance_refresh("owner", t, Event())
            build.assert_not_called()

    def test_inline_review_only_offers_verified_targets(self):
        t = self.target("build_available")
        a = RefreshRow(("recipe",), github_name=t.github, reviewed=t)
        page = DetailPage("repo", ("Recipe",), (a,), 0, False)
        compared = comparison_from_page(t.github, page)
        self.assertEqual(compared.state, "available")
        self.assertEqual(compared.single, a)
        current = replace(a, reviewed=replace(t, state="import_current"))
        self.assertEqual(comparison_from_page(t.github, replace(page, rows=(current,))).state, "import_current")
        self.assertIsNone(comparison_from_page(t.github, replace(page, rows=(a, a))).single)
        self.assertEqual(comparison_from_page(t.github, replace(page, rows=())).state, "unmapped")

    def test_missing_standard_path_resolves_different_recipe_name(self):
        t = self.target("build_available")
        hint = DetailRow(("different-name",), recipe_link=t.recipe, repository_link=t.repository)
        missing = DetailPage("repo", (), (), 0, False)
        with patch("launchpad_desktop.package_refresh.repository_recipes", return_value=missing), patch("launchpad_desktop.package_refresh.account_recipe_matches", return_value=((hint,), True, "inventory")), patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)) as review:
            cancel = Event()
            page = refresh_page("owner", ("", t.github), cancel)
            review.assert_called_once_with("owner", t.github, t.repository, t.recipe, cancel)
            self.assertEqual(comparison_from_page(t.github, page).state, "available")

    def test_multiple_candidates_are_explicit_and_partial_is_not_unmapped(self):
        t = self.target("build_available")
        hints = (DetailRow(("first",), recipe_link="r1", repository_link="base1"),
                 DetailRow(("second",), recipe_link="r2", repository_link="base2"))
        missing = DetailPage("repo", (), (), 0, False)
        with patch("launchpad_desktop.package_refresh.repository_recipes", return_value=missing), patch("launchpad_desktop.package_refresh.account_recipe_matches", return_value=(hints, True, "inventory")) as scan, patch("launchpad_desktop.package_refresh.review_recipe") as review:
            page = refresh_page("owner", ("", t.github), Event())
            self.assertEqual(page.rows, hints)
            self.assertEqual(page.repository_link, "")
            self.assertEqual(comparison_from_page(t.github, page).state, "choose")
            review.assert_not_called()
            scan.return_value = ((), False, "Kontorezepte geprüft. Teilprüfung: HTTP 503.")
            page = refresh_page("owner", ("", t.github), Event())
            self.assertEqual(comparison_from_page(t.github, page).state, "unknown")

    def test_confirmed_mapping_without_configured_target_is_not_unmapped(self):
        page = DetailPage("repo", (), (), 0, False, repository_link="base")
        self.assertEqual(comparison_from_page("owner/source", page).state, "unknown")

    def test_recipe_accepts_verified_launchpad_shortcut(self):
        repo = SimpleNamespace(unique_name="~owner/project/+git/source",
                               git_identity="lp:project",
                               git_https_url="https://git.launchpad.net/project",
                               default_branch="refs/heads/main")
        self.assertEqual(recipe_branch("lp:project stable", repo), "stable")
        self.assertEqual(recipe_branch("https://git.launchpad.net/project", repo), "main")
        self.assertEqual(recipe_branch("lp:unrelated stable", repo), "")

    def test_import_receipt_survives_restart_and_is_scoped(self):
        t = replace(self.target("import_available"), imported_sha="b")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite3"
            Cache(path).save_refresh_import("owner", t, "accepted")
            reopened = Cache(path)
            self.assertEqual(reopened.load_refresh_import("owner", t)["outcome"], "accepted")
            self.assertIsNone(reopened.load_refresh_import("other", t))
            self.assertIsNone(reopened.load_refresh_import("owner", replace(t, github_sha="new")))
            self.assertIsNone(reopened.load_refresh_import("owner", replace(t, branch="other")))
            self.assertEqual(reopened.load_refresh_import("owner", replace(t, series="other"))["outcome"], "accepted")
            reopened.save_refresh_import("owner", t, "rejected")
            self.assertIsNone(reopened.load_refresh_import("owner", t))

    def test_reopen_pending_import_observes_without_resending_then_builds(self):
        t = replace(self.target("import_available"), imported_sha="b")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite3"
            Cache(path).save_refresh_import("owner", t, "accepted")
            cache = Cache(path)
            with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)) as review, patch("launchpad_desktop.package_refresh.request_import") as request, patch("launchpad_desktop.package_refresh.request_recipe_build", return_value=("build", "Needs building")) as build:
                page = refresh_page("owner", (t.repository, t.github), Event(), t.recipe, cache=cache)
                compared = comparison_from_page(t.github, page)
                self.assertEqual(compared.state, "import_waiting")
                self.assertIsNone(compared.single)
                self.assertIn("accepted", page.summary)
                self.assertIn("bereits angefordert", advance_refresh("owner", t, Event(), cache=cache))
                request.assert_not_called()
                build.assert_not_called()
                imported = replace(t, imported_sha=t.github_sha, state="build_available")
                review.return_value = (imported,)
                page = refresh_page("owner", (t.repository, t.github), Event(), t.recipe, cache=cache)
                self.assertEqual(comparison_from_page(t.github, page).state, "available")
                self.assertIsNone(cache.load_refresh_import("owner", t))
                self.assertIn("Build angefordert", advance_refresh("owner", page.rows[0].reviewed, Event(), cache=cache))
                request.assert_not_called()
                build.assert_called_once()

    def test_uncertain_import_post_is_not_resent_after_restart(self):
        t = replace(self.target("import_available"), imported_sha="b")
        details = SimpleNamespace(link=t.import_link, source_url="https://github.com/" + t.github)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite3"
            with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)), patch("launchpad_desktop.package_refresh.read_import", return_value=details), patch("launchpad_desktop.package_refresh.request_import", side_effect=WriteUnconfirmed()) as request, patch("launchpad_desktop.package_refresh.request_recipe_build") as build:
                with self.assertRaises(WriteUnconfirmed):
                    advance_refresh("owner", t, Event(), cache=Cache(path))
                self.assertEqual(Cache(path).load_refresh_import("owner", t)["outcome"], "unconfirmed")
                self.assertIn("unbestätigt", advance_refresh("owner", t, Event(), cache=Cache(path)))
                request.assert_called_once()
                build.assert_not_called()

    def test_known_rejection_does_not_leave_waiting_receipt(self):
        t = replace(self.target("import_available"), imported_sha="b")
        details = SimpleNamespace(link=t.import_link, source_url="https://github.com/" + t.github)
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory) / "cache.sqlite3")
            with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)), patch("launchpad_desktop.package_refresh.read_import", return_value=details), patch("launchpad_desktop.package_refresh.request_import", return_value=SimpleNamespace(outcome="forbidden")):
                self.assertIn("forbidden", advance_refresh("owner", t, Event(), cache=cache))
                self.assertIsNone(cache.load_refresh_import("owner", t))

    def test_optional_cache_failure_does_not_hide_remote_status(self):
        t = self.target("build_available")
        cache = SimpleNamespace(load_refresh_import=lambda *_: (_ for _ in ()).throw(OSError("disk")))
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)):
            page = refresh_page("owner", (t.repository, t.github), Event(), t.recipe, cache=cache)
        self.assertEqual(comparison_from_page(t.github, page).state, "available")
        self.assertIn("Lokaler Importbeleg nicht lesbar", page.summary)
