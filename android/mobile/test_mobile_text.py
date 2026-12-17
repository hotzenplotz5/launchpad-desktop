from unittest import TestCase
from mobile_text import title_text, summary_text, row_text, command_text, choice_text, account_error_text, error_text, copy_text


class MobileTextTests(TestCase):
    def test_title_preserves_identity(self):
        self.assertEqual(title_text("recipes", "test · öffentliche Rezepte", False), "test · Public recipes")
        self.assertEqual(title_text("jobs", "owner/repo · Jobs · Versuch 3", False), "owner/repo · Jobs · Attempt 3")
        self.assertEqual(title_text("recipe_details", "test · öffentliche Rezepte", False), "test · öffentliche Rezepte")

    def test_setup_template_search_title_and_evidence_are_distinct_from_plan(self):
        title = "Packaging templates / Paketierungsvorlagen"
        self.assertEqual(title_text("setup_review", title, True), "Paketierungsvorlagen")
        self.assertEqual(title_text("setup_review", title, False), "Packaging templates")
        self.assertEqual(title_text("setup_review", "alice/repo · Review setup plan", True),
                         "alice/repo · Paketierungsplan prüfen")
        evidence = "3 Archive per API geprüft · Suchabdeckung begrenzt."
        self.assertEqual(summary_text("setup_review", evidence, True), evidence)
        self.assertEqual(summary_text("setup_review", evidence, False), evidence)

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


    def test_choice_values_and_diagnostics(self):
        self.assertEqual(choice_text("No target / Kein Ziel", True), "Kein Ziel")
        self.assertEqual(choice_text("arm64 (restricted / eingeschränkt)", False), "arm64 (restricted)")
        self.assertEqual(choice_text("noble", True), "noble")
        self.assertIn("Zugriff verweigert", error_text("HTTP 403", True))
        self.assertIn("GitHub: Anmeldung ungültig", account_error_text("github: HTTP 401", True).replace("HTTP 401 — ", ""))
        self.assertEqual(error_text("UnknownProviderError", True), "UnknownProviderError")
        self.assertIn("DNS-Namensauflösung", error_text("gaierror", True))
        self.assertIn("DNS name resolution", error_text("gaierror", False))

    def test_copy_state_translates_without_changing_package_identity(self):
        value = "test 1.0 · source_published · target/noble · expected / erwartet: 2 · missing / fehlend: 1"
        self.assertEqual(copy_text(value, True), "test 1.0 · Quelle veröffentlicht · target/noble · erwartet: 2 · fehlend: 1")
        self.assertEqual(copy_text(value, False), "test 1.0 · Source published · target/noble · expected: 2 · missing: 1")
        self.assertEqual(row_text("recipe_details", "Recipe", "Value", "True", True), "True")
