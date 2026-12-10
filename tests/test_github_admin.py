from threading import Event
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from launchpad_desktop.git_discovery import (
    GitHubAccountMismatch, GitHubRepositoryExists,
    update_github_description, create_github_repository,
)
from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed


def repo(description="old", private=True, name="test/example"):
    return {"id": 123, "full_name": name, "description": description, "private": private}


def missing():
    return HTTPError("https://api.github.com/repos/test/example", 404, "Not found", {}, None)


class PackagingRepairWriteTests(unittest.TestCase):
    def repair(self):
        from launchpad_desktop.package_refresh import PackagingRepair
        return PackagingRepair("team/example", "stable", "a"*40, "b"*40,
            "Source: demo\nBuild-Depends: debhelper\n",
            "Source: demo\nBuild-Depends: debhelper, vdr-dev\n",
            "reviewed diff", "repo-node")

    def test_atomic_expected_head_and_readback(self):
        from launchpad_desktop.git_discovery import commit_packaging_repair
        from base64 import b64decode
        p = self.repair()
        sha = "c"*40
        event = Event()
        meta = {"full_name": p.repository, "node_id": p.repo_id, "archived": False}
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="dummy"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=[
                 (meta, False), ({"name": "stable", "commit": {"sha": p.head}}, False),
                 ({"name": "stable", "commit": {"sha": sha}}, False)]), \
             patch("launchpad_desktop.package_refresh._control_at", side_effect=[p.before, p.after]) as contents, \
             patch("launchpad_desktop.git_discovery._write", return_value={"data": {"createCommitOnBranch": {
                 "commit": {"oid": sha}, "ref": {"name": "stable", "repository": {"id": p.repo_id}}}}}) as write:
            result = commit_packaging_repair("actor", p, event)
        self.assertEqual(result, "https://github.com/team/example/commit/" + sha)
        args = write.call_args.args
        self.assertEqual(args[:4], ("/graphql", event, "dummy", "POST"))
        body = args[4]["variables"]["input"]
        self.assertEqual(body["expectedHeadOid"], p.head)
        self.assertEqual(body["branch"], {"repositoryNameWithOwner": p.repository, "branchName": p.branch})
        additions = body["fileChanges"]["additions"]
        self.assertEqual(len(additions), 1)
        self.assertEqual(additions[0]["path"], "debian/control")
        self.assertEqual(b64decode(additions[0]["contents"]).decode(), p.after)
        self.assertEqual(contents.call_count, 2)

    def test_stale_head_is_read_only(self):
        from launchpad_desktop.git_discovery import commit_packaging_repair
        p = self.repair()
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="dummy"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=[
                 ({"full_name": p.repository, "node_id": p.repo_id, "archived": False}, False),
                 ({"name": p.branch, "commit": {"sha": "d"*40}}, False)]), \
             patch("launchpad_desktop.git_discovery._write") as write:
            with self.assertRaises(RecipeChanged):
                commit_packaging_repair("actor", p, Event())
        write.assert_not_called()

    def test_uncertain_mutation_is_not_repeated(self):
        from launchpad_desktop.git_discovery import commit_packaging_repair
        p = self.repair()
        ref = {"name": p.branch, "commit": {"sha": p.head}}
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="dummy"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=[
                 ({"full_name": p.repository, "node_id": p.repo_id, "archived": False}, False),
                 (ref, False), (ref, False)]) as reads, \
             patch("launchpad_desktop.package_refresh._control_at", return_value=p.before), \
             patch("launchpad_desktop.git_discovery._write", side_effect=WriteUnconfirmed) as write:
            with self.assertRaises(WriteUnconfirmed):
                commit_packaging_repair("actor", p, Event())
        write.assert_called_once()
        self.assertEqual(reads.call_count, 3)


class GitHubAdminTests(unittest.TestCase):
    def setUp(self):
        token = patch("launchpad_desktop.git_discovery._github_token", return_value="dummy")
        self.addCleanup(token.stop)
        token.start()
        self.cancelled = Event()

    def test_description_patch_only_changes_description(self):
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[
            ({"login": "test"}, False), (repo(), False), (repo("new"), False)
        ]) as api:
            result = update_github_description("test", "test/example", "old", "new", self.cancelled)
        self.assertEqual(result, ("test/example", "new"))
        api.assert_called_with("/repos/test/example", self.cancelled, token="dummy",
                               method="PATCH", body={"description": "new"})

    def test_shared_repository_uses_authenticated_actor_not_resource_owner(self):
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[
            ({"login": "test"}, False), (repo(name="team/example"), False),
            (repo("new", name="team/example"), False)
        ]) as api:
            result = update_github_description("test", "team/example", "old", "new", self.cancelled)
        self.assertEqual(result, ("team/example", "new"))
        api.assert_called_with("/repos/team/example", self.cancelled, token="dummy",
                               method="PATCH", body={"description": "new"})

    def test_stale_description_never_written(self):
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[
            ({"login": "test"}, False), (repo("changed"), False)
        ]) as api:
            with self.assertRaises(RecipeChanged):
                update_github_description("test", "test/example", "old", "new", self.cancelled)
        self.assertEqual(api.call_count, 2)

    def test_wrong_identity_never_written(self):
        with patch("launchpad_desktop.git_discovery._github_get", return_value=({"login": "other"}, False)) as api:
            with self.assertRaises(GitHubAccountMismatch):
                create_github_repository("test", "example", "new", True, False, self.cancelled)
        api.assert_called_once()

    def test_create_private_and_initialize(self):
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[
            ({"login": "test"}, False), missing(), (repo("new"), False)
        ]) as api:
            result = create_github_repository("test", "example", "new", True, True, self.cancelled)
        self.assertEqual(result, ("test/example", True))
        api.assert_called_with("/user/repos", self.cancelled, token="dummy", method="POST",
                               body={"name": "example", "description": "new", "private": True, "auto_init": True})

    def test_existing_repository_never_recreated(self):
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[
            ({"login": "test"}, False), (repo(), False)
        ]) as api:
            with self.assertRaises(GitHubRepositoryExists):
                create_github_repository("test", "example", "new", True, False, self.cancelled)
        self.assertEqual(api.call_count, 2)

    def test_timeout_not_retried(self):
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[
            ({"login": "test"}, False), missing(), TimeoutError()
        ]) as api:
            with self.assertRaises(WriteUnconfirmed):
                create_github_repository("test", "example", "new", True, False, self.cancelled)
        self.assertEqual(api.call_count, 3)

    def test_mismatched_response_not_success(self):
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[
            ({"login": "test"}, False), missing(), (repo("new", private=False), False)
        ]):
            with self.assertRaises(WriteUnconfirmed):
                create_github_repository("test", "example", "new", True, False, self.cancelled)

    def test_permission_error_preserved(self):
        forbidden = HTTPError("https://api.github.com/user/repos", 403, "Forbidden", {}, None)
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[
            ({"login": "test"}, False), missing(), forbidden
        ]):
            with self.assertRaises(HTTPError) as raised:
                create_github_repository("test", "example", "new", True, False, self.cancelled)
        self.assertEqual(raised.exception.code, 403)


if __name__ == "__main__":
    unittest.main()


class GitHubArchiveTests(unittest.TestCase):
    def test_archive_and_unarchive_use_only_archived_field(self):
        from launchpad_desktop.git_discovery import change_github_archived
        for previous in (False, True):
            current = {**repo(name="team/example"), "archived": previous}
            after = {**current, "archived": not previous}
            with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy"), patch(
                    "launchpad_desktop.git_discovery._github_get", side_effect=[({"login": "test"}, False),
                    (current, False), (after, False)]) as api:
                self.assertEqual(change_github_archived("test", "team/example", previous, not previous, Event()),
                                 ("team/example", not previous))
            self.assertEqual(api.call_args.kwargs["body"], {"archived": not previous})
            self.assertEqual(api.call_args.kwargs["method"], "PATCH")

    def test_stale_state_and_uncertain_response_are_not_retried(self):
        from launchpad_desktop.git_discovery import change_github_archived
        current = {**repo(), "archived": True}
        with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy"), patch(
                "launchpad_desktop.git_discovery._github_get", side_effect=[({"login": "test"}, False),
                (current, False)]) as api:
            with self.assertRaises(RecipeChanged):
                change_github_archived("test", "test/example", False, True, Event())
            self.assertEqual(api.call_count, 2)
        with patch("launchpad_desktop.git_discovery._github_token", return_value="dummy"), patch(
                "launchpad_desktop.git_discovery._github_get", side_effect=[({"login": "test"}, False),
                (current, False), TimeoutError()]) as api:
            with self.assertRaises(WriteUnconfirmed):
                change_github_archived("test", "test/example", True, False, Event())
            self.assertEqual(api.call_count, 3)
