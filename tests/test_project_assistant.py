from threading import Event
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import patch, Mock
from urllib.error import HTTPError

from launchpad_desktop.launchpad import Cancelled
from launchpad_desktop.project_assistant import ProjectPlan, inspect_project, recipe_template, execute_project_step
from launchpad_desktop.recipe_admin import CreateImport, CreateRecipe, RecipeSettings

BASE = "https://api.launchpad.net/devel/"


class ProjectAssistantTests(TestCase):
    def setUp(self):
        self.plan = ProjectPlan("owner", "repo", "project", "mirror", "package")
        self.cancel = Event()
        self.repo = NS(self_link=BASE+"~lp/project/+git/mirror", code_import_link=BASE+"import")
        self.entry = NS(url=self.plan.clone_url, git_repository_link=self.repo.self_link,
                        review_status="Reviewed", date_last_successful=None)
        self.recipe = NS(base_git_repository_link=self.repo.self_link)
        self.person = NS(getRecipe=Mock(return_value=self.recipe))
        self.lp = NS(projects={"project": NS(name="project")}, people={"lp": self.person},
                     git_repositories=NS(getByPath=Mock(return_value=self.repo)), load=Mock(return_value=self.entry))
        self.remote = self.mock("_github_get", return_value=({"full_name":"owner/repo", "private":False, "default_branch":"main"}, False))
        self.mock("public_session", return_value=self.lp)
        self.mock("_options", return_value="options")
        self.create_repo = self.mock("create_github_repository", return_value=("owner/repo", False))
        self.create_import = self.mock("create_import", return_value=NS(name="mirror"))
        self.create_recipe = self.mock("create_recipe", return_value=BASE+"recipe")

    def mock(self, name, **kwargs):
        p = patch("launchpad_desktop.project_assistant."+name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def test_existing_chain_read_only(self):
        state = inspect_project("lp", self.plan, self.cancel)
        self.assertIn("Öffentlich bestätigt", state.github)
        self.assertIn("Quelle bestätigt", state.imported)
        self.assertIn("Basisrepository bestätigt", state.recipe)
        self.assertEqual(state.options, "options")
        self.create_repo.assert_not_called()
        self.create_import.assert_not_called()
        self.create_recipe.assert_not_called()

    def test_404_is_not_absence_and_other_steps_remain_visible(self):
        self.remote.side_effect = HTTPError("https://api.github.com", 404, "Not Found", {}, None)
        state = inspect_project("lp", self.plan, self.cancel)
        self.assertIn("Existenz nicht ausgeschlossen", state.github)
        self.assertIn("Quelle bestätigt", state.imported)

    def test_import_mismatch_and_recipe_base_separate(self):
        self.entry.url = "https://github.com/other/repo.git"
        state = inspect_project("lp", self.plan, self.cancel)
        self.assertIn("ABWEICHENDE", state.imported)
        self.assertIn("Basisrepository bestätigt", state.recipe)
        request = CreateRecipe("package", "text", "", RecipeSettings("", False, ()))
        with self.assertRaises(ValueError):
            execute_project_step("lp", (self.plan, "recipe", request), self.cancel)
        self.create_recipe.assert_not_called()

    def test_explicit_repository_creation_only(self):
        execute_project_step("lp", (self.plan, "repository", "description"), self.cancel)
        self.create_repo.assert_called_once_with("owner", "repo", "description", False, True, self.cancel)
        self.create_import.assert_not_called()
        self.create_recipe.assert_not_called()

    def test_import_uses_exact_public_repo(self):
        execute_project_step("lp", (self.plan, "import", None), self.cancel)
        self.create_import.assert_called_once_with("lp", CreateImport("project", "mirror", self.plan.clone_url), self.cancel)
        self.create_recipe.assert_not_called()
        self.remote.return_value = ({"full_name":"owner/repo", "private":True}, False)
        with self.assertRaises(ValueError):
            execute_project_step("lp", (self.plan, "import", None), self.cancel)
        self.assertEqual(self.create_import.call_count, 1)

    def test_template_and_recipe_no_daily(self):
        text = recipe_template("lp", self.plan)
        self.assertIn("lp:~lp/project/+git/mirror", text)
        request = CreateRecipe("package", text, BASE+"ppa", RecipeSettings("desc", False, (BASE+"ubuntu/noble",)))
        execute_project_step("lp", (self.plan, "recipe", request), self.cancel)
        self.create_recipe.assert_called_once_with("lp", request, self.cancel)
        with self.assertRaises(ValueError):
            execute_project_step("lp", (self.plan, "recipe", CreateRecipe("package", text, "", RecipeSettings("", True, ()))), self.cancel)
        self.assertEqual(self.create_recipe.call_count, 1)

    def test_cancel_no_calls(self):
        self.cancel.set()
        with self.assertRaises(Cancelled):
            inspect_project("lp", self.plan, self.cancel)
        self.remote.assert_not_called()
