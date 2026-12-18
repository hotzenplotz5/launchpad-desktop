"""Public mobile request dispatch and bounded, cancellable navigation."""
import unittest
from threading import Event
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtCore import QUrl
from unittest.mock import patch

from launchpad_desktop.launchpad import Cancelled, DetailPage, DetailRow, LogPreview, SourcePage, SourcePublication
from remote_views import Request, read_page, child_requests, filtered_request, export_log, _copy_document, display_label, display_state


class PackagingRepairCommandTests(unittest.TestCase):
    def test_only_reviewed_row_and_current_github_actor_offer_commit(self):
        from launchpad_desktop.package_refresh import PackagingRepair, PackagingRepairRow
        from remote_views import command_options, execute_command
        repair = PackagingRepair("team/demo", "stable", "a"*40, "b"*40, "old", "new", "diff", "id")
        row = PackagingRepairRow(("Reviewed repair target", "diff", ""), reviewed=repair)
        request = Request("build", "build/1", "packaging_analysis", github_account="actor")
        self.assertEqual(command_options(request, row, "", "actor"), ["commit_packaging_repair"])
        self.assertEqual(command_options(request, row, "", "other"), [])
        self.assertEqual(command_options(request, DetailRow(row.cells), "", "actor"), [])
        event = Event()
        link = "https://github.com/team/demo/commit/" + "c"*40
        with patch("launchpad_desktop.git_discovery.commit_packaging_repair", return_value=link) as write:
            receipt = execute_command(request, row, "commit_packaging_repair", "actor", "", "", event)
            self.assertEqual(receipt.link, link)
            self.assertEqual(receipt.repair, repair)
            write.assert_called_once_with("actor", repair, event)


class RepairFollowupCommandTests(unittest.TestCase):
    def test_exact_receipt_and_launchpad_actor_own_followup_action(self):
        from launchpad_desktop.package_refresh import PackagingRepair, RepairReceipt, RepairFollowupRow, RefreshTarget
        from remote_views import command_options, execute_command
        repair = PackagingRepair("team/demo", "stable", "a"*40, "b"*40, "old", "new", "diff", "id",
                                 "repo", "recipe", "team", "text", "import", "ppa", "series")
        receipt = RepairReceipt(repair, "c"*40)
        target = RefreshTarget("team/demo", "repo", "recipe", "demo", "text", "import", "stable",
                               receipt.commit, "b"*40, "ppa", "series", "import_available")
        row = RepairFollowupRow(("Reviewed repair build target", "target", ""), receipt=receipt, reviewed=target)
        request = Request("build", "build/1", "repair_followup", lp_account="alice", repair_receipt=receipt)
        self.assertEqual(command_options(request, row, "alice", ""), ["advance_repair_followup"])
        self.assertEqual(command_options(request, row, "bob", ""), [])
        self.assertEqual(command_options(request, DetailRow(row.cells), "alice", ""), [])
        event = Event()
        with patch("remote_views.repair_followup_page", return_value="page") as read:
            self.assertEqual(read_page(request, event), "page")
            read.assert_called_once_with(receipt, event, cache=None)
        with patch("remote_views.advance_repair_followup", return_value="requested") as write:
            self.assertEqual(execute_command(request, row, "advance_repair_followup", "alice", "", "", event), "requested")
            write.assert_called_once_with("alice", row, event, cache=None)


class ExistingRepairSourceTests(unittest.TestCase):
    def test_existing_fix_registers_exact_job_before_any_remote_write(self):
        from launchpad_desktop.package_refresh import PackagingRepair, RepairExistingSourceRow, RecipeBranchUpdate
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.project_assistant import package_setup_jobs
        from remote_views import command_options, execute_command
        from dataclasses import replace
        old_text = "lp:~team/demo/+git/demo stable\n"
        new_text = old_text.replace(" stable", " main")
        p = PackagingRepair("team/demo", "main", "a"*40, "b"*40, "", "", "", "id",
                            "repo", "recipe", "team", new_text, "import", "ppa", "noble")
        update = RecipeBranchUpdate("stable", "a"*40, old_text, ("noble",), True, "1", "c"*40)
        request = Request("build", "build/1", "packaging_analysis", lp_account="alice", github_account="actor")
        with TemporaryDirectory() as tmp, \
                patch("launchpad_desktop.package_refresh.repair_followup_page") as read, \
                patch("launchpad_desktop.package_refresh.apply_recipe_branch_update") as write, \
                patch("launchpad_desktop.git_discovery.commit_packaging_repair") as commit:
            cancel = Event()
            path = Path(tmp) / "cache.sqlite"
            cache = Cache(path)
            row = RepairExistingSourceRow(("Existing fix", "evidence", ""), reviewed=p)
            self.assertEqual(command_options(request, row, "alice", "actor"), ["use_existing_repair"])
            self.assertEqual(command_options(request, row, "alice", "other"), [])
            receipt = execute_command(request, row, "use_existing_repair", "alice", "", "", cancel, cache)
            self.assertEqual(receipt.commit, p.head)
            row = replace(row, reviewed=replace(p, recipe_update=update))
            receipt = execute_command(request, row, "use_existing_repair", "alice", "", "", cancel, cache)
            jobs = package_setup_jobs("alice", Cache(path))
            self.assertEqual(len(jobs), 2)
            branch_job = next(j for j in jobs if j.repair_receipt.repair.recipe_update)
            self.assertEqual(branch_job.repair_receipt.commit, receipt.commit)
            self.assertEqual(branch_job.repair_actor, "actor")
            self.assertEqual(branch_job.progress.steps[0], ("repair-recipe", "pending", ""))
            self.assertEqual(package_setup_jobs("other", Cache(path)), ())
            read.assert_not_called()
            write.assert_not_called()
            commit.assert_not_called()


class MobileChainWorkflowTests(unittest.TestCase):
    def test_persisted_active_plan_does_not_restore_auto_execution(self):
        from remote_views import RemoteViews
        from launchpad_desktop.chain_execution import load_execution, save_execution
        from unittest.mock import Mock
        import json
        settings = Mock()
        stored = {}
        settings.value.side_effect = lambda key, default="", **kw: stored.get(key, default)
        settings.setValue.side_effect = lambda key, value: stored.__setitem__(key, value)
        workspace = Mock(account="alice", settings=settings)
        with patch.object(RemoteViews, "_sync_memberships"):
            remote = RemoteViews(workspace)
        raw = json.dumps({"schema": 1, "steps": []})
        settings.setValue(remote._chain_key(), raw)
        value = load_execution(settings, "alice", raw)
        value["phase"] = "active"
        save_execution(settings, "alice", value)
        with patch.object(remote, "_run_chain_read") as read:
            self.assertFalse(remote._poll_chain())
            read.assert_not_called()
            remote._chain_auto = ("alice", "old-actor", raw)
            self.assertFalse(remote._poll_chain())
            self.assertIsNone(remote._chain_auto)
            read.assert_not_called()

    def test_chain_confirmation_is_revision_and_target_bound(self):
        from remote_views import RemoteViews
        from unittest.mock import Mock
        import json
        settings = Mock()
        stored = {}
        settings.value.side_effect = lambda key, default="", **kw: stored.get(key, default)
        settings.setValue.side_effect = lambda key, value: stored.__setitem__(key, value)
        workspace = Mock(account="alice", settings=settings, language="de")
        with patch.object(RemoteViews, "_sync_memberships"):
            remote = RemoteViews(workspace, cache=Mock())
        raw = json.dumps({"schema": 1, "steps": [{"name": "demo", "github": "owner/demo",
            "repository": "repo", "recipe": "recipe", "archive": "ppa", "series": "noble",
            "sha": "a"*40, "branch": "main", "identity": "b"*64, "layer": 1, "needs": [], "unresolved": 0}]})
        settings.setValue(remote._chain_key(), raw)
        with patch.object(remote, "_actors", return_value=("alice", "actor")), \
                patch.object(remote, "_poll_chain", return_value=False) as poll:
            remote._request = remote._chain_request(raw)
            revision = remote._revision
            text = remote.chainActionText("auto", -1, revision)
            self.assertIn("a"*40, text)
            self.assertFalse(remote.runChainAction("auto", -1, revision+1, text))
            self.assertFalse(remote.runChainAction("auto", -1, revision, "changed"))
            poll.assert_not_called()
            self.assertTrue(remote.runChainAction("auto", -1, revision, text))
            self.assertTrue(remote.chainAutomatic)
            self.assertTrue(remote.pauseChainAutomatic())
            self.assertFalse(remote.chainAutomatic)


class MobileDebianEditorTests(unittest.TestCase):
    def test_quilt_series_controls_and_new_patch_are_local_and_lossless(self):
        import json
        from unittest.mock import Mock
        from remote_views import RemoteViews, debian_editor_page
        from launchpad_desktop.package_refresh import RefreshTarget
        from launchpad_desktop.packaging_draft import DebianEditorSource, DraftFile
        target = RefreshTarget("alice/plugin", "repo", "recipe", "plugin", "text", "import", "main",
                               "a"*40, "a"*40, "ppa", "noble", "package_current", recipe_check="base_target_confirmed")
        series = "# order\na.patch -p1\n# retain\nb.patch\n"
        snapshot = DebianEditorSource(target, "repo-id", "b"*40, tuple(
            DraftFile("debian/patches/" + name, text, text, "100644") for name, text in
            (("series", series), ("a.patch", "a\n"), ("b.patch", "b\n"), ("c.patch", "c\n"))))
        workspace = Mock(account="alice")
        auth = Mock(launchpadAccount="", githubAccount="actor")
        with patch.object(RemoteViews, "_sync_memberships"):
            remote = RemoteViews(workspace, auth=auth)
        remote._request = Request("github", target.github, "debian_editor", lp_account="alice",
                                  github_account="actor", editor_target=target, editor_snapshot=snapshot)
        remote._page = debian_editor_page(snapshot)
        def run(action, values, index=1):
            return remote.runCommand(index, action, remote.revision, "", json.dumps(values))
        def current():
            return dict(remote._request.editor_edits)
        with patch("launchpad_desktop.git_discovery.commit_packaging_repair") as write:
            self.assertTrue(run("debian_quilt_change", {"entry": "3", "operation": "up"}))
            self.assertEqual(current()["debian/patches/series"], "# order\nb.patch\n# retain\na.patch -p1\n")
            self.assertTrue(run("debian_quilt_change", {"entry": "3", "operation": "toggle"}))
            self.assertIn("# launchpad-app-disabled: a.patch -p1", current()["debian/patches/series"])
            self.assertTrue(run("debian_quilt_add", {"name": "c.patch"}))
            self.assertTrue(current()["debian/patches/series"].endswith("c.patch\n"))
            self.assertFalse(run("debian_quilt_new", {"name": "a.patch", "text": "duplicate"}))
            self.assertTrue(run("debian_quilt_new", {"name": "new.diff", "text": "@@ -1 +1 @@\n-a\n+b"}))
            self.assertEqual(current()["debian/patches/new.diff"], "@@ -1 +1 @@\n-a\n+b\n")
            self.assertTrue(current()["debian/patches/series"].endswith("new.diff\n"))
            new_index = next(i for i, row in enumerate(remote._page.rows) if row.path == "debian/patches/new.diff")
            self.assertTrue(run("debian_edit_file", {"text": "edited\n", "discard": False}, new_index))
            self.assertEqual(current()["debian/patches/new.diff"], "edited\n")
            self.assertTrue(run("debian_edit_file", {"text": "", "discard": True}, new_index))
            self.assertNotIn("debian/patches/new.diff", current())
            self.assertNotIn("new.diff", current()["debian/patches/series"])
            self.assertTrue(run("debian_edit_file", {"text": "", "discard": True}))
            self.assertEqual(current(), {})
            write.assert_not_called()

    def test_multi_file_draft_and_review_reuse_existing_owner(self):
        import json
        from dataclasses import replace
        from unittest.mock import Mock
        from remote_views import RemoteViews, debian_editor_page, command_options
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow, PackagingRepair, PackagingRepairRow
        from launchpad_desktop.packaging_draft import DebianEditorSource, DraftFile, PackagingDraft
        target = RefreshTarget("alice/plugin", "repo", "recipe", "plugin", "text", "import", "main",
                               "a"*40, "a"*40, "ppa", "noble", "package_current", recipe_check="base_target_confirmed")
        snapshot = DebianEditorSource(target, "repo-id", "b"*40,
            (DraftFile("debian/control", "Source: plugin\n", "Source: plugin\n", "100644"),
             DraftFile("debian/rules", "#!/bin/sh\n", "#!/bin/sh\n", "100755")))
        cancel = Event()
        request = Request("github", target.github, "debian_editor", lp_account="alice",
                          github_account="actor", editor_target=target)
        with patch("launchpad_desktop.packaging_draft.read_debian_editor", return_value=snapshot) as read:
            page = read_page(request, cancel)
            read.assert_called_once_with(target, cancel)
        self.assertEqual(page.snapshot, snapshot)
        request = replace(request, editor_snapshot=snapshot)
        workspace = Mock(account="alice")
        auth = Mock(launchpadAccount="", githubAccount="actor")
        with patch.object(RemoteViews, "_sync_memberships"):
            remote = RemoteViews(workspace, auth=auth)
        remote._request = request
        remote._page = page
        self.assertEqual(command_options(request, page.rows[0], "", "actor"), [])
        self.assertEqual(remote.commandFields(1, "debian_edit_file", remote.revision)[0]["value"], "Source: plugin\n")
        self.assertTrue(remote.runCommand(1, "debian_edit_file", remote.revision, "",
                          json.dumps({"text": "Source: plugin\nBuild-Depends: debhelper\n", "discard": False})))
        self.assertTrue(remote.runCommand(2, "debian_edit_file", remote.revision, "",
                          json.dumps({"text": "#!/bin/sh\n# test\n", "discard": False})))
        self.assertEqual(len(remote._request.editor_edits), 2)
        self.assertEqual(len(remote._history), 0)
        self.assertIn("Build-Depends: debhelper", remote._page.summary)
        self.assertIn("Local draft – not published", remote._page.summary)
        self.assertIn("Published / Veröffentlicht: —", remote._page.summary)
        self.assertIn("+Build-Depends: debhelper", remote.debianLocalDiff(1, remote.revision))
        self.assertEqual(remote.debianLocalDiff(1, remote.revision - 1), "")
        self.assertEqual(remote.debianLocalDiff(0, remote.revision), "")
        self.assertEqual(command_options(remote._request, remote._page.rows[0], "", "actor"), ["debian_review"])
        self.assertEqual(command_options(remote._request, remote._page.rows[0], "", "other"), [])
        edited = remote._request
        with patch.object(remote, "_submit") as submit:
            self.assertTrue(remote.runCommand(0, "debian_review", remote.revision, "", ""))
            review_request = submit.call_args.args[0]
            self.assertEqual(review_request.editor_edits, edited.editor_edits)
            self.assertEqual(remote._history[-1], edited)
        draft = PackagingDraft(target.github, target.branch, target.github_sha, "repo-id", snapshot.tree,
                               (), "review diff", (), None, quilt_evidence=("Quilt checked",))
        repair = PackagingRepair(target.github, target.branch, target.github_sha, target.github_sha,
                                  "", "", draft.diff, "repo-id", draft=draft, recipe=target.recipe)
        with patch("launchpad_desktop.packaging_draft.prepare_debian_editor", return_value=repair) as review, \
             patch("launchpad_desktop.git_discovery.commit_packaging_repair") as write:
            reviewed = read_page(review_request, cancel)
            review.assert_called_once_with(snapshot, edited.editor_edits, cancel)
            self.assertIsInstance(reviewed.rows[0], PackagingRepairRow)
            self.assertEqual(reviewed.rows[0].reviewed, repair)
            self.assertIn("Quilt checked", reviewed.rows[0].action_steps[0])
            self.assertEqual(command_options(review_request, reviewed.rows[0], "", "actor"), ["commit_packaging_repair"])
            write.assert_not_called()
        remote._history.clear()
        self.assertTrue(remote.runCommand(2, "debian_edit_file", remote.revision, "",
                          json.dumps({"text": "", "discard": True})))
        self.assertEqual(len(remote._request.editor_edits), 1)
        self.assertEqual(read_page(remote._request, cancel), remote._page)
        # Exact reviewed package-status target, not a guessed repository.
        remote._request = Request("recipe", target.recipe, "team_package_status", lp_account="alice")
        remote._page = DetailPage("Package", (), (RefreshRow(("plugin",), reviewed=target),), 0, False)
        with patch.object(remote, "_submit") as submit:
            self.assertTrue(remote.follow(0, "debian_editor", remote.revision))
            opened = submit.call_args.args[0]
            self.assertEqual((opened.editor_target, opened.github_account), (target, "actor"))


class MobilePullActionTests(unittest.TestCase):
    def test_reviewed_pr_actions_reuse_shared_writer_and_exact_diff_line(self):
        import json
        from dataclasses import replace
        from remote_views import command_options, execute_command, pull_result_page, child_requests
        from launchpad_desktop.git_discovery import GitHubSourcePage, pull_diff_lines
        head, identity = "a" * 40, "7@" + "b" * 40 + ":" + "c" * 40
        detail = GitHubSourcePage("up/plugin", head, "pull_detail", identity, text="PR details")
        request = Request("github", "up/plugin", "pull_detail", source_path="7", github_account="actor")
        row = pull_result_page(detail).rows[0]
        self.assertEqual(command_options(request, row, "", "actor"), ["pull_comment", "pull_review", "pull_merge"])
        self.assertEqual(command_options(request, row, "", "other"), [])
        self.assertEqual(command_options(replace(request, source_path="8"), row, "", "actor"), [])
        self.assertEqual(command_options(request, DetailRow(row.cells), "", "actor"), [])
        cancelled = Event()
        for action, payload, expected in (
                ("comment", {"body": "Hello"}, ("Hello",)),
                ("review", {"event": "REQUEST_CHANGES", "body": "Please fix"}, ("REQUEST_CHANGES", "Please fix")),
                ("merge", {"method": "squash"}, ("squash",))):
            with patch("launchpad_desktop.git_discovery.write_github_pull", return_value=detail) as writer:
                self.assertEqual(execute_command(request, row, "pull_" + action, "actor", "", json.dumps(payload), cancelled), detail)
                writer.assert_called_once_with("up/plugin", head, identity, "actor", action, expected, cancelled)
                with self.assertRaises(ValueError):
                    execute_command(request, row, "pull_" + action, "other", "", json.dumps(payload), cancelled)
                self.assertEqual(writer.call_count, 1)
        files_request = replace(child_requests(request, row)["pull_files"], github_account="actor", offset=50)
        diff = "@@ -1 +1 @@\n-old\n+new"
        files = GitHubSourcePage("up/plugin", head, "pull_files", identity,
                                 (("debian/rules", "modified", diff), ("binary", "modified", "")), offset=50)
        file_row, binary = pull_result_page(files).rows
        self.assertEqual(command_options(files_request, file_row, "", "actor"), ["pull_inline_comment"])
        self.assertEqual(command_options(files_request, binary, "", "actor"), [])
        self.assertEqual(command_options(replace(files_request, offset=0), file_row, "", "actor"), [])
        with patch("launchpad_desktop.git_discovery.write_github_pull", return_value=detail) as writer:
            execute_command(files_request, file_row, "pull_inline_comment", "actor", "",
                            json.dumps({"anchor": "1", "body": "Why?"}), cancelled)
            writer.assert_called_once_with("up/plugin", head, identity, "actor", "inline",
                ("debian/rules", 50, *pull_diff_lines(diff)[1], "Why?"), cancelled)
            with self.assertRaises(ValueError):
                execute_command(files_request, file_row, "pull_inline_comment", "actor", "",
                                json.dumps({"anchor": "999", "body": "Why?"}), cancelled)
            self.assertEqual(writer.call_count, 1)

    def test_confirmed_result_navigation_preserves_actor_and_pr_identity(self):
        from unittest.mock import Mock
        from remote_views import RemoteViews, pull_result_page
        from launchpad_desktop.git_discovery import GitHubSourcePage
        head, identity = "a" * 40, "7@" + "b" * 40 + ":" + "c" * 40
        auth = Mock(launchpadAccount="", githubAccount="actor")
        with patch.object(RemoteViews, "_sync_memberships"):
            remote = RemoteViews(Mock(), auth=auth)
        request = Request("github", "up/plugin", "pull_detail", source_path="7", github_account="actor")
        result = GitHubSourcePage("up/plugin", head, "pull_detail", identity, text="Confirmed details")
        remote._request = request
        row = pull_result_page(result).rows[0]
        remote._page = pull_result_page(result)
        job = Mock(command="pull_review", actor="actor", request=request, row=row, pull_result=result, repair_receipt=None)
        remote._command = job
        with patch.object(remote, "_submit") as submit:
            remote._command_received(job, "Confirmed", True)
            target = submit.call_args.args[0]
            self.assertEqual((target.view, target.source_path, target.github_head), ("pull_detail", identity, head))
            self.assertEqual(submit.call_args.kwargs["initial_page"].rows[0].identity, identity)
            self.assertEqual(remote._history, [])
            submit.reset_mock()
            auth.githubAccount = "different"
            remote._command_received(job, "Confirmed", True)
            submit.assert_not_called()
        remote._command = None


class TemplateSearchNavigationTests(unittest.TestCase):
    def test_setup_command_captures_settings_and_exposes_empty_search_link(self):
        import json
        from dataclasses import replace
        from unittest.mock import Mock
        from admin_forms import AdminRow, AutomaticSetupReview, adoption_result_page, form_fields
        from launchpad_desktop.project_assistant import ProjectPlan, PackageSetupChoices
        from launchpad_desktop.recipe_admin import RecipeOptions
        from launchpad_desktop.launchpad import RecipeTarget
        from launchpad_desktop.packaging_templates import TemplateSearch
        from remote_views import RemoteViews
        workspace = Mock(account="alice")
        stored = {"packaging/template_sources": "alice/daily", "packaging/github_template_sources": "alice/plugin"}
        workspace.settings.value.side_effect = lambda key, default=None, **kw: stored.get(key, default)
        with patch.object(RemoteViews, "_sync_memberships"):
            remote = RemoteViews(workspace)
        plan = ProjectPlan("alice", "plugin", "plugin", "plugin", "plugin")
        archive = "https://api.launchpad.net/devel/~alice/+archive/ubuntu/daily"
        series = "https://api.launchpad.net/devel/ubuntu/noble"
        choices = PackageSetupChoices("main", ("main",), False,
            RecipeOptions((RecipeTarget("daily", archive),), (RecipeTarget("noble", series),)))
        row = AdminRow(("Configuration",), reviewed=AutomaticSetupReview(plan, choices, (archive, (series,), "main")),
                       commands=("assistant_setup_review",), target=plan.full_name)
        remote._request = Request("assistant", "alice", "setup_options", lp_account="alice", plan=plan)
        remote._page = DetailPage("Configuration", (), (row,), 0, False)
        values = {f["key"]: f["value"] for f in form_fields(row, "assistant_setup_review")}
        self.assertEqual(remote.templateSearchUrl, "")
        with patch.object(remote, "_submit") as submit:
            self.assertTrue(remote.runCommand(0, "assistant_setup_review", remote.revision, "", json.dumps(values)))
            request = submit.call_args.args[0]
            self.assertEqual((request.template_sources, request.github_template_sources), ("alice/daily", "alice/plugin"))
        stored["packaging/template_sources"] = ""
        self.assertEqual(request.template_sources, "alice/daily")
        url = "https://launchpad.net/ubuntu/+ppas?name_filter=plugin"
        remote._request = request
        remote._page = adoption_result_page(TemplateSearch((), 0, True, url))
        self.assertEqual(remote.templateSearchUrl, url)
        self.assertEqual(remote._page.rows, ())
        remote._request = replace(request, view="setup_options")
        self.assertEqual(remote.templateSearchUrl, "")


class BranchPackageSetupTests(unittest.TestCase):
    def test_explicit_branch_wins_over_project_defaults_without_losing_other_preferences(self):
        from unittest.mock import Mock
        from remote_views import RemoteViews
        workspace = Mock(account="alice")
        workspace.repository_profile.return_value.projects = ("plugin",)
        with patch.object(RemoteViews, "_sync_memberships"):
            remote = RemoteViews(workspace)
        row = DetailRow(("alice/plugin",), github_name="alice/plugin",
                        github_clone_url="https://github.com/alice/plugin.git")
        source = Request("github_owner", "alice", "repositories", lp_account="alice",
                         repository_scope="project:profile")
        from dataclasses import replace
        request = replace(child_requests(source, row)["branches"], lp_account="alice")
        remote._request = request
        remote._page = DetailPage("Branches", (), (DetailRow(("feature/test", "a" * 40)),), 0, False)
        with patch("launchpad_desktop.project_profiles.load_package_expectations", return_value=()), \
                patch("launchpad_desktop.package_overview.project_assistant_defaults",
                      return_value=("plugin-daily", "alice/daily", ("noble",), "main")), \
                patch.object(remote, "_submit") as submit:
            self.assertTrue(remote.openAutomaticSetup(0, remote.revision))
            target = submit.call_args.args[0]
            self.assertEqual(target.setup_preferred, ("alice/daily", ("noble",), "feature/test"))
            self.assertEqual(target.plan.recipe_name, "plugin-daily")
            self.assertFalse(target.resume_setup)
            remote._request = source
            remote._page = DetailPage("Repositories", (), (row,), 0, False)
            self.assertTrue(remote.openAutomaticSetup(0, remote.revision))
            target = submit.call_args.args[0]
            self.assertEqual(target.setup_preferred, ("alice/daily", ("noble",), "main"))
            self.assertTrue(target.resume_setup)


class PublicReadTests(unittest.TestCase):
    def test_team_and_organization_navigation_uses_exact_owner(self):
        cancel = Event()
        team = DetailRow(("team", "Team"), project_name="team")
        children = child_requests(Request("account", "alice", "teams"), team)
        self.assertEqual(children["team_repositories"].value, "team")
        self.assertEqual(children["team_archives"].value, "team")
        org = child_requests(Request("github_owner", "alice", "organizations"), team)["organization_repositories"]
        from dataclasses import replace
        org = replace(org, github_account="alice")
        with patch("remote_views.github_repositories") as reader:
            read_page(org, cancel)
            reader.assert_called_once_with("team", 0, cancel, organization_actor="alice")

    def test_team_recipe_status_uses_team_owner_not_personal_actor(self):
        cancel = Event()
        row = DetailRow(("plugin",), recipe_link="team-recipe")
        personal = Request("account", "alice", "recipes", lp_account="alice")
        team = Request("account", "team", "recipes", lp_account="alice")
        self.assertNotIn("team_package_status", child_requests(personal, row))
        target = child_requests(team, row)["team_package_status"]
        self.assertEqual(target.package_owner, "team")
        with patch("remote_views.team_recipe_status") as reader:
            read_page(target, cancel)
            reader.assert_called_once_with("team", "team-recipe", cancel, cache=None)

    def test_ppa_links_status_targets_exact_observed_archive_not_local_plan(self):
        event = Event()
        archive = "https://api.launchpad.net/devel/~team/+archive/ubuntu/daily"
        recipe = "https://api.launchpad.net/devel/~team/+recipe/demo"
        request = Request("ppa", "team/daily", "ppa_repository_links", lp_account="alice")
        planned = DetailRow(("owner/demo",), github_name="owner/demo")
        wrong = DetailRow(("owner/demo",), recipe_link=recipe, archive_link=archive + "-other")
        self.assertNotIn("team_package_status", child_requests(request, planned))
        self.assertNotIn("team_package_status", child_requests(request, wrong))
        observed = DetailRow(("owner/demo",), recipe_link=recipe, archive_link=archive)
        target = child_requests(request, observed)["team_package_status"]
        self.assertEqual((target.value, target.package_owner, target.expected_archive), (recipe, "team", archive))
        with patch("remote_views.team_recipe_status") as reader:
            read_page(target, event)
            reader.assert_called_once_with("team", recipe, event, cache=None, expected_archive=archive)

    def test_team_package_list_and_comparison_keep_recipe_identity(self):
        cancel = Event()
        team = Request("account", "team", "team_packages", lp_account="alice", package_owner="team")
        page = DetailPage("Recipes", ("Recipe",), (DetailRow(("plugin",), recipe_link="team-recipe"),), 0, False)
        with patch("remote_views.list_public_recipes", return_value=page) as reader:
            result = read_page(team, cancel)
            reader.assert_called_once_with("team", 0, cancel)
            self.assertEqual(result.rows, page.rows)
        with patch("remote_views.compare_team_recipe") as reader:
            read_page(Request("recipe", "team-recipe", "team_compare_inline",
                              lp_account="alice", package_owner="team"), cancel)
            reader.assert_called_once_with("team", "team-recipe", cancel, cache=None)

    def test_owner_is_public_and_explicit(self):
        event = Event()
        with patch("remote_views.github_repositories") as reader:
            self.assertIs(read_page(Request("github_owner", "octocat", "repositories", 50), event),
                          reader.return_value)
            reader.assert_called_once_with("octocat", 50, event)

    def test_authenticated_owned_scope_uses_owner_affiliation(self):
        event = Event()
        with patch("remote_views.github_repositories") as reader:
            request = Request("github_owner", "alice", "repositories",
                              github_account="alice", repository_scope="own")
            self.assertIs(read_page(request, event), reader.return_value)
            reader.assert_called_once_with("alice", 0, event, authenticated=True, include_shared=False)

    def test_project_scope_matches_explicit_names_and_owner_wildcards(self):
        event = Event()
        names = ("alice/core", "alice/core-other", "team/plugin", "outside/plugin")
        page = DetailPage("Test", ("Repository",), tuple(
            DetailRow((name,), github_name=name) for name in names), 50, True)
        request = Request("github_owner", "alice", "repositories", 50,
                          github_account="alice", repository_scope="project:abc",
                          repository_refs=("ALICE/core", "team/*"), repository_profile_name="VDR")
        with patch("remote_views.github_repositories", return_value=page) as reader:
            result = read_page(request, event)
            reader.assert_called_once_with("alice", 50, event, authenticated=True, include_shared=True)
        self.assertEqual([row.github_name for row in result.rows], ["alice/core", "team/plugin"])
        self.assertEqual(result.title, "VDR · GitHub")
        self.assertTrue(result.has_next)
        self.assertEqual(result.offset, 50)
        self.assertIn("Weitere Treffer", result.summary)

    def test_exact_project_scope_uses_selected_members(self):
        event = Event()
        request = Request("github_owner", "alice", "repositories",
                          github_account="alice", repository_scope="project:abc",
                          repository_refs=("alice/core", "alice/plugin"), repository_profile_name="VDR")
        with patch("launchpad_desktop.git_discovery.project_repositories") as reader:
            self.assertIs(read_page(request, event), reader.return_value)
            reader.assert_called_once_with("alice", request.repository_refs, 0, event, authenticated=True, name="VDR")

    def test_workflows_never_infer_credentials(self):
        event = Event()
        with patch("remote_views.actions_page") as reader:
            read_page(Request("github", "octocat/Hello-World", "workflows"), event)
            reader.assert_called_once_with("workflows", (None, "octocat/Hello-World"), 0, event)

    def test_ppa_uses_explicit_owner(self):
        event = Event()
        with patch("remote_views.list_public_builds") as reader:
            read_page(Request("ppa", "other/ppa", "builds", 50), event)
            reader.assert_called_once_with("other", "ppa", 50, event, "", "")

    def test_server_filters_preserve_scope_and_reset_page(self):
        request = Request("ppa", "other/ppa", "builds", 50, lp_account="actor")
        filtered = filtered_request(request, " example ", "Failed to build")
        self.assertEqual((filtered.value, filtered.offset, filtered.lp_account), ("other/ppa", 0, "actor"))
        event = Event()
        with patch("remote_views.list_public_builds") as reader:
            read_page(filtered, event)
            reader.assert_called_once_with("other", "ppa", 0, event, "example", "Failed to build")
        from dataclasses import replace
        with patch("remote_views.list_public_builds") as reader:
            read_page(replace(filtered, offset=50), event)
            reader.assert_called_once_with("other", "ppa", 50, event, "example", "Failed to build")
        with self.assertRaises(ValueError):
            filtered_request(request, "", "Published")

    def test_binary_filter_distinguishes_default_published_from_all(self):
        event = Event()
        request = Request("ppa", "other/ppa", "binaries")
        with patch("remote_views.list_binary_publications") as reader:
            read_page(request, event)
            reader.assert_called_once_with("other", "ppa", 0, event, "", "Published")
        with patch("remote_views.list_binary_publications") as reader:
            read_page(filtered_request(request, "example", ""), event)
            reader.assert_called_once_with("other", "ppa", 0, event, "example", "")
        with self.assertRaises(ValueError):
            filtered_request(Request("account", "other", "archives"), "", "")

    def test_archive_has_direct_build_list(self):
        actions = child_requests(Request("account", "other", "archives"), DetailRow(("ppa",)))
        self.assertEqual(actions["builds"], Request("ppa", "other/ppa", "builds"))

    def test_source_page_preserves_rows_and_pagination(self):
        page = SourcePage((SourcePublication("example", "1", "noble", "Release", "Published"),), 50, True, "")
        with patch("remote_views.list_public_sources", return_value=page):
            result = read_page(Request("ppa", "other/ppa", "packages", 50), Event())
        self.assertIsInstance(result, DetailPage)
        self.assertEqual(result.rows[0].cells, ("example", "1", "noble", "Release", "Published"))
        self.assertTrue(result.has_next)
        self.assertEqual(result.offset, 50)

    def test_cancelled_and_unsupported_requests(self):
        cancelled = Event()
        cancelled.set()
        with self.assertRaises(Cancelled):
            read_page(Request("github", "octocat/Hello-World", "branches"), cancelled)
        with self.assertRaises(ValueError):
            read_page(Request("github", "octocat/Hello-World", "delete"), Event())

    def test_action_chain_retains_workflow_run_and_attempt(self):
        workflow = Request("github", "octocat/Hello-World", "workflows")
        runs = child_requests(workflow, DetailRow(("workflow",), action_id=11))["runs"]
        jobs = child_requests(runs, DetailRow(("run",), action_id=22, action_attempt=3))["jobs"]
        self.assertEqual(jobs.ids, (11, 22, 3))
        event = Event()
        with patch("remote_views.actions_page") as reader:
            read_page(jobs, event)
            reader.assert_called_once_with("jobs", (None, "octocat/Hello-World", 11, 22, 3), 0, event)
        log = child_requests(jobs, DetailRow(("job",), action_id=33))["log"]
        with patch("remote_views.read_job_log", return_value=LogPreview("public log", False)) as reader:
            self.assertEqual(read_page(log, event).text, "public log")
            reader.assert_called_once_with((None, "octocat/Hello-World", 33), event)

    def test_ppa_log_uses_exact_adapter_reference(self):
        builds = Request("ppa", "owner/ppa", "builds")
        self.assertEqual(child_requests(builds, DetailRow(("build",))), {})
        url = "https://launchpad.net/build-log"
        request = child_requests(builds, DetailRow(("build",), log_url=url))["log"]
        event = Event()
        with patch("remote_views.read_public_log") as reader:
            read_page(request, event)
            reader.assert_called_once_with(url, event)

    def test_owner_repository_navigation_uses_dto_identity(self):
        request = Request("github_owner", "octocat", "repositories")
        self.assertEqual(child_requests(request, DetailRow(("label",))), {})
        children = child_requests(request, DetailRow(("label",), github_name="octocat/Hello-World"))
        self.assertEqual(children["branches"].value, "octocat/Hello-World")
        self.assertEqual(children["workflows"].view, "workflows")

    def test_missing_action_identity_cannot_open_child(self):
        request = Request("github", "octocat/Hello-World", "runs", ids=(11,))
        self.assertEqual(child_requests(request, DetailRow(("run",), action_id=22)), {})

    def test_current_activity_uses_current_projection_and_exact_qualified_archives(self):
        event = Event()
        request = Request("account", "alice", "current_activity", 50, archives=("alice/daily", "team/daily"))
        filtered = filtered_request(request, "ignored", "Failed to build")
        self.assertEqual((filtered.archives, filtered.offset, filtered.package_name),
                         (request.archives, 0, ""))
        with patch("remote_views.multi_dashboard") as adapter:
            read_page(filtered, event)
            adapter.assert_called_once_with("alice", request.archives, 0, event, "Failed to build",
                                            current=True, qualified=True)
        children = child_requests(request, DetailRow(("p",), build_link="build/1",
                                                    build_kind="binary", log_url="https://launchpad.net/log"))
        self.assertEqual(children["build_details"].value, "build/1")
        self.assertEqual(children["log"].log_url, "https://launchpad.net/log")

    def test_source_binary_publication_opens_observed_build_only(self):
        for view in ("source_binaries", "binaries"):
            with self.subTest(view=view):
                request = Request("ppa", "other/daily", view)
                row = DetailRow(("binary",), build_link="observed-build", build_kind="binary")
                children = child_requests(request, row)
                self.assertEqual(set(children), {"build_details"})
                self.assertEqual((children["build_details"].value, children["build_details"].build_kind),
                                 ("observed-build", "binary"))
                self.assertEqual(child_requests(request, DetailRow(("binary",))), {})

    def test_multi_dashboard_preserves_explicit_selection_and_filter(self):
        event = Event()
        request = Request("account", "alice", "multi_dashboard", 50, archives=("first", "second"))
        with patch("remote_views.multi_dashboard") as adapter:
            read_page(request, event)
            adapter.assert_called_once_with("alice", ("first", "second"), 50, event, "")
        filtered = filtered_request(request, "ignored", "Failed to build")
        self.assertEqual((filtered.archives, filtered.offset, filtered.package_name),
                         (("first", "second"), 0, ""))
        with patch("remote_views.multi_dashboard") as adapter:
            read_page(filtered, event)
            adapter.assert_called_once_with("alice", ("first", "second"), 0, event, "Failed to build")
        children = child_requests(request, DetailRow(("p",), build_link="build/1",
                                                    build_kind="binary", log_url="https://launchpad.net/log"))
        self.assertEqual(children["build_details"].value, "build/1")
        with patch("remote_views.read_public_log") as adapter:
            read_page(children["log"], event)
            adapter.assert_called_once_with("https://launchpad.net/log", event)


class LogExportTests(unittest.TestCase):
    def test_public_export_reuses_exact_url_and_full_exporter(self):
        event = Event()
        request = Request("ppa", "owner/ppa", "build_log", log_url="https://launchpad.net/log")
        with TemporaryDirectory() as directory:
            target = str(Path(directory) / "log.txt")
            with patch("remote_views.export_public_log", return_value=(target, 3000000)) as adapter:
                self.assertEqual(export_log(request, QUrl.fromLocalFile(target), event), 3000000)
                adapter.assert_called_once_with(request.log_url, target, event)

    def test_github_export_keeps_reviewed_job_and_actor(self):
        event = Event()
        request = Request("github", "owner/repo", "job_log", ids=(42,), github_account="actor")
        with TemporaryDirectory() as directory:
            target = str(Path(directory) / "job.txt")
            with patch("remote_views.export_job_log", return_value=(target, 7)) as adapter:
                self.assertEqual(export_log(request, QUrl.fromLocalFile(target), event), 7)
                adapter.assert_called_once_with(("actor", "owner/repo", 42), target, event)

    def test_document_is_written_only_after_complete_download_and_stage_is_removed(self):
        request = Request("ppa", "owner/ppa", "build_log", log_url="https://launchpad.net/log")
        event = Event()
        target = QUrl("content://example/document/42")
        staged = []
        def download(url, path, cancelled):
            staged.append(path)
            path.write_bytes(b"complete")
            return str(path), 8
        def copy(path, uri):
            self.assertEqual(path.read_bytes(), b"complete")
            self.assertEqual(uri, target.toString())
        with TemporaryDirectory() as directory:
            with patch("remote_views.QStandardPaths.writableLocation", return_value=directory), \
                 patch("remote_views.export_public_log", side_effect=download), \
                 patch("remote_views._copy_document", side_effect=copy) as writer:
                self.assertEqual(export_log(request, target, event), 8)
                writer.assert_called_once()
            self.assertFalse(staged[0].exists())
            with patch("remote_views.QStandardPaths.writableLocation", return_value=directory), \
                 patch("remote_views.export_public_log", side_effect=OSError), \
                 patch("remote_views._copy_document") as writer:
                with self.assertRaises(OSError):
                    export_log(request, target, event)
                writer.assert_not_called()
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_document_writer_preserves_all_bytes(self):
        with TemporaryDirectory() as directory:
            source, target = Path(directory) / "source", Path(directory) / "target"
            data = bytes(range(256)) * 600
            source.write_bytes(data)
            target.write_bytes(b"old" * len(data))
            _copy_document(source, str(target))
            self.assertEqual(target.read_bytes(), data)

    def test_cancellation_and_untrusted_scheme_do_not_start_download(self):
        request = Request("github", "owner/repo", "job_log", ids=(42,))
        event = Event()
        with patch("remote_views.export_job_log") as adapter:
            with self.assertRaises(ValueError):
                export_log(request, QUrl("https://example.com/log"), event)
            event.set()
            with self.assertRaises(Cancelled):
                export_log(request, QUrl.fromLocalFile("/tmp/lpd-test-log"), event)
            adapter.assert_not_called()


class MobileLocalizationTests(unittest.TestCase):
    def test_bilingual_labels_and_status_are_presentation_only(self):
        self.assertEqual(display_label("Architektur", False), "Architecture")
        self.assertEqual(display_label("Description", True), "Beschreibung")
        self.assertEqual(display_state("Build-Status", "Failed to build", True), "Build fehlgeschlagen")
        self.assertEqual(display_state("Ergebnis", "success", True), "Erfolgreich")
        self.assertEqual(display_state("Status", "Entfernung vorgemerkt", False), "Removal pending")
        self.assertEqual(display_state("Description", "Published", True), "Published")
        self.assertEqual(display_state("Status", "Unknown provider state", True), "Unknown provider state")
        self.assertEqual(filtered_request(Request("ppa", "owner/ppa", "builds"), "", "Failed to build").filter_state,
                         "Failed to build")


class BuildLogEntryTests(unittest.TestCase):
    def test_explicit_upload_collision_opens_only_observed_recipe(self):
        from dataclasses import replace
        from unittest.mock import Mock
        from remote_views import RemoteViews
        from launchpad_desktop.launchpad import build_log_findings
        with patch.object(RemoteViews, "_sync_memberships"):
            remote = RemoteViews(Mock())
        recipe = "https://api.launchpad.net/devel/~alice/+recipe/demo"
        request = Request("build", "build/123", "build_log", build_kind="recipe",
                          analysis_recipe=recipe, lp_account="alice", github_account="actor")
        raw = "File demo_1.tar.xz already exists in Example PPA, but uploaded version has different contents."
        remote._request = request
        remote._page = LogPreview(raw, False, findings=build_log_findings(raw))
        self.assertTrue(remote.logCanOpenRecipe)
        self.assertIn("Next step:", remote.logUploadCollisionSummary(False))
        with patch.object(remote, "_submit") as submit:
            self.assertFalse(remote.openLogRecipe(remote.revision - 1))
            submit.assert_not_called()
            self.assertTrue(remote.openLogRecipe(remote.revision))
            submit.assert_called_once_with(Request("recipe", recipe, "recipe_details",
                                                  lp_account="alice", github_account="actor"))
            self.assertEqual(remote._history, [request])
            remote._request = replace(request, analysis_recipe="")
            self.assertFalse(remote.logCanOpenRecipe)
            self.assertFalse(remote.openLogRecipe(remote.revision))
            remote._request = replace(request, build_kind="binary")
            self.assertFalse(remote.logCanOpenRecipe)
            remote._request = request
            remote._page = LogPreview("Failed to upload", False)
            self.assertFalse(remote.logCanOpenRecipe)

    def test_build_details_source_navigation_uses_observed_reference(self):
        from launchpad_desktop.build_management import BuildDetails
        request = Request("build", "build/1", "build_details", build_kind="binary")
        cancelled = Event()
        details = BuildDetails(request.value, "binary", "title", "archive", "noble", "amd64",
                               "Successfully built", "", "", "", "", "", "", False, False,
                               "sourcepub/1", "src", "1")
        from dataclasses import replace
        for observed in (details, replace(details, source_publication_link="")):
            with self.subTest(current=observed.has_source_publication):
                with patch("remote_views.read_build", return_value=observed):
                    page = read_page(request, cancelled)
                actions = [child_requests(request, row) for row in page.rows]
                target = next(action["source_binaries"] for action in actions if "source_binaries" in action)
                self.assertEqual(target.build_source, observed)
                with patch("remote_views.build_publication_chain") as reader:
                    read_page(target, cancelled)
                    reader.assert_called_once_with(observed, "Binärpublikationen", 0, cancelled)

    def test_build_details_log_navigation_uses_exact_observed_url(self):
        from launchpad_desktop.build_management import BuildDetails
        request = Request("build", "build/1", "build_details", build_kind="binary")
        cancel = Event()
        for url in ("https://launchpad.net/example/log", ""):
            b = BuildDetails(link=request.value, kind=request.build_kind,
                             title="Failed build", archive="archive", series="noble", architecture="amd64",
                             state="Failed to build", created="", started="", finished="", duration="",
                             web_link="https://launchpad.net/example/build", log_url=url,
                             can_retry=True, can_cancel=False)
            with patch("remote_views.read_build", return_value=b):
                page = read_page(request, cancel)
            actions = [child_requests(request, row) for row in page.rows]
            if url:
                target = next(action["log"] for action in actions if "log" in action)
                self.assertEqual(target.log_url, url)
                with patch("remote_views.read_public_log") as adapter:
                    read_page(target, cancel)
                    adapter.assert_called_once_with(url, cancel)
            else:
                self.assertFalse(any("log" in action for action in actions))


class MobilePreflightTests(unittest.TestCase):
    def test_mobile_dispatch_reuses_shared_preflight_and_graph(self):
        from launchpad_desktop.preflight import PreflightReport
        from launchpad_desktop.package_refresh import RefreshTarget
        target = RefreshTarget("team/demo", "repo", "recipe", "demo", "text", "import",
                               "main", "a"*40, "a"*40, "ppa", "series", "available",
                               recipe_check="base_target_confirmed")
        report = PreflightReport(target, (("observed", "debian/control", "blob"),),
                                 "demo", "1", ("demo",), (), True)
        request = Request("account", "alice", "package_preflight", lp_account="alice",
                          github_account="actor", preflight_targets=(target,))
        event = Event()
        with patch("remote_views.run_preflight", return_value=((report,), 0)) as read:
            reports, graph, skipped = read_page(request, event)
            read.assert_called_once_with((target,), event, "actor")
            self.assertEqual(reports, (report,))
            self.assertEqual(graph.layers, ((0,),))
            self.assertEqual(skipped, 0)
        event.set()
        with patch("remote_views.run_preflight") as read:
            with self.assertRaises(Cancelled):
                read_page(request, event)
            read.assert_not_called()


class MobileFailureGroupsTests(unittest.TestCase):
    def test_mobile_dispatch_reuses_shared_grouping_and_cancellation(self):
        request = Request("account", "alice", "package_failure_groups", lp_account="alice",
                          failure_targets=(("context", "build"),))
        event = Event()
        result = ((("context", "signature", ("build",)),), (), 0)
        with patch("remote_views.group_project_failures", return_value=result) as read:
            self.assertEqual(read_page(request, event), result)
            read.assert_called_once_with(request.failure_targets, event)
        event.set()
        with patch("remote_views.group_project_failures") as read:
            with self.assertRaises(Cancelled):
                read_page(request, event)
            read.assert_not_called()


class MobileExactPreflightStatusTests(unittest.TestCase):
    def test_selected_target_status_filters_existing_reader_and_retains_new_revision(self):
        from dataclasses import replace
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow
        from remote_views import _target_scope
        target = RefreshTarget("team/demo", "repo", "recipe", "demo", "text", "import",
                               "main", "a"*40, "a"*40, "ppa", "noble", "available")
        scope = _target_scope(target)
        current = replace(target, github_sha="b"*40)
        other = replace(current, series="resolute")
        row = lambda t: RefreshRow((t.name,), reviewed=t)
        page = DetailPage("Status", ("Recipe",), (row(other), row(current)), 0, False)
        request = Request("recipe", target.recipe, "team_package_status", package_owner="team",
                          lp_account="alice", expected_archive="ppa", package_target_scope=scope)
        cancel = Event()
        with patch("remote_views.team_recipe_status", return_value=page) as read:
            result = read_page(request, cancel)
            self.assertEqual(result.rows, (row(current),))
            read.assert_called_once_with("team", "recipe", cancel, cache=None, expected_archive="ppa")
        with patch("remote_views.team_recipe_status", return_value=replace(page, rows=(row(other),))):
            result = read_page(request, cancel)
            self.assertFalse(result.rows)
            self.assertIn("no longer uniquely confirmed", result.summary)
        github = Request("github", target.github, "package_refresh", lp_account="alice",
                         refresh_repository=target.repository, refresh_recipe=target.recipe, package_target_scope=scope)
        with patch("remote_views.refresh_page", return_value=page) as read:
            self.assertEqual(read_page(github, cancel).rows, (row(current),))
            read.assert_called_once_with("alice", ("repo", "team/demo"), cancel, "recipe", cache=None)


class PackageTaskDuringCheckTests(unittest.TestCase):
    def test_activity_does_not_replace_observed_task(self):
        from types import SimpleNamespace
        from remote_views import RemoteViews
        from launchpad_desktop.launchpad import DetailPage, DetailRow
        row = DetailRow(("demo",), github_name="owner/demo")
        for activity in ("queued", "checking"):
            for observed, stale, expected in (
                ("available", False, ["available"]),
                ("available", True, ["unknown"]),
                ("failed", True, ["unknown", "failed"]),
                ("building", False, ["building"]),
                ("", False, ["unknown"]),
            ):
                view = SimpleNamespace(_package_state=lambda r: activity,
                    _package_last_state=lambda r: observed, _package_key=lambda r: r.github_name,
                    _package_reviews={}, _package_errors={}, _package_can_setup=lambda r: False,
                    _cached_package=lambda r: (observed, "time", stale) if observed else None,
                    _page=DetailPage("Packages", (), (row,), 0, False))
                self.assertEqual(RemoteViews._package_task_categories(view, row), expected)


class CompactPackageStatusTests(unittest.TestCase):
    def test_card_keeps_source_version_distinct_from_publication(self):
        from dataclasses import replace
        from remote_views import package_status_card
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow
        target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "text", "import",
            "main", "head", "old", "https://api.launchpad.net/devel/~owner/ubuntu/+archive/daily",
            "https://api.launchpad.net/devel/ubuntu/noble", "import_available", published_version="1.2")
        card = lambda t: package_status_card(RefreshRow(("demo",), reviewed=t))
        value = card(target)
        self.assertEqual({key: value[key] for key in ("archive", "series", "state", "version",
            "versionConfirmed", "publicationConfirmed")}, {"archive": "daily", "series": "noble",
            "state": "import_available", "version": "1.2", "versionConfirmed": False, "publicationConfirmed": False})
        self.assertIn("Git-Import: Anderer Quellstand", value["stagesDe"])
        self.assertIn("Git import: Different source revision", value["stagesEn"])
        self.assertEqual(card(replace(target, state="package_current"))["state"], "publication_unknown")
        published = replace(target, state="package_current", published_sha="head", binary_publication_state="observed")
        self.assertTrue(card(published)["publicationConfirmed"])
        self.assertEqual(card(replace(published, recipe_check="stale"))["state"], "unknown")
        self.assertFalse(card(replace(published, recipe_check="stale"))["publicationConfirmed"])
        self.assertEqual(package_status_card(DetailRow(("not a target",))), {})
