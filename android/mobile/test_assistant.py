import json
import unittest
from threading import Event
from unittest.mock import patch
from launchpad_desktop.project_assistant import ProjectPlan, ProjectStatus
from admin_forms import AdminRow, ProjectReview, assistant_plan, execute_admin, admin_options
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
