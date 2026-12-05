from contextlib import contextmanager
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from launchpad_desktop.launchpad import Cancelled, RecipeChanged, WriteUnconfirmed
from launchpad_desktop.recipe_admin import (
    CreateImport, CreateRecipe, NameAlreadyUsed, RecipeConfig, RecipeOptions, RecipeSettings,
    create_import, create_recipe, list_project_repositories, read_import_by_path, recipe_config,
    request_import, save_recipe_settings,
)

ROOT = "https://api.launchpad.net/devel/"
RECIPE = ROOT + "~test/+recipe/example"
ARCHIVE = ROOT + "~test/+archive/ubuntu/daily"
SERIES = ROOT + "ubuntu/noble"
OTHER = ROOT + "ubuntu/resolute"
REPO = ROOT + "~test/example/+git/example"
IMPORT = ROOT + "code-import/123"
SOURCE = "https://github.com/example/project.git"
OLD = RecipeSettings("old", False, (SERIES,))
NEW = RecipeSettings("new", True, (SERIES, OTHER))
CONFIG = RecipeConfig(RECIPE, "example", OLD, RecipeOptions((), ()), REPO, "1+{revno}", ARCHIVE)


def factory(*clients):
    clients = iter(clients)

    @contextmanager
    def open_session(account):
        yield next(clients)
    return open_session


def recipe(settings=OLD, **overrides):
    fields = dict(self_link=RECIPE, name="example", description=settings.description,
                  build_daily=settings.daily, distroseries=list(settings.series),
                  recipe_text="recipe", daily_build_archive_link=ARCHIVE,
                  base_git_repository_link=REPO, deb_version_template="1+{revno}")
    fields.update(overrides)
    record = Mock(**fields)
    record.name = fields["name"]
    return record


def client(record):
    person = Mock(name="person")
    person.name = "test"
    person.getRecipe.return_value = record
    person.ppas = [SimpleNamespace(name="daily", self_link=ARCHIVE)]
    distribution = SimpleNamespace(series=[SimpleNamespace(name="noble", self_link=SERIES, active=True),
                                           SimpleNamespace(name="resolute", self_link=OTHER, active=True)])
    return Mock(people={"test": person}, distributions={"ubuntu": distribution},
                load=Mock(return_value=record))


def import_client(status="Reviewed", url=SOURCE, exists=True):
    repo = SimpleNamespace(self_link=REPO, unique_name="~test/example/+git/example",
                           repository_type="Imported", default_branch="refs/heads/main",
                           date_last_modified="today", code_import_link=IMPORT,
                           web_link="https://launchpad.net/~test/example/+git/example")
    entry = Mock(self_link=IMPORT, url=url, review_status=status, date_last_successful=None)
    project = Mock()
    project.name = "example"
    project.newCodeImport.return_value = entry
    person = Mock()
    person.name = "test"
    repos = Mock()
    repos.getByPath.return_value = repo if exists else None
    repos.getRepositories.return_value = [repo]
    lp = Mock(people={"test": person}, projects={"example": project}, git_repositories=repos)
    lp.load.side_effect = lambda link: {REPO: repo, IMPORT: entry}[link]
    return lp, repo, entry, project


class RecipeAdminTests(unittest.TestCase):
    def test_config_uses_remote_series_and_target(self):
        record = recipe(distroseries=[SimpleNamespace(self_link=SERIES)])
        with patch("launchpad_desktop.recipe_admin.public_session", return_value=client(record)):
            result = recipe_config("test", RECIPE, Event())
        self.assertEqual(result.settings, OLD)
        self.assertEqual(result.current_target, ARCHIVE)
        self.assertEqual(tuple(s.link for s in result.options.series), (SERIES, OTHER))

    def test_settings_only_change_reviewed_fields_and_read_back(self):
        before, after = recipe(), recipe(NEW)
        result = save_recipe_settings("test", (CONFIG, NEW), Event(),
                                      factory(client(before), client(after)))
        self.assertEqual(result, NEW)
        self.assertEqual(before.distroseries, [SERIES, OTHER])
        self.assertEqual(before.recipe_text, "recipe")
        self.assertEqual(before.daily_build_archive_link, ARCHIVE)
        before.lp_save.assert_called_once_with()

    def test_remote_target_change_blocks_wrong_target(self):
        record = recipe(daily_build_archive_link=ARCHIVE + "-other")
        with self.assertRaises(RecipeChanged):
            save_recipe_settings("test", (CONFIG, NEW), Event(), factory(client(record)))
        record.lp_save.assert_not_called()

    def test_uncertain_save_never_retries(self):
        record = recipe()
        record.lp_save.side_effect = TimeoutError()
        with self.assertRaises(WriteUnconfirmed):
            save_recipe_settings("test", (CONFIG, NEW), Event(),
                                 factory(client(record), client(recipe())))
        record.lp_save.assert_called_once_with()

    def test_creation_readback_exact_series_and_target(self):
        first, later = client(None), client(recipe(NEW))
        first.load.return_value = SimpleNamespace(self_link=ARCHIVE)
        request = CreateRecipe("example", "recipe", ARCHIVE, NEW)
        self.assertEqual(create_recipe("test", request, Event(), factory(first, later)), RECIPE)
        first.people["test"].createRecipe.assert_called_once_with(
            name="example", description="new", recipe_text="recipe",
            distroseries=[SERIES, OTHER], build_daily=True, daily_build_archive=first.load.return_value)

    def test_existing_recipe_not_replaced(self):
        lp = client(recipe())
        with self.assertRaises(NameAlreadyUsed):
            create_recipe("test", CreateRecipe("example", "recipe", ARCHIVE, OLD),
                          Event(), factory(lp))
        lp.people["test"].createRecipe.assert_not_called()

    def test_cancel_before_network(self):
        cancelled = Event()
        cancelled.set()
        with patch("launchpad_desktop.recipe_admin.public_session") as network:
            with self.assertRaises(Cancelled):
                recipe_config("test", RECIPE, cancelled)
            network.assert_not_called()


class ImportTests(unittest.TestCase):
    def test_project_list_and_repository_identity(self):
        lp, repo, _, project = import_client()
        with patch("launchpad_desktop.recipe_admin.public_session", return_value=lp):
            page = list_project_repositories("example", 0, Event())
        lp.git_repositories.getRepositories.assert_called_once_with(target=project)
        self.assertEqual(page.rows[0].repository_link, repo.self_link)
        self.assertEqual(page.rows[0].cells[1], "Imported")

    def test_lookup_and_safe_source_url(self):
        lp, _, _, _ = import_client(url="https://user:secret@example.org/project.git?token=secret")
        with patch("launchpad_desktop.recipe_admin.public_session", return_value=lp):
            result = read_import_by_path("lp:~test/example/+git/example", Event())
        lp.git_repositories.getByPath.assert_called_once_with(path="~test/example/+git/example")
        self.assertEqual(result.source_url, "https://example.org/project.git")
        self.assertEqual(result.review_status, "Reviewed")

    def test_accepted_request_is_not_completion(self):
        first, _, entry, _ = import_client()
        later, _, _, _ = import_client()
        with patch("launchpad_desktop.recipe_admin.public_session", return_value=first):
            before = read_import_by_path("~test/example/+git/example", Event())
        result = request_import("test", before, Event(), factory(first, later))
        entry.requestImport.assert_called_once_with()
        self.assertEqual(result.outcome, "accepted")
        self.assertEqual(result.details.last_success, "")

    def test_already_running_is_distinct_from_accepted(self):
        first, _, entry, _ = import_client()
        later, _, _, _ = import_client()
        error = RuntimeError()
        error.response = SimpleNamespace(status=400)
        error.content = b"CodeImportAlreadyRunning"
        entry.requestImport.side_effect = error
        with patch("launchpad_desktop.recipe_admin.public_session", return_value=first):
            before = read_import_by_path("~test/example/+git/example", Event())
        result = request_import("test", before, Event(), factory(first, later))
        self.assertEqual(result.outcome, "running")
        entry.requestImport.assert_called_once_with()

    def test_changed_source_is_not_imported(self):
        first, _, _, _ = import_client()
        changed, _, entry, _ = import_client(url=SOURCE + "-different")
        with patch("launchpad_desktop.recipe_admin.public_session", return_value=first):
            before = read_import_by_path("~test/example/+git/example", Event())
        with self.assertRaises(RecipeChanged):
            request_import("test", before, Event(), factory(changed))
        entry.requestImport.assert_not_called()

    def test_create_git_import_with_exact_owner_and_readback(self):
        first, _, _, project = import_client(exists=False)
        later, _, _, _ = import_client(status="Pending Review")
        result = create_import("test", CreateImport("example", "example", SOURCE),
                               Event(), factory(first, later))
        project.newCodeImport.assert_called_once_with(
            owner=first.people["test"], branch_name="example", url=SOURCE,
            rcs_type="Git", target_rcs_type="Git")
        self.assertEqual(result.review_status, "Pending Review")

    def test_existing_git_repository_not_replaced(self):
        lp, _, _, project = import_client()
        with self.assertRaises(NameAlreadyUsed):
            create_import("test", CreateImport("example", "example", SOURCE), Event(), factory(lp))
        project.newCodeImport.assert_not_called()


if __name__ == "__main__":
    unittest.main()
