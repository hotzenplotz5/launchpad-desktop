import io
import json
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler

from launchpad_desktop.launchpad import Cancelled, PAGE_SIZE
from launchpad_desktop.git_discovery import (
    GITHUB_SERVICE, GitHubAccountMismatch, GitHubLoginRequired,
    _github_token, connect_github, forget_github, github_branches,
    github_repositories, owned_projects, personal_repositories,
)


class Response(io.BytesIO):
    def __init__(self, value, link=""):
        super().__init__(json.dumps(value).encode())
        self.headers = {"Link": link}


def repository(name="test/example", private=False):
    return dict(full_name=name, private=private, description="Example", default_branch="main",
                fork=True, archived=False, pushed_at="2026-12-05", clone_url="https://github.com/" + name + ".git")


class DiscoveryTests(unittest.TestCase):
    def test_organization_scope_uses_actor_token_and_exact_owner(self):
        with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy") as token, patch(
                "launchpad_desktop.git_discovery.urlopen", return_value=Response(
                    [repository("team/core"), repository("other/core"), repository("team/private", True)])) as network:
            page = github_repositories("team", 0, Event(), organization_actor="alice")
        token.assert_called_once_with("alice")
        self.assertEqual(urlsplit(network.call_args.args[0].full_url).path, "/orgs/team/repos")
        self.assertEqual([row.github_name for row in page.rows], ["team/core", "team/private"])

    def test_organization_discovery_falls_back_to_public_memberships(self):
        from launchpad_desktop.git_discovery import github_organizations
        with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy"), patch(
                "launchpad_desktop.git_discovery._github_page",
                side_effect=[([], False), ([{"login": "team"}], False)]) as reader:
            page = github_organizations("alice", 0, Event())
        self.assertEqual(page.rows[0].project_name, "team")
        self.assertIn("öffentliche", page.summary)
        self.assertEqual(reader.call_args_list[1].args[0], "/users/alice/orgs")

    def test_owned_projects_are_paged(self):
        person = Mock()
        person.getOwnedProjects.return_value = [SimpleNamespace(name=f"project-{i}", title="Project", summary=None)
                                                for i in range(PAGE_SIZE + 1)]
        lp = SimpleNamespace(people={"test": person})
        with patch("launchpad_desktop.git_discovery.public_session", return_value=lp):
            first = owned_projects("test", 0, Event())
            last = owned_projects("test", PAGE_SIZE, Event())
        self.assertEqual(len(first.rows), PAGE_SIZE)
        self.assertTrue(first.has_next)
        self.assertFalse(last.has_next)
        self.assertEqual(last.rows[0].project_name, f"project-{PAGE_SIZE}")

    def test_personal_repo_keeps_import_resource_link(self):
        person = object()
        resource = SimpleNamespace(unique_name="~test/+git/example", repository_type="Imported",
                                   default_branch="refs/heads/main", date_last_modified="today", self_link="api-link")
        repos = Mock()
        repos.getRepositories.return_value = [resource]
        lp = SimpleNamespace(people={"test": person}, git_repositories=repos)
        with patch("launchpad_desktop.git_discovery.public_session", return_value=lp):
            result = personal_repositories("test", 0, Event())
        repos.getRepositories.assert_called_once_with(target=person)
        self.assertEqual(result.rows[0].repository_link, "api-link")

    def test_public_repositories_use_one_page_without_token(self):
        with patch("launchpad_desktop.git_discovery.urlopen", return_value=Response(
                [repository(), repository("test/private", True), repository("other/example")],
                '<https://api.github.com/users/test/repos?page=3>; rel="next"')) as network:
            result = github_repositories("test", PAGE_SIZE, Event())
        request = network.call_args.args[0]
        self.assertEqual(urlsplit(request.full_url).path, "/users/test/repos")
        self.assertEqual(parse_qs(urlsplit(request.full_url).query)["page"], ["2"])
        self.assertIsNone(request.get_header("Authorization"))
        self.assertTrue(result.has_next)
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0].github_clone_url, "https://github.com/test/example.git")
        self.assertEqual(result.rows[0].cells[3:5], ("Fork", "Öffentlich"))

    def test_private_repositories_use_separate_token_and_never_prepare_public_import(self):
        with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy") as token, patch(
                "launchpad_desktop.git_discovery.urlopen", return_value=Response(
                    [repository("test/private", True), repository("other/private", True)])) as network:
            result = github_repositories("test", 0, Event(), authenticated=True)
        token.assert_called_once_with("test")
        request = network.call_args.args[0]
        self.assertEqual(urlsplit(request.full_url).path, "/user/repos")
        self.assertEqual(request.get_header("Authorization"), "Bearer dummy")
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rows[0].cells[4], "Privat")
        self.assertEqual(result.rows[0].github_clone_url, "")

    def test_authenticated_scope_includes_collaborators_and_organizations(self):
        with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy") as token, patch(
                "launchpad_desktop.git_discovery.urlopen", return_value=Response(
                    [repository("test/private", True), repository("other/shared", True)])) as network:
            result = github_repositories("test", 0, Event(), authenticated=True, include_shared=True)
        token.assert_called_once_with("test")
        params = parse_qs(urlsplit(network.call_args.args[0].full_url).query)
        self.assertEqual(params["affiliation"], ["owner,collaborator,organization_member"])
        self.assertEqual([row.github_name for row in result.rows], ["test/private", "other/shared"])

    def test_recent_public_repository_preview_uses_one_bounded_request(self):
        with patch("launchpad_desktop.git_discovery.urlopen", return_value=Response([repository()])) as network:
            page = github_repositories("test", 0, Event(), recent=True)
        network.assert_called_once()
        query = parse_qs(urlsplit(network.call_args.args[0].full_url).query)
        self.assertEqual(query["sort"], ["pushed"])
        self.assertEqual(query["direction"], ["desc"])
        self.assertIsNone(network.call_args.args[0].get_header("Authorization"))
        self.assertEqual(page.rows[0].github_name, "test/example")

    def test_recent_authenticated_preview_includes_private_own_not_shared(self):
        with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy"), patch(
                "launchpad_desktop.git_discovery.urlopen", return_value=Response(
                    [repository("test/private", True), repository("other/shared", True), repository("test/public")])) as network:
            page = github_repositories("test", 0, Event(), authenticated=True, recent=True)
        network.assert_called_once()
        request = network.call_args.args[0]
        self.assertEqual(urlsplit(request.full_url).path, "/user/repos")
        params = parse_qs(urlsplit(request.full_url).query)
        self.assertEqual(params["affiliation"], ["owner"])
        self.assertEqual(params["sort"], ["pushed"])
        self.assertEqual(params["direction"], ["desc"])
        self.assertEqual([r.github_name for r in page.rows], ["test/private", "test/public"])
        self.assertFalse(page.rows[0].github_clone_url)

    def test_exact_repository_bypasses_pagination_and_keeps_owner(self):
        with patch("launchpad_desktop.git_discovery.urlopen", return_value=Response(repository("test/vdr-suite"))) as network:
            page = github_repositories("test", 0, Event(), exact_name="vdr-suite")
        network.assert_called_once()
        self.assertEqual(urlsplit(network.call_args.args[0].full_url).path, "/repos/test/vdr-suite")
        self.assertEqual(page.rows[0].github_name, "test/vdr-suite")
        self.assertFalse(page.has_next)
        with self.assertRaises(ValueError):
            github_repositories("test", 0, Event(), exact_name="other/vdr-suite")

    def test_branch_head_is_mapped_and_no_repository_fanout(self):
        with patch("launchpad_desktop.git_discovery.urlopen", return_value=Response(
                [dict(name="main", commit={"sha": "abc"}, protected=True)])) as network:
            page = github_branches("test/example", 0, Event())
        self.assertEqual(page.rows[0].cells, ("main", "abc", "Ja", ""))
        self.assertIn("angemeldeten GitHub-Zugang", page.summary)
        self.assertEqual(urlsplit(network.call_args.args[0].full_url).path, "/repos/test/example/branches")
        network.assert_called_once()

    def test_branch_dates_are_batched_sorted_and_sha_bound(self):
        from launchpad_desktop.git_discovery import sort_branch_rows
        a, b, c = "a"*40, "b"*40, "c"*40
        values = [dict(name=name, commit={"sha": sha}, protected=False)
                  for name, sha in (("alpha", a), ("new", b), ("same-head", b), ("unknown", c))]
        response = {"data": {"repository": {"nameWithOwner": "test/example",
                    "c0": {"oid": a, "committedDate": "2026-12-01T10:00:00Z"},
                    "c1": {"oid": b, "committedDate": "2026-12-15T13:00:00+01:00"},
                    "c2": {"oid": a, "committedDate": "2026-12-20T00:00:00Z"}}}}
        with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy"), patch(
                "launchpad_desktop.git_discovery._github_get", side_effect=[(values, True), (response, False)]) as api:
            page = github_branches("test/example", 0, Event(), account="test")
        self.assertEqual(api.call_count, 2)
        query = api.call_args.kwargs["body"]["query"]
        self.assertEqual(query.count(b), 1)
        self.assertEqual(api.call_args.args[0], "/graphql")
        self.assertEqual(api.call_args.kwargs["method"], "POST")
        self.assertEqual([r.cells[0] for r in page.rows], ["new", "same-head", "alpha", "unknown"])
        self.assertEqual(page.rows[0].cells[-1], "2026-12-15T12:00:00Z")
        self.assertEqual(page.rows[-1].cells[-1], "")
        self.assertTrue(page.has_next)
        self.assertIn("geladenen Seite", page.summary)
        self.assertIn("unbekannte Daten", page.summary)
        self.assertEqual([r.cells[0] for r in sort_branch_rows(page.rows, "oldest", cells=lambda r:r.cells)],
                         ["alpha", "new", "same-head", "unknown"])
        self.assertEqual([r.cells[0] for r in sort_branch_rows(page.rows, "name", cells=lambda r:r.cells)],
                         ["alpha", "new", "same-head", "unknown"])

    def test_branch_date_failure_preserves_rest_page(self):
        values = [dict(name="main", commit={"sha": "a"*40}, protected=True)]
        with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy"), patch(
                "launchpad_desktop.git_discovery._github_get", side_effect=[(values, False), OSError("offline")]):
            page = github_branches("test/example", 0, Event(), account="test")
        self.assertEqual(page.rows[0].cells, ("main", "a"*40, "Ja", ""))
        self.assertIn("Nicht alle Commit-Daten verfügbar", page.summary)

    def test_credentials_not_forwarded_on_redirect(self):
        store = Mock()
        with patch("launchpad_desktop.git_discovery.urlopen", return_value=Response({"login": "test"})) as network:
            connect_github("TEST", "dummy", Event(), store)
        request = network.call_args.args[0]
        redirect = HTTPRedirectHandler().redirect_request(request, None, 302, "Found", {}, "https://example.org/")
        self.assertIsNone(redirect.get_header("Authorization"))
        store.set_password.assert_called_once_with(GITHUB_SERVICE, "test", "dummy")

    def test_wrong_identity_is_not_saved(self):
        store = Mock()
        with patch("launchpad_desktop.git_discovery.urlopen", return_value=Response({"login": "other"})):
            with self.assertRaises(GitHubAccountMismatch):
                connect_github("test", "dummy", Event(), store)
        store.set_password.assert_not_called()

    def test_missing_token_and_local_logout(self):
        store = Mock()
        store.get_password.return_value = None
        with self.assertRaises(GitHubLoginRequired):
            _github_token("test", store)
        store.get_password.return_value = "dummy"
        self.assertEqual(forget_github("TEST", Event(), store), "test")
        store.delete_password.assert_called_once_with(GITHUB_SERVICE, "test")

    def test_cancelled_before_network(self):
        cancelled = Event()
        cancelled.set()
        with patch("launchpad_desktop.git_discovery.urlopen") as network:
            with self.assertRaises(Cancelled):
                github_repositories("test", 0, cancelled)
            network.assert_not_called()

    def test_error_response_is_not_empty_success(self):
        with patch("launchpad_desktop.git_discovery.urlopen", return_value=Response({"message": "error"})):
            with self.assertRaises(ValueError):
                github_repositories("test", 0, Event())


if __name__ == "__main__":
    unittest.main()
