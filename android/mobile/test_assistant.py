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
