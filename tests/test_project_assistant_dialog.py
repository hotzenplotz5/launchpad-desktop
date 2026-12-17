"""Guided project UI with explicit commands and simulated remote readback."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

from launchpad_desktop.project_assistant import ProjectStatus
from launchpad_desktop.recipe_admin import RecipeOptions
from launchpad_desktop.launchpad import RecipeTarget


@skipIf(QApplication is None, "PySide6 unavailable")
class ProjectAssistantDialogTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from launchpad_desktop.project_assistant_dialog import ProjectAssistantDialog
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = QSettings(str(Path(self.temp.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.commands = []
        self.dialog = ProjectAssistantDialog("lp", "owner", "repo", "", lambda *args: self.commands.append(args),
                                             settings=self.settings)
        self.addCleanup(self.dialog.close)
        self.options = RecipeOptions((RecipeTarget("ppa", "https://api.launchpad.net/devel/~lp/+archive/ubuntu/ppa"),),
                                     (RecipeTarget("noble", "https://api.launchpad.net/devel/ubuntu/noble"),))

    def state(self, github=True, project=True, imported=True, recipe=True):
        return ProjectStatus("GitHub", "Project", "Import", "Recipe", self.options,
                             github_exists=github, github_public=github, project_exists=project,
                             import_matches=imported, recipe_matches=recipe, default_branch="main")

    def deliver(self, state):
        self.dialog.show_status(state)
        self.dialog.busy(False)

    def test_existing_chain_is_skipped_without_writes(self):
        d = self.dialog
        d.next_button.click()
        self.assertEqual(self.commands[0][0], "inspect")
        self.deliver(self.state())
        self.assertEqual(d.pages.currentIndex(), 4)
        self.assertEqual(len(self.commands), 1)
        self.assertIn("https://github.com/owner/repo", d.summary.toPlainText())
        d.back_button.click()
        self.assertEqual(d.pages.currentIndex(), 3)

    def test_explicit_creation_and_automatic_readback(self):
        d = self.dialog
        d.visibility.setCurrentIndex(1)
        d.repo_button.click()
        self.assertEqual(self.commands[-1][0], "repository")
        self.assertEqual(self.commands[-1][2], ("", False, True))
        d.show_message("created", True)
        d.busy(False)
        d.after_request()
        self.assertEqual(self.commands[-1][0], "inspect")
        self.deliver(self.state(project=False, imported=False, recipe=False))
        self.assertEqual(d.pages.currentIndex(), 1)
        d.project_summary.setText("Description")
        d.project_button.click()
        self.assertEqual(self.commands[-1][0], "project")

    def test_draft_rechecks_instead_of_repeating_mutation(self):
        d = self.dialog
        d.repository.setText("another")
        d.save_draft()
        d.repository.setText("different")
        d.restore_draft()
        self.assertEqual(d.repository.text(), "another")
        self.assertEqual(self.commands[-1][0], "inspect")
        self.deliver(self.state(project=True, imported=False, recipe=False))
        self.assertEqual(d.pages.currentIndex(), 2)

    def test_recipe_daily_and_build_are_explicit(self):
        from PySide6.QtCore import Qt
        d = self.dialog
        d.next_button.click()
        self.deliver(self.state(recipe=False))
        self.assertEqual(d.pages.currentIndex(), 3)
        self.assertIn("main", d.editor.toPlainText())
        d.target.setCurrentIndex(1)
        d.series.item(0).setCheckState(Qt.CheckState.Checked)
        d.daily.setChecked(True)
        d.recipe_button.click()
        self.assertEqual(self.commands[-1][0], "recipe")
        self.assertTrue(self.commands[-1][2].settings.daily)
        self.assertFalse(any(command[0] == "build" for command in self.commands))
        d.show_message("created", True)
        d.busy(False)
        d.after_request()
        self.deliver(self.state())
        self.assertEqual(d.pages.currentIndex(), 4)
        d.build_target.setCurrentIndex(1)
        d.build_series.setCurrentIndex(1)
        d.build_button.click()
        self.assertEqual(self.commands[-1][0], "build")
        self.assertEqual(self.commands[-1][2], ("ppa", "noble"))

    def test_explicit_empty_target_survives_refresh_and_draft(self):
        d = self.dialog
        d.preferred_target = "ppa"
        self.deliver(self.state(recipe=False))
        self.assertEqual(d.target.currentIndex(), 1)
        d.target.setCurrentIndex(0)
        d.save_draft()
        self.deliver(self.state(recipe=False))
        self.assertEqual(d.target.currentIndex(), 0)
        d.target.setCurrentIndex(1)
        d.restore_draft()
        self.deliver(self.state(recipe=False))
        self.assertEqual(d.target.currentIndex(), 0)

    def test_summary_uses_confirmed_recipe_not_local_draft(self):
        from dataclasses import replace
        d = self.dialog
        d.editor.setPlainText("unsubmitted draft")
        d.next_button.click()
        self.deliver(replace(self.state(), recipe_text="# confirmed <recipe>",
                             recipe_daily=True, recipe_target=self.options.archives[0].link,
                             recipe_series=(self.options.series[0].link,)))
        summary = d.summary.toPlainText()
        self.assertIn("# confirmed <recipe>", summary)
        self.assertIn("noble", summary)
        self.assertNotIn("unsubmitted draft", summary)

    def test_next_executes_explicit_missing_step_without_second_confirmation(self):
        d = self.dialog
        d.next_button.click()
        self.deliver(self.state(project=False, imported=False, recipe=False))
        self.assertEqual(d.pages.currentIndex(), 1)
        self.assertEqual(d.next_button.text(), d.project_button.text())
        d.project_summary.setText("Description")
        d.next_button.click()
        self.assertEqual(self.commands[-1][0], "project")

    def test_private_repository_finishes_github_only(self):
        from dataclasses import replace
        d = self.dialog
        d.next_button.click()
        self.deliver(replace(self.state(), github_public=False))
        self.assertEqual(d.pages.currentIndex(), 4)
        self.assertIn("https://github.com/owner/repo", d.summary.toPlainText())
        self.assertNotIn("launchpad.net", d.summary.toPlainText())
        self.assertFalse(d.build_button.isEnabled())
        self.assertEqual(len(self.commands), 1)
        d.back_button.click()
        self.assertEqual(d.pages.currentIndex(), 0)


    def test_existing_repository_package_setup_skips_creation_and_keeps_identity(self):
        from launchpad_desktop.project_assistant_dialog import ProjectAssistantDialog
        d = ProjectAssistantDialog("lp", "owner", "suiteosd", "", lambda *args: self.commands.append(args),
                                   settings=self.settings, package_setup=True, description="OSD plugin")
        self.addCleanup(d.close)
        self.assertTrue(d.owner.isReadOnly())
        self.assertTrue(d.repository.isReadOnly())
        self.assertEqual(d.project_summary.text(), "OSD plugin")
        self.assertNotEqual(d.draft_key(), self.dialog.draft_key())
        d.send("inspect", advance=True)
        d.show_status(self.state(project=False, imported=False, recipe=False))
        d.busy(False)
        self.assertEqual(d.pages.currentIndex(), 1)
        self.assertEqual([command[0] for command in self.commands], ["inspect"])
        d.project.setText("existing-project")
        d.next_button.click()
        self.assertEqual(self.commands[-1][0], "inspect")
        self.assertEqual(self.commands[-1][1].project, "existing-project")
        d.show_status(self.state(project=True, imported=False, recipe=False))
        d.busy(False)
        self.assertEqual(d.pages.currentIndex(), 2)
        d.next_button.click()
        self.assertEqual(self.commands[-1][0], "import")
        self.assertFalse(any(command[0] in ("repository", "project", "recipe", "build") for command in self.commands))

    def test_package_setup_retries_unconfirmed_github_without_creation(self):
        from launchpad_desktop.project_assistant_dialog import ProjectAssistantDialog
        d = ProjectAssistantDialog("lp", "owner", "suiteosd", "", lambda *args: self.commands.append(args),
                                   settings=self.settings, package_setup=True)
        self.addCleanup(d.close)
        d.send("inspect", advance=True)
        d.show_status(self.state(github=False, project=False, imported=False, recipe=False))
        d.busy(False)
        d.next_button.click()
        self.assertEqual([command[0] for command in self.commands], ["inspect", "inspect"])


    def test_automatic_setup_drop_target_and_single_confirmation(self):
        from launchpad_desktop.project_assistant_dialog import PackageSetupDialog
        from launchpad_desktop.project_assistant import PackageSetupChoices, PackageSetupPlan, PackagingSource, ProjectPlan
        from launchpad_desktop.recipe_admin import RecipeOptions, RecipeSettings, CreateRecipe
        from launchpad_desktop.launchpad import RecipeTarget
        from PySide6.QtCore import Qt
        base = "https://api.launchpad.net/devel/"
        target = base + "~lp/+archive/ubuntu/ppa"
        series = base + "ubuntu/noble"
        commands = []
        d = PackageSetupDialog("lp", "owner/repo", lambda *args: commands.append(args), target=target,
                               branch="release", preferred_series=("noble",))
        self.addCleanup(d.close)
        d.load()
        self.assertEqual(commands[-1][0], "options")
        d.show_choices(PackageSetupChoices("main", ("main", "release"), False,
                       RecipeOptions((RecipeTarget("ppa", target),), (RecipeTarget("noble", series),))))
        d.busy(False)
        self.assertEqual(d.target.currentData(), target)
        self.assertEqual(d.branch.currentText(), "release")
        self.assertEqual(d.series.item(0).checkState(), Qt.CheckState.Checked)
        self.assertTrue(d.first_build.isChecked())
        d.review()
        self.assertEqual(commands[-1][0], "review")
        self.assertEqual(commands[-1][1][5:7], (target, (series,)))
        self.assertIs(commands[-1][1][8], True)
        p = ProjectPlan("owner", "repo", "repo", "repo", "repo")
        setup = PackageSetupPlan("lp", p, PackagingSource("owner/repo", "release", "a"*40, "repo", "1", ()),
                                 ("repo", "repo", ""), "", "", "",
                                 CreateRecipe("repo", "recipe text", target, RecipeSettings("", False, (series,))),
                                 "ppa", ((series, "noble"),), True)
        d.show_review(setup)
        d.busy(False)
        self.assertEqual(len(commands), 2)
        d.confirm()
        self.assertEqual(commands[-1], ("confirm", setup))
        d.confirm()
        self.assertEqual(len(commands), 3)
        # A deliberate opt-out remains possible on a fresh setup.
        opt_out = PackageSetupDialog("lp", "owner/repo", lambda *args: commands.append(args), target=target,
                                     preferred_series=("noble",))
        self.addCleanup(opt_out.close)
        opt_out.show_choices(PackageSetupChoices("main", ("main",), False,
                             RecipeOptions((RecipeTarget("ppa", target),), (RecipeTarget("noble", series),))))
        opt_out.first_build.setChecked(False)
        opt_out.review()
        self.assertIs(commands[-1][1][8], False)


    def test_sync_commit_exposes_existing_recipe_followup_without_write(self):
        from types import SimpleNamespace
        from launchpad_desktop.project_assistant_dialog import PackageSetupDialog
        from launchpad_desktop.launchpad import DetailRow, DetailPage
        commands, opened = [], []
        d = PackageSetupDialog("lp", "owner/repo", lambda *args: commands.append(args),
                               open_sync_recipe=lambda *args: opened.append(args))
        self.addCleanup(d.close)
        draft = SimpleNamespace(setup=None)
        d.draft = draft
        d.confirm()
        self.assertEqual(commands[-1], ("commit_sync", draft))
        d.show_sync_commit("d"*40)
        d.busy(False)
        d.sync_next.click()
        self.assertEqual(commands[-1], ("sync_recipes", (draft, "d"*40)))
        row = DetailRow(("recipe", "owner", "base", "archive", "no", "old"), recipe_link="recipe", archive_link="archive")
        d.show_sync_recipes(DetailPage("Recipes", (), (row,), 0, False, "review"))
        d.busy(False)
        d.sync_recipe_build.click()
        d.sync_recipe_history.click()
        self.assertEqual(opened, [("status", row), ("history", row)])
        d.sync_next.click()
        self.assertIsNone(d.sync_recipes.currentData())
        d.busy(False)
        d.sync_recipe_build.click()
        self.assertEqual(len(opened), 2)


    def test_restored_sync_commit_requires_explicit_recipe_review(self):
        from launchpad_desktop.packaging_draft import PackagingDraft
        from launchpad_desktop.project_assistant_dialog import PackageSetupDialog
        commands = []
        d = PackageSetupDialog("lp", "owner/repo", lambda *args: commands.append(args))
        self.addCleanup(d.close)
        draft = PackagingDraft("owner/repo", "main", "d"*40, "", "", (), "", (), None,
                               sync_target="ppa", sync_series=("noble",), sync_version="1-1")
        d.restore_sync_commit(draft, "d"*40)
        self.assertEqual(commands, [])
        self.assertEqual(d.sync_receipt, (draft, "d"*40))
        self.assertFalse(d.sync_next.isHidden())
        self.assertTrue(d.confirm_button.isHidden())
        d.sync_next.click()
        self.assertEqual(commands, [("sync_recipes", (draft, "d"*40))])

    def test_setup_drop_preserves_internal_source_and_exact_ppa(self):
        import json
        from types import SimpleNamespace
        from unittest.mock import Mock
        from PySide6.QtCore import QMimeData, QPointF, Qt
        from PySide6.QtWidgets import QLineEdit, QListWidgetItem
        from launchpad_desktop.ui_package_home import SetupSourceList, SetupTargetList, SETUP_MIME
        source = SetupSourceList(QLineEdit("release"))
        self.addCleanup(source.close)
        source.addItem("owner/repo")
        calls = []
        target = SetupTargetList(source, lambda *args: calls.append(args))
        self.addCleanup(target.close)
        generic = QListWidgetItem("Launchpad")
        generic.setData(Qt.ItemDataRole.UserRole, "")
        target.addItem(generic)
        ppa = "https://api.launchpad.net/devel/~lp/+archive/ubuntu/ppa"
        item = QListWidgetItem("ppa")
        item.setData(Qt.ItemDataRole.UserRole, ppa)
        target.addItem(item)
        target.resize(300, 160)
        target.show()
        self.app.processEvents()
        mime = QMimeData()
        mime.setData(SETUP_MIME, json.dumps(["owner/repo", "release"]).encode())
        event = SimpleNamespace(source=lambda: source, mimeData=lambda: mime,
                                position=lambda: QPointF(target.visualItemRect(item).center()),
                                accept=Mock(), ignore=Mock(), setDropAction=Mock())
        target.dropEvent(event)
        self.assertEqual(calls, [("owner/repo", ppa, "release")])
        event.accept.assert_called_once()
        event.source = lambda: None
        target.dropEvent(event)
        event.ignore.assert_called_once()
        self.assertEqual(len(calls), 1)


@skipIf(QApplication is None, "PySide6 unavailable")
class OptionalAIActionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_unavailable_action_visible_and_opens_setup_not_provider(self):
        from launchpad_desktop.ui_codex import AIActionButton
        calls = []
        config = [None]
        button = AIActionButton("Mit KI analysieren", lambda: config[0],
                                lambda: calls.append("setup"), lambda value: calls.append(value))
        self.addCleanup(button.close)
        self.assertIn("KI erforderlich", button.text())
        button.show()
        self.app.processEvents()
        self.assertTrue(button.isVisible())
        button.click()
        self.assertEqual(calls, ["setup"])
        config[0] = ("client", "")
        button.refresh()
        self.assertNotIn("KI erforderlich", button.text())
        button.click()
        self.assertEqual(calls, ["setup", ("client", "")])
        english = AIActionButton("Analyze with AI", lambda: None, lambda: None,
                                 lambda value: None, german=False)
        self.addCleanup(english.close)
        self.assertIn("AI required", english.text())

    def test_classic_package_review_stays_independent_of_enabled_ai(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QListWidgetItem
        from launchpad_desktop.project_assistant_dialog import PackageSetupDialog
        from launchpad_desktop.ui_codex import AIActionButton
        class EnabledCodex:
            def action_button(self, label, action, **kwargs):
                return AIActionButton(label, lambda: ("client", ""), lambda: None, action, **kwargs)
        calls = []
        d = PackageSetupDialog("lp", "owner/repo", lambda *args: calls.append(args), codex=EnabledCodex())
        self.addCleanup(d.close)
        d.target.addItem("PPA", "ppa")
        item = QListWidgetItem("noble")
        item.setData(Qt.ItemDataRole.UserRole, "noble")
        item.setCheckState(Qt.CheckState.Checked)
        d.series.addItem(item)
        d.review()
        self.assertEqual(calls[-1][0], "review")
        d.busy(False)
        d.ai_review_button.click()
        self.assertEqual(calls[-1][0], "review_ai")
        self.assertEqual(calls[-1][1], calls[-2][1])
