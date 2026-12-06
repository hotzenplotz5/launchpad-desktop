"""Verified HTTPS configuration for the isolated mobile evaluation."""
import ssl
from pathlib import Path
from urllib.request import HTTPSHandler, build_opener, getproxies, install_opener


def verified_context(cafile, system_directory=None):
    """Use explicit trusted roots; never disable host or certificate checks."""
    context = ssl.create_default_context(cafile=str(cafile))
    packaged_count = context.cert_store_stats()["x509_ca"]
    if not packaged_count:
        raise RuntimeError("Bundled CA store empty")
    if system_directory is not None:
        # Android system CA files are hashed with the old subject hash.
        # Load the files explicitly rather than using OpenSSL's capath lookup.
        for path in sorted(Path(system_directory).glob("*.0")):
            if path.is_file():
                context.load_verify_locations(cafile=str(path))
    context.set_alpn_protocols(["http/1.1"])
    if context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname:
        raise RuntimeError("Verified HTTPS context required")
    return context, packaged_count


def android_system_ca_directory():
    # API 34+ uses the Conscrypt APEX; older devices use the system partition.
    # Do not import user-installed CAs or writable application files.
    for path in (
        Path("/apex/com.android.conscrypt/cacerts"),
        Path("/system/etc/security/cacerts"),
    ):
        if path.is_dir() and any(path.glob("*.0")):
            return path
    return None


def install_verified_opener(context):
    # The existing GitHub adapter calls urllib.request.urlopen. Its standard
    # redirect, proxy, response and unredirected Authorization semantics stay intact.
    if context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname:
        raise ValueError("Unverified HTTPS context refused")
    install_opener(build_opener(HTTPSHandler(context=context)))


def https_proxy_configured():
    return bool(getproxies().get("https"))
