from threading import Event
from unittest import TestCase
from unittest.mock import patch, Mock

from launchpad_desktop.github_actions import actions_page, read_job_log
from launchpad_desktop.launchpad import Cancelled, LOG_PREVIEW_BYTES


class ActionsTests(TestCase):
    def setUp(self):
        self.cancel = Event()

    def test_workflows_pagination(self):
        with patch("launchpad_desktop.github_actions._github_get", return_value=({"workflows": [{"id": 7, "name": "CI"}]}, True)) as get:
            page = actions_page("workflows", (None, "owner/repo"), 50, self.cancel)
        get.assert_called_once_with("/repos/owner/repo/actions/workflows", self.cancel, {"per_page": 50, "page": 2}, None)
        self.assertTrue(page.has_next)
        self.assertEqual(page.rows[0].action_id, 7)

    def test_private_run_keeps_sha_and_attempt(self):
        payload = {"workflow_runs": [{"id": 8, "workflow_id": 7, "head_sha": "a" * 40, "run_attempt": 2, "status": "completed", "conclusion": "failure"}]}
        with patch("launchpad_desktop.github_actions._github_token", return_value="test-token"), patch("launchpad_desktop.github_actions._github_get", return_value=(payload, False)) as get:
            page = actions_page("runs", ("owner", "owner/repo", 7), 0, self.cancel)
        self.assertEqual(get.call_args.args[3], "test-token")
        self.assertEqual(page.rows[0].cells[2], "a" * 40)
        self.assertEqual(page.rows[0].action_attempt, 2)
        self.assertEqual(page.rows[0].cells[5], "failure")

    def test_jobs_of_exact_attempt(self):
        payload = {"jobs": [{"id": 9, "run_id": 8, "steps": [{"number": 1, "name": "Build", "status": "completed", "conclusion": "failure"}]}]}
        with patch("launchpad_desktop.github_actions._github_get", return_value=(payload, False)) as get:
            page = actions_page("jobs", (None, "owner/repo", 7, 8, 2), 0, self.cancel)
        self.assertEqual(get.call_args.args[0], "/repos/owner/repo/actions/runs/8/attempts/2/jobs")
        self.assertEqual(page.rows[0].action_steps, ("1. Build · completed · failure",))

    def test_wrong_identity_or_malformed_collection(self):
        for payload in ({"workflow_runs": [{"id": 8, "workflow_id": 99, "run_attempt": 1}]}, {"other": []}):
            with patch("launchpad_desktop.github_actions._github_get", return_value=(payload, False)):
                with self.assertRaises(ValueError):
                    actions_page("runs", (None, "owner/repo", 7), 0, self.cancel)

    def test_cancel_before_network(self):
        self.cancel.set()
        with patch("launchpad_desktop.github_actions._github_get") as get:
            with self.assertRaises(Cancelled):
                actions_page("workflows", (None, "owner/repo"), 0, self.cancel)
        get.assert_not_called()

    def test_job_log_bounded_and_token_not_redirectable(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.geturl.return_value = "https://logs.example.test/file"
        response.headers.get_content_type.return_value = "text/plain"
        response.read.return_value = b"x" * (LOG_PREVIEW_BYTES + 1)
        with patch("launchpad_desktop.github_actions._github_token", return_value="test-token"), patch("launchpad_desktop.github_actions.urlopen", return_value=response) as open_log:
            preview = read_job_log(("owner", "owner/repo", 9), self.cancel)
        request = open_log.call_args.args[0]
        self.assertEqual(request.unredirected_hdrs["Authorization"], "Bearer test-token")
        self.assertNotIn("Authorization", request.headers)
        response.read.assert_called_once_with(LOG_PREVIEW_BYTES + 1)
        self.assertTrue(preview.truncated)
        self.assertEqual(len(preview.text), LOG_PREVIEW_BYTES)


    def test_artifacts_are_bound_to_run_and_report_expiry(self):
        head = "a" * 40
        run = {"id": 8, "workflow_id": 7, "head_sha": head}
        payload = {"artifacts": [{"id": 9, "name": "build", "size_in_bytes": 100,
                    "expired": False, "digest": "sha256:" + "b" * 64,
                    "workflow_run": {"id": 8, "head_sha": head}},
                   {"id": 10, "name": "old", "size_in_bytes": 0, "expired": True}]}
        with patch("launchpad_desktop.github_actions._github_get", side_effect=[(run, False), (payload, True)]) as get:
            page = actions_page("artifacts", (None, "owner/repo", 7, 8, head), 50, self.cancel)
        self.assertTrue(page.has_next)
        self.assertEqual(page.rows[0].cells[2], "available")
        self.assertEqual(page.rows[1].cells[2], "expired")
        self.assertEqual(get.call_args.args[0], "/repos/owner/repo/actions/runs/8/artifacts")
        self.assertEqual(get.call_args.args[2], {"per_page": 50, "page": 2})
        with patch("launchpad_desktop.github_actions._github_get", return_value=(dict(run, head_sha="c"*40), False)) as get:
            with self.assertRaises(ValueError):
                actions_page("artifacts", (None, "owner/repo", 7, 8, head), 0, self.cancel)
            get.assert_called_once()
