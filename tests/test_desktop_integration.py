"""Offscreen desktop preference test, without claiming native Windows delivery."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf
from unittest.mock import patch

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QMainWindow
except ImportError:
    QApplication = None


@skipIf(QApplication is None, "PySide6 unavailable")
class DesktopTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_result_table_uses_viewport_without_persisting_automatic_widths(self):
        from PySide6.QtWidgets import QTableWidget
        from launchpad_desktop.ui_tables import ResultTable
        from launchpad_desktop.table_state import fit_column_widths
        self.assertEqual(fit_column_widths([180, 400, 100], [180, 800, 100], (0, 1), 1080), [180, 800, 100])
        self.assertEqual(fit_column_widths([180, 400, 100], [180, 800, 100], (0, 1), 400), [180, 400, 100])
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            table = QTableWidget()
            table.resize(1250, 500)
            table.show()
            renderer = ResultTable(table, settings)
            renderer.render("binaries", ("Binärpaket", "Version", "Status"),
                            (("plugin", "2026-" + "1234567890" * 10, "Published"),), ("plugin",))
            self.app.processEvents()
            renderer.fit_viewport()
            self.assertGreaterEqual(sum(renderer.widths()), table.viewport().width() - 2)
            self.assertGreaterEqual(table.rowHeight(0), 34)
            self.assertIsNone(settings.value(renderer.schema))
            table.setColumnWidth(2, 140)
            self.assertEqual(settings.value(renderer.schema)[2], 140)
            table.resize(1500, 500)
            self.app.processEvents()
            renderer.fit_viewport()
            self.assertEqual(table.columnWidth(2), 140)
            self.assertGreaterEqual(sum(renderer.widths()), table.viewport().width() - 2)
            table.setColumnWidth(0, 230)
            renderer.render("binaries", ("Binärpaket", "Version", "Status"),
                            (("plugin", "2026-" + "1234567890" * 10, "Published"),), ("plugin",))
            renderer.fit_viewport()
            self.assertEqual(table.columnWidth(0), 230)
            self.assertEqual(table.columnWidth(2), 140)
            self.assertGreaterEqual(sum(renderer.widths()), table.viewport().width() - 2)
            renderer.reset_widths()
            self.assertIsNone(settings.value(renderer.schema))
            self.assertIsNone(settings.value(renderer.schema + "/manual"))
            table.close()

    def test_github_loading_hides_old_table_and_keeps_retry_message(self):
        from types import SimpleNamespace
        from PySide6.QtWidgets import QLabel, QTableWidget, QWidget, QVBoxLayout
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.ui_tables import ResultTable
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            parent = QWidget()
            layout = QVBoxLayout(parent)
            table = QTableWidget()
            message = QLabel()
            layout.addWidget(table)
            layout.addWidget(message)
            parent.show()
            window = SimpleNamespace(view_mode="github_private_repositories", github_list_message=message, sources=table)
            renderer = ResultTable(table, settings)
            renderer.render("sources", ("Quellpaket", "Version"), (("plugin", "1"),), ("plugin",))
            renderer.clear()
            self.assertEqual(table.columnCount(), 0)
            MainWindow.set_github_list_message(window, "GitHub-Repositories werden geladen …")
            self.assertFalse(table.isVisible())
            self.assertTrue(message.isVisible())
            MainWindow.set_github_list_message(window, "HTTP 503 · Aktualisieren")
            self.assertIn("503", message.text())
            self.assertFalse(table.isVisible())
            renderer.render("github_private_repositories", ("Repository",), (("alice/plugin",),), ("alice/plugin",))
            MainWindow.set_github_list_message(window, "")
            self.assertTrue(table.isVisible())
            self.assertFalse(message.isVisible())
            self.assertEqual(table.horizontalHeaderItem(0).text(), "Repository")
            parent.close()

    def test_project_home_separates_packages_setup_and_jobs(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.ui_package_home import PackageHome
        from launchpad_desktop.project_profiles import profile
        from launchpad_desktop.project_assistant import PackageSetupJob, PackageSetupProgress
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            project = profile("Example", repositories=("alice/plugin",), ppas=("alice/daily",))
            window = Mock(settings=settings, active_account="alice", authenticated=False,
                          setup_jobs_account="alice", setup_jobs_known=True,
                          project_profiles=SimpleNamespace(selected=project, set_discovered_counts=Mock()))
            window.repair_tracking_context.return_value = None
            window.job_chain_auto_active.return_value = False
            home = PackageHome(window)
            window.home_panel = home
            home.show_project(project, project.id)
            home.resize(1000, 700)
            home.show()
            self.app.processEvents()
            self.assertTrue(home.project_table.isVisible())
            self.assertTrue(home.project_task_filter.isVisible())
            self.assertEqual(home.inspector_title.text(), "plugin")
            self.assertTrue(home.inspector_primary.isVisible())
            self.assertIsNone(home.project_table.cellWidget(home.project_table.currentRow(), 4))
            home.inspector_primary.click()
            window.open_project_correction.assert_called_once_with("alice/plugin", "", "recheck")
            home.inspector_github.click()
            window.open_home_repository.assert_called_once_with("alice/plugin")
            self.assertTrue(home.inspector_source.isEnabled())
            self.assertEqual(home.inspector_open.text(), "Repository-Übersicht öffnen")
            window.write_in_progress.return_value = False
            home.inspector_source.click()
            self.assertIs(home.project_tabs.currentWidget(), home.package_workspace)
            window.open_github_source.assert_called_once_with()
            self.assertEqual(home.package_workspace_subtitle.text(), "alice/plugin")
            self.assertFalse(home.package_build_action.isVisible())
            self.assertTrue(home.package_quick_actions["github_source"].isEnabled())
            self.assertFalse(home.package_quick_actions["recipe"].isEnabled())
            home.close_package_workspace()
            home.project_tabs.setCurrentWidget(home.packages_tab)
            window.open_github_source.reset_mock()
            home.project_task_filter.setCurrentIndex(home.project_task_filter.findData("failed"))
            self.assertEqual(home.project_task_filter.currentData(), "failed")
            home.project_task_filter.setCurrentIndex(home.project_task_filter.findData(""))
            self.assertEqual(home.project_task_filter.currentData(), "")
            self.assertEqual([home.project_tabs.tabText(i) for i in range(home.project_tabs.count())],
                             ["Pakete", "Paketketten", "Aktivität", "Paket einrichten"])
            home.inspector_open.click()
            self.assertIs(home.project_tabs.currentWidget(), home.package_workspace)
            self.assertEqual(home.package_workspace_title.text(), "plugin")
            self.assertEqual(home.package_info_labels["repo"].text(), "alice/plugin")
            self.assertFalse(home.package_build_action.isEnabled())
            self.assertTrue(home.package_workspace_nav["deb"].isEnabled())
            self.assertTrue(home.package_workspace_nav[""].isChecked())
            self.assertFalse(home.package_navigation.isHidden())
            self.assertFalse(home.package_workspace_nav["source"].isEnabled())
            self.assertEqual(home.package_build_table.rowCount(), 0)
            window.write_in_progress.return_value = False
            home.package_workspace_nav["github_source"].click()
            window.open_github_source.assert_called_once_with()
            home.package_workspace_nav["deb"].click()
            window.open_deb_inspection.assert_called_once_with()
            from PySide6.QtWidgets import QDialog
            local_deb = QDialog()
            scope = ("alice", "", project.id)
            window.debian_editor_context.return_value = scope
            home.attach_deb_inspection(local_deb, scope, home.package_workspace_key)
            self.assertIs(home.project_tabs.currentWidget(), local_deb)
            self.assertTrue(home.package_workspace_nav["deb"].isChecked())
            home.package_workspace_nav[""].click()
            self.assertIs(home.project_tabs.currentWidget(), home.package_workspace)
            home.package_workspace_nav["deb"].click()
            self.assertIs(home.project_tabs.currentWidget(), local_deb)
            home.dismiss_read_page("deb_page")
            self.assertIsNone(home.deb_page)
            home.project_tabs.setCurrentWidget(home.package_workspace)
            home.package_quick_actions["refresh"].click()
            window.refresh_project_sources.assert_called_once_with(("alice/plugin",), known=True)
            # Verify the exact binary observation tuple, not a mock status.
            from PySide6.QtCore import Qt
            from launchpad_desktop.package_refresh import RefreshTarget
            item = home.project_table.item(home.project_table.currentRow(), 0)
            row = list(home.selected_package_row())
            row[5] = RefreshTarget("alice/plugin", "repo", "recipe", "plugin", "text", "import",
                                   "main", "a" * 40, "", "daily", "noble", "building",
                                   binary_builds=(("amd64", "Needs building", "binary/1"),))
            item.setData(Qt.ItemDataRole.UserRole + 2, tuple(row))
            home.update_package_workspace()
            self.assertEqual(home.package_build_table.rowCount(), 1)
            self.assertEqual(home.package_build_table.item(0, 1).text(), "amd64")
            self.assertEqual(home.package_build_table.item(0, 2).text(), "Needs building")
            home.package_last_build_button.click()
            window.open_project_observed_build.assert_called_once_with("alice/plugin", row[5], "details")
            home.package_workspace_nav["builds"].click()
            self.assertEqual(window.open_project_observed_build.call_count, 2)
            window.open_project_observed_build.assert_called_with("alice/plugin", row[5], "details")
            home.close_package_workspace()
            home.project_tabs.setCurrentWidget(home.packages_tab)
            self.assertFalse(home.setup_panel.isVisible())
            self.assertFalse(home.setup_job_panel.isVisible())
            home.project_tabs.setCurrentWidget(home.chain_tab)
            self.assertTrue(home.chain_plan_button.isVisible())
            self.assertTrue(home.chain_center.isVisible())
            self.assertFalse(home.chain_center.isWindow())
            self.assertFalse(home.project_table.isVisible())
            home.project_tabs.setCurrentWidget(home.setup_tab)
            self.assertTrue(home.setup_panel.isVisible())
            self.assertTrue(home.setup_job_panel.isVisible())
            job = PackageSetupJob("alice/plugin", "main", "archive", PackageSetupProgress("job", "waiting", "Import pending", ()))
            home.set_setup_jobs((job,))
            self.assertIs(home.project_tabs.currentWidget(), home.setup_tab)
            home.project_tabs.setCurrentWidget(home.jobs_tab)
            self.assertTrue(home.activity_center.isVisible())
            self.assertFalse(home.activity_center.isWindow())
            self.assertEqual(home.activity_center.table.rowCount(), 1)
            self.assertEqual(home.activity_center.selected().payload.progress.job_id, "job")
            self.assertFalse(home.setup_panel.isVisible())
            self.assertFalse(home.setup_job_panel.isVisible())
            home.begin_project_picker("alice")
            self.assertTrue(home.picker.isVisible())
            self.assertFalse(home.project_tabs.isVisible())
            home.close_project_picker()
            self.assertTrue(home.project_tabs.isVisible())
            other = profile("Other", repositories=("alice/other",))
            home.show_project(other, other.id)
            self.assertEqual(home.project_tabs.currentIndex(), 0)
            self.assertTrue(home.project_table.isVisible())
            home.close()


    def test_project_tools_are_embedded_and_close_to_package_workspace(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from PySide6.QtWidgets import QDialog
        from PySide6.QtCore import Qt
        from launchpad_desktop.ui_package_home import PackageHome
        from launchpad_desktop.project_profiles import profile
        from launchpad_desktop.ui_debian_editor import DebianEditor
        from launchpad_desktop.packaging_draft import DraftFile
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            project = profile("Example", repositories=("alice/plugin",))
            window = Mock(settings=settings, active_account="alice", authenticated=False,
                          setup_jobs_known=True, project_profiles=SimpleNamespace(selected=project, set_discovered_counts=Mock()))
            home = PackageHome(window)
            context = ("alice", "actor", project.id)
            window.debian_editor_context.return_value = context
            home.show_project(project, project.id)
            home.show()
            parent = QMainWindow()
            parent.authenticated = False
            parent.review_debian_editor = lambda editor: None
            parent.commit_debian_editor = lambda editor: None
            target = SimpleNamespace(github="alice/plugin", branch="main",
                                     github_sha="a"*40, archive="ppa", series="noble")
            snapshot = SimpleNamespace(target=target, omitted=(),
                files=(DraftFile("debian/control", "Source: plugin\\n", "Source: plugin\\n", "100644"),))
            editor = DebianEditor(parent, snapshot, context)
            home.attach_editor(editor)
            self.assertIs(home.project_tabs.currentWidget(), editor)
            self.assertFalse(editor.isWindow())
            window.write_in_progress.return_value = False
            self.assertFalse(home.package_navigation.isHidden())
            self.assertTrue(home.package_workspace_nav["source"].isChecked())
            self.assertFalse(home.package_workspace_nav["patches"].isEnabled())
            home.package_workspace_nav["source"].click()
            self.assertTrue(home.package_workspace_nav["source"].isChecked())
            from launchpad_desktop.build_management import FailedBuild
            from launchpad_desktop.__main__ import DashboardBuildContext
            observed = FailedBuild("binary", "observed", "log", "Failed to build", "amd64")
            target.recipe = "recipe"
            target.failed_builds = (observed,)
            context = DashboardBuildContext(project.id, target.github, target.recipe,
                                            target.archive, target.series, observed)
            self.assertTrue(editor.matches_observed_build(context))
            self.assertFalse(editor.matches_observed_build(DashboardBuildContext(
                project.id, "other/repo", target.recipe, target.archive, target.series, observed)))
            inline_log = QDialog(parent)
            home.attach_build_log(inline_log, context)
            self.assertIs(home.project_tabs.currentWidget(), editor)
            self.assertIs(editor.output_pages["log_page"][0], inline_log)
            self.assertFalse(inline_log.isWindow())
            self.assertTrue(home.package_workspace_nav["log"].isChecked())
            inline_analysis = QDialog(parent)
            home.attach_repair_analysis(inline_analysis, context)
            self.assertEqual(editor.output_tabs.count(), 3)
            inline_analysis.reject()
            self.assertNotIn("analysis_page", editor.output_pages)
            editor.set_context_valid(False)
            self.assertEqual(editor.output_tabs.count(), 1)
            self.assertFalse(editor.output_pages)
            editor.set_context_valid(True)
            editor.finished_write = True
            editor.close()
            self.assertIsNone(home.editor_page)
            self.assertIs(home.project_tabs.currentWidget(), home.packages_tab)
            log = QDialog(parent)
            log.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            home.attach_build_log(log)
            self.assertIs(home.project_tabs.currentWidget(), log)
            self.assertFalse(log.isWindow())
            log.close()
            self.assertIsNone(home.log_page)
            self.assertIs(home.project_tabs.currentWidget(), home.packages_tab)
            status = QDialog(parent)
            status.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            home.attach_package_status(status)
            self.assertIs(home.project_tabs.currentWidget(), status)
            self.assertFalse(status.isWindow())
            build = QDialog(parent)
            build.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            home.attach_build_details(build)
            self.assertIs(home.project_tabs.currentWidget(), build)
            self.assertFalse(build.isWindow())
            analysis = QDialog(parent)
            analysis.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            home.attach_repair_analysis(analysis)
            self.assertIs(home.project_tabs.currentWidget(), analysis)
            self.assertFalse(analysis.isWindow())
            self.assertFalse(status.isVisible())
            self.assertFalse(build.isVisible())
            # Replace a hidden tab and verify that the obsolete page does
            # not remain registered or cause a pending action to be accepted.
            results = []
            status.finished.connect(results.append)
            replacement = QDialog(parent)
            replacement.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            home.attach_package_status(replacement)
            self.assertEqual(results, [QDialog.DialogCode.Rejected])
            self.assertIs(home.status_page, replacement)
            self.assertEqual(home.project_tabs.indexOf(status), -1)
            self.assertIs(home.project_tabs.currentWidget(), replacement)
            home.project_tabs.setCurrentWidget(analysis)
            self.assertFalse(replacement.isVisible())
            other = profile("Other", repositories=("alice/other",))
            home.show_project(other, other.id)
            self.assertIsNone(home.status_page)
            self.assertIsNone(home.build_page)
            self.assertIsNone(home.analysis_page)
            self.assertEqual(home.project_tabs.count(), 4)
            self.assertIs(home.project_tabs.currentWidget(), home.packages_tab)
            home.close()
            parent.close()

    def test_unavailable_tray_does_not_hide_window_even_if_preferred(self):
        from launchpad_desktop.ui_desktop import DesktopIntegration
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            window = QMainWindow()
            with patch("launchpad_desktop.ui_desktop.QSystemTrayIcon.isSystemTrayAvailable", return_value=False):
                integration = DesktopIntegration(window, settings)
                self.assertFalse(integration.keep_open.isChecked())
                self.assertFalse(integration.notices.isChecked())
                integration.keep_open.setChecked(True)
                self.assertFalse(integration.should_hide())
                self.assertTrue(settings.value("desktop/keep_open", type=bool))
                integration.close()
            window.close()

    def test_original_icon_render_and_ico(self):
        from launchpad_desktop.app_brand import app_icon, ICON_SIZES, write_windows_icon
        icon = app_icon()
        self.assertFalse(icon.isNull())
        self.assertEqual({(s.width(), s.height()) for s in icon.availableSizes()},
                         {(s, s) for s in ICON_SIZES})
        with TemporaryDirectory() as directory:
            path = Path(directory) / "app.ico"
            write_windows_icon(path)
            self.assertGreater(path.stat().st_size, 1000)


    def test_unmapped_package_button_opens_assistant_for_clicked_repository(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.launchpad import DetailRow, DetailPage
        from launchpad_desktop.package_refresh import comparison_from_page
        github = "owner/suiteosd"
        row = DetailRow((github, "OSD plugin"), github_name=github)
        review = comparison_from_page(github, DetailPage("Test", (), (), 0, False, "No mapping"))
        window = SimpleNamespace(job=None, pending=None, detail_query=("github_repositories", "owner"),
                                 detail_rows=[row], repo_inline_reviews={github: review},
                                 settings=None, active_account="lp",
                                 open_project_assistant=Mock(), enqueue_detail=Mock())
        window.package_row_key = lambda row: MainWindow.package_row_key(window, row)
        with patch("launchpad_desktop.__main__.read_association", return_value=""):
            MainWindow.inline_package_action(window, github)
        window.open_project_assistant.assert_called_once_with(github=github, package_setup=True, repository_link="")
        window.enqueue_detail.assert_not_called()


    def test_daily_package_task_uses_account_repository_list_not_project_filter(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.__main__ import MainWindow
        window = SimpleNamespace(write_in_progress=lambda: False, active_account="lp", settings=None,
                                 github_connection=SimpleNamespace(owner=lambda: "alice",
                                     state=SimpleNamespace(state="connected")),
                                 github_owner=SimpleNamespace(text=lambda: "other"),
                                 request_detail=Mock(), open_settings=Mock(), status=Mock())
        MainWindow.open_package_tasks(window)
        window.request_detail.assert_called_once_with("github_private_repositories", "alice", 0)
        window.request_detail.reset_mock()
        window.github_connection.state.state = "disconnected"
        MainWindow.open_package_tasks(window)
        window.request_detail.assert_called_once_with("github_repositories", "other", 0)


    def test_team_package_history_uses_exact_recipe(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.launchpad import DetailRow
        row = DetailRow(("plugin",), recipe_link="https://api.launchpad.net/devel/~team/+recipe/plugin")
        window = SimpleNamespace(selected_detail=lambda: row, repo_inline_reviews={},
                                 detail_query=("team_recipes", "team"), request_detail=Mock())
        window.package_row_key = lambda row: MainWindow.package_row_key(window, row)
        MainWindow.open_package_build_history(window)
        window.request_detail.assert_called_once_with("recipe_builds", row.recipe_link, 0)

    def test_dashboard_failed_build_opens_exact_log_or_details(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.build_management import FailedBuild
        from launchpad_desktop.__main__ import DashboardBuildContext
        failure = FailedBuild("recipe", "failed-link", "failed-log", "Failed to build")
        identity = ("scope", "project", ("owner/repo",))
        window = SimpleNamespace(write_in_progress=lambda: False, active_account="lp",
                                 home_panel=SimpleNamespace(project_identity=identity),
                                 enqueue_detail=Mock(), repair_build=Mock(), request_detail=Mock(), open_home_recipe=Mock())
        target = SimpleNamespace(recipe="recipe", archive="archive", series="noble", binary_build_state="",
                                 last_build_link="successful-link", failed_builds=(failure,))
        MainWindow.open_project_package_target(window, "owner/repo", target, "failed")
        context = DashboardBuildContext(identity, "owner/repo", "recipe", "archive", "noble", failure)
        window.repair_build.assert_called_once_with("failed-link", "recipe", "failed-log", "recipe", context)
        window.repair_build.reset_mock()
        target.failed_builds = (FailedBuild("binary", "failed-binary", "", "Dependency wait", "amd64"),)
        MainWindow.open_project_package_target(window, "owner/repo", target, "failed")
        context = DashboardBuildContext(identity, "owner/repo", "recipe", "archive", "noble", target.failed_builds[0])
        window.repair_build.assert_called_once_with("failed-binary", "binary", "", "recipe", context)
        window.repair_build.reset_mock()
        target.failed_builds = ()
        MainWindow.open_project_package_target(window, "owner/repo", target, "failed")
        window.request_detail.assert_called_once_with("recipe_builds", "recipe", 0)
        window.repair_build.assert_not_called()
        window.enqueue_detail.assert_not_called()
        window.open_home_recipe.assert_not_called()

    def test_dashboard_upload_rejection_opens_observed_log_before_repair(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.__main__ import MainWindow, DashboardBuildContext
        from launchpad_desktop.build_management import FailedBuild
        failure = FailedBuild("recipe", "build/123", "https://launchpad.net/upload-log", "Failed to upload")
        identity = ("scope", "project", ("owner/repo",))
        window = SimpleNamespace(write_in_progress=lambda: False, active_account="lp",
                                 home_panel=SimpleNamespace(project_identity=identity),
                                 enqueue_detail=Mock(), repair_build=Mock())
        target = SimpleNamespace(recipe="recipe", archive="archive", series="noble", failed_builds=(failure,))
        MainWindow.open_project_package_target(window, "owner/repo", target, "failed")
        context = DashboardBuildContext(identity, "owner/repo", "recipe", "archive", "noble", failure)
        window.enqueue_detail.assert_called_once_with("log", failure.log_url, source_name=context,
                                                      build_state=(failure.link, "recipe", "recipe"))
        window.repair_build.assert_not_called()
        from dataclasses import replace
        failure = replace(failure, state="Failed to build")
        target.failed_builds = (failure,)
        window.enqueue_detail.reset_mock()
        MainWindow.open_project_package_target(window, "owner/repo", target, "failed")
        context = DashboardBuildContext(identity, "owner/repo", "recipe", "archive", "noble", failure)
        window.enqueue_detail.assert_called_once_with("log", failure.log_url, source_name=context,
                                                      build_state=(failure.link, "recipe", "recipe"))
        window.repair_build.assert_not_called()

    def test_dashboard_multiple_failed_builds_select_exact_attempt(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.build_management import FailedBuild
        from launchpad_desktop.__main__ import DashboardBuildContext
        identity = ("scope", "project", ("owner/repo",))
        window = SimpleNamespace(write_in_progress=lambda: False, active_account="lp",
                                 home_panel=SimpleNamespace(project_identity=identity), enqueue_detail=Mock(),
                                 repair_build=Mock())
        target = SimpleNamespace(target="recipe / noble", recipe="recipe", archive="archive", series="noble", failed_builds=(
            FailedBuild("binary", "one", "log-one", "Failed to build", "amd64"),
            FailedBuild("binary", "two", "log-two", "Failed to build", "arm64")))
        with patch("launchpad_desktop.__main__.QInputDialog.getItem",
                   return_value=("2. Binär-Build · arm64 · Failed to build", True)):
            MainWindow.open_project_package_target(window, "owner/repo", target, "failed")
        context = DashboardBuildContext(identity, "owner/repo", "recipe", "archive", "noble", target.failed_builds[1])
        window.repair_build.assert_called_once_with("two", "binary", "log-two", "recipe", context)
        window.job = SimpleNamespace(source_name=context)
        window.view_mode = "home"
        self.assertEqual(MainWindow.current_dashboard_build_context(window), context)
        window.home_panel.project_identity = ("scope", "other", ())
        self.assertIsNone(MainWindow.current_dashboard_build_context(window))


    def test_late_github_probe_does_not_restart_completed_project(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.__main__ import MainWindow
        project = SimpleNamespace(id="p", repositories=("alice/core",))
        old = ("lp", "alice", "lp", False)
        new = ("lp", "alice", "lp", True)
        panel = SimpleNamespace(scope=old, project_identity=(old, project.id, project.repositories),
                                begin=Mock(), sync_editor_context=Mock(), project_reviews={"alice/core": ("observed",)})
        window = SimpleNamespace(active_account="lp", home_preview_scope=lambda: new,
                                 home_panel=panel, view_mode="home", home_pending=False,
                                 update_start_provider_owners=Mock(),
                                 project_profiles=SimpleNamespace(selected=project))
        MainWindow.home_identity_changed(window, probe=True)
        window.update_start_provider_owners.assert_called_once_with()
        self.assertFalse(window.home_pending)
        self.assertEqual(panel.project_identity, (new, project.id, project.repositories))
        self.assertEqual(panel.project_reviews, {"alice/core": ("observed",)})
        panel.scope = new
        window.home_preview_scope = lambda: ("lp", "other", "lp", True)
        MainWindow.home_identity_changed(window, probe=True)
        self.assertEqual(window.update_start_provider_owners.call_count, 2)
        self.assertTrue(window.home_pending)

    def test_reopening_observed_project_does_not_repeat_scan(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.__main__ import MainWindow
        project = SimpleNamespace(id="p", repositories=("alice/core",))
        scope = ("lp", "alice", "lp", True)
        panel = SimpleNamespace(project_identity=(scope, project.id, project.repositories),
                                project_reviews={"alice/core": ("observed",)}, project_check_refs=(),
                                show_project=Mock())
        window = SimpleNamespace(active_account="lp", home_preview_scope=lambda: scope,
                                 home_panel=panel, write_in_progress=lambda: False,
                                 refresh_selected_project=Mock())
        MainWindow.show_home_project(window, project)
        panel.show_project.assert_called_once_with(project, panel.project_identity)
        window.refresh_selected_project.assert_not_called()
