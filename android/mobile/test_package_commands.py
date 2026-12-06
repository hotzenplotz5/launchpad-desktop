import json
import unittest
from threading import Event
from unittest.mock import Mock, patch
from launchpad_desktop.launchpad import SourcePublication
from launchpad_desktop.operations import Choices, CopyRequest, CopyResult
from admin_forms import AdminRow, CopyReview, execute_admin
from remote_views import Request, command_options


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
