import unittest
from launchpad_desktop.launchpad import DetailPage, DetailRow
from launchpad_desktop.package_overview import (overview_entries, overview_counts, overview_page_counts,
                                                read_recipe_inventory, merge_recipe_preview)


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

    def test_stale_tasks_keep_problems_and_running_builds_discoverable(self):
        from launchpad_desktop.package_overview import package_task_categories
        self.assertEqual(package_task_categories("available", True), ("unknown",))
        self.assertEqual(package_task_categories("package_current", True), ("unknown",))
        self.assertEqual(package_task_categories("failed", True), ("unknown", "failed"))
        self.assertEqual(package_task_categories("building", True), ("unknown", "building"))
        self.assertEqual(package_task_categories("building", True, True), ("unknown", "building", "failed"))
        self.assertEqual(package_task_categories("failed", False, True), ("failed",))
        self.assertEqual(package_task_categories("available", False, True), ("available", "failed"))
        self.assertIn("setup", package_task_categories("setup"))
        rows = [dict(category=category, stale=True, uploadRejected=(category == "building"))
                for category in ("available", "package_current", "failed", "building")]
        self.assertEqual(overview_counts(rows), dict(total=4, package_current=0,
                         available=0, building=1, failed=2, unknown=4))

    def test_desktop_failed_refresh_preserves_counts_beyond_preview(self):
        from launchpad_desktop.package_overview import stale_overview_group
        group = dict(owner="alice", entries=[dict(key="a", state="available", stale=False,
                     uploadRejected=True)], counts=dict(total=25, available=5, package_current=4,
                     building=3, failed=7, unknown=13, partial=True))
        result = stale_overview_group(group, "HTTP 504")
        self.assertEqual(result["counts"], dict(total=25, available=0, package_current=0,
                         building=3, failed=7, unknown=25, partial=True))
        self.assertTrue(result["entries"][0]["stale"])
        self.assertTrue(result["entries"][0]["uploadRejected"])
        self.assertFalse(group["entries"][0]["stale"])

    def test_recipe_identity_and_target_are_not_inferred_from_name(self):
        page = DetailPage("Test", ("Recipe", "PPA"), (DetailRow(("plugin", "stable"), recipe_link="recipe-id"),), 0, False)
        entry = overview_entries(page, "recipes")[0]
        self.assertEqual((entry["key"], entry["ppa"], entry["state"]), ("recipe-id", "stable", "unchecked"))


    def test_private_marker_does_not_infer_package_status(self):
        row = DetailRow(("own/private", "", "main", "Eigenständig", "Privat"), github_name="own/private")
        entry = overview_entries(DetailPage("Test", (), (row,), 0, False), "github")[0]
        self.assertTrue(entry["private"])
        self.assertEqual(entry["state"], "unchecked")


    def test_inventory_counts_all_loaded_rows_without_expanding_preview(self):
        rows = tuple(DetailRow((str(i),), recipe_link=str(i)) for i in range(10))
        page = DetailPage("Recipes", ("Recipe",), rows, 0, True,
                          package_statuses=(("9", "available", "time", False),))
        self.assertEqual(len(overview_entries(page, "recipes")), 4)
        self.assertEqual(overview_page_counts(page, "recipes"), dict(total=10, package_current=0,
                         available=1, building=0, failed=0, unknown=9, partial=True))
        self.assertEqual(overview_page_counts(page, "recipes", stale=True)["unknown"], 10)


    def test_rejection_count_overlaps_update_and_survives_preview_merge(self):
        from launchpad_desktop.package_refresh import merge_package_observations
        a = DetailRow(("a",), recipe_link="a")
        b = DetailRow(("b",), recipe_link="b")
        page = DetailPage("Recipes", ("Recipe",), (a, b), 0, False,
                          package_statuses=(("a", "available", "time", False),
                                            ("b", "failed", "time", False)),
                          package_upload_rejections=("a", "b"))
        counts = overview_page_counts(page, "recipes")
        self.assertEqual((counts["total"], counts["available"], counts["failed"]), (2, 1, 2))
        fresh = DetailPage("Recipes", ("Recipe",), (a,), 0, True,
                           package_statuses=(("a", "available", "time", False),))
        merged = merge_recipe_preview(page, fresh)
        self.assertEqual(merged.package_upload_rejections, ("b",))
        unknown = merge_package_observations(page, (("a", "unknown", "later", False),), ())
        self.assertIn("a", unknown.package_upload_rejections)
        partial = merge_package_observations(unknown, (("a", "available", "later", False),), ())
        self.assertIn("a", partial.package_upload_rejections)
        resolved = merge_package_observations(partial, (("a", "available", "later", False),), (), ("a",))
        self.assertEqual(resolved.package_upload_rejections, ("b",))

    def test_explicit_inventory_follows_pages_and_deduplicates(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.launchpad import PAGE_SIZE
        a = DetailRow(("a",), recipe_link="a")
        b = DetailRow(("b",), recipe_link="b")
        first = DetailPage("Recipes", ("Recipe",), (a,), 0, True)
        second = DetailPage("Recipes", ("Recipe",), (a, b), PAGE_SIZE, False)
        with patch("launchpad_desktop.launchpad.list_public_recipes", side_effect=[first, second]) as reader:
            page = read_recipe_inventory("owner", None, Event())
            self.assertEqual([call.args[1] for call in reader.call_args_list], [0, PAGE_SIZE])
        self.assertEqual(page.rows, (a, b))
        self.assertFalse(page.has_next)
        self.assertEqual(merge_recipe_preview(page, first).rows, (a, b))
        with patch("launchpad_desktop.launchpad.list_public_recipes", return_value=first):
            self.assertTrue(read_recipe_inventory("owner", None, Event(), max_pages=1).has_next)


class ProjectRecipeScopeTests(unittest.TestCase):
    def test_exact_archive_filter(self):
        from types import SimpleNamespace
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.package_overview import project_recipe_page
        prefix = "https://api.launchpad.net/devel/~alice"
        recipe = SimpleNamespace(self_link=prefix + "/+recipe/core", owner_link=prefix,
            name="core", daily_build_archive_link=prefix + "/+archive/ubuntu/daily",
            build_daily=True, deb_version_template="{time}", date_last_modified="")
        lp = SimpleNamespace(people={"alice": SimpleNamespace(self_link=prefix)}, load=lambda _: recipe)
        with patch("launchpad_desktop.launchpad.public_session", return_value=lp):
            page = project_recipe_page("alice", "Project", (recipe.self_link,), 0, Event(), ppas=("alice/daily",))
            excluded = project_recipe_page("alice", "Project", (recipe.self_link,), 0, Event(), ppas=("other/daily",))
        self.assertEqual(len(page.rows), 1)
        self.assertEqual(page.rows[0].archive_link, recipe.daily_build_archive_link)
        self.assertFalse(excluded.rows)
        self.assertIn("Ziel-PPA", excluded.summary)


class HomeRecipeChecksTests(unittest.TestCase):
    def test_selects_own_unchecked_recipes_with_bound(self):
        from launchpad_desktop.package_overview import home_recipe_checks
        rows = [dict(key=str(i), stale=False, state="unchecked") for i in range(10)]
        rows[0]["state"] = "package_current"
        groups = [dict(kind="recipes", owner="alice", error="", entries=rows),
                  dict(kind="team", owner="team", error="", entries=rows)]
        self.assertEqual(home_recipe_checks(groups), tuple(("alice", str(i)) for i in range(1, 9)))
        self.assertEqual(home_recipe_checks(groups, limit=2, force=True), (("alice", "0"), ("alice", "1")))
        groups[0]["error"] = "timeout"
        self.assertEqual(home_recipe_checks(groups), ())

    def test_actual_review_updates_existing_row_and_count(self):
        from launchpad_desktop.package_overview import home_recipe_observation
        from launchpad_desktop.package_refresh import RepositoryComparison
        group = dict(kind="recipes", owner="alice", more=False, entries=[
            dict(key="recipe", state="unchecked", category="unknown", stale=False, checked="")])
        review = RepositoryComparison("recipe", DetailPage("Test", (), (), 0, False), "package_current", "now")
        result = home_recipe_observation(group, review)
        self.assertEqual(result["entries"][0]["state"], "package_current")
        self.assertEqual(result["counts"]["package_current"], 1)
        self.assertEqual(group["entries"][0]["state"], "unchecked")


class ProjectDashboardTests(unittest.TestCase):
    def test_only_selected_sources_and_independent_recipe_checks(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.package_overview import project_repository_reviews, project_package_rows
        from launchpad_desktop.package_refresh import RepositoryComparison
        matches = (DetailRow(("one",), recipe_link="one"), DetailRow(("two",), recipe_link="two"))
        review = RepositoryComparison("one", DetailPage("One", (), (), 0, False), "unknown")
        with patch("launchpad_desktop.repository_links.account_recipe_matches", return_value=(matches, True, "")), \
             patch("launchpad_desktop.package_refresh.compare_team_recipe", return_value=review) as check:
            results = project_repository_reviews("alice", "alice/core", Event())
        self.assertEqual([call.args[1] for call in check.call_args_list], ["one", "two"])
        rows = project_package_rows(("alice/core", "alice/other"), {"alice/core": results})
        self.assertEqual([r[0] for r in rows], ["alice/core", "alice/core", "alice/other"])
        self.assertEqual(rows[-1][4], "unchecked")

    def test_partial_lookup_is_not_absence(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.package_overview import project_repository_reviews
        from launchpad_desktop.package_refresh import RepositoryComparison
        review = RepositoryComparison("alice/core", DetailPage("Test", (), (), 0, False), "unmapped")
        with patch("launchpad_desktop.repository_links.account_recipe_matches", return_value=((), False, "Timeout")), \
             patch("launchpad_desktop.package_refresh.compare_repository", return_value=review):
            result = project_repository_reviews("alice", "alice/core", Event())
        self.assertEqual(result[0].state, "unknown")
        self.assertIn("Timeout", result[0].page.summary)

    def test_grouping_preserves_recipe_on_failed_read(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.package_overview import (project_repository_reviews, project_package_rows,
            project_package_groups, project_package_counts, project_recipe_check)
        from launchpad_desktop.launchpad import RecipeChanged
        archive = "https://api.launchpad.net/devel/~alice/+archive/ubuntu/daily"
        hint = DetailRow(("core-daily",), recipe_link="recipe", archive_link=archive)
        with patch("launchpad_desktop.repository_links.account_recipe_matches", return_value=((hint,), True, "")), \
             patch("launchpad_desktop.package_refresh.compare_team_recipe", side_effect=RecipeChanged("Keine Ubuntu-Zielserie konfiguriert.")):
            reviews = project_repository_reviews("alice", "alice/core", Event())
        rows = project_package_rows(("alice/core", "alice/other"), {"alice/core": reviews})
        self.assertEqual(rows[0][1:5], ("core-daily", archive, "—", "recipe_error"))
        self.assertEqual(project_package_counts(rows), (1, 1))
        self.assertEqual(project_package_groups(rows)[0][0], archive)
        self.assertEqual(project_recipe_check(rows[0]), "Rezept prüfen")

    def test_recipe_check_names_the_unconfirmed_stage(self):
        from dataclasses import replace
        from launchpad_desktop.package_refresh import RefreshTarget
        from launchpad_desktop.package_overview import project_recipe_check
        target = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                               "", "", "archive", "noble", "unknown")
        for code, label in (
                ("base_ref_unverified", "Basis-Ref offen"),
                ("github_ref_unverified", "GitHub-Ref offen"),
                ("launchpad_ref_unverified", "Import-Ref offen"),
                ("target_unverified", "Zielprüfung offen"),
                ("base_target_confirmed", "Basis / Ziel bestätigt")):
            row = ("alice/core", "daily", "archive", "noble", "unknown",
                   replace(target, recipe_check=code), "", "recipe")
            self.assertEqual(project_recipe_check(row), label)

    def test_build_history_is_independent_of_update_state(self):
        from dataclasses import replace
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow, RepositoryComparison
        from launchpad_desktop.package_overview import project_package_rows, project_package_counts
        target = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                               "head", "head", "archive", "noble", "build_available", build_history="failed")
        never = replace(target, series="resolute", build_history="never")
        review = RepositoryComparison("recipe", DetailPage("Test", (), (
            RefreshRow((), reviewed=target), RefreshRow((), reviewed=never)), 0, False), "available")
        rows = project_package_rows(("alice/core",), {"alice/core": (review,)})
        self.assertEqual([r[4] for r in rows], ["failed", "not_built"])
        self.assertEqual(project_package_counts(rows), (1, 1))


    def test_policy_does_not_infer_missing_recipe_from_timeout(self):
        from dataclasses import replace
        from launchpad_desktop.project_profiles import PackageExpectation
        from launchpad_desktop.package_refresh import RepositoryComparison, RefreshTarget, RefreshRow
        from launchpad_desktop.package_overview import project_policy_results, observed_package_expectations, project_package_rows
        rule = PackageExpectation("alice/core", "package", "core-daily", "alice/daily", "noble", "main")
        unknown = RepositoryComparison("alice/core", DetailPage("Test", (), (), 0, False), "unknown")
        self.assertEqual(project_policy_results((rule,), {"alice/core": (unknown,)})[0][1], "offen")
        absent = replace(unknown, state="unmapped", discovery_complete=True)
        self.assertEqual(project_policy_results((rule,), {"alice/core": (absent,)})[0][1], "abweichung")
        t = RefreshTarget("alice/core", "repo", "recipe", "core-daily", "", "import", "dev",
                          "head", "head", "https://api.launchpad.net/devel/~alice/+archive/ubuntu/daily",
                          "noble", "package_current", recipe_check="base_target_confirmed")
        review = replace(absent, page=DetailPage("Test", (), (RefreshRow((), reviewed=t),), 0, False))
        observations = {"alice/core": (review,)}
        self.assertEqual(project_policy_results((rule,), observations)[0][1], "abweichung")
        self.assertEqual(project_policy_results((replace(rule, branch="dev"),), observations)[0][1], "ok")
        self.assertEqual(observed_package_expectations(project_package_rows(("alice/core",), observations)), (replace(rule, branch="dev"),))
        self.assertEqual(project_policy_results((PackageExpectation("alice/core", "github_only"),), observations)[0][1], "abweichung")


    def test_project_worker_reuses_one_partial_inventory(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.application import fetch_detail
        from launchpad_desktop.package_refresh import RepositoryComparison
        refs = ("alice/absent", "alice/core", "alice/other")
        hint = DetailRow(("core-daily",), recipe_link="recipe")
        snapshot = ({"alice/core": (hint,)}, False, "Teilprüfung: Timeout")
        result = RepositoryComparison("recipe", DetailPage("Test", (), (), 0, False), "unknown")
        events = []
        with patch("launchpad_desktop.repository_links.project_recipe_inventory", return_value=snapshot) as inventory, \
             patch("launchpad_desktop.repository_links.account_recipe_matches") as rescan, \
             patch("launchpad_desktop.package_refresh.compare_repository") as fallback, \
             patch("launchpad_desktop.package_refresh.compare_team_recipe", return_value=result) as compare:
            fetch_detail("home_project", "alice", ("p", refs), 0, "", "", Event(), lambda kind, data: events.append((kind, data)))
        inventory.assert_called_once()
        rescan.assert_not_called()
        fallback.assert_not_called()
        compare.assert_called_once()
        results = [data for kind, data in events if kind == "home_project_review"]
        self.assertEqual([r[1] for r in results], list(refs))
        self.assertEqual([r[3] for r in results], [1, 2, 3])
        self.assertTrue(all(not r[2][0].discovery_complete for r in results))
        self.assertTrue(any("core-daily" in data[1] for kind, data in events if kind == "home_project_phase"))

    def test_project_worker_inventory_failure_finishes_all_sources_as_unknown(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.application import fetch_detail
        events = []
        refs = ("alice/core", "alice/other")
        with patch("launchpad_desktop.repository_links.project_recipe_inventory", side_effect=TimeoutError), \
             patch("launchpad_desktop.package_refresh.compare_repository") as fallback:
            fetch_detail("home_project", "alice", ("p", refs), 0, "", "", Event(), lambda kind, data: events.append((kind, data)))
        fallback.assert_not_called()
        results = [data for kind, data in events if kind == "home_project_review"]
        self.assertEqual([r[2][0].state for r in results], ["unknown", "unknown"])
        self.assertIn("TimeoutError", results[0][2][0].page.summary)


class ProjectCorrectionActionTests(unittest.TestCase):
    def test_missing_mapping_and_incomplete_read_are_different(self):
        from launchpad_desktop.package_overview import project_correction_action as action
        self.assertEqual(action("unmapped", "", "—"), "assistant")
        self.assertEqual(action("unknown", "", "—"), "recheck")
        self.assertEqual(action("unchecked", "", "—"), "recheck")
        self.assertEqual(action("github_only", "", "Nur GitHub vorgesehen"), "")

    def test_observed_recipe_is_required_for_editor(self):
        from launchpad_desktop.package_overview import project_correction_action as action
        self.assertEqual(action("recipe_error", "recipe", "Rezept prüfen"), "recipe_editor")
        self.assertEqual(action("package_current", "recipe", "Soll-Abweichung"), "recipe_editor")
        self.assertEqual(action("unknown", "recipe", "Import-Ref offen"), "recheck")
        self.assertEqual(action("failed", "recipe", "Basis / Ziel bestätigt"), "")
        self.assertEqual(action("package_current", "recipe", "Basis / Ziel bestätigt"), "")


class ProjectReadbackTests(unittest.TestCase):
    def test_scoped_readback_uses_known_recipe_without_inventory(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.application import fetch_detail
        from launchpad_desktop.package_overview import project_known_recipe_index
        from launchpad_desktop.package_refresh import RepositoryComparison
        hint = DetailRow(("daily",), recipe_link="recipe")
        old = RepositoryComparison("recipe", DetailPage("Test", (), (), 0, False),
                                   "unknown", recipe_hint=hint)
        index = project_known_recipe_index(("alice/core",), {"alice/core": (old,)})
        self.assertIsNone(project_known_recipe_index(("alice/other",), {"alice/core": (old,)}))
        events = []
        with patch("launchpad_desktop.repository_links.project_recipe_inventory") as inventory, \
             patch("launchpad_desktop.package_refresh.compare_team_recipe", return_value=old) as compare:
            fetch_detail("home_project", "alice", ("p", ("alice/core",), index), 0, "", "",
                         Event(), lambda kind, data: events.append((kind, data)))
        inventory.assert_not_called()
        compare.assert_called_once()
        results = [data for kind, data in events if kind == "home_project_review"]
        self.assertEqual(len(results[0][2]), 1)
        self.assertFalse(results[0][2][0].discovery_complete)

    def test_incomplete_inventory_preserves_old_target_as_nonactionable(self):
        from launchpad_desktop.package_overview import (merge_project_reviews,
            project_package_rows, project_actionable_targets)
        from launchpad_desktop.package_refresh import RepositoryComparison, RefreshTarget, RefreshRow
        hint = DetailRow(("daily",), recipe_link="recipe")
        target = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                               "head", "head", "archive", "noble", "build_available",
                               published_version="1.0", recipe_check="base_target_confirmed")
        old = RepositoryComparison("recipe", DetailPage("Test", (), (RefreshRow((), reviewed=target),),
              0, False), "available", recipe_hint=hint, discovery_complete=True)
        unknown = RepositoryComparison("alice/core", DetailPage("Test", (), (), 0, False, "Timeout"), "unknown")
        refs = ("alice/core",)
        self.assertEqual(project_actionable_targets(refs, {"alice/core": (old,)}), (target,))
        merged = merge_project_reviews((old,), (unknown,))
        rows = project_package_rows(refs, {"alice/core": merged})
        retained = next(r for r in rows if r[7] == "recipe")
        self.assertEqual(retained[4], "unknown")
        self.assertEqual(retained[5].published_version, "1.0")
        self.assertEqual(retained[5].recipe_check, "stale")
        self.assertEqual(project_actionable_targets(refs, {"alice/core": merged}), ())


class ProjectAssistantDefaultsTests(unittest.TestCase):
    def test_prefill_only_unique_explicit_recipe_and_archive(self):
        from launchpad_desktop.package_overview import project_assistant_defaults
        from launchpad_desktop.project_profiles import PackageExpectation
        a = PackageExpectation("alice/core", "package", "daily", "alice/test", "noble", "main")
        b = PackageExpectation("alice/core", "package", "daily", "alice/test", "resolute", "main")
        c = PackageExpectation("alice/core", "package", "other", "alice/test", "noble", "main")
        self.assertEqual(project_assistant_defaults((a, b), "Alice/Core"),
                         ("daily", "alice/test", ("noble", "resolute"), "main"))
        self.assertEqual(project_assistant_defaults((a, c), "alice/core"), ("", "", (), ""))
        self.assertEqual(project_assistant_defaults((a,), "alice/other"), ("", "", (), ""))


class ProjectMonitorSelectionTests(unittest.TestCase):
    def test_only_known_inflight_sources_are_polled(self):
        from dataclasses import replace
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow, RepositoryComparison
        from launchpad_desktop.package_overview import project_monitor_sources
        base = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                             "head", "head", "archive", "noble", "building")
        def observe(target, hint=True):
            return (RepositoryComparison(target.recipe, DetailPage("Test", (), (
                RefreshRow((), reviewed=target),), 0, False), target.state,
                recipe_hint=DetailRow(("daily",), recipe_link=target.recipe) if hint else None),)
        current = replace(base, github="alice/current", state="package_current",
                          build_receipt=("accepted", "build", "Needs building", "now"))
        failed = replace(base, github="alice/failed", state="failed")
        waiting = replace(base, github="alice/waiting", state="import_waiting")
        receipt = replace(base, github="alice/receipt", state="unknown",
                          build_receipt=("unconfirmed", "", "", "now"))
        missing = replace(base, github="alice/nohint")
        values = {t.github: observe(t) for t in (base, current, failed, waiting, receipt)}
        values[missing.github] = observe(missing, hint=False)
        self.assertEqual(project_monitor_sources(tuple(values), values),
                         ("alice/core", "alice/waiting", "alice/receipt"))
        self.assertEqual(project_monitor_sources(("alice/unchecked",), {}), ())


    def test_successful_build_with_open_publication_remains_observable(self):
        from dataclasses import replace
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow, RepositoryComparison
        from launchpad_desktop.package_overview import project_monitor_sources, project_package_rows
        target = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                               "head", "head", "archive", "noble", "package_current",
                               binary_build_state="built", binary_publication_state="waiting")
        def observe(t):
            return {"alice/core": (RepositoryComparison("recipe", DetailPage("Test", (), (
                RefreshRow((), reviewed=t),), 0, False), t.state,
                recipe_hint=DetailRow(("daily",), recipe_link="recipe")),)}
        refs = ("alice/core",)
        self.assertEqual(project_monitor_sources(refs, observe(target)), refs)
        self.assertEqual(project_package_rows(refs, observe(target))[0][4], "publishing")
        done = replace(target, binary_publication_state="observed")
        self.assertEqual(project_monitor_sources(refs, observe(done)), ())
        self.assertEqual(project_package_rows(refs, observe(done))[0][4], "package_current")


    def test_old_failure_does_not_stop_new_exact_request_observation(self):
        from dataclasses import replace
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow, RepositoryComparison
        from launchpad_desktop.package_overview import project_monitor_sources
        target = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                               "head", "head", "archive", "noble", "failed",
                               observed_recipe_state="Failed to build",
                               build_receipt=("accepted", "new", "Needs building", "now"))
        def observed(t):
            return {"alice/core": (RepositoryComparison("recipe", DetailPage("Test", (), (
                RefreshRow((), reviewed=t),), 0, False), t.state,
                recipe_hint=DetailRow(("daily",), recipe_link="recipe")),)}
        refs = ("alice/core",)
        self.assertEqual(project_monitor_sources(refs, observed(target)), refs)
        self.assertEqual(project_monitor_sources(refs, observed(replace(target, requested_build_state="Failed to build"))), ())


class ProjectReadProgressTests(unittest.TestCase):
    def test_worker_emits_real_phases_and_sequential_source_results(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.application import fetch_detail
        from launchpad_desktop.repository_links import report_package_progress
        from launchpad_desktop.package_refresh import RepositoryComparison, _read_package_phase
        refs = ("alice/core", "alice/other")
        hint = DetailRow(("core-daily",), recipe_link="recipe")
        def inventory(*args):
            report_package_progress("Rezeptliste lesen")
            return {"alice/core": (hint,)}, True, ""
        def compare(*args, **kwargs):
            _read_package_phase("GitHub-Branch", Event(), lambda: None)
            report_package_progress("Binärpublikationen lesen")
            return RepositoryComparison("recipe", DetailPage("Test", (), (), 0, False), "unknown")
        events = []
        with patch("launchpad_desktop.repository_links.project_recipe_inventory", side_effect=inventory), \
             patch("launchpad_desktop.package_refresh.compare_team_recipe", side_effect=compare):
            fetch_detail("home_project", "alice", ("p", refs), 0, "", "", Event(), lambda kind, data: events.append((kind, data)))
        kinds = [k for k, _ in events]
        self.assertEqual(kinds[0], "home_project_start")
        active = [i for i,k in enumerate(kinds) if k == "home_project_active"]
        done = [i for i,k in enumerate(kinds) if k == "home_project_review"]
        self.assertLess(active[0], done[0])
        self.assertLess(done[0], active[1])
        self.assertLess(active[1], done[1])
        phases = [d[1] for k,d in events if k == "home_project_phase"]
        self.assertTrue(any("Rezeptbestand · Rezeptliste lesen" in p for p in phases))
        self.assertTrue(any("alice/core" in p and "core-daily" in p and "GitHub-Branch" in p for p in phases))
        self.assertTrue(any("Binärpublikationen lesen" in p for p in phases))
        count = len(events)
        report_package_progress("outside worker")
        self.assertEqual(len(events), count)


    def test_worker_passes_verified_base_identity_to_comparison(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.package_overview import project_repository_reviews
        from launchpad_desktop.package_refresh import RepositoryComparison
        hint = DetailRow(("daily",), recipe_link="recipe", repository_link="base")
        review = RepositoryComparison("recipe", DetailPage("Test", (), (), 0, False), "unknown")
        cancelled = Event()
        with patch("launchpad_desktop.package_refresh.compare_team_recipe", return_value=review) as check:
            project_repository_reviews("alice", "alice/core", cancelled,
                discovery=({"alice/core": (hint,)}, True, ""))
        check.assert_called_once_with("alice", "recipe", cancelled, cache=None,
                                      known_selection=("base", "alice/core"))


class ImportStatusPriorityTests(unittest.TestCase):
    def test_older_failed_build_does_not_hide_new_import(self):
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow, RepositoryComparison
        from launchpad_desktop.package_overview import project_package_rows
        target = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                               "new", "old", "archive", "noble", "import_available",
                               import_comparison="ahead", build_history="failed")
        review = RepositoryComparison("recipe", DetailPage("Test", (), (
            RefreshRow((), reviewed=target),), 0, False), "available")
        rows = project_package_rows(("alice/core",), {"alice/core": (review,)})
        self.assertEqual(rows[0][4], "available")
        self.assertEqual(rows[0][5].build_history, "failed")


class ProjectTaskFilterTests(unittest.TestCase):
    def test_upload_rejection_and_update_are_both_visible_without_claiming_current_failure(self):
        from dataclasses import replace
        from launchpad_desktop.package_overview import project_task_counts, project_task_rows
        from launchpad_desktop.package_refresh import (RefreshTarget, RefreshRow, RepositoryComparison,
            observed_upload_rejection, package_review_has_upload_rejection, package_source_states)
        target = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                               "new", "old", "archive", "noble", "import_available",
                               recipe_check="base_target_confirmed", observed_recipe_build="build/123",
                               observed_recipe_state="Failed to upload")
        row = (target.github, target.name, target.archive, "noble", "available", target, "", target.recipe)
        review = RepositoryComparison("recipe", DetailPage("Test", (), (RefreshRow((), reviewed=target),),
              0, False), "available")
        self.assertTrue(observed_upload_rejection(target))
        self.assertTrue(package_review_has_upload_rejection(review))
        self.assertTrue(package_source_states(review)[0]["uploadRejected"])
        self.assertEqual(project_task_rows((row,), category="failed"), (row,))
        self.assertEqual(project_task_rows((row,), category="available"), (row,))
        self.assertEqual(project_task_counts((row,))["failed"], 1)
        self.assertEqual(project_task_counts((row,))["available"], 1)
        self.assertFalse(observed_upload_rejection(replace(target, recipe_check="stale")))
        self.assertFalse(observed_upload_rejection(replace(target, observed_recipe_state="Successfully built")))
        self.assertFalse(observed_upload_rejection(replace(target, observed_recipe_build="")))

    def test_scoped_counts_and_exact_archive_filters(self):
        from dataclasses import replace
        from launchpad_desktop.package_overview import project_task_counts, project_task_rows
        from launchpad_desktop.package_refresh import RefreshTarget
        a = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                          "head", "head", "alice/ppa", "noble", "package_current",
                          recipe_check="base_target_confirmed", binary_publication_state="observed")
        def row(target, state, series):
            return (target.github, target.name, target.archive, series, state, target, "", target.recipe)
        current = row(a, "package_current", "noble")
        failed = row(replace(a, archive="bob/ppa", series="resolute", state="failed"), "failed", "resolute")
        pending = row(replace(a, binary_publication_state="waiting"), "publishing", "noble")
        unknown = row(replace(a, recipe_check="stale"), "package_current", "noble")
        only = ("alice/docs", "—", "—", "—", "unmapped", None, "", "")
        rows = (current, failed, pending, unknown, only)
        self.assertEqual(project_task_counts(rows, {"alice/docs"}),
                         {"failed": 1, "available": 0, "pending": 1, "current": 1,
                          "unknown": 1, "github_only": 1})
        self.assertEqual(project_task_rows(rows, category="failed", archive="bob/ppa", series="resolute"), (failed,))
        self.assertEqual(project_task_rows(rows, archive="alice/ppa", query="CORE"), (current, pending, unknown))
        self.assertEqual(project_task_rows(rows, category="github_only", github_only={"alice/docs"}), (only,))
        self.assertEqual(project_task_rows(rows, category="unknown"), (unknown, only))

    def test_unverified_publication_is_not_counted_as_current(self):
        from launchpad_desktop.package_overview import project_task_category
        from launchpad_desktop.package_refresh import RefreshTarget
        target = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                               "head", "head", "archive", "noble", "package_current")
        self.assertEqual(project_task_category(("alice/core", "daily", "archive", "noble",
                         "package_current", target, "", "recipe")), "unknown")


    def test_exact_built_publication_supersedes_recipe_history_failure(self):
        from launchpad_desktop.package_overview import project_package_rows, project_task_category
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow, RepositoryComparison
        target = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                               "head", "head", "archive", "noble", "package_current",
                               binary_build_state="built", binary_publication_state="observed", build_history="failed")
        review = RepositoryComparison("recipe", DetailPage("Test", (), (RefreshRow((), reviewed=target),),
              0, False), "package_current")
        row = project_package_rows(("alice/core",), {"alice/core": (review,)})[0]
        self.assertEqual(row[4], "package_current")
        self.assertEqual(project_task_category(row), "current")

    def test_matrix_only_uses_exact_observed_architectures_and_keeps_attempts(self):
        from dataclasses import replace
        from launchpad_desktop.package_overview import project_compatibility_matrix
        from launchpad_desktop.package_refresh import RefreshTarget
        a = RefreshTarget("alice/core", "repo", "recipe", "daily", "", "import", "main",
                          "head", "head", "archive", "noble", "failed", published_sha="head",
                          source_publication_link="source", binary_builds=(
                              ("amd64", "Successfully built", "build1"),
                              ("arm64", "Failed to build", "build2"),
                              ("arm64", "Needs building", "build3")))
        def row(target):
            return (target.github, target.name, target.archive, target.series, target.state, target, "", target.recipe)
        stale = replace(a, series="resolute", recipe_check="stale")
        old = replace(a, series="other", published_sha="old")
        arch, result = project_compatibility_matrix((row(a), row(stale), row(old)))
        self.assertEqual(arch, ("amd64", "arm64"))
        self.assertEqual(result[0][1]["arm64"], (("Failed to build", "build2"), ("Needs building", "build3")))
        self.assertEqual(result[1][1], {})
        self.assertEqual(result[2][1], {})


    def test_group_only_equal_complete_signatures_within_exact_context(self):
        from threading import Event
        from launchpad_desktop.package_overview import group_project_failures
        from launchpad_desktop.launchpad import LogPreview, BuildLogFinding, Cancelled
        from launchpad_desktop.build_management import FailedBuild
        from dataclasses import replace
        ctx = ("owner/repo", "recipe", "ppa", "noble", "sha", "source", "1")
        a = FailedBuild("binary", "a", "https://example/a", "Failed to build", "amd64")
        b = replace(a, link="b", log_url="https://example/b", architecture="arm64")
        c = replace(a, link="c", log_url="https://example/c")
        d = replace(a, link="d", log_url="https://example/d")
        logs = {
            a.log_url: LogPreview("", False, (), (BuildLogFinding("compiler", ((1, "foo.cpp:1: error: missing x"),)),)),
            b.log_url: LogPreview("", False, (), (BuildLogFinding("compiler", ((9, "foo.cpp:1:  error: missing x"),)),)),
            c.log_url: LogPreview("", False, (), (BuildLogFinding("compiler", ((1, "foo.cpp:1: error: missing y"),)),)),
            d.log_url: LogPreview("", True),
        }
        candidates = ((ctx, a), (ctx, b), (ctx, c), (ctx, d), (ctx[:3] + ("resolute",) + ctx[4:], b))
        groups, unresolved, skipped = group_project_failures(candidates, Event(), reader=lambda url, stop: logs[url])
        self.assertEqual([len(g[2]) for g in groups], [2, 1, 1])
        self.assertEqual(unresolved[0][1], d)
        self.assertEqual(skipped, 0)
        self.assertEqual(group_project_failures(candidates, Event(), limit=1, reader=lambda url, stop: logs[url])[2], 4)
        stop = Event()
        stop.set()
        with self.assertRaises(Cancelled):
            group_project_failures(candidates, stop, reader=lambda url, stop: logs[url])

    def test_current_activity_failure_candidates_do_not_infer_common_source(self):
        from threading import Event
        from launchpad_desktop.package_overview import activity_failure_candidates, group_project_failures, failure_signature_summary
        from launchpad_desktop.launchpad import DetailRow, DetailPage, LogPreview, BuildLogFinding
        from launchpad_desktop.dashboard_metrics import DashboardMetrics
        from dataclasses import replace
        row = DetailRow(("demo", "1", "noble", "amd64", "Failed to build", "date", "owner/ppa"),
                        build_link="build/1", build_kind="binary", log_url="https://example/log")
        second = replace(row, build_link="build/2")
        cancelled = replace(row, cells=row.cells[:4] + ("Cancelled build",) + row.cells[5:], build_link="build/3")
        page = DetailPage("Current", (), (row, second, cancelled), 0, False,
                          dashboard_metrics=DashboardMetrics("group", (None,) * 5, "date", current=True))
        candidates = activity_failure_candidates(page, (0, 1, 2, 0, -1))
        self.assertEqual(len(candidates), 2)
        self.assertFalse(activity_failure_candidates(replace(page, dashboard_metrics=None), (0,)))
        preview = LogPreview("", False, (), (BuildLogFinding("build_depends", ((1, "dpkg-checkbuilddeps: error: Unmet build dependencies: libdemo-dev"),)),))
        groups, unresolved, skipped = group_project_failures(candidates, Event(), reader=lambda url, stop: preview)
        self.assertEqual([len(g[2]) for g in groups], [1, 1])
        self.assertFalse(unresolved)
        self.assertIn("Nächster Schritt", failure_signature_summary(groups[0][1], True))
        self.assertIn("Next step", failure_signature_summary(groups[0][1], False))

    def test_failure_candidates_exclude_stale_and_historical_builds(self):
        from dataclasses import replace
        from launchpad_desktop.package_overview import project_failure_candidates
        from launchpad_desktop.package_refresh import RefreshTarget, package_observed_builds
        from launchpad_desktop.build_management import FailedBuild
        build = FailedBuild("binary", "failed", "https://example/log", "Failed to build", "arm64")
        t = RefreshTarget("owner/repo", "repo", "recipe", "daily", "", "import", "main",
                          "head", "head", "archive", "noble", "failed",
                          published_sha="head", source_publication_link="source",
                          binary_build_state="failed", failed_builds=(build,),
                          binary_builds=(("arm64", "Failed to build", "failed"), ("amd64", "Successfully built", "ok")))
        def row(target):
            return (target.github, target.name, target.archive, target.series, target.state, target, "", target.recipe)
        self.assertEqual(len(project_failure_candidates((row(t),))), 1)
        self.assertFalse(project_failure_candidates((row(replace(t, recipe_check="stale")),)))
        self.assertFalse(project_failure_candidates((row(replace(t, published_sha="old")),)))
        self.assertEqual({b["link"] for b in package_observed_builds(t)}, {"ok", "failed"})


    def test_mobile_projection_separates_historical_attempts_and_exact_architectures(self):
        from dataclasses import replace
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow, RepositoryComparison, package_source_states
        t = RefreshTarget("owner/repo", "repo", "recipe", "daily", "", "import", "main",
                          "head", "head", "archive", "noble", "building", published_sha="head",
                          source_publication_link="source", binary_builds=(("amd64", "Needs building", "build"),))
        def states(target):
            review = RepositoryComparison("recipe", DetailPage("Test", (), (RefreshRow((), reviewed=target),),
                  0, False), "building")
            return package_source_states(review)[0]
        self.assertEqual(states(t)["architectureBuilds"], [{"architecture": "amd64", "state": "Needs building", "link": "build"}])
        self.assertEqual(states(t)["archiveLink"], "archive")
        self.assertEqual(states(replace(t, published_sha="old"))["architectureBuilds"], [])
        self.assertEqual(states(replace(t, recipe_check="stale"))["architectureBuilds"], [])
