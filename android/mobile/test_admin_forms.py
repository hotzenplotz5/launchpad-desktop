import json
import unittest
from threading import Event
from unittest.mock import patch
from launchpad_desktop.ppa_admin import PPAInfo, PPASettings
from launchpad_desktop.ppa_build_config import ArchitectureInfo
from launchpad_desktop.recipe_admin import ImportDetails
from admin_forms import AdminRow, execute_admin, form_fields
from remote_views import Request, command_options


class AdminTests(unittest.TestCase):
    def test_automatic_setup_requests_first_builds_by_default_and_respects_opt_out(self):
        from admin_forms import AutomaticSetupReview, automatic_setup_inputs
        from launchpad_desktop.project_assistant import ProjectPlan, PackageSetupChoices
        from launchpad_desktop.recipe_admin import RecipeOptions
        from launchpad_desktop.launchpad import RecipeTarget
        base = "https://api.launchpad.net/devel/"
        archive = base + "~alice/+archive/ubuntu/daily"
        series = (base + "ubuntu/noble", base + "ubuntu/resolute")
        plan = ProjectPlan("alice", "plugin", "plugin", "plugin", "plugin")
        choices = PackageSetupChoices("main", ("main",), False,
            RecipeOptions((RecipeTarget("daily", archive),),
                          tuple(RecipeTarget(name, link) for name, link in zip(("noble", "resolute"), series))))
        row = AdminRow(("Configuration",), reviewed=AutomaticSetupReview(plan, choices, (archive, series, "main")),
                       commands=("assistant_setup_review",))
        values = {f["key"]: f["value"] for f in form_fields(row, "assistant_setup_review")}
        self.assertIs(values["first_build"], True)
        reviewed, payload = automatic_setup_inputs(row, json.dumps(values))
        self.assertEqual(reviewed, plan)
        self.assertEqual(payload[4:6], (archive, series))
        self.assertIs(payload[7], True)
        values["first_build"] = False
        self.assertIs(automatic_setup_inputs(row, json.dumps(values))[1][7], False)

    def test_sync_and_setup_share_explicit_branch_and_target_preferences(self):
        from admin_forms import AutomaticSetupReview
        from launchpad_desktop.project_assistant import ProjectPlan, PackageSetupChoices
        from launchpad_desktop.recipe_admin import RecipeOptions
        from launchpad_desktop.launchpad import RecipeTarget
        base = "https://api.launchpad.net/devel/"
        archive = base + "~alice/+archive/ubuntu/daily"
        noble, resolute = base + "ubuntu/noble", base + "ubuntu/resolute"
        plan = ProjectPlan("alice", "plugin", "plugin", "plugin", "plugin")
        choices = PackageSetupChoices("main", ("main", "packaging"), False,
            RecipeOptions((RecipeTarget("daily", archive),),
                          (RecipeTarget("noble", noble), RecipeTarget("resolute", resolute))))
        for preferred in (("alice/daily", ("noble", resolute), "packaging"),
                          (archive, (noble, "resolute"), "packaging")):
            row = AdminRow(("Configuration",), reviewed=AutomaticSetupReview(plan, choices, preferred))
            for command in ("assistant_setup_review", "assistant_compare_adoption"):
                values = {f["key"]: f["value"] for f in form_fields(row, command)}
                self.assertEqual(values["branch"], "packaging")
                self.assertEqual(values["archive"], archive)
                self.assertEqual(values["series"], [noble, resolute])
                if command == "assistant_compare_adoption":
                    self.assertEqual(values["source_branch"], "packaging")
                    self.assertEqual(values["repository"], plan.full_name)
        for preferred in ((), ("alice/missing", ("missing",), "other")):
            row = AdminRow(("Configuration",), reviewed=AutomaticSetupReview(plan, choices, preferred))
            values = {f["key"]: f["value"] for f in form_fields(row, "assistant_compare_adoption")}
            self.assertEqual(values["archive"], "")
            self.assertEqual(values["series"], [])
            self.assertEqual(values["source_branch"], preferred[2] if preferred else "main")

    def test_adoption_template_and_commit_actor_scope(self):
        from types import SimpleNamespace as NS
        from admin_forms import adoption_result_page, admin_options
        from launchpad_desktop.packaging_templates import TemplateCandidate, TemplateSearch
        candidate = TemplateCandidate("plugin", "1-1", "archive", "noble", "sourcepub")
        result = TemplateSearch((candidate,), 1, False)
        page = adoption_result_page(result)
        self.assertEqual(page.rows[0].reviewed, (result, candidate))
        req = Request("assistant", "alice", "setup_review", lp_account="alice")
        self.assertIn("assistant_adopt_template", admin_options(req, page.rows[0], ""))
        draft = NS(setup=NS(account="alice"))
        row = AdminRow(("review",), reviewed=draft, commands=("assistant_commit_adoption",))
        req = Request("assistant", "alice", "setup_adoption", lp_account="alice", github_account="github-alice")
        self.assertEqual(admin_options(req, row, "alice", "github-alice"), ["assistant_commit_adoption"])
        self.assertEqual(admin_options(req, row, "alice", "other"), [])
        self.assertEqual(admin_options(req, row, "other", "github-alice"), [])

    def test_template_search_preserves_partial_coverage_and_source_evidence(self):
        from admin_forms import adoption_result_page
        from launchpad_desktop.packaging_templates import TemplateCandidate, TemplateSearch, GitHubTemplate, template_summary
        candidate = TemplateCandidate("plugin", "1-1", "archive", "noble", "sourcepub",
                                      build="build observed", upstream="upstream unconfirmed",
                                      files=(("debian/control", "text"),))
        github = GitHubTemplate("alice/plugin", "main", "a" * 40, "reference", "license hint", ())
        result = TemplateSearch((candidate,), 3, True, notes=("archive read failed",),
                                github_candidates=(github,), global_state="teilweise abgefragt")
        page = adoption_result_page(result)
        self.assertEqual(page.summary, template_summary(result))
        self.assertIn("Suchabdeckung begrenzt", page.summary)
        self.assertIn("archive read failed", page.summary)
        self.assertIn("alice/plugin", page.summary)
        self.assertIn("build observed", page.summary)
        self.assertIn("upstream unconfirmed", page.summary)
        self.assertEqual(len(page.rows), 1)
        self.assertEqual(page.rows[0].commands, ("assistant_adopt_template",))
        url = "https://launchpad.net/ubuntu/+ppas?name_filter=plugin"
        empty = adoption_result_page(TemplateSearch((), 0, True, url))
        self.assertEqual(empty.global_url, url)
        self.assertEqual(empty.rows, ())
        self.assertIn("Keine passende Vorlage", empty.summary)
        self.assertIn("Suchabdeckung begrenzt", empty.summary)

    def test_setup_search_reads_github_references_even_without_launchpad_candidates(self):
        from dataclasses import replace
        from admin_forms import admin_page
        from launchpad_desktop.project_assistant import ProjectPlan, PackagingSource, PackagingTemplateResult
        from launchpad_desktop.packaging_templates import TemplateSearch, GitHubTemplate, DEFAULT_GITHUB_SOURCES
        plan = ProjectPlan("alice", "plugin", "plugin", "plugin", "plugin")
        source = PackagingSource("alice/plugin", "main", "a" * 40, "plugin", "1", ("missing debian",))
        result = TemplateSearch((), 3, True, notes=("archive read failed",))
        reference = GitHubTemplate("yavdr/plugin", "main", "b" * 40, "reference", "license hint", ())
        enriched = replace(result, github_candidates=(reference,))
        inputs = ("main", "1", ("plugin", "plugin", ""), "", "archive", ("noble",), False, True)
        req = Request("assistant", "alice", "setup_review", lp_account="alice",
                      plan=plan, setup_inputs=inputs)
        cancel = Event()
        with patch("admin_forms.review_package_setup", side_effect=PackagingTemplateResult("missing", result, source)), \
                patch("launchpad_desktop.packaging_templates.search_github_templates", return_value=enriched) as search, \
                patch("admin_forms.start_package_setup") as write:
            page = admin_page(req, cancel)
            search.assert_called_once_with(result, source, DEFAULT_GITHUB_SOURCES, cancel)
            write.assert_not_called()
        self.assertIn("yavdr/plugin", page.summary)
        self.assertIn("archive read failed", page.summary)
        self.assertEqual(page.rows, ())  # reference evidence, not an adoptable source

    def test_setup_search_uses_custom_and_empty_source_preferences(self):
        from dataclasses import replace
        from admin_forms import admin_page
        from launchpad_desktop.project_assistant import ProjectPlan, PackagingSource, PackagingTemplateResult
        from launchpad_desktop.packaging_templates import TemplateSearch
        plan = ProjectPlan("alice", "plugin", "plugin", "plugin", "plugin")
        source = PackagingSource("alice/plugin", "main", "a" * 40, "plugin", "1", ("missing debian",))
        result = TemplateSearch((), 0, False)
        inputs = ("main", "1", ("plugin", "plugin", ""), "", "archive", ("noble",), False, True)
        req = Request("assistant", "alice", "setup_review", lp_account="alice", plan=plan, setup_inputs=inputs)
        cancel = Event()
        for lp, gh, owners in (("other/daily, team", "other/plugin", ("other/daily", "team")), ("", "", ())):
            with patch("admin_forms.review_package_setup", side_effect=PackagingTemplateResult("missing", result, source)) as review, \
                    patch("launchpad_desktop.packaging_templates.search_github_templates", return_value=result) as search, \
                    patch("admin_forms.start_package_setup") as write:
                admin_page(replace(req, template_sources=lp, github_template_sources=gh), cancel)
                self.assertEqual(review.call_args.kwargs["template_owners"], owners)
                search.assert_called_once_with(result, source, gh, cancel)
                write.assert_not_called()

    def test_sync_commit_routes_to_read_only_recipe_review(self):
        from admin_forms import admin_page
        from remote_views import child_requests
        from launchpad_desktop.launchpad import DetailRow
        from launchpad_desktop.packaging_draft import PackagingDraft, SyncRecipeRow, SyncImport
        draft = PackagingDraft("alice/plugin", "main", "a"*40, "id", "b"*40, (), "", (), None,
                               sync_target="archive", sync_series=("noble",), sync_version="1-2")
        req = Request("assistant", "alice", "setup_sync_committed", lp_account="alice",
                      adoption_receipt=("d"*40, draft))
        page = admin_page(req, Event())
        target = child_requests(req, page.rows[0])["sync_recipes"]
        self.assertEqual(target.adoption_receipt, req.adoption_receipt)
        row = SyncRecipeRow(("recipe",), recipe_link="recipe", archive_link="archive",
                            imports=(SyncImport("root", "alice/plugin", "main", "a"*40, "a"*40),
                                     SyncImport("pack", "alice/plugin", "debian", "d"*40, "b"*40)))
        actions = child_requests(target, row)
        self.assertEqual(actions["team_package_status"].expected_archive, "archive")
        self.assertEqual(actions["recipe_details"].value, "recipe")
        self.assertEqual(actions["recipe_details"].adoption_receipt, (row,))
        self.assertEqual(actions["sync_source_import"].value, "root")
        self.assertEqual(actions["sync_packaging_import"].value, "pack")

    def test_setup_resume_uses_only_matching_unfinished_journal_jobs(self):
        from admin_forms import admin_page, setup_job_data
        from launchpad_desktop.project_assistant import ProjectPlan, PackageSetupJob, PackageSetupProgress
        plan = ProjectPlan("alice", "plugin", "plugin", "plugin", "plugin")
        request = Request("assistant", "alice", "setup_options", lp_account="alice", plan=plan, resume_setup=True)
        def job(github, state, identity):
            return PackageSetupJob(github, "main", "archive", PackageSetupProgress(identity, state, "message", ()))
        active = job("Alice/Plugin", "waiting", "active")
        other = job("alice/other", "waiting", "other")
        finished = job("alice/plugin", "complete", "done")
        conflict = job("alice/plugin", "conflict", "conflict")
        with patch("admin_forms.package_setup_jobs", return_value=(other, finished, active, conflict)), \
             patch("admin_forms.package_setup_choices") as choices:
            page = admin_page(request, Event(), cache=object())
            self.assertEqual([setup_job_data(row)["jobId"] for row in page.rows], ["active"])
            choices.assert_not_called()
            self.assertIn("assistant_setup_advance", command_options(Request("account", "alice", "setup_jobs", lp_account="alice", plan=plan), page.rows[0], lp_actor="alice"))
        with patch("admin_forms.package_setup_jobs", return_value=(other, finished, conflict)), \
             patch("admin_forms.package_setup_choices") as choices:
            page = admin_page(request, Event(), cache=object())
            choices.assert_called_once()
            self.assertEqual(page.rows[0].commands, ("assistant_setup_review", "assistant_compare_adoption"))
        with patch("admin_forms.package_setup_jobs", return_value=(other, active, finished)):
            page = admin_page(Request("account", "alice", "setup_jobs", lp_account="alice", plan=plan), Event(), cache=object())
            self.assertEqual([setup_job_data(row)["jobId"] for row in page.rows], ["active", "done"])

    def test_ppa_form_actor_and_reviewed_state(self):
        before = PPAInfo("ppa", "link", PPASettings("old", "", True, False, False), "active")
        row = AdminRow(("Settings",), reviewed=before, commands=("save_ppa",), target="alice/ppa")
        req = Request("ppa", "alice/ppa", "details", lp_account="alice")
        self.assertEqual(command_options(req, row, lp_actor="bob"), [])
        self.assertEqual(command_options(Request("ppa", "other/ppa", "details", lp_account="alice"), row, lp_actor="alice"), [])
        self.assertEqual(form_fields(row, "save_ppa")[0]["value"], "old")
        with patch("admin_forms.save_ppa", return_value="ppa") as adapter:
            cancel = Event()
            values = dict(title="new", description="d", publish=True, build_debug=False, publish_debug=False)
            execute_admin(req, row, "save_ppa", "alice", json.dumps(values), cancel)
            adapter.assert_called_once_with("alice", (before, PPASettings("new", "d", True, False, False)), cancel)

    def test_architecture_values_must_come_from_review(self):
        info = ArchitectureInfo("ppa", "link", ("amd64",), (("amd64", True), ("arm64", True)))
        row = AdminRow(("Architectures",), reviewed=info, commands=("save_architectures",))
        req = Request("ppa", "alice/ppa", "architectures", lp_account="alice")
        with patch("admin_forms.save_architectures") as adapter:
            with self.assertRaises(ValueError):
                execute_admin(req, row, "save_architectures", "alice", '{"architectures":["bad"]}', Event())
            adapter.assert_not_called()

    def test_import_command_is_reviewed_and_not_automatically_repeated(self):
        info = ImportDetails("repo", "name", "import", "https://example.org/repo", "Reviewed", "", "main", "")
        row = AdminRow(("Repository",), reviewed=info, commands=("request_import",))
        req = Request("repository", "repo", "import_details", lp_account="alice")
        with patch("admin_forms.request_import") as adapter:
            adapter.return_value.outcome = "accepted"
            adapter.return_value.details.review_status = "Reviewed"
            cancel = Event()
            execute_admin(req, row, "request_import", "alice", "", cancel)
            adapter.assert_called_once_with("alice", info, cancel)


    def test_guided_sync_actions_require_launchpad_actor_and_exact_series(self):
        from admin_forms import admin_options, execute_admin
        from launchpad_desktop.packaging_draft import SyncRecipeRow, SyncImport
        reviewed = SyncRecipeRow(("recipe",), recipe_link="recipe", archive_link="archive",
                                 selected_series=("noble",), imports=(SyncImport("root", "alice/plugin", "main", "a"*40, "a"*40),))
        row = AdminRow(reviewed.cells, reviewed=reviewed, commands=("sync_build",), target="recipe")
        request = Request("assistant", "alice", "setup_sync_recipes", lp_account="alice",
                          adoption_receipt=("d"*40, "draft"))
        self.assertEqual(admin_options(request, row, "other"), [])
        self.assertEqual(admin_options(request, row, "alice"), ["sync_build"])
        with patch("launchpad_desktop.packaging_draft.request_sync_build", return_value="confirmed") as writer:
            self.assertEqual(execute_admin(request, row, "sync_build", "alice", '{"series":"noble"}', Event()), "confirmed")
            self.assertEqual(writer.call_args.args[4], "noble")
            with self.assertRaises(ValueError):
                execute_admin(request, row, "sync_build", "alice", '{"series":"other"}', Event())
            writer.assert_called_once()


    def test_sync_receipt_build_navigation_uses_exact_recipe_and_build(self):
        from remote_views import child_requests
        from launchpad_desktop.launchpad import DetailRow
        req = Request("assistant", "alice", "setup_sync_recipes", lp_account="alice")
        row = DetailRow(("Build", "owner", "Failed to build"), recipe_link="recipe", build_link="build",
                        build_kind="recipe", log_url="log")
        actions = child_requests(req, row)
        self.assertEqual(actions["build_details"].value, "build")
        self.assertEqual(actions["sync_diagnose_build"].analysis_recipe, "recipe")
        self.assertEqual(actions["sync_diagnose_build"].analysis_build, "build")

    def test_sync_continue_dispatches_only_reviewed_series(self):
        from launchpad_desktop.packaging_draft import SyncRecipeRow, SyncImport
        reviewed = SyncRecipeRow(("recipe",), recipe_link="recipe", archive_link="archive",
                                 selected_series=("noble",),
                                 imports=(SyncImport("root", "alice/plugin", "main", "a"*40),))
        row = AdminRow(reviewed.cells, reviewed=reviewed, commands=("sync_continue",), target="recipe")
        request = Request("assistant", "alice", "setup_sync_recipes", lp_account="alice",
                          adoption_receipt=("d"*40, "draft"))
        from types import SimpleNamespace
        with patch("launchpad_desktop.packaging_draft.continue_sync_build", return_value=SimpleNamespace(message="waiting")) as writer:
            self.assertEqual(execute_admin(request, row, "sync_continue", "alice",
                                           '{"series":"noble"}', Event()), "waiting")
            self.assertEqual(writer.call_args.args[4], "noble")
            with self.assertRaises(ValueError):
                execute_admin(request, row, "sync_continue", "alice", '{"series":"other"}', Event())
            writer.assert_called_once()
