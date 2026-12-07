"""Launchpad OAuth using the native credential store on each supported OS."""
import io
import sys
import time
import webbrowser
from contextlib import contextmanager
from tempfile import TemporaryDirectory

from .launchpad import API_VERSION, Cancelled

SERVICE = "Launchpad Desktop / production / public-write"
CONSUMER = "Launchpad Desktop"
SCOPE = "WRITE_PUBLIC"
_platform_store = None


def configure_credential_store(factory):
    """Set an explicit process-local platform provider from the composition root."""
    global _platform_store
    _platform_store = factory


class LoginRequired(Exception):
    pass


class AccountMismatch(Exception):
    pass


class AuthorizationTimeout(Exception):
    pass


class CredentialStoreUnavailable(Exception):
    pass


def windows_store():
    from keyring.backends.Windows import WinVaultKeyring
    return WinVaultKeyring()


def secret_service_store():
    # Select only the OS secret service; never delegate to a generic keyring
    # resolver that could choose a plaintext, third-party or null backend.
    from keyring.backends.SecretService import Keyring
    store = Keyring()
    if store.priority <= 0:
        raise CredentialStoreUnavailable()
    return store


def credential_store():
    try:
        if _platform_store is not None:
            return _platform_store()
        if sys.platform == "win32":
            return windows_store()
        if sys.platform.startswith("linux"):
            return secret_service_store()
    except Exception as exc:
        # Preserve the safe error type, not a local D-Bus path or credential.
        raise CredentialStoreUnavailable() from exc
    raise CredentialStoreUnavailable()


def load_credentials(account, store):
    from launchpadlib.credentials import Credentials
    value = store.get_password(SERVICE, account)
    if value is None:
        return None
    credentials = Credentials()
    credentials.load(io.StringIO(value))
    return credentials


def save_credentials(account, credentials, store):
    buffer = io.StringIO()
    credentials.save(buffer)
    store.set_password(SERVICE, account, buffer.getvalue())


@contextmanager
def session(credentials):
    from launchpadlib.launchpad import Launchpad
    # Authenticated HTTP cache is temporary, never shared with anonymous reads.
    # No automatic reauthorization/retry if a token is revoked.
    with TemporaryDirectory(prefix="launchpad-desktop-auth-") as directory:
        yield Launchpad(credentials=credentials, authorization_engine=None,
                        credential_store=None, service_root="production",
                        cache=directory, timeout=30, version=API_VERSION)


def check_identity(lp, account):
    if lp.me.name.casefold() != account.casefold():
        raise AccountMismatch("Authorized Launchpad account differs")


def authorize(cancelled, browser_open=None, progress=None):
    from launchpadlib.credentials import Credentials
    from lazr.restfulclient.errors import HTTPError

    if cancelled.is_set():
        raise Cancelled()
    credentials = Credentials(CONSUMER)
    if progress is not None:
        progress("request-token")
    url = credentials.get_request_token(web_root="production")
    if progress is not None:
        progress("open-browser")
    if not (browser_open or webbrowser.open)(url + "&allow_permission=" + SCOPE):
        raise RuntimeError("Browser could not be opened")
    if progress is not None:
        progress("exchange-token")
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        if cancelled.wait(5):
            raise Cancelled()
        try:
            credentials.exchange_request_token_for_access_token(web_root="production")
            return credentials
        except HTTPError as exc:
            if str(exc.response.status) != "401":
                raise
    raise AuthorizationTimeout()


def connect_account(account, interactive, cancelled, store=None, browser_open=None, progress=None):
    if cancelled.is_set():
        raise Cancelled()
    if store is None:
        store = credential_store()
    if progress is not None:
        progress("load-credential")
    credentials = load_credentials(account, store)
    if credentials is None:
        if not interactive:
            return False
        if progress is not None:
            credentials = authorize(cancelled, browser_open, progress)
        else:
            credentials = (authorize(cancelled) if browser_open is None
                           else authorize(cancelled, browser_open))
    if cancelled.is_set():
        raise Cancelled()
    if progress is not None:
        progress("verify-identity")
    with session(credentials) as lp:
        check_identity(lp, account)
    if cancelled.is_set():
        raise Cancelled()
    if interactive:
        if progress is not None:
            progress("save-credential")
        save_credentials(account, credentials, store)
    return True


@contextmanager
def authenticated_session(account):
    credentials = load_credentials(account, credential_store())
    if credentials is None:
        raise LoginRequired("Sign in first")
    with session(credentials) as lp:
        check_identity(lp, account)
        yield lp


def forget_account(account, store=None):
    if store is None:
        store = credential_store()
    if store.get_password(SERVICE, account) is not None:
        store.delete_password(SERVICE, account)
