"""Native widget regression; no network or credentials."""
import os
from unittest import TestCase, skipIf

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

from launchpad_desktop.dashboard_metrics import DashboardMetrics


@skipIf(QApplication is None, "PySide6 unavailable")
class DashboardWidgetTests(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])

    def test_unknown_stale_and_clear(self):
        from launchpad_desktop.ui_appearance import DashboardPanel
        panel = DashboardPanel()
        self.addCleanup(panel.close)
        panel.show_metrics(DashboardMetrics.from_counters("daily", {"total": 12, "pending": 0}, "now"))
        self.assertEqual([label.text() for label in panel.values], ["12", "0", "—", "—", "—"])
        panel.mark_stale()
        self.assertIn("Aktualisierung fehlgeschlagen", panel.context.text())
        self.assertEqual(panel.values[0].text(), "12")
        panel.clear()
        self.assertIsNone(panel.metrics)
        self.assertTrue(all(label.text() == "—" for label in panel.values))

    def test_current_metric_labels_differ_from_history(self):
        from launchpad_desktop.ui_appearance import DashboardPanel
        panel = DashboardPanel()
        self.addCleanup(panel.close)
        panel.show_metrics(DashboardMetrics("daily", (2, 0, 1, 1, 5), "now", current=True))
        self.assertEqual(panel.headings[2].text(), "Aktuelle Fehler")
        self.assertEqual(panel.values[2].text(), "1")
        self.assertIn("Aktuelle Builds", panel.context.text())
        panel.show_metrics(DashboardMetrics("daily", (7, 0, 6, 1, 0), "now"))
        self.assertEqual(panel.headings[2].text(), "Fehler / Abhängigkeiten")
        self.assertEqual(panel.values[2].text(), "6")
