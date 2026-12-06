from threading import Event
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

from launchpad_desktop.github_connection import account_candidates, probe_connection
from launchpad_desktop.git_discovery import GitHubLoginRequired


class GitHubConnectionTests(TestCase):
    def test_explicit_account_never_depends_on_public_filter(self):
        self.assertEqual(account_candidates("USER", "other", "lp"), ("user",))
        self.assertEqual(account_candidates("", "other", "lp"), ())
        self.assertEqual(account_candidates(None, " User ", "USER"), ("user",))

    def test_legacy_unique_saved_token_is_reused(self):
        def token(owner):
            if owner == "old":
                return "secret"
            raise GitHubLoginRequired()
        with patch("launchpad_desktop.github_connection._github_token", side_effect=token), \
             patch("launchpad_desktop.github_connection._github_get", return_value=({"login": "old"}, False)):
            state = probe_connection(("public-other", "old"), Event())
        self.assertEqual((state.owner, state.state), ("old", "connected"))
        self.assertNotIn("secret", repr(state))

    def test_multiple_saved_tokens_require_choice(self):
        with patch("launchpad_desktop.github_connection._github_token", return_value="token"), \
             patch("launchpad_desktop.github_connection._github_get") as get:
            state = probe_connection(("first", "second"), Event())
        self.assertEqual(state.state, "ambiguous")
        get.assert_not_called()

    def test_missing_and_invalid_are_distinct(self):
        with patch("launchpad_desktop.github_connection._github_token", side_effect=GitHubLoginRequired()):
            self.assertEqual(probe_connection(("user",), Event()).state, "missing")
        with patch("launchpad_desktop.github_connection._github_token", return_value="token"), \
             patch("launchpad_desktop.github_connection._github_get", side_effect=HTTPError("", 401, "", {}, None)):
            self.assertEqual(probe_connection(("user",), Event()).state, "invalid")

    def test_permission_error_does_not_claim_missing_token(self):
        with patch("launchpad_desktop.github_connection._github_token", return_value="token"), \
             patch("launchpad_desktop.github_connection._github_get", side_effect=HTTPError("", 403, "", {}, None)):
            self.assertEqual(probe_connection(("user",), Event()).state, "unverified")
