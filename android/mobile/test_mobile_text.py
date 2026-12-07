from unittest import TestCase
from mobile_text import title_text, summary_text, row_text, command_text


class MobileTextTests(TestCase):
    def test_title_preserves_identity(self):
        self.assertEqual(title_text("recipes", "test · öffentliche Rezepte", False), "test · Public recipes")
        self.assertEqual(title_text("jobs", "owner/repo · Jobs · Versuch 3", False), "owner/repo · Jobs · Attempt 3")
        self.assertEqual(title_text("recipe_details", "test · öffentliche Rezepte", False), "test · öffentliche Rezepte")

    def test_generated_and_provider_summary_are_separate(self):
        summary = "Copy leaves the source unchanged. Binaries from another Ubuntu series may be incompatible."
        self.assertIn("Binärpakete", summary_text("copy_review", summary, True))
        self.assertEqual(summary_text("packages", summary, True), summary)
        self.assertEqual(summary_text("packages", "Vorhanden: Demo", False), "Vorhanden: Demo")

    def test_project_status_and_recipe_text(self):
        text = "Öffentlich bestätigt · Standardbranch: main"
        self.assertEqual(row_text("inspect", "GitHub", "Value", text, False),
                         "Publicly confirmed · Default branch: main")
        self.assertEqual(row_text("recipe_details", "Recipe", "Value", text, False), text)

    def test_command_diagnostics(self):
        self.assertEqual(command_text("Confirmed / Bestätigt: owner/repo", True), "Bestätigt: owner/repo")
        self.assertIn("RecipeChanged", command_text("RecipeChanged", True))
        self.assertIn("not yet confirmed", command_text(
            "Workflow-Start angenommen (HTTP 204). Run-Liste aktualisieren; Ausführung noch nicht bestätigt.", False))
