import json
import unittest
from threading import Event
from unittest.mock import patch
from launchpad_desktop.project_assistant import ProjectPlan, ProjectStatus
from admin_forms import AdminRow, ProjectReview, assistant_plan, execute_admin, admin_options, assistant_template, form_fields
from types import SimpleNamespace
from launchpad_desktop.project_assistant import recipe_template
from remote_views import Request


class AssistantTests(unittest.TestCase):
    def test_plan_input_and_explicit_repository_actor(self):
        entry = AdminRow(("Plan",), commands=("inspect_project",))
        plan = assistant_plan(entry, json.dumps(dict(owner="alice", repository="repo", project="project",
                                                    import_name="import", recipe="recipe")))
        self.assertEqual(plan, ProjectPlan("alice", "repo", "project", "import", "recipe"))
        review = ProjectReview(plan, ProjectStatus("not confirmed", "", "", ""), "lp-user")
        row = AdminRow(("GitHub",), reviewed=review, commands=("assistant_repository",))
        request = Request("assistant", "lp-user", "inspect", lp_account="lp-user", plan=plan)
        self.assertEqual(admin_options(request, row, "lp-user", "bob"), [])
        self.assertEqual(admin_options(request, row, "", "alice"), ["assistant_repository"])
        with patch("admin_forms.execute_project_step", return_value="confirmed") as adapter:
            cancel = Event()
            execute_admin(request, row, "assistant_repository", "alice",
                          '{"description":"d","private":false,"auto_init":true}', cancel)
            adapter.assert_called_once_with("lp-user", (plan, "repository", ("d", False, True)), cancel)

    def test_build_requires_launchpad_actor(self):
        plan = ProjectPlan("alice", "repo", "project", "import", "recipe")
        review = ProjectReview(plan, ProjectStatus("", "", "", ""), "lp-user")
        row = AdminRow(("Build",), reviewed=review, commands=("assistant_build",))
        request = Request("assistant", "lp-user", "inspect", lp_account="lp-user", plan=plan)
        self.assertEqual(admin_options(request, row, "", "alice"), [])
        self.assertEqual(admin_options(request, row, "lp-user", "alice"), ["assistant_build"])


    def test_mobile_recipe_template_matches_shared_desktop_template(self):
        plan = ProjectPlan("alice", "repo", "project", "import", "recipe")
        status = ProjectStatus("", "", "", "", default_branch="refs/heads/main",
                               options=SimpleNamespace(archives=(), series=()))
        review = ProjectReview(plan, status, "lp-user")
        row = AdminRow(("Recipe",), reviewed=review, commands=("assistant_recipe",))
        spec = form_fields(row, "assistant_recipe")[0]
        self.assertEqual(spec["templateBranch"], "main")
        self.assertEqual(spec["value"], recipe_template("lp-user", plan, "main"))
        text = assistant_template(row, " dev ", "{debupstream}-1", "lp:packaging", "release")
        self.assertEqual(text, recipe_template("lp-user", plan, "dev", "{debupstream}-1",
                                              "release", "lp:packaging"))
        with self.assertRaises(ValueError):
            assistant_template(row, "bad branch", "1", "", "")
        with self.assertRaises(ValueError):
            assistant_template(AdminRow(("Other",)), "main", "1", "", "")


    def test_existing_package_setup_keeps_github_identity_and_checks_launchpad_names(self):
        from admin_forms import admin_page
        plan = ProjectPlan("alice", "suiteosd", "suiteosd", "suiteosd", "suiteosd")
        req = Request("assistant", "lp-user", "inspect", lp_account="lp-user", plan=plan, package_setup=True)
        status = ProjectStatus("unconfirmed", "Nicht vorhanden", "Nicht vorhanden", "Nicht vorhanden")
        with patch("admin_forms.inspect_project", return_value=status):
            result = admin_page(req, Event())
        self.assertFalse(any("assistant_repository" in r.commands or "assistant_project" in r.commands for r in result.rows))
        config = next(r for r in result.rows if "inspect_project" in r.commands)
        self.assertEqual([f["key"] for f in form_fields(config, "inspect_project")], ["project", "import_name", "recipe"])
        edited = assistant_plan(config, json.dumps(dict(project="vdr-suite", import_name="suiteosd", recipe="suiteosd")))
        self.assertEqual(edited, ProjectPlan("alice", "suiteosd", "vdr-suite", "suiteosd", "suiteosd"))
        with self.assertRaises(ValueError):
            assistant_plan(config, json.dumps(dict(project="vdr-suite", import_name="suiteosd", recipe="suiteosd", owner="other")))

    def test_existing_package_setup_offers_only_explicit_missing_step(self):
        from admin_forms import admin_page
        plan = ProjectPlan("alice", "suiteosd", "vdr-suite", "suiteosd", "suiteosd")
        req = Request("assistant", "lp-user", "inspect", lp_account="lp-user", plan=plan, package_setup=True)
        status = ProjectStatus("confirmed", "Vorhanden", "Nicht vorhanden", "Nicht vorhanden",
                               github_exists=True, github_public=True, project_exists=True)
        with patch("admin_forms.inspect_project", return_value=status), patch("admin_forms.execute_project_step") as execute:
            result = admin_page(req, Event())
            execute.assert_not_called()
        commands = [c for r in result.rows for c in r.commands]
        self.assertEqual(commands, ["inspect_project", "assistant_import"])
        self.assertEqual(admin_options(req, result.rows[3], "", "alice"), [])


    def test_mobile_automatic_plan_uses_shared_adapter_and_one_confirmation(self):
        from admin_forms import admin_page, automatic_setup_inputs
        from launchpad_desktop.project_assistant import PackageSetupChoices, PackageSetupPlan, PackagingSource
        from launchpad_desktop.recipe_admin import RecipeOptions, RecipeSettings, CreateRecipe
        from launchpad_desktop.launchpad import RecipeTarget
        from dataclasses import replace
        p = ProjectPlan("alice", "repo", "repo", "repo", "repo")
        archive = "https://api.launchpad.net/devel/~lp-user/+archive/ubuntu/ppa"
        series = "https://api.launchpad.net/devel/ubuntu/noble"
        request = Request("assistant", "lp-user", "setup_options", lp_account="lp-user", plan=p,
                          setup_preferred=(archive, ("noble",), "main"))
        cancel = Event()
        choices = PackageSetupChoices("main", ("main",), False,
            RecipeOptions((RecipeTarget("ppa", archive),), (RecipeTarget("noble", series),)))
        with patch("admin_forms.package_setup_choices", return_value=choices):
            config = admin_page(request, cancel).rows[0]
        values = {spec["key"]: spec["value"] for spec in form_fields(config, "assistant_setup_review")}
        plan, payload = automatic_setup_inputs(config, json.dumps(values))
        self.assertEqual(plan, p)
        self.assertEqual(payload[4:6], (archive, (series,)))
        setup = PackageSetupPlan("lp-user", p, PackagingSource("alice/repo", "main", "a"*40, "repo", "1", ()),
                                 ("repo", "repo", ""), "", "", "",
                                 CreateRecipe("repo", recipe_template("lp-user", p, "main"), archive,
                                              RecipeSettings("", False, (series,))),
                                 "ppa", ((series, "noble"),), False)
        review_request = replace(request, view="setup_review", setup_inputs=payload)
        with patch("admin_forms.review_package_setup", return_value=setup) as review, \
                patch("admin_forms.start_package_setup", return_value=SimpleNamespace(message="waiting")) as start:
            entry = admin_page(review_request, cancel).rows[0]
            from launchpad_desktop.packaging_templates import preferred_sources, DEFAULT_SOURCES
            review.assert_called_once_with("lp-user", p, *payload, cancel,
                                           template_owners=preferred_sources(DEFAULT_SOURCES))
            start.assert_not_called()
            self.assertIn("alice/repo", entry.target)
            self.assertEqual(admin_options(review_request, entry, "", "alice"), [])
            self.assertEqual(execute_admin(review_request, entry, "assistant_setup_confirm", "lp-user", "", cancel, "cache"), "waiting")
            start.assert_called_once_with("lp-user", setup, "cache", cancel)


    def test_setup_progress_projection_keeps_uncertain_import_distinct(self):
        from admin_forms import setup_job_data, setup_jobs_page
        from launchpad_desktop.project_assistant import PackageSetupJob, PackageSetupProgress
        progress = PackageSetupProgress("job", "unconfirmed", "Import pending", (
            ("project", "confirmed", "https://api.launchpad.net/devel/project"),
            ("import", "unconfirmed", ""),
            ("import_ref", "pending", ""),
            ("recipe", "pending", ""),
            ("build:noble", "pending", ""),
        ))
        job = PackageSetupJob("alice/repo", "main", "https://api.launchpad.net/devel/~lp-user/+archive/ubuntu/ppa", progress)
        entry = setup_jobs_page("lp-user", (job,)).rows[0]
        data = setup_job_data(entry)
        self.assertEqual((data["done"], data["total"], data["state"]), (1, 5, "unconfirmed"))
        self.assertEqual(data["archive"], "ppa")
        self.assertEqual([step["state"] for step in data["steps"]],
                         ["confirmed", "unconfirmed", "pending", "pending", "pending"])
        self.assertEqual(setup_job_data(AdminRow(("Other",))), {})
        from dataclasses import replace
        receipt = replace(progress, steps=(("build:noble", "accepted · Needs building", "build"),))
        data = setup_job_data(setup_jobs_page("lp-user", (replace(job, progress=receipt),)).rows[0])
        self.assertEqual(data["steps"][0]["detail"], "Needs building")
        self.assertEqual(data["steps"][0]["state"], "accepted")


    def test_saved_sync_commit_opens_recipe_review_only(self):
        from admin_forms import setup_job_data, setup_jobs_page
        from remote_views import Request, child_requests, command_options
        from launchpad_desktop.packaging_draft import PackagingDraft
        from launchpad_desktop.project_assistant import PackageSetupJob, PackageSetupProgress
        draft = PackagingDraft("owner/repo", "main", "a"*40, "", "", (), "", (), None,
                               sync_target="ppa", sync_series=("noble",), sync_version="1-1")
        progress = PackageSetupProgress("job", "complete", "Commit confirmed", (("sync-commit", "confirmed", "commit"),))
        job = PackageSetupJob(draft.repository, draft.branch, draft.sync_target, progress,
                              sync_commit=(draft, "a"*40))
        request = Request("account", "lp-user", "setup_jobs", lp_account="lp-user", github_account="actor")
        row = setup_jobs_page("lp-user", (job,)).rows[0]
        self.assertTrue(setup_job_data(row)["syncCommit"])
        self.assertEqual(command_options(request, row, "lp-user", "actor"), [])
        actions = child_requests(request, row)
        self.assertEqual(tuple(actions), ("sync_recipes",))
        self.assertEqual(actions["sync_recipes"].adoption_receipt, ("a"*40, draft))
        self.assertEqual(actions["sync_recipes"].value, "lp-user")


    def test_mobile_sync_merge_preserves_manual_edits_and_incoming_precedence(self):
        from admin_forms import sync_comparison_page, edit_sync_context, prepare_sync_inputs
        from launchpad_desktop.packaging_draft import SyncFile
        files = (
            SyncFile("debian/control", ("old", "100644"), ("local", "100644"), ("incoming", "100644"), "conflict"),
            SyncFile("debian/rules", ("old", "100755"), ("old", "100755"), ("new", "100755"), "donor-update"),
            SyncFile("debian/obsolete", ("old", "100644"), ("old", "100644"), (None, None), "donor-delete"),
            SyncFile("debian/changelog", ("old", "100644"), ("local", "100644"), ("incoming", "100644"), "conflict"),
        )
        comparison = SimpleNamespace(repository="owner/repo", branch="main", report="review", files=files)
        page = sync_comparison_page(comparison, "ppa", ("noble",))
        self.assertEqual(len(page.rows), 3)
        file_row = page.rows[1]
        self.assertEqual(form_fields(file_row, "assistant_edit_sync")[0]["value"], "local")
        request = Request("assistant", "lp-user", "setup_sync_compare", lp_account="lp-user")
        self.assertEqual(admin_options(request, file_row, "", ""), ["assistant_edit_sync"])
        context = edit_sync_context(file_row, json.dumps(dict(text="merged\n", discard=False)))
        page = sync_comparison_page(*context)
        self.assertEqual(form_fields(page.rows[1], "assistant_edit_sync")[0]["value"], "merged\n")
        values = dict(selected=["debian/rules"], author="Name <example@example.invalid>", version="")
        payload = prepare_sync_inputs(page.rows[0], json.dumps(values))
        self.assertEqual(payload[1], ("debian/rules",))
        self.assertEqual(payload[2], (("debian/control", "merged\n"),))
        values["selected"].append("debian/control")
        self.assertEqual(prepare_sync_inputs(page.rows[0], json.dumps(values))[2], ())
        context = edit_sync_context(page.rows[1], json.dumps(dict(text="merged\n", discard=True)))
        self.assertEqual(context[-1], ())
        with self.assertRaises(ValueError):
            edit_sync_context(page.rows[1], json.dumps(dict(text="bad\x00", discard=False)))


    def test_mobile_opaque_sync_entries_remain_selectable_not_text_editable(self):
        from admin_forms import sync_comparison_page, prepare_sync_inputs
        from launchpad_desktop.packaging_draft import SyncFile
        files = (
            SyncFile("debian/logo", (b"a", "100644"), (b"a", "100644"), (b"b", "100644"), "donor-update"),
            SyncFile("debian/link", ("a", "120000"), ("local", "120000"), ("b", "120000"), "conflict"),
        )
        comparison = SimpleNamespace(repository="owner/repo", branch="main", report="review", files=files)
        page = sync_comparison_page(comparison, "ppa", ("noble",))
        self.assertEqual(len(page.rows), 3)
        self.assertEqual(page.rows[1].commands, ())
        self.assertEqual(page.rows[2].commands, ())
        payload = prepare_sync_inputs(page.rows[0], json.dumps(dict(
            selected=["debian/logo", "debian/link"], author="Name <example@example.invalid>", version="")))
        self.assertEqual(set(payload[1]), {"debian/logo", "debian/link"})

    def test_mobile_adoption_patch_edit_uses_shared_review_without_commit(self):
        from admin_forms import adopted_draft_page, adoption_edit_inputs, admin_page
        from launchpad_desktop.packaging_draft import DraftFile
        from dataclasses import replace
        draft = SimpleNamespace(setup=SimpleNamespace(account="lp-user"), request=("reviewed",),
            files=(DraftFile("debian/patches/fix.patch", None, "old patch", "100644"),
                   DraftFile("debian/control", None, "control", "100644")),
            diff="old diff", quilt_evidence=("old evidence",))
        with patch("admin_forms.package_setup_summary", return_value="summary"), \
             patch("launchpad_desktop.packaging_draft.revise_adoption") as review, \
             patch("launchpad_desktop.git_discovery.commit_packaging_draft") as commit:
            page = adopted_draft_page(draft, ("note",))
            self.assertEqual(len(page.rows), 2)
            self.assertEqual(page.rows[0].commands, ("assistant_commit_adoption",))
            item = page.rows[1]
            self.assertEqual(form_fields(item, "assistant_edit_adoption")[0]["value"], "old patch")
            request = Request("assistant", "lp-user", "setup_adoption", lp_account="lp-user", github_account="actor")
            self.assertEqual(admin_options(request, item, "lp-user", "actor"), ["assistant_edit_adoption"])
            context = adoption_edit_inputs(item, json.dumps(dict(text="new patch")))
            self.assertEqual(context, (draft, ("note",), "debian/patches/fix.patch", "new patch"))
            changed = SimpleNamespace(**vars(draft))
            changed.files = (replace(draft.files[0], after="new patch"), draft.files[1])
            changed.diff = "reviewed diff"
            review.return_value = changed
            stop = Event()
            result = admin_page(replace(request, adoption_revision=context), stop)
            review.assert_called_once_with(draft, "debian/patches/fix.patch", "new patch", stop)
            self.assertEqual(result.rows[0].reviewed, changed)
            self.assertEqual(form_fields(result.rows[1], "assistant_edit_adoption")[0]["value"], "new patch")
            commit.assert_not_called()
            with self.assertRaises(ValueError):
                adoption_edit_inputs(item, json.dumps(dict(text="")))
