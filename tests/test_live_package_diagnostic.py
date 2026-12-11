"""CI diagnostic transport remains public and read-only."""
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from scripts.live_package_diagnostic import public_ci_getter


class PublicDiagnosticTests(TestCase):
    def test_only_confirmed_public_repository_gets_subsequent_reads(self):
        stop = Event()
        with patch("launchpad_desktop.git_discovery._github_get", return_value=({"private": False}, False)) as read:
            getter = public_ci_getter("fixture-token")
            with self.assertRaises(ValueError):
                getter("/repos/owner/repo/git/trees/abc", stop)
            read.assert_not_called()
            getter("/repos/owner/repo", stop)
            read.assert_called_once_with("/repos/owner/repo", stop, token="fixture-token")
            getter("/repos/owner/repo/git/trees/abc", stop)
            self.assertEqual(read.call_count, 2)
            read.assert_called_with("/repos/owner/repo/git/trees/abc", stop, token="fixture-token")
            with self.assertRaises(ValueError):
                getter("/user", stop)
            read.return_value = ({"private": True}, False)
            with self.assertRaises(ValueError):
                getter("/repos/owner/other", stop)
            with self.assertRaises(ValueError):
                getter("/repos/owner/other/git/trees/abc", stop)
            self.assertEqual(read.call_count, 3)
