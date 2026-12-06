"""Translation catalog and real Qt load probe; no API requests."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf
from xml.etree import ElementTree

from launchpad_desktop.i18n import language_preference, resolved_language, tr
from launchpad_desktop.ui_help import NAV_HELP, GIT_SCOPES, MAIN_HELP, ASSISTANT_HELP, dynamic_help
from scripts.compile_translations import SOURCE, compile_catalog

try:
    from PySide6.QtCore import QTranslator
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


class LanguageTests(TestCase):
    def test_preferences_and_locale(self):
        self.assertEqual(language_preference("invalid"), "system")
        self.assertEqual(resolved_language("system", "de_DE"), "de")
        self.assertEqual(resolved_language("system", "en_GB"), "en")
        self.assertEqual(resolved_language("de", "en_US"), "de")

    def test_catalog_covers_navigation(self):
        messages = ElementTree.parse(SOURCE).findall("./context/message")
        sources = [m.findtext("source") for m in messages]
        self.assertEqual(len(sources), len(set(sources)))
        for label, hint in NAV_HELP:
            self.assertIn(label, sources)
            self.assertIn(hint, sources)
        for hint in (*MAIN_HELP.values(), *ASSISTANT_HELP.values()):
            self.assertIn(hint, sources)
        for mode in ('recipes', 'project_overview', 'github_branches', 'github_workflows', 'github_runs', 'source_chain_builds'):
            for hint in dynamic_help(mode).values():
                self.assertIn(hint, sources)
        for choices in GIT_SCOPES.values():
            for label, _ in choices:
                self.assertIn(label, sources)

    @skipIf(QApplication is None, "PySide6 unavailable")
    def test_real_qt_catalog_and_fallback(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as directory:
            qm = compile_catalog(Path(directory) / "en.qm")
            translator = QTranslator()
            self.assertTrue(translator.load(str(qm)))
            self.assertTrue(app.installTranslator(translator))
            try:
                self.assertEqual(tr("Rezepte"), "Recipes")
                self.assertEqual(tr("PPA auswählen, um veröffentlichte Pakete zu laden."),
                                 "Select a PPA to load published packages.")
                self.assertEqual(tr("vdr-plugin-mp3"), "vdr-plugin-mp3")
                self.assertEqual(tr("Nur diese Abhängigkeit entfernen?"), "Remove only this dependency?")
                self.assertEqual(tr("{count} Kopieraufträge senden").format(count=3), "Send 3 copy requests")
            finally:
                app.removeTranslator(translator)
            self.assertEqual(tr("Rezepte"), "Rezepte")
