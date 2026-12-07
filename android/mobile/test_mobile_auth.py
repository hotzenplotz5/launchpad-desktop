"""Credential isolation and authenticated read routing; no real token or writes."""
import unittest
from threading import Event
from unittest.mock import patch, sentinel

from mobile_auth import MobileAuth, SessionStore
from remote_views import Request, read_page
from launchpad_desktop.auth import credential_store, configure_credential_store


class MobileAuthTests(unittest.TestCase):
    def test_explicit_store_and_isolation(self):
        store = SessionStore()
        self.addCleanup(configure_credential_store, None)
        configure_credential_store(lambda: store)
        self.assertIs(credential_store(), store)
        store.set_password("service", "Alice", "synthetic")
        self.assertEqual(store.get_password("service", "alice"), "synthetic")
        self.assertIsNone(store.get_password("other", "alice"))
        self.assertIsNone(store.get_password("service", "bob"))
        store.delete_password("service", "ALICE")
        self.assertIsNone(store.get_password("service", "alice"))
        store.set_password("service", "bob", "synthetic")
        store.clear()
        self.assertIsNone(store.get_password("service", "bob"))

    def test_private_and_shared_repositories_use_connected_identity(self):
        cancelled = Event()
        with patch("remote_views.github_repositories", return_value=sentinel.page) as fetch:
            self.assertIs(read_page(Request("github_owner", "alice", "repositories",
                                           github_account="alice"), cancelled), sentinel.page)
            fetch.assert_called_once_with("alice", 0, cancelled, authenticated=True, include_shared=True)

    def test_other_owner_is_public(self):
        cancelled = Event()
        with patch("remote_views.github_repositories", return_value=sentinel.page) as fetch:
            read_page(Request("github_owner", "other", "repositories", github_account="alice"), cancelled)
            fetch.assert_called_once_with("other", 0, cancelled)

    def test_private_branches_and_actions_use_actor_not_owner(self):
        cancelled = Event()
        with patch("remote_views.github_branches") as branches, patch("remote_views.actions_page") as actions:
            read_page(Request("github", "other/private", "branches", github_account="alice"), cancelled)
            branches.assert_called_once_with("other/private", 0, cancelled, account="alice")
            read_page(Request("github", "other/private", "workflows", github_account="alice"), cancelled)
            actions.assert_called_once_with("workflows", ("alice", "other/private"), 0, cancelled)

    def test_explicit_saved_login_retry_does_not_replace_token(self):
        from unittest.mock import Mock
        from PySide6.QtCore import QObject, Signal
        class Workspace(QObject):
            changed = Signal()
            account = "alice"
            settings = Mock()
        workspace = Workspace()
        workspace.settings.value.return_value = "alice"
        store = SessionStore()
        store.persistent = True
        auth = MobileAuth(workspace, store)
        with patch.object(auth, "_start", return_value=True) as start:
            self.assertTrue(auth.retryGithub())
            start.assert_called_once_with("github", "restore", "alice")
            auth._github = "alice"
            start.reset_mock()
            self.assertFalse(auth.retryGithub())
            start.assert_not_called()
            self.assertTrue(auth.retryStore())
            start.assert_called_once_with("store", "probe", "local")
