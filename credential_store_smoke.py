"""Verify the native credential store using a disposable non-secret entry."""
from pathlib import Path
import platform
import subprocess
import sys
import uuid


SERVICE = "Launchpad Desktop LPD.0 test"
MARKER = "launchpad-desktop-disposable-test-value"


def main():
    if platform.system() not in ("Windows", "Linux"):
        print("CREDENTIAL_STORE=NOT_VERIFIED (Windows or Linux required)")
        return 1
    source = str(Path(__file__).resolve().parent / "src")
    sys.path.insert(0, source)
    from launchpad_desktop.auth import credential_store
    try:
        store = credential_store()
    except Exception as exc:
        print(f"CREDENTIAL_STORE=FAIL TYPE={type(exc).__name__}")
        return 1
    username = "smoke-" + uuid.uuid4().hex
    created = False
    result = 1
    try:
        store.set_password(SERVICE, username, MARKER)
        created = True
        child = subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.path.insert(0, sys.argv[1]); "
             "from launchpad_desktop.auth import credential_store; "
             "sys.exit(0 if credential_store().get_password(sys.argv[2], sys.argv[3]) "
             "== 'launchpad-desktop-disposable-test-value' else 1)",
             source, SERVICE, username],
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
