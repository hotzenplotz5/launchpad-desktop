"""LPD.0 diagnostic only: anonymous and optionally authenticated reads."""
import argparse
import platform
import sys
import tempfile
from importlib.metadata import version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", default="hotzenplotz5")
    parser.add_argument("--api-version", choices=("1.0", "beta", "devel"), default="devel")
    parser.add_argument("--oauth", action="store_true", help="Request read-only public access")
    args = parser.parse_args()
    stage = "IMPORT"
    try:
        from launchpadlib.launchpad import Launchpad

        print(f"PYTHON={platform.python_version()} PLATFORM={platform.system()}")
        print(f"LAUNCHPADLIB={version('launchpadlib')}")
        stage = "LOGIN"
        # Separate consumer and disposable HTTP cache for diagnostics.
        with tempfile.TemporaryDirectory(prefix="lpd-smoke-") as directory:
            options = dict(launchpadlib_dir=directory, version=args.api_version, timeout=30)
            if args.oauth:
                import keyring
                if platform.system() == "Windows":
                    from keyring.backends.Windows import WinVaultKeyring
                    from launchpadlib.credentials import KeyringCredentialStore

                    keyring.set_keyring(WinVaultKeyring())
                    options["credential_store"] = KeyringCredentialStore()
                print(f"KEYRING_BACKEND={type(keyring.get_keyring()).__name__}")
                lp = Launchpad.login_with(
                    "Launchpad Desktop LPD.0 read-only", "production",
                    allow_access_levels=["READ_PUBLIC"], **options
                )
                stage = "IDENTITY"
                if lp.me.name != args.account:
                    raise ValueError("OAuth account does not match the requested account")
                print("OAUTH_IDENTITY=PASS")
            else:
                lp = Launchpad.login_anonymously("Launchpad Desktop LPD.0", "production", **options)
            stage = "PERSON"
            person = lp.people[args.account]
            if person.name != args.account:
                raise ValueError("Unexpected person identity")
            print("PROFILE=PASS")
            stage = "PPAS"
            count = 0
            for archive in person.ppas:
                print(f"{archive.name}: {archive.displayname}")
                count += 1
            print(f"PPAS=PASS COUNT={count}")
            print("OAUTH=PASS" if args.oauth else "OAUTH=NOT_VERIFIED")
            print("CREDENTIAL_PERSISTENCE=NOT_VERIFIED")
        return 0
    except Exception as exc:
        # Do not dump exception bodies: OAuth errors may contain secrets.
        response = getattr(exc, "response", None)
        status = getattr(response, "status", None)
        print(f"SMOKE=FAIL STAGE={stage} ERROR_TYPE={type(exc).__name__} HTTP_STATUS={status}",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
