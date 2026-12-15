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


    def test_mobile_checks_annotations_and_artifacts_reuse_core(self):
        from launchpad_desktop.git_discovery import GitHubSourcePage
        head = "a"*40
        request = Request("github", "owner/repo", "runs", ids=(7,), github_account="owner")
        row = DetailRow(("Run", "main", head), action_id=8, action_attempt=2)
        children = child_requests(request, row)
        self.assertEqual(children["artifacts"].ids, (7, 8))
        from dataclasses import replace
        artifacts = replace(children["artifacts"], github_account="owner")
        with patch("remote_views.actions_page") as adapter:
            read_page(artifacts, Event())
            self.assertEqual(adapter.call_args.args[:3], ("artifacts", ("owner", "owner/repo", 7, 8, head), 0))
        checks = replace(children["checks"], github_account="owner")
        fixture = GitHubSourcePage("owner/repo", head, "checks", "",
                   (("9", "CI", "completed", "failure", "1", "", "", "Failed", ""),))
        with patch("launchpad_desktop.git_discovery.github_source_page", return_value=fixture) as adapter:
            page = read_page(checks, Event())
            self.assertEqual(adapter.call_args.args[:6], ("owner/repo", head, "checks", "", 0, "owner"))
        self.assertEqual(page.rows[0].action_steps, ("Failed",))
        annotation = child_requests(checks, page.rows[0])["annotations"]
        self.assertEqual(annotation.ids, (9,))
        self.assertEqual(annotation.github_head, head)

    def test_mobile_job_rerun_uses_selected_attempt_and_page(self):
        from remote_views import command_options, execute_command
        request = Request("github", "owner/repo", "jobs", offset=50, ids=(7, 8, 2), github_account="owner")
        row = DetailRow(("Build", "completed", "failure"), action_id=9)
        self.assertEqual(command_options(request, row, "", "owner"), ["rerun_job"])
        self.assertEqual(command_options(request, row, "", "other"), [])
        with patch("remote_views.rerun_job") as adapter:
            cancel = Event()
            execute_command(request, row, "rerun_job", "owner", "", "", cancel)
            adapter.assert_called_once_with(("owner", "owner/repo", 7, 8, 2, 9, 50, "Build", "completed", "failure"), cancel)


    def test_mobile_comparison_and_older_attempts_use_exact_core_identity(self):
        head, other = "a"*40, "b"*40
        request = Request("github", "owner/repo", "attempt_choices", ids=(7, 8, 2),
                          github_head=head, comparison_candidates=((8, 2, head, "A"), (9, 3, other, "B")))
        attempts = read_page(request, Event())
        self.assertEqual([row.action_attempt for row in attempts.rows], [2, 1])
        choices = child_requests(request, attempts.rows[1])
        self.assertEqual(choices["jobs"].ids, (7, 8, 1))
        candidates = read_page(choices["comparison_choices"], Event())
        target = child_requests(choices["comparison_choices"], candidates.rows[-1])["comparison"]
        with patch("remote_views.actions_page") as adapter:
            read_page(target, Event())
            self.assertEqual(adapter.call_args.args[:3],
                             ("comparison", (None, "owner/repo", 7, 8, 1, head, 9, 1, other), 0))

    def test_mobile_artifact_export_reuses_verified_core(self):
        from remote_views import export_artifact_document
        from PySide6.QtCore import QUrl
        head = "a"*40
        request = Request("github", "owner/repo", "artifacts", ids=(7, 8), github_head=head)
        artifact = (9, "test", 42, "")
        with patch("remote_views.export_artifact", return_value=("target.zip", 42, "b"*64, True)) as adapter:
            cancel = Event()
            result = export_artifact_document(request, artifact, QUrl.fromLocalFile("/tmp/target.zip"), cancel)
            self.assertTrue(result[3])
            adapter.assert_called_once_with((None, "owner/repo", 7, 8, head), artifact, "/tmp/target.zip", cancel)


    def test_mobile_issue_routes_use_repository_not_git_snapshot(self):
        from launchpad_desktop.git_discovery import GitHubSourcePage
        repo = Request("github_owner", "owner", "repositories")
        row = DetailRow(("demo",), github_name="owner/demo")
        request = child_requests(repo, row)["issues_closed"]
        self.assertEqual(request.issue_state, "closed")
        issue = ("7", "Build error", "closed", "dev", "bug", "", "1.0", "", "1", "completed", "Body")
        with patch("launchpad_desktop.git_discovery.github_source_page",
                   return_value=GitHubSourcePage("owner/demo", "", "issues", "closed", (issue,))) as adapter:
            page = read_page(request, Event())
        self.assertEqual(adapter.call_args.args[:6], ("owner/demo", "", "issues", "closed", 0, None))
        detail = child_requests(request, page.rows[0])["issue_detail"]
        self.assertEqual(detail.ids, (7,))
        self.assertEqual(child_requests(detail, page.rows[0])["issue_comments"].ids, (7,))


    def test_mobile_issue_commands_use_shared_core_and_observed_values(self):
        from remote_views import command_options, execute_command, IssueCreateRow, issue_page
        from launchpad_desktop.git_discovery import GitHubSourcePage
        event = Event()
        request = Request("github", "owner/demo", "issue_detail", ids=(7,), github_account="owner")
        result = GitHubSourcePage("owner/demo", "", "issue_detail", "7",
            (("7", "Build error", "open", "dev", "", "", "", "", "0", "", "Body"),), "Body")
        row = issue_page(request, result).rows[0]
        self.assertEqual(command_options(request, row, "", "owner"),
                         ["issue_edit", "issue_comment", "issue_close"])
        self.assertEqual(command_options(request, row, "", "other"), [])
        with patch("launchpad_desktop.git_discovery.write_github_issue", return_value=result) as adapter:
            execute_command(request, row, "issue_edit", "owner", "",
                            '{"title":"Updated","body":"New"}', event)
            adapter.assert_called_once_with("owner/demo", "", "7", "owner", "edit",
                                            ("Build error", "Body", "Updated", "New"), event)
            adapter.reset_mock()
            execute_command(request, row, "issue_close", "owner", "", "", event)
            adapter.assert_called_once_with("owner/demo", "", "7", "owner", "state",
                                            ("open", "closed"), event)
            adapter.reset_mock()
            with self.assertRaises(ValueError):
                execute_command(request, row, "issue_reopen", "owner", "", "", event)
            adapter.assert_not_called()
            listing = Request("github", "owner/demo", "issues", github_account="owner")
            create = IssueCreateRow(("New issue",))
            self.assertEqual(command_options(listing, create, "", "owner"), ["issue_create"])
            execute_command(listing, create, "issue_create", "owner", "",
                            '{"title":"New","body":""}', event)
            adapter.assert_called_once_with("owner/demo", "", "", "owner", "create", ("New", ""), event)


    def test_mobile_issue_metadata_commands_use_exact_catalog_row(self):
        from remote_views import command_options, execute_command, issue_page
        from launchpad_desktop.git_discovery import GitHubSourcePage
        event = Event()
        request = Request("github", "owner/demo", "issue_labels", ids=(7,), github_account="owner")
        selected = ("a/b, c", "no", "", "42", "a/b, c", "")
        result = GitHubSourcePage("owner/demo", "", "issue_labels", "7", (selected,))
        row = issue_page(request, result).rows[0]
        self.assertEqual(command_options(request, row, "", "owner"), ["issue_metadata_add"])
        self.assertEqual(command_options(request, row, "", "other"), [])
        with patch("launchpad_desktop.git_discovery.write_github_issue") as adapter:
            execute_command(request, row, "issue_metadata_add", "owner", "", "", event)
            adapter.assert_called_once_with("owner/demo", "", "7", "owner", "metadata",
                                            ("issue_labels", 0, selected), event)
            adapter.reset_mock()
            with self.assertRaises(ValueError):
                execute_command(request, row, "issue_metadata_remove", "owner", "", "", event)
            adapter.assert_not_called()


    def test_mobile_repository_catalog_uses_shared_write_owner(self):
        from remote_views import command_options, execute_command, issue_page, IssueCatalogRow
        from launchpad_desktop.git_discovery import GitHubSourcePage
        event = Event()
        request = Request("github", "owner/demo", "repo_milestones", github_account="owner")
        selected = ("Release", "", "open", "", "13", "2")
        page = GitHubSourcePage("owner/demo", "", "repo_milestones", "", (selected,))
        row = issue_page(request, page).rows[0]
        self.assertEqual(command_options(request, row, "", "owner"), ["catalog_edit"])
        self.assertEqual(command_options(request, row, "", "other"), [])
        self.assertEqual(command_options(request, IssueCatalogRow(("New",)), "", "owner"), ["catalog_create"])
        fields = {"name": "Release", "description": "", "state": "closed", "due": ""}
        import json
        with patch("launchpad_desktop.git_discovery.write_github_issue", return_value=page) as adapter:
            execute_command(request, row, "catalog_edit", "owner", "", json.dumps(fields), event)
            adapter.assert_called_once_with("owner/demo", "", "", "owner", "catalog",
                                            ("repo_milestones", 0, selected, fields), event)


    def test_mobile_launchpad_bug_routes_share_read_owner(self):
        from launchpad_desktop.launchpad import LaunchpadBugRow, DetailPage
        base = "https://api.launchpad.net/devel/"
        parent = Request("account", "owner", "archives")
        routes = child_requests(parent, DetailRow(("testing", "Testing")))
        self.assertEqual(routes["lp_bugs"].value, "owner/testing")
        self.assertEqual(routes["lp_bugs_all"].filter_state, "all")
        event = Event()
        row = LaunchpadBugRow(("Bug", "7"), task_link=base + "demo/+bug/7",
                             bug_link=base + "bugs/7", target_link=base + "demo")
        request = routes["lp_bugs"]
        page = DetailPage("Bugs", ("Title", "Nr."), (row,), 0, False)
        with patch("launchpad_desktop.launchpad.launchpad_bug_page", return_value=page) as adapter:
            read_page(request, event)
            adapter.assert_called_once_with("ppa", "owner/testing", "open", 0, event)
        detail = child_requests(request, row)["lp_bug_detail"]
        self.assertEqual(detail.bug_identity, row.bug_identity)
        with patch("launchpad_desktop.launchpad.launchpad_bug_detail", return_value=page) as adapter:
            read_page(detail, event)
            adapter.assert_called_once_with(row.bug_identity, "lp_bug_detail", 0, event)


    def test_mobile_authenticated_launchpad_bug_command(self):
        from remote_views import command_options, execute_command
        from launchpad_desktop.launchpad import LaunchpadBugRow
        from threading import Event
        from unittest.mock import patch
        row = LaunchpadBugRow(("Bug", "7", "Demo", "New", "Low", "", ""), task_link="task",
                              bug_link="bug", target_link="target")
        request = Request("project", "demo", "lp_bug_detail", bug_identity=row.bug_identity,
                          lp_account="dev", bug_actor="dev")
        self.assertIn("lp_bug_comment", command_options(request, row, "dev", ""))
        self.assertEqual(command_options(request, row, "other", ""), [])
        event = Event()
        with patch("launchpad_desktop.launchpad.write_launchpad_bug") as adapter:
            execute_command(request, row, "lp_bug_comment", "dev", "", '{"body":"Hello"}', event)
            adapter.assert_called_once_with("dev", row, "comment", {"body": "Hello"}, event)


    def test_mobile_launchpad_project_bug_creation_scope(self):
        from remote_views import command_options, execute_command, LaunchpadBugCreateRow
        from threading import Event
        from unittest.mock import patch
        row = LaunchpadBugCreateRow(("New project bug",))
        request = Request("project", "demo", "lp_bugs", lp_account="dev", bug_actor="dev")
        self.assertEqual(command_options(request, row, "dev", ""), ["lp_bug_create"])
        self.assertEqual(command_options(request, row, "other", ""), [])
        event = Event()
        fields = '{"title":"Bug","body":"Details","tags":"","information_type":"Public"}'
        with patch("launchpad_desktop.launchpad.create_launchpad_bug") as adapter:
            execute_command(request, row, "lp_bug_create", "dev", "", fields, event)
            adapter.assert_called_once_with("dev", ("project", "demo"),
                {"title":"Bug","body":"Details","tags":"","information_type":"Public"}, event)


    def test_mobile_repository_workspace_uses_observed_repository_without_package_lookup(self):
        row = DetailRow(("owner/demo", "Description"), github_name="owner/demo")
        parent = Request("github_owner", "owner", "repositories")
        target = child_requests(parent, row)["repository_workspace"]
        self.assertEqual(target.value, "owner/demo")
        page = read_page(target, Event())
        self.assertEqual(page.rows[0].github_name, target.value)
        children = child_requests(target, page.rows[0])
        self.assertIn("source_tree", children)
        self.assertIn("pulls", children)
        self.assertIn("issues", children)
        self.assertNotIn("package_refresh", children)
        from launchpad_desktop.git_discovery import GitHubSourcePage
        head = "a" * 40
        fixture = GitHubSourcePage(target.value, head, "tree", "", (("README.md", "blob", "100644", 8, "b"*40),))
        with patch("launchpad_desktop.git_discovery.github_source_page", return_value=fixture) as adapter:
            tree = read_page(children["source_tree"], Event())
            file = child_requests(children["source_tree"], tree.rows[0])["source_blob"]
            self.assertEqual((file.github_head, file.source_path), (head, "README.md"))
            self.assertEqual(adapter.call_args.args[:5], ("owner/demo", "", "tree", "", 0))
        fixture = GitHubSourcePage(target.value, "", "pulls", "open", (("7", "Fix", "open", "dev", "now", ""),))
        with patch("launchpad_desktop.git_discovery.github_source_page", return_value=fixture):
            pulls = read_page(children["pulls"], Event())
            self.assertEqual(child_requests(children["pulls"], pulls.rows[0])["pull_detail"].source_path, "7")
