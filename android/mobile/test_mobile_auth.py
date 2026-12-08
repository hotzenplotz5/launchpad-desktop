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

    def test_explicit_launchpad_login_opens_workspace_and_skips_restore(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from PySide6.QtCore import QSettings
        from workspace import Workspace
        with TemporaryDirectory() as directory:
            workspace = Workspace(QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat))
            self.assertTrue(workspace.openWorkspace("alice"))
            auth = MobileAuth(workspace, SessionStore())
            auth._launchpad = "alice"
            with patch.object(auth, "_start", return_value=True) as start:
                self.assertTrue(auth.loginLaunchpadAccount(" Bob "))
                self.assertEqual(workspace.account, "bob")
                self.assertEqual(auth.launchpadAccount, "")
                self.assertEqual(auth._pending, [])
                start.assert_called_once_with("launchpad", "login", "bob")
                start.reset_mock()
                self.assertFalse(auth.loginLaunchpadAccount("invalid account!"))
                self.assertEqual(workspace.account, "bob")
                self.assertFalse(auth._opening_for_login)
                start.assert_not_called()
                self.assertTrue(workspace.openWorkspace("alice"))
                start.assert_called_once_with("launchpad", "restore", "alice")

    def test_incomplete_response_diagnostics_are_safe(self):
        from http.client import IncompleteRead
        from urllib.error import URLError
        from mobile_auth import auth_error
        self.assertEqual(auth_error(URLError(IncompleteRead(b"partial", 5))), "IncompleteRead")

    def test_dns_diagnostics_are_safe_and_follow_wrapped_errors(self):
        from socket import gaierror
        from urllib.error import URLError
        from mobile_auth import auth_error
        failure = gaierror(-2, "private-host")
        self.assertEqual(auth_error(failure), "gaierror")
        self.assertEqual(auth_error(URLError(failure)), "gaierror")
        self.assertEqual(auth_error(RuntimeError("private-token")), "RuntimeError")

    def test_launchpad_reports_identity_stage_without_exposing_credentials(self):
        from contextlib import contextmanager
        from socket import gaierror
        from launchpad_desktop.auth import connect_account
        from unittest.mock import Mock
        stages = []
        @contextmanager
        def failing_session(credential):
            raise gaierror(-2, "private-host")
            yield
        with patch("launchpad_desktop.auth.load_credentials", return_value=sentinel.credential), \
             patch("launchpad_desktop.auth.session", failing_session), \
             patch("launchpad_desktop.auth.authorize") as authorize, \
             patch("launchpad_desktop.auth.save_credentials") as save:
            with self.assertRaises(gaierror):
                connect_account("alice", True, Event(), Mock(), progress=stages.append)
            self.assertEqual(stages, ["load-credential", "verify-identity"])
            authorize.assert_not_called()
            save.assert_not_called()
