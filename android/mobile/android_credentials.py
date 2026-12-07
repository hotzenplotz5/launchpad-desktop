"""AndroidKeyStore-backed encrypted credentials. No desktop keyring dependency."""
from hashlib import sha256
from base64 import b64encode, b64decode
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
    def _bridge():
        from jnius import autoclass
        return autoclass("org.kivy.android.LpdCredentialCrypto")

    def _trace(self, stage):
        # Fixed stage labels only, no Java messages, aliases or credentials.
        from PySide6.QtCore import qInfo
        qInfo("LPD_AND_MOBILE_KEYSTORE_STAGE " + stage)

    def probe(self):
        try:
            self._trace("bridge")
            bridge = self._bridge()
            self._trace("bridge-ready")
            self._trace("open")
            bridge.probe()
            self._trace("opened")
            if self.selftest in ("write", "restore"):
                return self._probe_persistence(self.selftest)
        except Exception as exc:
            # Never log Java exception messages, which may contain secrets.
            name = getattr(exc, "classname", "")
            if isinstance(name, str):
                name = name.replace("/", ".")
                if name in ("java.lang.ClassNotFoundException", "java.lang.NoClassDefFoundError",
                            "java.lang.NoSuchMethodError", "java.lang.SecurityException",
                            "java.security.KeyStoreException", "java.security.ProviderException",
                            "java.io.IOException"):
                    self._trace(name)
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
                        or not self._bridge().nonExportable(alias)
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
        if self.get_password(service, account) is not None or self._bridge().contains(alias):
            raise CredentialStoreUnavailable()
        return "RESTORED_AND_REMOVED"

    def _encrypt(self, alias, plaintext):
        # Only scalar Strings cross JNI; Java handles varargs, keys and byte[].
        encoded = self._bridge().encrypt(alias, b64encode(plaintext).decode("ascii"))
        return b64decode(encoded, validate=True)

    def _decrypt(self, alias, payload):
        if not payload.startswith(self._MAGIC) or len(payload) < len(self._MAGIC) + self._IV_SIZE + 16:
            raise CredentialStoreUnavailable()
        encoded = self._bridge().decrypt(alias, b64encode(payload).decode("ascii"))
        return b64decode(encoded, validate=True)

    def _delete_key(self, alias):
        self._bridge().delete(alias)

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
