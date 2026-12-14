from threading import Event
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

from launchpad_desktop.actions_commands import dispatch_workflow, change_run
from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed


class ActionsCommandTests(TestCase):
    def setUp(self):
        self.cancel = Event()
        self.token = patch("launchpad_desktop.actions_commands._verified_token", return_value="mock-token")
        self.token.start()
        self.addCleanup(self.token.stop)
        self.get = patch("launchpad_desktop.actions_commands._github_get")
        self.get = self.get.start()
        self.addCleanup(patch.stopall)

    def run_target(self, command="cancel"):
        return ("owner", "owner/repo", 7, 8, 2, "in_progress", "", command)

    def state(self, **kw):
        return dict(id=8, workflow_id=7, run_attempt=2, status="in_progress", conclusion=None) | kw

    def test_dispatch_empty_response_and_inputs(self):
        self.get.side_effect = [({"id": 7}, False), (204, False)]
        msg = dispatch_workflow(("owner", "owner/repo", 7, "main", {"debug": True}), self.cancel)
        self.assertIn("204", msg)
        self.assertEqual(self.get.call_args.args[0], "/repos/owner/repo/actions/workflows/7/dispatches")
        self.assertEqual(self.get.call_args.kwargs["body"], {"ref": "main", "inputs": {"debug": True}})
        self.assertIn("noch nicht bestätigt", msg)

    def test_dispatch_invalid_input_no_network(self):
        with self.assertRaises(ValueError):
            dispatch_workflow(("owner", "owner/repo", 7, "main", {"x": []}), self.cancel)
        self.get.assert_not_called()

    def test_cancel_acceptance_and_readback(self):
        self.get.side_effect = [(self.state(), False), (202, False), (self.state(), False)]
        msg = change_run(self.run_target(), self.cancel)
        self.assertIn("in_progress", msg)
        self.assertIn("202", msg)
        self.assertEqual(self.get.call_args_list[1].args[0], "/repos/owner/repo/actions/runs/8/cancel")
        self.assertEqual(self.get.call_count, 3)

    def test_rerun_failed_exact_attempt(self):
        current = self.state(status="completed", conclusion="failure")
        self.get.side_effect = [(current, False), (201, False), (self.state(run_attempt=3, status="queued"), False)]
        msg = change_run(("owner", "owner/repo", 7, 8, 2, "completed", "failure", "rerun-failed-jobs"), self.cancel)
        self.assertIn("Versuch 3", msg)
        self.assertIn("rerun-failed-jobs", self.get.call_args_list[1].args[0])

    def test_stale_attempt_no_post(self):
        self.get.return_value = (self.state(run_attempt=3), False)
        with self.assertRaises(RecipeChanged):
            change_run(self.run_target(), self.cancel)
        self.assertEqual(self.get.call_count, 1)

    def test_uncertain_post_not_repeated(self):
        self.get.side_effect = [(self.state(), False), TimeoutError(), (self.state(), False)]
        with self.assertRaises(WriteUnconfirmed):
            change_run(self.run_target(), self.cancel)
        self.assertEqual(sum(c.kwargs.get("method") == "POST" for c in self.get.call_args_list), 1)
        self.assertEqual(self.get.call_count, 3)

    def test_permission_error_preserved(self):
        error = HTTPError("https://api.github.com", 403, "Forbidden", {}, None)
        self.get.side_effect = [(self.state(), False), error]
        with self.assertRaises(HTTPError):
            change_run(self.run_target(), self.cancel)
        self.assertEqual(self.get.call_count, 2)

    def test_accepted_but_readback_unavailable(self):
        self.get.side_effect = [(self.state(), False), (202, False), TimeoutError()]
        self.assertIn("noch nicht bestätigt", change_run(self.run_target(), self.cancel))


    def test_rerun_selected_job_from_current_attempt(self):
        from launchpad_desktop.actions_commands import rerun_job
        target = ("owner", "owner/repo", 7, 8, 2, 9, 50, "Build", "completed", "failure")
        listing = {"jobs": [{"id": 9, "run_id": 8, "name": "Build", "status": "completed", "conclusion": "failure"}]}
        current = self.state(status="completed", conclusion="failure")
        self.get.side_effect = [(listing, False), (current, False), (201, False),
                                (self.state(run_attempt=3, status="queued"), False)]
        message = rerun_job(target, self.cancel)
        self.assertIn("Versuch 3", message)
        self.assertEqual(self.get.call_args_list[0].args[2], {"per_page": 50, "page": 2})
        self.assertEqual(self.get.call_args_list[2].args[0], "/repos/owner/repo/actions/jobs/9/rerun")
        self.assertEqual(self.get.call_args_list[2].kwargs["method"], "POST")
        self.get.reset_mock()
        self.get.side_effect = [(listing, False), (self.state(run_attempt=3), False)]
        with self.assertRaises(RecipeChanged):
            rerun_job(target, self.cancel)
        self.assertFalse(any(c.kwargs.get("method") == "POST" for c in self.get.call_args_list))
        self.get.reset_mock()
        self.get.side_effect = [(listing, False), (current, False), TimeoutError(), (current, False)]
        with self.assertRaises(WriteUnconfirmed):
            rerun_job(target, self.cancel)
        self.assertEqual(sum(c.kwargs.get("method") == "POST" for c in self.get.call_args_list), 1)
