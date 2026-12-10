import gzip
import io
import unittest
from email.message import Message
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from launchpad_desktop.application import fetch_detail, error_summary
from launchpad_desktop.launchpad import (
    Cancelled, PAGE_SIZE, list_public_builds, list_public_recipes,
    list_public_recipe_builds, read_public_log, missing_install_files,
)


def build(**overrides):
    fields = dict(source_package_name="plugin", source_package_version="1",
                  title="recipe build", distro_series_link="https://api.launchpad.net/devel/ubuntu/resolute",
                  arch_tag="amd64", buildstate="Failed to build", datecreated="2026-12-05",
                  datebuilt=None, archive_link="https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily",
                  build_log_url=None, upload_log_url="https://launchpad.net/log")
    fields.update(overrides)
    return SimpleNamespace(**fields)


class PublicBuildReadTests(unittest.TestCase):
    def test_build_filter_and_pagination_independent_of_publication(self):
        archive = Mock()
        archive.getBuildRecords.return_value = [build() for _ in range(PAGE_SIZE + 1)]
        person = Mock()
        person.getPPAByName.return_value = archive
        session = SimpleNamespace(people={"owner": person})
        with patch("launchpad_desktop.launchpad.public_session", return_value=session):
            page = list_public_builds("owner", "daily", 0, Event(), "plugin", "Failed to build")
            later = list_public_builds("owner", "daily", PAGE_SIZE, Event())
        archive.getBuildRecords.assert_any_call(source_name="plugin", build_state="Failed to build")
        archive.getBuildRecords.assert_called_with()
        self.assertEqual(len(page.rows), PAGE_SIZE)
        self.assertTrue(page.has_next)
        self.assertEqual(page.rows[0].cells, ("plugin", "1", "resolute", "amd64",
                                             "Failed to build", "2026-12-05", "daily"))
        self.assertEqual(page.rows[0].log_url, "https://launchpad.net/log")
        self.assertEqual(len(later.rows), 1)
        self.assertFalse(later.has_next)

    def test_recipe_listing_and_selected_history(self):
        link = "https://api.launchpad.net/devel/~owner/+recipe/plugin"
        recipe = SimpleNamespace(name="plugin", daily_build_archive_link="https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily",
                                 build_daily=True, deb_version_template="{revno}", date_last_modified=None,
                                 self_link=link, builds=[build()])
        session = Mock()
        session.people = {"owner": SimpleNamespace(recipes=[recipe])}
        session.load.return_value = recipe
        with patch("launchpad_desktop.launchpad.public_session", return_value=session):
            page = list_public_recipes("owner", 0, Event())
            session.load.assert_not_called()
            history = list_public_recipe_builds(page.rows[0].recipe_link, 0, Event())
        self.assertEqual(page.rows[0].cells[:3], ("plugin", "daily", "Ja"))
        session.load.assert_called_once_with(link)
        self.assertEqual(history.rows[0].cells[:4],
                         ("recipe build", "resolute", "daily", "Failed to build"))

    def test_cancel_before_network(self):
        cancelled = Event()
        cancelled.set()
        with patch("launchpad_desktop.launchpad.public_session") as session:
            with self.assertRaises(Cancelled):
                list_public_recipes("owner", 0, cancelled)
            session.assert_not_called()

    def test_fetch_detail_reports_error_instead_of_empty_list(self):
        publish = Mock()
        with patch("launchpad_desktop.launchpad.list_public_recipes", side_effect=TimeoutError):
            fetch_detail("recipes", "owner", None, 0, "", "", Event(), publish)
        publish.assert_called_once_with("source_error", "Abfrage fehlgeschlagen: TimeoutError")

    def test_http_status_is_visible_without_body(self):
        error = HTTPError("https://launchpad.net/log", 403, "Forbidden", {}, None)
        self.assertEqual(error_summary(error), "HTTP 403 (HTTPError)")


class LogResponse(io.BytesIO):
    def __init__(self, data, content_type="text/plain"):
        super().__init__(data)
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def geturl(self):
        return "https://launchpadlibrarian.net/log"


class LogReadTests(unittest.TestCase):
    def test_dh_install_fatal_missing_files_from_build_log(self):
        # Minimal public failure excerpt from Launchpad build 33860092.
        paths = ("tools/apply_cefbrowser_zdf_controls_fix.py",
                 "tools/detect_cefbrowser_static_root.py",
                 "tools/install_cefbrowser_zdf_controls_fix.sh")
        text = "\n".join(
            f"dh_install: warning: vdr-plugin-web missing files: {path}" for path in paths
        ) + "\ndh_install: error: missing files, aborting\n"
        self.assertEqual(missing_install_files(text), paths)
        self.assertEqual(missing_install_files(text.replace("\n", "\r\n")), paths)
        for data in (text.encode(), gzip.compress(text.encode())):
            with patch("urllib.request.urlopen", return_value=LogResponse(data)):
                preview = read_public_log("https://launchpad.net/log", Event())
                self.assertEqual(preview.missing_install_files, paths)
                self.assertEqual(preview.text, text)

    def test_missing_install_diagnosis_is_conservative(self):
        warning = "dh_install: warning: pkg missing files: tools/file.py\n"
        fatal = "dh_install: error: missing files, aborting\n"
        self.assertEqual(missing_install_files(warning), ())
        self.assertEqual(missing_install_files(fatal), ())
        self.assertEqual(missing_install_files("compiler error: missing files\n"), ())
        self.assertEqual(missing_install_files(warning + warning + fatal), ("tools/file.py",))
        with patch("launchpad_desktop.launchpad.LOG_PREVIEW_BYTES", len(warning)), patch(
                "urllib.request.urlopen", return_value=LogResponse((warning + fatal).encode())):
            preview = read_public_log("https://launchpad.net/log", Event())
            self.assertTrue(preview.truncated)
            self.assertEqual(preview.missing_install_files, ())

    def test_plain_and_gzip_preview(self):
        for data in (b"build failed\n", gzip.compress(b"build failed\n")):
            with self.subTest(data=data[:2]), patch("urllib.request.urlopen", return_value=LogResponse(data)):
                preview = read_public_log("https://launchpad.net/log", Event())
                self.assertEqual(preview.text, "build failed\n")
                self.assertFalse(preview.truncated)

    def test_truncation_is_explicit(self):
        with patch("launchpad_desktop.launchpad.LOG_PREVIEW_BYTES", 4), patch(
                "urllib.request.urlopen", return_value=LogResponse(gzip.compress(b"123456"))):
            preview = read_public_log("https://launchpad.net/log", Event())
        self.assertEqual(preview.text, "1234")
        self.assertTrue(preview.truncated)

    def test_html_error_is_not_a_log(self):
        with patch("urllib.request.urlopen", return_value=LogResponse(b"<html>", "text/html")):
            with self.assertRaises(ValueError):
                read_public_log("https://launchpad.net/log", Event())


if __name__ == "__main__":
    unittest.main()
