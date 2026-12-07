import json
import unittest
from threading import Event
from unittest.mock import Mock, patch
from launchpad_desktop.launchpad import SourcePublication
from launchpad_desktop.operations import Choices, CopyRequest, CopyResult
from admin_forms import AdminRow, BatchReview, CopyReview, execute_admin, form_fields, copy_report
from remote_views import Request, SourceRow, batch_sources, command_options, child_requests, read_page


class PackageCommands(unittest.TestCase):
    def setUp(self):
        source = SourcePublication("p", "1", "noble", "Release", "Published", "link")
        self.request = Request("ppa", "alice/source", "copy_review", lp_account="alice", source=source)
        self.row = AdminRow(("p",), reviewed=CopyReview("alice", "source", source, Choices(("source", "target"), ("noble",))),
                            commands=("compare_copy", "copy_package"))
        self.copy = CopyRequest("source", "target", "p", "1", "noble", "noble", "Release", False)
        self.values = json.dumps(dict(archive="target", series="noble", binaries=False))

    def test_compare_without_auth_is_read_only(self):
        self.assertEqual(command_options(self.request, self.row), ["compare_copy"])
        with patch("admin_forms.compare_publications", return_value=CopyResult(self.copy, "not_published")) as adapter:
            cancel = Event()
            execute_admin(self.request, self.row, "compare_copy", "alice", self.values, cancel)
            adapter.assert_called_once_with("alice", self.copy, cancel)

    def test_copy_preserves_existing_uncertain_intent(self):
        previous = CopyResult(self.copy, "unconfirmed")
        cache = Mock()
        cache.load_copies.return_value = (previous,)
        result = CopyResult(self.copy, "published")
        with patch("admin_forms.submit_copy", return_value=result) as adapter:
            cancel = Event()
            execute_admin(self.request, self.row, "copy_package", "alice", self.values, cancel, cache)
            adapter.assert_called_once_with("alice", self.copy, cancel, cache, previous)
            cache.save_copy.assert_called_once_with("alice", result)
        with self.assertRaises(RuntimeError):
            execute_admin(self.request, self.row, "copy_package", "alice", self.values, Event())

    def test_removal_requires_confirmation(self):
        row = AdminRow(("p",), reviewed=self.row.reviewed, commands=("remove_source",))
        with patch("admin_forms.remove_publication") as adapter:
            with self.assertRaises(ValueError):
                execute_admin(self.request, row, "remove_source", "alice", '{"comment":"reason","confirm":false}', Event())
            adapter.assert_not_called()

    def test_batch_selects_exact_reviewed_rows_and_uses_shared_worker(self):
        from launchpad_desktop.copy_workflow import BatchOutcome
        from launchpad_desktop.launchpad import DetailPage
        first = self.request.source
        second = SourcePublication("q", "2", "resolute", "Release", "Published", "link2")
        stale = SourcePublication("old", "1", "noble", "Release", "Superseded", "old")
        page = DetailPage("Test", ("Package",),
                          tuple(SourceRow((p.name,), source=p) for p in (first, second, stale)), 0, False)
        self.assertEqual(batch_sources(page), (first, second))
        request = Request("ppa", "alice/source", "copy_batch_review", lp_account="alice",
                          sources=batch_sources(page))
        review = BatchReview("alice", "source", request.sources, self.row.reviewed.choices)
        row = AdminRow(("Batch",), reviewed=review, commands=("copy_batch",))
        self.assertEqual(command_options(request, row), [])
        self.assertEqual(command_options(request, row, "alice"), ["copy_batch"])
        self.assertEqual(form_fields(row, "copy_batch")[0]["value"], [])
        values = json.dumps(dict(packages=["1"], archive="target", series="noble", binaries=False))
        expected = CopyRequest("source", "target", "q", "2", "resolute", "noble", "Release", False)
        cache = Mock()
        with patch("admin_forms.copy_batch", return_value=(BatchOutcome(expected, "unconfirmed"),)) as adapter:
            message = execute_admin(request, row, "copy_batch", "alice", values, Event(), cache)
            self.assertIn("unconfirmed", message)
            self.assertEqual(adapter.call_args.args[:2], ("alice", (expected,)))
            self.assertIs(adapter.call_args.args[3], cache)
        with patch("admin_forms.copy_batch") as adapter:
            for selection in ([], ["99"]):
                with self.assertRaises(ValueError):
                    execute_admin(request, row, "copy_batch", "alice",
                                  json.dumps(dict(packages=selection, archive="target", series="noble", binaries=False)),
                                  Event(), cache)
            adapter.assert_not_called()

    def test_copy_detail_report_keeps_binary_identity_and_status(self):
        result = CopyResult(self.copy, "source_published", (("p", "1", "amd64"),),
                            (("p", "1", "amd64"),), (("p", "1", "amd64", "Pending"),))
        self.assertIn("p · 1 · amd64 · Pending", copy_report(result))
        row = AdminRow(("p",), reviewed=result, commands=("check_copy",))
        request = child_requests(Request("account", "alice", "copy_history"), row)["copy_details"]
        detail = read_page(request, Event())
        self.assertEqual(len(detail.rows), 3)
        self.assertEqual(detail.rows[-1].cells[1], "p · 1 · amd64 · Pending")
