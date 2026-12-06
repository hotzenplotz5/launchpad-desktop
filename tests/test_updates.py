from datetime import datetime, timezone
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from launchpad_desktop.updates import (REPOSITORY_ID, WORKFLOW_ID, candidates,
                                      check_due, discover_update, version_key,
                                      check_update_action)

NOW = datetime(2026, 12, 6, tzinfo=timezone.utc)
HEAD = "a" * 40


def artifact(name, aid, rid=10, **changes):
    row = dict(name=name, id=aid, expired=False, expires_at="2026-12-20T00:00:00Z",
               size_in_bytes=1000, digest="sha256:" + "b" * 64,
               workflow_run=dict(id=rid, repository_id=REPOSITORY_ID,
                                 head_repository_id=REPOSITORY_ID, head_branch="main", head_sha=HEAD))
    row.update(changes)
    return row


def pair(version, rid=10):
    return [artifact(f"LaunchpadDesktop-{version}-win-x64-setup.exe", rid * 2, rid),
            artifact(f"windows-update-ready-{version}", rid * 2 + 1, rid)]


class UpdateTests(TestCase):
    def test_numeric_version_order_and_strict_syntax(self):
        self.assertGreater(version_key("0.1.10"), version_key("0.1.9"))
        for value in ("0.1", "v0.1.10", "0.01.10", "0.1.10-beta"):
            with self.assertRaises(ValueError):
                version_key(value)

    def test_only_newer_matching_ready_pair(self):
        rows = pair("0.1.9", 1) + pair("0.1.10", 2) + pair("0.1.11", 3)[:1]
        rows += pair("0.1.8", 4)
        result = candidates(rows, "0.1.9", NOW)
        self.assertEqual([x.version for x in result], ["0.1.10"])
        self.assertTrue(result[0].download_url.endswith("/runs/2/artifacts/4"))

    def test_expired_wrong_branch_digest_or_cross_run(self):
        for change in ({"expired": True}, {"expires_at": "2026-12-01T00:00:00Z"},
                       {"digest": "wrong"}, {"size_in_bytes": 0}):
            rows = pair("0.1.32")
            rows[0].update(change)
            self.assertEqual(candidates(rows, "0.1.31", NOW), [])
        rows = pair("0.1.32")
        rows[0]["workflow_run"]["head_branch"] = "other"
        self.assertEqual(candidates(rows, "0.1.31", NOW), [])
        rows = pair("0.1.32")
        rows[1]["workflow_run"]["id"] = 100
        self.assertEqual(candidates(rows, "0.1.31", NOW), [])

    def test_confirm_completed_correct_workflow(self):
        run = dict(id=10, workflow_id=WORKFLOW_ID, head_sha=HEAD,
                   head_branch="main", status="completed", conclusion="success")
        with patch("launchpad_desktop.updates._github_token", return_value="token"), \
             patch("launchpad_desktop.updates._github_get", side_effect=[
                 ({"artifacts": pair("0.1.32")}, False), (run, False)]) as get:
            result = discover_update("owner", "0.1.31", Event(), NOW)
            self.assertEqual(result.version, "0.1.32")
            self.assertEqual(get.call_count, 2)
        run["status"] = "in_progress"
        with patch("launchpad_desktop.updates._github_token", return_value="token"), \
             patch("launchpad_desktop.updates._github_get", side_effect=[
                 ({"artifacts": pair("0.1.32")}, False), (run, False)]):
            self.assertIsNone(discover_update("owner", "0.1.31", Event(), NOW))

    def test_check_interval_and_no_secret_in_error(self):
        self.assertTrue(check_due(0, 100))
        self.assertFalse(check_due(100, 101))
        self.assertTrue(check_due(100, 86500))
        self.assertTrue(check_due(100, 99))
        output = []
        with patch("launchpad_desktop.updates.discover_update", side_effect=RuntimeError("secret token")):
            check_update_action("owner", "0.1.31", Event(), lambda *x: output.append(x))
        self.assertEqual(output[0][0], "update_check")
        self.assertNotIn("secret", str(output))
