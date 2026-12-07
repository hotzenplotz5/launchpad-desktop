"""Public mobile request dispatch and bounded, cancellable navigation."""
import unittest
from threading import Event
from unittest.mock import patch

from launchpad_desktop.launchpad import Cancelled, DetailPage, DetailRow, LogPreview, SourcePage, SourcePublication
from remote_views import Request, read_page, child_requests, filtered_request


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
            reader.assert_called_once_with("other", "ppa", 50, event, "", "")

    def test_server_filters_preserve_scope_and_reset_page(self):
        request = Request("ppa", "other/ppa", "builds", 50, lp_account="actor")
        filtered = filtered_request(request, " example ", "Failed to build")
        self.assertEqual((filtered.value, filtered.offset, filtered.lp_account), ("other/ppa", 0, "actor"))
        event = Event()
        with patch("remote_views.list_public_builds") as reader:
            read_page(filtered, event)
            reader.assert_called_once_with("other", "ppa", 0, event, "example", "Failed to build")
        from dataclasses import replace
        with patch("remote_views.list_public_builds") as reader:
            read_page(replace(filtered, offset=50), event)
            reader.assert_called_once_with("other", "ppa", 50, event, "example", "Failed to build")
        with self.assertRaises(ValueError):
            filtered_request(request, "", "Published")

    def test_binary_filter_distinguishes_default_published_from_all(self):
        event = Event()
        request = Request("ppa", "other/ppa", "binaries")
        with patch("remote_views.list_binary_publications") as reader:
            read_page(request, event)
            reader.assert_called_once_with("other", "ppa", 0, event, "", "Published")
        with patch("remote_views.list_binary_publications") as reader:
            read_page(filtered_request(request, "example", ""), event)
            reader.assert_called_once_with("other", "ppa", 0, event, "example", "")
        with self.assertRaises(ValueError):
            filtered_request(Request("account", "other", "archives"), "", "")

    def test_archive_has_direct_build_list(self):
        actions = child_requests(Request("account", "other", "archives"), DetailRow(("ppa",)))
        self.assertEqual(actions["builds"], Request("ppa", "other/ppa", "builds"))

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

    def test_action_chain_retains_workflow_run_and_attempt(self):
        workflow = Request("github", "octocat/Hello-World", "workflows")
        runs = child_requests(workflow, DetailRow(("workflow",), action_id=11))["runs"]
        jobs = child_requests(runs, DetailRow(("run",), action_id=22, action_attempt=3))["jobs"]
        self.assertEqual(jobs.ids, (11, 22, 3))
        event = Event()
        with patch("remote_views.actions_page") as reader:
            read_page(jobs, event)
            reader.assert_called_once_with("jobs", (None, "octocat/Hello-World", 11, 22, 3), 0, event)
        log = child_requests(jobs, DetailRow(("job",), action_id=33))["log"]
        with patch("remote_views.read_job_log", return_value=LogPreview("public log", False)) as reader:
            self.assertEqual(read_page(log, event).text, "public log")
            reader.assert_called_once_with((None, "octocat/Hello-World", 33), event)

    def test_ppa_log_uses_exact_adapter_reference(self):
        builds = Request("ppa", "owner/ppa", "builds")
        self.assertEqual(child_requests(builds, DetailRow(("build",))), {})
        url = "https://launchpad.net/build-log"
        request = child_requests(builds, DetailRow(("build",), log_url=url))["log"]
        event = Event()
        with patch("remote_views.read_public_log") as reader:
            read_page(request, event)
            reader.assert_called_once_with(url, event)

    def test_owner_repository_navigation_uses_dto_identity(self):
        request = Request("github_owner", "octocat", "repositories")
        self.assertEqual(child_requests(request, DetailRow(("label",))), {})
        children = child_requests(request, DetailRow(("label",), github_name="octocat/Hello-World"))
        self.assertEqual(children["branches"].value, "octocat/Hello-World")
        self.assertEqual(children["workflows"].view, "workflows")

    def test_missing_action_identity_cannot_open_child(self):
        request = Request("github", "octocat/Hello-World", "runs", ids=(11,))
        self.assertEqual(child_requests(request, DetailRow(("run",), action_id=22)), {})
