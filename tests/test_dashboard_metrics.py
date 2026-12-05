from unittest import TestCase

from launchpad_desktop.dashboard_metrics import DashboardMetrics, theme_preference


class DashboardMetricsTests(TestCase):
    def test_api_counts_and_scope(self):
        metrics = DashboardMetrics.from_counters("daily", dict(total=350, pending=5, failed=4, succeeded=340), "time")
        self.assertEqual(metrics.ppa, "daily")
        self.assertEqual(metrics.values, (350, 5, 4, 340, None))
        self.assertEqual(metrics.display_values(), ("350", "5", "4", "340", "—"))
        self.assertIn("Überholt: unbekannt", metrics.summary())
        self.assertIn("Stand time", metrics.summary())

    def test_invalid_is_unknown_not_zero(self):
        metrics = DashboardMetrics.from_counters("p", dict(total=None, pending=-1, failed=True, succeeded="3", superseded=0), "time")
        self.assertEqual(metrics.values, (None, None, None, None, 0))
        self.assertEqual(metrics.display_values(), ("—", "—", "—", "—", "0"))

    def test_no_derived_total_or_missing_states(self):
        metrics = DashboardMetrics.from_counters("p", dict(pending=1, succeeded=2), "time")
        self.assertIsNone(metrics.values[0])
        self.assertIsNone(metrics.values[2])

    def test_theme_roundtrip_and_fallback(self):
        for value in ("system", "light", "dark"):
            self.assertEqual(theme_preference(value), value)
        for value in (None, "", "old-setting", 3):
            self.assertEqual(theme_preference(value), "system")
