"""Qt navigation regression: simulate worker completion without network."""
import os
import tempfile
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

try:
    from PySide6.QtCore import QCoreApplication, QEvent, QSettings
    from PySide6.QtWidgets import QApplication
    from shiboken6 import isValid
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 unavailable")
class StartupNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from launchpad_desktop.__main__ import MainWindow
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = QSettings(str(Path(self.temp.name) / "settings.ini"),
                                  QSettings.Format.IniFormat)
        self.settings.setValue("account", "example")
        self.started = []

        def start(window):
            request = window.take_pending()
            if request is None:
                return
            generation, account, target, offset, mode, _, _ = request
            window.job = SimpleNamespace(generation=generation, account=account,
                                         mode=mode, source_name=request[5], cancelled=Event())
            self.started.append((mode, target, offset))

        self.patcher = patch.object(MainWindow, "start_pending", start)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.window = MainWindow(None, self.settings)
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.job = None
        self.window.pending = None
        self.window.pending_account = None
        self.window.close()
        # A queued Python single-shot callback must not touch the disposed UI.
        self.window.closing = True
        self.window.deleteLater()
        # unittest has no QApplication.exec() loop. processEvents() alone does
        # not guarantee delivery of DeferredDelete; leaving these windows alive
        # accumulates widgets, timers and application-wide style repolishing.
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertFalse(isValid(self.window), "navigation fixture leaked its MainWindow")
        self.app.processEvents()

    def test_start_is_separate_from_project_and_provider_navigation(self):
        from PySide6.QtWidgets import QPushButton
        w = self.window
        before = list(self.started)
        w.open_start()
        self.assertEqual(w.view_mode, "start")
        self.assertIs(w.content_stack.currentWidget(), w.start_panel)
        self.assertFalse(w.home_pending)
        self.assertEqual(self.started, before)
        self.assertIsNotNone(w.start_panel.findChild(QPushButton, "startProvider_github"))
        self.assertIsNotNone(w.start_panel.findChild(QPushButton, "startProvider_launchpad"))
        w.open_start_github()
        self.assertIn(w.detail_query[0], ("github_repositories", "github_private_repositories"))
        self.assertTrue(w.github_area_button.isChecked())
        self.assertFalse(w.launchpad_area_button.isChecked())
        w.navigate_back()
        self.assertTrue(w.home_button.isChecked())
        self.assertFalse(w.github_area_button.isChecked())
        self.assertEqual(w.view_mode, "start")
        self.assertIs(w.content_stack.currentWidget(), w.start_panel)

    def test_standalone_github_repository_reuses_source_worker_without_project(self):
        w = self.window
        w.open_start()
        w.open_start_github()
        w.open_standalone_github("example/demo")
        self.assertTrue(w.github_area_button.isChecked())
        self.assertFalse(w.launchpad_area_button.isChecked())
        self.assertEqual(w.view_mode, "github_workspace")
        self.assertIs(w.content_stack.currentWidget(), w.github_workspace)
        self.assertEqual(w.pending[4], "github_source_page")
        self.assertEqual(w.pending[2][:3], ("example/demo", "", "tree"))
        self.assertEqual(w.github_source_context(), (w.github_workspace_scope, "example/demo", "example/demo"))
        w.navigate_back()
        self.assertIn(w.view_mode, ("github_repositories", "github_private_repositories"))

    def test_standalone_repository_compact_menus_keep_existing_routes(self):
        from PySide6.QtWidgets import QPushButton, QTableWidget
        from launchpad_desktop.git_discovery import GitHubSourcePage
        w = self.window
        w.open_start()
        w.open_standalone_github("example/demo")
        scope, key, repo = w.github_source_context()
        head = "a" * 40
        page = GitHubSourcePage(repo, head, "tree", "", (("README.md", "blob", "100644", 30, "b" * 40),))
        w.show_github_source(page, scope, key)
        workspace = w.github_workspace
        table = workspace.findChild(QTableWidget)
        self.assertEqual(table.item(0, 0).text(), "README.md")
        setup = workspace.findChild(QPushButton, "guidedRepository_setup")
        self.assertIsNotNone(setup)
        with patch.object(w, "open_dashboard_package_setup") as guided:
            setup.click()
            guided.assert_called_once_with(repo)
        more = workspace.findChild(QPushButton, "repositoryMoreFunctions")
        lp = workspace.findChild(QPushButton, "repositoryLaunchpadMenu")
        self.assertIsNotNone(more)
        self.assertIsNotNone(lp)
        self.assertEqual(len(more.menu().actions()), 4)
        self.assertEqual(len(lp.menu().actions()), 2)
        with patch.object(w, "request_github_source") as request:
            more.menu().actions()[0].trigger()
            request.assert_called_once_with(scope, key, repo, head, "tags", "", 0)
        with patch.object(w, "open_standalone_launchpad_links") as links:
            lp.menu().actions()[0].trigger()
            links.assert_called_once_with(scope, key, repo)
        with patch.object(w, "open_standalone_target_editor") as targets:
            lp.menu().actions()[1].trigger()
            targets.assert_called_once_with(scope, key, repo)

    def test_standalone_repository_view_clears_after_account_context_change(self):
        w = self.window
        w.open_start()
        w.open_standalone_github("example/demo")
        w.github_workspace_scope = ("other", "", ("github_workspace", "example/demo"))
        w.home_identity_changed()
        self.assertIsNone(w.github_workspace_scope)
        self.assertIsNone(w.github_source_observation)
        self.assertEqual(w.github_workspace_repository, "")
        self.assertIsNone(w.github_source_context())

    def test_launchpad_workspace_opens_without_automatic_package_read(self):
        from PySide6.QtWidgets import QPushButton
        w = self.window
        w.open_start()
        before = list(self.started)
        w.open_launchpad_tools()
        self.assertEqual(w.view_mode, "launchpad_workspace")
        self.assertIs(w.content_stack.currentWidget(), w.launchpad_workspace)
        self.assertEqual(self.started, before)
        self.assertIsNotNone(w.launchpad_workspace.findChild(QPushButton, "launchpadSection_ppas"))
        w.open_launchpad_section("ppas")
        self.assertEqual(w.detail_query[:2], ("team_archives", "example"))
        w.navigate_back()
        self.assertEqual(w.view_mode, "launchpad_workspace")

    def test_start_launchpad_selects_account_resources_directly(self):
        from PySide6.QtWidgets import QPushButton, QLabel
        w = self.window
        w.open_start()
        self.assertEqual(w.start_panel.findChild(QLabel, "startOwner_launchpad").text(), "example")
        w.start_panel.findChild(QPushButton, "startProvider_launchpad").click()
        self.assertEqual(w.detail_query[:2], ("team_archives", "example"))
        w.navigate_back()
        self.assertEqual(w.view_mode, "start")
        w.start_panel.findChild(QPushButton, "startLaunchpadProjects").click()
        self.assertEqual(w.detail_query[0], "owned_projects")
        w.navigate_back()
        self.assertEqual(w.view_mode, "start")
        w.start_panel.findChild(QPushButton, "startLaunchpadTools").click()
        self.assertEqual(w.view_mode, "launchpad_workspace")

    def test_provider_owner_browsing_preserves_account_and_back(self):
        from launchpad_desktop.project_profiles import load_owner_workspace
        w = self.window
        w.open_start()
        w.open_start_launchpad()
        original = load_owner_workspace(self.settings, "example")
        w.browse_provider_owner("launchpad", "other-team")
        self.assertEqual(w.detail_query[:2], ("team_archives", "other-team"))
        w.switch_launchpad_list()
        self.assertEqual(w.detail_query[:2], ("owned_projects", "other-team"))
        w.navigate_back()
        self.assertEqual(w.detail_query[:2], ("team_archives", "other-team"))
        w.browse_provider_owner("github", "other-org")
        self.assertEqual(w.detail_query[:2], ("github_repositories", "other-org"))
        w.refresh_git_scope()
        self.assertEqual(w.detail_query[:2], ("github_repositories", "other-org"))
        w.browse_provider_owner("launchpad", "other-team", projects=True)
        w.refresh_git_scope()
        self.assertEqual(w.detail_query[:2], ("owned_projects", "other-team"))
        self.assertEqual(w.active_account, "example")
        self.assertEqual(load_owner_workspace(self.settings, "example"), original)

    def test_standalone_repository_opens_launchpad_links_and_returns(self):
        w = self.window
        w.open_start()
        w.open_start_github()
        w.open_standalone_github("example/demo")
        scope, key, repo = w.github_source_context()
        w.open_standalone_launchpad_links(scope, key, repo)
        self.assertEqual(w.detail_query[0], "repository_recipes")
        self.assertEqual(w.detail_query[1][0][1], "example/demo")
        w.back_repository_recipes()
        self.assertEqual(w.view_mode, "github_workspace")
        self.assertEqual(w.github_workspace_repository, "example/demo")

    def test_standalone_target_editor_reuses_local_project_policy(self):
        from launchpad_desktop.project_profiles import profile, save_profiles
        w = self.window
        local = profile("Test", repositories=("example/demo", "example/other"))
        save_profiles(self.settings, "example", (local,))
        w.open_start()
        w.open_start_github()
        w.open_standalone_github("example/demo")
        scope, key, repo = w.github_source_context()
        with patch.object(w.home_panel, "edit_project_policy") as edit:
            w.open_standalone_target_editor(scope, key, repo)
            edit.assert_called_once()
            self.assertEqual(edit.call_args.kwargs["project"], local)
            self.assertEqual(edit.call_args.kwargs["repository"], repo)
            self.assertTrue(edit.call_args.kwargs["context_valid"]())
        self.assertEqual(w.view_mode, "github_workspace")

    def test_branch_packaging_target_uses_selected_observed_branch(self):
        from PySide6.QtWidgets import QPushButton, QTableWidget
        from launchpad_desktop.git_discovery import GitHubSourcePage
        from launchpad_desktop.project_profiles import profile, save_profiles
        w = self.window
        local = profile("Test", repositories=("example/demo",))
        save_profiles(self.settings, "example", (local,))
        w.open_standalone_github("example/demo")
        scope, key, repo = w.github_source_context()
        page = GitHubSourcePage(repo, "a" * 40, "branches", "",
                                (("main", "b" * 40, "2026-12-15"), ("feature/test", "c" * 40, "2026-12-14")))
        w.show_github_source(page, scope, key)
        table = w.github_workspace.findChild(QTableWidget)
        table.setCurrentCell(1, 0)
        button = w.github_workspace.findChild(QPushButton, "branchPackagingTargets")
        setup = w.github_workspace.findChild(QPushButton, "branchPackageSetup")
        self.assertIsNotNone(setup)
        with patch.object(w, "open_dashboard_package_setup") as open_setup:
            setup.click()
            open_setup.assert_called_once_with(repo, branch="feature/test")
        with patch.object(w.home_panel, "edit_project_policy") as edit:
            button.click()
            edit.assert_called_once()
            self.assertEqual(edit.call_args.kwargs["seed_branch"], "feature/test")
            self.assertEqual(edit.call_args.kwargs["repository"], repo)
            self.assertTrue(edit.call_args.kwargs["context_valid"]())
            w.github_source_observation = None
            self.assertFalse(edit.call_args.kwargs["context_valid"]())

    def test_ppa_links_use_exact_foreign_archive_and_local_expectations(self):
        from launchpad_desktop.project_profiles import profile, save_profiles, save_package_expectations, PackageExpectation
        from launchpad_desktop.launchpad import DetailRow
        w = self.window
        local = profile("Test", repositories=("example/demo",), ppas=("other/daily",))
        save_profiles(self.settings, "example", (local,))
        rule = PackageExpectation("example/demo", "package", "recipe", "other/daily", "noble", "main")
        save_package_expectations(self.settings, "example", local, (rule,))
        w.open_start()
        w.browse_provider_owner("launchpad", "other")
        w.selected_detail = lambda: DetailRow(("daily", "Daily"))
        w.open_ppa_repository_links()
        self.assertEqual(w.detail_query[:2], ("ppa_repository_links", ("other", "daily", (("Test", rule),))))
        w.navigate_back()
        self.assertEqual(w.detail_query[:2], ("team_archives", "other"))
        w.request_detail("profile_ppa", ("other", "daily"), 0)
        w.open_ppa_repository_links()
        self.assertEqual(w.detail_query[1][:2], ("other", "daily"))
        archive = "https://api.launchpad.net/devel/~other/+archive/ubuntu/daily"
        recipe = "https://api.launchpad.net/devel/~other/+recipe/recipe"
        w.selected_detail = lambda: DetailRow(("example/demo", "recipe"), github_name="example/demo",
                                              recipe_link=recipe, archive_link=archive)
        w.ppa_link_recipe_button.click()
        self.assertEqual(w.detail_query[:2], ("project_overview", (recipe, (("Test", rule),))))
        w.refresh_project_overview()
        self.assertEqual(w.detail_query[:2], ("project_overview", (recipe, (("Test", rule),))))
        w.navigate_back()
        self.assertEqual(w.detail_query[0], "ppa_repository_links")

    def test_launchpad_project_workspace_restores_exact_project(self):
        w = self.window
        w.open_start()
        w.browse_provider_owner("launchpad", "other", projects=True)
        w.request_detail("git_repositories", "first-project", 0)
        self.assertEqual(w.git_project.text(), "first-project")
        self.assertTrue(w.page_heading.text().endswith("first-project"))
        self.assertIn(w.lp_bug_action, w.context_actions.primary)
        w.request_detail("git_repositories", "second-project", 0)
        self.assertEqual(w.git_project.text(), "second-project")
        w.navigate_back()
        self.assertEqual(w.git_project.text(), "first-project")
        w.open_launchpad_bugs()
        self.assertEqual(w.detail_query[:2], ("lp_bugs", ("project", "first-project", "open")))
        w.navigate_back()
        self.assertEqual(w.detail_query[:2], ("git_repositories", "first-project"))
        self.assertEqual(w.active_account, "example")

    def test_ppa_workspace_sections_keep_foreign_owner_and_back_navigation(self):
        w = self.window
        w.open_start()
        w.browse_provider_owner("launchpad", "other")
        w.request_detail("profile_ppa", ("other", "daily"), 0)
        self.assertTrue(w.launchpad_area_button.isChecked())
        self.assertFalse(w.github_area_button.isChecked())
        self.assertEqual(w.ppa_workspace_identity.text(), "other/daily")
        self.assertFalse(w.ppa_workspace_buttons["profile_ppa"].isEnabled())
        self.assertTrue(w.ppa_workspace_buttons["profile_ppa_sources"].isEnabled())
        w.ppa_workspace_buttons["profile_ppa_sources"].click()
        self.assertEqual(w.detail_query[:2], ("profile_ppa_sources", ("other", "daily")))
        w.ppa_workspace_buttons["profile_ppa_binaries"].click()
        self.assertEqual(w.detail_query[:2], ("profile_ppa_binaries", ("other", "daily")))
        w.ppa_workspace_buttons["profile_ppa_details"].click()
        self.assertEqual(w.detail_query[:2], ("profile_ppa_details", ("other", "daily")))
        w.open_ppa_repository_links()
        self.assertEqual(w.detail_query[1][:2], ("other", "daily"))
        w.navigate_back()
        self.assertEqual(w.detail_query[:2], ("profile_ppa_details", ("other", "daily")))
        w.open_launchpad_bugs()
        self.assertEqual(w.detail_query[:2], ("lp_bugs", ("ppa", "other/daily", "open")))
        self.assertEqual(w.active_account, "example")
        w.navigate_back()
        self.assertEqual(w.ppa_workspace_identity.text(), "other/daily")

    def test_scoped_ppa_binary_list_opens_observed_build(self):
        from launchpad_desktop.launchpad import DetailRow
        w = self.window
        w.request_detail("profile_ppa_binaries", ("other", "daily"), 50)
        self.assertFalse(w.build_details.isHidden())
        w.selected_detail = lambda: DetailRow(("bin",), build_link="observed-build", build_kind="binary")
        with patch.object(w, "enqueue_detail") as enqueue:
            w.open_build_details()
            enqueue.assert_called_once_with("build_details", ("observed-build", "binary"))
        self.assertEqual(w.detail_query[:2], ("profile_ppa_binaries", ("other", "daily")))
        w.selected_detail = lambda: DetailRow(("bin",))
        with patch.object(w, "enqueue_detail") as enqueue:
            w.open_build_details()
            enqueue.assert_not_called()

    def test_build_readback_never_changes_binary_publication_cells(self):
        from launchpad_desktop.launchpad import BinaryPublicationRow
        w = self.window
        for mode, cells in (("binaries", ("bin", "1", "noble", "amd64", "Release", "Published")),
                            ("profile_ppa_binaries", ("bin", "1", "noble", "amd64", "Release", "Published")),
                            ("source_chain_binaries", ("bin", "1", "amd64", "Published", "src", "1", "build", "pub"))):
            with self.subTest(mode=mode):
                w.detail_query = (mode, "target", "", "")
                row = BinaryPublicationRow(cells, build_link="build", build_kind="binary", publication_link="pub")
                w.detail_rows = (row,)
                w.on_result(w.generation, "build_changed", SimpleNamespace(link="build", state="Needs building", log_url=""))
                self.assertEqual(w.detail_rows, (row,))
                self.assertIn("Needs building", w.status.text())

    def test_build_source_chain_switch_and_back_preserve_origin(self):
        from launchpad_desktop.build_management import BuildDetails
        w = self.window
        w.request_detail("profile_ppa_binaries", ("other", "daily"), 50)
        w.detail_offset = 50
        details = BuildDetails("build", "binary", "title", "archive", "noble", "amd64",
                               "Successfully built", "", "", "", "", "", "", False, False,
                               "sourcepub", "src", "1")
        w.request_detail("source_chain_builds", details, 0)
        w.switch_publication_chain()
        self.assertEqual(w.detail_query[:2], ("source_chain_binaries", details))
        w.back_publication_chain()
        self.assertEqual(w.detail_query[:2], ("profile_ppa_binaries", ("other", "daily")))
        self.assertEqual(w.pending[3], 50)

    def test_scoped_ppa_source_chain_keeps_owner_publication_and_page(self):
        from launchpad_desktop.launchpad import SourcePublication, SourceDetailRow
        w = self.window
        source = SourcePublication("pkg", "1", "noble", "Release", "Published", "https://api.launchpad.net/devel/source")
        w.request_detail("profile_ppa_sources", ("other", "daily"), 50)
        w.detail_offset = 50
        w.selected_detail = lambda: SourceDetailRow(("pkg", "1", "noble", "Release", "Published"), source=source)
        w.open_publication_chain()
        target = ("daily", source, 50, "other")
        self.assertEqual(w.detail_query[:2], ("source_chain_builds", target))
        w.switch_publication_chain()
        self.assertEqual(w.detail_query[:2], ("source_chain_binaries", target))
        self.assertFalse(w.build_details.isHidden())
        from launchpad_desktop.launchpad import DetailRow
        w.selected_detail = lambda: DetailRow(("bin",), build_link="observed-build", build_kind="binary")
        with patch.object(w, "enqueue_detail") as enqueue:
            w.open_build_details()
            enqueue.assert_called_once_with("build_details", ("observed-build", "binary"))
        w.back_publication_chain()
        self.assertEqual(w.detail_query[:2], ("profile_ppa_sources", ("other", "daily")))
        self.assertEqual(w.pending[3], 50)

    def test_associated_recipe_opens_exact_target_and_status_with_distinct_owners(self):
        from launchpad_desktop.launchpad import DetailRow
        from launchpad_desktop.repository_links import HEADERS
        w = self.window
        archive = "https://api.launchpad.net/devel/~other/+archive/ubuntu/daily"
        recipe = "https://api.launchpad.net/devel/~recipe-owner/+recipe/demo"
        target = (("import", "example/demo"), ("github_repositories", "example", 0))
        w.request_detail("repository_recipes", target, 0)
        w.selected_detail = lambda: DetailRow(("demo", "https://api.launchpad.net/devel/~recipe-owner", "Basisrepository", archive, "Ja", "{git-commit}"),
                                              recipe_link=recipe, archive_link=archive)
        w.repo_recipe_ppa.click()
        self.assertEqual(w.detail_query[:2], ("profile_ppa", ("other", "daily")))
        w.navigate_back()
        self.assertEqual(w.detail_query[:2], ("repository_recipes", target))
        w.repo_recipe_status.click()
        self.assertEqual(w.detail_query[:2], ("team_package_status", ("recipe-owner", recipe, archive)))
        self.assertEqual(w.active_account, "example")
        w.navigate_back()
        w.selected_detail = lambda: DetailRow(("unverified",), recipe_link=recipe)
        w.open_repository_recipe_ppa()
        self.assertEqual(w.detail_query[:2], ("repository_recipes", target))

    def test_ppa_link_package_status_uses_observed_recipe_and_exact_archive(self):
        from launchpad_desktop.launchpad import DetailRow
        w = self.window
        archive = "https://api.launchpad.net/devel/~other/+archive/ubuntu/daily"
        recipe = "https://api.launchpad.net/devel/~other/+recipe/example"
        w.request_detail("ppa_repository_links", ("other", "daily", ()), 0)
        for row in (DetailRow(("example/demo",), github_name="example/demo"),
                    DetailRow(("example/demo",), recipe_link=recipe, archive_link=archive + "-other")):
            w.selected_detail = lambda row=row: row
            w.open_ppa_link_package_status()
            self.assertEqual(w.detail_query[0], "ppa_repository_links")
        w.selected_detail = lambda: DetailRow(("example/demo",), recipe_link=recipe, archive_link=archive)
        w.open_ppa_link_package_status()
        self.assertEqual(w.detail_query[:2], ("team_package_status", ("other", recipe, archive)))
        self.assertEqual(w.active_account, "example")
        w.navigate_back()
        self.assertEqual(w.detail_query[:2], ("ppa_repository_links", ("other", "daily", ())))

    def test_direct_recipe_navigation_keeps_bootstrap(self):
        from launchpad_desktop.cache import Snapshot
        from launchpad_desktop.launchpad import Archive, DetailPage, DetailRow
        window = self.window
        self.assertEqual(self.started, [("archives", None, 0)])
        self.assertEqual(window.active_account, "example")
        bootstrap = window.job
        window.navigation.setCurrentRow(2)
        self.assertFalse(bootstrap.cancelled.is_set())
        self.assertEqual(window.pending[4], "recipes")
        window.on_result(bootstrap.generation, "live",
                         Snapshot((Archive("ppa", "PPA"),), "2026-12-05"))
        window.on_result(bootstrap.generation, "auth_status", True)
        self.assertEqual(window.table.rowCount(), 1)
        self.assertTrue(window.authenticated)
        self.assertEqual(window.navigation.currentRow(), 2)
        self.assertIn("vorgemerkt", window.status.text())
        window.on_finished(bootstrap.generation)
        self.assertEqual(self.started[-1], ("recipes", None, 0))
        page = DetailPage("Recipes", ("Name",), (DetailRow(("example-recipe",)),), 0, False)
        window.on_result(window.job.generation, "detail", page)
        self.assertEqual(window.sources.item(0, 0).text(), "example-recipe")
        self.assertEqual(window.navigation.currentRow(), 2)

    def test_source_and_recipe_page_search_preserves_identity_and_refresh(self):
        from launchpad_desktop.cache import Snapshot
        from launchpad_desktop.launchpad import Archive, SourcePage, SourcePublication, DetailPage, DetailRow
        w = self.window
        bootstrap = w.job
        w.on_result(bootstrap.generation, "live",
                    Snapshot((Archive("ppa", "PPA"),), "2026-12-05"))
        w.on_finished(bootstrap.generation)
        self.assertFalse(w.git_search.isHidden())
        self.assertFalse(w.open_button.isHidden())
        self.assertTrue(w.recipes_button.isHidden())
        page = SourcePage((SourcePublication("alpha", "1.0", "noble", "Release", "Published"),
                           SourcePublication("beta", "2.0", "noble", "Release", "Published")), 0, False, "")
        w.on_result(w.job.generation, "sources", page)
        w.on_finished(w.job.generation)
        w.sources.selectRow(0)
        before = list(self.started)
        w.git_search.setText("BETA")
        self.assertEqual(self.started, before)
        self.assertTrue(w.sources.isRowHidden(0))
        self.assertFalse(w.sources.isRowHidden(1))
        self.assertEqual(w.sources.currentRow(), -1)
        w.sources.selectRow(1)
        self.assertEqual(w.source_rows[w.sources.currentRow()].name, "beta")
        w.open_button.click()
        self.assertTrue(w.sources.isRowHidden(0))
        w.on_result(w.job.generation, "sources", page)
        self.assertTrue(w.sources.isRowHidden(0))
        self.assertEqual(w.git_search.text(), "BETA")
        self.assertIn("2 Einträge", w.detail_title.text())
        w.on_finished(w.job.generation)
        w.request_detail("recipes", None, 0)
        self.assertEqual(w.git_search.text(), "")
        self.assertTrue(w.open_button.isHidden())
        self.assertFalse(w.recipes_button.isHidden())
        recipe_page = DetailPage("Recipes", ("Name",),
                                 (DetailRow(("alpha",), recipe_link="recipe-a"),
                                  DetailRow(("beta",), recipe_link="recipe-b")), 0, False)
        w.on_result(w.job.generation, "detail", recipe_page)
        w.on_finished(w.job.generation)
        w.sources.selectRow(0)
        before = list(self.started)
        w.git_search.setText("beta")
        self.assertEqual(self.started, before)
        self.assertTrue(w.sources.isRowHidden(0))
        self.assertEqual(w.sources.currentRow(), -1)
        w.sources.selectRow(1)
        self.assertEqual(w.selected_detail().recipe_link, "recipe-b")
        w.recipes_button.click()
        self.assertTrue(w.sources.isRowHidden(0))
        w.on_result(w.job.generation, "detail", recipe_page)
        self.assertTrue(w.sources.isRowHidden(0))
        w.git_search.clear()
        self.assertFalse(any(w.sources.isRowHidden(i) for i in range(2)))

    def test_dashboard_uses_contextual_filters_and_compact_ppa_selection(self):
        from launchpad_desktop.launchpad import Archive, BUILD_HEADERS, DetailPage, DetailRow
        from launchpad_desktop.cache import Snapshot
        from launchpad_desktop.dashboard_metrics import DashboardMetrics
        window = self.window
        bootstrap = window.job
        window.on_result(bootstrap.generation, "live",
                         Snapshot((Archive("ppa", "PPA"), Archive("daily", "Daily")), "2026-12-05"))
        window.request_detail("dashboard", "ppa", 0)
        window.on_finished(bootstrap.generation)
        def row(name, state):
            return DetailRow((name, "1", "noble", "amd64", state, "", "ppa"),
                             build_link=name, build_kind="binary")
        rows = (row("one", "Failed to build"), row("two", "Needs building"),
                row("three", "Successfully built"), row("four", "Dependency wait"))
        page = DetailPage("Builds", BUILD_HEADERS, rows, 0, False,
                          dashboard_metrics=DashboardMetrics("ppa", (50, 5, 12, 30, 3), "now"))
        window.on_result(window.job.generation, "detail", page)
        self.assertTrue(window.table.isHidden())
        self.assertFalse(window.dashboard_ppa.isHidden())
        # Project navigation remains in the persistent rail in resource views.
        self.assertFalse(window.project_profiles.isHidden())
        self.assertIs(window.project_profiles.parentWidget(), window.navigation_rail)
        self.assertTrue(window.package_action_bar.isHidden())
        self.assertFalse(window.dashboard_filter_bar.isHidden())
        self.assertEqual(window.dashboard_ppa.count(), 2)
        window.sources.selectRow(1)
        window.dashboard_filters["failed"].click()
        self.assertEqual([window.sources.isRowHidden(i) for i in range(4)], [False, True, True, False])
        self.assertEqual(window.sources.currentRow(), -1)
        self.assertIn("2/4", window.dashboard_filter_count.text())
        self.assertEqual(window.dashboard_panel.values[0].text(), "50")
        self.assertEqual(window.dashboard_panel.values[2].text(), "12")
        self.assertEqual(window.job.mode, "dashboard")
        window.set_view("dashboard")
        self.assertEqual([window.sources.isRowHidden(i) for i in range(4)], [False, True, True, False])
        window.on_result(window.job.generation, "detail", page)
        self.assertTrue(window.sources.isRowHidden(1))
        window.dashboard_filters["all"].click()
        self.assertFalse(any(window.sources.isRowHidden(i) for i in range(4)))
        window.on_finished(window.job.generation)
        window.select_dashboard_ppa(1)
        self.assertEqual(window.table.currentRow(), 1)
        self.assertEqual(self.started[-1], ("dashboard", "daily", 0))
        window.request_detail("github_repositories", "example", 0)
        self.assertTrue(window.dashboard_filter_bar.isHidden())
        self.assertFalse(window.package_action_bar.isHidden())
        window.set_view("sources")
        self.assertFalse(window.table.isHidden())

    def test_dashboard_switches_between_current_and_full_history(self):
        from launchpad_desktop.launchpad import Archive
        from launchpad_desktop.cache import Snapshot
        window = self.window
        bootstrap = window.job
        window.on_result(bootstrap.generation, "live",
                         Snapshot((Archive("ppa", "PPA"),), "2026-12-05"))
        window.request_detail("dashboard", "ppa", 0)
        window.on_finished(bootstrap.generation)
        self.assertEqual(window.dashboard_scope.currentData(), "current")
        self.assertEqual(window.job.source_name, "")
        window.on_finished(window.job.generation)
        window.dashboard_scope.setCurrentIndex(1)
        window.dashboard_scope.activated.emit(1)
        self.assertEqual(window.job.source_name, "history")
        self.assertEqual(window.detail_query, ("dashboard", "ppa", "history", ""))
        window.on_finished(window.job.generation)
        window.refresh_build_view()
        self.assertEqual(window.job.source_name, "history")
        window.on_finished(window.job.generation)
        window.dashboard_scope.setCurrentIndex(0)
        window.dashboard_scope.activated.emit(0)
        self.assertEqual(window.job.source_name, "")

    def test_dashboard_inline_log_opens_exact_build_and_falls_back_to_details(self):
        from unittest.mock import Mock
        from launchpad_desktop.launchpad import Archive, BUILD_HEADERS, DetailPage, DetailRow
        from launchpad_desktop.cache import Snapshot
        window = self.window
        bootstrap = window.job
        window.on_result(bootstrap.generation, "live",
                         Snapshot((Archive("ppa", "PPA"),), "2026-12-05"))
        window.request_detail("dashboard", "ppa", 0)
        window.on_finished(bootstrap.generation)
        self.assertEqual(window.job.mode, "dashboard")
        failed = DetailRow(("plugin", "1", "noble", "amd64", "Failed to build", "", "ppa"),
                           log_url="https://launchpad.net/log-one", build_link="build-one", build_kind="binary")
        other = DetailRow(("plugin", "1", "resolute", "arm64", "Failed to build", "", "ppa"),
                          build_link="build-two", build_kind="binary")
        page = DetailPage("Builds", BUILD_HEADERS, (failed, other), 0, False)
        window.on_result(window.job.generation, "detail", page)
        col = window.sources.columnCount() - 1
        self.assertEqual(window.sources.horizontalHeaderItem(col).text(), "Aktion")
        first = window.sources.cellWidget(0, col)
        second = window.sources.cellWidget(1, col)
        self.assertIn(first.text(), ("Reparieren", "Repair"))
        self.assertIn(second.text(), ("Reparieren", "Repair"))
        scope = (window.active_account, window.detail_query)
        with patch.object(window, "enqueue_detail") as enqueue:
            window.sources.selectRow(1)
            first.click()
            enqueue.assert_called_once_with("packaging_analysis",
                (failed.build_link, failed.build_kind, failed.log_url, None, ""),
                source_name="", build_state="")
            enqueue.reset_mock()
            window.sources.selectRow(0)
            second.click()
            enqueue.assert_called_once_with("packaging_analysis",
                (other.build_link, other.build_kind, "", None, ""), source_name="", build_state="")
            enqueue.reset_mock()
            window.detail_rows = (other, failed)
            window.open_inline_build_log(0, failed, scope)
            enqueue.assert_not_called()
            window.detail_rows = (failed, other)
            window.detail_query = ("dashboard", "other-ppa", "", "")
            window.open_inline_build_log(0, failed, scope)
            enqueue.assert_not_called()

    def test_packaging_analysis_copies_only_candidate_patch(self):
        from PySide6.QtWidgets import QDialog, QPushButton
        from launchpad_desktop.launchpad import DetailPage, DetailRow
        window = self.window
        patch_text = "--- a/debian/control\n+++ b/debian/control\n"
        page = DetailPage("Packaging analysis", ("Check", "Evidence", "Link"), (
            DetailRow(("Candidate rationale", "Advisory only", "")),
            DetailRow(("Candidate diff (not applied)", patch_text, ""))), 0, False)
        window.job.mode = "packaging_analysis"
        before = set(window.findChildren(QDialog))
        window.on_result(window.job.generation, "packaging_analysis", page)
        dialog, = set(window.findChildren(QDialog)) - before
        try:
            button = dialog.findChild(QPushButton, "copyPackagingDiff")
            self.assertIsNotNone(button)
            self.assertFalse(button.isVisible())
            details = dialog.findChild(QPushButton, "packagingAnalysisDetails")
            self.assertTrue(details.isVisible())
            details.click()
            self.assertTrue(button.isVisible())
            button.click()
            self.assertEqual(self.app.clipboard().text(), patch_text)
        finally:
            dialog.close()

    def test_repair_confirmation_keeps_long_diff_scrollable_and_buttons_visible(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QDialog, QPlainTextEdit, QPushButton, QDialogButtonBox
        from launchpad_desktop.package_refresh import PackagingRepair
        diff = "\n".join("+line " + str(i) + " " + "x" * 250 for i in range(650))
        repair = PackagingRepair("owner/demo", "main", "a"*40, "a"*40, "", "", diff, "id",
                                 "repo", "recipe", "owner", "text", "import", "ppa", "series")
        observed = []
        def inspect(accept):
            dialog = self.window.findChild(QDialog, "confirmPackagingRepair")
            try:
                editor = dialog.findChild(QPlainTextEdit, "repairConfirmationDiff")
                buttons = dialog.findChild(QDialogButtonBox, "repairConfirmationButtons")
                submit = dialog.findChild(QPushButton, "acceptPackagingRepair")
                toggle = dialog.findChild(QPushButton, "repairConfirmationDetails")
                collapsed = not editor.isVisible() and not toggle.isChecked()
                toggle.click()
                self.app.processEvents()
                editor.verticalScrollBar().setValue(editor.verticalScrollBar().maximum())
                observed.append((editor.toPlainText(), editor.isReadOnly(), collapsed, editor.isVisible(),
                    editor.verticalScrollBar().maximum(), editor.horizontalScrollBar().maximum(),
                    buttons.isVisible(), submit.isVisible(), dialog.height(),
                    dialog.screen().availableGeometry().height(),
                    buttons.button(QDialogButtonBox.StandardButton.Cancel).isDefault()))
                if accept:
                    submit.click()
                else:
                    buttons.button(QDialogButtonBox.StandardButton.Cancel).click()
            except Exception:
                dialog.reject()
        QTimer.singleShot(0, lambda: inspect(False))
        self.assertFalse(self.window.confirm_packaging_repair(self.window, repair, True))
        QTimer.singleShot(0, lambda: inspect(True))
        self.assertTrue(self.window.confirm_packaging_repair(self.window, repair, True))
        self.assertEqual(len(observed), 2)
        for text, readonly, collapsed, expanded, vertical, horizontal, visible, submit_visible, height, screen, default in observed:
            self.assertEqual(text, diff)
            self.assertTrue(readonly and collapsed and expanded and visible and submit_visible and default)
            self.assertGreater(vertical, 0)
            self.assertGreater(horizontal, 0)
            self.assertLessEqual(height, screen)

    def test_repair_confirmation_explains_recipe_scope_and_existing_source_without_commit(self):
        from dataclasses import replace
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton
        from launchpad_desktop.package_refresh import PackagingRepair, RecipeBranchUpdate
        self.settings.setValue("appearance/language", "de")
        update = RecipeBranchUpdate("old", "a"*40, "old recipe", ("noble", "resolute"),
                                    True, "version", "tree")
        repair = PackagingRepair("owner/demo", "main", "a"*40, "b"*40, "", "", "recipe evidence", "id",
                                 "repo", "recipe", "owner", "text", "import",
                                 "https://api.launchpad.net/devel/~owner/+archive/ubuntu/ppa",
                                 "resolute", recipe_update=update)
        observed = []
        def inspect():
            dialog = self.window.findChild(QDialog, "confirmPackagingRepair")
            try:
                labels = [dialog.findChild(QLabel, name).text() for name in (
                    "repairConfirmationHeading", "repairConfirmationTarget",
                    "repairConfirmationEffects", "repairConfirmationNotice")]
                report = dialog.findChild(QPlainTextEdit, "repairConfirmationDiff")
                hidden = not report.isVisible()
                dialog.findChild(QPushButton, "repairConfirmationDetails").click()
                observed.append((labels, hidden, report.isVisible(), report.toPlainText()))
            finally:
                dialog.reject()
        QTimer.singleShot(0, inspect)
        self.assertFalse(self.window.confirm_packaging_repair(self.window, repair, True))
        QTimer.singleShot(0, inspect)
        self.assertFalse(self.window.confirm_packaging_repair(
            self.window, replace(repair, recipe_update=None, diff=""), True,
            existing_source=True, evidence="existing source evidence"))
        self.assertEqual(len(observed), 2)
        (labels, hidden, expanded, evidence), (same, hidden2, expanded2, evidence2) = observed
        self.assertIn("old → main", labels[1])
        self.assertIn("owner/ppa", labels[1])
        self.assertIn("resolute", labels[1])
        self.assertIn("noble, resolute", labels[2])
        self.assertIn("nur für das ausgewählte Ubuntu-Ziel", labels[2])
        self.assertIn("Kein zusätzlicher GitHub-Commit", labels[2])
        self.assertIn("Kein GitHub-Commit", same[2])
        self.assertNotIn("old → main", same[1])
        self.assertTrue(hidden and expanded and hidden2 and expanded2)
        self.assertEqual(evidence, "recipe evidence")
        self.assertEqual(evidence2, "existing source evidence")

    def test_project_chain_is_direct_visible_tab_and_saves_inline(self):
        from dataclasses import replace
        from launchpad_desktop.project_profiles import profile
        from launchpad_desktop.package_refresh import RefreshTarget
        from launchpad_desktop.preflight import PreflightReport, _chain_steps
        from launchpad_desktop.ui_job_center import chain_key
        w = self.window
        panel = w.home_panel
        project = profile("Core", ("owner/provider", "owner/consumer"))
        w.view_mode = "home"
        w.content_stack.setCurrentWidget(panel)
        panel.show_project(project, ("scope", project.id, project.repositories))
        self.assertEqual([panel.project_tabs.tabText(i) for i in range(panel.project_tabs.count())],
                         ["Pakete", "Paketketten", "Aktivität", "Paket einrichten"])
        base = "https://api.launchpad.net/devel/~owner/+recipe/"
        provider = RefreshTarget("owner/provider", "repo", base+"provider", "provider", "", "import",
            "main", "a"*40, "a"*40, "archive", "noble", "build_available",
            recipe_check="base_target_confirmed")
        consumer = replace(provider, github="owner/consumer", recipe=base+"consumer", name="consumer")
        reports = (PreflightReport(provider, (), "provider", "1", ("libdemo-dev",), (), True),
                   PreflightReport(consumer, (), "consumer", "1", ("consumer",), ("libdemo-dev",), True))
        panel.update_chain_targets(tuple((t.github, t.name, t.archive, t.series,
                                          "available", t, "", t.recipe) for t in (provider, consumer)))
        with patch.object(w, "enqueue_detail") as enqueue:
            panel.project_tabs.setCurrentWidget(panel.chain_tab)
            self.assertIsNotNone(panel.chain_center)
            self.assertFalse(panel.chain_center.isWindow())
            self.assertTrue(panel.chain_plan_button.isEnabled())
            panel.chain_plan_button.click()
            self.assertEqual(enqueue.call_args.args, ("project_preflight", (provider, consumer)))
            self.assertEqual(enqueue.call_args.kwargs["source_name"], ("chain", panel.project_identity))
            panel.show_inline_chain_preview((reports, 0))
            self.assertIsNotNone(panel.chain_graph)
            self.assertFalse(panel.chain_preview.isHidden())
            self.assertEqual(panel.chain_graph.reports, reports)
            panel.chain_save.click()
            raw = self.settings.value(chain_key("example"), "", type=str)
            _, steps = _chain_steps(raw)
            self.assertEqual(steps[1]["needs"], [0])
            self.assertIs(panel.project_tabs.currentWidget(), panel.chain_tab)
            self.assertIsNone(w.job_center)
            self.assertEqual(panel.chain_center.table.rowCount(), 2)
            self.assertIsNotNone(panel.chain_center.graph)
            self.assertGreater(panel.chain_center.graph.nodes[1].x(), panel.chain_center.graph.nodes[0].x())
            panel.chain_center.graph.select_index(1)
            self.assertEqual(panel.chain_center.selected().payload[1], 1)
            self.assertEqual(enqueue.call_args.args, ("job_chain_check", (raw, ())))
            self.assertTrue(panel.chain_preview.isHidden())

    def test_job_center_combines_existing_journals_without_dispatch(self):
        from launchpad_desktop.package_refresh import PackagingRepair, RepairReceipt
        from launchpad_desktop.project_assistant import PackageSetupJob, PackageSetupProgress
        from launchpad_desktop.repair_tracking import tracking_scope, record_tracking
        from launchpad_desktop.ui_job_center import job_rows, chain_key
        import json
        w = self.window
        scope = tracking_scope("example", "git-user")
        receipt = RepairReceipt(PackagingRepair(
            "owner/demo", "main", "a"*40, "b"*40, "", "", "", "id",
            "repo", "recipe", "owner", "text", "import", "ppa", "noble",
            auto_followup=True), "b"*40)
        record_tracking(self.settings, scope, receipt, "waiting", create=True)
        w.setup_jobs_account = "example"
        w.setup_jobs_known = True
        w.home_panel.set_setup_jobs((PackageSetupJob("owner/setup", "main", "ppa",
            PackageSetupProgress("id", "complete", "confirmed", ())),))
        raw = json.dumps({"schema": 1, "scope": "test", "steps": [{
            "name": "chain", "github": "owner/demo", "repository": "repo", "recipe": "recipe",
            "archive": "ppa", "series": "noble", "sha": "b"*40, "branch": "main",
            "identity": "c"*64, "layer": 1, "needs": [], "unresolved": 0}]})
        self.settings.setValue(chain_key("example"), raw)
        with patch.object(w, "repair_tracking_context", return_value=(scope, "git-user")), \
                patch.object(w, "enqueue_detail") as enqueue:
            w.open_job_center()
            rows = job_rows(w)
            self.assertEqual([r.kind for r in rows], ["setup", "repair", "chain"])
            self.assertEqual(rows[0].phase, "complete")
            self.assertEqual(rows[1].phase, "waiting")
            self.assertFalse(rows[1].payload[1].repair.auto_followup)
            self.assertEqual(w.job_center.table.rowCount(), 3)
            enqueue.assert_not_called()
            w.job_center.filter.setCurrentIndex(w.job_center.filter.findData("repair"))
            self.assertEqual(w.job_center.table.rowCount(), 1)
            w.job_center.toggle_selected()
            self.assertEqual(job_rows(w)[1].phase, "paused")
            enqueue.assert_not_called()
            w.job_center.close()

    def test_desktop_chain_save_and_check_use_exact_local_plan(self):
        from launchpad_desktop.ui_job_center import chain_key
        w = self.window
        raw = '{"schema": 1, "scope": "test", "steps": []}'
        with patch.object(w, "open_job_center") as opened, \
                patch.object(w, "enqueue_detail") as enqueue:
            w.save_job_chain(raw, "other")
            self.assertEqual(self.settings.value(chain_key("example"), "", type=str), "")
            opened.assert_not_called()
            w.save_job_chain(raw, "example")
            opened.assert_called_once()
            self.assertEqual(self.settings.value(chain_key("example"), "", type=str), raw)
            enqueue.assert_not_called()
            w.check_job_chain("old plan")
            enqueue.assert_not_called()
            w.check_job_chain(raw)
            self.assertEqual(enqueue.call_args.args, ("job_chain_check", (raw, ())))

    def test_chain_execution_persistence_is_plan_scoped_and_never_resumes_write(self):
        from launchpad_desktop.chain_execution import (load_execution, remember_readback,
                                                        remember_dispatch, ChainReadback, ChainStep)
        from launchpad_desktop.ui_job_center import chain_key
        w = self.window
        raw = '{"schema": 1, "scope": "test", "steps": []}'
        self.settings.setValue(chain_key("example"), raw)
        with patch.object(w, "enqueue_detail") as enqueue:
            w.toggle_job_chain(raw)
            self.assertEqual(load_execution(self.settings, "example", raw)["phase"], "active")
            remember_readback(self.settings, "example", raw, ChainReadback(None, (ChainStep(0, "ready", "build_available"),)))
            self.assertEqual(load_execution(self.settings, "example", raw)["steps"][0]["action"], "")
            remember_dispatch(self.settings, "example", raw, 0, "uncertain")
            w.toggle_job_chain(raw)
            value = load_execution(self.settings, "example", raw)
            self.assertEqual(value["phase"], "paused")
            self.assertEqual(value["steps"][0]["state"], "unconfirmed")
            self.assertEqual(load_execution(self.settings, "other", raw)["phase"], "draft")
            self.assertEqual(load_execution(self.settings, "example", raw+" ")["phase"], "draft")
            enqueue.assert_not_called()

    def test_automatic_chain_requires_live_session_not_persisted_active_phase(self):
        from launchpad_desktop.chain_execution import load_execution, save_execution
        from launchpad_desktop.ui_job_center import chain_key
        w = self.window
        raw = '{"schema": 1, "scope": "test", "steps": []}'
        self.settings.setValue(chain_key("example"), raw)
        value = load_execution(self.settings, "example", raw)
        value["phase"] = "active"
        save_execution(self.settings, "example", value)
        with patch.object(w, "enqueue_detail") as enqueue:
            self.assertFalse(w.monitor_job_chain())
            enqueue.assert_not_called()
            w.job_chain_auto = ("example", "", raw)
            with patch.object(w, "job_chain_session_context", return_value=("other", "", raw)):
                self.assertFalse(w.monitor_job_chain())
            self.assertIsNone(w.job_chain_auto)
            enqueue.assert_not_called()

    def test_chain_repair_request_pauses_session_and_uses_exact_plan(self):
        from launchpad_desktop.chain_execution import load_execution
        from launchpad_desktop.ui_job_center import chain_key
        w = self.window
        raw = '{"schema": 1, "scope": "test", "steps": []}'
        self.settings.setValue(chain_key("example"), raw)
        w.job_chain_auto = ("example", "", raw)
        with patch.object(w, "enqueue_detail") as enqueue:
            w.request_chain_repair(raw+" ", 0, adopt=True)
            enqueue.assert_not_called()
            w.request_chain_repair(raw, 0, adopt=True)
            self.assertIsNone(w.job_chain_auto)
            self.assertEqual(load_execution(self.settings, "example", raw)["phase"], "paused")
            self.assertEqual(enqueue.call_args.args, ("job_chain_repair_plan", (raw, 0, ())))
            w.request_chain_repair(raw, 0)
            self.assertEqual(enqueue.call_args.args, ("job_chain_failure", (raw, 0, ())))

    def test_job_center_does_not_show_other_account_setup_or_chain(self):
        from launchpad_desktop.project_assistant import PackageSetupJob, PackageSetupProgress
        from launchpad_desktop.ui_job_center import job_rows, chain_key
        w = self.window
        w.setup_jobs_account = "other"
        w.home_panel.set_setup_jobs((PackageSetupJob("other/repo", "main", "ppa",
            PackageSetupProgress("id", "waiting", "waiting", ())),))
        self.settings.setValue(chain_key("other"), "not this account")
        with patch.object(w, "repair_tracking_context", return_value=None):
            self.assertEqual(job_rows(w), [])

    def test_repair_tracking_persists_exact_target_without_write_authority(self):
        from launchpad_desktop.package_refresh import PackagingRepair, RepairReceipt, RecipeBranchUpdate
        from launchpad_desktop.repair_tracking import tracking_scope, record_tracking, load_tracking
        scope = tracking_scope("example", "git-user")
        update = RecipeBranchUpdate("old", "a"*40, "old recipe", ("noble", "resolute"),
                                    True, "version", "tree")
        repair = PackagingRepair("owner/demo", "main", "a"*40, "b"*40, "old file", "new file",
                                 "private patch", "id", "repo", "recipe", "owner", "new recipe",
                                 "import", "ppa", "resolute", auto_followup=True, recipe_update=update)
        receipt = RepairReceipt(repair, "b"*40)
        self.assertEqual(record_tracking(self.settings, scope, receipt, "waiting", create=True), (True, ""))
        restored, phase, _ = load_tracking(self.settings, scope)[0]
        self.assertEqual(phase, "waiting")
        self.assertEqual(restored.commit, receipt.commit)
        self.assertEqual(restored.repair.recipe_update.series, update.series)
        self.assertEqual(restored.repair.recipe_text, "new recipe")
        self.assertFalse(restored.repair.auto_followup)
        self.assertEqual(restored.repair.diff, "")
        self.assertNotIn("private patch", self.settings.value(scope))
        self.assertEqual(load_tracking(self.settings, tracking_scope("other", "git-user")), [])
        self.assertEqual(record_tracking(self.settings, scope, restored, "published", "confirmed"), (True, "waiting"))
        self.assertEqual(record_tracking(self.settings, scope, restored, "published", "confirmed"), (False, "published"))

    def test_restored_repair_monitor_only_reads_waiting_target(self):
        from launchpad_desktop.package_refresh import PackagingRepair, RepairReceipt, RepairFollowupPage
        from launchpad_desktop.repair_tracking import tracking_scope, record_tracking, load_tracking
        w = self.window
        w.job = None
        w.pending = None
        w.pending_account = None
        scope = tracking_scope("example", "git-user")
        receipt = RepairReceipt(PackagingRepair(
            "owner/demo", "main", "a"*40, "b"*40, "", "", "", "id",
            "repo", "recipe", "owner", "text", "import", "ppa", "series",
            auto_followup=True), "b"*40)
        record_tracking(self.settings, scope, receipt, "waiting", create=True)
        with patch.object(w, "repair_tracking_context", return_value=(scope, "git-user")), \
                patch.object(w, "enqueue_detail") as enqueue:
            w.monitor_repair_tracking()
            mode, restored = enqueue.call_args.args
            self.assertEqual(mode, "repair_followup")
            self.assertEqual(enqueue.call_args.kwargs, {"source_name": "repair_tracking", "build_state": "git-user"})
            self.assertFalse(restored.repair.auto_followup)
            self.assertEqual(restored.commit, receipt.commit)
            record_tracking(self.settings, scope, receipt, "paused")
            enqueue.reset_mock()
            w.monitor_repair_tracking()
            enqueue.assert_not_called()
            page = RepairFollowupPage("Repair", (), (), 0, False, phase="waiting")
            w.observe_tracked_repair(restored, page)
            self.assertEqual(load_tracking(self.settings, scope)[0][1], "paused")

    def test_closed_repair_dialog_keeps_confirmed_journal_job(self):
        from PySide6.QtWidgets import QDialog
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.package_refresh import PackagingRepair, RepairReceipt
        from launchpad_desktop.project_assistant import package_setup_jobs
        from launchpad_desktop.repair_tracking import register_durable_repair
        w = self.window
        w.job = None
        w.pending = None
        w.authenticated = True
        repair = PackagingRepair("owner/demo", "main", "a"*40, "b"*40, "", "", "", "id",
                                 "repo", "recipe", "owner", "text", "import", "ppa", "series",
                                 auto_followup=True)
        receipt = RepairReceipt(repair, "b"*40)
        path = Path(self.temp.name) / "repair.sqlite"
        cache = Cache(path)
        key = register_durable_repair("example", "git-user", receipt, cache, Event())
        before = set(w.findChildren(QDialog))
        w.show_repair_followup(receipt)
        dialog, = set(w.findChildren(QDialog)) - before
        dialog.close()
        jobs = package_setup_jobs("example", Cache(path))
        self.assertEqual(jobs[0].progress.job_id, key)
        self.assertEqual(jobs[0].progress.state, "waiting")
        self.assertEqual(jobs[0].repair_receipt.commit, receipt.commit)
        cache.cancel_package_setup("example", key)
        self.assertEqual(package_setup_jobs("example", Cache(path))[0].progress.state, "cancelled")

    def test_repair_followup_checks_and_requests_only_after_confirmation(self):
        from PySide6.QtWidgets import QDialog, QPushButton, QMessageBox
        from launchpad_desktop.launchpad import DetailPage
        from launchpad_desktop.package_refresh import PackagingRepair, RepairReceipt, RepairFollowupRow, RefreshTarget
        window = self.window
        window.authenticated = True
        repair = PackagingRepair("owner/demo", "main", "a"*40, "b"*40, "old", "new", "diff", "id",
                                 "repo", "recipe", "team", "text", "import", "ppa", "series")
        receipt = RepairReceipt(repair, "c"*40)
        target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "text", "import", "main",
                               receipt.commit, "b"*40, "ppa", "series", "import_available")
        row = RepairFollowupRow(("Reviewed repair build target", "Exact target", ""),
                                receipt=receipt, reviewed=target)
        page = DetailPage("Repair follow-up", ("Check", "Evidence", "Link"), (row,), 0, False)
        before = set(window.findChildren(QDialog))
        window.show_repair_followup(receipt, page)
        dialog, = set(window.findChildren(QDialog)) - before
        from PySide6.QtWidgets import QPlainTextEdit, QLabel
        report = dialog.findChild(QPlainTextEdit, "repairProgressTechnicalReport")
        self.assertFalse(report.isVisible())
        self.assertTrue(dialog.findChild(QLabel, "repairProgressSteps").isVisible())
        dialog.findChild(QPushButton, "repairProgressDetails").click()
        self.assertTrue(report.isVisible())
        self.assertIn("Exact target", report.toPlainText())
        with patch.object(window, "enqueue_detail") as enqueue, \
             patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as confirm:
            dialog.findChild(QPushButton, "advanceRepairBuild").click()
            enqueue.assert_not_called()
            confirm.return_value = QMessageBox.StandardButton.Yes
            dialog.findChild(QPushButton, "advanceRepairBuild").click()
            self.assertEqual(enqueue.call_args.args, ("repair_followup_write", row))
        before = set(window.findChildren(QDialog))
        window.show_repair_followup(receipt, message="Request accepted")
        dialog, = set(window.findChildren(QDialog)) - before
        with patch.object(window, "enqueue_detail") as enqueue:
            dialog.findChild(QPushButton, "checkRepairStatus").click()
            self.assertEqual(enqueue.call_args.args, ("repair_followup", receipt))
        dialog.close()

    def test_workspace_recipe_and_daily_preserve_draft_across_context_change(self):
        from PySide6.QtWidgets import QPlainTextEdit, QPushButton
        from launchpad_desktop.project_profiles import profile
        from launchpad_desktop.recipe_admin import RecipeConfig, RecipeSettings, RecipeOptions
        w = self.window
        w.authenticated = True
        w.view_mode = "home"
        project = profile("Test", repositories=("example/core",))
        identity = ("scope", project.id, project.repositories)
        w.home_panel.show_project(project, identity)
        details = SimpleNamespace(name="core", link="recipe", current_target="ppa",
                                  daily=True, targets=(), text="old recipe", component_notes=())
        w.show_recipe_editor(details, project_identity=identity)
        recipe = w.home_panel.recipe_page
        self.assertFalse(recipe.isWindow())
        editor = recipe.findChild(QPlainTextEdit)
        editor.setPlainText("edited recipe")
        self.assertTrue(recipe.has_edits())
        config = RecipeConfig("recipe", "core", RecipeSettings("description", True, ()),
                              RecipeOptions((), ()), "", "1", "ppa")
        w.show_recipe_config(config, project_identity=identity)
        daily = w.home_panel.config_page
        self.assertFalse(daily.isWindow())
        daily.findChild(QPlainTextEdit).setPlainText("new description")
        self.assertTrue(daily.has_edits())
        other = profile("Other", repositories=("example/other",))
        w.home_panel.show_project(other, ("scope", other.id, other.repositories))
        self.assertTrue(editor.isReadOnly())
        self.assertTrue(daily.findChild(QPlainTextEdit).isReadOnly())
        self.assertEqual(editor.toPlainText(), "edited recipe")
        w.home_panel.show_project(project, identity)
        self.assertFalse(editor.isReadOnly())
        self.assertFalse(daily.findChild(QPlainTextEdit).isReadOnly())
        self.assertEqual(daily.findChild(QPlainTextEdit).toPlainText(), "new description")
        with patch.object(w, "enqueue_detail") as enqueue:
            recipe.reject()
            daily.reject()
            enqueue.assert_not_called()
        self.assertIsNone(w.home_panel.recipe_page)
        self.assertIsNone(w.home_panel.config_page)

    def test_retry_after_recipe_error_without_switching_views(self):
        window = self.window
        window.navigation.setCurrentRow(2)
        window.on_finished(window.job.generation)
        generation = window.job.generation
        window.on_result(generation, "source_error", "HTTP 503")
        window.on_finished(generation)
        self.assertIn("Rezepte aktualisieren", window.detail_title.text())
        self.assertEqual(window.recipes_button.text(), "Rezepte aktualisieren")
        window.recipes_button.click()
        self.assertEqual(self.started[-2:], [("recipes", None, 0), ("recipes", None, 0)])

    def test_old_account_bootstrap_ignored(self):
        from launchpad_desktop.cache import Snapshot
        from launchpad_desktop.launchpad import Archive
        window = self.window
        old = window.job
        window.account.setText("other")
        window.refresh()
        self.assertTrue(old.cancelled.is_set())
        window.on_result(old.generation, "live",
                         Snapshot((Archive("old", "Old"),), "2026-12-05"))
        window.on_result(old.generation, "auth_status", True)
        self.assertEqual(window.table.rowCount(), 0)
        self.assertFalse(window.authenticated)
        window.on_finished(old.generation)
        self.assertEqual(window.job.account, "other")

    def test_login_result_survives_navigation_without_refresh(self):
        window = self.window
        window.on_finished(window.job.generation)
        window.sign_in()
        login = window.job
        window.navigation.setCurrentRow(2)
        self.assertFalse(login.cancelled.is_set())
        self.assertEqual(window.pending[4], "recipes")
        window.on_result(login.generation, "auth_status", True)
        self.assertTrue(window.authenticated)
        self.assertEqual(window.auth_label.text(), "Launchpad: example · angemeldet")
        self.assertEqual(window.auth_mark.state, "connected")
        window.on_finished(login.generation)
        self.assertEqual(window.job.mode, "recipes")

    def test_queued_login_survives_bootstrap_navigation(self):
        window = self.window
        bootstrap = window.job
        window.sign_in()
        window.navigation.setCurrentRow(2)
        self.assertEqual(window.pending_account[4], "login")
        self.assertEqual(window.pending[4], "recipes")
        self.assertFalse(bootstrap.cancelled.is_set())
        window.on_finished(bootstrap.generation)
        self.assertEqual(window.job.mode, "login")
        window.on_result(window.job.generation, "auth_status", True)
        self.assertTrue(window.authenticated)
        window.on_finished(window.job.generation)
        self.assertEqual(window.job.mode, "recipes")

    def test_cancel_login_ignores_late_success_and_preserves_view(self):
        window = self.window
        window.on_finished(window.job.generation)
        window.sign_in()
        login = window.job
        window.navigation.setCurrentRow(2)
        window.cancel_login()
        self.assertTrue(login.cancelled.is_set())
        window.on_result(login.generation, "auth_status", True)
        self.assertFalse(window.authenticated)
        window.on_finished(login.generation)
        self.assertEqual(window.job.mode, "recipes")

    def test_account_switch_ignores_old_login(self):
        window = self.window
        window.on_finished(window.job.generation)
        window.sign_in()
        login = window.job
        window.account.setText("other")
        window.refresh()
        self.assertTrue(login.cancelled.is_set())
        window.on_result(login.generation, "auth_status", True)
        self.assertFalse(window.authenticated)
        window.on_finished(login.generation)
        self.assertEqual(window.job.account, "other")
        self.assertEqual(window.job.mode, "archives")

    def test_refresh_same_account_preserves_running_login(self):
        window = self.window
        window.on_finished(window.job.generation)
        window.sign_in()
        login = window.job
        window.refresh()
        self.assertFalse(login.cancelled.is_set())
        window.on_result(login.generation, "auth_status", True)
        self.assertTrue(window.authenticated)
        window.on_finished(login.generation)
        self.assertEqual(window.job.mode, "archives")

    def test_installed_version_visible_independent_of_updates(self):
        from launchpad_desktop import __version__
        self.assertEqual(self.window.version_label.text(), "Version " + __version__)
        self.assertEqual(self.window.updates.installed_version.text(),
                         "Installierte Version: " + __version__)

    def test_ppa_click_and_distinct_package_states(self):
        from launchpad_desktop.cache import Snapshot
        from launchpad_desktop.launchpad import Archive, SourcePage, SourcePublication
        window = self.window
        bootstrap = window.job
        window.on_result(bootstrap.generation, "live",
                         Snapshot((Archive("ppa", "PPA"),), "2026-12-05"))
        window.on_finished(bootstrap.generation)
        self.assertEqual(self.started, [("archives", None, 0), ("sources", "ppa", 0)])
        window.table.cellClicked.emit(0, 0)
        self.assertEqual(len(self.started), 2)
        self.assertEqual(self.started[-1], ("sources", "ppa", 0))
        self.assertIn("geladen", window.package_empty.text())
        self.assertTrue(window.sources.isHidden())
        gen = window.job.generation
        window.on_result(gen, "source_error", "HTTP 503")
        self.assertIn("HTTP 503", window.package_empty.text())
        window.on_finished(gen)
        window.open_button.click()
        gen = window.job.generation
        window.on_result(gen, "sources", SourcePage((), 0, False, ""))
        self.assertIn("Keine veröffentlichten Pakete", window.package_empty.text())
        window.on_finished(gen)
        window.open_button.click()
        gen = window.job.generation
        row = SourcePublication("package", "1.0", "noble", "Release", "Published")
        window.on_result(gen, "sources", SourcePage((row,), 0, False, ""))
        self.assertFalse(window.sources.isHidden())
        self.assertTrue(window.package_empty.isHidden())
        self.assertEqual(window.sources.item(0, 0).text(), "package")
        window.on_finished(gen)
        before = len(self.started)
        window.table.cellClicked.emit(0, 0)
        self.assertEqual(len(self.started), before)

    def test_bootstrap_cache_and_live_queue_only_final_selection(self):
        from launchpad_desktop.cache import Snapshot
        from launchpad_desktop.launchpad import Archive
        window = self.window
        bootstrap = window.job
        window.on_result(bootstrap.generation, "cache",
                         Snapshot((Archive("ppa", "PPA"),), "2026-12-05"))
        window.on_result(bootstrap.generation, "live",
                         Snapshot((Archive("other", "Other"), Archive("ppa", "PPA")), "2026-12-06"))
        self.assertEqual(self.started, [("archives", None, 0)])
        window.on_finished(bootstrap.generation)
        self.assertEqual(self.started, [("archives", None, 0), ("sources", "ppa", 0)])

    def test_bootstrap_cache_survives_live_error(self):
        from launchpad_desktop.cache import Snapshot
        from launchpad_desktop.launchpad import Archive
        window = self.window
        bootstrap = window.job
        window.on_result(bootstrap.generation, "cache",
                         Snapshot((Archive("ppa", "PPA"),), "2026-12-05"))
        window.on_result(bootstrap.generation, "error", "HTTP 503")
        window.on_finished(bootstrap.generation)
        self.assertEqual(self.started[-1], ("sources", "ppa", 0))


    def test_home_personal_recipe_list_ignores_selected_team(self):
        from launchpad_desktop.project_profiles import owner_workspace, save_owner_workspace, load_owner_workspace
        window = self.window
        save_owner_workspace(self.settings, "example", owner_workspace("Team", "", "team-owner", True))
        window.open_home_recipes()
        self.assertEqual(window.detail_query[:2], ("team_recipes", "example"))
        self.assertFalse(load_owner_workspace(self.settings, "example").team)
        self.assertEqual(window.pending[4], "team_recipes")
        self.assertEqual(window.pending[2], "example")


    def test_dashboard_failed_build_keeps_exact_context_for_correction(self):
        from launchpad_desktop.__main__ import DashboardBuildContext
        from launchpad_desktop.package_refresh import RefreshTarget
        from launchpad_desktop.build_management import FailedBuild
        window = self.window
        window.view_mode = "home"
        window.home_panel.project_identity = ("scope", "project", ("example/core",))
        failure = FailedBuild("binary", "observed-failed-build", "failed-log",
                              "Failed to build", "amd64")
        archive = "https://api.launchpad.net/devel/~example/+archive/ubuntu/daily"
        target = RefreshTarget("example/core", "repo", "recipe", "daily", "", "import", "main",
                               "head", "head", archive, "noble", "failed",
                               last_build_link="previous-success", failed_builds=(failure,))
        with patch.object(window, "enqueue_detail") as enqueue:
            window.open_project_package_target("example/core", target, "failed")
            self.assertEqual(enqueue.call_args.args, ("packaging_analysis",
                (failure.link, failure.kind, failure.log_url, None, target.recipe)))
            context = enqueue.call_args.kwargs["source_name"]
            self.assertIsInstance(context, DashboardBuildContext)
            self.assertEqual(context.build, failure)
            self.assertEqual((context.recipe, context.archive, context.series), ("recipe", archive, "noble"))
            window.open_dashboard_build_action(context, "details")
            enqueue.assert_called_with("build_details", ("observed-failed-build", "binary"), source_name=context)
            window.open_dashboard_build_action(context, "recipe")
            enqueue.assert_called_with("recipe_details", "recipe")
            enqueue.reset_mock()
            window.home_panel.project_identity = ("other",)
            window.open_dashboard_build_action(context, "details")
            enqueue.assert_not_called()


    def test_project_start_defers_unrelated_ppa_inventory(self):
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.project_profiles import profile, save_profiles, save_selection
        p = profile("Core", ("example/core",))
        save_profiles(self.settings, "example", [p])
        save_selection(self.settings, "example", p)
        self.close_window()
        self.started.clear()
        self.window = MainWindow(None, self.settings, startup_home=True)
        window = self.window
        self.assertEqual(self.started, [("resume", None, 0)])
        self.assertEqual(window.deferred_archives, "example")
        window.open_home()
        self.assertIn("Launchpad-Anmeldung", window.home_panel.project_note.text())
        self.assertTrue(window.home_pending)
        bootstrap = window.job
        window.on_result(bootstrap.generation, "auth_status", True)
        window.on_finished(bootstrap.generation)
        self.assertEqual(self.started[-1], ("home_project", (p.id, p.repositories), 0))
        self.assertNotIn("archives", [x[0] for x in self.started])

    def test_deferred_ppa_list_loaded_when_requested(self):
        window = self.window
        window.job = None
        window.pending = None
        window.deferred_archives = "example"
        window.navigate(1)
        self.assertEqual(self.started[-1], ("archives", None, 0))
        self.assertIsNone(window.deferred_archives)

    def test_deferred_inventory_survives_replaced_pending_view(self):
        window = self.window
        window.job.mode = "resume"
        window.deferred_archives = "example"
        window.navigate(1)
        self.assertEqual(window.pending[4:6], ("archives", "deferred"))
        self.assertEqual(window.deferred_archives, "example")
        generation = window.generation
        window.navigate(3)
        self.assertEqual(window.generation, generation)
        window.navigate(2)
        self.assertEqual(window.pending[4], "recipes")
        self.assertEqual(window.deferred_archives, "example")
        window.on_finished(window.job.generation)
        self.assertEqual(self.started[-1], ("recipes", None, 0))
        window.on_finished(window.job.generation)
        window.navigate(1)
        self.assertEqual(self.started[-1], ("archives", None, 0))
        self.assertIsNone(window.deferred_archives)

    def test_running_deferred_inventory_reused_by_ppa_navigation(self):
        window = self.window
        window.job = None
        window.pending = None
        window.deferred_archives = "example"
        window.navigate(1)
        inventory = window.job
        self.assertEqual(inventory.source_name, "deferred")
        window.navigate(2)
        self.assertEqual(window.pending[4], "recipes")
        window.navigate(3)
        self.assertIs(window.job, inventory)
        self.assertFalse(inventory.cancelled.is_set())
        self.assertIsNone(window.pending)
        self.assertIsNone(window.detail_query)
        self.assertEqual(window.view_mode, "builds")
        self.assertEqual(self.started.count(("archives", None, 0)), 2)


    def test_global_back_restores_resource_route_without_history_loop(self):
        window = self.window
        window.request_detail("recipes", None, 0)
        window.request_detail("github_repositories", "example", 0)
        window.request_detail("github_branches", ("example/core",), 0)
        window.back_button.click()
        self.assertEqual(window.detail_query[:2], ("github_repositories", "example"))
        window.navigate_back()
        self.assertEqual(window.detail_query[:2], ("recipes", None))
        self.assertFalse(window.navigation_restoring)

    def test_global_back_preserves_open_project_tabs(self):
        from PySide6.QtWidgets import QDialog
        from launchpad_desktop.project_profiles import profile
        window = self.window
        home = window.home_panel
        project = profile("Core")
        window.view_mode = "home"
        home.show_project(project, ("scope", project.id, project.repositories))
        first = QDialog(window)
        second = QDialog(window)
        home.attach_read_page("status_page", first, "Status")
        home.attach_read_page("log_page", second, "Log")
        self.assertIs(home.project_tabs.currentWidget(), second)
        window.navigate_back()
        self.assertIs(home.project_tabs.currentWidget(), first)
        self.assertIs(home.log_page, second)
        window.navigate_back()
        self.assertIs(home.project_tabs.currentWidget(), home.packages_tab)
        self.assertIs(home.status_page, first)
