import unittest
from threading import Event
from unittest.mock import patch
from launchpad_desktop.launchpad import DetailRow
from launchpad_desktop.repository_delete import DeletePreview
from remote_views import Request, CreateRow, DeleteRow, command_options, execute_command


class RepositoryCommands(unittest.TestCase):
    def test_create_and_archive(self):
        req = Request("github_owner", "alice", "repositories", github_account="alice")
        row = CreateRow(("New repository",))
        self.assertEqual(command_options(req, row, github_actor="bob"), [])
        with patch("remote_views.create_github_repository", return_value=("alice/new", True)) as adapter:
            cancel = Event()
            execute_command(req, row, "create_repo", "alice", "new", '{"private":true,"auto_init":false,"description":"d"}', cancel)
            adapter.assert_called_once_with("alice", "new", "d", True, False, cancel)
        row = DetailRow(("alice/repo", "d", "main", "Eigenständig", "Privat", "Aktiv"), github_name="alice/repo")
        with patch("remote_views.change_github_archived", return_value=("alice/repo", True)) as adapter:
            execute_command(req, row, "archive_repo", "alice", "", "", cancel)
            adapter.assert_called_once_with("alice", "alice/repo", False, True, cancel)

    def test_delete_requires_review_and_exact_confirmation(self):
        req = Request("github", "alice/repo", "delete_preview", github_account="alice")
        before = DeletePreview("github", "alice", "alice/repo", "alice/repo", "7", True, "warning")
        row = DeleteRow(("alice/repo", "warning"), reviewed=before)
        with patch("remote_views.delete_repository", return_value=before) as adapter:
            cancel = Event()
            for actor, name, flag in [("bob", "alice/repo", "confirmed"), ("alice", "repo", "confirmed"), ("alice", "alice/repo", "")]:
                with self.assertRaises(ValueError):
                    execute_command(req, row, "delete_repo", actor, name, flag, cancel)
            adapter.assert_not_called()
            execute_command(req, row, "delete_repo", "alice", "alice/repo", "confirmed", cancel)
            adapter.assert_called_once_with("alice", before, cancel)

    def test_home_task_inventory_uses_all_loaded_rows_without_remote_read(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.launchpad import DetailPage, PAGE_SIZE
        from remote_views import RemoteViews, read_page
        rows = tuple(DetailRow((str(i),), recipe_link=str(i)) for i in range(PAGE_SIZE + 1))
        page = DetailPage("Recipes", (), rows, 0, True,
                          package_statuses=((str(PAGE_SIZE), "failed", "time", False),))
        workspace = SimpleNamespace(account="alice", ownerContext=dict(name="alice", github="", launchpad="", team=False),
                                    selectOwnerContext=Mock(return_value=True))
        view = SimpleNamespace(workspace=workspace, commandBusy=False, _history=[],
                               _membership_pages={"launchpad_preview": page},
                               _membership_accounts={"launchpad_preview": "alice"},
                               _membership_errors={"launchpad_preview": "HTTP 504"},
                               _submit=Mock(), openPersonalRecipePackages=Mock(return_value=True))
        view._home_task_page = lambda actor: RemoteViews._home_task_page(view, actor)
        self.assertTrue(RemoteViews.openPersonalTaskPackages(view))
        request = view._submit.call_args.args[0]
        initial = view._submit.call_args.kwargs["initial_page"]
        self.assertTrue(request.home_inventory)
        self.assertEqual(initial.rows, rows)
        self.assertTrue(initial.package_statuses[0][3])
        self.assertTrue(initial.has_next)
        with patch("remote_views.read_recipe_inventory", return_value=page) as reader:
            cancel = Event()
            self.assertEqual(read_page(request, cancel).rows, rows)
            reader.assert_called_once_with("alice", None, cancel)
            from dataclasses import replace
            with self.assertRaises(ValueError):
                read_page(replace(request, package_owner="bob"), cancel)
        view._membership_accounts["launchpad_preview"] = "bob"
        view._submit.reset_mock()
        self.assertTrue(RemoteViews.openPersonalTaskPackages(view))
        view.openPersonalRecipePackages.assert_called_once()
        view._submit.assert_not_called()

    def test_exact_general_failure_opens_log_without_second_lookup(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.launchpad import DetailPage
        from launchpad_desktop.build_management import FailedBuild
        from launchpad_desktop.package_refresh import RefreshRow, RefreshTarget, RepositoryComparison
        from remote_views import RemoteViews
        failure = FailedBuild("recipe", "build/1", "https://launchpad.net/log", "Failed to build")
        target = RefreshTarget("alice/repo", "repo", "recipe", "plugin", "text", "import",
                               "main", "a", "a", "archive", "series", "failed",
                               observed_recipe_build=failure.link, observed_recipe_state=failure.state,
                               failed_builds=(failure,))
        review = RepositoryComparison("recipe", DetailPage("Status", (), (RefreshRow(("plugin",), reviewed=target),), 0, False), "failed")
        row = DetailRow(("plugin",), recipe_link="recipe")
        request = Request("account", "alice", "team_packages", lp_account="alice", package_owner="alice")
        view = SimpleNamespace(busy=False, commandBusy=False, _revision=5, _request=request,
                               _is_package_list=lambda: True, _command_row=lambda _: row,
                               _package_key=lambda r: r.recipe_link, _package_reviews={"recipe": review},
                               _history=[], _submit=Mock(), openPackageBuild=Mock(return_value=True))
        self.assertFalse(RemoteViews.openPackageFailure(view, 0, 4, "recipe", failure.link))
        self.assertFalse(RemoteViews.openPackageFailure(view, 0, 5, "recipe", "unobserved"))
        self.assertTrue(RemoteViews.openPackageFailure(view, 0, 5, "recipe", failure.link))
        result = view._submit.call_args.args[0]
        self.assertEqual((result.view, result.value, result.log_url, result.analysis_recipe),
                         ("build_log", failure.link, failure.log_url, "recipe"))
        self.assertEqual(view._history, [request])
        view.openPackageBuild.assert_not_called()

    def test_inline_compare_uses_selected_repository_and_launchpad_actor(self):
        from remote_views import read_page
        from launchpad_desktop.package_refresh import RefreshRow, RefreshTarget
        req = Request("github", "alice/repo", "package_compare_inline", lp_account="alice")
        with patch("remote_views.compare_repository") as compare:
            cancel = Event()
            read_page(req, cancel)
            compare.assert_called_once_with("alice", ("", "alice/repo"), cancel, cache=None)
        t = RefreshTarget("alice/repo", "repo", "recipe", "recipe", "text", "import",
                          "main", "a", "a", "archive", "series", "build_available")
        row = RefreshRow(("recipe",), github_name=t.github, reviewed=t)
        req = Request("github_owner", "alice", "repositories", lp_account="alice", github_account="alice")
        self.assertEqual(command_options(req, row, "alice", "alice"), ["package_refresh"])
        self.assertEqual(command_options(req, row, "bob", "alice"), [])
        with patch("remote_views.advance_refresh", return_value="accepted") as advance:
            execute_command(req, row, "package_refresh", "alice", "", "", cancel)
            advance.assert_called_once_with("alice", t, cancel, cache=None)


    def test_package_setup_selects_exact_row_and_rejects_stale_revision(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.launchpad import DetailPage
        from launchpad_desktop.package_refresh import comparison_from_page
        from remote_views import RemoteViews
        row = DetailRow(("alice/suiteosd",), github_name="alice/suiteosd")
        review = comparison_from_page(row.github_name, DetailPage("Test", (), (), 0, False, "No mapping"))
        req = Request("github_owner", "alice", "repositories", lp_account="lp")
        view = SimpleNamespace(busy=False, commandBusy=False, _revision=4, _request=req,
                               _is_repository_list=lambda: True, _is_package_list=lambda: True,
                               _package_key=lambda r: r.github_name, _command_row=lambda _: row,
                               _package_can_setup=lambda _: True, _package_reviews={row.github_name: review},
                               _history=[], _submit=Mock())
        self.assertFalse(RemoteViews.openPackageSetup(view, 0, 3))
        view._submit.assert_not_called()
        self.assertTrue(RemoteViews.openPackageSetup(view, 0, 4))
        target = view._submit.call_args.args[0]
        self.assertEqual(target.plan.full_name, "alice/suiteosd")
        self.assertEqual(target.plan.project, "suiteosd")
        self.assertTrue(target.package_setup)
        self.assertEqual(view._history, [req])


    def test_cancel_read_preserves_page_and_never_touches_write(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from remote_views import RemoteViews
        page = object()
        write = object()
        job = SimpleNamespace(cancelled=Event())
        view = SimpleNamespace(_job=job, _pending=object(), _page=page,
                               _command=write, changed=Mock())
        RemoteViews.cancelRead(view)
        self.assertTrue(job.cancelled.is_set())
        self.assertIsNone(view._pending)
        self.assertIs(view._page, page)
        self.assertIs(view._command, write)
        view.changed.emit.assert_called_once()

    def test_batch_selection_uses_reviewed_team_targets_only(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.launchpad import DetailPage
        from launchpad_desktop.package_refresh import RefreshRow, RefreshTarget, RepositoryComparison
        from remote_views import RemoteViews
        target = RefreshTarget("alice/repo", "repo", "recipe", "plugin", "text", "import",
                               "main", "a", "a", "archive", "series", "build_available")
        row = DetailRow(("plugin",), recipe_link="recipe")
        page = DetailPage("Team", ("Recipe",), (row,), 0, False)
        review = RepositoryComparison("recipe", DetailPage("Status", (), (RefreshRow(("plugin",), reviewed=target),), 0, False), "available")
        request = Request("account", "team", "team_packages", lp_account="alice", package_owner="team")
        view = SimpleNamespace(busy=False, commandBusy=False, _request=request, _revision=5,
                               _is_package_list=lambda: True, _is_team_package_list=lambda: True,
                               _actors=lambda: ("alice", "alice"), _page=page,
                               _package_key=lambda r: r.recipe_link, _package_reviews={"recipe": review})
        view._batch_package_targets = lambda: RemoteViews._batch_package_targets(view)
        self.assertEqual(view._batch_package_targets(), (target,))
        self.assertFalse(RemoteViews.runPackageBatch(view, [0], 4))
        self.assertFalse(RemoteViews.runPackageBatch(view, [1], 5))
        view._actors = lambda: ("other", "alice")
        self.assertEqual(view._batch_package_targets(), ())


    def test_failed_comparison_preserves_readonly_last_observation(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from remote_views import RemoteViews
        from launchpad_desktop.launchpad import DetailPage
        from launchpad_desktop.package_refresh import RepositoryComparison
        key = "owner/repo"
        view = SimpleNamespace(_package_errors={}, _package_reviews={},
                               _is_repository_list=lambda: True,
                               _is_team_package_list=lambda: False,
                               _request=Request("github_owner", "owner", "repositories"),
                               _page=DetailPage("Repositories", (), (), 0, False,
                                                package_upload_rejections=(key,)),
                               _remember_overview_review=Mock())
        review = RepositoryComparison(key, DetailPage("Status", (), (), 0, False),
                                      "available", "2026-12-09T05:20:00+00:00")
        RemoteViews._record_package_result(view, key, review)
        self.assertEqual(view._page.package_statuses, ((key, "available", review.checked_at, False),))
        self.assertEqual(view._page.package_upload_rejections, (key,))
        RemoteViews._record_package_result(view, key, None, "HTTP 504")
        self.assertEqual(view._page.package_statuses, ((key, "available", review.checked_at, True),))
        self.assertEqual(view._page.package_upload_rejections, (key,))
        self.assertEqual(view._package_errors[key], "HTTP 504")
        self.assertNotIn(key, view._package_reviews)
        RemoteViews._record_package_result(view, key, review)
        self.assertNotIn(key, view._package_errors)
        self.assertIn(key, view._package_reviews)
        self.assertEqual(view._page.package_upload_rejections, (key,))


    def test_post_command_readback_preserves_status_and_checks_only_affected_row(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from remote_views import RemoteViews
        from launchpad_desktop.launchpad import DetailPage
        from launchpad_desktop.package_refresh import RefreshTarget
        a = DetailRow(("alice/one",), github_name="alice/one")
        b = DetailRow(("alice/two",), github_name="alice/two")
        request = Request("github_owner", "alice", "repositories", lp_account="alice")
        target = RefreshTarget(a.github_name, "repo", "recipe", "one", "text", "import",
                               "main", "a", "a", "archive", "series", "build_available")
        page = DetailPage("Repositories", (), (a, b), 0, False,
                          package_statuses=((a.github_name, "available", "time", False),
                                            (b.github_name, "package_current", "time", False)))
        view = SimpleNamespace(_page=page, _request=request, _revision=8,
                               _is_package_list=lambda: True, _is_team_package_list=lambda: False,
                               _package_key=lambda row: row.github_name,
                               _package_reviews={a.github_name: object(), b.github_name: object()},
                               _package_command_results={}, _package_readback=None,
                               _membership_accounts={"launchpad_preview": "alice"}, _membership_pages={},
                               _team_previews={}, membershipChanged=Mock(),
                               busy=False, commandBusy=True, _actors=lambda: ("alice", "alice"),
                               _start_inline_read=Mock())
        RemoteViews._queue_package_readback(view, ((target, "Build angefordert"),))
        self.assertEqual(view._page.package_statuses,
                         ((a.github_name, "available", "time", True),
                          (b.github_name, "package_current", "time", False)))
        self.assertNotIn(a.github_name, view._package_reviews)
        self.assertIn(b.github_name, view._package_reviews)
        self.assertEqual(view._package_command_results[a.github_name], "Build angefordert")
        RemoteViews._start_package_readback(view)
        view._start_inline_read.assert_not_called()
        view.commandBusy = False
        RemoteViews._start_package_readback(view)
        read = view._start_inline_read.call_args.args[0]
        self.assertEqual(read.package_batch, (("repo", a.github_name),))
        self.assertEqual(view._start_inline_read.call_args.kwargs, {"preserve_message": True})
        RemoteViews._start_package_readback(view)
        view._start_inline_read.assert_called_once()


    def test_initial_comparison_is_bounded_and_scope_throttled(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from remote_views import RemoteViews
        from launchpad_desktop.launchpad import DetailPage
        rows = tuple(DetailRow((str(i),), github_name="alice/repo"+str(i)) for i in range(8))
        view = SimpleNamespace(workspace=SimpleNamespace(autoPackageCheck=True),
                               _request=Request("github_owner", "alice", "repositories", lp_account="alice"),
                               _revision=5, busy=False, commandBusy=False, _is_package_list=lambda: True,
                               _page=DetailPage("Repositories", (), rows, 0, False),
                               _initial_package_checks={}, _package_key=lambda row: row.github_name,
                               _package_needs_check=lambda row: row != rows[0], comparePackages=Mock(return_value=True))
        with patch("remote_views.monotonic", return_value=100):
            self.assertTrue(RemoteViews.compareInitialPackages(view, 5))
            view.comparePackages.assert_called_once_with([1, 2, 3], 5)
            self.assertFalse(RemoteViews.compareInitialPackages(view, 5))
        with patch("remote_views.monotonic", return_value=1001):
            self.assertFalse(RemoteViews.compareInitialPackages(view, 4))
            self.assertTrue(RemoteViews.compareInitialPackages(view, 5))
        view.workspace.autoPackageCheck = False
        self.assertFalse(RemoteViews.compareInitialPackages(view, 5))


    def test_scoped_recipe_request_preserves_expected_archive(self):
        from remote_views import read_page
        req = Request("recipe", "recipe", "team_compare_inline", lp_account="alice",
                      package_owner="alice", expected_archive="archive")
        with patch("remote_views.compare_team_recipe") as compare:
            cancel = Event()
            read_page(req, cancel)
            compare.assert_called_once_with("alice", "recipe", cancel, cache=None, expected_archive="archive")


    def test_mobile_pull_creation_reuses_exact_upstream_writer(self):
        from remote_views import PullCreateRow
        req = Request("github", "alice/fork", "upstreams", github_account="alice")
        row = PullCreateRow(("up/repo", "parent", "main"), relation="parent",
                            destination="up/repo", base_branch="main")
        payload = '{"head":"fix","base":"main","title":"Fix","body":"Details","draft":true}'
        cancel = Event()
        self.assertEqual(command_options(req, row, github_actor="bob"), [])
        self.assertEqual(command_options(req, row, github_actor="alice"), ["pull_create_upstream"])
        with patch("launchpad_desktop.git_discovery.write_github_pull") as writer:
            execute_command(req, row, "pull_create_upstream", "alice", "", payload, cancel)
            writer.assert_called_once_with("alice/fork", "", "", "alice", "create_upstream",
                                          ("parent", "up/repo", "fix", "main", "Fix", "Details", True), cancel)
            with self.assertRaises(ValueError):
                execute_command(req, row, "pull_create_upstream", "bob", "", payload, cancel)
            writer.assert_called_once()
