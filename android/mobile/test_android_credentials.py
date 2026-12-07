"""Host file-contract tests only; actual AES/GCM and JNI require Android."""
import tempfile
import unittest
from unittest.mock import patch

from android_credentials import AndroidCredentialStore
from launchpad_desktop.auth import CredentialStoreUnavailable


class AndroidCredentialContract(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = AndroidCredentialStore(self.temp.name)

    def test_roundtrip_file_contract_and_account_isolation(self):
        # Synthetic bytes stand in for the platform crypto boundary, not a
        # product fallback. The host cannot exercise AndroidKeyStore.
        with patch.object(self.store, "_encrypt", return_value=b"ciphertext"), \
             patch.object(self.store, "_decrypt", return_value=b"synthetic"):
            self.store.set_password("GitHub", "Alice", "synthetic")
            alias, path = self.store._identity("GitHub", "alice")
            self.assertEqual(path.read_bytes(), b"ciphertext")
            self.assertNotIn("alice", path.name)
            self.assertEqual(self.store.get_password("GitHub", "ALICE"), "synthetic")
            self.assertIsNone(self.store.get_password("Launchpad", "alice"))
            self.assertIsNone(self.store.get_password("GitHub", "bob"))
        with patch.object(self.store, "_delete_key") as delete:
            self.store.delete_password("GitHub", "Alice")
            delete.assert_called_once_with(alias)
            self.assertFalse(path.exists())

    def test_failed_encryption_preserves_existing_ciphertext(self):
        _, path = self.store._identity("GitHub", "alice")
        path.write_bytes(b"old")
        with patch.object(self.store, "_encrypt", side_effect=RuntimeError("secret details")):
            with self.assertRaises(CredentialStoreUnavailable) as caught:
                self.store.set_password("GitHub", "alice", "synthetic")
        self.assertNotIn("secret details", str(caught.exception))
        self.assertEqual(path.read_bytes(), b"old")

    def test_corruption_never_returns_plaintext(self):
        _, path = self.store._identity("GitHub", "alice")
        path.write_bytes(b"synthetic")
        with patch.object(self.store, "_decrypt", side_effect=ValueError("private")):
            with self.assertRaises(CredentialStoreUnavailable):
                self.store.get_password("GitHub", "alice")

    def test_probe_reports_fixed_stage_labels_not_credentials(self):
        with patch.object(self.store, "_trace") as trace, patch.object(self.store, "_keystore"):
            self.assertEqual(self.store.probe(), "")
            self.assertEqual([c.args for c in trace.call_args_list], [("open",), ("opened",)])
