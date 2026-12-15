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

    def test_scoped_ppa_package_pages_use_selected_owner(self):
        from launchpad_desktop.application import fetch_detail
        from launchpad_desktop.launchpad import SourcePage, SourcePublication, DetailPage, DetailRow
        from launchpad_desktop.ppa_admin import PPAInfo, PPASettings
        source = SourcePage((SourcePublication("pkg", "1", "noble", "Release", "Published", "https://api.launchpad.net/devel/source"),), 50, True, "Archive")
        binary = DetailPage("daily · binaries", ("Name",), (DetailRow(("pkg",)),), 50, True)
        info = PPAInfo("daily", "archive-link", PPASettings("Daily", "Description", True, False, False), "Active", ("amd64",))
        with patch("launchpad_desktop.application.list_public_sources", return_value=source) as read:
            fetch_detail("profile_ppa_sources", "example", ("other", "daily"), 50, "", "", self.cancelled, self.publish)
            read.assert_called_once_with("other", "daily", 50, self.cancelled)
            kind, page = self.events[-1]
            self.assertEqual(kind, "detail")
            self.assertEqual(page.rows[0].cells, ("pkg", "1", "noble", "Release", "Published"))
            self.assertEqual(page.rows[0].source, source.rows[0])
            self.assertTrue(page.has_next)
        with patch("launchpad_desktop.operations.list_binary_publications", return_value=binary) as read:
            fetch_detail("profile_ppa_binaries", "example", ("other", "daily"), 50, "", "", self.cancelled, self.publish)
            read.assert_called_once_with("other", "daily", 50, self.cancelled, "", "Published")
            self.assertTrue(self.events[-1][1].title.startswith("other/"))
        with patch("launchpad_desktop.ppa_admin.read_ppa", return_value=info) as read:
            fetch_detail("profile_ppa_details", "example", ("other", "daily"), 0, "", "", self.cancelled, self.publish)
            read.assert_called_once_with("other", "daily", self.cancelled)
            self.assertEqual(self.events[-1][0], "detail")
            self.assertIn(("Architekturen", "amd64"), [r.cells for r in self.events[-1][1].rows])

    def test_scoped_source_chain_uses_archive_owner_and_exact_publication(self):
        from launchpad_desktop.application import fetch_detail
        from launchpad_desktop.launchpad import SourcePublication, DetailPage
        source = SourcePublication("pkg", "1", "noble", "Release", "Published", "https://api.launchpad.net/devel/source")
        result = DetailPage("chain", (), (), 0, False)
        with patch("launchpad_desktop.publication_chain.publication_chain", return_value=result) as read:
            fetch_detail("source_chain_builds", "example", ("daily", source, 50, "other"), 0, "", "", self.cancelled, self.publish)
            read.assert_called_once_with("other", ("daily", source, 50), "Binär-Builds", 0, self.cancelled)
            self.assertEqual(self.events[-1], ("detail", result))
            fetch_detail("source_chain_binaries", "example", ("daily", source, 50, "other"), 0, "", "", self.cancelled, self.publish)
            read.assert_called_with("other", ("daily", source, 50), "Binärpublikationen", 0, self.cancelled)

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
