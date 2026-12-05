"""Verify Windows Credential Locker using a disposable non-secret entry."""
import platform
import subprocess
import sys
import uuid


SERVICE = "Launchpad Desktop LPD.0 test"
MARKER = "launchpad-desktop-disposable-test-value"


def main():
    if platform.system() != "Windows":
        print("CREDENTIAL_STORE=NOT_VERIFIED (Windows required)")
        return 1
    from keyring.backends.Windows import WinVaultKeyring
    store = WinVaultKeyring()
    username = "smoke-" + uuid.uuid4().hex
    created = False
    result = 1
    try:
        store.set_password(SERVICE, username, MARKER)
        created = True
        child = subprocess.run(
            [sys.executable, "-c",
             "import sys; from keyring.backends.Windows import WinVaultKeyring; "
             "sys.exit(0 if WinVaultKeyring().get_password(sys.argv[1], sys.argv[2]) "
             "== 'launchpad-desktop-disposable-test-value' else 1)",
             SERVICE, username],
            check=False, capture_output=True, timeout=30,
        )
        if child.returncode != 0:
            raise RuntimeError("Credential read in new process failed")
        print("CREDENTIAL_STORE_REUSE=PASS")
        result = 0
    except Exception as exc:
        print(f"CREDENTIAL_STORE=FAIL TYPE={type(exc).__name__}")
    finally:
        if created:
            try:
                store.delete_password(SERVICE, username)
                if store.get_password(SERVICE, username) is not None:
                    raise RuntimeError("Test credential still exists")
                print("CREDENTIAL_STORE_DELETE=PASS")
            except Exception as exc:
                print(f"CREDENTIAL_STORE_DELETE=FAIL TYPE={type(exc).__name__}")
                result = 1
    if result == 0:
        print("CREDENTIAL_STORE=PASS")
    print("OAUTH_TOKEN_REUSE=NOT_VERIFIED")
    return result


if __name__ == "__main__":
    sys.exit(main())
