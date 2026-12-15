"""Offscreen UI integration tests, intentionally independent of live accounts."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@skipIf(QApplication is None, "PySide6 unavailable")
class ContextViewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from launchpad_desktop.__main__ import MainWindow
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        settings = QSettings(str(Path(self.temp.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.window = MainWindow(None, settings)
        self.addCleanup(self.window.close)

    def test_build_log_shows_confirmed_diagnosis_and_keeps_raw_log(self):
        from PySide6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton
        from launchpad_desktop.launchpad import LogPreview, missing_install_files
        path = "tools/missing.py"
        raw = f"dh_install: warning: package missing files: {path}\ndh_install: error: missing files, aborting\n"
        for text, expected in ((raw, True), (raw.splitlines()[0], False)):
            with self.subTest(diagnosed=expected):
                before = set(self.window.findChildren(QDialog))
                self.window.show_log("https://launchpad.net/example/log",
                                     LogPreview(text, False, missing_install_files(text)))
                dialog, = set(self.window.findChildren(QDialog)) - before
                try:
                    labels = [label.text() for label in dialog.findChildren(QLabel)]
                    self.assertEqual(any("Packaging-Fehler: fehlende Quelldateien" in label
                                         or "Packaging error: missing source files" in label
                                         for label in labels), expected)
                    self.assertEqual(path in labels, expected)
                    self.assertEqual(dialog.findChild(QPlainTextEdit).toPlainText(), text)
                    buttons = [button.text() for button in dialog.findChildren(QPushButton)]
                    self.assertTrue(any(label in buttons for label in
                                        ("Original-Buildlog öffnen", "Open original build log")))
                finally:
                    dialog.close()

    def test_repair_button_is_visible_without_known_error_class(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QDialog, QPushButton
        from launchpad_desktop.launchpad import LogPreview
        window = self.window
        url = "https://launchpad.net/example/log"
        target = ("https://api.launchpad.net/devel/example/build", "binary", "")
        preview = LogPreview("unrecognized failure\n", False)
        before = set(window.findChildren(QDialog))
        with patch.object(window, "enqueue_detail") as enqueue:
            window.show_log(url, preview, analysis_target=target)
            dialog, = set(window.findChildren(QDialog)) - before
            try:
                button = dialog.findChild(QPushButton, "buildLogPackagingAnalysis")
                self.assertIsNotNone(button)
                self.assertTrue(button.isVisible())
                self.assertTrue(button.isEnabled())
                self.assertIs(dialog.layout().itemAt(1).widget(), button)
                self.assertIn(button.text(), ("Korrektur vorbereiten …", "Prepare repair …"))
                button.click()
                enqueue.assert_called_once_with("packaging_analysis",
                    (target[0], target[1], url, preview, target[2]), build_state="")
            finally:
                dialog.close()

    def test_build_log_shows_other_findings_with_line_evidence(self):
        from PySide6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton
        from launchpad_desktop.launchpad import LogPreview, build_log_findings
        raw = "ordinary output\nfoo.cpp:3:9: error: missing declaration\n"
        before = set(self.window.findChildren(QDialog))
        self.window.show_log("https://launchpad.net/example/log",
                             LogPreview(raw, False, findings=build_log_findings(raw)))
        dialog, = set(self.window.findChildren(QDialog)) - before
        try:
            label = dialog.findChild(QLabel, "buildLogFindings")
            self.assertIsNotNone(label)
            self.assertIn("L2: foo.cpp:3:9: error: missing declaration", label.text())
            editor = dialog.findChild(QPlainTextEdit)
            self.assertEqual(editor.toPlainText(), raw)
            dialog.findChild(QPushButton, "uploadLogDetailsToggle").click()
            toggle = dialog.findChild(QPushButton, "buildLogRepairToggle")
            hints = dialog.findChild(QLabel, "buildLogRepairHints")
            self.assertFalse(hints.isVisible())
            toggle.click()
            self.assertTrue(hints.isVisible())
            self.assertIn("Build-Depends", hints.text())
            toggle.click()
            self.assertFalse(hints.isVisible())
            jump = dialog.findChild(QPushButton, "buildLogJumpToEvidence")
            jump.click()
            self.assertEqual(editor.textCursor().selectedText(), "foo.cpp:3:9: error: missing declaration")
        finally:
            dialog.close()

    def test_ppa_table_only_in_relevant_views(self):
        window = self.window
        self.assertFalse(window.table.isHidden())
        for mode in ("recipes", "github_private_runs", "repository_recipes", "copies", "source_chain_builds"):
            window.set_view(mode)
            self.assertTrue(window.table.isHidden(), mode)
        window.set_view("sources")
        self.assertFalse(window.table.isHidden())

    def test_build_and_binary_views_use_compact_ppa_and_exact_filters(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QTableWidgetItem
        w = self.window
        w.table.setRowCount(2)
        for index, name in enumerate(("daily", "stable")):
            w.table.setItem(index, 0, QTableWidgetItem(name))
        w.table.selectRow(0)
        for mode, filter_widget, state in (
                ("builds", w.state_filter, "Failed to build"),
                ("binaries", w.binary_status, "Published")):
            w.set_view(mode)
            self.assertTrue(w.table.isHidden())
            self.assertFalse(w.dashboard_ppa.isHidden())
            self.assertFalse(w.ppa_pane.isHidden())
            self.assertTrue(w.ppa_menu.isHidden())
            self.assertEqual(w.dashboard_ppa.count(), 2)
            self.assertTrue(w.build_refresh.isHidden())
            self.assertEqual(w.binary_refresh.isHidden(), mode != "binaries")
            w.source_filter.setText("plugin")
            filter_widget.setCurrentIndex(filter_widget.findData(state))
            with patch.object(w, "request_detail") as request:
                w.dashboard_ppa.setCurrentIndex(1)
                w.dashboard_ppa.activated.emit(1)
                request.assert_called_once_with(mode, "stable", 0, "plugin", state)
            self.assertEqual(w.table.currentRow(), 1)
            w.set_view(mode)
            self.assertEqual(w.dashboard_ppa.currentData(), 1)
            w.context_actions.populate()
            self.assertNotIn(w.build_refresh.text(), [a.text() for a in w.context_actions.menu.actions()])
        w.set_view("sources")
        self.assertFalse(w.table.isHidden())
        self.assertFalse(w.ppa_menu.isHidden())
        self.assertTrue(w.dashboard_ppa.isHidden())
        self.assertEqual(w.table.currentRow(), 1)
        w.set_view("recipe_builds")
        self.assertIn(w.build_refresh, w.context_actions.overflow)

    def test_ppa_creation_has_single_visible_entry_and_settings_stay_reachable(self):
        from unittest.mock import patch
        w = self.window
        w.set_view("sources")
        menu = w.ppa_menu.menu()
        menu.aboutToShow.emit()
        self.assertEqual([a.text() for a in menu.actions()],
                         ["PPA-Einstellungen", "Architekturen", "Abhängigkeiten"])
        with patch.object(w, "open_ppa_creation") as create:
            w.resource_new.click()
            create.assert_called_once_with()
        w.set_view("recipes")
        self.assertTrue(w.ppa_menu.isHidden())

    def test_dashboard_cards_only_on_dashboard(self):
        self.window.set_view("dashboard")
        self.assertFalse(self.window.dashboard_panel.isHidden())
        self.window.set_view("recipes")
        self.assertTrue(self.window.dashboard_panel.isHidden())

    def test_context_sensitive_help_matches_action(self):
        window = self.window
        window.set_view("recipes")
        self.assertIn("erneut laden", window.recipes_button.toolTip())
        window.set_view("project_overview")
        self.assertIn("Zurück", window.recipes_button.toolTip())
        window.set_view("github_private_workflows")
        self.assertIn("starten", window.actions_command.toolTip())
        window.set_view("github_private_runs")
        self.assertIn("abbrechen", window.actions_command.toolTip())
        self.assertEqual(window.actions_command.toolTip(), window.actions_command.accessibleDescription())

    def test_connection_controls_remain_visible_in_all_views(self):
        from launchpad_desktop.github_connection import GitHubConnection
        window = self.window
        window.github_connection.receive(GitHubConnection("connected-user", "connected"))
        window.github_owner.setText("public-other")
        for mode in ("sources", "recipes", "github_repositories", "github_private_repositories"):
            window.set_view(mode)
            self.assertFalse(window.github_connection.label.isHidden())
            self.assertEqual(window.updates.owner(), "connected-user")
        self.assertTrue(window.github_owner.isHidden())

    def test_interrupted_global_connection_probe_retries(self):
        controls = self.window.github_connection
        controls.finished(("old",), True)
        self.assertEqual(controls.requested, ("old",))
        controls.requested = ("explicit",)
        controls.finished(("old",), True)
        self.assertEqual(controls.requested, ("explicit",))
        controls.disconnected()
        self.assertIsNone(controls.requested)
        self.assertFalse(controls.timer.isActive())

    def test_account_controls_and_secondary_operations_are_grouped(self):
        window = self.window
        self.assertFalse(window.settings_dialog.isVisible())
        window.settings_button.click()
        self.app.processEvents()
        self.assertTrue(window.settings_dialog.isVisible())
        self.assertEqual(window.settings_tabs.count(), 4)
        self.assertEqual(window.settings_tabs.tabText(2), "Paketvorlagen")
        self.assertEqual(window.settings_tabs.tabText(window.ai_settings_index), "KI")
        self.assertTrue(window.settings_tabs.widget(2).isAncestorOf(window.codex.templates))
        self.assertTrue(window.codex.group is not None)
        window.settings_dialog.close()
        self.assertFalse(window.settings_dialog.isVisible())
        window.set_view("sources")
        self.assertLessEqual(len(window.context_actions.primary), 2)
        window.context_actions.populate()
        labels = [action.text() for action in window.context_actions.menu.actions()]
        self.assertIn("Paket entfernen", labels)
        self.assertIn("Mehrere Pakete kopieren", labels)
        self.assertNotIn("Rezept erstellen", labels)
        window.set_view("recipes")
        window.context_actions.populate()
        labels = [action.text() for action in window.context_actions.menu.actions()]
        self.assertIn("Rezept erstellen", labels)
        self.assertIn("Daily-Einstellungen", labels)
        self.assertNotIn("Paket entfernen", labels)
        window.set_view("github_private_repositories")
        window.context_actions.populate()
        labels = [action.text() for action in window.context_actions.menu.actions()]
        self.assertIn("Repository erstellen", labels)
        self.assertNotIn("Git-Import erstellen", labels)
        self.assertLessEqual(len(window.context_actions.primary), 2)

    def test_confirmed_github_mark_and_unverified_state(self):
        from launchpad_desktop.github_connection import GitHubConnection
        window = self.window
        self.assertEqual(window.github_connection.mark.state, "unknown")
        window.github_connection.receive(GitHubConnection("test", "connected"))
        mark = window.github_connection.mark
        self.assertEqual(mark.state, "connected")
        self.assertFalse(mark.pixmap().isNull())
        self.assertEqual(mark.accessibleName(), "Anmeldung bestätigt")
        window.github_connection.receive(GitHubConnection("test", "unverified"))
        self.assertEqual(mark.state, "unverified")
        self.assertNotEqual(mark.accessibleName(), "Anmeldung bestätigt")

    def test_dashboard_empty_table_not_displayed_and_status_fixed(self):
        window = self.window
        window.set_view("dashboard")
        self.assertTrue(window.sources.isHidden())
        self.assertEqual(window.status.parentWidget(), window.statusBar())
        window.set_view("sources")
        self.assertTrue(window.sources.isHidden())
        self.assertFalse(window.package_empty.isHidden())
        window.set_package_state("")
        self.assertFalse(window.sources.isHidden())

    def test_header_stays_compact_when_window_grows(self):
        window = self.window
        window.show()
        for width, height in ((1000, 650), (1500, 900)):
            window.resize(width, height)
            self.app.processEvents()
            central = window.centralWidget()
            self.assertLess(window.navigation_splitter.geometry().top(),
                            5 * window.fontMetrics().height() + 40)
            self.assertGreater(window.navigation_splitter.height(), central.height() * 0.65)
            self.assertLessEqual(window.connection_bar.height(),
                                 2 * window.fontMetrics().height() + 12)

    def test_update_permission_failure_does_not_change_github_login(self):
        from launchpad_desktop.github_connection import GitHubConnection
        window = self.window
        window.github_connection.receive(GitHubConnection("test", "connected"))
        window.updates.receive("test", (None, "HTTP 403"))
        self.assertEqual(window.github_connection.mark.state, "connected")
        self.assertEqual(window.updates.mark.state, "unverified")
        self.assertEqual(window.updates.button.text(), "Updates: Zugriff prüfen")
        window.updates.receive("test", (None, ""))
        self.assertEqual(window.updates.mark.state, "connected")

    def test_ppa_list_height_tracks_rows_and_is_bounded(self):
        window = self.window
        window.table.setRowCount(2)
        window.fit_ppa_list()
        small = window.ppa_pane.maximumHeight()
        window.table.setRowCount(20)
        window.fit_ppa_list()
        large = window.ppa_pane.maximumHeight()
        self.assertGreater(large, small)
        window.table.setRowCount(100)
        window.fit_ppa_list()
        self.assertEqual(window.ppa_pane.maximumHeight(), large)
        window.set_view("recipes")
        self.assertTrue(window.ppa_pane.isHidden())
        self.assertTrue(window.package_empty.isHidden())

    def test_git_provider_navigation_and_scopes_are_separate(self):
        window = self.window
        window.set_view("owned_projects")
        self.assertEqual(window.navigation.currentRow(), 6)
        self.assertEqual(window.git_scope.count(), 3)
        self.assertEqual(window.git_scope.findData("github_repositories"), -1)
        window.set_view("github_private_repositories")
        self.assertEqual(window.navigation.currentRow(), 7)
        self.assertEqual(window.git_scope.count(), 2)
        self.assertEqual(window.git_scope.currentData(), "github_private_repositories")
        self.assertEqual(window.git_scope.findData("owned_projects"), -1)
        window.set_view("github_private_jobs")
        self.assertEqual(window.navigation.currentRow(), 7)
        window.set_view("repository_recipes")
        self.assertEqual(window.navigation.currentRow(), 7)
        self.assertTrue(window.git_scope.isHidden())
        window.set_view("git_repositories")
        self.assertEqual(window.navigation.currentRow(), 6)
        self.assertEqual(window.git_scope.currentData(), "git_repositories")
        window.set_view("repository_recipes")
        self.assertEqual(window.navigation.currentRow(), 6)

    def test_navigation_icons_are_theme_aware_and_complete(self):
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QColor, QIcon, QPalette
        from launchpad_desktop.ui_appearance import NAV_GLYPHS
        nav = self.window.navigation
        self.assertEqual(len(NAV_GLYPHS), nav.count())
        self.assertEqual(len(set(NAV_GLYPHS)), nav.count())
        before = nav.item(0).icon().cacheKey()
        palette = nav.palette()
        palette.setColor(QPalette.ColorRole.Text, QColor("#e4e4e4"))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#101010"))
        nav.setPalette(palette)
        self.app.processEvents()
        self.assertNotEqual(nav.item(0).icon().cacheKey(), before)
        for i in range(nav.count()):
            icon = nav.item(i).icon()
            for mode in (QIcon.Mode.Normal, QIcon.Mode.Selected):
                image = icon.pixmap(QSize(20, 20), mode).toImage()
                self.assertFalse(image.isNull())
                self.assertTrue(any(image.pixelColor(x, y).alpha() > 0
                                    for y in range(image.height()) for x in range(image.width())))

    def test_context_new_actions_only_in_creation_views(self):
        w = self.window
        for mode, label in (("sources", "+ PPA"), ("recipes", "+ Rezept"),
                            ("owned_projects", "+ Git-Import"), ("github_private_repositories", "+ Repository")):
            w.set_view(mode)
            self.assertFalse(w.resource_new.isHidden())
            self.assertEqual(w.resource_new.text(), label)
            self.assertFalse(w.project_assistant_button.isHidden())
        for mode in ("builds", "binaries", "copies", "github_private_jobs"):
            w.set_view(mode)
            self.assertTrue(w.resource_new.isHidden())
            self.assertTrue(w.project_assistant_button.isHidden())

    def test_repository_navigation_is_primary_and_package_management_remains_available(self):
        w = self.window
        for mode in ("github_repositories", "github_private_repositories"):
            w.set_view(mode)
            self.assertIn(w.github_branches, w.context_actions.primary)
            self.assertIn(w.github_actions, w.context_actions.primary)
            self.assertIn(w.repo_recipes, w.context_actions.overflow)
            w.context_actions.populate()
            self.assertIn(w.repo_recipes.text(), [action.text() for action in w.context_actions.menu.actions()])
        w.set_view("repository_recipes")
        self.assertFalse(w.project_assistant_button.isHidden())
        w.context_actions.populate()
        self.assertIn(w.repo_mapping_edit.text(), [action.text() for action in w.context_actions.menu.actions()])

    def test_project_profile_opens_explicit_foreign_ppa_without_account_switch(self):
        from unittest.mock import patch
        from launchpad_desktop.project_profiles import profile
        w = self.window
        w.active_account = "me"
        w.project_profiles.set_account("me")
        p = profile("yaVDR", ["seahawk1986/repo"], ["yavdr"], ["other/ppa"])
        w.project_profiles.store([p], p)
        w.set_view("dashboard")
        self.assertFalse(w.project_profiles.isHidden())
        self.assertIs(w.project_profiles.parentWidget(), w.navigation_rail)
        self.assertFalse(w.project_resource_menu.isHidden())
        # The persistent rail retains project identity; the existing resource menu opens exact targets.
        action = next(a for a in w.project_resource_menu.menu().actions()
                      if a.text() == "PPA · other/ppa")
        with patch.object(w, "request_detail") as request:
            action.trigger()
            request.assert_called_once_with("profile_ppa", ("other", "ppa"), 0)
        self.assertEqual(w.active_account, "me")
        with patch.object(w, "load_home_preview"):
            w.open_home()
        self.assertEqual(w.view_mode, "home")
        self.assertFalse(w.project_profiles.isHidden())
        self.assertIs(w.project_profiles.parentWidget(), w.navigation_rail)
        w.set_view("sources")
        self.assertFalse(w.project_profiles.isHidden())
        other = profile("Other", ["someone/else"])
        w.project_profiles.store([p, other], p)
        with patch.object(w, "load_home_preview"):
            w.project_profiles.activate_project_item(w.project_profiles.project_list.topLevelItem(1))
        self.assertEqual(w.view_mode, "home")
        self.assertEqual(w.project_profiles.selected, other)
        self.assertIs(w.project_profiles.parentWidget(), w.navigation_rail)
        w.set_view("sources")
        with patch.object(w, "load_home_preview"):
            w.project_profiles.activate_project_item(w.project_profiles.project_list.topLevelItem(1))
        self.assertEqual(w.view_mode, "home")
        self.assertEqual(w.project_profiles.selected, other)
        self.assertTrue(w.project_profiles.manage_up.isEnabled())
        self.assertFalse(w.project_profiles.manage_down.isEnabled())

    def test_profile_owner_group_keeps_connected_identity(self):
        from unittest.mock import patch
        from launchpad_desktop.project_profiles import profile
        w = self.window
        w.active_account = "me"
        w.project_profiles.set_account("me")
        p = profile("yaVDR", ["seahawk1986/*"])
        w.project_profiles.store([p], p)
        with patch.object(w, "request_detail") as request:
            w.project_profiles.activate(False)
            request.assert_called_once_with("github_repositories", "seahawk1986", 0)
        self.assertEqual(w.active_account, "me")
        self.assertFalse(w.project_profiles.actions.isEnabled())

    def test_profile_chain_uses_existing_repository_owner(self):
        from unittest.mock import patch
        from launchpad_desktop.project_profiles import profile
        w = self.window
        w.active_account = "me"
        w.project_profiles.set_account("me")
        p = profile("VDR-Suite", ["owner/repo"])
        w.project_profiles.store([p], p)
        with patch.object(w.github_connection, "owner", return_value="connected"), patch.object(w, "request_detail") as request:
            w.project_profiles.chain.click()
            request.assert_called_once_with("repository_recipes", (("", "owner/repo"), ("github_private_repositories", "connected", 0)), 0)
        self.assertEqual(w.navigation.currentRow(), 7)

    def test_delete_dialog_requires_checkbox_exact_name_and_final_yes(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLineEdit, QMessageBox
        from launchpad_desktop.repository_delete import DeletePreview
        w = self.window
        before = DeletePreview("github", "owner", "owner/repo", "owner/repo", "123", True, "warning")
        def fill(dialog):
            check = dialog.findChild(QCheckBox)
            name = dialog.findChild(QLineEdit)
            buttons = dialog.findChild(QDialogButtonBox)
            delete = next(b for b in buttons.buttons()
                          if buttons.buttonRole(b) == QDialogButtonBox.ButtonRole.DestructiveRole)
            self.assertFalse(delete.isEnabled())
            name.setText("owner/repo")
            self.assertFalse(delete.isEnabled())
            check.setChecked(True)
            name.setText("wrong/repo")
            self.assertFalse(delete.isEnabled())
            name.setText("owner/repo")
            self.assertTrue(delete.isEnabled())
            return QDialog.DialogCode.Accepted
        with patch.object(QDialog, "exec", new=fill), patch.object(
                QMessageBox, "warning", return_value=QMessageBox.StandardButton.No), patch.object(w, "enqueue_detail") as request:
            w.confirm_repository_delete(before)
            request.assert_not_called()
        with patch.object(QDialog, "exec", new=fill), patch.object(
                QMessageBox, "warning", return_value=QMessageBox.StandardButton.Yes), patch.object(w, "enqueue_detail") as request:
            w.confirm_repository_delete(before)
            request.assert_called_once_with("repository_delete", before)

    def test_delete_dialog_cancel_does_not_open_final_confirmation(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QDialog, QMessageBox
        from launchpad_desktop.repository_delete import DeletePreview
        w = self.window
        before = DeletePreview("github", "owner", "owner/repo", "owner/repo", "123", True)
        with patch.object(QDialog, "exec", return_value=QDialog.DialogCode.Rejected), patch.object(
                QMessageBox, "warning") as confirm, patch.object(w, "enqueue_detail") as request:
            w.confirm_repository_delete(before)
            confirm.assert_not_called()
            request.assert_not_called()

    def test_project_context_and_sort_order_persist(self):
        from launchpad_desktop.project_profiles import profile
        w = self.window
        w.active_account = "me"
        w.project_profiles.set_account("me")
        a, b = profile("A"), profile("B")
        w.project_profiles.store([a, b], b)
        w.project_profiles.move(-1)
        self.assertEqual(w.project_profiles.profiles, (b, a))
        self.assertEqual(w.project_context.currentText(), "B")
        w.set_view("sources")
        self.assertFalse(w.project_context.isHidden())
        w.project_profiles.set_account("me")
        self.assertEqual(w.project_profiles.selected, b)
        w.project_context.setCurrentIndex(0)
        self.assertIsNone(w.project_profiles.selected)
        self.assertEqual(w.view_mode, "home")
        self.assertIs(w.content_stack.currentWidget(), w.home_panel)

    def test_archive_confirmation_uses_connected_actor_and_selected_repository(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from PySide6.QtWidgets import QMessageBox
        w = self.window
        for status in ("Aktiv", "Archiviert"):
            row = SimpleNamespace(github_name="team/repo", cells=("", "", "", "", "", status))
            with patch.object(w, "selected_detail", return_value=row), patch.object(
                    w.github_connection, "owner", return_value="me"), patch.object(
                    QMessageBox, "question", return_value=QMessageBox.StandardButton.No), patch.object(w, "enqueue_detail") as request:
                w.open_github_archive()
                request.assert_not_called()
            with patch.object(w, "selected_detail", return_value=row), patch.object(
                    w.github_connection, "owner", return_value="me"), patch.object(
                    QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes), patch.object(w, "enqueue_detail") as request:
                w.open_github_archive()
                previous = status == "Archiviert"
                request.assert_called_once_with("github_archive", ("me", "team/repo", previous, not previous))


    def test_project_resources_menu_works_in_other_views(self):
        from unittest.mock import patch
        from launchpad_desktop.project_profiles import profile
        w = self.window
        w.active_account = "me"
        w.project_profiles.set_account("me")
        p = profile("yaVDR", ["seahawk1986/*", "owner/repo"], ["yavdr"], ["other/ppa"])
        w.project_profiles.store([p], p)
        w.set_view("sources")
        self.assertFalse(w.project_resource_menu.isHidden())
        menu = w.project_resource_menu.menu()
        with patch.object(w, "request_detail") as request:
            menu.actions()[0].trigger()
            request.assert_called_once_with("github_repositories", "seahawk1986", 0)
        with patch.object(w, "open_profile_resource") as open_resource:
            menu.actions()[1].menu().actions()[1].trigger()
            open_resource.assert_called_once_with("github", "owner/repo", True)

    def test_project_overview_preserves_legacy_owner_navigation(self):
        from unittest.mock import patch
        from launchpad_desktop.project_profiles import profile
        w = self.window
        w.active_account = "me"
        w.project_profiles.set_account("me")
        p = profile("yaVDR", ["seahawk1986/*"])
        w.project_profiles.store([p], p)
        with patch.object(w, "request_detail") as request:
            w.open_project_github(p)
            request.assert_called_once_with("github_repositories", "seahawk1986", 0)
        self.assertEqual(w.active_account, "me")

    def test_navigation_opens_unique_project_owner_without_switching_login(self):
        from unittest.mock import patch
        from launchpad_desktop.project_profiles import profile
        w = self.window
        w.active_account = "me"
        w.project_profiles.set_account("me")
        p = profile("yaVDR", ["seahawk1986/*"])
        w.project_profiles.store([p], p)
        with patch.object(w, "request_detail") as request:
            w.navigate(7)
            request.assert_called_once_with("github_repositories", "seahawk1986", 0)
        self.assertEqual(w.active_account, "me")
