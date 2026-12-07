"""AndroidKeyStore-backed encrypted credentials. No desktop keyring dependency."""
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock
import os

from launchpad_desktop.auth import CredentialStoreUnavailable


class AndroidCredentialStore:
    persistent = True
    _PREFIX = "launchpad-mobile-v1-"
    _MAGIC = b"LPD1"
    _IV_SIZE = 12

    def __init__(self, directory, selftest=""):
        self.directory = Path(directory)
        self.selftest = selftest
        self._lock = RLock()

    def _identity(self, service, account):
        digest = sha256((service + "\0" + account.casefold()).encode("utf-8")).hexdigest()
        alias = self._PREFIX + digest
        return alias, self.directory / (alias + ".enc")

    @staticmethod
    def _keystore():
        from jnius import autoclass
        keys = autoclass("java.security.KeyStore").getInstance("AndroidKeyStore")
        keys.load(None, None)
        return keys

    def _trace(self, stage):
        # Fixed stage labels only, no Java messages, aliases or credentials.
        from PySide6.QtCore import qInfo
        qInfo("LPD_AND_MOBILE_KEYSTORE_STAGE " + stage)

    def probe(self):
        try:
            self._trace("open")
            self._keystore()
            self._trace("opened")
            if self.selftest in ("write", "restore"):
                return self._probe_persistence(self.selftest)
        except Exception as exc:
            raise CredentialStoreUnavailable() from exc
        return ""

    def _probe_persistence(self, phase):
        # Only an explicit app-private debug fixture requests this test.
        # This namespace is not used by either provider or real credentials.
        service, account = "lpd-emulator-selftest-v1", "fixture"
        value = "synthetic-local-fixture-ä"
        alias, path = self._identity(service, account)
        if phase == "write":
            self._trace("fixture-clean")
            self.delete_password(service, account)
            try:
                self._trace("fixture-encrypt")
                self.set_password(service, account, value)
                first = path.read_bytes()
                self._trace("fixture-encrypt-again")
                self.set_password(service, account, value)
                second = path.read_bytes()
                self._trace("fixture-verify")
                if (first == second or value.encode("utf-8") in second
                        or self._key(alias, False).getEncoded() is not None
                        or self.get_password(service, account) != value
                        or self.get_password(service, "different") is not None):
                    raise CredentialStoreUnavailable()
            except Exception:
                self.delete_password(service, account)
                raise
            return "WRITTEN"
        try:
            self._trace("fixture-restore")
            if self.get_password(service, account) != value:
                raise CredentialStoreUnavailable()
        finally:
            self._trace("fixture-remove")
            self.delete_password(service, account)
        if self.get_password(service, account) is not None or self._keystore().containsAlias(alias):
            raise CredentialStoreUnavailable()
        return "RESTORED_AND_REMOVED"

    @staticmethod
    def _bytes(value):
        return bytes(item & 255 for item in value)

    def _key(self, alias, create):
        from jnius import autoclass
        keys = self._keystore()
        if keys.containsAlias(alias):
            return keys.getKey(alias, None)
        if not create:
            raise CredentialStoreUnavailable()
        props = autoclass("android.security.keystore.KeyProperties")
        builder = autoclass("android.security.keystore.KeyGenParameterSpec$Builder")(
            alias, props.PURPOSE_ENCRYPT | props.PURPOSE_DECRYPT)
        builder.setKeySize(256)
        # PyJNIus 1.7.0 packs Java varargs itself. Passing a list nests a
        # String[] inside String[] and aborts ART with ArrayStoreException.
        builder.setBlockModes(props.BLOCK_MODE_GCM)
        builder.setEncryptionPaddings(props.ENCRYPTION_PADDING_NONE)
        builder.setRandomizedEncryptionRequired(True)
        generator = autoclass("javax.crypto.KeyGenerator").getInstance("AES", "AndroidKeyStore")
        generator.init(builder.build())
        return generator.generateKey()

    def _encrypt(self, alias, plaintext):
        from jnius import autoclass
        cipher = autoclass("javax.crypto.Cipher")
        operation = cipher.getInstance("AES/GCM/NoPadding")
        operation.init(cipher.ENCRYPT_MODE, self._key(alias, True))
        iv = self._bytes(operation.getIV())
        if len(iv) != self._IV_SIZE:
            raise CredentialStoreUnavailable()
        encrypted = self._bytes(operation.doFinal(bytearray(plaintext)))
        return self._MAGIC + iv + encrypted

    def _decrypt(self, alias, payload):
        from jnius import autoclass
        if not payload.startswith(self._MAGIC) or len(payload) < len(self._MAGIC) + self._IV_SIZE + 16:
            raise CredentialStoreUnavailable()
        start = len(self._MAGIC)
        iv, encrypted = payload[start:start + self._IV_SIZE], payload[start + self._IV_SIZE:]
        cipher = autoclass("javax.crypto.Cipher")
        operation = cipher.getInstance("AES/GCM/NoPadding")
        params = autoclass("javax.crypto.spec.GCMParameterSpec")(128, bytearray(iv))
        operation.init(cipher.DECRYPT_MODE, self._key(alias, False), params)
        return self._bytes(operation.doFinal(bytearray(encrypted)))

    def _delete_key(self, alias):
        keys = self._keystore()
        if keys.containsAlias(alias):
            keys.deleteEntry(alias)

    def get_password(self, service, account):
        alias, path = self._identity(service, account)
        with self._lock:
            try:
                payload = path.read_bytes()
            except FileNotFoundError:
                return None
            except Exception as exc:
                raise CredentialStoreUnavailable() from exc
            try:
                return self._decrypt(alias, payload).decode("utf-8")
            except Exception as exc:
                raise CredentialStoreUnavailable() from exc

    def set_password(self, service, account, value):
        alias, path = self._identity(service, account)
        temporary = None
        with self._lock:
            try:
                payload = self._encrypt(alias, value.encode("utf-8"))
                self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                with NamedTemporaryFile(dir=self.directory, delete=False) as output:
                    temporary = Path(output.name)
                    output.write(payload)
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temporary, path)
            except Exception as exc:
                raise CredentialStoreUnavailable() from exc
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)

    def delete_password(self, service, account):
        alias, path = self._identity(service, account)
        with self._lock:
            try:
                self._delete_key(alias)
                path.unlink(missing_ok=True)
            except Exception as exc:
                raise CredentialStoreUnavailable() from exc

    def close(self):
        # No logout on normal process exit: the Android key is non-exportable.
        pass
