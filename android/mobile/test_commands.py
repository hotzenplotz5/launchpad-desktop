import unittest
from threading import Event
from unittest.mock import patch, Mock
from launchpad_desktop.launchpad import DetailRow
from launchpad_desktop.build_management import BuildDetails
from remote_views import Request, BuildRow, command_options, execute_command


class CommandTests(unittest.TestCase):
    def test_build_actor_and_reviewed_target(self):
        req = Request("build", "link", "build_details", lp_account="alice")
        b = BuildDetails("link", "binary", "title", "archive", "noble", "amd64", "Failed",
                         "", "", "", "", "", "", True, False)
        row = BuildRow(("Log",), reviewed=b)
        self.assertEqual(command_options(req, row, "bob"), [])
        self.assertEqual(command_options(req, row, "alice"), ["retry_build"])
        with patch("remote_views.change_build", return_value=Mock(state="Needs building")) as adapter:
            cancel = Event()
            self.assertEqual(execute_command(req, row, "retry_build", "alice", "", "", cancel), "Build: Needs building")
            adapter.assert_called_once_with("alice", (b, "retry"), cancel)
            with self.assertRaises(ValueError):
                execute_command(req, row, "cancel_build", "alice", "", "", cancel)
            self.assertEqual(adapter.call_count, 1)

    def test_run_exact_attempt_and_status(self):
        req = Request("github", "owner/repo", "runs", ids=(7,), github_account="alice")
        row = DetailRow(("title", "main", "sha", "push", "completed", "failure"), action_id=8, action_attempt=3)
        self.assertEqual(command_options(req, row, github_actor="bob"), [])
        with patch("remote_views.change_run") as adapter:
            cancel = Event()
            execute_command(req, row, "rerun_failed", "alice", "", "", cancel)
            adapter.assert_called_once_with(("alice", "owner/repo", 7, 8, 3, "completed", "failure", "rerun-failed-jobs"), cancel)

    def test_dispatch_inputs(self):
        req = Request("github", "owner/repo", "workflows", github_account="alice")
        row = DetailRow(("title",), action_id=8)
        with patch("remote_views.dispatch_workflow") as adapter:
            cancel = Event()
            execute_command(req, row, "dispatch", "alice", "main", '{"x":true}', cancel)
            adapter.assert_called_once_with(("alice", "owner/repo", 8, "main", {"x": True}), cancel)
