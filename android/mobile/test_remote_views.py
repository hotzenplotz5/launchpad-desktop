"""Public mobile request dispatch and bounded, cancellable navigation."""
import unittest
from threading import Event
from unittest.mock import patch

from launchpad_desktop.launchpad import Cancelled, DetailPage, SourcePage, SourcePublication
from remote_views import Request, read_page


class PublicReadTests(unittest.TestCase):
    def test_owner_is_public_and_explicit(self):
        event = Event()
        with patch("remote_views.github_repositories") as reader:
            self.assertIs(read_page(Request("github_owner", "octocat", "repositories", 50), event),
                          reader.return_value)
            reader.assert_called_once_with("octocat", 50, event)

    def test_workflows_never_infer_credentials(self):
        event = Event()
        with patch("remote_views.actions_page") as reader:
            read_page(Request("github", "octocat/Hello-World", "workflows"), event)
            reader.assert_called_once_with("workflows", (None, "octocat/Hello-World"), 0, event)

    def test_ppa_uses_explicit_owner(self):
        event = Event()
        with patch("remote_views.list_public_builds") as reader:
            read_page(Request("ppa", "other/ppa", "builds", 50), event)
            reader.assert_called_once_with("other", "ppa", 50, event)

    def test_source_page_preserves_rows_and_pagination(self):
        page = SourcePage((SourcePublication("example", "1", "noble", "Release", "Published"),), 50, True, "")
        with patch("remote_views.list_public_sources", return_value=page):
            result = read_page(Request("ppa", "other/ppa", "packages", 50), Event())
        self.assertIsInstance(result, DetailPage)
        self.assertEqual(result.rows[0].cells, ("example", "1", "noble", "Release", "Published"))
        self.assertTrue(result.has_next)
        self.assertEqual(result.offset, 50)

    def test_cancelled_and_unsupported_requests(self):
        cancelled = Event()
        cancelled.set()
        with self.assertRaises(Cancelled):
            read_page(Request("github", "octocat/Hello-World", "branches"), cancelled)
        with self.assertRaises(ValueError):
            read_page(Request("github", "octocat/Hello-World", "delete"), Event())
