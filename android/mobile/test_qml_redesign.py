"""Run the actual mobile QML with isolated local DTO fixtures, never live credentials."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class MobileQmlRedesignTests(unittest.TestCase):
    def test_product_smoke_shuts_down_without_null_context_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen",
                       QT_QUICK_BACKEND="software",
                       QT_QUICK_CONTROLS_STYLE="Material",
                       XDG_CONFIG_HOME=directory,
                       XDG_DATA_HOME=directory,
                       XDG_CACHE_HOME=directory)
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("main.py")), "--smoke"],
                env=env, capture_output=True, text=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("LPD_AND_MOBILE_WORKSPACE_START_OK", result.stdout)
        self.assertNotRegex(result.stderr, r"Main\.qml:\d+: TypeError: Cannot (?:read property|call method).*of null")
        self.assertNotIn("ReferenceError: root is not defined", result.stderr)

    def test_build_identity_detects_wrong_qml(self):
        import hashlib
        import json
        from main import build_identity
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            self.assertEqual(build_identity(path), ("unknown", "unverified"))
            qml = path / "Main.qml"
            qml.write_bytes(b"new")
            commit = "a" * 40
            (path / "build-info.json").write_text(json.dumps({
                "commit": commit, "qml_sha256": hashlib.sha256(b"new").hexdigest()
            }), encoding="utf-8")
            self.assertEqual(build_identity(path), (commit, "match"))
            qml.write_bytes(b"old")
            self.assertEqual(build_identity(path), (commit, "mismatch"))

    def test_navigation_and_dashboard_at_phone_and_tablet_widths(self):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen",
                   QT_QUICK_BACKEND="software", QT_QUICK_CONTROLS_STYLE="Material")
        result = subprocess.run([sys.executable, __file__, "--scenario"],
                                env=env, capture_output=True, text=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("ReferenceError: root is not defined", result.stderr)


def scenario():
    from PySide6.QtCore import Q_ARG, QCoreApplication, QEvent, QMetaObject, QObject, QPoint, QPointF, QSettings, Qt, QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    # Register Qt Quick wrapper types before creating the QML window.
    from PySide6.QtQuick import QQuickItem, QQuickWindow
    from PySide6.QtTest import QTest

    from launchpad_desktop.dashboard_metrics import DashboardMetrics
    from launchpad_desktop.launchpad import DetailPage, DetailRow
    from build_monitor import BuildMonitor
    from mobile_auth import MobileAuth, SessionStore
    from mobile_updates import MobileBuild, MobileUpdate, MobileUpdates
    from unittest.mock import Mock, patch
    from remote_views import RemoteViews
    from workspace import Workspace

    app = QGuiApplication([sys.argv[0]])
    requests = []
    from threading import Event
    second_release = Event()
    navigation_test = Event()
    multiple_targets = Event()
    incomplete_mapping = Event()
    metrics = DashboardMetrics.from_counters(
        "test-ppa", {"total": 12, "pending": 3, "failed": 2, "succeeded": 7},
        "2026-12-06T00:00:00+00:00")

    def read(request, cancelled):
        if request.view == "build_details":
            assert request.value == "build/1" and request.build_kind == "recipe"
            from launchpad_desktop.build_management import BuildDetails
            from remote_views import read_page
            b = BuildDetails(link=request.value, kind=request.build_kind,
                             title="Failed build", archive="test-ppa", series="noble", architecture="amd64",
                             state="Failed to build", created="", started="", finished="", duration="",
                             web_link="https://launchpad.net/example/build", log_url="https://launchpad.net/example/log",
                             can_retry=True, can_cancel=False)
            with patch("remote_views.read_build", return_value=b):
                return read_page(request, cancelled)
        if request.view == "packaging_analysis":
            assert request.analysis_build == "build/1"
            assert request.analysis_preview.missing_install_files == ("tools/missing.py",)
            return DetailPage("Packaging analysis", ("Check", "Evidence", "Link"), (
                DetailRow(("Candidate diff (not applied)", "--- a/debian/control\n+++ b/debian/control\n", "")),), 0, False)
        if request.view == "build_log":
            from launchpad_desktop.launchpad import LogPreview, missing_install_files, build_log_findings
            assert request.log_url == "https://launchpad.net/example/log"
            raw = ("foo.cpp:3:9: error: missing declaration\n"
                   "dh_install: warning: package missing files: tools/missing.py\n"
                   "dh_install: error: missing files, aborting\n")
            return LogPreview(raw, False, missing_install_files(raw), build_log_findings(raw))
        if request.view in ("organizations", "memberships"):
            owner = "example-team" if request.view == "organizations" else "example-lp-team"
            return DetailPage("Memberships", ("Team",), (DetailRow((owner,), project_name=owner),), 0, False)
        if request.repository_scope == "recent_own":
            assert request.github_account == request.value == "example"
            return DetailPage("Recent", ("Repository",), (
                DetailRow(("example/vdr-suite", "", "main", "Eigenständig", "Öffentlich"), github_name="example/vdr-suite"),
                DetailRow(("example/private", "", "main", "Eigenständig", "Privat"), github_name="example/private")), 0, False)
        if request.view == "personal_preview":
            return DetailPage("Own recipes", ("Recipe",), (DetailRow(("suite-package",), recipe_link="own-recipe"),), 0, False)
        requests.append(request)
        if request.view == "package_preflight":
            from launchpad_desktop.preflight import PreflightReport, project_dependency_graph
            assert len(request.preflight_targets) in (1, 4)
            assert len({(t.archive, t.series) for t in request.preflight_targets}) == len(request.preflight_targets)
            if len(request.preflight_targets) == 1:
                assert (request.preflight_targets[0].archive, request.preflight_targets[0].series) == ("test-daily", "noble")
            reports = tuple(PreflightReport(t, (("observed", "debian/control", "fixture"),),
                                           t.name, "1", ("demo",), (), True)
                            for t in request.preflight_targets)
            return reports, project_dependency_graph(reports), 0
        if request.kind == "project" and request.view == "repositories":
            assert request.value == "example-project"
            return DetailPage("Project repositories", ("Repository",), (), 0, False)
        if request.kind == "project" and request.view == "lp_bugs":
            assert request.value == "example-project"
            return DetailPage("Project bugs", ("Bug",), (), 0, False)
        if request.view == "repositories":
            if request.repository_scope == "exact":
                key = request.repository_refs[0]
                return DetailPage("Exact", ("Repository",), (DetailRow((key,), github_name=key),), 0, False)
            rows = (DetailRow(("example/source", "test"), github_name="example/source",
                              github_clone_url="https://github.com/example/source.git"),)
            if not request.repository_scope.startswith("project:"):
                rows += (DetailRow(("example/second", "test"), github_name="example/second"),)
            return DetailPage("Test repositories", ("Repository", "Description"), rows, 0, False)
        if request.view == "package_compare_inline":
            from launchpad_desktop.package_refresh import comparison_from_page
            if request.value == "example/second":
                from launchpad_desktop.repository_links import report_package_progress
                report_package_progress("Launchpad-Git-Import lesen")
                assert second_release.wait(5), "Second repository released too late"
            summary = "Kontorezepte: Teilprüfung: kein bestätigter Import" if incomplete_mapping.is_set() else "No mapping"
            result = comparison_from_page(request.value, DetailPage("Test mapping", (), (), 0, False, summary))
            if navigation_test.is_set():
                from dataclasses import replace
                from datetime import datetime, timezone
                result = replace(result, checked_at=datetime.now(timezone.utc).isoformat())
            return result
        if request.kind == "assistant":
            if incomplete_mapping.is_set() and request.resume_setup:
                from admin_forms import setup_jobs_page
                from launchpad_desktop.project_assistant import PackageSetupJob, PackageSetupProgress
                job = PackageSetupJob(request.plan.full_name, "main", "test-ppa",
                                      PackageSetupProgress("existing-job", "waiting", "Import pending", ()))
                return setup_jobs_page(request.lp_account, (job,), request.plan)
            return DetailPage("Test assistant", ("Field", "Value"),
                              (DetailRow(("GitHub", request.plan.full_name)),), 0, False)
        if request.view == "team_packages" and request.value == "example":
            assert request.package_owner == request.lp_account == "example"
            return DetailPage("Own packages", ("Recipe", "PPA"), (DetailRow(("suite-package", "test-ppa"), recipe_link="own-recipe"),), 0, False)
        if request.view in ("team_packages", "team_preview"):
            assert request.value == "example-lp-team"
            return DetailPage("Team packages", ("Recipe",), (DetailRow(("plugin",), recipe_link="team-recipe"),), 0, False)
        if request.view == "team_compare_inline":
            from launchpad_desktop.package_refresh import RepositoryComparison, RefreshTarget, RefreshRow
            if request.value.startswith("loaded-"):
                assert request.package_owner == request.lp_account == "example"
                return RepositoryComparison(request.value, DetailPage("Status", (), (), 0, False), "unknown")
            assert request.package_owner == ("example" if request.value == "own-recipe" else "example-lp-team") and request.lp_account == "example"
            if request.value == "own-recipe":
                target = RefreshTarget("example/source", "repo", "own-recipe", "suite-package", "text", "import",
                                       "main", "a", "a", "archive", "series", "build_available",
                                       observed_recipe_build="build/1", observed_recipe_state="Successfully built")
                row = RefreshRow(("suite-package", "full technical evidence"), recipe_link="own-recipe", github_name=target.github, reviewed=target)
                rows = (row,)
                if multiple_targets.is_set():
                    from dataclasses import replace
                    rows = tuple(replace(row, reviewed=replace(target, archive=archive, series=series,
                                          state="import_available" if (archive, series) == ("test-ppa", "resolute") else "building",
                                          observed_recipe_state="Failed to upload" if (archive, series) == ("test-ppa", "resolute") else "Needs building",
                                          recipe_check="base_target_confirmed",
                                          published_sha="a", source_publication_link="source/" + archive + "/" + series,
                                          binary_builds=(("amd64", "Needs building", "binary/" + archive + "/" + series),)))
                                 for archive in ("test-ppa", "test-daily") for series in ("noble", "resolute"))
                from datetime import datetime, timezone
                return RepositoryComparison(request.value, DetailPage("Status", ("Recipe", "GitHub-HEAD"), rows, 0, False,
                                            "long technical diagnostic"),
                                            "available", datetime.now(timezone.utc).isoformat())
            return RepositoryComparison(request.value, DetailPage("Status", (), (), 0, False, "Unknown"), "unknown")
        if request.view == "repository_workspace":
            from remote_views import read_page
            return read_page(request, cancelled)
        if request.kind == "github" and request.view == "branches":
            assert request.value == "example/source"
            return DetailPage("Branches", ("Branch", "Commit", "Protected", "Date"),
                              (DetailRow(("feature/test", "a" * 40, "", "2026-12-15")),), 0, False)
        if request.kind == "github" and request.view in ("upstreams", "fork_pulls"):
            assert request.value == "example/source"
            return DetailPage(request.view, ("Repository",), (), 0, False)
        if request.view == "repository_recipes":
            assert request.value == "example/source"
            from launchpad_desktop.repository_links import HEADERS
            archive = "https://api.launchpad.net/devel/~other-team/+archive/ubuntu/test-ppa"
            if request.refresh_repository == "~example/custom/+git/source":
                return DetailPage("Associated recipes", HEADERS, (), 0, False,
                                  "No recipes in selected import", repository_link="https://api.launchpad.net/devel/~example/custom/+git/source")
            return DetailPage("Associated recipes", HEADERS, (DetailRow(("example-recipe", "https://api.launchpad.net/devel/~recipe-owner", "Basisrepository", archive, "Ja", "{git-commit}"), recipe_link="https://api.launchpad.net/devel/~recipe-owner/+recipe/example-recipe", archive_link=archive),), 0, False)
        if request.view == "ppa_repository_links":
            assert request.value == "other-team/test-ppa"
            return DetailPage("GitHub sources and targets", ("Repository", "Recipe"),
                              (DetailRow(("example/source", "recipe"), github_name="example/source", recipe_link="example-recipe"),), 0, False)
        if request.view == "owned_projects":
            return DetailPage(request.value + " projects", ("Project",), (DetailRow(("example-project",), project_name="example-project"),), 0, False)
        if request.view == "archives":
            return DetailPage("Test archives", ("PPA", "Name"),
                              (DetailRow(("test-ppa", "Test archive")),) + tuple(
                                  DetailRow((f"archive-{i}", "Other archive")) for i in range(49)), 0, False)
        if request.view == "current_activity":
            assert request.archives == ("example/test-ppa", "other/daily")
            current = DashboardMetrics("PPAs 1–2 von 2", (2, 1, 0, 1, 3), metrics.observed_at, current=True)
            return DetailPage("Current builds", ("Package", "Build-Status"),
                              (DetailRow(("sample", "Needs building")),), 0, False,
                              "Current observation", dashboard_metrics=current)
        if request.view == "dashboard":
            assert request.value in ("example/test-ppa", "other-team/test-ppa")
            return DetailPage("Test builds", ("Package", "Build-Status"),
                              (DetailRow(("sample", "Successfully built")),), 0, False,
                              metrics.summary(), dashboard_metrics=metrics)
        raise AssertionError(request)

    def wait(predicate):
        for _ in range(100):
            if predicate():
                return
            QTest.qWait(20)
        raise AssertionError("QML condition did not become true")

    def find(item, name):
        if item.objectName() == name:
            return item
        for child in item.childItems():
            found = find(child, name)
            if found is not None:
                return found
        return None

    with tempfile.TemporaryDirectory() as directory:
        settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
        workspace = Workspace(settings, Path(directory) / "logos")
        assert workspace.autoPackageCheck
        workspace.setAutoPackageCheck(False)
        assert workspace.openWorkspace("example")
        assert workspace.addProject("Example", "example/source", "", "example/test-ppa")
        auth = MobileAuth(workspace, SessionStore())
        remote = RemoteViews(workspace, reader=read, auth=auth)
        monitor = BuildMonitor(workspace, settings)
        settings.setValue("mobile/updates_automatic", False)
        updates = MobileUpdates(auth, settings, MobileBuild("a" * 40, "arm64-v8a", 34), Mock())
        engine = QQmlApplicationEngine()
        from launchpad_desktop import __version__
        engine.rootContext().setContextProperty("mobileProductVersion", __version__)
        engine.rootContext().setContextProperty("mobileBuildLabel", "fixture-build · 100034")
        for name, obj in (("workspace", workspace), ("remote", remote),
                          ("mobileAuth", auth), ("buildMonitor", monitor), ("mobileUpdates", updates)):
            engine.rootContext().setContextProperty(name, obj)
        try:
            engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("Main.qml"))))
            assert engine.rootObjects(), "Main.qml failed to load"
            root = engine.rootObjects()[0]
            assert root.property("title") == "Launchpad App " + __version__
            root.setWidth(360)
            root.setHeight(780)
            content = root.property("contentItem")
            assert isinstance(content, QQuickItem), type(content)
            item = lambda name: find(content, name)
            wait(lambda: item("overviewPage") is not None)
            assert item("mobileVersionLabel").property("text") == "Version " + __version__
            assert "100034" not in item("mobileVersionLabel").property("text")
            def assert_shell_geometry():
                shell = item("mobileShell")
                top = item("mobileTopBar")
                scroll = item("mobileScroll")
                bottom = item("mobileBottomBar")
                assert all(x is not None for x in (shell, top, scroll, bottom))
                body = item("mobileBody")
                rail = item("tabletNavigation")
                assert top.parentItem() == body.parentItem() == bottom.parentItem() == shell
                assert scroll.parentItem() == rail.parentItem() == body
                assert top.height() > 0 and scroll.height() > 0
                assert top.y() >= 0 and top.y() + top.height() <= body.y() + 1
                if root.property("tabletLayout"):
                    assert rail.isVisible() and not bottom.isVisible()
                    assert rail.width() > 0 and scroll.x() >= rail.width() - 1
                    assert body.y() + body.height() <= shell.height() + 1
                else:
                    assert not rail.isVisible() and bottom.isVisible() and bottom.height() > 0
                    assert body.y() + body.height() <= bottom.y() + 1
                    assert bottom.y() + bottom.height() <= shell.height() + 1

            wait(lambda: item("mobileScroll").height() > 0)
            assert_shell_geometry()
            assert item("overviewPage").isVisible()
            assert item("homeHero").isVisible()
            assert item("homeProviderTiles").isVisible()
            assert item("homeStatusGrid").property("columns") == 2
            assert item("startLaunchpad").isVisible()
            assert item("startLaunchpadProjects").isVisible()
            assert QMetaObject.invokeMethod(item("startLaunchpad"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert root.property("page") == 2 and root.property("launchpadEntry")
            assert root.property("activeMainArea") == "launchpad"
            assert item("phoneNav_launchpad").property("active")
            assert not item("phoneNav_home").property("active")
            assert requests[-1].view == "archives" and requests[-1].value == "example"
            assert QMetaObject.invokeMethod(item("mobileBackButton"), "clicked", Qt.ConnectionType.DirectConnection)
            assert root.property("page") == 0
            assert root.property("activeMainArea") == "home"
            assert QMetaObject.invokeMethod(item("startLaunchpadTools"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("launchpadWorkspacePage").isVisible())
            assert root.property("page") == 5
            assert QMetaObject.invokeMethod(item("mobileBackButton"), "clicked", Qt.ConnectionType.DirectConnection)
            assert root.property("page") == 0
            assert not item("homeStatusGrid").isVisible()
            assert not item("homeCheckOwnPackages").isVisible()
            assert QMetaObject.invokeMethod(item("homeActivityToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("homeStatus_failed").isVisible())
            assert item("homeStatus_unknown").isVisible()
            assert QMetaObject.invokeMethod(item("homeActivityToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            assert not item("homeStatusGrid").isVisible()
            assert not root.property("showHomeTeams")
            assert not root.property("showHomeTools")
            assert not item("workspaceSettings").isVisible()
            # Main navigation and the persistent back button share a history.
            assert not item("mobileBackButton").isVisible()
            root.setProperty("page", 3)
            root.setProperty("page", 4)
            wait(lambda: item("mobileBackButton").isVisible())
            assert QMetaObject.invokeMethod(item("mobileBackButton"), "clicked", Qt.ConnectionType.DirectConnection)
            assert root.property("page") == 3
            assert QMetaObject.invokeMethod(item("mobileBackButton"), "clicked", Qt.ConnectionType.DirectConnection)
            assert root.property("page") == 0
            assert not item("mobileBackButton").isVisible()
            root.setProperty("page", 3)
            wait(lambda: item("workspaceSettings").isVisible())
            assert not item("overviewPage").isVisible()
            assert item("templateSourceSettings").isVisible()
            item("templateLaunchpadSources").setProperty("text", "other/daily")
            item("templateGithubSources").setProperty("text", "other/plugin")
            assert QMetaObject.invokeMethod(item("saveTemplateSources"), "clicked", Qt.ConnectionType.DirectConnection)
            assert workspace.templateSources == "other/daily"
            assert workspace.githubTemplateSources == "other/plugin"
            assert QMetaObject.invokeMethod(item("resetTemplateSources"), "clicked", Qt.ConnectionType.DirectConnection)
            from launchpad_desktop.packaging_templates import DEFAULT_SOURCES, DEFAULT_GITHUB_SOURCES
            assert workspace.templateSources == DEFAULT_SOURCES
            assert workspace.githubTemplateSources == DEFAULT_GITHUB_SOURCES
            assert item("templateLaunchpadSources").property("text") == DEFAULT_SOURCES
            assert item("templateGithubSources").property("text") == DEFAULT_GITHUB_SOURCES
            field = item("launchpadAccountField")
            login = item("launchpadLogin")
            local_only = item("launchpadLocalOnly")
            assert all(control is not None and control.isVisible()
                       for control in (field, login, local_only))
            assert field.property("text") == "example" and login.isEnabled()
            with patch("mobile_auth.connect_account", return_value=True) as connect:
                assert QMetaObject.invokeMethod(login, "clicked", Qt.ConnectionType.DirectConnection)
                wait(lambda: auth.launchpadAccount == "example" and not auth.busy)
                connect.assert_called_once()
                assert connect.call_args.args[:2] == ("example", True)
                assert not login.isEnabled()
            # Local-only opening is independent of interactive OAuth.
            with patch("mobile_auth.connect_account", return_value=False) as connect:
                field.setProperty("text", "other")
                assert QMetaObject.invokeMethod(local_only, "clicked", Qt.ConnectionType.DirectConnection)
                wait(lambda: workspace.account == "other" and not auth.busy)
                connect.assert_called_once()
                assert connect.call_args.args[:2] == ("other", False)
                connect.reset_mock()
                field.setProperty("text", "example")
                assert QMetaObject.invokeMethod(local_only, "clicked", Qt.ConnectionType.DirectConnection)
                wait(lambda: workspace.account == "example" and not auth.busy)
                connect.assert_called_once()
                assert connect.call_args.args[:2] == ("example", False)
            update_button = item("checkMobileUpdate")
            assert update_button is not None and update_button.isEnabled()
            assert QMetaObject.invokeMethod(update_button, "clicked", Qt.ConnectionType.DirectConnection)
            assert updates.status == "login-required"
            assert item("mobileUpdateFeedback").property("text")
            # Simulated verified identity, no live token or request.
            auth._github = "example"
            auth.identityChanged.emit()
            auth.changed.emit()
            # Keep the update controls in view when the asynchronous check
            # changes the height of the settings form (both result variants).
            account_scroll = item("accountScroll")
            assert account_scroll.isVisible() and not item("mobileScroll").isVisible()
            assert account_scroll.parentItem() == item("mobileBody")
            from datetime import datetime, timezone
            candidate = MobileUpdate(MobileBuild("b" * 40, "arm64-v8a", 35),
                                     123, 456, "sha256:" + "a" * 64, datetime.now(timezone.utc))
            for expected, result in (("current", None), ("available", candidate), ("current", None)):
                started, release = Event(), Event()
                def discover(*args, **kwargs):
                    started.set()
                    assert release.wait(5)
                    return result
                with patch("mobile_updates.discover_update", side_effect=discover) as reader:
                    wait(lambda: account_scroll.property("contentHeight") > account_scroll.height())
                    bottom = account_scroll.property("contentHeight") - account_scroll.height()
                    account_scroll.setProperty("updateAnchorActive", False)
                    button_y = update_button.mapToItem(account_scroll.property("contentItem"), QPointF(0, 0)).y()
                    position = min(bottom, max(0, button_y - 120))
                    account_scroll.setProperty("contentY", position)
                    QTest.qWait(30)
                    before = account_scroll.property("contentY")
                    assert before > 0
                    try:
                        center = update_button.mapToScene(update_button.boundingRect().center())
                        assert 0 < center.y() < root.height()
                        QTest.mouseClick(root, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                                         QPoint(round(center.x()), round(center.y())))
                        wait(lambda: started.is_set() and updates.busy)
                        QTest.qWait(30)
                        maximum = max(0, account_scroll.property("contentHeight") - account_scroll.height())
                        assert abs(account_scroll.property("contentY") - min(before, maximum)) <= 2
                    finally:
                        release.set()
                    wait(lambda: updates.status == expected and not updates.busy)
                    QTest.qWait(50)
                    maximum = max(0, account_scroll.property("contentHeight") - account_scroll.height())
                    assert abs(account_scroll.property("contentY") - min(before, maximum)) <= 2
                    reader.assert_called_once()
                if expected == "current":
                    assert "#34" in item("mobileUpdateFeedback").property("text")
                else:
                    assert item("downloadMobileUpdate").isVisible()
            root.setProperty("page", 0)
            wait(lambda: any(c["owner"] == "example-team" for c in remote.membershipChoices))
            wait(lambda: any(p["provider"] == "github" and p["names"] == ["example/vdr-suite", "example/private"] for p in remote.personalResources))
            assert any(e["private"] for p in remote.personalResources if p["provider"] == "github" for e in p["entries"])
            wait(lambda: item("personalOwnerContext").isVisible())
            assert "example" in item("personalOwnerContext").property("text")
            assert QMetaObject.invokeMethod(item("personalOwnerContext"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert root.property("page") == 2 and root.property("remoteReturnPage") == 0
            assert requests[-1].view == "repositories"
            assert requests[-1].repository_scope == "own" and requests[-1].value == "example"
            selector = item("repositoryScopeSelector")
            assert selector is not None and not selector.isVisible()
            assert item("remoteScopeSummary").property("text") in ("My repositories", "Meine Repositories")
            assert item("quickPackageFilter_all").property("text").endswith("(2)")
            assert QMetaObject.invokeMethod(item("repositoryToolsToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: selector.isVisible())
            assert selector.property("count") == 4
            assert selector.property("currentValue") == "own"
            item("mobileScroll").setProperty("contentY", 0.0)
            wait(lambda: item("packageUpdateStatus_0") is not None and item("packageUpdateStatus_0").isVisible())
            assert item("packageUpdateStatus_0").property("text") in ("Unchecked", "Noch nicht geprüft")
            assert QMetaObject.invokeMethod(item("quickPackageFilter_available"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("mobileScroll").property("count") == 0)
            assert root.property("packageFilter") == "available"
            assert item("compareVisiblePackages").isEnabled()
            wait(lambda: item("clearPackageFilter") is not None and item("clearPackageFilter").isVisible())
            selector.setProperty("currentIndex", 1)
            assert QMetaObject.invokeMethod(selector, "activated", Qt.ConnectionType.DirectConnection, Q_ARG(int, 1))
            assert root.property("packageFilter") == "all"
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].repository_scope == "shared"
            # Scope selection explicitly opened the advanced tools above.
            # Return to normal mode before testing normal package cards.
            assert root.property("showRepositoryTools")
            assert QMetaObject.invokeMethod(item("repositoryToolsToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: not root.property("showRepositoryTools") and not selector.isVisible())
            scroll = item("mobileScroll")
            wait(lambda: scroll.property("count") == 2)
            batch = item("compareVisiblePackages")
            wait(lambda: batch is not None and batch.isVisible() and batch.isEnabled())
            assert QMetaObject.invokeMethod(batch, "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.packageProgress == "1/2" and remote.rows[0]["packageCanSetup"])
            assert remote.busy
            assert remote.rows[0]["packageState"] == "unmapped"
            assert remote.rows[1]["packageState"] == "checking"
            wait(lambda: remote.readPhase == "Launchpad-Git-Import lesen")
            assert remote.readActivity == "example/second"
            assert item("packageReadStrip").isVisible()
            assert "Launchpad-Git-Import" in item("packageReadStripPhase").property("text")
            assert "1/2" in item("packageReadStripTitle").property("text")
            assert remote.rows[1]["packageLastState"] != "queued"
            assert remote.rows[0]["packageReadyDuringBatch"]
            assert not remote.rows[1]["packageReadyDuringBatch"]
            # The header may exceed one screen; explicitly reveal the first
            # virtualized result instead of depending on its cacheBuffer.
            scroll.setProperty("contentY", 0.0)
            wait(lambda: item("inlinePackage_0") is not None and item("inlinePackage_0").property("text") in ("Paket einrichten / fortsetzen", "Set up / resume package"))
            assert item("inlinePackage_0").isEnabled()
            assert item("packageDetails_0") is not None and item("packageDetails_0").isVisible()
            assert not item("resultActions_0").isVisible()
            assert not item("automaticSetup_0").isVisible()
            assert QMetaObject.invokeMethod(item("packageDetails_0"), "clicked", Qt.ConnectionType.DirectConnection)
            assert item("resultCard_0").property("packageDetails")
            assert not item("advancedImportMapping_0").isVisible()
            assert not item("manualSetup_0").isVisible()
            card = item("resultCard_0")
            second_release.set()
            wait(lambda: not remote.busy and remote.rows[1]["packageCanSetup"])
            assert remote.readPhase == ""
            assert not item("packageReadStrip").isVisible()
            wait(lambda: item("resultCard_0") is not None)
            assert item("resultCard_0") == card
            assert card.property("packageDetails")
            # Filtering may recycle a delegate. Expansion follows the exact
            # package, not its visible list index or delegate instance.
            epoch = remote.viewEpoch
            before_filter = len(requests)
            root.setProperty("remoteSearch", "no-matching-package")
            wait(lambda: scroll.property("count") == 0)
            root.setProperty("remoteSearch", "second")
            wait(lambda: scroll.property("count") == 1)
            scroll.setProperty("contentY", 0.0)
            wait(lambda: item("resultCard_1") is not None and item("resultCard_1").isVisible())
            assert not item("resultCard_1").property("packageDetails")
            root.setProperty("remoteSearch", "source")
            scroll.setProperty("contentY", 0.0)
            wait(lambda: item("resultCard_0") is not None and item("resultCard_0").property("packageDetails"))
            root.setProperty("remoteSearch", "")
            wait(lambda: scroll.property("count") == 2)
            assert len(requests) == before_filter and remote.viewEpoch == epoch
            assert QMetaObject.invokeMethod(item("repositoryToolsToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            scroll.setProperty("contentY", 0.0)
            wait(lambda: item("advancedImportMapping_0") is not None and item("advancedImportMapping_0").isVisible())
            assert item("manualSetup_0").isVisible()
            selector = item("repositoryScopeSelector")
            wait(lambda: selector.isVisible())
            selector.setProperty("currentIndex", 2)
            assert QMetaObject.invokeMethod(selector, "activated", Qt.ConnectionType.DirectConnection, Q_ARG(int, 2))
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].repository_refs == ("example/source",)
            assert remote.repositoryScope.startswith("project:")
            assert remote.viewEpoch != epoch
            root.setProperty("remoteSearch", "source")
            wait(lambda: item("mobileScroll").property("count") == 1)
            item("mobileScroll").setProperty("contentY", 0.0)
            wait(lambda: item("inlinePackage_0") is not None and item("inlinePackage_0").isVisible())
            assert not item("resultCard_0").property("packageDetails")
            incomplete_mapping.set()
            assert QMetaObject.invokeMethod(item("inlinePackage_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: not remote.busy and remote.rows[0]["packageCanSetup"])
            assert remote.rows[0]["packageState"] == "unknown"
            assert QMetaObject.invokeMethod(item("inlinePackage_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: not remote.busy and requests[-1].kind == "assistant")
            assert requests[-1].plan.full_name == "example/source"
            assert requests[-1].package_setup
            assert requests[-1].view == "setup_options" and requests[-1].resume_setup
            assert remote.setupView == "setup_jobs"
            assert remote.rows[0]["setupJob"]["jobId"] == "existing-job"
            assert root.property("remoteSearch") == ""
            incomplete_mapping.clear()
            remote.clear()
            root.setProperty("page", 0)
            root.setProperty("showHomeTools", True)
            wait(lambda: item("homeBuildTasks").isVisible())
            assert QMetaObject.invokeMethod(item("homeBuildTasks"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].view == "archives" and root.property("remoteReturnPage") == 0
            remote.clear()
            root.setProperty("page", 3)
            auth._github = ""
            auth.identityChanged.emit()
            auth.changed.emit()
            assert item("appearanceButton") is not None
            assert item("appearanceGlyph").isVisible()
            workspace.setTheme("dark")
            wait(lambda: root.property("darkMode"))
            assert item("appearanceGlyph").property("themeMode") == "dark"
            workspace.setTheme("light")
            wait(lambda: not root.property("darkMode"))
            root.setProperty("page", 4)
            wait(lambda: item("activityTitle").isVisible())
            assert item("activityOpenBuilds").isVisible()
            assert not item("activityManagementGrid").isVisible()
            assert QMetaObject.invokeMethod(item("activityToolsToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("activityManagementGrid").isVisible())
            assert QMetaObject.invokeMethod(item("activityToolsToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            assert not item("activityManagementGrid").isVisible()
            assert QMetaObject.invokeMethod(item("activityOpenBuilds"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            wait(lambda: item("mobileScroll").property("count") == 50)
            root.setProperty("remoteSearch", "test-ppa")
            wait(lambda: item("mobileScroll").property("count") == 1)
            wait(lambda: item("readAction_dashboard_0") is not None)
            action = item("readAction_dashboard_0")
            assert action.isVisible() and action.isEnabled()
            wait(lambda: action.width() > 0)
            assert QMetaObject.invokeMethod(action, "clicked", Qt.ConnectionType.DirectConnection)
            # Navigation synchronously invalidates the filtered row delegate.
            # Its post-navigation state must be owned by the persistent window.
            assert root.property("remoteSearch") == ""
            wait(lambda: remote.loaded and not remote.busy and bool(remote.dashboardMetrics))
            assert [v["value"] for v in remote.dashboardMetrics] == ["12", "3", "2", "7", "—"]
            assert remote.dashboardObservedAt == metrics.observed_at
            assert remote.ppaWorkspaceName == "example/test-ppa"
            assert item("ppaWorkspaceIdentity").property("text") == "example/test-ppa"
            assert item("ppaWorkspacePackages").isVisible()
            assert item("ppaWorkspaceLinks").isVisible()
            assert item("ppaWorkspaceMore").isVisible()
            assert not remote.openPpaSection("packages", remote.revision - 1)
            assert not remote.openPpaSection("dashboard", remote.revision)
            assert item("dashboardCounters").isVisible()
            assert not item("workspaceSettings").isVisible()
            root.setWidth(820)
            wait(lambda: item("dashboardCounters").property("columns") == 3)
            assert_shell_geometry()
            root.setWidth(360)
            wait(lambda: item("dashboardCounters").property("columns") == 2)
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy)
            assert remote.dashboardMetrics == []
            wait(lambda: item("mobileScroll").property("count") == 50)
            assert [r.view for r in requests] == [
                "archives", "repositories", "repositories", "package_compare_inline", "package_compare_inline",
                "repositories", "package_compare_inline", "setup_options", "archives",
                "archives", "dashboard", "archives",
            ]
            # Leaving the root of the provider history returns to its real
            # originating main page, not an unrelated default.
            assert QMetaObject.invokeMethod(item("mobileBackButton"), "clicked", Qt.ConnectionType.DirectConnection)
            assert root.property("page") == 4
            # Real dashboard selection routes the detected team to Launchpad;
            # switching back restores the personal scope, not the team login.
            auth._launchpad = "example"
            auth.identityChanged.emit()
            auth.changed.emit()
            root.setProperty("page", 0)
            wait(lambda: any(c["owner"] == "example-lp-team" for c in remote.membershipChoices))
            wait(lambda: any(p["provider"] == "launchpad" and p["names"] == ["suite-package"] for p in remote.personalResources))
            root.setProperty("page", 3)
            combo = item("detectedMemberships")
            wait(lambda: combo is not None and combo.isVisible() and combo.property("count") >= 2)
            # Do not assume asynchronous provider completion order.
            idx = next(i+1 for i,c in enumerate(remote.membershipChoices) if c["provider"] == "launchpad")
            combo.setProperty("currentIndex", idx)
            assert QMetaObject.invokeMethod(combo, "activated", Qt.ConnectionType.DirectConnection, Q_ARG(int, idx))
            assert workspace.ownerContext["launchpad"] == "example-lp-team"
            assert workspace.account == "example"
            root.setProperty("page", 0)
            root.setProperty("showHomeTeams", True)
            wait(lambda: item("teamBuilds_example-lp-team").isVisible())
            assert QMetaObject.invokeMethod(item("teamBuilds_example-lp-team"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].value == "example-lp-team"
            assert requests[-1].lp_account == "example"
            remote.clear()
            root.setProperty("page", 0)
            assert QMetaObject.invokeMethod(item("personalOwnerContext"), "clicked", Qt.ConnectionType.DirectConnection)
            assert not workspace.ownerContext["team"]
            assert root.property("page") == 2  # Public personal collection also works without a token.
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].repository_scope == "public"
            assert requests[-1].value == "example" and not requests[-1].github_account
            assert not remote.authenticated
            auth._github = "example"
            auth.identityChanged.emit()
            auth.changed.emit()
            root.setProperty("page", 0)
            assert QMetaObject.invokeMethod(item("personalOwnerContext"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].repository_scope == "own" and requests[-1].value == "example"
            before_sort = len(requests)
            root.setProperty("packageSort", 1)
            wait(lambda: item("mobileScroll").property("visibleRows").toVariant()[0]["heading"] == "example/second")
            root.setProperty("packageSort", 2)
            wait(lambda: item("mobileScroll").property("visibleRows").toVariant()[0]["heading"] == "example/source")
            assert len(requests) == before_sort
            root.setProperty("page", 0)
            assert remote.openExactRepository("example/vdr-suite")
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].repository_scope == "exact" and remote.rows[0]["heading"] == "example/vdr-suite"
            assert workspace.selectOwnerContext("Team", "", "example-lp-team", True)
            root.setProperty("showHomeTeams", True)
            wait(lambda: item("teamPackages_example-lp-team").isVisible())
            assert QMetaObject.invokeMethod(item("teamPackages_example-lp-team"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            wait(lambda: item("compareVisiblePackages").isVisible())
            assert remote.rows[0]["teamPackage"] and remote.rows[0]["packageState"] == "unchecked"
            assert QMetaObject.invokeMethod(item("compareVisiblePackages"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: not remote.busy and remote.rows[0]["packageState"] == "unknown")
            assert requests[-1].value == "team-recipe"
            assert not remote.rows[0]["packageCanSetup"]
            request_count = len(requests)
            root.setProperty("packageFilter", "available")
            wait(lambda: item("mobileScroll").property("count") == 0)
            root.setProperty("packageFilter", "unknown")
            wait(lambda: item("mobileScroll").property("count") == 1)
            assert len(requests) == request_count
            remote.clear()
            root.setProperty("page", 0)
            root.setProperty("showHomeActivity", True)
            wait(lambda: item("homeAllOwnPackages").isVisible())
            root.setProperty("showHomeActivity", True)
            assert QMetaObject.invokeMethod(item("homeAllOwnPackages"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert not workspace.ownerContext["team"]
            assert requests[-1].value == requests[-1].package_owner == "example"
            assert remote.rows[0]["heading"] == "suite-package" and remote.rows[0]["packageDailyPpa"] == "test-ppa"
            assert remote.rows[0]["packageSourceName"] == ""
            item("mobileScroll").setProperty("contentY", 0.0)
            wait(lambda: item("packageSourceTitle_0") is not None and item("packageSourceTitle_0").property("text") == "suite-package")
            assert item("packageRecipeName_0").isVisible()
            assert item("packageRecipeName_0").property("text") in ("Recipe · GitHub source not verified", "Rezept · GitHub-Quelle nicht bestätigt")
            assert QMetaObject.invokeMethod(item("compareVisiblePackages"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: not remote.busy and remote.rows[0]["packageState"] == "available")
            assert requests[-1].value == "own-recipe" and requests[-1].package_owner == "example"
            assert remote.rows[0]["packageCanUpdate"]
            assert remote.rows[0]["packageSourceName"] == "example/source"
            item("mobileScroll").setProperty("contentY", 0.0)
            wait(lambda: item("packageSourceTitle_0") is not None and item("packageSourceTitle_0").property("text") == "source")
            assert not item("packageRecipeName_0").isVisible()
            wait(lambda: item("inlinePackage_0") is not None and item("inlinePackage_0").property("text") in ("Update", "Aktualisieren"))
            wait(lambda: item("packageUpdateStatus_0") is not None and item("packageUpdateStatus_0").isVisible())
            assert item("packageUpdateStatus_0").property("text") in ("Outdated · update available", "Veraltet · aktualisierbar")
            assert item("packageLifecycle_0") is None or not item("packageLifecycle_0").isVisible()
            assert item("packageNextStep_0").isVisible()
            assert any(word in item("packageNextStep_0").property("text") for word in ("Paketbau", "build", "Quellcode", "source code"))
            assert not item("compactSingleVersion_0").isVisible()
            assert not remote.openPackageBuild(0, remote.revision - 1, "recipe", "build/1")
            assert not remote.openPackageBuild(0, remote.revision, "recipe", "unobserved-build")
            assert item("packageSourceRelation_0") is None or not item("packageSourceRelation_0").isVisible()
            assert item("packageCommitDetails_0") is None or not item("packageCommitDetails_0").isVisible()
            assert not item("automaticSetup_0").isVisible()
            assert item("inlinePackage_0").height() >= 44
            assert item("packageRecheckGlyph_0").isVisible()
            assert item("packageRecheckGlyph_0").property("kind") == "refresh"
            assert QMetaObject.invokeMethod(item("packageDetails_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("packageCommitDetails_0") is not None and item("packageCommitDetails_0").isVisible())
            assert item("packageLifecycle_0").property("text") in ("Source build: Successfully built", "Quellpaket-Build: Erfolgreich gebaut")
            assert item("packageSourceRelation_0").property("text") in ("✓ Import current · main", "✓ Import aktuell · main")
            assert item("packageRecipeName_0").isVisible()
            assert "suite-package" in item("packageRecipeName_0").property("text")
            assert QMetaObject.invokeMethod(item("packageDetails_0"), "clicked", Qt.ConnectionType.DirectConnection)
            assert QMetaObject.invokeMethod(item("inlinePackage_0"), "clicked", Qt.ConnectionType.DirectConnection)
            dialog = root.findChild(QObject, "packageCommandDialog")
            wait(lambda: dialog is not None and dialog.property("visible"))
            assert dialog.property("action") == "package_refresh"
            assert "main" in dialog.property("targetText")
            assert all(p["owner"] != "example" for p in remote.teamResources)
            # Exercise automatic entry using the actual dashboard button,
            # without a manual compare action or live provider.
            dialog.reject()
            workspace.setAutoPackageCheck(True)
            remote.clear()
            root.setProperty("page", 0)
            root.setProperty("showHomeActivity", True)
            wait(lambda: item("homeAllOwnPackages").isVisible())
            request_count = len(requests)
            root.setProperty("showHomeActivity", True)
            assert QMetaObject.invokeMethod(item("homeAllOwnPackages"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: not remote.busy and remote.rows and remote.rows[0]["packageState"] == "available")
            assert [r.view for r in requests[request_count:]] == ["team_packages", "team_compare_inline"]
            remote.clear()
            root.setProperty("page", 0)
            request_count = len(requests)
            root.setProperty("showHomeActivity", True)
            assert QMetaObject.invokeMethod(item("homeAllOwnPackages"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            QTest.qWait(100)
            assert [r.view for r in requests[request_count:]] == ["team_packages"]
            workspace.setAutoPackageCheck(False)
            remote.clear()
            root.setProperty("page", 0)
            root.setProperty("showHomeTools", True)
            wait(lambda: item("homeEntry_example/private") is not None and item("homeEntry_example/private").isVisible())
            assert QMetaObject.invokeMethod(item("personalOwnerContext"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].repository_scope == "own" and requests[-1].github_account == "example"
            remote.clear()
            root.setProperty("page", 0)
            root.setProperty("showHomeTools", True)
            wait(lambda: item("homeEntry_example/private") is not None and item("homeEntry_example/private").isVisible())
            assert QMetaObject.invokeMethod(item("homeEntry_example/private"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert any(r.repository_scope == "exact" and r.repository_refs == ("example/private",) for r in requests)
            assert remote.rows[0]["heading"] == "example/private"
            # A four-target package must stay a single compact card until expanded.
            multiple_targets.set()
            remote.clear()
            root.setProperty("page", 0)
            root.setProperty("showHomeActivity", True)
            assert QMetaObject.invokeMethod(item("homeAllOwnPackages"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            # Cached fixture may retain the prior review; explicitly recheck this exact row.
            assert remote.comparePackage(0, remote.revision, "")
            wait(lambda: not remote.busy and len(remote.rows[0]["packageSourceStates"]) == 4)
            item("mobileScroll").setProperty("contentY", 0.0)
            wait(lambda: item("compactTargetSummary_0") is not None and item("compactTargetSummary_0").isVisible())
            assert "+1 PPA" in item("compactTargetSummary_0").property("text")
            before_matrix = len(requests)
            assert remote.rows[0]["packageState"] == "available"
            assert remote.rows[0]["packageUploadRejected"]
            assert item("quickPackageFilter_failed").property("text").endswith("(1)")
            # Simulate the cached list after the exact in-memory review is gone.
            # The flag survives; cached data must not expose a build/log action.
            assert remote.rows[0]["packageKey"] in remote._page.package_upload_rejections
            saved_reviews = dict(remote._package_reviews)
            remote._package_reviews.clear()
            try:
                remote.changed.emit()
                assert remote.rows[0]["packageCached"]
                assert remote.rows[0]["packageUploadRejected"]
                assert not remote.rows[0]["packageSourceStates"]
                root.setProperty("packageFilter", "failed")
                wait(lambda: item("mobileScroll").property("count") == 1)
                # Expired cached update remains a problem but must be checked
                # again, matching the home inventory task categories.
                from dataclasses import replace
                saved_page = remote._page
                try:
                    remote._page = replace(saved_page, package_statuses=tuple(
                        (key, state, checked, True) for key, state, checked, _ in saved_page.package_statuses))
                    remote.changed.emit()
                    root.setProperty("packageFilter", "unknown")
                    wait(lambda: item("mobileScroll").property("count") == 1)
                    root.setProperty("packageFilter", "available")
                    wait(lambda: item("mobileScroll").property("count") == 0)
                    root.setProperty("packageFilter", "failed")
                    wait(lambda: item("mobileScroll").property("count") == 1)
                finally:
                    remote._page = saved_page
            finally:
                remote._package_reviews.update(saved_reviews)
                remote.changed.emit()
                root.setProperty("packageFilter", "all")
            assert len(requests) == before_matrix
            root.setProperty("packageFilter", "failed")
            wait(lambda: item("mobileScroll").property("count") == 1)
            root.setProperty("packageFilter", "available")
            wait(lambda: item("mobileScroll").property("count") == 1)
            root.setProperty("packageFilter", "all")
            assert len(requests) == before_matrix
            assert not item("openCompatibilityMatrix").isVisible()
            assert not item("openPackagePreflight").isVisible()
            assert not item("selectPackagePreflight").isVisible()
            assert not item("openFailureGroups").isVisible()
            assert not remote.rows[0]["packageNeedsCheck"]
            assert not item("compareVisiblePackages").isVisible()
            assert QMetaObject.invokeMethod(item("repositoryToolsToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("openCompatibilityMatrix").isVisible())
            assert QMetaObject.invokeMethod(item("openCompatibilityMatrix"), "clicked", Qt.ConnectionType.DirectConnection)
            matrix_dialog = root.findChild(QObject, "compatibilityDialog")
            assert matrix_dialog is not None
            wait(lambda: matrix_dialog.property("visible"))
            # Popup content belongs to the Qt Quick overlay, not the page content tree.
            matrix_item = lambda name: find(matrix_dialog.property("contentItem"), name)
            wait(lambda: matrix_item("matrixTargets") is not None and matrix_item("matrixTargets").property("count") == 4)
            assert matrix_item("matrixResultCount").property("text").startswith("4 / 4")
            matrix_ppa = matrix_item("matrixPpaFilter")
            matrix_ppa.setProperty("currentIndex", 1)
            assert "https://" not in matrix_ppa.property("currentText")
            assert QMetaObject.invokeMethod(matrix_ppa, "activated", Qt.ConnectionType.DirectConnection, Q_ARG(int, 1))
            wait(lambda: matrix_item("matrixTargets").property("count") == 2)
            matrix_series = matrix_item("matrixSeriesFilter")
            matrix_series.setProperty("currentIndex", 1)
            assert QMetaObject.invokeMethod(matrix_series, "activated", Qt.ConnectionType.DirectConnection, Q_ARG(int, 1))
            wait(lambda: matrix_item("matrixTargets").property("count") == 1)
            assert matrix_item("matrixResultCount").property("text").startswith("1 / 4")
            assert len(requests) == before_matrix
            assert QMetaObject.invokeMethod(matrix_dialog, "close", Qt.ConnectionType.DirectConnection)
            before_preflight = len(requests)
            revision = remote.revision
            assert QMetaObject.invokeMethod(item("openPackagePreflight"), "clicked", Qt.ConnectionType.DirectConnection)
            preflight_dialog = root.findChild(QObject, "preflightDialog")
            wait(lambda: preflight_dialog.property("visible") and not remote.busy)
            preflight_item = lambda name: find(preflight_dialog.property("contentItem"), name)
            wait(lambda: preflight_item("preflightNodes").property("count") == 4)
            assert preflight_item("preflightCount").property("text").startswith("4")
            assert not remote.openPreflightTarget(0, revision - 1, "recipe")
            assert not remote.openPreflightTarget(99, revision, "builds")
            assert not remote.openPreflightBuild(0, revision, "binary", "binary/not-observed")
            wait(lambda: preflight_item("preflightGraph") is not None)
            assert QMetaObject.invokeMethod(preflight_dialog, "close", Qt.ConnectionType.DirectConnection)
            assert len(requests) == before_preflight + 1
            assert remote.revision == revision
            assert QMetaObject.invokeMethod(item("selectPackagePreflight"), "clicked", Qt.ConnectionType.DirectConnection)
            scope_dialog = root.findChild(QObject, "preflightScopeDialog")
            wait(lambda: scope_dialog.property("visible"))
            scope_item = lambda name: find(scope_dialog.property("contentItem"), name)
            wait(lambda: scope_item("preflightChoices").property("count") == 4)
            assert len(requests) == before_preflight + 1
            assert not remote.startSelectedPreflight([2], revision - 1)
            assert not remote.startSelectedPreflight([99], revision)
            scope_dialog.setProperty("selected", [2])
            wait(lambda: scope_item("runSelectedPreflight").property("enabled"))
            assert QMetaObject.invokeMethod(scope_item("runSelectedPreflight"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: preflight_dialog.property("visible") and not remote.busy)
            wait(lambda: preflight_item("preflightNodes").property("count") == 1)
            assert requests[-1].preflight_targets[0].archive == "test-daily"
            assert QMetaObject.invokeMethod(preflight_dialog, "close", Qt.ConnectionType.DirectConnection)
            assert len(requests) == before_preflight + 2
            assert remote.revision == revision
            assert QMetaObject.invokeMethod(item("repositoryToolsToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            assert item("packageTargetState_0") is None or not item("packageTargetState_0").isVisible()
            # Open actual multi-target status view without another API request.
            assert remote.openPackageTargets(0, remote.revision)
            wait(lambda: remote.isPackageStatus and item("compactPackageStatus_0") is not None)
            assert item("compactPackageStatus_0").isVisible()
            assert not item("packageRawSummary").isVisible()
            assert item("packageStatusExplanation_0").property("text") in (
                "Package build is running or queued.", "Paketbau läuft oder wartet.")
            compact = item("resultCard_0").height()
            assert QMetaObject.invokeMethod(item("packageStatusDetails_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("resultCard_0").height() > compact)
            assert QMetaObject.invokeMethod(item("packageStatusDetails_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("resultCard_0").height() <= compact + 1)
            assert remote.back()
            wait(lambda: remote.isPackageList and not remote.busy)
            assert remote.comparePackage(0, remote.revision, "")
            wait(lambda: not remote.busy and len(remote.rows[0]["packageSourceStates"]) == 4)
            card = item("resultCard_0")
            collapsed = card.height()
            assert QMetaObject.invokeMethod(item("packageDetails_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("packageCommitDetails_0") is not None and item("packageCommitDetails_0").isVisible())
            wait(lambda: card.height() > collapsed)
            assert not item("compactTargetSummary_0").isVisible()
            assert QMetaObject.invokeMethod(item("packageDetails_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("compactTargetSummary_0").isVisible())
            wait(lambda: card.height() <= collapsed + 1)
            # Same-view refresh changes action revision, not card identity.
            assert QMetaObject.invokeMethod(item("packageDetails_0"), "clicked", Qt.ConnectionType.DirectConnection)
            epoch, revision = remote.viewEpoch, remote.revision
            remote.refresh()
            wait(lambda: remote.loaded and not remote.busy)
            assert remote.viewEpoch == epoch and remote.revision > revision
            wait(lambda: item("resultCard_0") is not None and item("resultCard_0").property("packageDetails"))
            # Direct build-log action is in the page header; no scrolling to a
            # generic technical "Log" field is required. Clipboard uses actual text.
            assert remote.comparePackage(0, remote.revision, "")
            wait(lambda: not remote.busy and len(remote.rows[0]["packageSourceStates"]) == 4)
            item("mobileScroll").setProperty("contentY", 0.0)
            wait(lambda: item("packageObservedBuild_0") is not None and item("packageObservedBuild_0").isVisible())
            assert QMetaObject.invokeMethod(item("packageObservedBuild_0"), "clicked", Qt.ConnectionType.DirectConnection)
            assert remote.isBuildDetails
            wait(lambda: remote.loaded and not remote.busy)
            item("mobileScroll").setProperty("contentY", 0.0)
            wait(lambda: item("openBuildLog").isVisible())
            assert item("buildSummaryPanel").isVisible()
            assert item("buildSummaryState").property("text") in ("Failed to build", "Build fehlgeschlagen")
            assert "test-ppa" in item("buildSummaryTarget").property("text")
            assert "amd64" in item("buildSummaryTarget").property("text")
            assert item("mobileScroll").property("count") == 0
            assert not item("remoteEmptyMessage").isVisible()
            assert QMetaObject.invokeMethod(item("buildTechnicalToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("mobileScroll").property("count") > 0)
            assert QMetaObject.invokeMethod(item("buildTechnicalToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("mobileScroll").property("count") == 0)
            assert QMetaObject.invokeMethod(item("openBuildLog"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.isLog and remote.loaded and not remote.busy)
            wait(lambda: item("uploadProblemSummary").isVisible())
            summary = item("uploadProblemSummary").property("text")
            assert "tools/missing.py" in summary
            assert "Nächster Schritt:" in summary or "Next step:" in summary
            assert not item("copyBuildLog").isVisible()
            assert not item("rawBuildLog").isVisible()
            assert item("buildLogPackagingAnalysis").isVisible()
            assert QMetaObject.invokeMethod(item("uploadLogDetailsToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("copyBuildLog").isVisible())
            assert item("buildLogDiagnosis").isVisible()
            assert "(1)" in item("buildLogDiagnosis").property("text")
            assert remote.logMissingInstallCount == 1
            assert remote.logMissingInstallFiles == "tools/missing.py"
            assert remote.logFindingCount == 1
            assert item("buildLogFindings").isVisible()
            assert "L1: foo.cpp:3:9: error: missing declaration" in item("buildLogFindings").property("text")
            assert remote.logHasRepairHints
            assert not item("buildLogRepairHints").isVisible()
            assert QMetaObject.invokeMethod(item("buildLogRepairToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            assert item("buildLogRepairHints").isVisible()
            assert "debian/*.install" in item("buildLogRepairHints").property("text")
            assert "Build-Depends" in item("buildLogRepairHints").property("text")
            assert QMetaObject.invokeMethod(item("buildLogRepairToggle"), "clicked", Qt.ConnectionType.DirectConnection)
            assert not item("buildLogRepairHints").isVisible()
            assert remote.logEvidenceNeedle == "foo.cpp:3:9: error: missing declaration"
            assert item("buildLogJumpToEvidence").isVisible()
            assert QMetaObject.invokeMethod(item("buildLogJumpToEvidence"), "clicked", Qt.ConnectionType.DirectConnection)
            assert item("openOriginalBuildLog").isVisible()
            assert QMetaObject.invokeMethod(item("copyBuildLog"), "clicked", Qt.ConnectionType.DirectConnection)
            assert app.clipboard().text() == ("foo.cpp:3:9: error: missing declaration\n"
                                              "dh_install: warning: package missing files: tools/missing.py\n"
                                              "dh_install: error: missing files, aborting\n")
            assert QMetaObject.invokeMethod(item("copyBuildLogLink"), "clicked", Qt.ConnectionType.DirectConnection)
            assert app.clipboard().text() == "https://launchpad.net/example/log"
            assert item("buildLogPackagingAnalysis").isVisible()
            assert item("buildLogOptionalAI").isVisible()
            assert "AI required" in item("buildLogOptionalAI").property("text") or "KI erforderlich" in item("buildLogOptionalAI").property("text")
            assert QMetaObject.invokeMethod(item("buildLogPackagingAnalysis"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy and remote.title == "Packaging analysis")
            wait(lambda: item("copyPackagingDiff_0") is not None and item("copyPackagingDiff_0").isVisible())
            assert QMetaObject.invokeMethod(item("copyPackagingDiff_0"), "clicked", Qt.ConnectionType.DirectConnection)
            assert app.clipboard().text() == "--- a/debian/control\n+++ b/debian/control\n"
            # A home task must reach a known recipe beyond the first provider page.
            from launchpad_desktop.launchpad import PAGE_SIZE
            remote.clear()
            root.setProperty("page", 0)
            root.setProperty("showHomeActivity", True)
            wait(lambda: item("homeStatus_failed").isVisible())
            inventory_rows = tuple(DetailRow((str(i), "test-ppa"), recipe_link="loaded-" + str(i))
                                   for i in range(PAGE_SIZE + 1))
            late = inventory_rows[-1].recipe_link
            remote._membership_accounts["launchpad_preview"] = workspace.account
            remote._membership_pages["launchpad_preview"] = DetailPage(
                "Recipes", ("Recipe", "PPA"), inventory_rows, 0, True,
                package_statuses=((late, "failed", "time", True),))
            remote._membership_errors.pop("launchpad_preview", None)
            remote.membershipChanged.emit()
            request_count = len(requests)
            assert QMetaObject.invokeMethod(item("homeStatus_failed"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.homeTaskInventory and remote.loaded and not remote.busy)
            wait(lambda: item("mobileScroll").property("count") == 1)
            assert remote.rows[-1]["packageKey"] == late
            assert not remote.hasNext and remote.homeTaskInventoryPartial
            assert item("homeTaskInventoryScope").isVisible()
            assert len(requests) == request_count
            assert QMetaObject.invokeMethod(item("compareVisiblePackages"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: not remote.busy and len(requests) > request_count)
            assert [(r.view, r.value) for r in requests[request_count:]] == [("team_compare_inline", late)]
            # Leave a running batch for a completed row's existing setup
            # navigation. Only the outstanding read is cancelled; the list
            # observation survives Back without a duplicate inventory fetch.
            remote.clear()
            navigation_test.set()
            second_release.clear()
            assert remote.openRepositoryScope("shared")
            wait(lambda: remote.loaded and not remote.busy)
            assert remote.comparePackages([0, 1], remote.revision)
            wait(lambda: remote.packageProgress == "1/2" and remote.rows[0]["packageReadyDuringBatch"])
            assert remote.openAutomaticSetup(0, remote.revision)
            assert remote.readCancelling
            second_release.set()
            wait(lambda: remote.loaded and not remote.busy and remote.setupView == "setup_options")
            before_back = len(requests)
            assert remote.back()
            assert remote.loaded and remote.isPackageList and not remote.busy
            assert len(requests) == before_back
            assert remote.rows[0]["packageState"] == "unmapped"
            assert remote.rows[0]["packageCached"]
            assert not remote.rows[0]["packageCanSetup"]
            assert not remote.rows[0]["packageCanUpdate"]
            assert remote.rows[1]["packageState"] == "unchecked"
            remote.clear()
            assert workspace.addProject("Cross-owner", "example/source", "", "example/test-ppa\nother/daily")
            root.setProperty("page", 4)
            wait(lambda: item("activityProjectBuilds") is not None and item("activityProjectBuilds").isVisible())
            assert QMetaObject.invokeMethod(item("activityProjectBuilds"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.currentActivity and remote.loaded and not remote.busy)
            assert requests[-1].archives == ("example/test-ppa", "other/daily")
            assert root.property("remoteReturnPage") == 4
            assert item("currentActivityIntro").isVisible()
            assert [v["value"] for v in remote.dashboardMetrics] == ["2", "1", "0", "1", "3"]
            assert remote.applyFilter("", "Needs building")
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].filter_state == "Needs building"
            assert requests[-1].archives == ("example/test-ppa", "other/daily")
            wait(lambda: item("openFailureGroups") is not None and item("openFailureGroups").isVisible())
            assert QMetaObject.invokeMethod(item("openFailureGroups"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.failureGroupsResult.get("error") == "No current verified binary failures in the visible selection.")
            root.findChild(QObject, "failureGroupsDialog").close()
            root.setProperty("page", 4)
            wait(lambda: item("activityChainPlan") is not None and item("activityChainPlan").isVisible())
            assert QMetaObject.invokeMethod(item("activityChainPlan"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.isPackageChain and remote.loaded and not remote.busy)
            assert item("checkSavedChain").isVisible()
            assert not remote.rows
            # Provider-owner browsing is independent from login and project settings.
            original = dict(workspace.ownerContext)
            assert remote.browseProviderOwner("launchpad", "other-team", "archives")
            wait(lambda: remote.loaded and not remote.busy)
            assert remote.providerListOwner == "other-team" and remote.providerListKind == "archives"
            assert "ppa_repository_links" in remote.rows[0]["actions"]
            root.setProperty("page", 2)
            root.setProperty("remoteSearch", "test-ppa")
            wait(lambda: item("ppaMoreActions_0") is not None and item("ppaMoreActions_0").isVisible())
            assert item("readAction_dashboard_0").isVisible()
            assert item("readAction_packages_0").isVisible()
            assert item("readAction_ppa_repository_links_0") is None
            before_expand = len(requests)
            assert QMetaObject.invokeMethod(item("ppaMoreActions_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("readAction_ppa_repository_links_0") is not None and item("readAction_ppa_repository_links_0").isVisible())
            assert len(requests) == before_expand
            assert QMetaObject.invokeMethod(item("readAction_ppa_repository_links_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].value == "other-team/test-ppa"
            assert "repository_workspace" in remote.rows[0]["actions"] and "project_overview" in remote.rows[0]["actions"]
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy)
            assert remote.providerListOwner == "other-team"
            assert remote.follow(0, "dashboard", remote.revision)
            wait(lambda: remote.loaded and not remote.busy and remote.ppaWorkspaceName == "other-team/test-ppa")
            wait(lambda: item("ppaWorkspaceLinks") is not None and item("ppaWorkspaceLinks").isVisible())
            assert QMetaObject.invokeMethod(item("ppaWorkspaceLinks"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].view == "ppa_repository_links" and requests[-1].value == "other-team/test-ppa"
            assert root.property("activeMainArea") == "launchpad"
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy and remote.ppaWorkspaceName == "other-team/test-ppa")
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy and remote.providerListOwner == "other-team")
            assert QMetaObject.invokeMethod(item("providerListSwitch"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].view == "owned_projects" and requests[-1].value == "other-team"
            wait(lambda: item("projectMoreActions_0") is not None and item("projectMoreActions_0").isVisible())
            assert item("readAction_repositories_0").isVisible()
            assert item("readAction_lp_bugs_0").isVisible()
            assert item("readAction_import_create_0") is None
            before_expand = len(requests)
            assert QMetaObject.invokeMethod(item("projectMoreActions_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("readAction_import_create_0") is not None and item("readAction_import_create_0").isVisible())
            assert len(requests) == before_expand
            assert QMetaObject.invokeMethod(item("readAction_repositories_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy and remote.projectWorkspaceName == "example-project")
            assert item("projectWorkspaceIdentity").property("text") == "example-project"
            assert item("projectWorkspace_import_create").isVisible()
            assert not remote.openProjectSection("lp_bugs", remote.revision - 1)
            assert not remote.openProjectSection("repositories", remote.revision)
            assert QMetaObject.invokeMethod(item("projectWorkspace_lp_bugs"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].view == "lp_bugs" and requests[-1].value == "example-project"
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy and remote.projectWorkspaceName == "example-project")
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy and remote.providerListKind == "owned_projects")
            assert remote.providerListOwner == "other-team"
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy)
            assert remote.providerListKind == "archives"
            assert remote.browseProviderOwner("github", "other-org", "repositories")
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].value == "other-org" and not requests[-1].github_account
            assert root.property("activeMainArea") == "github"
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy and remote.providerListKind == "archives")
            assert root.property("activeMainArea") == "launchpad"
            assert workspace.account == "example" and dict(workspace.ownerContext) == original
            assert remote.browseProviderOwner("github", "example", "repositories")
            wait(lambda: remote.loaded and not remote.busy)
            assert remote.follow(0, "repository_workspace", remote.revision)
            wait(lambda: remote.loaded and not remote.busy)
            assert "repository_recipes" in remote.rows[0]["actions"]
            assert remote.repositoryTargetName == "example/source"
            root.setProperty("page", 2)
            root.setProperty("remoteSearch", "nonmatching-list-filter")
            wait(lambda: item("repositoryMoreActions_0") is not None and item("repositoryMoreActions_0").isVisible())
            assert not item("localPageFilter").isVisible()
            assert item("readAction_source_tree_0").isVisible()
            assert item("readAction_branches_0").isVisible()
            assert item("readAction_workflows_0").isVisible()
            assert item("repositoryPackagingActions_0").isVisible()
            assert item("readAction_repository_recipes_0").isVisible()
            assert item("repositoryTargetEdit").isVisible()
            for action in ("existing", "setup", "upstream", "fork_pulls", "targets"):
                assert item("guidedRepository_" + action).isVisible()
            for card, view in (("upstream", "upstreams"), ("fork_pulls", "fork_pulls")):
                assert QMetaObject.invokeMethod(item("guidedRepository_" + card), "clicked", Qt.ConnectionType.DirectConnection)
                wait(lambda: remote.loaded and not remote.busy and requests[-1].view == view)
                assert requests[-1].value == "example/source"
                assert remote.back()
                wait(lambda: remote.loaded and not remote.busy and remote.repositoryTargetName == "example/source"
                     and item("guidedRepository_" + card) is not None and item("guidedRepository_" + card).isVisible())
            assert QMetaObject.invokeMethod(item("guidedRepository_targets"), "clicked", Qt.ConnectionType.DirectConnection)
            guided_target_dialog = root.findChild(QObject, "repositoryTargetsDialog")
            assert guided_target_dialog is not None
            wait(lambda: guided_target_dialog.property("opened"))
            assert guided_target_dialog.property("repository") == "example/source"
            assert guided_target_dialog.property("seedBranch") == ""
            guided_target_dialog.close()
            assert item("readAction_pulls_closed_0") is None
            before_expand = len(requests)
            assert QMetaObject.invokeMethod(item("repositoryMoreActions_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("readAction_pulls_closed_0") is not None and item("readAction_pulls_closed_0").isVisible())
            assert item("readAction_repo_labels_0").isVisible()
            assert len(requests) == before_expand
            assert QMetaObject.invokeMethod(item("repositoryMoreActions_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: item("readAction_pulls_closed_0") is None)
            projects = remote.repositoryTargetProjects(remote.revision)
            assert projects and all(p["name"] in ("Example", "Cross-owner") for p in projects)
            target = {"mode": "package", "recipe": "source-daily", "ppa": "other/daily", "series": "noble", "branch": "main"}
            selected = projects[0]["id"]
            assert remote.saveRepositoryTargets(selected, [target], remote.revision) == ""
            assert remote.repositoryTargetProjects(remote.revision)[0]["rules"] == [target]
            assert remote.saveRepositoryTargets(selected, [], remote.revision - 1) != ""
            assert QMetaObject.invokeMethod(item("readAction_branches_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy and remote.isBranchList)
            assert remote.repositoryPolicyName == "example/source"
            assert remote.repositoryTargetName == ""
            assert remote.branchTargetName(0, remote.revision - 1) == ""
            assert remote.branchTargetName(0, remote.revision) == "feature/test"
            wait(lambda: item("branchTargetEdit_0") is not None and item("branchTargetEdit_0").isVisible())
            assert QMetaObject.invokeMethod(item("branchTargetEdit_0"), "clicked", Qt.ConnectionType.DirectConnection)
            target_dialog = root.findChild(QObject, "repositoryTargetsDialog")
            assert target_dialog is not None
            wait(lambda: target_dialog.property("opened"))
            # Popup content is reparented to the Qt Quick overlay.
            target_item = lambda name: find(target_dialog.property("contentItem"), name)
            assert target_item("repositoryTargetBranch").property("text").endswith("feature/test")
            assert QMetaObject.invokeMethod(target_item("repositoryTargetAdd"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: target_item("repositoryTargetBranchField_1") is not None)
            assert target_item("repositoryTargetBranchField_1").property("text") == "feature/test"
            assert target_item("repositoryTargetBranchField_0").property("text") == "main"
            target_dialog.close()
            assert remote.repositoryTargetProjects(remote.revision)[0]["rules"] == [target]
            assert not remote.openAutomaticSetup(0, remote.revision - 1)
            assert remote.canOpenBranchSetup
            wait(lambda: item("branchPackageSetup_0") is not None and item("branchPackageSetup_0").isVisible())
            assert QMetaObject.invokeMethod(item("branchPackageSetup_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy and remote.setupView == "setup_options")
            assert requests[-1].plan.full_name == "example/source"
            assert requests[-1].setup_preferred[2] == "feature/test"
            assert requests[-1].package_setup and not requests[-1].resume_setup
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy and remote.isBranchList)
            assert remote.branchTargetName(0, remote.revision) == "feature/test"
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy and remote.repositoryTargetName == "example/source")
            from launchpad_desktop.project_profiles import planned_ppa_targets
            assert any(r.recipe == "source-daily" for _, r in planned_ppa_targets(settings, "example", "other/daily"))
            assert QMetaObject.invokeMethod(item("guidedRepository_existing"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].view == "repository_recipes"
            assert remote.isRepositoryRecipeMapping
            assert not remote.reviewRepositoryMapping("~example/custom/+git/source", remote.revision - 1)
            wait(lambda: item("repositoryRecipeMapping") is not None and item("repositoryRecipeMapping").isVisible())
            assert QMetaObject.invokeMethod(item("repositoryRecipeMapping"), "clicked", Qt.ConnectionType.DirectConnection)
            mapping_dialog = root.findChild(QObject, "packageMappingDialog")
            wait(lambda: mapping_dialog.property("opened"))
            mapping_field = find(mapping_dialog.property("contentItem"), "packageMappingPath")
            mapping_field.setProperty("text", "~example/custom/+git/source")
            assert QMetaObject.invokeMethod(mapping_dialog, "accept", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy and requests[-1].refresh_repository == "~example/custom/+git/source")
            assert not remote.rows
            assert remote.repositoryMappingPath == "https://api.launchpad.net/devel/~example/custom/+git/source"
            if requests[-1].github_account:
                from launchpad_desktop.repository_preferences import read_association
                identity = ("example", requests[-1].github_account, "example/source")
                assert remote.rememberRepositoryMapping(remote.revision)
                assert read_association(settings, identity) == remote.repositoryMappingPath
            assert remote.reviewRepositoryMapping("", remote.revision)
            wait(lambda: remote.loaded and not remote.busy and requests[-1].refresh_repository == "")
            if requests[-1].github_account:
                assert not read_association(settings, identity)
            assert "team_package_status" in remote.rows[0]["actions"]
            wait(lambda: item("readAction_recipe_target_ppa_0") is not None and item("readAction_recipe_target_ppa_0").isVisible())
            assert QMetaObject.invokeMethod(item("readAction_recipe_target_ppa_0"), "clicked", Qt.ConnectionType.DirectConnection)
            wait(lambda: remote.loaded and not remote.busy and remote.ppaWorkspaceName == "other-team/test-ppa")
            assert requests[-1].view == "dashboard"
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy and requests[-1].view == "repository_recipes")
            assert remote.back()
            wait(lambda: remote.loaded and not remote.busy)
            assert requests[-1].view == "repository_workspace"
            root.close()
        finally:
            second_release.set()
            updates.shutdown()
            monitor.shutdown()
            remote.shutdown()
            auth.shutdown()
            engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()


if __name__ == "__main__":
    if "--scenario" in sys.argv:
        scenario()
    else:
        unittest.main()
