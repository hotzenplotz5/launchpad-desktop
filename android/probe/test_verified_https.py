"""Offline regression for explicit TLS verification and standard urllib transport."""
import ssl
import unittest
from unittest.mock import patch

import certifi

from verified_https import install_verified_opener, verified_context


class VerifiedHttpsTests(unittest.TestCase):
    def test_explicit_context_has_ca_and_requires_hostname(self):
        context, roots = verified_context(certifi.where())
        self.assertGreater(roots, 0)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_invalid_bundle_fails_closed(self):
        with self.assertRaises((OSError, ssl.SSLError)):
            verified_context("/nonexistent/lpd-ca-bundle.pem")

    def test_unverified_context_is_rejected(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        with patch("verified_https.install_opener") as install:
            with self.assertRaises(ValueError):
                install_verified_opener(context)
            install.assert_not_called()

    def test_urllib_handler_uses_verified_context(self):
        context, _ = verified_context(certifi.where())
        with patch("verified_https.install_opener") as install:
            install_verified_opener(context)
            opener = install.call_args.args[0]
            handlers = [handler for handler in opener.handlers if hasattr(handler, "_context")]
            self.assertTrue(any(handler._context is context for handler in handlers))


if __name__ == "__main__":
    unittest.main()
