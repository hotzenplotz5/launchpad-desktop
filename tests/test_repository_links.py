from threading import Event
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from launchpad_desktop.launchpad import Cancelled
from launchpad_desktop.repository_links import repository_recipes, account_recipe_matches, ppa_repository_links, _recipe_index

BASE = "https://api.launchpad.net/devel/"


class RepositoryLinksTests(TestCase):
    def setUp(self):
        self.cancel = Event()
        self.repo = NS(self_link=BASE+"repo", unique_name="~owner/project/+git/source",
                       code_import_link=BASE+"import", recipes=[])
        self.recipe = NS(name="different-name", owner_link=BASE+"~other", base_git_repository_link=self.repo.self_link,
                         daily_build_archive_link=BASE+"archive", build_daily=True,
                         deb_version_template="{git-commit}", self_link=BASE+"recipe")
        self.repo.recipes = [self.recipe]
        self.entry = NS(git_repository_link=self.repo.self_link, url="https://github.com/Owner/Source.git",
                        review_status="Reviewed", date_last_successful="2026-12-05")
        self.lp = NS(load=Mock(side_effect={self.repo.self_link:self.repo, self.repo.code_import_link:self.entry}.__getitem__),
                     git_repositories=NS(getByPath=Mock(return_value=self.repo)))
        p = patch("launchpad_desktop.repository_links.public_session", return_value=self.lp)
        self.session = p.start()
        self.addCleanup(p.stop)

    def test_ppa_links_keep_exact_archive_import_and_local_intent_separate(self):
        from launchpad_desktop.project_profiles import PackageExpectation
        self.recipe.owner_link = BASE + "~owner"
        self.recipe.daily_build_archive_link = BASE + "~owner/+archive/ubuntu/daily"
        duplicate = NS(**vars(self.recipe))
        duplicate.self_link = BASE + "duplicate"
        other = NS(**vars(self.recipe))
        other.daily_build_archive_link = BASE + "~other/+archive/ubuntu/daily"
        wrong_owner = NS(**vars(self.recipe))
        wrong_owner.owner_link = BASE + "~other"
        unresolved = NS(**vars(self.recipe))
        unresolved.self_link = BASE + "unresolved"
        unresolved.base_git_repository_link = ""
        self.lp.people = {"owner": NS(self_link=self.recipe.owner_link,
                                      recipes=[other, wrong_owner, self.recipe, duplicate, unresolved])}
        planned = (("Project", PackageExpectation("owner/planned", "package", "future", "owner/daily", "noble", "main")),
                   ("Other", PackageExpectation("owner/else", "package", "future", "other/daily", "noble", "main")))
        page = ppa_repository_links("owner", "daily", 0, self.cancel, planned)
        self.assertEqual([r.github_name for r in page.rows], ["Owner/Source", "Owner/Source", "", "owner/planned"])
        self.assertEqual(self.lp.load.call_count, 2)
        self.assertEqual(page.rows[-1].cells[2], "Lokal geplant")
        self.assertFalse(page.rows[-1].recipe_link)
        self.assertIn("keine Aussage über tatsächlich veröffentlichte Pakete", page.summary)
        self.entry.git_repository_link = BASE + "other"
        page = ppa_repository_links("owner", "daily", 0, self.cancel)
        self.assertFalse(any(row.github_name for row in page.rows))
        self.assertIn("ValueError", page.rows[0].cells[-1])

    def test_ppa_links_pagination_does_not_repeat_local_targets(self):
        from launchpad_desktop.project_profiles import PackageExpectation
        self.recipe.owner_link = BASE + "~owner"
        self.recipe.daily_build_archive_link = BASE + "~owner/+archive/ubuntu/daily"
        other = NS(**vars(self.recipe))
        other.daily_build_archive_link = BASE + "~other/+archive/ubuntu/daily"
        self.lp.people = {"owner": NS(self_link=self.recipe.owner_link, recipes=[other]*50+[self.recipe])}
        planned = (("P", PackageExpectation("owner/planned", "package", "future", "owner/daily", "noble")),)
        page = ppa_repository_links("owner", "daily", 0, self.cancel, planned)
        self.assertTrue(page.has_next)
        self.assertEqual(len(page.rows), 1)
        self.lp.load.assert_not_called()
        page = ppa_repository_links("owner", "daily", 50, self.cancel, planned)
        self.assertFalse(page.has_next)
        self.assertEqual([r.github_name for r in page.rows], ["Owner/Source"])

    def test_exact_import_and_direct_recipe_collection(self):
        page = repository_recipes((self.repo.self_link, "owner/source"), 0, self.cancel)
        self.assertIn("Import-URL stimmt überein", page.summary)
        self.assertEqual(page.rows[0].cells[2], "Basisrepository")
        self.assertEqual(page.rows[0].recipe_link, self.recipe.self_link)
        self.assertEqual(page.repository_link, self.repo.self_link)
        self.assertEqual(self.lp.load.call_count, 2)
        self.lp.git_repositories.getByPath.assert_not_called()

    def test_associated_recipe_target_preserves_distinct_owners(self):
        from dataclasses import replace
        from launchpad_desktop.repository_links import observed_recipe_target
        self.recipe.daily_build_archive_link = BASE + "~archive-owner/+archive/ubuntu/daily"
        page = repository_recipes((self.repo.self_link, "owner/source"), 0, self.cancel)
        row = page.rows[0]
        self.assertEqual(row.archive_link, self.recipe.daily_build_archive_link)
        self.assertEqual(observed_recipe_target(row), ("archive-owner", "daily", "other"))
        self.assertEqual(self.lp.load.call_count, 2)
        for link in ("", "https://example.test/other", BASE + "~other/+archive/ubuntu/daily?x=1", BASE + "~other/+archive/ubuntu/"):
            self.assertIsNone(observed_recipe_target(replace(row, archive_link=link)))
        self.assertIsNone(observed_recipe_target(replace(row, recipe_link="")))
        self.assertIsNone(observed_recipe_target(replace(row, cells=("local",))))

    def test_manual_path_different_names_and_other_base(self):
        self.recipe.base_git_repository_link = BASE+"other"
        page = repository_recipes(("lp:~owner/project/+git/source", "owner/different"), 0, self.cancel)
        self.lp.git_repositories.getByPath.assert_called_once_with(path="~owner/project/+git/source")
        self.assertIn("NICHT BESTÄTIGT", page.summary)
        self.assertEqual(page.rows[0].cells[2], "Assoziiert (nicht als Basis belegt)")

    def test_pagination_without_recipe_detail_calls(self):
        self.repo.recipes = [self.recipe] * 51
        page = repository_recipes((self.repo.self_link, ""), 0, self.cancel)
        self.assertEqual(len(page.rows), 50)
        self.assertTrue(page.has_next)
        page = repository_recipes((self.repo.self_link, ""), 50, self.cancel)
        self.assertEqual(len(page.rows), 1)
        self.assertFalse(page.has_next)
        self.assertEqual(self.lp.load.call_count, 4)

    def test_import_error_does_not_hide_recipes(self):
        self.lp.load.side_effect = [self.repo, HTTPError("https://example.test/", 403, "Forbidden", {}, None)]
        page = repository_recipes((self.repo.self_link, "owner/source"), 0, self.cancel)
        self.assertIn("HTTP 403", page.summary)
        self.assertIn("NICHT BESTÄTIGT", page.summary)
        self.assertEqual(len(page.rows), 1)

    def test_import_back_reference_and_empty_collection(self):
        self.entry.git_repository_link = BASE+"other"
        self.repo.recipes = []
        page = repository_recipes((self.repo.self_link, "owner/source"), 0, self.cancel)
        self.assertIn("NICHT BESTÄTIGT", page.summary)
        self.assertEqual(page.rows, ())
        self.assertFalse(page.has_next)

    def test_cancel_before_network(self):
        self.cancel.set()
        with self.assertRaises(Cancelled):
            repository_recipes((self.repo.self_link, ""), 0, self.cancel)
        self.session.assert_not_called()

    def test_auto_resolves_exact_import_and_reuses_read(self):
        self.lp.git_repositories.getByPath.side_effect = [self.repo, None]
        page = repository_recipes(("", "owner/source"), 0, self.cancel, "owner")
        self.assertIn("Automatische Zuordnung", page.summary)
        self.assertEqual(page.repository_link, self.repo.self_link)
        self.assertEqual(self.lp.load.call_count, 1)
        self.assertEqual(self.lp.git_repositories.getByPath.call_count, 2)

    def test_auto_rejects_name_match_without_url_match(self):
        self.entry.url = "https://github.com/other/source"
        self.lp.git_repositories.getByPath.side_effect = [self.repo, None]
        page = repository_recipes(("", "owner/source"), 0, self.cancel, "owner")
        self.assertEqual(page.rows, ())
        self.assertFalse(page.repository_link)
        self.assertIn("manuell", page.summary)

    def test_auto_ambiguous_and_network_error_require_manual_selection(self):
        other = NS(self_link=BASE+"other", code_import_link=BASE+"other-import")
        second = NS(git_repository_link=other.self_link, url=self.entry.url)
        self.lp.git_repositories.getByPath.side_effect = [self.repo, other]
        self.lp.load.side_effect = [self.entry, second]
        page = repository_recipes(("", "owner/source"), 0, self.cancel, "owner")
        self.assertIn("Mehrere", page.summary)
        self.assertFalse(page.repository_link)
        self.lp.git_repositories.getByPath.side_effect = [self.repo, HTTPError("https://example.test", 503, "Unavailable", {}, None)]
        self.lp.load.side_effect = [self.entry]
        page = repository_recipes(("", "owner/source"), 0, self.cancel, "owner")
        self.assertIn("HTTP 503", page.summary)
        self.assertFalse(page.repository_link)

    def test_account_inventory_resolves_different_recipe_and_repo_names(self):
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        self.recipe.owner_link = BASE + "~owner"
        duplicate = NS(**vars(self.recipe))
        duplicate.self_link = BASE + "recipe2"
        duplicate.name = "source-noble-packaging"
        self.lp.people = {"owner": NS(self_link=self.recipe.owner_link, recipes=[self.recipe, duplicate])}
        rows, complete, note = account_recipe_matches("owner", "owner/source", self.cancel)
        self.assertTrue(complete)
        self.assertEqual([r.cells[0] for r in rows], ["different-name", "source-noble-packaging"])
        self.assertEqual({r.repository_link for r in rows}, {self.repo.self_link})
        self.assertEqual(self.lp.load.call_count, 2)
        self.assertEqual(account_recipe_matches("owner", "owner/source", self.cancel)[0], rows)
        self.assertEqual(self.lp.load.call_count, 2)

    def test_account_inventory_does_not_confirm_wrong_import_or_owner(self):
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        self.recipe.owner_link = BASE + "~owner"
        self.lp.people = {"owner": NS(self_link=self.recipe.owner_link, recipes=[self.recipe])}
        self.entry.url = "https://github.com/elsewhere/source"
        rows, complete, _ = account_recipe_matches("owner", "owner/source", self.cancel)
        self.assertTrue(complete)
        self.assertEqual(rows, ())
        _recipe_index.clear()
        self.entry.url = "https://github.com/owner/source"
        self.entry.git_repository_link = BASE + "other"
        rows, complete, note = account_recipe_matches("owner", "owner/source", self.cancel)
        self.assertFalse(complete)
        self.assertEqual(rows, ())
        self.assertIn("Teilprüfung", note)

    def test_account_inventory_continues_across_recipe_pages(self):
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        self.recipe.owner_link = BASE + "~owner"
        fillers = [NS(owner_link=self.recipe.owner_link, self_link=BASE+str(i),
                      base_git_repository_link=None) for i in range(50)]
        self.lp.people = {"owner": NS(self_link=self.recipe.owner_link, recipes=fillers+[self.recipe])}
        rows, complete, _ = account_recipe_matches("owner", "owner/source", self.cancel)
        self.assertTrue(complete)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].recipe_link, self.recipe.self_link)

    def test_named_base_avoids_fetching_unrelated_imports(self):
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        self.repo.self_link = BASE + "~owner/project/+git/source"
        self.entry.git_repository_link = self.repo.self_link
        self.recipe.owner_link = BASE + "~owner"
        self.recipe.base_git_repository_link = self.repo.self_link
        other = NS(**vars(self.recipe))
        other.name, other.self_link, other.base_git_repository_link = "other", BASE+"recipe-other", BASE+"unrelated"
        self.lp.people = {"owner": NS(self_link=self.recipe.owner_link, recipes=[other, self.recipe])}
        self.lp.load.side_effect = {self.repo.self_link:self.repo, self.repo.code_import_link:self.entry}.__getitem__
        rows, complete, _ = account_recipe_matches("owner", "owner/source", self.cancel)
        self.assertTrue(complete)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].repository_link, self.repo.self_link)
        self.assertEqual(self.lp.load.call_count, 2)
        self.assertEqual(account_recipe_matches("owner", "owner/source", self.cancel)[0], rows)
        self.assertEqual(self.lp.load.call_count, 2)


    def test_batch_reuses_complete_inventory_without_reusing_import_verification(self):
        from launchpad_desktop.repository_links import recipe_inventory_scope
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        self.recipe.owner_link = BASE + "~owner"
        self.recipe.name = "source-daily"
        other = NS(**{**vars(self.recipe), "name": "other-daily", "self_link": BASE+"recipe-other",
                      "base_git_repository_link": BASE+"other"})
        other_repo = NS(self_link=other.base_git_repository_link, code_import_link=BASE+"other-import")
        other_entry = NS(git_repository_link=other_repo.self_link, url="https://github.com/owner/other")
        # A real list subclass counts page requests without faking slicing.
        class CountedList(list):
            reads = 0
            def __getitem__(self, item):
                self.reads += 1
                return super().__getitem__(item)
        inventory = CountedList([self.recipe, other])
        self.lp.people = {"owner": NS(self_link=self.recipe.owner_link, recipes=inventory)}
        self.lp.load.side_effect = {self.repo.self_link: self.repo, self.repo.code_import_link: self.entry,
                                    other_repo.self_link: other_repo, other_repo.code_import_link: other_entry}.__getitem__
        state = {}
        with recipe_inventory_scope(state):
            self.assertTrue(account_recipe_matches("owner", "owner/source", self.cancel)[1])
        with recipe_inventory_scope(state):
            rows, complete, _ = account_recipe_matches("owner", "owner/other", self.cancel)
            self.assertTrue(complete)
            self.assertEqual(rows[0].recipe_link, other.self_link)
        self.assertEqual(inventory.reads, 1)
        self.assertEqual(self.lp.load.call_count, 4)
        _recipe_index.clear()
        with recipe_inventory_scope({}):
            account_recipe_matches("owner", "owner/source", self.cancel)
        self.assertEqual(inventory.reads, 2)

    def test_partial_inventory_is_not_reused(self):
        from launchpad_desktop.repository_links import recipe_inventory_scope
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        self.recipe.owner_link = BASE + "~owner"
        self.lp.people = {"owner": NS(self_link=self.recipe.owner_link, recipes=[self.recipe, self.recipe])}
        state = {}
        with recipe_inventory_scope(state), patch("launchpad_desktop.repository_links._RECIPE_INDEX_LIMIT", 1), patch("launchpad_desktop.repository_links.PAGE_SIZE", 1):
            self.assertFalse(account_recipe_matches("owner", "owner/source", self.cancel)[1])
        self.assertEqual(state, {})
        with recipe_inventory_scope(state):
            self.assertTrue(account_recipe_matches("owner", "owner/source", self.cancel)[1])
        self.assertIn("owner", state)


    def test_setup_invalidates_only_affected_account(self):
        from launchpad_desktop.repository_links import invalidate_recipe_matches
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        _recipe_index.update({"owner": (0, {}), ("owner", "owner/source"): (0, {}),
                              ("other", "other/source"): (0, {}), "other": (0, {})})
        invalidate_recipe_matches("Owner")
        self.assertEqual(set(_recipe_index), {"other", ("other", "other/source")})


    def test_slow_fallback_stops_without_claiming_no_mapping(self):
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        recipes = [NS(**{**vars(self.recipe), "name": "other-" + str(i),
                        "owner_link": BASE + "~owner",
                        "self_link": BASE + "recipe-" + str(i),
                        "base_git_repository_link": BASE + "base-" + str(i)})
                   for i in range(10)]
        self.lp.people = {"owner": NS(self_link=BASE + "~owner", recipes=recipes)}
        self.lp.load.side_effect = lambda link: NS(self_link=link, code_import_link="")
        with patch("launchpad_desktop.repository_links._RECIPE_LOOKUP_BASE_LIMIT", 3):
            rows, complete, note = account_recipe_matches("owner", "owner/source", self.cancel)
        self.assertEqual(rows, ())
        self.assertFalse(complete)
        self.assertIn("Teilprüfung", note)
        self.assertEqual(self.lp.load.call_count, 3)
        self.assertEqual(_recipe_index, {})

    def test_elapsed_limit_stops_before_reading_recipe_page(self):
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        self.lp.people = {"owner": NS(self_link=BASE + "~owner", recipes=Mock())}
        with patch("launchpad_desktop.repository_links.monotonic", side_effect=[0, 13]):
            rows, complete, note = account_recipe_matches("owner", "owner/source", self.cancel)
        self.assertEqual(rows, ())
        self.assertFalse(complete)
        self.assertIn("Teilprüfung", note)
        self.lp.load.assert_not_called()
        self.assertEqual(_recipe_index, {})


    def test_project_inventory_preserves_partial_matches_and_prioritizes_selected_sources(self):
        from launchpad_desktop.repository_links import project_recipe_inventory
        _recipe_index.clear()
        self.addCleanup(_recipe_index.clear)
        self.recipe.owner_link = BASE + "~owner"
        self.recipe.name = "source-daily"
        other = NS(**{**vars(self.recipe), "name": "unrelated", "self_link": BASE+"other-recipe",
                      "base_git_repository_link": BASE+"unrelated"})
        self.lp.people = {"owner": NS(self_link=self.recipe.owner_link, recipes=[other, self.recipe])}
        with patch("launchpad_desktop.repository_links._RECIPE_LOOKUP_BASE_LIMIT", 1):
            index, complete, note = project_recipe_inventory("owner", ("owner/absent", "owner/source"), self.cancel)
        self.assertFalse(complete)
        self.assertIn("Teilprüfung", note)
        self.assertEqual(index["owner/source"][0].recipe_link, self.recipe.self_link)
        self.assertEqual(self.lp.load.call_count, 2)
        self.assertEqual(_recipe_index, {})
