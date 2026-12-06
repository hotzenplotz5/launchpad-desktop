"""Backend selection without accessing a user's actual secrets."""
import sys
from unittest import TestCase
from unittest.mock import patch, sentinel

from launchpad_desktop.auth import credential_store, CredentialStoreUnavailable
from launchpad_desktop.application import error_summary
from launchpad_desktop.git_discovery import _github_store


class CredentialStoreTests(TestCase):
    def test_windows_uses_existing_backend(self):
        with patch.object(sys, "platform", "win32"), \
             patch("launchpad_desktop.auth.windows_store", return_value=sentinel.store) as windows, \
             patch("launchpad_desktop.auth.secret_service_store") as linux:
            self.assertIs(credential_store(), sentinel.store)
            windows.assert_called_once_with()
            linux.assert_not_called()

    def test_linux_and_github_use_same_native_backend(self):
        with patch.object(sys, "platform", "linux"), \
             patch("launchpad_desktop.auth.secret_service_store", return_value=sentinel.store) as linux, \
             patch("launchpad_desktop.auth.windows_store") as windows:
            self.assertIs(_github_store(None), sentinel.store)
            linux.assert_called_once_with()
            windows.assert_not_called()
        self.assertIs(_github_store(sentinel.custom), sentinel.custom)

    def test_missing_linux_store_is_safe_and_does_not_fall_back(self):
        with patch.object(sys, "platform", "linux"), \
             patch("launchpad_desktop.auth.secret_service_store", side_effect=RuntimeError("sensitive path")), \
             patch("launchpad_desktop.auth.windows_store") as windows:
            with self.assertRaises(CredentialStoreUnavailable) as caught:
                credential_store()
            self.assertNotIn("sensitive path", error_summary(caught.exception))
            self.assertIn("Secret Service", error_summary(caught.exception))
            windows.assert_not_called()

    def test_unknown_platform_has_no_plaintext_backend(self):
        with patch.object(sys, "platform", "unsupported"):
            with self.assertRaises(CredentialStoreUnavailable):
                credential_store()
