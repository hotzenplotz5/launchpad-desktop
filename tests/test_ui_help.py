from unittest import TestCase

from launchpad_desktop.ui_help import (
    ASSISTANT_HELP, MAIN_HELP, NAV_HELP, PPA_MODES, GIT_SCOPES, apply_help, dynamic_help,
)


class Widget:
    def setToolTip(self, text):
        self.tooltip = text

    def setAccessibleDescription(self, text):
        self.description = text


class HelpTests(TestCase):
    def test_all_static_hints_have_accessible_descriptions(self):
        for hints in (MAIN_HELP, ASSISTANT_HELP):
            widgets = {key: Widget() for key in hints}
            apply_help(widgets, hints)
            for key, widget in widgets.items():
                self.assertTrue(widget.tooltip.strip())
                self.assertEqual(widget.tooltip, widget.description)

    def test_dynamic_action_describes_actual_context(self):
        self.assertIn("erneut laden", dynamic_help("recipes")["recipes_button"])
        self.assertIn("Zurück", dynamic_help("project_overview")["recipes_button"])
        self.assertIn("starten", dynamic_help("github_private_workflows")["actions_command"])
        self.assertIn("abbrechen", dynamic_help("github_runs")["actions_command"])
        self.assertIn("Binärpublikationen", dynamic_help("source_chain_builds")["chain_switch"])
        self.assertIn("Binär-Builds", dynamic_help("source_chain_binaries")["chain_switch"])

    def test_navigation_and_ppa_visibility(self):
        self.assertEqual(len(NAV_HELP), 8)
        self.assertEqual(NAV_HELP[6][0], "Launchpad Git")
        self.assertEqual(NAV_HELP[7][0], "GitHub")
        self.assertTrue(all(not mode.startswith("github_") for _, mode in GIT_SCOPES[6]))
        self.assertTrue(all(mode.startswith("github_") for _, mode in GIT_SCOPES[7]))
        self.assertEqual(PPA_MODES, {"dashboard", "dashboard_multi", "sources", "builds", "binaries"})
        self.assertNotIn("recipes", PPA_MODES)
        self.assertNotIn("github_private_runs", PPA_MODES)
        self.assertNotIn("repository_recipes", PPA_MODES)
