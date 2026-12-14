from base64 import b64encode
from hashlib import sha1
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from launchpad_desktop.git_discovery import github_source_page


class GitHubSourceTests(TestCase):
    def test_pinned_tree_blob_and_history(self):
        head, root = "a"*40, "b"*40
        raw = b"hello\r\n"
        blob = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        base = "/repos/owner/demo"
        fixtures = {
            base + "/git/commits/" + head: {"sha": head, "tree": {"sha": root}},
            base + "/git/trees/" + root: {"sha": root, "truncated": False, "tree": [
                {"path": "README.md", "type": "blob", "mode": "100644", "size": len(raw), "sha": blob}]},
            base + "/git/blobs/" + blob: {"sha": blob, "encoding": "base64", "size": len(raw),
                                           "content": b64encode(raw).decode()},
            base + "/commits": [{"sha": head, "commit": {"message": "change", "author": {"name": "Example"}}}],
        }
        def get(path, cancelled, params=None, token=None):
            if path == base + "/commits":
                self.assertEqual(params["sha"], head)
            return fixtures[path], path == base + "/commits"
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=get):
            tree = github_source_page("owner/demo", head, "tree", "", 0, "", Event())
            self.assertEqual(tree.rows[0][0], "README.md")
            page = github_source_page("owner/demo", head, "blob", "README.md", 0, "", Event())
            self.assertEqual(page.text, raw.decode())
            history = github_source_page("owner/demo", head, "history", "", 0, "", Event())
            self.assertTrue(history.has_next)
            self.assertEqual(history.rows[0][0], head)
            fixtures[base + "/git/blobs/" + blob]["content"] = b64encode(b"wrong!!").decode()
            with self.assertRaises(ValueError):
                github_source_page("owner/demo", head, "blob", "README.md", 0, "", Event())

    def test_paginated_refs_and_directional_compare(self):
        head, other = "a"*40, "b"*40
        base = "/repos/owner/demo"
        def get(path, cancelled, params=None, token=None):
            if path in (base + "/branches", base + "/tags"):
                self.assertEqual(params["page"], 1)
                return [{"name": "other", "commit": {"sha": other}}], True
            self.assertEqual(path, base + "/compare/" + head + "..." + other)
            return {"base_commit": {"sha": head}, "status": "diverged",
                    "ahead_by": 3, "behind_by": 2,
                    "files": [{"filename": "README", "status": "modified", "patch": "+new"}]}, False
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=get):
            for kind in ("branches", "tags"):
                refs = github_source_page("owner/demo", head, kind, "", 0, "", Event())
                self.assertEqual(refs.rows, (("other", other),))
                self.assertTrue(refs.has_next)
            comparison = github_source_page("owner/demo", head, "compare", other, 0, "", Event())
            self.assertEqual(comparison.rows, (("README", "modified", "+new"),))
            self.assertIn("ahead: 3", comparison.text)
            self.assertIn("behind: 2", comparison.text)

    def test_upstream_uses_verified_fork_metadata_and_pinned_shas(self):
        head, upstream_head = "a"*40, "c"*40
        base = "/repos/owner/demo"
        parent = {"full_name": "upstream/demo", "default_branch": "master", "id": 2}
        source = {"full_name": "original/demo", "default_branch": "main", "id": 3}
        metadata = {"full_name": "owner/demo", "id": 1, "fork": True,
                    "parent": parent, "source": source}
        calls = []
        def get(path, cancelled, params=None, token=None):
            calls.append(path)
            if path == base:
                return metadata, False
            if path == "/repos/upstream/demo":
                return parent, False
            if path == "/repos/upstream/demo/branches/master":
                return {"name": "master", "commit": {"sha": upstream_head}}, False
            self.assertEqual(path, base + "/compare/" + head + "..." + upstream_head)
            return {"base_commit": {"sha": head}, "status": "diverged",
                    "ahead_by": 4, "behind_by": 2,
                    "files": [{"filename": "src/main.c", "status": "modified", "patch": "+new"}]}, False
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=get):
            refs = github_source_page("owner/demo", head, "upstreams", "", 0, "", Event())
            self.assertEqual(refs.rows, (("parent", "upstream/demo", "master"),
                                         ("source", "original/demo", "main")))
            self.assertEqual(calls, [base])
            result = github_source_page("owner/demo", head, "upstream_compare", "parent", 0, "", Event())
            self.assertIn("Upstream-only commits: 4", result.text)
            self.assertIn("snapshot-only commits: 2", result.text)
            self.assertEqual(result.path, upstream_head)
            self.assertEqual(result.rows[0][0], "src/main.c")
            from launchpad_desktop.launchpad import RecipeChanged
            with self.assertRaises(RecipeChanged):
                github_source_page("owner/demo", head, "upstream_compare", "unrelated/repo", 0, "", Event())
            metadata["fork"] = False
            result = github_source_page("owner/demo", head, "upstreams", "", 0, "", Event())
            self.assertFalse(result.rows)

    def test_pull_request_reads_are_paged_and_bound_to_head_and_base(self):
        from launchpad_desktop.launchpad import RecipeChanged
        base = "/repos/owner/demo"
        head, pr_head, pr_base = "a"*40, "b"*40, "c"*40
        pr = {"number": 7, "title": "Fix build", "state": "open", "draft": False,
              "merged": False, "mergeable": None,
              "base": {"repo": {"full_name": "owner/demo"}, "sha": pr_base, "ref": "main"},
              "head": {"repo": {"full_name": "other/demo"}, "sha": pr_head, "ref": "fix"}}
        def get(path, cancelled, params=None, token=None):
            if path == base + "/pulls":
                self.assertEqual(params["state"], "closed")
                return [pr], True
            if path == base + "/pulls/7":
                return pr, False
            if path == base + "/pulls/7/files":
                return [{"filename": "debian/rules", "status": "modified", "patch": "+fix"}], True
            if path == base + "/pulls/7/reviews":
                return [{"user": {"login": "reviewer"}, "state": "APPROVED",
                         "body": "Looks good", "commit_id": pr_head}], False
            if path == base + "/issues/7/comments":
                return [{"user": {"login": "author"}, "body": "Comment"}], False
            if path == base + "/pulls/7/comments":
                return [{"path": "debian/rules", "body": "Inline", "commit_id": pr_head}], False
            raise AssertionError(path)
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=get):
            listing = github_source_page("owner/demo", head, "pulls", "closed", 0, "", Event())
            self.assertTrue(listing.has_next)
            self.assertEqual(listing.rows[0][0], "7")
            detail = github_source_page("owner/demo", head, "pull_detail", "7", 0, "", Event())
            self.assertIn("Mergeable: unknown", detail.text)
            self.assertEqual(detail.path, "7@" + pr_head + ":" + pr_base)
            files = github_source_page("owner/demo", head, "pull_files", detail.path, 0, "", Event())
            self.assertEqual(files.rows, (("debian/rules", "modified", "+fix"),))
            self.assertTrue(files.has_next)
            for kind, body in (("pull_reviews", "Looks good"), ("pull_comments", "Comment"), ("pull_inline", "Inline")):
                result = github_source_page("owner/demo", head, kind, detail.path, 0, "", Event())
                self.assertEqual(result.rows[0][3], body)
            pr["head"]["sha"] = "d"*40
            with self.assertRaises(RecipeChanged):
                github_source_page("owner/demo", head, "pull_files", detail.path, 0, "", Event())


    def test_pull_writes_use_one_authenticated_request_and_confirm_readback(self):
        from launchpad_desktop.git_discovery import write_github_pull
        from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed
        base = "/repos/owner/demo"
        head, base_sha = "b"*40, "c"*40
        identity = "7@" + head + ":" + base_sha
        pr = {"number": 7, "title": "Fix", "draft": True, "merged": False,
              "base": {"repo": {"full_name": "owner/demo"}, "ref": "main", "sha": base_sha},
              "head": {"repo": {"full_name": "owner/demo"}, "ref": "fix", "sha": head}}
        comment = {"id": 8, "body": "Hello", "user": {"login": "owner"},
                   "issue_url": "https://api.github.com" + base + "/issues/7"}
        review = {"id": 9, "body": "", "state": "APPROVED", "commit_id": head, "user": {"login": "owner"}}
        def get(path, cancelled, params=None, token=None):
            self.assertEqual(token, "test")
            if path == base:
                return {"full_name": "owner/demo"}, False
            if path.startswith(base + "/branches/"):
                ref = path.rsplit("/", 1)[1]
                return {"name": ref, "commit": {"sha": head if ref == "fix" else base_sha}}, False
            return {base + "/pulls/7": pr, base + "/issues/comments/8": comment,
                    base + "/pulls/7/reviews/9": review}[path], False
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="test"), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="test"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=get), \
             patch("launchpad_desktop.git_discovery._write") as write:
            event = Event()
            def invoke(action, values):
                return write_github_pull("owner/demo", head, identity, "owner", action, values, event)
            write.return_value = {"number": 7}
            self.assertEqual(invoke("create", ("owner/demo", "fix", "main", "Fix", "", True)).path, identity)
            write.assert_called_once_with(base + "/pulls", event, "test", "POST",
                {"title": "Fix", "body": "", "head": "fix", "base": "main", "draft": True})
            write.reset_mock()
            write.return_value = comment
            self.assertEqual(invoke("comment", ("Hello",)).path, identity)
            write.assert_called_once_with(base + "/issues/7/comments", event, "test", "POST", {"body": "Hello"})
            write.reset_mock()
            write.return_value = review
            invoke("review", ("APPROVE", ""))
            write.assert_called_once_with(base + "/pulls/7/reviews", event, "test", "POST",
                {"event": "APPROVE", "body": "", "commit_id": head})
            write.reset_mock()
            pr.update(merged=True, merge_commit_sha="d"*40)
            write.return_value = {"merged": True, "sha": "d"*40}
            invoke("merge", ("squash",))
            write.assert_called_once_with(base + "/pulls/7/merge", event, "test", "PUT",
                {"sha": head, "merge_method": "squash"})
            write.reset_mock()
            pr["head"]["sha"] = "e"*40
            with self.assertRaises(RecipeChanged):
                invoke("merge", ("merge",))
            write.assert_not_called()
            pr["head"]["sha"] = head
            write.return_value = {"id": 8}
            comment["body"] = "Different"
            with self.assertRaises(WriteUnconfirmed):
                invoke("comment", ("Hello",))
            write.assert_called_once()
