from threading import Event
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from launchpad_desktop.launchpad import Cancelled
from launchpad_desktop.operations import CopyRequest, CopyResult
from launchpad_desktop.copy_workflow import batch_requests, copy_batch, submit_copy


class CopyWorkflowTests(TestCase):
    def setUp(self):
        self.cancel = Event()
        self.a = CopyRequest("src", "dst", "a", "1", "noble", "noble", "Release", True)
        self.b = CopyRequest("src", "dst", "b", "2", "noble", "noble", "Release", True)
        self.cache = Mock()
        self.cache.load_copies.return_value = ()
        self.events = []
        self.publish = lambda kind, data: self.events.append((kind, data))
        self.summary = lambda exc: type(exc).__name__
        self.copy = self.mock("copy_package", side_effect=self.accept)
        self.check = self.mock("check_copy", side_effect=lambda account, result, cancelled: result)

    def mock(self, name, **kwargs):
        p = patch("launchpad_desktop.copy_workflow." + name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def accept(self, account, request, cancelled, record_intent=None):
        if record_intent:
            record_intent(CopyResult(request, "unconfirmed"))
        return CopyResult(request, "accepted")

    def run_batch(self, requests):
        return copy_batch("owner", requests, self.cancel, self.cache, self.publish, self.summary)

    def test_exact_package_fields_and_deduplication(self):
        p = NS(name="a", version="1", series="noble", pocket="Release", status="Published")
        self.assertEqual(batch_requests("src", [p, p], "dst", "noble", True), (self.a,))
        with self.assertRaises(ValueError):
            batch_requests("src", [p], "src", "noble", True)
        p.status = "Deleted"
        with self.assertRaises(ValueError):
            batch_requests("src", [p], "dst", "noble", True)

    def test_batch_dedup_and_persistence(self):
        results = self.run_batch([self.a, self.b, self.a])
        self.assertEqual([x.state for x in results], ["accepted", "accepted"])
        self.assertEqual(self.copy.call_count, 2)
        self.cache.load_copies.assert_called_once_with("owner")
        self.assertEqual([c.args[1].state for c in self.cache.save_copy.call_args_list],
                         ["unconfirmed", "accepted", "unconfirmed", "accepted"])
        self.assertEqual([event[0] for event in self.events], ["copy_result", "copy_result"])

    def test_open_orders_only_checked(self):
        for state in ("accepted", "unconfirmed", "source_published"):
            previous = CopyResult(self.a, state)
            self.assertEqual(submit_copy("owner", self.a, self.cancel, self.cache, previous), previous)
        self.copy.assert_not_called()
        self.assertEqual(self.check.call_count, 3)
        self.cache.load_copies.return_value = (CopyResult(self.a, "unconfirmed"),)
        self.run_batch([self.a, self.b])
        self.assertEqual(self.copy.call_count, 1)

    def test_partial_failure_does_not_repeat_or_hide_other_results(self):
        self.copy.side_effect = [TimeoutError("private detail"), CopyResult(self.b, "accepted")]
        results = self.run_batch([self.a, self.b, self.a])
        self.assertEqual([x.state for x in results], ["error", "accepted"])
        self.assertEqual(results[0].note, "TimeoutError")
        self.assertEqual(self.copy.call_count, 2)
        self.assertEqual(self.events, [("copy_result", CopyResult(self.b, "accepted"))])

    def test_cache_error_after_acceptance_preserves_result(self):
        self.cache.save_copy.side_effect = [None, OSError()]
        outcome, = self.run_batch([self.a])
        self.assertEqual(outcome.state, "accepted")
        self.assertIn("nicht gespeichert", outcome.note)
        self.assertEqual([e[0] for e in self.events], ["warning", "copy_result"])

    def test_cancellation_and_batch_bound(self):
        self.cancel.set()
        with self.assertRaises(Cancelled):
            self.run_batch([self.a])
        self.cache.load_copies.assert_not_called()
        self.cancel.clear()
        def stop(*args, **kwargs):
            self.cancel.set()
            return CopyResult(self.a, "accepted")
        self.copy.side_effect = stop
        with self.assertRaises(Cancelled):
            self.run_batch([self.a, self.b])
        self.copy.assert_called_once()
        self.assertEqual(self.events[0][1].request, self.a)
        self.cancel.clear()
        with self.assertRaises(ValueError):
            self.run_batch([CopyRequest("src", "dst", str(i), "1", "noble", "noble", "Release", True)
                            for i in range(51)])
