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
            self.assertEqual(page.rows[0].commands, ("assistant_setup_review",))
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
