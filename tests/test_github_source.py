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
                self.assertEqual(refs.rows, (("other", other, ""),) if kind == "branches" else (("other", other),))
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


    def test_inline_anchors_and_exact_comment_readback(self):
        from launchpad_desktop.git_discovery import pull_diff_lines, write_github_pull
        from launchpad_desktop.launchpad import RecipeChanged
        patch_text = "@@ -10,2 +20,2 @@\n context\n-old\n+new\n"
        self.assertEqual(pull_diff_lines(patch_text),
                         (("RIGHT", 20, " context"), ("LEFT", 11, "-old"), ("RIGHT", 21, "+new")))
        self.assertEqual(pull_diff_lines("@@ -0,0 +1 @@\n+new"), (("RIGHT", 1, "+new"),))
        self.assertEqual(pull_diff_lines("@@ -1,2 +1,2 @@\n same"), ())
        self.assertEqual(pull_diff_lines("@@ -1 +0,0 @@\n-old"), (("LEFT", 1, "-old"),))
        base = "/repos/owner/demo"
        head, base_sha = "b"*40, "c"*40
        identity = "7@" + head + ":" + base_sha
        pr = {"number": 7, "base": {"repo": {"full_name": "owner/demo"}, "sha": base_sha},
              "head": {"sha": head}}
        record = {"id": 8, "body": "Hello", "path": "file.txt", "side": "LEFT",
                  "original_line": 11, "original_commit_id": head, "user": {"login": "owner"},
                  "pull_request_url": "https://api.github.com" + base + "/pulls/7"}
        def get(path, cancelled, params=None, token=None):
            return {base + "/pulls/7": pr, base + "/pulls/comments/8": record,
                    base + "/pulls/7/files": [{"filename": "file.txt", "patch": patch_text}],
                    base + "/pulls/7/comments": [record]}[path], False
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="test"), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="test"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=get), \
             patch("launchpad_desktop.git_discovery._write", return_value={"id": 8}) as write:
            event = Event()
            def invoke(text):
                return write_github_pull("owner/demo", head, identity, "owner", "inline",
                                        ("file.txt", 0, "LEFT", 11, text, "Hello"), event)
            with self.assertRaises(RecipeChanged):
                invoke("-different")
            write.assert_not_called()
            result = invoke("-old")
            self.assertEqual(result.kind, "pull_inline")
            self.assertEqual(result.rows[0][3], "Hello")
            write.assert_called_once_with(base + "/pulls/7/comments", event, "test", "POST",
                {"body": "Hello", "commit_id": head, "path": "file.txt", "line": 11, "side": "LEFT"})

    def test_outgoing_pull_uses_verified_upstream_and_retains_workspace(self):
        from launchpad_desktop.git_discovery import write_github_pull
        from launchpad_desktop.launchpad import RecipeChanged
        source, target = "owner/demo", "upstream/demo"
        head, base_sha = "b"*40, "c"*40
        upstream = {"full_name": target, "id": 2}
        fork = {"full_name": source, "fork": True, "parent": upstream}
        pr = {"number": 7, "title": "Fix", "draft": False,
              "base": {"repo": {"full_name": target}, "ref": "main", "sha": base_sha},
              "head": {"repo": {"full_name": source}, "ref": "fix", "sha": head}}
        def get(path, cancelled, params=None, token=None):
            return {"/repos/owner/demo": fork, "/repos/upstream/demo": upstream,
                    "/repos/owner/demo/branches/fix": {"name": "fix", "commit": {"sha": head}},
                    "/repos/upstream/demo/branches/main": {"name": "main", "commit": {"sha": base_sha}},
                    "/repos/upstream/demo/pulls/7": pr}[path], False
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="test"), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="test"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=get), \
             patch("launchpad_desktop.git_discovery._write", return_value={"number": 7}) as write:
            event = Event()
            def invoke(destination):
                return write_github_pull(source, head, "", "owner", "create_upstream",
                                        ("parent", destination, "fix", "main", "Fix", "", False), event)
            with self.assertRaises(RecipeChanged):
                invoke("unrelated/demo")
            write.assert_not_called()
            result = invoke(target)
            self.assertEqual((result.repository, result.kind, result.rows),
                             (source, "upstream_created", ((target, "7"),)))
            write.assert_called_once_with("/repos/upstream/demo/pulls", event, "test", "POST",
                {"title": "Fix", "body": "", "head": "owner:fix", "base": "main", "draft": False})


    def test_check_runs_and_annotations_keep_commit_identity(self):
        from launchpad_desktop.git_discovery import github_source_page
        from launchpad_desktop.launchpad import RecipeChanged
        head = "a" * 40
        check = {"id": 7, "head_sha": head, "name": "CI", "status": "completed",
                 "conclusion": "failure", "output": {"annotations_count": 1, "summary": "Build failed"}}
        annotation = {"annotation_level": "failure", "path": "src/main.py",
                      "start_line": 12, "end_line": 13, "message": "Test failed"}
        event = Event()
        with patch("launchpad_desktop.git_discovery._github_get", return_value=({"check_runs": [check]}, True)) as get:
            page = github_source_page("owner/demo", head, "checks", "", 50, None, event)
            self.assertEqual(page.rows[0][3:5], ("failure", "1"))
            self.assertEqual(page.rows[0][7], "Build failed")
            self.assertTrue(page.has_next)
            self.assertEqual(get.call_args.args[2]["filter"], "all")
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[(check, False), ([annotation], False)]) as get:
            page = github_source_page("owner/demo", head, "annotations", "7", 0, None, event)
            self.assertEqual(page.rows[0][:4], ("failure", "src/main.py", "12", "13"))
            self.assertEqual(page.rows[0][5], "Test failed")
            self.assertEqual(get.call_args.args[0], "/repos/owner/demo/check-runs/7/annotations")
        with patch("launchpad_desktop.git_discovery._github_get", return_value=(dict(check, head_sha="b"*40), False)) as get:
            with self.assertRaises(RecipeChanged):
                github_source_page("owner/demo", head, "annotations", "7", 0, None, event)
            get.assert_called_once()


    def test_issue_pages_exclude_pull_requests_and_keep_pagination(self):
        base = "https://api.github.com/repos/owner/demo"
        issue = {"number": 7, "repository_url": base, "title": "Build error", "state": "open",
                 "labels": [{"name": "bug"}], "assignees": [{"login": "dev"}],
                 "milestone": {"title": "1.0"}, "body": "Details"}
        pr = dict(issue, number=8, pull_request={})
        with patch("launchpad_desktop.git_discovery._github_get", return_value=([pr, issue], True)) as get:
            page = github_source_page("owner/demo", "", "issues", "open", 50, None, Event())
            self.assertEqual(page.rows[0][4:7], ("bug", "dev", "1.0"))
            self.assertEqual(len(page.rows), 1)
            self.assertTrue(page.has_next)
            self.assertEqual(get.call_args.args[2]["page"], 2)
        with patch("launchpad_desktop.git_discovery._github_get", return_value=([pr], True)):
            page = github_source_page("owner/demo", "", "issues", "all", 0, None, Event())
            self.assertEqual(page.rows, ())
            self.assertTrue(page.has_next)
        comment = {"id": 9, "issue_url": base + "/issues/7", "body": "Fix"}
        with patch("launchpad_desktop.git_discovery._github_get", side_effect=[(issue, False), ([comment], False)]):
            page = github_source_page("owner/demo", "", "issue_comments", "7", 0, None, Event())
            self.assertEqual(page.rows[0][3], "Fix")
        from launchpad_desktop.launchpad import RecipeChanged
        with patch("launchpad_desktop.git_discovery._github_get", return_value=(pr, False)):
            with self.assertRaises(RecipeChanged):
                github_source_page("owner/demo", "", "issue_detail", "8", 0, None, Event())



    def test_issue_mutations_confirm_readback_and_reject_stale_data(self):
        from launchpad_desktop.git_discovery import write_github_issue
        from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed
        base = "/repos/owner/demo"
        url = "https://api.github.com" + base
        item = {"number": 7, "repository_url": url, "title": "Old", "body": "Details",
                "state": "open", "user": {"login": "owner"}}
        comment = {"id": 9, "issue_url": url + "/issues/7", "body": "Fix",
                   "user": {"login": "owner"}}
        def get(path, cancelled, params=None, token=None):
            return {base: {"full_name": "owner/demo"}, base + "/issues/7": item,
                    base + "/issues/comments/9": comment}[path], False
        def mutate(path, cancelled, token, method, body):
            if path.endswith("/comments"):
                return {"id": 9}
            item.update(body)
            return {"number": 7}
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="token"), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="token"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=get), \
             patch("launchpad_desktop.git_discovery._write", side_effect=mutate) as write:
            event = Event()
            def invoke(action, values, number="7"):
                return write_github_issue("owner/demo", "", number, "owner", action, values, event)
            with self.assertRaises(RecipeChanged):
                invoke("edit", ("Stale", "Details", "New", "New body"))
            write.assert_not_called()
            self.assertEqual(invoke("edit", ("Old", "Details", "New", "New body")).text, "New body")
            write.assert_called_once_with(base + "/issues/7", event, "token", "PATCH",
                                          {"title": "New", "body": "New body"})
            write.reset_mock()
            self.assertEqual(invoke("state", ("open", "closed")).rows[0][2], "closed")
            self.assertEqual(invoke("state", ("closed", "open")).rows[0][2], "open")
            self.assertEqual(invoke("comment", ("Fix",)).path, "7")
            write.assert_called_with(base + "/issues/7/comments", event, "token", "POST", {"body": "Fix"})
            comment["body"] = "Different"
            with self.assertRaises(WriteUnconfirmed):
                invoke("comment", ("Fix",))
            write.reset_mock()
            self.assertEqual(invoke("create", ("Created", ""), "").rows[0][1], "Created")
            write.assert_called_once_with(base + "/issues", event, "token", "POST", {"title": "Created", "body": ""})
            write.reset_mock()
            item["pull_request"] = {}
            with self.assertRaises(RecipeChanged):
                invoke("state", ("open", "closed"))
            write.assert_not_called()


    def test_issue_metadata_catalog_selection_and_confirmed_write(self):
        from launchpad_desktop.git_discovery import write_github_issue
        from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed
        base = "/repos/owner/demo"
        issue = {"number": 7, "repository_url": "https://api.github.com" + base,
                 "title": "Issue", "labels": [], "assignees": [], "milestone": None}
        label = {"id": 11, "name": "a/b, c"}
        assignee = {"id": 12, "login": "dev"}
        milestone = {"id": 13, "number": 2, "title": "Release", "state": "open"}
        endpoint = base + "/issues/7"
        event = Event()
        def get(path, cancelled, params=None, token=None):
            return {endpoint: (issue, False), base + "/labels": ([label], True),
                    base + "/assignees": ([assignee], False),
                    base + "/milestones": ([milestone], False)}[path]
        def mutate(path, cancelled, token, method, body):
            if path == endpoint + "/labels":
                issue["labels"] = [label]
            elif path == endpoint + "/labels/a%2Fb%2C%20c":
                issue["labels"] = []
            elif path == endpoint + "/assignees" and method == "POST":
                issue["assignees"] = [assignee]
            elif path == endpoint + "/assignees" and method == "DELETE":
                issue["assignees"] = []
            elif path == endpoint:
                issue["milestone"] = milestone if body["milestone"] == 2 else None
            return {}
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="token"), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="token"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=get), \
             patch("launchpad_desktop.git_discovery._write", side_effect=mutate) as write:
            def page(kind):
                return github_source_page("owner/demo", "", kind, "7", 0, "owner", event)
            def apply(kind, row):
                return write_github_issue("owner/demo", "", "7", "owner", "metadata", (kind, 0, row), event)
            labels = page("issue_labels")
            self.assertTrue(labels.has_next)
            apply("issue_labels", labels.rows[0])
            write.assert_called_with(endpoint + "/labels", event, "token", "POST", {"labels": ["a/b, c"]})
            write.reset_mock()
            with self.assertRaises(RecipeChanged):
                apply("issue_labels", labels.rows[0])
            write.assert_not_called()
            apply("issue_labels", page("issue_labels").rows[0])
            write.assert_called_with(endpoint + "/labels/a%2Fb%2C%20c", event, "token", "DELETE", None)
            apply("issue_assignees", page("issue_assignees").rows[0])
            self.assertEqual(issue["assignees"], [assignee])
            apply("issue_assignees", page("issue_assignees").rows[0])
            self.assertEqual(issue["assignees"], [])
            apply("issue_milestones", page("issue_milestones").rows[1])
            self.assertEqual(issue["milestone"], milestone)
            apply("issue_milestones", page("issue_milestones").rows[0])
            self.assertIsNone(issue["milestone"])
            write.side_effect = lambda *args: {}
            with self.assertRaises(WriteUnconfirmed):
                apply("issue_labels", page("issue_labels").rows[0])


    def test_repository_catalog_writes_confirm_identity_and_reject_stale_edits(self):
        from launchpad_desktop.git_discovery import write_github_issue
        from launchpad_desktop.launchpad import RecipeChanged
        base = "/repos/owner/demo"
        event = Event()
        item = {"id": 11, "name": "bug", "description": "Old", "color": "aabbcc"}
        def get(path, cancelled, params=None, token=None):
            if path == base:
                return {"full_name": "owner/demo"}, False
            if path == base + "/labels":
                return [item], False
            if path == base + "/labels/" + item["name"]:
                return item, False
            raise AssertionError(path)
        def mutate(path, cancelled, token, method, body):
            item.update(name=body.get("new_name", body.get("name")), description=body["description"], color=body["color"])
            return dict(item)
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="token"), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="token"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=get), \
             patch("launchpad_desktop.git_discovery._write", side_effect=mutate) as write:
            def invoke(previous, fields):
                return write_github_issue("owner/demo", "", "", "owner", "catalog",
                                          ("repo_labels", 0, previous, fields), event)
            old = github_source_page("owner/demo", "", "repo_labels", "", 0, "owner", event).rows[0]
            fields = {"name": "fixed", "description": "New", "color": "#123456"}
            result = invoke(old, fields)
            self.assertEqual(result.rows[0][:3], ("fixed", "New", "123456"))
            write.assert_called_once_with(base + "/labels/bug", event, "token", "PATCH",
                                          {"new_name": "fixed", "description": "New", "color": "123456"})
            write.reset_mock()
            item["description"] = "Changed"
            with self.assertRaises(RecipeChanged):
                invoke(result.rows[0], fields)
            write.assert_not_called()
            self.assertEqual(invoke((), fields).rows[0][0], "fixed")
            write.assert_called_once_with(base + "/labels", event, "token", "POST",
                                          {"name": "fixed", "description": "New", "color": "123456"})


    def test_fork_watch_exact_repository_and_upstream_reactions(self):
        from launchpad_desktop.git_discovery import fork_pull_watch
        from launchpad_desktop.cache import Cache
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from threading import Event
        from unittest.mock import patch
        fork = {"id": 2, "full_name": "me/fork"}
        upstream = {"id": 1, "full_name": "up/repo"}
        pull = {"number": 7, "head": {"repo": fork}, "base": {"repo": upstream},
                "state": "open", "user": {"login": "me"}, "title": "fix"}
        other = dict(pull, number=8, head={"repo": {"id": 3, "full_name": "me/other"}})
        events = []
        def read(path, cancel, params=None, token=None):
            if path == "/repos/me/fork":
                return dict(fork, fork=True, parent=upstream, source=upstream), False
            if path == "/repos/me/fork/pulls":
                return [], False
            if path == "/repos/up/repo/pulls":
                return [pull, other], False
            if path.endswith("/reviews"):
                return events, False
            return [], False
        with TemporaryDirectory() as tmp, patch("launchpad_desktop.git_discovery._github_get", side_effect=read), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="token"):
            cache = Cache(Path(tmp) / "watch.sqlite")
            first = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertEqual(first.open_count, 1)
            self.assertEqual(first.changes, ())
            pull["updated_at"] = "new own push"
            events.append({"id": 1, "user": {"login": "me"}, "state": "COMMENTED", "author_association": "MEMBER"})
            self.assertEqual(fork_pull_watch("me/fork", "me", Event(), cache).changes, ())
            events.append({"id": 2, "user": {"login": "maintainer"}, "state": "CHANGES_REQUESTED", "author_association": "OWNER"})
            observed = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertEqual(observed.rows[0][4], "CHANGES_REQUESTED")
            self.assertEqual(len(observed.changes), 1)
            self.assertEqual(fork_pull_watch("me/fork", "me", Event(), cache).changes, ())
            pull.update(state="closed", merged_at="2026-12-16")
            merged = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertEqual(merged.rows[0][3], "merged")
            self.assertEqual(len(merged.changes), 1)


    def test_fork_watch_retains_unread_and_checks_missing_open_pr(self):
        from launchpad_desktop.git_discovery import fork_pull_watch
        from launchpad_desktop.cache import Cache
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from threading import Event
        from unittest.mock import patch
        fork = {"id": 2, "full_name": "me/fork"}
        upstream = {"id": 1, "full_name": "up/repo"}
        pull = {"number": 7, "head": {"repo": fork}, "base": {"repo": upstream},
                "state": "open", "user": {"login": "me"}, "title": "fix"}
        visible = [pull]
        events = []
        calls = []
        def read(path, cancel, params=None, token=None):
            calls.append(path)
            if path == "/repos/me/fork":
                return dict(fork, fork=True, parent=upstream, source=upstream), False
            if path == "/repos/up/repo/pulls":
                return list(visible), True
            if path == "/repos/up/repo/pulls/7":
                return pull, False
            if path.endswith("/reviews"):
                return events, False
            return [], False
        with TemporaryDirectory() as tmp, patch("launchpad_desktop.git_discovery._github_get", side_effect=read), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="token"):
            path = Path(tmp) / "watch.sqlite"
            cache = Cache(path)
            self.assertEqual(fork_pull_watch("me/fork", "me", Event(), cache).unread, ())
            visible.clear()
            events.append({"id": 2, "user": {"login": "maintainer"}, "state": "APPROVED", "author_association": "OWNER"})
            observed = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertIn("/repos/up/repo/pulls/7", calls)
            self.assertEqual(len(observed.unread), 1)
            cache = Cache(path)
            retained = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertEqual(retained.unread, observed.unread)
            self.assertEqual(retained.changes, ())
            pull.update(state="closed", merged_at="2026-12-16")
            final = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertEqual(len(final.unread), 2)
            cache.acknowledge_fork_pulls("me", "me/fork", observed.unread)
            again = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertEqual(len(again.unread), 1)
            self.assertIn("merged", again.unread[0][2])
            self.assertEqual(cache.fork_pull_evidence("other", "me/fork"), {})
            cache.acknowledge_fork_pulls("me", "me/fork", again.unread)
            self.assertEqual(fork_pull_watch("me/fork", "me", Event(), cache).unread, ())


    def test_fork_reaction_pages_resume_after_restart_without_extra_requests(self):
        from launchpad_desktop.git_discovery import fork_pull_watch
        from launchpad_desktop.cache import Cache
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from threading import Event
        from unittest.mock import patch
        fork = {"id": 2, "full_name": "me/fork"}
        upstream = {"id": 1, "full_name": "up/repo"}
        pull = {"number": 7, "head": {"repo": fork}, "base": {"repo": upstream},
                "state": "open", "user": {"login": "me"}, "title": "fix"}
        calls = []
        def read(path, cancel, params=None, token=None):
            if path == "/repos/me/fork":
                return dict(fork, fork=True, parent=upstream, source=upstream), False
            if path == "/repos/me/fork/pulls":
                return [], False
            if path == "/repos/up/repo/pulls":
                return [pull], False
            calls.append((path, params["page"]))
            page = params["page"]
            if path.endswith("/reviews"):
                return [{"id": page, "user": {"login": "maintainer"}, "author_association": "OWNER",
                         "state": "APPROVED" if page == 1 else "CHANGES_REQUESTED"}], page == 1
            if path.endswith("/issues/7/comments"):
                return ([{"id": 9, "user": {"login": "maintainer"}, "author_association": "OWNER"}]
                        if page == 2 else []), page == 1
            return [], False
        with TemporaryDirectory() as tmp, patch("launchpad_desktop.git_discovery._github_get", side_effect=read), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="token"):
            path = Path(tmp) / "watch.sqlite"
            cache = Cache(path)
            first = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertTrue(first.partial)
            self.assertEqual(first.rows[0][4], "COMMENT")  # no complete review scan yet
            self.assertEqual(len(calls), 3)
            saved = cache.fork_pull_evidence("me", "me/fork")["up/repo#7"]
            self.assertEqual(saved["reaction_pages"], {"review": 2, "comment": 2, "inline": 1})
            self.assertNotIn("maintainer", str(saved))
            cache = Cache(path)
            observed = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertEqual(len(calls), 6)
            self.assertEqual([p for _, p in calls[3:]], [2, 2, 1])
            self.assertEqual(observed.rows[0][4], "CHANGES_REQUESTED")
            self.assertEqual(len(observed.changes), 1)
            saved = cache.fork_pull_evidence("me", "me/fork")["up/repo#7"]
            self.assertIn("comment:9:", saved["reactions"])
            self.assertEqual(saved["review_votes"], {})
            self.assertEqual(saved["reaction_pages"], {"review": 1, "comment": 1, "inline": 1})
            self.assertEqual(fork_pull_watch("me/fork", "me", Event(), cache).changes, ())
            self.assertEqual(fork_pull_watch("me/fork", "me", Event(), cache).changes, ())

    def test_fork_discovery_cursor_reaches_older_unknown_pr(self):
        from launchpad_desktop.git_discovery import fork_pull_watch
        from launchpad_desktop.cache import Cache
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from threading import Event
        from unittest.mock import patch
        fork = {"id": 2, "full_name": "me/fork"}
        upstream = {"id": 1, "full_name": "up/repo"}
        pull = {"number": 7, "head": {"repo": fork}, "base": {"repo": upstream},
                "state": "open", "user": {"login": "me"}, "title": "older"}
        def read(path, cancel, params=None, token=None):
            if path == "/repos/me/fork":
                return dict(fork, fork=True, parent=upstream, source=upstream), False
            if path == "/repos/up/repo/pulls":
                if params["sort"] == "created":
                    return ([], True) if params["page"] == 1 else ([pull], False)
                return [], True
            return [], False
        with TemporaryDirectory() as tmp, patch("launchpad_desktop.git_discovery._github_get", side_effect=read), \
             patch("launchpad_desktop.git_discovery._github_token", return_value="token"):
            path = Path(tmp) / "watch.sqlite"
            cache = Cache(path)
            self.assertEqual(fork_pull_watch("me/fork", "me", Event(), cache).open_count, 0)
            self.assertEqual(cache.fork_pull_scan("me", "me/fork")["up/repo"]["next"], 2)
            cache = Cache(path)
            observed = fork_pull_watch("me/fork", "me", Event(), cache)
            self.assertEqual(observed.open_count, 1)
            self.assertEqual(cache.fork_pull_scan("me", "me/fork")["up/repo"]["next"], 1)
