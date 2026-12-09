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
        self.mock("_verified_token", return_value="test-token")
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

    def test_explicit_private_repository_creation(self):
        execute_project_step("lp", (self.plan, "repository", ("desc", True, False)), self.cancel)
        self.create_repo.assert_called_once_with("owner", "repo", "desc", True, False, self.cancel)
        self.create_import.assert_not_called()

    def test_private_repository_readback(self):
        self.remote.side_effect = [HTTPError("https://api.github.com", 404, "Not Found", {}, None),
                                   ({"full_name": "owner/repo", "private": True, "default_branch": "main"}, False)]
        state = inspect_project("lp", self.plan, self.cancel)
        self.assertTrue(state.github_exists)
        self.assertFalse(state.github_public)
        self.lp.git_repositories.getByPath.assert_not_called()
        self.assertIsNone(state.options)

    def test_explicit_daily_recipe_and_build(self):
        request = CreateRecipe("package", "text", BASE+"ppa", RecipeSettings("desc", True, (BASE+"ubuntu/noble",)))
        execute_project_step("lp", (self.plan, "recipe", request), self.cancel)
        self.create_recipe.assert_called_once_with("lp", request, self.cancel)
        self.recipe.self_link = BASE+"recipe"
        build = self.mock("request_recipe_build", return_value=(BASE+"build", "Needs building"))
        execute_project_step("lp", (self.plan, "build", ("ppa", "noble")), self.cancel)
        build.assert_called_once_with("lp", (BASE+"recipe", "ppa", "noble"), self.cancel)

    def test_template_branch_packaging_and_version(self):
        result = recipe_template("lp", self.plan, "main", "1.0+{revtime}", "debian", "lp:packaging")
        self.assertIn("deb-version 1.0+{revtime}\n", result)
        self.assertIn("lp:~lp/project/+git/mirror main\n", result)
        self.assertIn("nest-part packaging lp:packaging debian debian debian\n", result)

    def test_project_creation_readback_and_no_duplicate(self):
        from contextlib import contextmanager
        from launchpad_desktop.project_assistant import create_project
        from launchpad_desktop.recipe_admin import NameAlreadyUsed
        class Projects(dict):
            pass
        projects = Projects()
        person = NS(self_link=BASE+"~lp")
        def create(**kwargs):
            projects["project"] = NS(**kwargs, self_link=BASE+"project",
                                     registrant_link=person.self_link)
        projects.new_project = Mock(side_effect=create)
        @contextmanager
        def factory(account):
            yield NS(projects=projects, me=person)
        payload = ("Title", "Summary", "Description")
        self.assertEqual(create_project("lp", self.plan, payload, self.cancel, factory), BASE+"project")
        with self.assertRaises(NameAlreadyUsed):
            create_project("lp", self.plan, payload, self.cancel, factory)
        projects.new_project.assert_called_once_with(name="project", display_name="Title",
                                                      title="Title", summary="Summary", description="Description")

    def test_recipe_configuration_readback(self):
        self.recipe.recipe_text = "# git-build-recipe format 0.4 deb-version 1"
        self.recipe.build_daily = True
        self.recipe.distroseries = [NS(self_link=BASE+"ubuntu/noble")]
        self.recipe.daily_build_archive_link = BASE+"~lp/+archive/ubuntu/ppa"
        state = inspect_project("lp", self.plan, self.cancel)
        self.assertEqual(state.recipe_text, self.recipe.recipe_text)
        self.assertTrue(state.recipe_daily)
        self.assertEqual(state.recipe_series, (BASE+"ubuntu/noble",))


    def test_packaging_source_pins_three_files_to_selected_commit(self):
        from base64 import b64encode
        from launchpad_desktop.project_assistant import inspect_packaging_source
        head = "a" * 40
        def file(name, value):
            data = value.encode()
            return (dict(type="file", path="debian/" + name, encoding="base64",
                         size=len(data), content=b64encode(data).decode()), False)
        self.remote.side_effect = [
            ({"full_name":"owner/repo", "private":False, "default_branch":"main"}, False),
            ({"name":"release/test", "commit":{"sha":head}}, False),
            file("control", "Source: actual-package\n"),
            file("changelog", "actual-package (1.2-3) unstable; urgency=medium\n"),
            file("rules", "#!/usr/bin/make -f\n"),
        ]
        source = inspect_packaging_source(self.plan, "release/test", self.cancel)
        self.assertTrue(source.ready)
        self.assertEqual((source.package, source.version, source.head), ("actual-package", "1.2-3", head))
        self.assertTrue(self.remote.call_args_list[1].args[0].endswith("/branches/release%2Ftest"))
        self.assertEqual([c.args[2] for c in self.remote.call_args_list[2:]], [{"ref":head}] * 3)
        self.create_import.assert_not_called()
        self.create_recipe.assert_not_called()

    def test_packaging_import_waits_for_exact_ref(self):
        from launchpad_desktop.project_assistant import PackagingSource, observe_packaging_import
        source = PackagingSource("owner/repo", "main", "a" * 40, "repo", "1.0", ())
        self.repo.getRefByPath = Mock(return_value=NS(commit_sha1="b" * 40))
        self.assertEqual(observe_packaging_import("lp", self.plan, source, self.cancel).state, "waiting")
        self.repo.getRefByPath.assert_not_called()
        self.entry.date_last_successful = "2026-12-09"
        self.assertEqual(observe_packaging_import("lp", self.plan, source, self.cancel).state, "waiting")
        self.repo.getRefByPath.return_value = NS(commit_sha1=source.head)
        self.assertEqual(observe_packaging_import("lp", self.plan, source, self.cancel).state, "ready")
        self.repo.getRefByPath.assert_called_with(path="refs/heads/main")
        self.create_recipe.assert_not_called()

    def test_packaging_source_private_and_missing(self):
        from launchpad_desktop.project_assistant import inspect_packaging_source
        self.remote.return_value = ({"full_name":"owner/repo", "private":True}, False)
        with self.assertRaises(ValueError):
            inspect_packaging_source(self.plan, "main", self.cancel)
        self.assertEqual(self.remote.call_count, 1)
        self.remote.reset_mock()
        self.remote.side_effect = [
            ({"full_name":"owner/repo", "private":False, "default_branch":"main"}, False),
            ({"name":"main", "commit":{"sha":"a" * 40}}, False),
            *[HTTPError("https://api.github.com", 404, "Not Found", {}, None) for _ in range(3)]
        ]
        source = inspect_packaging_source(self.plan, "main", self.cancel)
        self.assertFalse(source.ready)
        self.assertEqual(len(source.issues), 3)
        self.create_recipe.assert_not_called()


    def test_confirmed_setup_waits_then_creates_recipe_once(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.project_assistant import (
            PackagingSource, PackagingImport, PackageSetupPlan, confirm_package_setup, advance_package_setup)
        head = "a" * 40
        self.remote.side_effect = lambda path, *args, **kwargs: (
            ({"name":"main", "commit":{"sha":head}}, False) if "/branches/" in path else
            ({"full_name":"owner/repo", "private":False}, False))
        self.lp.projects["project"].self_link = BASE+"project"
        self.person.self_link = BASE+"~lp"
        self.person.getRecipe.return_value = None
        source = PackagingSource("owner/repo", "main", head, "repo", "1.0", ())
        recipe = CreateRecipe("package", recipe_template("lp", self.plan, "main"), BASE+"ppa",
                              RecipeSettings("", False, (BASE+"ubuntu/noble",)))
        setup = PackageSetupPlan("lp", self.plan, source, ("Title","Summary",""),
                                 BASE+"project", self.repo.self_link, "", recipe,
                                 "ppa", ((BASE+"ubuntu/noble","noble"),), False)
        observe = self.mock("observe_packaging_import", return_value=PackagingImport("waiting", self.repo.self_link))
        def create(*args):
            self.person.getRecipe.return_value = NS(
                self_link=BASE+"recipe", owner_link=self.person.self_link,
                base_git_repository_link=self.repo.self_link, recipe_text=recipe.text,
                description="", build_daily=False, distroseries=recipe.settings.series,
                daily_build_archive_link=recipe.target)
            return BASE+"recipe"
        self.create_recipe.side_effect = create
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory)/"cache.sqlite")
            progress = confirm_package_setup("lp", setup, cache, self.cancel)
            self.assertEqual(progress.state, "waiting")
            self.create_recipe.assert_not_called()
            observe.return_value = PackagingImport("ready", self.repo.self_link, head)
            # New Cache instance simulates restarting the application.
            cache = Cache(Path(directory)/"cache.sqlite")
            progress = advance_package_setup("lp", setup.job_id, cache, self.cancel)
            self.assertEqual(progress.state, "complete")
            self.create_recipe.assert_called_once_with("lp", recipe, self.cancel)
            self.assertEqual(advance_package_setup("lp", setup.job_id, cache, self.cancel).state, "complete")
            self.assertIsNone(cache.load_package_setup("other", setup.job_id))

    def test_unconfirmed_recipe_is_not_replayed(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.launchpad import WriteUnconfirmed
        from launchpad_desktop.project_assistant import (
            PackagingSource, PackagingImport, PackageSetupPlan, confirm_package_setup, advance_package_setup)
        head = "a" * 40
        self.remote.side_effect = lambda path, *args, **kwargs: (
            ({"name":"main", "commit":{"sha":head}}, False) if "/branches/" in path else
            ({"full_name":"owner/repo", "private":False}, False))
        self.lp.projects["project"].self_link = BASE+"project"
        self.person.self_link = BASE+"~lp"
        self.person.getRecipe.return_value = None
        source = PackagingSource("owner/repo", "main", head, "repo", "1.0", ())
        desired = CreateRecipe("package", recipe_template("lp", self.plan, "main"), BASE+"ppa",
                               RecipeSettings("", False, (BASE+"ubuntu/noble",)))
        setup = PackageSetupPlan("lp", self.plan, source, ("Title","Summary",""),
                                 BASE+"project", self.repo.self_link, "", desired, "ppa",
                                 ((BASE+"ubuntu/noble","noble"),), False)
        self.mock("observe_packaging_import", return_value=PackagingImport("ready", self.repo.self_link, head))
        self.create_recipe.side_effect = WriteUnconfirmed()
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory)/"cache.sqlite")
            self.assertEqual(confirm_package_setup("lp", setup, cache, self.cancel).state, "unconfirmed")
            self.assertEqual(advance_package_setup("lp", setup.job_id, cache, self.cancel).state, "unconfirmed")
            self.create_recipe.assert_called_once()
            self.assertEqual(cache.load_package_setup("lp", setup.job_id)["steps"]["recipe"]["state"], "unconfirmed")


    def test_setup_scheduler_resumes_one_due_job_with_backoff(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from dataclasses import asdict
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.project_assistant import (
            PackagingSource, PackageSetupPlan, PackageSetupProgress, poll_package_setups)
        source = PackagingSource("owner/repo", "main", "a" * 40, "repo", "1.0", ())
        recipe = CreateRecipe("package", recipe_template("lp", self.plan, "main"), BASE+"ppa",
                              RecipeSettings("", False, (BASE+"ubuntu/noble",)))
        setup = PackageSetupPlan("lp", self.plan, source, ("Title","Summary",""),
                                 "", "", "", recipe, "ppa", ((BASE+"ubuntu/noble","noble"),), False)
        advance = self.mock("advance_package_setup", return_value=PackageSetupProgress(
            setup.job_id, "waiting", "Import pending", ()))
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory)/"cache.sqlite")
            cache.create_package_setup("lp", setup.job_id, asdict(setup))
            self.assertEqual(poll_package_setups("other", cache, self.cancel, now=1000), ())
            self.assertEqual(len(poll_package_setups("lp", cache, self.cancel, authorized=False, now=1000)), 1)
            advance.assert_not_called()
            poll_package_setups("lp", cache, self.cancel, now=1000)
            advance.assert_called_once()
            self.assertEqual(cache.load_package_setup("lp", setup.job_id)["next_check"], 1030)
            cache = Cache(Path(directory)/"cache.sqlite")
            poll_package_setups("lp", cache, self.cancel, now=1029)
            self.assertEqual(advance.call_count, 1)
            poll_package_setups("lp", cache, self.cancel, now=1030)
            self.assertEqual(advance.call_count, 2)
            self.assertEqual(cache.load_package_setup("lp", setup.job_id)["next_check"], 1090)
            cache.cancel_package_setup("lp", setup.job_id)
            result = poll_package_setups("lp", cache, self.cancel, now=2000)
            self.assertEqual(result[0].progress.state, "cancelled")
            self.assertEqual(advance.call_count, 2)


    def test_separate_packaging_source_reads_both_exact_refs(self):
        from base64 import b64encode
        from launchpad_desktop.project_assistant import inspect_packaging_source
        head, packaging_head = "a"*40, "b"*40
        provider = ProjectPlan("other", "packaging", "project", "packaging", "package")
        def file(name, value):
            data = value.encode()
            return dict(type="file", path="debian/"+name, encoding="base64",
                        size=len(data), content=b64encode(data).decode()), False
        self.remote.side_effect = [
            ({"full_name":"owner/repo", "private":False, "default_branch":"main"}, False),
            ({"name":"main", "commit":{"sha":head}}, False),
            ({"full_name":"other/packaging", "private":False, "default_branch":"debian"}, False),
            ({"name":"debian", "commit":{"sha":packaging_head}}, False),
            HTTPError("https://api.github.com", 404, "Not Found", {}, None),
            file("control", "Source: actual-package\n"),
            file("changelog", "actual-package (1.2-3) unstable; urgency=medium\n"),
            file("rules", "#!/usr/bin/make -f\n"),
        ]
        source = inspect_packaging_source(self.plan, "main", self.cancel, packaging_plan=provider)
        self.assertTrue(source.ready)
        self.assertEqual((source.head, source.packaging_github, source.packaging_branch, source.packaging_head),
                         (head, "other/packaging", "debian", packaging_head))
        self.assertEqual([call.args[2] for call in self.remote.call_args_list[-3:]], [{"ref":packaging_head}]*3)
        self.create_import.assert_not_called()
        self.create_recipe.assert_not_called()

    def test_direct_setup_job_id_remains_compatible_with_old_journal(self):
        from dataclasses import asdict
        from hashlib import sha256
        import json
        from launchpad_desktop.project_assistant import PackagingSource, PackageSetupPlan
        source = PackagingSource("owner/repo", "main", "a"*40, "repo", "1.0", ())
        recipe = CreateRecipe("package", recipe_template("lp", self.plan, "main"), BASE+"ppa",
                              RecipeSettings("", False, (BASE+"ubuntu/noble",)))
        setup = PackageSetupPlan("lp", self.plan, source, ("Title","Summary",""),
                                 "", "", "", recipe, "ppa", ((BASE+"ubuntu/noble","noble"),), False)
        legacy = asdict(setup)
        legacy.pop("packaging_project")
        legacy.pop("packaging_import_link")
        for key in ("packaging_github", "packaging_branch", "packaging_head"):
            legacy["source"].pop(key)
        self.assertEqual(setup.job_id, sha256(json.dumps(legacy, sort_keys=True).encode()).hexdigest())
        self.assertEqual(PackageSetupPlan.from_payload(legacy), setup)


    def test_setup_claim_prevents_duplicate_uncertain_write_across_plans(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from dataclasses import asdict, replace
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.project_assistant import PackagingSource, PackageSetupPlan
        source = PackagingSource("owner/repo", "main", "a"*40, "repo", "1.0", ())
        recipe = CreateRecipe("package", recipe_template("lp", self.plan, "main"), BASE+"ppa",
                              RecipeSettings("", False, (BASE+"ubuntu/noble",)))
        setup = PackageSetupPlan("lp", self.plan, source, ("Title","Summary",""),
                                 "", "", "", recipe, "ppa", ((BASE+"ubuntu/noble","noble"),), True)
        second = replace(setup, source=replace(source, head="b"*40))
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory)/"cache.sqlite")
            for plan in (setup, second):
                cache.create_package_setup("lp", plan.job_id, asdict(plan))
            original = cache.load_package_setup("lp", setup.job_id)
            claimed = cache.claim_package_setup_step("lp", setup.job_id, original, "build:noble")
            self.assertIsNotNone(claimed)
            cache.cancel_package_setup("lp", setup.job_id)
            other = cache.load_package_setup("lp", second.job_id)
            self.assertIsNone(cache.claim_package_setup_step("lp", second.job_id, other, "build:noble"))
            self.assertIsNotNone(cache.claim_package_setup_step("lp", second.job_id, other, "recipe"))


    def _setup_build_fixture(self, *, first_build=True):
        from launchpad_desktop.project_assistant import PackagingSource, PackagingImport, PackageSetupPlan
        head = "a"*40
        self.remote.side_effect = lambda path, *args, **kwargs: (
            ({"name":"main", "commit":{"sha":head}}, False) if "/branches/" in path else
            ({"full_name":"owner/repo", "private":False}, False))
        self.lp.projects["project"].self_link = BASE+"project"
        self.person.self_link = BASE+"~lp"
        archive = BASE+"~lp/+archive/ubuntu/ppa"
        series = (BASE+"ubuntu/noble", BASE+"ubuntu/resolute")
        source = PackagingSource("owner/repo", "main", head, "repo", "1.0", ())
        recipe = CreateRecipe("package", recipe_template("lp", self.plan, "main"), archive,
                              RecipeSettings("", True, series))
        entry = NS(self_link=BASE+"~lp/+recipe/package", owner_link=self.person.self_link,
                   base_git_repository_link=self.repo.self_link, recipe_text=recipe.text,
                   description="", build_daily=True, distroseries=series,
                   daily_build_archive_link=archive, pending_builds=[], completed_builds=[])
        self.person.getRecipe.return_value = entry
        self.person.getPPAByName = Mock(return_value=NS(self_link=archive))
        self.lp.distributions = {"ubuntu": NS(getSeries=Mock(side_effect=lambda name_or_version:
                                                            NS(self_link=BASE+"ubuntu/"+name_or_version)))}
        self.mock("observe_packaging_import", return_value=PackagingImport("ready", self.repo.self_link, head))
        setup = PackageSetupPlan("lp", self.plan, source, ("Title","Summary",""),
                                 BASE+"project", self.repo.self_link, entry.self_link, recipe,
                                 "ppa", ((series[0],"noble"), (series[1],"resolute")), first_build)
        return setup, entry

    def test_setup_first_build_reuses_daily_and_requests_other_exact_series(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.project_assistant import confirm_package_setup, advance_package_setup
        setup, entry = self._setup_build_fixture()
        entry.pending_builds = [
            NS(archive_link=setup.recipe.target, distro_series_link=BASE+"ubuntu/noble",
               pocket="Release", self_link=BASE+"~lp/+recipe/package/+build/1", buildstate="Needs building"),
            NS(archive_link=BASE+"other", distro_series_link=BASE+"ubuntu/resolute",
               pocket="Release", self_link=BASE+"~lp/+recipe/package/+build/2", buildstate="Needs building"),
        ]
        build = self.mock("request_recipe_build", return_value=(BASE+"~lp/+recipe/package/+build/3", "Needs building"))
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory)/"cache.sqlite")
            progress = confirm_package_setup("lp", setup, cache, self.cancel)
            self.assertEqual(progress.state, "complete")
            build.assert_called_once_with("lp", (entry.self_link, "ppa", "resolute"), self.cancel,
                                          target_owner="lp", expected_archive=setup.recipe.target)
            record = cache.load_package_setup("lp", setup.job_id)
            self.assertEqual(record["steps"]["build:noble"]["state"], "observed")
            self.assertEqual(record["steps"]["build:resolute"]["state"], "accepted")
            self.assertEqual(record["steps"]["build:resolute"]["remote_state"], "Needs building")
            self.assertEqual(advance_package_setup("lp", setup.job_id, cache, self.cancel).state, "complete")
            build.assert_called_once()
            self.create_recipe.assert_not_called()

    def test_setup_uncertain_build_reads_back_without_second_post(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.launchpad import WriteUnconfirmed
        from launchpad_desktop.project_assistant import confirm_package_setup, advance_package_setup
        setup, entry = self._setup_build_fixture()
        build = self.mock("request_recipe_build", side_effect=WriteUnconfirmed())
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory)/"cache.sqlite")
            self.assertEqual(confirm_package_setup("lp", setup, cache, self.cancel).state, "unconfirmed")
            self.assertEqual(advance_package_setup("lp", setup.job_id, cache, self.cancel).state, "unconfirmed")
            build.assert_called_once()
            entry.pending_builds = [
                NS(archive_link=setup.recipe.target, distro_series_link=link, pocket="Release",
                   self_link=BASE+"~lp/+recipe/package/+build/"+str(i), buildstate="Needs building")
                for i, (link, _) in enumerate(setup.series_names, 1)
            ]
            self.assertEqual(advance_package_setup("lp", setup.job_id, cache, self.cancel).state, "complete")
            build.assert_called_once()
            steps = cache.load_package_setup("lp", setup.job_id)["steps"]
            self.assertEqual(steps["build:noble"]["state"], "observed")
            self.assertEqual(steps["build:resolute"]["state"], "observed")

    def test_setup_no_first_build_and_changed_branch_no_mutation(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from dataclasses import replace
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.project_assistant import confirm_package_setup
        setup, entry = self._setup_build_fixture(first_build=False)
        build = self.mock("request_recipe_build")
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory)/"cache.sqlite")
            self.assertEqual(confirm_package_setup("lp", setup, cache, self.cancel).state, "complete")
            build.assert_not_called()
            self.assertEqual(self.person.getPPAByName.call_count, 0)
            changed = replace(setup, source=replace(setup.source, head="b"*40))
            self.assertEqual(confirm_package_setup("lp", changed, cache, self.cancel).state, "conflict")
            build.assert_not_called()
            self.create_recipe.assert_not_called()
            self.create_import.assert_not_called()

    def test_setup_recovers_after_provider_read_errors_without_replaying_writes(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from dataclasses import asdict
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.project_assistant import run_package_setup
        setup, entry = self._setup_build_fixture(first_build=False)
        response = self.remote.side_effect
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory)/"cache.sqlite")
            cache.create_package_setup("lp", setup.job_id, asdict(setup))
            for status in (401, 403, 429, 503):
                self.remote.side_effect = HTTPError("https://api.github.com", status, "Unavailable", {}, None)
                progress = run_package_setup("lp", setup.job_id, cache, self.cancel, now=1000)
                self.assertEqual(progress.state, "error")
                self.assertIn("HTTP "+str(status), progress.message)
                self.assertEqual(cache.load_package_setup("lp", setup.job_id)["steps"], {})
            self.remote.side_effect = OSError("offline")
            self.assertEqual(run_package_setup("lp", setup.job_id, cache, self.cancel, now=1000).state, "error")
            self.remote.side_effect = response
            self.assertEqual(run_package_setup("lp", setup.job_id, cache, self.cancel, now=1100).state, "complete")
            self.create_import.assert_not_called()
            self.create_recipe.assert_not_called()
