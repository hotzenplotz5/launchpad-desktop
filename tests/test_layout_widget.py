"""Offscreen verification of the new Qt-only presentation helpers."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf

try:
    from PySide6.QtCore import Qt, QSettings
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@skipIf(QApplication is None, "PySide6 unavailable")
class LayoutWidgetTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_status_text_preserved_and_icon_only_for_status_column(self):
        from launchpad_desktop.ui_layout import status_item
        item = status_item("builds", "Build-Status", "Failed to build")
        self.assertEqual(item.text(), "Failed to build")
        self.assertFalse(item.icon().isNull())
        self.assertIn("Fehler", item.data(Qt.ItemDataRole.AccessibleDescriptionRole))
        other = status_item("builds", "Paket / Build", "Failed to build")
        self.assertTrue(other.icon().isNull())

    def test_hidden_ppa_sizes_not_overwritten_on_close(self):
        from launchpad_desktop.__main__ import MainWindow
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            window = MainWindow(None, settings)
            window.show()
            self.app.processEvents()
            window.ppa_splitter.setSizes([170, 400])
            window.window_layout.remember_ppa()
            saved = list(window.window_layout.ppa_sizes)
            window.set_view("recipes")
            self.assertTrue(window.ppa_pane.isHidden())
            window.close()
            self.assertEqual(settings.value("layout/ppa_sizes"), saved)
            restored = MainWindow(None, settings)
            self.addCleanup(restored.close)
            self.assertEqual(restored.window_layout.ppa_sizes, saved)
            self.assertFalse(restored.ppa_pane.isHidden())

    def test_outside_and_oversized_frame_fits_screen(self):
        from PySide6.QtCore import QRect
        from launchpad_desktop.ui_layout import bounded_frame
        screen = QRect(0, 0, 1280, 720)
        for frame in (QRect(3000, 10, 800, 600), QRect(-1000, -1000, 2400, 1000),
                      QRect(20, 20, 500, 300)):
            self.assertTrue(screen.contains(bounded_frame(frame, screen)))
        self.assertEqual(bounded_frame(QRect(20, 20, 500, 300), screen),
                         QRect(20, 20, 500, 300))

    def test_reset_preserves_accounts_and_other_preferences(self):
        from launchpad_desktop.ui_layout import reset_window_settings
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            settings.setValue("account", "test")
            settings.setValue("github/connected_owner", "test-gh")
            settings.setValue("appearance/theme", "dark")
            settings.setValue("layout/geometry", "old")
            settings.setValue("desktop/keep_open", True)
            reset_window_settings(settings)
            self.assertFalse(settings.contains("layout/geometry"))
            self.assertFalse(settings.value("desktop/keep_open", type=bool))
            self.assertEqual(settings.value("account"), "test")
            self.assertEqual(settings.value("github/connected_owner"), "test-gh")
            self.assertEqual(settings.value("appearance/theme"), "dark")

    def test_navigation_click_does_not_hide_main_window(self):
        from PySide6.QtTest import QTest
        from launchpad_desktop.__main__ import MainWindow
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            window = MainWindow(None, settings)
            try:
                window.resize(900, 600)
                window.show()
                self.app.processEvents()
                before = window.width()
                for row in (2, 1, 0, 3, 5, 6, 7, 1):
                    item = window.navigation.item(row)
                    QTest.mouseClick(window.navigation.viewport(), Qt.MouseButton.LeftButton,
                                     pos=window.navigation.visualItemRect(item).center())
                    self.app.processEvents()
                    self.assertTrue(window.isVisible())
                    self.assertFalse(window.isMinimized())
                    self.assertEqual(window.width(), before)
            finally:
                window.close()


    def test_repeated_theme_refresh_does_not_reapply_global_style(self):
        from unittest.mock import Mock, patch
        from launchpad_desktop import ui_appearance
        app = Mock()
        dark_palette = ui_appearance.desktop_palette(True)
        app.palette.return_value = dark_palette
        app.styleSheet.return_value = ui_appearance.desktop_workspace_style()
        with patch.object(ui_appearance, "QApplication") as application:
            application.instance.return_value = app
            self.assertTrue(ui_appearance.refresh_theme_palette("dark"))
            app.setPalette.assert_not_called()
            app.setStyleSheet.assert_not_called()
            self.assertFalse(ui_appearance.refresh_theme_palette("light"))
            app.setPalette.assert_called_once_with(ui_appearance.desktop_palette(False))
            app.setStyleSheet.assert_not_called()
            app.styleSheet.return_value = ""
            ui_appearance.refresh_theme_palette("dark")
            app.setStyleSheet.assert_called_once_with(ui_appearance.desktop_workspace_style())

    def test_dashboard_theme_switch_pairs_text_and_surface(self):
        from PySide6.QtGui import QPalette, QColor
        from PySide6.QtWidgets import QPushButton
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.ui_appearance import status_color, apply_theme
        def luminance(color):
            rgb = color.getRgbF()[:3]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
            return sum(a * b for a, b in zip(linear, (.2126, .7152, .0722)))
        def contrast(a, b):
            x, y = sorted((luminance(a), luminance(b)))
            return (y + .05) / (x + .05)
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            settings.setValue("appearance/theme", "dark")
            window = MainWindow(None, settings)
            try:
                window.open_home()
                window.show()
                home = window.home_panel
                home.render([dict(kind="github", owner="example", error="", entries=[
                    dict(name="example/core", state="package_current", stale=False, ppa="daily",
                         checked="today", key="example/core")])])
                for theme in ("dark", "light", "dark"):
                    window.theme_choice.setCurrentIndex(window.theme_choice.findData(theme))
                    self.app.processEvents()
                    dark = theme == "dark"
                    palette = self.app.palette()
                    r = QPalette.ColorRole
                    self.assertEqual(home.dark, dark)
                    self.assertEqual(palette.color(r.Base).lightness() < 128, dark)
                    for fg, bg in ((r.WindowText, r.Window), (r.Text, r.Base),
                                   (r.Text, r.AlternateBase), (r.ButtonText, r.Button)):
                        self.assertGreaterEqual(contrast(palette.color(fg), palette.color(bg)), 4.5)
                    table = home.tables["github"][1]
                    self.assertEqual(table.item(0, 0).text(), "example/core")
                    self.assertEqual(table.item(0, 3).foreground().color(), QColor(status_color("package_current", dark)))
                    self.assertIn(palette.color(r.Base).name(), home.styleSheet())
                    self.assertIsInstance(table.cellWidget(0, 4), QPushButton)
                    for state in ("package_current", "available", "building", "failed"):
                        for bg in (r.Base, r.AlternateBase):
                            self.assertGreaterEqual(contrast(QColor(status_color(state, dark)), palette.color(bg)), 4.5)
                    self.assertFalse(home.grab().isNull())
            finally:
                window.close()
                apply_theme("system")


    def test_project_dashboard_empty_and_source_picker(self):
        from unittest.mock import patch
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.project_profiles import profile
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            window = MainWindow(None, settings)
            try:
                window.active_account = "alice"
                window.project_profiles.set_account("alice")
                project = profile("Trading")
                window.project_profiles.store([project], project)
                with patch.object(window, "open_project_picker") as picker:
                    window.show_home_project(project)
                    picker.assert_called_once_with(project)
                home = window.home_panel
                self.assertTrue(home.legacy.isHidden())
                self.assertTrue(home.project_table.isHidden())
                home.begin_project_picker("alice")
                home.receive_project_choices(("alice/core", "alice/other"), False, "")
                home.picker_list.item(0).setCheckState(Qt.CheckState.Checked)
                self.assertTrue(home.picker_save.isEnabled())
                with patch.object(window, "refresh_selected_project") as refresh:
                    home.save_project_choices()
                    refresh.assert_called_once_with(cancel_if_running=False, resume_wait=False)
                self.assertEqual(window.project_profiles.selected.repositories, ("alice/core",))
                self.assertEqual(home.project_table.rowCount(), 1)
            finally:
                window.close()


    def test_sidebar_single_project_does_not_starve_resource_navigation(self):
        from launchpad_desktop.__main__ import MainWindow
        from launchpad_desktop.project_profiles import profile
        with TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            window = MainWindow(None, settings)
            try:
                panel = window.project_profiles
                project = profile("vdr-suite")
                panel.profiles = (project,)
                panel.selected = project
                panel.render()
                window.show()
                window.resize(1160, 1000)
                self.app.processEvents()
                tree = panel.project_list
                nav = window.navigation
                self.assertLessEqual(tree.height(), tree.sizeHint().height() + 2)
                self.assertFalse(tree.rootIsDecorated())
                self.assertEqual(tree.verticalScrollBar().maximum(), 0)
                self.assertLessEqual(nav.y() - (panel.y() + panel.height()), 100)
                self.assertEqual(window.rail_layout.stretch(window.rail_layout.indexOf(panel)), 0)
                self.assertEqual(window.rail_layout.stretch(window.rail_layout.indexOf(nav)), 1)
                self.assertEqual(nav.verticalScrollBar().maximum(), 0)
                self.assertLess(nav.visualItemRect(nav.item(nav.count() - 1)).bottom(), nav.viewport().height())
                panel.profiles = tuple(profile("Project " + str(i)) for i in range(20))
                panel.selected = panel.profiles[0]
                panel.render()
                self.app.processEvents()
                self.assertGreater(tree.verticalScrollBar().maximum(), 0)
                self.assertGreater(nav.viewport().height(), 0)
            finally:
                window.close()
