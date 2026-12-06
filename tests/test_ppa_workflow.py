import tempfile
import unittest
from pathlib import Path
from threading import Event

from launchpad_desktop.application import refresh_archives, error_summary
from unittest.mock import patch
from launchpad_desktop.cache import Cache
from launchpad_desktop.launchpad import Archive


class PpaWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache = Cache(Path(self.temp.name) / "cache.sqlite3")
        self.cancelled = Event()
        self.events = []

    def publish(self, kind, value):
        self.events.append((kind, value))

    def test_account_isolation_and_empty_snapshot(self):
        self.cache.save("first", (Archive("alpha", "Alpha"),))
        self.assertIsNone(self.cache.load("second"))
        self.cache.save("second", ())
        self.assertEqual(self.cache.load("second").archives, ())
        self.assertEqual(self.cache.load("first").archives[0].name, "alpha")

    def test_cache_first_then_live(self):
        self.cache.save("first", (Archive("old", "Old"),))
        new = (Archive("new", "New"),)
        refresh_archives("first", self.cache, self.cancelled, self.publish,
                         reader=lambda account, cancelled: new)
        self.assertEqual([kind for kind, _ in self.events], ["cache", "live"])
        self.assertEqual(self.events[0][1].archives[0].name, "old")
        self.assertEqual(self.cache.load("first").archives, new)

    def test_network_failure_keeps_previous_snapshot(self):
        old = self.cache.save("first", (Archive("old", "Old"),))

        def fail(account, cancelled):
            raise TimeoutError("sensitive diagnostic detail")

        refresh_archives("first", self.cache, self.cancelled, self.publish, reader=fail)
        self.assertEqual([kind for kind, _ in self.events], ["cache", "error"])
        self.assertNotIn("sensitive", self.events[-1][1])
        self.assertEqual(self.cache.load("first"), old)

    def test_cancelled_refresh_does_not_replace_cache(self):
        old = self.cache.save("first", (Archive("old", "Old"),))

        def cancel(account, cancelled):
            cancelled.set()
            return (Archive("new", "New"),)

        refresh_archives("first", self.cache, self.cancelled, self.publish, reader=cancel)
        self.assertEqual([kind for kind, _ in self.events], ["cache"])
        self.assertEqual(self.cache.load("first"), old)

    def test_permission_error_has_safe_numeric_diagnostics(self):
        exc = PermissionError(13, "private token or path", "private filename")
        exc.winerror = 5
        result = error_summary(exc)
        self.assertIn("errno=13", result)
        self.assertIn("winerror=5", result)
        self.assertNotIn("private", result)

    def test_public_session_uses_explicit_application_cache(self):
        from launchpad_desktop import launchpad
        path = Path(self.temp.name) / "anonymous-http"
        with patch.object(launchpad, "_public_cache_directory", None), \
             patch("launchpadlib.launchpad.Launchpad.login_anonymously") as login:
            launchpad.configure_public_cache(path)
            launchpad.public_session()
            login.assert_called_once_with("Launchpad Desktop", "production",
                                          launchpadlib_dir=str(path),
                                          version=launchpad.API_VERSION, timeout=30)


if __name__ == "__main__":
    unittest.main()
