import unittest
from threading import Event
from unittest.mock import patch
from launchpad_desktop.launchpad import DetailRow, SourcePublication
from remote_views import Request, SourceRow, child_requests, read_page


class ParityReads(unittest.TestCase):
    def test_account_recipes(self):
        with patch("remote_views.list_public_recipes") as adapter:
            cancel = Event()
            read_page(Request("account", "alice", "recipes", 50), cancel)
            adapter.assert_called_once_with("alice", 50, cancel)

    def test_exact_source_chain(self):
        source = SourcePublication("p", "1", "noble", "Release", "Published", "https://api.launchpad.net/devel/source")
        row = SourceRow(("p",), source=source)
        child = child_requests(Request("ppa", "alice/test", "packages"), row)["source_builds"]
        with patch("remote_views.publication_chain") as adapter:
            cancel = Event()
            read_page(child, cancel)
            adapter.assert_called_once_with("alice", ("test", source, None), "Binär-Builds", 0, cancel)

    def test_recipe_and_build_references(self):
        child = child_requests(Request("account", "alice", "recipes"), DetailRow(("r",), recipe_link="recipe"))["recipe_builds"]
        with patch("remote_views.list_public_recipe_builds") as adapter:
            cancel = Event()
            read_page(child, cancel)
            adapter.assert_called_once_with("recipe", 0, cancel)
        children = child_requests(child, DetailRow(("b",), build_link="build", build_kind="recipe", log_url="log"))
        self.assertEqual(children["build_details"].build_kind, "recipe")
        self.assertEqual(children["log"].log_url, "log")

    def test_dashboard_shared_adapter(self):
        with patch("remote_views.dashboard") as adapter:
            cancel = Event()
            read_page(Request("ppa", "alice/test", "dashboard", 50), cancel)
            adapter.assert_called_once_with("alice", "test", 50, cancel)
