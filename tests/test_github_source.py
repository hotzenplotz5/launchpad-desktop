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
