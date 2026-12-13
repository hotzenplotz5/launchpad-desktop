from dataclasses import replace
from threading import Event
from unittest import TestCase
from unittest.mock import patch, Mock

from launchpad_desktop.package_refresh import RefreshTarget
from launchpad_desktop.preflight import control_metadata, inspect_target, inspect_targets


class PreflightTests(TestCase):
    def setUp(self):
        self.target = RefreshTarget("owner/demo", "repo", "recipe", "daily",
            "# git-build-recipe format 0.4 deb-version {debupstream}\nlp:demo main",
            "import", "main", "a"*40, "a"*40, "archive", "noble",
            "build_available", recipe_check="base_target_confirmed")
        self.files = {
            "debian/control": ("Source: demo\nBuild-Depends: libfoo-dev (>= 2),\n libbar-dev | libbaz-dev\n\nPackage: demo-bin\nArchitecture: any\n", "100644"),
            "debian/changelog": ("demo (1.2-1) unstable; urgency=medium\n", "100644"),
            "debian/rules": ("#!/usr/bin/make -f\n", "100644"),
            "debian/source/format": ("3.0 (quilt)\n", "100644"),
            "debian/patches/series": ("fix.patch\n", "100644"),
        }

    def get(self, path, cancelled):
        if path == "/repos/owner/demo":
            return {"full_name": "owner/demo"}, False
        return {"name": "main", "commit": {"sha": "a"*40}}, False

    def tree(self):
        pinned = Mock(root="root")
        pinned._tree.side_effect = lambda sha: ({"debian": {"type": "tree", "mode": "040000", "sha": "debian"}}
            if sha == "root" else {"control": {}, "rules": {}, "changelog": {}, "patches": {}})
        pinned.read.side_effect = lambda path: self.files.get(path, (None, None))
        return pinned

    def test_saved_chain_rechecks_exact_target_and_publication_without_writes(self):
        from launchpad_desktop.preflight import (PreflightReport, project_dependency_graph,
                                                 package_chain_draft, package_chain_page)
        base = "https://api.launchpad.net/devel/~owner/+recipe/"
        provider = replace(self.target, recipe=base+"provider", name="provider")
        consumer = replace(self.target, recipe=base+"consumer", name="consumer", github="owner/consumer")
        reports = (PreflightReport(provider, (), "provider", "1", ("libdemo-dev",), (), True),
                   PreflightReport(consumer, (), "consumer", "1", ("consumer",), ("libdemo-dev",), True))
        graph = project_dependency_graph(reports)
        raw = package_chain_draft(reports, graph, 0, "Demo")
        offline = package_chain_page(raw)
        self.assertIn("ungeprüft", offline.rows[0].cells[2])
        self.assertNotIn(provider.text, raw)
        def read(owner, github, repository, recipe, cancelled):
            return (provider if recipe == provider.recipe else consumer,)
        with patch("launchpad_desktop.package_refresh.review_recipe", side_effect=read) as reviewed:
            page = package_chain_page(raw, Event())
            self.assertIn("auf Veröffentlichung warten", page.rows[1].cells[3])
            self.assertEqual(reviewed.call_count, 2)
        published = replace(provider, state="package_current", published_sha=provider.github_sha,
                            binary_publication_state="observed")
        with patch("launchpad_desktop.package_refresh.review_recipe", side_effect=[(published,), (consumer,)]):
            page = package_chain_page(raw, Event())
            self.assertEqual(page.rows[0].cells[2], "Veröffentlicht")
            self.assertNotIn("auf Veröffentlichung warten", page.rows[1].cells[3])
        with patch("launchpad_desktop.package_refresh.review_recipe", side_effect=[(replace(provider, github_sha="b"*40),), (consumer,)]):
            page = package_chain_page(raw, Event())
            self.assertEqual(page.rows[0].cells[2], "Plan geändert")

    def test_chain_step_fresh_review_and_existing_receipts(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph, package_chain_draft
        from launchpad_desktop.chain_execution import inspect_chain, execute_chain_step
        from launchpad_desktop.launchpad import RecipeChanged
        base = "https://api.launchpad.net/devel/~owner/+recipe/"
        provider = replace(self.target, recipe=base+"provider", name="provider")
        consumer = replace(self.target, recipe=base+"consumer", name="consumer", github="owner/consumer")
        reports = (PreflightReport(provider, (), "provider", "1", ("libdemo-dev",), (), True),
                   PreflightReport(consumer, (), "consumer", "1", ("consumer",), ("libdemo-dev",), True))
        raw = package_chain_draft(reports, project_dependency_graph(reports), 0, "Demo")
        cache = Mock()
        cache.load_refresh_import.return_value = None
        cache.load_refresh_build.return_value = None
        cache.list_package_setups.return_value = ()
        def read(owner, github, repository, recipe, cancelled):
            return (provider if recipe == provider.recipe else consumer,)
        with patch("launchpad_desktop.package_refresh.review_recipe", side_effect=read), \
                patch("launchpad_desktop.chain_execution.advance_refresh") as advance:
            result, _ = inspect_chain("owner", raw, Event(), cache)
            self.assertEqual([s.state for s in result.steps], ["ready", "dependency_wait"])
            with self.assertRaises(RecipeChanged):
                execute_chain_step("owner", raw, 1, "build_available", Event(), cache)
            advance.assert_not_called()
            execute_chain_step("owner", raw, 0, "build_available", Event(), cache)
            advance.assert_called_once()
            self.assertEqual(advance.call_args.kwargs["repair_phase"], "build_available")
            advance.reset_mock()
            cache.load_refresh_build.return_value = dict(outcome="unconfirmed", link="", state="", checked_at="now")
            with self.assertRaises(RecipeChanged):
                execute_chain_step("owner", raw, 0, "build_available", Event(), cache)
            advance.assert_not_called()

    def test_automatic_chain_waits_for_publication_and_dispatches_only_one_phase(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph, package_chain_draft
        from launchpad_desktop.chain_execution import automatic_chain_tick
        base = "https://api.launchpad.net/devel/~owner/+recipe/"
        provider = replace(self.target, recipe=base+"provider", name="provider")
        consumer = replace(self.target, recipe=base+"consumer", name="consumer", github="owner/consumer")
        reports = (PreflightReport(provider, (), "provider", "1", ("libdemo-dev",), (), True),
                   PreflightReport(consumer, (), "consumer", "1", ("consumer",), ("libdemo-dev",), True))
        raw = package_chain_draft(reports, project_dependency_graph(reports), 0, "Demo")
        cache = Mock()
        cache.load_refresh_import.return_value = None
        cache.load_refresh_build.return_value = None
        cache.list_package_setups.return_value = ()
        targets = {provider.recipe: provider, consumer.recipe: consumer}
        def read(owner, github, repository, recipe, cancelled):
            return (targets[recipe],)
        with patch("launchpad_desktop.package_refresh.review_recipe", side_effect=read), \
                patch("launchpad_desktop.chain_execution.advance_refresh", return_value="accepted") as advance:
            result = automatic_chain_tick("owner", raw, (), Event(), cache)
            self.assertEqual((result.phase, result.dispatched), ("dispatched", 0))
            self.assertEqual(result.attempted, ((0, "build_available"),))
            advance.assert_called_once()
            advance.reset_mock()
            repeated = automatic_chain_tick("owner", raw, result.attempted, Event(), cache)
            self.assertEqual(repeated.phase, "paused")
            advance.assert_not_called()
            targets[provider.recipe] = replace(provider, state="package_current",
                published_sha=provider.github_sha, binary_publication_state="waiting")
            waiting = automatic_chain_tick("owner", raw, result.attempted, Event(), cache)
            self.assertEqual(waiting.phase, "waiting")
            advance.assert_not_called()
            targets[provider.recipe] = replace(targets[provider.recipe], binary_publication_state="observed")
            second = automatic_chain_tick("owner", raw, result.attempted, Event(), cache)
            self.assertEqual((second.phase, second.dispatched), ("dispatched", 1))
            advance.assert_called_once()
            advance.reset_mock()
            targets[consumer.recipe] = replace(consumer, state="package_current",
                published_sha=consumer.github_sha, binary_publication_state="observed")
            self.assertEqual(automatic_chain_tick("owner", raw, second.attempted, Event(), cache).phase, "complete")
            advance.assert_not_called()

    def test_automatic_chain_does_not_dispatch_when_plan_changed(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph, package_chain_draft
        from launchpad_desktop.chain_execution import automatic_chain_tick
        target = replace(self.target, recipe="https://api.launchpad.net/devel/~owner/+recipe/demo")
        reports = (PreflightReport(target, (), "demo", "1", (), (), True),)
        raw = package_chain_draft(reports, project_dependency_graph(reports), 0, "Demo")
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(replace(target, github_sha="b"*40),)), \
                patch("launchpad_desktop.chain_execution.advance_refresh") as advance:
            self.assertEqual(automatic_chain_tick("owner", raw, (), Event(), Mock()).phase, "paused")
            advance.assert_not_called()

    def test_chain_repair_requires_exact_old_identity_and_published_new_identity(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph, package_chain_draft, _chain_steps
        from launchpad_desktop.chain_execution import propose_chain_repair
        from launchpad_desktop.package_refresh import PackagingRepair, RepairReceipt
        from launchpad_desktop.launchpad import RecipeChanged
        base = "https://api.launchpad.net/devel/~owner/+recipe/"
        provider = replace(self.target, recipe=base+"provider", name="provider")
        consumer = replace(self.target, recipe=base+"consumer", name="consumer", github="owner/consumer")
        reports = (PreflightReport(provider, (), "provider", "1", ("libdemo-dev",), (), True),
                   PreflightReport(consumer, (), "consumer", "1", ("consumer",), ("libdemo-dev",), True))
        raw = package_chain_draft(reports, project_dependency_graph(reports), 0, "Demo")
        fixed = replace(provider, github_sha="b"*40, imported_sha="b"*40,
                        published_sha="b"*40, state="package_current", binary_publication_state="observed")
        repair = PackagingRepair(provider.github, provider.branch, provider.github_sha, provider.github_sha,
            "", "", "", "id", lp_repository=provider.repository, recipe=provider.recipe, recipe_owner="owner",
            recipe_text=provider.text, import_link=provider.import_link, archive=provider.archive, series=provider.series)
        receipt = RepairReceipt(repair, fixed.github_sha)
        targets = {provider.recipe: fixed, consumer.recipe: consumer}
        def read(owner, github, repository, recipe, cancelled):
            return (targets[recipe],)
        fixed_reports = (replace(reports[0], target=fixed), reports[1])
        with patch("launchpad_desktop.package_refresh.review_recipe", side_effect=read), \
                patch("launchpad_desktop.preflight.inspect_targets", return_value=(fixed_reports, 0)) as preflight:
            with self.assertRaises(RecipeChanged):
                propose_chain_repair(raw, 0, Event(), ((receipt, "waiting", ""),))
            preflight.assert_not_called()
            wrong = RepairReceipt(replace(repair, base_sha="c"*40), fixed.github_sha)
            with self.assertRaises(RecipeChanged):
                propose_chain_repair(raw, 0, Event(), ((wrong, "published", ""),))
            preflight.assert_not_called()
            targets[provider.recipe] = replace(fixed, binary_publication_state="waiting")
            with self.assertRaises(RecipeChanged):
                propose_chain_repair(raw, 0, Event(), ((receipt, "published", ""),))
            preflight.assert_not_called()
            targets[provider.recipe] = fixed
            proposal = propose_chain_repair(raw, 0, Event(), ((receipt, "published", ""),))
            self.assertEqual(proposal.changes, ((0, "main", "a"*40, "main", "b"*40),))
            _, steps = _chain_steps(proposal.replacement)
            self.assertEqual(steps[0]["sha"], "b"*40)
            self.assertEqual(steps[1]["sha"], consumer.github_sha)
            self.assertEqual(steps[1]["needs"], [0])
            preflight.assert_called_once()
            self.assertEqual(preflight.call_args.args[0], [fixed, consumer])

    def test_chain_failure_choices_use_confirmed_failed_target_only(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph, package_chain_draft
        from launchpad_desktop.chain_execution import chain_failure_choices
        from launchpad_desktop.launchpad import RecipeChanged
        target = replace(self.target, recipe="https://api.launchpad.net/devel/~owner/+recipe/demo")
        reports = (PreflightReport(target, (), "demo", "1", (), (), True),)
        raw = package_chain_draft(reports, project_dependency_graph(reports), 0, "Demo")
        cache = Mock()
        cache.load_refresh_import.return_value = None
        cache.load_refresh_build.return_value = None
        cache.list_package_setups.return_value = ()
        failure = Mock(link="https://api.launchpad.net/devel/~owner/+recipe/demo/+build/42",
                       kind="recipe", log_url="", state="Failed to build")
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(target,)):
            with self.assertRaises(RecipeChanged):
                chain_failure_choices("owner", raw, 0, Event(), cache)
        failed = replace(target, state="failed", failed_builds=(failure,))
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(failed,)):
            self.assertEqual(chain_failure_choices("owner", raw, 0, Event(), cache),
                             ((failure.link, "recipe", "", target.recipe, failure.state),))

    def test_pinned_metadata_and_missing_patch(self):
        with patch("launchpad_desktop.preflight.PinnedTree", return_value=self.tree()):
            report = inspect_target(self.target, Event(), getter=self.get)
        self.assertTrue(report.control_verified)
        self.assertEqual(report.source, "demo")
        self.assertEqual(report.binaries, ("demo-bin",))
        self.assertEqual(report.provides, ())
        self.assertEqual(report.dependencies, ("libfoo-dev (>= 2), libbar-dev | libbaz-dev",))
        self.assertEqual(report.relationship_fields, (("build-depends", report.dependencies[0]),))
        self.assertTrue(any(s == "warning" and p == "debian/rules" for s,p,d in report.checks))
        self.assertTrue(any(s == "warning" and p == "debian/patches/fix.patch" for s,p,d in report.checks))
        self.assertTrue(any(s == "unknown" and p == "APT / architecture / build" for s,p,d in report.checks))

    def test_moved_branch_or_composed_recipe_never_reads_files(self):
        with patch("launchpad_desktop.preflight.PinnedTree") as tree:
            moved = replace(self.target, github_sha="b"*40)
            self.assertFalse(inspect_target(moved, Event(), getter=self.get).control_verified)
            composed = replace(self.target, text=self.target.text + "\nmerge upstream lp:other main")
            self.assertFalse(inspect_target(composed, Event(), getter=self.get).control_verified)
            tree.assert_not_called()

    def test_malformed_stanzas_and_partial_reads(self):
        with self.assertRaises(ValueError):
            control_metadata("Source: demo\nSource: other\n")
        with self.assertRaises(ValueError):
            control_metadata("Source: demo\n\nPackage: foo\n\nPackage: foo\n")
        def unavailable(*args):
            raise OSError("offline")
        report = inspect_target(self.target, Event(), getter=unavailable)
        self.assertFalse(report.control_verified)
        self.assertIn(("unknown", "GitHub read", "OSError"), report.checks)

    def test_limit_and_cancellation(self):
        from launchpad_desktop.launchpad import Cancelled
        with patch("launchpad_desktop.preflight.PinnedTree", return_value=self.tree()):
            reports, skipped = inspect_targets((self.target,)*3, Event(), limit=1, getter=self.get)
        self.assertEqual((len(reports), skipped), (1, 2))
        stopped = Event()
        stopped.set()
        with self.assertRaises(Cancelled):
            inspect_target(self.target, stopped, getter=self.get)


    def test_graph_orders_unique_direct_names_only_inside_exact_target_scope(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph
        def report(name, bins, deps=(), archive="archive", series="noble", version="1"):
            target = replace(self.target, github="owner/" + name, recipe=name, archive=archive, series=series)
            return PreflightReport(target, (), name, version, bins, deps, True)
        reports = (
            report("lib", ("libfoo-dev",)),
            report("app", ("app-bin",), ("libfoo-dev, other | alternative, libfoo-dev (>= 2), virtual",)),
            report("other", ("libfoo-dev",), archive="different"),
            report("unverified", ("extra",), series="resolute"),
        )
        graph = project_dependency_graph(reports)
        self.assertEqual(graph.edges, ((0, 1, "libfoo-dev"),))
        self.assertEqual(graph.layers, ((0, 2, 3), (1,)))
        self.assertTrue(any("possible version conflict" in reason for _, _, reason in graph.unresolved))
        self.assertEqual(len(graph.unresolved), 3)
        self.assertFalse(graph.cycles)

    def test_graph_preserves_cycle_and_distinguishes_downstream_blockage(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph
        reports = tuple(PreflightReport(replace(self.target, recipe=name), (), name, "1",
            (name,), (dependency,), True) for name, dependency in
            (("aa", "bb"), ("bb", "aa"), ("cc", "aa"), ("dd", "external")))
        graph = project_dependency_graph(reports)
        self.assertEqual(graph.cycles, (0, 1))
        self.assertEqual(graph.blocked, (2,))
        self.assertEqual(graph.layers, ((3,),))

    def test_graph_ambiguous_providers_do_not_create_edges(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph
        r = PreflightReport(self.target, (), "demo", "1", ("libdemo",), (), True)
        a = replace(r, target=replace(self.target, recipe="another"))
        consumer = replace(r, source="app", binaries=("app-bin",), dependencies=("libdemo",))
        graph = project_dependency_graph((r, a, consumer))
        self.assertFalse(graph.edges)
        self.assertEqual(graph.unresolved, ((2, "libdemo", "Multiple selected providers"),))


    def test_publication_candidates_versions_alternatives_and_scope(self):
        from types import SimpleNamespace
        from launchpad_desktop.preflight import PreflightReport, observe_dependency_publications
        ppa_link = "https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily"
        dep_link = "https://api.launchpad.net/devel/~other/+archive/ubuntu/libs"
        ubuntu_link = "https://api.launchpad.net/devel/ubuntu/+archive/primary"
        series = "https://api.launchpad.net/devel/ubuntu/noble"
        target = replace(self.target, archive=ppa_link, series=series)
        report = PreflightReport(target, (), "demo", "1", ("demo-bin",),
            ("libfoo-dev (>= 2) | libbar-dev, libfoo-dev (>> 9), virtual, libfoo-dev:any",), True)
        def archive(link, versions):
            a = Mock(self_link=link, private=False)
            def lookup(**kwargs):
                self.assertEqual(kwargs["status"], "Published")
                self.assertTrue(kwargs["exact_match"])
                self.assertEqual(kwargs["distro_series"], series)
                name = kwargs["binary_name"]
                return [SimpleNamespace(binary_package_name=name, archive_link=link,
                    status="Published", distro_arch_series_link=series+"/amd64",
                    binary_package_version=v, pocket="Release", component_name="main")
                    for v in versions.get(name, ())]
            a.getPublishedBinaries.side_effect = lookup
            return a
        target_archive = archive(ppa_link, {"libfoo-dev": ("1",)})
        dep_archive = archive(dep_link, {"libbar-dev": ("2",)})
        ubuntu = archive(ubuntu_link, {"libfoo-dev": ("2",)})
        lp = Mock()
        lp.distributions = {"ubuntu": SimpleNamespace(main_archive=ubuntu)}
        lp.load.side_effect = {ppa_link: target_archive, dep_link: dep_archive}.__getitem__
        reader = Mock(return_value=SimpleNamespace(link=ppa_link, processors=("amd64",),
            dependencies=((dep_link, "Release", "main", "500"),), dependencies_more=False))
        stop = Event()
        observed, repeated = observe_dependency_publications((report, report), stop,
            session_factory=lambda: lp, ppa_reader=reader)
        self.assertEqual(observed, repeated)
        by_subject = {subject: (state, detail) for state, subject, detail in observed.checks}
        state, detail = by_subject["libfoo-dev (>= 2) | libbar-dev"]
        self.assertEqual(state, "observed")
        self.assertIn(ubuntu_link, detail)
        self.assertIn(dep_link, detail)
        self.assertEqual(by_subject["libfoo-dev (>> 9)"][0], "warning")
        self.assertEqual(by_subject["virtual"][0], "unknown")
        self.assertEqual(by_subject["libfoo-dev:any"][0], "unknown")
        reader.assert_called_once_with("owner", "daily", stop) 
        self.assertEqual(target_archive.getPublishedBinaries.call_count, 3)
        limited, = observe_dependency_publications((report,), Event(),
            session_factory=lambda: lp, ppa_reader=reader, max_queries=0)
        self.assertTrue(any("budget" in detail for _, _, detail in limited.checks))
        self.assertFalse(any(state == "observed" and subject != "Publication scope"
                             for state, subject, _ in limited.checks))
        self.assertTrue(any(state == "observed" and subject == "Publication scope" and "amd64" in detail
                            for state, subject, detail in limited.checks))


    def test_virtual_declarations_are_advisory(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph
        control, mode = self.files["debian/control"]
        self.files["debian/control"] = (control + "Provides: virtual-api (= 2), virtual-tool\n", mode)
        with patch("launchpad_desktop.preflight.PinnedTree", return_value=self.tree()):
            provider = inspect_target(self.target, Event(), getter=self.get)
        self.assertEqual(provider.provides, (("demo-bin", "virtual-api", "2"),
                                              ("demo-bin", "virtual-tool", "")))
        consumer = PreflightReport(self.target, (), "app", "1", ("app-bin",),
            ("virtual-api (>= 2), virtual-tool (>= 1)",), True)
        graph = project_dependency_graph((provider, consumer))
        self.assertFalse(graph.edges)
        reasons = {term: reason for index, term, reason in graph.unresolved if index == 1}
        self.assertIn("declared version matches", reasons["virtual-api (>= 2)"])
        self.assertIn("does not satisfy", reasons["virtual-tool (>= 1)"])

    def test_publications_are_scoped_to_configured_architectures(self):
        from types import SimpleNamespace
        from launchpad_desktop.preflight import PreflightReport, observe_dependency_publications
        ppa = "https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily"
        series = "https://api.launchpad.net/devel/ubuntu/noble"
        target = replace(self.target, archive=ppa, series=series)
        report = PreflightReport(target, (), "demo", "1", ("demo-bin",),
            ("foo, foo [amd64] | bar [arm64], foo [!amd64], foo [linux-any], foo:any, foo [any-amd64], bar [!any-amd64], foo [amd64] <!nocheck>, foo <nocheck>",), True)
        archive = Mock(self_link=ppa, private=False)
        def lookup(**kwargs):
            name = kwargs["binary_name"]
            arch = {"foo": "amd64", "bar": "arm64"}[name]
            return [SimpleNamespace(binary_package_name=name, archive_link=ppa,
                status="Published", distro_arch_series_link=series+"/"+arch,
                binary_package_version="1", pocket="Release", component_name="main")]
        archive.getPublishedBinaries.side_effect = lookup
        lp = Mock()
        lp.distributions = {"ubuntu": SimpleNamespace(main_archive=archive)}
        reader = Mock(return_value=SimpleNamespace(link=ppa, processors=("amd64", "arm64"),
            dependencies=(), dependencies_more=False))
        result, = observe_dependency_publications((report,), Event(),
            session_factory=lambda: lp, ppa_reader=reader)
        checks = {subject: (state, detail) for state, subject, detail in result.checks}
        self.assertEqual(checks["foo"][0], "unknown")
        self.assertIn("arm64: No matching", checks["foo"][1])
        self.assertEqual(checks["foo [amd64] | bar [arm64]"][0], "observed")
        self.assertEqual(checks["foo [!amd64]"][0], "unknown")
        self.assertEqual(checks["foo [linux-any]"][0], "unknown")
        self.assertEqual(checks["foo:any"][0], "unknown")
        self.assertIn("Multi-Arch", checks["foo:any"][1])
        self.assertEqual(checks["foo [any-amd64]"][0], "observed")
        self.assertEqual(checks["bar [!any-amd64]"][0], "observed")
        self.assertEqual(checks["foo [amd64] <!nocheck>"][0], "unknown")
        self.assertIn("Conditional published candidates", checks["foo [amd64] <!nocheck>"][1])
        self.assertEqual(checks["foo <nocheck>"][0], "unknown")
        self.assertIn("profile-free scenario", checks["foo <nocheck>"][1])
        self.assertEqual(archive.getPublishedBinaries.call_count, 2)

    def test_architecture_wildcards_and_profile_formula(self):
        from launchpad_desktop.preflight import _applies, _literal_relation, _profile_applies
        self.assertTrue(_applies(("linux-any",), "armhf"))
        self.assertTrue(_applies(("any-arm",), "armhf"))
        self.assertFalse(_applies(("!any-arm",), "armhf"))
        self.assertTrue(_applies(("!any-arm",), "arm64"))
        self.assertIsNone(_applies(("!linux-any",), "unmapped"))
        self.assertIsNone(_applies(("any-linux-any",), "amd64"))
        relation = _literal_relation("foo:any (>= 2) [linux-any] <cross !nocheck> <stage1>")
        self.assertEqual(relation[4], "any")
        self.assertTrue(_profile_applies(relation[5], {"cross"}))
        self.assertTrue(_profile_applies(relation[5], {"stage1", "nocheck"}))
        self.assertFalse(_profile_applies(relation[5], {"cross", "nocheck"}))
        self.assertIsNone(_literal_relation("foo [amd64 !arm64]"))


    def test_separate_packaging_pinned_component_and_import(self):
        from types import SimpleNamespace
        api = "https://api.launchpad.net/devel/"
        target = replace(self.target, repository=api+"~owner/demo/+git/base",
            recipe=api+"~owner/+recipe/demo", import_link=api+"code-imports/1",
            text=self.target.text + "\nnest-part packaging lp:pack debian debian main")
        root = SimpleNamespace(self_link=target.repository, code_import_link=target.import_link,
            unique_name="demo", default_branch="refs/heads/main")
        recipe = SimpleNamespace(self_link=target.recipe, base_git_repository_link=target.repository,
            recipe_text=target.text, daily_build_archive_link=target.archive, distroseries=(target.series,))
        component = Mock(self_link=api+"~owner/demo/+git/pack", unique_name="pack",
            git_identity="", git_https_url="", code_import_link=api+"code-imports/2")
        component.getRefByPath.return_value = SimpleNamespace(commit_sha1="c"*40)
        entry = SimpleNamespace(url="https://github.com/owner/pack.git",
            git_repository_link=component.self_link, review_status="Reviewed")
        lp = Mock()
        lp.load.side_effect = {target.recipe: recipe, target.repository: root, component.code_import_link: entry}.__getitem__
        lp.git_repositories.getByPath.return_value = component
        base_tree = Mock(root="root")
        base_tree._tree.return_value = {}
        packaging_tree = self.tree()
        def getter(path, cancelled):
            if path == "/repos/owner/pack":
                return {"full_name": "owner/pack"}, False
            if path == "/repos/owner/pack/branches/main":
                return {"name": "main", "commit": {"sha": "b"*40}}, False
            return self.get(path, cancelled)
        with patch("launchpad_desktop.preflight.PinnedTree", side_effect=[base_tree, packaging_tree]) as trees:
            report = inspect_target(target, Event(), getter=getter, session_factory=lambda: lp)
        self.assertTrue(report.control_verified)
        self.assertEqual(report.binaries, ("demo-bin",))
        self.assertEqual(trees.call_args_list[1].args[:2], ("/repos/owner/pack", "b"*40))
        self.assertIn(("warning", "Packaging import", "c"*40), report.checks)
        base_tree.read.assert_not_called()
        many = replace(target, text=target.text + "\nnest sources lp:pack vendor main")
        recipe.recipe_text = many.text
        with patch("launchpad_desktop.preflight.PinnedTree", side_effect=[base_tree, packaging_tree]) as trees:
            report = inspect_target(many, Event(), getter=getter, session_factory=lambda: lp)
        self.assertTrue(report.control_verified)
        self.assertEqual(trees.call_count, 2)
        self.assertTrue(any(subject == "Component HEAD" for _, subject, _ in report.checks))
        base_tree._tree.return_value = {"vendor": {"type": "tree"}}
        with patch("launchpad_desktop.preflight.PinnedTree", return_value=base_tree) as trees:
            self.assertFalse(inspect_target(many, Event(), getter=getter, session_factory=lambda: lp).control_verified)
        trees.assert_called_once()
        base_tree._tree.return_value = {}
        recipe.recipe_text = target.text
        recipe.recipe_text += "\nmerge other lp:other main"
        with patch("launchpad_desktop.preflight.PinnedTree", return_value=base_tree) as trees:
            report = inspect_target(target, Event(), getter=getter, session_factory=lambda: lp)
        self.assertFalse(report.control_verified)
        trees.assert_called_once()
        base_tree._tree.return_value = {"debian": {"type": "tree"}}
        with patch("launchpad_desktop.preflight.PinnedTree", return_value=base_tree):
            report = inspect_target(target, Event(), getter=getter, session_factory=lambda: lp)
        self.assertIn("already contains", dict((subject, detail) for _, subject, detail in report.checks)["Recipe composition"])


class CompositionShapeTests(TestCase):
    def test_only_disjoint_flat_components(self):
        from launchpad_desktop.preflight import _composition
        base = ["lp:base main"]
        self.assertEqual(len(_composition(base + ["nest lib lp:lib vendor main",
            "nest-part docs lp:docs doc manuals main"])), 2)
        for extra in ([" nest lib lp:lib vendor main"], ["merge lib lp:lib main"],
                ["nest lib lp:lib debian main"], ["nest lib lp:lib vendor/main main"],
                ["nest lib lp:lib vendor main", "nest lib2 lp:lib VENDOR main"],
                ["nest-part lib lp:lib ../doc vendor main"]):
            self.assertIsNone(_composition(base + extra))


class PublishedProvidesTests(TestCase):
    def test_selected_virtual_provider_uses_actual_binary_control_not_declaration(self):
        from types import SimpleNamespace
        from launchpad_desktop.preflight import PreflightReport, observe_dependency_publications
        ppa = "https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily"
        series = "https://api.launchpad.net/devel/ubuntu/noble"
        target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "text", "import", "main",
                               "a"*40, "a"*40, ppa, series, "available", recipe_check="base_target_confirmed")
        provider = PreflightReport(target, (), "demo", "1", ("demo-bin",), (), True,
                                   (("demo-bin", "virtual-api", "9"),))
        consumer = PreflightReport(target, (), "app", "1", ("app-bin",),
                                   ("virtual-api (>= 2), virtual-api (>= 3), demo-bin:any",), True)
        published = SimpleNamespace(binary_package_name="demo-bin", archive_link=ppa,
            self_link=ppa+"/+binarypub/1", status="Published", distro_arch_series_link=series+"/amd64",
            architecture_specific=True, binary_package_version="1", pocket="Release", component_name="main")
        archive = Mock(self_link=ppa, private=False)
        archive.getPublishedBinaries.side_effect = lambda **kw: [published] if kw["binary_name"] == "demo-bin" else []
        lp = Mock()
        lp.distributions = {"ubuntu": SimpleNamespace(main_archive=archive)}
        reader = Mock(return_value=SimpleNamespace(link=ppa, processors=("amd64",), dependencies=(), dependencies_more=False))
        raw = "Package: demo-bin\nVersion: 1\nArchitecture: amd64\nProvides: virtual-api (= 2)\nMulti-Arch: allowed\n"
        with patch("launchpad_desktop.publication_chain.read_published_binary_control", return_value=(raw, "b"*64)) as binary:
            _, result = observe_dependency_publications((provider, consumer), Event(), session_factory=lambda: lp, ppa_reader=reader)
            binary.assert_called_once()
        checks = {subject: (state, detail) for state, subject, detail in result.checks}
        self.assertEqual(checks["virtual-api (>= 2)"][0], "observed")
        self.assertIn("Provides: virtual-api (= 2)", checks["virtual-api (>= 2)"][1])
        self.assertIn(published.self_link, checks["virtual-api (>= 2)"][1])
        self.assertNotEqual(checks["virtual-api (>= 3)"][0], "observed")
        self.assertEqual(checks["demo-bin:any"][0], "observed")
        self.assertEqual(archive.getPublishedBinaries.call_count, 2)
        with patch("launchpad_desktop.publication_chain.read_published_binary_control", return_value=(raw.replace("Version: 1", "Version: 9"), "b"*64)):
            _, result = observe_dependency_publications((provider, consumer), Event(), session_factory=lambda: lp, ppa_reader=reader)
        checks = {subject: (state, detail) for state, subject, detail in result.checks}
        self.assertEqual(checks["Publication scope"], ("observed", "Configured architectures: amd64"))
        for subject in ("virtual-api (>= 2)", "virtual-api (>= 3)", "demo-bin:any"):
            self.assertEqual(checks[subject][0], "unknown", subject)
        self.assertFalse(any(state == "observed" and subject != "Publication scope"
                             for state, subject, _ in result.checks))


class BuildRelationshipScopeTests(TestCase):
    def test_conflicts_and_target_specific_fields_are_not_graph_edges(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph
        ppa = "https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily"
        series = "https://api.launchpad.net/devel/ubuntu/noble"
        target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "text", "import", "main",
                               "a"*40, "a"*40, ppa, series, "available", recipe_check="base_target_confirmed")
        lib = PreflightReport(target, (), "lib", "1", ("libfoo", "libbar"), (), True)
        app = PreflightReport(replace(target, recipe="app"), (), "app", "1", ("app-bin",),
            ("libfoo", "libbar"), True, relationship_fields=(
                ("build-depends", "libfoo"), ("build-depends-indep", "libbar"),
                ("build-conflicts-arch", "libfoo")))
        graph = project_dependency_graph((lib, app))
        self.assertEqual(graph.edges, ((0, 1, "libfoo"),))
        self.assertTrue(any(term == "libbar" and "build-depends-indep" in reason for _, term, reason in graph.unresolved))
        self.assertTrue(any(term == "Build-Conflicts: libfoo" for _, term, _ in graph.unresolved))

    def test_conflict_observation_and_fallback_keep_scope_and_reuse_reads(self):
        from types import SimpleNamespace as NS
        from launchpad_desktop.preflight import PreflightReport, observe_dependency_publications
        ppa = "https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily"
        series = "https://api.launchpad.net/devel/ubuntu/noble"
        target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "text", "import", "main",
                               "a"*40, "a"*40, ppa, series, "available", recipe_check="base_target_confirmed")
        report = PreflightReport(target, (), "demo", "1", ("demo-bin",),
            ("missing | libfoo", "libfoo"), True, relationship_fields=(
                ("build-depends", "missing | libfoo"), ("build-depends-indep", "libfoo"),
                ("build-conflicts-arch", "libfoo (>= 2), absent, libfoo | other")))
        published = NS(binary_package_name="libfoo", archive_link=ppa, self_link=ppa+"/+binarypub/1",
            status="Published", distro_arch_series_link=series+"/amd64",
            architecture_specific=True, binary_package_version="2", pocket="Release", component_name="main")
        archive = Mock(self_link=ppa, private=False)
        archive.getPublishedBinaries.side_effect = lambda **kw: [published] if kw["binary_name"] == "libfoo" else []
        lp = Mock()
        lp.distributions = {"ubuntu": NS(main_archive=archive)}
        reader = Mock(return_value=NS(link=ppa, processors=("amd64",), dependencies=(), dependencies_more=False))
        result, = observe_dependency_publications((report,), Event(), session_factory=lambda: lp, ppa_reader=reader)
        checks = {subject: (state, detail) for state, subject, detail in result.checks}
        self.assertEqual(checks["missing | libfoo"][0], "observed")
        self.assertIn("Only a later alternative", checks["missing | libfoo"][1])
        self.assertIn(published.self_link, checks["libfoo"][1])
        self.assertIn("build-depends-indep", checks["libfoo"][1])
        self.assertEqual(checks["Build-Conflicts: libfoo (>= 2)"][0], "warning")
        self.assertIn("not proof it is installed", checks["Build-Conflicts: libfoo (>= 2)"][1])
        self.assertEqual(checks["Build-Conflicts: absent"][0], "unknown")
        self.assertEqual(checks["Build-Conflicts: libfoo | other"][0], "unknown")
        self.assertEqual(archive.getPublishedBinaries.call_count, 3)


    def test_foreign_binary_is_conditional_not_target_arch_publication(self):
        from types import SimpleNamespace as NS
        from launchpad_desktop.preflight import PreflightReport, observe_dependency_publications
        ppa = "https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily"
        series = "https://api.launchpad.net/devel/ubuntu/noble"
        target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "text", "import", "main",
                               "a"*40, "a"*40, ppa, series, "available", recipe_check="base_target_confirmed")
        report = PreflightReport(target, (), "demo", "1", ("demo-bin",),
                                 ("tool, tool [arm64]",), True)
        published = NS(binary_package_name="tool", archive_link=ppa, self_link=ppa+"/+binarypub/1",
            status="Published", distro_arch_series_link=series+"/amd64",
            architecture_specific=True, binary_package_version="1", pocket="Release", component_name="main")
        archive = Mock(self_link=ppa, private=False)
        archive.getPublishedBinaries.return_value = [published]
        lp = Mock()
        lp.distributions = {"ubuntu": NS(main_archive=archive)}
        reader = Mock(return_value=NS(link=ppa, processors=("amd64", "arm64"), dependencies=(), dependencies_more=False))
        raw = "Package: tool\nVersion: 1\nArchitecture: amd64\nMulti-Arch: foreign\n"
        with patch("launchpad_desktop.publication_chain.read_published_binary_control", return_value=(raw, "b"*64)) as binary:
            result, = observe_dependency_publications((report,), Event(), session_factory=lambda: lp, ppa_reader=reader)
            binary.assert_called_once()
        checks = {subject: (state, detail) for state, subject, detail in result.checks}
        self.assertEqual(checks["tool"][0], "unknown")
        self.assertEqual(checks["tool [arm64]"][0], "unknown")
        self.assertIn("Multi-Arch: foreign", checks["tool [arm64]"][1])
        self.assertIn("Conditional published candidates", checks["tool [arm64]"][1])
        self.assertNotIn("Matching published binary candidates", checks["tool [arm64]"][1])
        self.assertEqual(archive.getPublishedBinaries.call_count, 1)
        with patch("launchpad_desktop.publication_chain.read_published_binary_control", return_value=(raw.replace("foreign", "same"), "b"*64)):
            result, = observe_dependency_publications((report,), Event(), session_factory=lambda: lp, ppa_reader=reader)
        self.assertFalse(any("Conditional published candidates" in detail for _, _, detail in result.checks))


class PreflightRateLimitTests(TestCase):
    def test_public_read_rate_limit_distinct_from_access_denied(self):
        from urllib.error import HTTPError
        from launchpad_desktop.preflight import _reason
        self.assertIn("rate limit", _reason(HTTPError("https://api.github.com/", 403, "", {"X-RateLimit-Remaining": "0"}, None)))
        self.assertEqual(_reason(HTTPError("https://api.github.com/", 403, "", {}, None)), "HTTP 403")
        self.assertIn("rate limit", _reason(HTTPError("https://api.github.com/", 429, "", {}, None)))


class PreflightFindingsTests(TestCase):
    def test_counts_are_per_target_not_build_success(self):
        from launchpad_desktop.preflight import PreflightReport, project_dependency_graph, preflight_findings
        target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "", "import", "main",
                               "head", "head", "ppa", "noble", "available",
                               recipe_check="base_target_confirmed")
        report = PreflightReport(target, (("observed", "control", "read"), ("warning", "rules", "mode"),
                                          ("unknown", "APT", "not resolved")),
                                 "demo", "1", ("demo",), ("external",), True)
        graph = project_dependency_graph((report,))
        self.assertEqual(preflight_findings(report, graph, 0),
                         {"observed": 1, "warnings": 1, "unknown": 1, "unresolved": 1})
