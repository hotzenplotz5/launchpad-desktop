from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock
from launchpad_desktop.launchpad import DetailRow, Cancelled
from monitor_journal import MonitorJournal, poll_pages
from background_monitor import run_job


def row(state):
    return DetailRow(("pkg", "1", "noble", "amd64", state), build_kind="binary", build_link="build/1")


class MonitorJournalTests(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.journal = MonitorJournal(self.tmp.name)
        self.target = "owner/ppa"

    def configure(self, active=False, enabled=True, account="owner", now=1000):
        return self.journal.configure(account, (self.target,), enabled, active, True, True, now)

    def test_foreground_background_share_baseline_and_counts(self):
        generation, *_ = self.configure(active=True)
        self.assertIsNone(self.journal.background_request(now=1001))
        self.assertEqual(self.journal.observe(generation, {self.target: (row("Currently building"),)}, True, 1002),
                         (0, 0, 0, 0))
        self.assertEqual(self.configure(active=False, now=1003)[0], generation)
        self.assertEqual(self.journal.background_request(1004)["generation"], generation)
        self.assertEqual(self.journal.observe(generation, {self.target: (row("Successfully built"),)}, False, 1005),
                         (1, 0, 1, 0))
        self.assertEqual(self.configure(active=True, now=1006)[1:3], (1, 0))
        self.assertEqual(self.journal.observe(generation, {self.target: (row("Successfully built"),)}, True, 1007),
                         (1, 0, 0, 0))
        self.journal.acknowledge(generation)
        self.assertEqual(self.configure(active=True, now=1008)[1:3], (0, 0))

    def test_identity_change_and_active_lease_reject_stale_background_results(self):
        old, *_ = self.configure(active=True)
        self.assertIsNone(self.journal.observe(old, {}, False, 1001))
        self.assertIsNotNone(self.journal.background_request(1400))
        new, *_ = self.configure(account="other", now=1401)
        self.assertNotEqual(old, new)
        self.assertIsNone(self.journal.observe(old, {self.target: (row("Failed to build"),)}, False, 1402))
        self.configure(enabled=False, now=1403)
        self.assertIsNone(self.journal.background_request(1404))

    def test_job_reports_only_new_observed_transitions_and_explicit_targets(self):
        generation, *_ = self.configure()
        self.journal.observe(generation, {self.target: (row("Currently building"),)}, True, 1001)
        self.configure(active=False, now=1002)
        reader, bridge = Mock(), Mock()
        reader.return_value.rows = (row("Failed to build"),)
        bridge.cancelled.return_value = False
        run_job(self.journal, bridge, reader)
        self.assertEqual(reader.call_args.args[:3], ("owner", "ppa", 0))
        bridge.notify.assert_called_once_with(0, 1, True)
        run_job(self.journal, bridge, reader)
        bridge.notify.assert_called_once()
        self.configure(enabled=False)
        reader.reset_mock()
        run_job(self.journal, bridge, reader)
        reader.assert_not_called()

    def test_cancelled_poll_does_not_read(self):
        event, reader = Event(), Mock()
        event.set()
        with self.assertRaises(Cancelled):
            poll_pages((self.target,), reader, event)
        reader.assert_not_called()
