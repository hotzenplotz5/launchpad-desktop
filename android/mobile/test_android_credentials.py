"""Host file-contract tests only; actual AES/GCM and JNI require Android."""
import tempfile
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
import sys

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


    def test_java_varargs_receive_scalar_strings_not_nested_arrays(self):
        keys = Mock()
        keys.containsAlias.return_value = False
        props = SimpleNamespace(PURPOSE_ENCRYPT=1, PURPOSE_DECRYPT=2,
                                BLOCK_MODE_GCM="GCM", ENCRYPTION_PADDING_NONE="NoPadding")
        builder_type, generator_type = Mock(), Mock()
        builder, generator = builder_type.return_value, generator_type.getInstance.return_value
        classes = {"android.security.keystore.KeyProperties": props,
                   "android.security.keystore.KeyGenParameterSpec$Builder": builder_type,
                   "javax.crypto.KeyGenerator": generator_type}
        with patch.dict(sys.modules, {"jnius": SimpleNamespace(autoclass=classes.__getitem__)}), \
             patch.object(self.store, "_keystore", return_value=keys):
            self.assertIs(self.store._key("fixture", True), generator.generateKey.return_value)
        builder_type.assert_called_once_with("fixture", 3)
        builder.setBlockModes.assert_called_once_with("GCM")
        builder.setEncryptionPaddings.assert_called_once_with("NoPadding")
        builder.setKeySize.assert_called_once_with(256)
        builder.setRandomizedEncryptionRequired.assert_called_once_with(True)
        generator.init.assert_called_once_with(builder.build.return_value)
