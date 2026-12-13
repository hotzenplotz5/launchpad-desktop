from dataclasses import replace
from types import SimpleNamespace
from threading import Event
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from launchpad_desktop.package_refresh import (RefreshTarget, RefreshRow, advance_refresh, recipe_branch, _build_state, comparison_from_page, refresh_page, _checkout_prefix, _last_built_sha, _built_cache)
from launchpad_desktop.launchpad import DetailPage, DetailRow
from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed
from launchpad_desktop.cache import Cache
from launchpad_desktop.publication_chain import PublishedSourceEvidence


class RepairFollowupTests(unittest.TestCase):
    def setUp(self):
        from launchpad_desktop.package_refresh import PackagingRepair, RepairReceipt
        self.repair = PackagingRepair("owner/demo", "stable", "a"*40, "b"*40, "old", "new", "diff", "id",
                                      "repo", "recipe", "team", "text", "import", "ppa", "series")
        self.receipt = RepairReceipt(self.repair, "c"*40)
        self.target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "text", "import", "stable",
                                    self.receipt.commit, "b"*40, "ppa", "series", "import_available")
        self.cancel = Event()

    def page(self, target):
        from launchpad_desktop.package_refresh import repair_followup_page
        observed = DetailPage("package", (), (RefreshRow(("demo",), reviewed=target),), 0, False)
        with patch("launchpad_desktop.package_refresh.refresh_page", return_value=observed) as read:
            result = repair_followup_page(self.receipt, self.cancel)
            read.assert_called_once_with("team", ("repo", "owner/demo"), self.cancel, "recipe", cache=None)
            return result

    def test_only_exact_target_and_commit_offer_action(self):
        from launchpad_desktop.package_refresh import RepairFollowupRow
        row = next(r for r in self.page(self.target).rows if isinstance(r, RepairFollowupRow))
        self.assertEqual(row.receipt, self.receipt)
        self.assertEqual(row.reviewed, self.target)
        for t in (replace(self.target, github_sha="d"*40), replace(self.target, series="other"),
                  replace(self.target, text="changed"), replace(self.target, archive="other"),
                  replace(self.target, state="building"), replace(self.target, state="import_waiting"),
                  replace(self.target, state="build_available", build_receipt=("unconfirmed", "", "", ""))):
            self.assertFalse(any(isinstance(r, RepairFollowupRow) for r in self.page(t).rows))

    def test_publication_not_recipe_success_defines_result(self):
        t = replace(self.target, state="package_current", imported_sha=self.receipt.commit,
                    published_sha=self.receipt.commit, binary_build_state="built", binary_publication_state="observed")
        def result(t):
            return next(r.cells[1] for r in self.page(t).rows if r.cells[0] == "Repair result")
        self.assertIn("Published binary packages confirmed", result(t))
        for incomplete in (replace(t, binary_publication_state="unknown"), replace(t, published_sha="b"*40),
                           replace(t, binary_build_state="building"), replace(t, imported_sha="b"*40)):
            self.assertIn("Not yet confirmed", result(incomplete))

    def test_repair_progress_never_equates_accepted_build_with_publication(self):
        from launchpad_desktop.package_refresh import repair_progress
        t = replace(self.target, imported_sha=self.receipt.commit, state="building",
                    build_receipt=("accepted", "recipebuild", "Needs building", "date"),
                    requested_build_state="Needs building", published_sha="b"*40,
                    binary_build_state="built", binary_publication_state="observed")
        rows, summary = repair_progress(self.receipt, self.page(t))
        self.assertIn("freien Buildserver", summary)
        self.assertEqual([state for state, _ in rows], ["done", "done", "done", "active", "pending"])
        t = replace(t, state="package_current", published_sha=self.receipt.commit,
                    binary_publication_state="waiting")
        rows, summary = repair_progress(self.receipt, self.page(t))
        self.assertEqual(rows[-1][0], "active")
        self.assertNotIn("Reparatur erfolgreich", summary)
        t = replace(t, binary_publication_state="observed")
        rows, summary = repair_progress(self.receipt, self.page(t))
        self.assertEqual(rows[-1][0], "done")
        self.assertIn("Reparatur erfolgreich", summary)
        uncertain = replace(self.target, build_receipt=("unconfirmed", "", "", "date"))
        rows, summary = repair_progress(self.receipt, self.page(uncertain))
        self.assertIn("unknown", [state for state, _ in rows])
        self.assertIn("ohne ihn erneut zu senden", summary)
        rows, summary = repair_progress(self.receipt, self.page(replace(t, github_sha="d"*40)))
        self.assertNotIn("Reparatur erfolgreich", summary)

    def test_explicit_followup_reuses_refresh_and_existing_receipt(self):
        from launchpad_desktop.package_refresh import RepairFollowupRow, advance_repair_followup
        row = next(r for r in self.page(self.target).rows if isinstance(r, RepairFollowupRow))
        with patch("launchpad_desktop.package_refresh.advance_refresh", return_value="requested") as write:
            self.assertEqual(advance_repair_followup("alice", row, self.cancel), "requested")
            write.assert_called_once_with("alice", self.target, self.cancel, cache=None, owner="team")
        with patch("launchpad_desktop.package_refresh._read_build_receipt", return_value=(("unconfirmed", "", "", ""), "")), \
             patch("launchpad_desktop.package_refresh.advance_refresh") as write:
            self.assertIn("unconfirmed", advance_repair_followup("alice", row, self.cancel))
            write.assert_not_called()
        with patch("launchpad_desktop.package_refresh.advance_refresh") as write:
            with self.assertRaises(RecipeChanged):
                advance_repair_followup("alice", replace(row, reviewed=replace(self.target, github_sha="d"*40)), self.cancel)
            write.assert_not_called()


    def test_auto_cycle_dispatches_import_and_build_once(self):
        from launchpad_desktop.package_refresh import (RepairCycle, advance_repair_cycle,
            RepairFollowupRow)
        receipt = replace(self.receipt, repair=replace(self.repair, auto_followup=True))
        cycle = RepairCycle(receipt)
        import_page = self.page(self.target)
        build_page = self.page(replace(self.target, imported_sha=self.receipt.commit, state="build_available"))
        with patch("launchpad_desktop.package_refresh.repair_followup_page", side_effect=(
                import_page, build_page, build_page)), \
             patch("launchpad_desktop.package_refresh.advance_repair_followup", return_value="sent") as send:
            first = advance_repair_cycle("alice", cycle, self.cancel)
            self.assertTrue(first.cycle.import_dispatched)
            self.assertFalse(first.cycle.build_dispatched)
            second = advance_repair_cycle("alice", first.cycle, self.cancel)
            self.assertTrue(second.cycle.build_dispatched)
            third = advance_repair_cycle("alice", second.cycle, self.cancel)
            self.assertEqual(third.phase, "stopped")
            self.assertEqual(send.call_count, 2)
            self.assertTrue(all(call.kwargs["automatic"] for call in send.call_args_list))

    def test_auto_cycle_stops_on_budget_and_unconfirmed_user_action(self):
        from launchpad_desktop.package_refresh import RepairCycle, advance_repair_cycle, MAX_REPAIR_CHECKS
        with patch("launchpad_desktop.package_refresh.repair_followup_page") as read:
            self.assertEqual(advance_repair_cycle("alice", RepairCycle(self.receipt), self.cancel).phase, "stopped")
            receipt = replace(self.receipt, repair=replace(self.repair, auto_followup=True))
            self.assertEqual(advance_repair_cycle("alice", RepairCycle(receipt, checks=MAX_REPAIR_CHECKS),
                                                  self.cancel).phase, "stopped")
            read.assert_not_called()

    def test_only_new_failure_can_continue_repair(self):
        from launchpad_desktop.build_management import FailedBuild
        old = FailedBuild("binary", "old", "log", "Failed to build", "amd64")
        target = replace(self.target, state="failed", failed_builds=(old,),
                         binary_build_state="failed", published_sha="b"*40)
        self.assertEqual(self.page(target).new_failures, ())
        result = self.page(replace(target, published_sha=self.receipt.commit))
        self.assertEqual(result.phase, "failed")
        self.assertEqual(result.new_failures, (old,))


class PackagingAnalysisTests(unittest.TestCase):
    def test_exact_binary_source_is_inspected_without_recipe(self):
        from launchpad_desktop.launchpad import LogPreview, missing_install_files, build_log_findings
        from launchpad_desktop.package_refresh import analyze_failed_packaging
        api = "https://api.launchpad.net/devel/"
        link, archive_link, series = api + "build", api + "archive", api + "ubuntu/noble"
        log = "https://launchpad.net/log"
        raw = ("dh_install: warning: vdr-plugin-demo missing files: tools/helper.py\n"
               "dh_install: error: missing files, aborting\n")
        build = SimpleNamespace(source_package_name="demo", source_package_version="1",
                                distro_series_link=series)
        details = SimpleNamespace(log_url=log, state="Failed to build", series="noble",
                                  architecture="amd64", archive=archive_link, web_link=link)
        source = SimpleNamespace(self_link=api + "source", source_package_name="demo",
                                 source_package_version="1", distro_series_link=series,
                                 archive_link=archive_link, getBuilds=lambda: [SimpleNamespace(self_link=link)])
        archive = SimpleNamespace(self_link=archive_link, getPublishedSources=lambda **kwargs: [source])
        lp = SimpleNamespace(load={link: build, archive_link: archive}.__getitem__)
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), \
             patch("launchpad_desktop.build_management._details", return_value=details), \
             patch("launchpad_desktop.publication_chain.reconstruct_published_source", return_value=None), \
             patch("launchpad_desktop.publication_chain.read_source_packaging",
                   return_value={"debian/vdr-plugin-demo.install": "tools/helper.py usr/bin\n"}) as read, \
             patch("launchpad_desktop.package_refresh._package_github_get") as github:
            preview = LogPreview(raw, False, missing_install_files(raw), build_log_findings(raw))
            page = analyze_failed_packaging(link, "binary", log, preview, "", Event())
            read.assert_called_once()
            self.assertIs(read.call_args.args[0], source)
            self.assertTrue(any(r.cells[0] == "Published install manifest evidence" and
                                "tools/helper.py" in r.cells[1] for r in page.rows))
            self.assertFalse(any(r.cells[0] == "Reviewed repair target" for r in page.rows))
            archive.getPublishedSources = lambda **kwargs: [source, source]
            read.reset_mock()
            page = analyze_failed_packaging(link, "binary", log, preview, "", Event())
            read.assert_not_called()
            self.assertTrue(any("No unique matching" in r.cells[1] for r in page.rows))
            github.assert_not_called()

    def test_verified_reconstruction_projects_patch_state_and_integrity_failure(self):
        from launchpad_desktop.launchpad import LogPreview, missing_install_files, build_log_findings
        from launchpad_desktop.package_refresh import analyze_failed_packaging
        from launchpad_desktop.publication_chain import ReconstructedSource, SourceIntegrityError
        api = "https://api.launchpad.net/devel/"
        link, archive_link, series = api + "build", api + "archive", api + "ubuntu/noble"
        log = "https://launchpad.net/log"
        raw = ("dh_install: warning: vdr-plugin-demo missing files: tools/helper.py\n"
               "dh_install: error: missing files, aborting\n")
        build = SimpleNamespace(source_package_name="demo", source_package_version="1",
                                distro_series_link=series)
        details = SimpleNamespace(log_url=log, state="Failed to build", series="noble",
                                  architecture="amd64", archive=archive_link, web_link=link)
        source = SimpleNamespace(self_link=api + "source", source_package_version="1")
        lp = SimpleNamespace(load=lambda link: build)
        result = ReconstructedSource("3.0 (quilt)", ("demo.orig.tar.gz", "demo.debian.tar.gz"),
                                    {}, {"tools/helper.py": "no literal entry in reconstructed archive tree"}, 3,
                                    "exact", "Exact text replay", ("fix.patch",),
                                    {"tools/helper.py": "created\n"}, {"tools/helper.py": "file"})
        preview = LogPreview(raw, False, missing_install_files(raw), build_log_findings(raw))
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), \
             patch("launchpad_desktop.build_management._details", return_value=details), \
             patch("launchpad_desktop.package_refresh._matching_binary_source", return_value=source), \
             patch("launchpad_desktop.publication_chain.reconstruct_published_source", return_value=result) as reconstruct, \
             patch("launchpad_desktop.publication_chain.read_source_packaging") as fallback:
            page = analyze_failed_packaging(link, "binary", log, preview, "", Event())
            self.assertTrue(any(r.cells[0] == "Source archive integrity" and
                                "SHA-256" in r.cells[1] for r in page.rows))
            self.assertTrue(any(r.cells[0] == "Quilt replay" and "fix.patch" in r.cells[1] for r in page.rows))
            self.assertTrue(any(r.cells[0] == "Patched source file" and
                                "changed by Quilt" in r.cells[1] for r in page.rows))
            reconstruct.side_effect = SourceIntegrityError("test checksum mismatch")
            page = analyze_failed_packaging(link, "binary", log, preview, "", Event())
            self.assertTrue(any(r.cells[0] == "Source archive integrity" and
                                "Mismatch" in r.cells[1] for r in page.rows))
            self.assertFalse(any(r.cells[0] == "Patched source file" for r in page.rows))
            fallback.assert_not_called()


    def test_exact_missing_linker_library_can_propose_dependency(self):
        from launchpad_desktop.launchpad import LogPreview, build_log_findings
        from launchpad_desktop.package_refresh import propose_control_diff
        control = "Source: demo\nBuild-Depends: debhelper-compat (= 13)\n"
        raw = ("/usr/bin/ld: cannot find -lssl: No such file or directory\n"
               "/usr/bin/ld: cannot find -lcrypto: No such file or directory\n"
               "/usr/bin/ld: cannot find -lz: No such file or directory\n")
        preview = LogPreview(raw, False, findings=build_log_findings(raw))
        diff, evidence = propose_control_diff(preview, control)
        self.assertEqual(evidence, ((1, "-lssl", "libssl-dev"), (3, "-lz", "zlib1g-dev")))
        self.assertIn("+Build-Depends: debhelper-compat (= 13), libssl-dev, zlib1g-dev\n", diff)
        for raw in ("/usr/bin/ld: undefined reference to SSL_new",
                    "/usr/bin/ld: cannot find -lunknown: No such file or directory",
                    "/usr/bin/ld: warning: cannot find -lz"):
            p = LogPreview(raw, False, findings=build_log_findings(raw))
            self.assertEqual(propose_control_diff(p, control), ("", ()))
        self.assertEqual(propose_control_diff(preview, control.replace("debhelper-compat (= 13)",
                         "libssl-dev, zlib1g-dev")), ("", ()))

    def test_install_manifest_evidence_distinguishes_base_and_assembled_source(self):
        from launchpad_desktop.launchpad import LogPreview, missing_install_files
        from launchpad_desktop.package_refresh import _diagnostic_paths, _packaging_evidence
        raw = ("dh_install: warning: vdr-plugin-demo missing files: tools/one.py\n"
               "dh_install: warning: vdr-plugin-demo missing files: tools/two.sh\n"
               "dh_install: warning: vdr-plugin-demo missing files: ../outside\n"
               "dh_install: error: missing files, aborting\n")
        p = LogPreview(raw, False, missing_install_files(raw))
        self.assertEqual(_diagnostic_paths(p), ("debian/vdr-plugin-demo.install", "debian/install",
                                                "tools/one.py", "tools/two.sh"))
        rows = _packaging_evidence(p, {
            "debian/vdr-plugin-demo.install": "# tools/one.py\n./tools/one.py usr/bin\n",
            "debian/install": "tools/two.sh\n", "tools/one.py": "script\n"}, {"tools/two.sh"})
        self.assertEqual(len(rows), 2)
        self.assertIn("present in base checkout", rows[0][1])
        self.assertIn("debian/vdr-plugin-demo.install:2:", rows[0][1])
        self.assertIn("HTTP 404", rows[1][1])
        self.assertIn("debian/install:1:", rows[1][1])
        self.assertEqual(rows[1][2], "debian/install")
        self.assertNotIn("outside", str(rows))
        warning_only = LogPreview(raw.split("dh_install: error:")[0], False)
        self.assertEqual(_packaging_evidence(warning_only, {}, set()), ())

    def test_quilt_abi_and_changelog_evidence_preserves_existing_constraints(self):
        from launchpad_desktop.launchpad import LogPreview, build_log_findings
        from launchpad_desktop.package_refresh import _diagnostic_paths, _packaging_evidence, propose_control_diff
        raw = ("plugin : Depends: vdr-abi-2.8.4 but it is not installable\n"
               "Patch debian/patches/fix-build.patch does not apply\n"
               "Upload rejected: version already exists\n")
        p = LogPreview(raw, False, findings=build_log_findings(raw))
        control = "Source: demo\nBuild-Depends: vdr-dev (>= 2.8.4)\n\nPackage: demo\nDepends: ${vdr:Depends}\n"
        self.assertIn("debian/patches/fix-build.patch", _diagnostic_paths(p))
        rows = _packaging_evidence(p, {"debian/control": control,
            "debian/patches/series": "# comment\nfix-build.patch -p1\n",
            "debian/changelog": "demo (1.2-3) noble; urgency=medium\n"}, {"debian/patches/fix-build.patch"})
        evidence = {label: message for label, message, _ in rows}
        self.assertIn("vdr-dev (>= 2.8.4)", evidence["VDR ABI declarations"])
        self.assertIn("${vdr:Depends}", evidence["VDR ABI declarations"])
        self.assertIn("virtual dependency", evidence["VDR ABI interpretation"])
        self.assertIn("L2: fix-build.patch -p1", evidence["Quilt series evidence"])
        self.assertIn("HTTP 404", evidence["Quilt series evidence"])
        self.assertIn("1.2-3 · noble", evidence["Base changelog version"])
        self.assertEqual(propose_control_diff(p, control), ("", ()))

    def test_candidate_diff_preserves_source_fields_and_constraints(self):
        from launchpad_desktop.launchpad import LogPreview, build_log_findings
        from launchpad_desktop.package_refresh import propose_control_diff
        raw = "src/foo.cpp:5:9: fatal error: vdr/plugin.h: No such file or directory\n"
        preview = LogPreview(raw, False, findings=build_log_findings(raw))
        control = ("Source: demo\nBuild-Depends: debhelper-compat (= 13),\n"
                   " libssl-dev (>= 3)\nStandards-Version: 4.7.0\n\n"
                   "Package: demo\nArchitecture: any\n")
        diff, evidence = propose_control_diff(preview, control)
        self.assertEqual(evidence, ((1, "vdr/plugin.h", "vdr-dev"),))
        self.assertIn("--- a/debian/control\n+++ b/debian/control\n", diff)
        self.assertIn("- libssl-dev (>= 3)\n+ libssl-dev (>= 3),\n+ vdr-dev\n", diff)
        self.assertEqual(propose_control_diff(preview, control.replace("libssl-dev (>= 3)", "vdr-dev (>= 2.8)")), ("", ()))
        self.assertEqual(propose_control_diff(preview, control.replace("libssl-dev (>= 3)", "libssl-dev | other-dev")), ("", ()))
        self.assertEqual(propose_control_diff(preview, control.replace("Standards-Version:", "Build-Depends-Arch: vdr-dev\nStandards-Version:")), ("", ()))
        self.assertEqual(propose_control_diff(preview, control.replace("\n", "\r\n")), ("", ()))
        for raw in ("dpkg-checkbuilddeps: error: Unmet build dependencies: vdr-dev",
                    "foo.cpp:1:2: fatal error: unknown.h: No such file or directory",
                    "foo.cpp:1:2: warning: vdr/plugin.h: No such file or directory"):
            p = LogPreview(raw, False, findings=build_log_findings(raw))
            self.assertEqual(propose_control_diff(p, control), ("", ()))

    def test_current_control_drift_refuses_commit_target(self):
        from launchpad_desktop.launchpad import LogPreview, build_log_findings
        from launchpad_desktop.package_refresh import prepare_packaging_repair
        raw = "foo.cpp:1:2: fatal error: sqlite3.h: No such file or directory"
        p = LogPreview(raw, False, findings=build_log_findings(raw))
        with patch("launchpad_desktop.package_refresh._package_github_get", side_effect=[
                ({"full_name": "owner/demo", "node_id": "repo-id", "archived": False}, False),
                ({"name": "stable", "commit": {"sha": "b"*40}}, False)]), \
             patch("launchpad_desktop.package_refresh._control_at", return_value="changed"):
            with self.assertRaises(RecipeChanged):
                prepare_packaging_repair("owner/demo", "stable", "a"*40,
                    "Source: demo\nBuild-Depends: debhelper-compat (= 13)\n", p, Event())

    def test_candidate_diff_single_line_and_multiple_headers(self):
        from launchpad_desktop.launchpad import LogPreview, build_log_findings
        from launchpad_desktop.package_refresh import propose_control_diff
        raw = ("foo.cpp:1:2: fatal error: sqlite3.h: No such file or directory\n"
               "bar.cpp:2:3: fatal error: openssl/ssl.h: No such file or directory\n")
        p = LogPreview(raw, False, findings=build_log_findings(raw))
        diff, evidence = propose_control_diff(p, "Source: demo\nBuild-Depends: debhelper-compat (= 13)\n")
        self.assertIn("+Build-Depends: debhelper-compat (= 13), libsqlite3-dev, libssl-dev\n", diff)
        self.assertEqual(len(evidence), 2)

    def test_dependency_names_only_from_explicit_log_evidence(self):
        from launchpad_desktop.launchpad import LogPreview, build_log_findings
        from launchpad_desktop.package_refresh import _diagnostic_dependency_names
        raw = ("dpkg-checkbuilddeps: error: Unmet build dependencies: libfoo-dev\n"
               "E: Unable to locate package libbar-dev\n"
               "pkg : Depends: vdr-abi-2.8.4 but it is not installable\n")
        self.assertEqual(_diagnostic_dependency_names(LogPreview(raw, False,
                         findings=build_log_findings(raw))), ("libfoo-dev", "libbar-dev"))

    def test_direct_repair_reads_exact_failed_log_and_projects_error(self):
        from launchpad_desktop.launchpad import LogPreview, missing_install_files, build_log_findings
        from launchpad_desktop.package_refresh import analyze_failed_packaging
        link = "https://api.launchpad.net/devel/example/build"
        log = "https://launchpad.net/example/log"
        raw = ("dh_install: warning: demo missing files: tools/helper.py\n"
               "dh_install: error: missing files, aborting\n")
        preview = LogPreview(raw, False, missing_install_files(raw), build_log_findings(raw))
        details = SimpleNamespace(log_url=log, state="Failed to build", series="noble",
                                  architecture="amd64", archive="", web_link=link)
        lp = SimpleNamespace(load=lambda link: SimpleNamespace())
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), \
             patch("launchpad_desktop.build_management._details", return_value=details), \
             patch("launchpad_desktop.package_refresh.read_public_log", return_value=preview) as read, \
             patch("launchpad_desktop.package_refresh._matching_binary_source", return_value=None):
            page = analyze_failed_packaging(link, "binary", "", None, "", Event())
            self.assertEqual(read.call_args.args[0], log)
            self.assertTrue(any(r.cells[0] == "Missing install files" and
                                "tools/helper.py" in r.cells[1] for r in page.rows))
            details.log_url = ""
            read.reset_mock()
            page = analyze_failed_packaging(link, "binary", "", None, "", Event())
            read.assert_not_called()
            self.assertTrue(any(r.cells[0] == "Build log unavailable" and
                                r.build_link == link for r in page.rows))
            self.assertTrue(any(r.cells[0] == "Target PPA" for r in page.rows))
            self.assertTrue(any("No unique matching" in r.cells[1] for r in page.rows))

    def test_missing_log_still_reads_exact_source_and_labels_sibling_evidence(self):
        from launchpad_desktop.launchpad import LogPreview
        from launchpad_desktop.package_refresh import analyze_failed_packaging, RepairSourceRow
        api = "https://api.launchpad.net/devel/"
        link, archive, series = api + "build", api + "archive", api + "ubuntu/noble"
        build = SimpleNamespace(source_package_name="demo", source_package_version="1",
                                distro_series_link=series)
        details = SimpleNamespace(log_url="", state="Failed to build", series="noble",
                                  architecture="amd64", archive=archive, web_link=link)
        source = SimpleNamespace(self_link=api + "source", source_package_version="1")
        sibling = SimpleNamespace(series="noble", architecture="arm64", web_link=api + "other")
        with patch("launchpad_desktop.package_refresh.public_session",
                   return_value=SimpleNamespace(load=lambda link: build)), \
             patch("launchpad_desktop.build_management._details", return_value=details), \
             patch("launchpad_desktop.package_refresh._matching_binary_source", return_value=source), \
             patch("launchpad_desktop.package_refresh._related_failed_log",
                   return_value=(sibling, LogPreview("fatal error: example", False))), \
             patch("launchpad_desktop.publication_chain.reconstruct_published_source",
                   return_value=None) as reconstruct, \
             patch("launchpad_desktop.publication_chain.read_source_packaging",
                   return_value={"debian/control": "Source: demo\n"}):
            page = analyze_failed_packaging(link, "binary", "", None, "", Event())
        self.assertIn("debian/control", reconstruct.call_args.args[1])
        self.assertTrue(any(r.cells[0] == "Source publication" for r in page.rows))
        self.assertTrue(any(r.cells[0] == "Related build error evidence" and
                            "arm64" in r.cells[1] for r in page.rows))
        self.assertFalse(any(isinstance(r, RepairSourceRow) for r in page.rows))
        self.assertFalse(any(r.cells[0] == "Build error evidence" for r in page.rows))

    def test_stale_log_never_reads_configuration_or_github(self):
        from launchpad_desktop.launchpad import LogPreview
        from launchpad_desktop.package_refresh import analyze_failed_packaging
        link = "https://api.launchpad.net/devel/ubuntu/+source/demo/1/+build/1"
        build = SimpleNamespace(log_url="https://launchpad.net/new", state="Failed to build")
        lp = SimpleNamespace(load=lambda link: object())
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), \
             patch("launchpad_desktop.build_management._details", return_value=build), \
             patch("launchpad_desktop.ppa_admin.read_ppa") as ppa, \
             patch("launchpad_desktop.package_refresh._package_github_get") as github:
            page = analyze_failed_packaging(link, "binary", "https://launchpad.net/old",
                                           LogPreview("", False), "", Event())
        self.assertIn("changed", page.rows[0].cells[1])
        ppa.assert_not_called()
        github.assert_not_called()

    def test_verified_recipe_checkout_pins_github_file_reads(self):
        from base64 import b64encode
        from launchpad_desktop.launchpad import LogPreview, build_log_findings
        from launchpad_desktop.package_refresh import analyze_failed_packaging
        api = "https://api.launchpad.net/devel/"
        recipe_link = api + "~owner/+recipe/demo"
        build_link = recipe_link + "/+build/1"
        repo_link, import_link = api + "repo", api + "import"
        web = "https://launchpad.net/~owner/+recipe/demo"
        log = "https://launchpad.net/log"
        sha = "a" * 40
        raw = ("Retrieving revision 'main' of 'lp:~owner/demo/+git/demo' to put at 'tree'.\n"
               "HEAD is now at aaaaaaa message\n"
               "foo.cpp:3:9: fatal error: vdr/plugin.h: No such file or directory\n")
        details = SimpleNamespace(log_url=log, state="Failed to build", series="noble", architecture="Source",
                                  archive=api + "unknown", web_link=web + "/+build/1")
        recipe = SimpleNamespace(self_link=recipe_link, web_link=web, name="demo",
                                 owner_link=api + "~owner",
                                 daily_build_archive_link=details.archive, base_git_repository_link=repo_link,
                                 recipe_text="lp:~owner/demo/+git/demo main")
        repo = SimpleNamespace(self_link=repo_link, code_import_link=import_link,
                               unique_name="~owner/demo/+git/demo", default_branch="refs/heads/main")
        entry = SimpleNamespace(git_repository_link=repo_link, review_status="Reviewed",
                                url="https://github.com/owner/demo")
        objects = {build_link: SimpleNamespace(distro_series_link=api + "ubuntu/noble"),
                   recipe_link: recipe, repo_link: repo, import_link: entry}
        lp = SimpleNamespace(load=objects.__getitem__)
        def get(path, cancelled, params=None):
            if "/commits/" in path:
                self.assertEqual(path, "/repos/owner/demo/commits/aaaaaaa")
                return {"sha": sha}, False
            if path == "/repos/owner/demo":
                return {"full_name": "owner/demo", "node_id": "repo-id", "archived": False}, False
            if path == "/repos/owner/demo/branches/main":
                return {"name": "main", "commit": {"sha": "b" * 40}}, False
            self.assertIn(params, ({"ref": sha}, {"ref": "b" * 40}))
            filename = path.split("/contents/", 1)[1]
            data = b"Source: demo\nBuild-Depends: libfoo-dev\n"
            return {"type": "file", "path": filename, "encoding": "base64",
                    "size": len(data), "content": b64encode(data).decode()}, False
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), \
             patch("launchpad_desktop.build_management._details", return_value=details), \
             patch("launchpad_desktop.package_refresh._package_github_get", side_effect=get) as github:
            page = analyze_failed_packaging(build_link, "recipe", log,
                 LogPreview(raw, False, findings=build_log_findings(raw)), recipe_link, Event())
        self.assertEqual(github.call_count, 6)
        reviewed = next(r.reviewed for r in page.rows if r.cells[0] == "Reviewed repair target")
        self.assertEqual(reviewed.head, "b" * 40)
        self.assertEqual(reviewed.base_sha, sha)
        self.assertEqual(reviewed.branch, "main")
        self.assertEqual(reviewed.recipe_owner, "owner")
        self.assertEqual(reviewed.lp_repository, repo_link)
        self.assertEqual(reviewed.recipe, recipe_link)
        self.assertEqual(reviewed.archive, details.archive)
        self.assertEqual(reviewed.series, api + "ubuntu/noble")
        self.assertIn("vdr-dev", reviewed.after)
        self.assertTrue(any("https://github.com/owner/demo/blob/" + sha + "/foo.cpp" == r.cells[2] for r in page.rows))
        self.assertTrue(any("Build-Depends: libfoo-dev" in r.cells[1] for r in page.rows))
        candidate = next(r for r in page.rows if r.cells[0] == "Candidate diff (not applied)")
        self.assertIn("+Build-Depends: libfoo-dev, vdr-dev", candidate.cells[1])
        self.assertTrue(candidate.cells[2].endswith("/blob/" + sha + "/debian/control"))

        # Composed recipes can retain a base diff, but not a write target.
        recipe.recipe_text += "\nnest packaging lp:other/packaging debian"
        from launchpad_desktop.launchpad import missing_install_files
        failed_log = (raw + "dh_install: warning: vdr-plugin-demo missing files: tools/helper.py\n"
                      "dh_install: error: missing files, aborting\n")
        reads = []
        def composed_get(path, cancelled, params=None):
            reads.append((path, params))
            if "/commits/" in path:
                return {"sha": sha}, False
            self.assertEqual(params, {"ref": sha})
            filename = path.split("/contents/", 1)[1]
            data = (b"tools/helper.py usr/bin\n" if filename == "debian/vdr-plugin-demo.install"
                    else b"Source: demo\nBuild-Depends: libfoo-dev\n")
            return {"type": "file", "path": filename, "encoding": "base64",
                    "size": len(data), "content": b64encode(data).decode()}, False
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), \
             patch("launchpad_desktop.build_management._details", return_value=details), \
             patch("launchpad_desktop.package_refresh._package_github_get", side_effect=composed_get):
            page = analyze_failed_packaging(build_link, "recipe", log,
                 LogPreview(failed_log, False, missing_install_files(failed_log),
                            build_log_findings(failed_log)), recipe_link, Event())
        self.assertTrue(any(r.cells[0] == "Current recipe composition" for r in page.rows))
        self.assertTrue(any(r.cells[0] == "Install manifest evidence" and
                            "debian/vdr-plugin-demo.install:1:" in r.cells[1] for r in page.rows))
        self.assertTrue(any(r.cells[0] == "Candidate diff (not applied)" for r in page.rows))
        self.assertFalse(any(r.cells[0] == "Reviewed repair target" for r in page.rows))
        self.assertTrue(all(params == {"ref": sha} for path, params in reads if "/contents/" in path))


class PackageRefreshTests(unittest.TestCase):
    def test_package_list_filters_do_not_overstate_evidence(self):
        from launchpad_desktop.package_refresh import package_list_category, package_list_matches
        for state in ("unchecked", "unknown", "import_current", "import_waiting", "choose", "checking", "queued"):
            self.assertEqual(package_list_category(state), "unknown")
        for state in ("available", "package_current", "building", "failed"):
            self.assertEqual(package_list_category(state), state)
        self.assertEqual(package_list_category("unmapped"), "setup")
        self.assertEqual(package_list_category("unknown", True), "setup")
        self.assertEqual(package_list_category(""), "")
        self.assertTrue(package_list_matches("owner/Plugin", "available", "available", " PLUGIN "))
        self.assertFalse(package_list_matches("owner/Plugin", "import_current", "package_current"))
        self.assertFalse(package_list_matches("owner/Plugin", "available", "all", "other"))
        self.assertTrue(package_list_matches("owner/Plugin", "unchecked", "all"))

    def test_package_summary_and_history_keep_proven_targets(self):
        from launchpad_desktop.package_refresh import package_target_summary, package_history_targets
        recipe = "https://api.launchpad.net/devel/~team/+recipe/plugin"
        target = RefreshTarget("other/plugin", "repo", recipe, "plugin", "text", "import",
                               "main", "a", "a", "https://api.launchpad.net/devel/~team/+archive/ubuntu/stable",
                               "https://api.launchpad.net/devel/ubuntu/noble", "failed",
                               published_version="1.2", published_sha="a"*40)
        item = RefreshRow(("plugin",), reviewed=target)
        review = SimpleNamespace(page=DetailPage("test", (), (item, item), 0, False))
        row = DetailRow(("other/plugin",), github_name="other/plugin")
        self.assertEqual(package_target_summary(review), "stable · noble · 1.2 · Letzter Recipe-Build fehlgeschlagen")
        candidate = replace(item, reviewed=replace(target, published_sha=""))
        self.assertEqual(package_target_summary(SimpleNamespace(page=replace(review.page, rows=(candidate,)))),
                         "stable · noble · 1.2 (Zuordnung offen) · Letzter Recipe-Build fehlgeschlagen")
        self.assertEqual(package_history_targets(row, review), ((recipe, "plugin"),))
        self.assertEqual(package_history_targets(row, None), ())
        self.assertEqual(package_history_targets(DetailRow(("team plugin",), recipe_link=recipe), None),
                         ((recipe, "team plugin"),))

    def test_branch_from_recipe_not_repository_default(self):
        repo = SimpleNamespace(unique_name="~owner/project/+git/project", default_branch="refs/heads/main")
        base = "lp:" + repo.unique_name
        self.assertEqual(recipe_branch(base + " stable", repo), "stable")
        self.assertEqual(recipe_branch(base, repo), "main")
        self.assertEqual(recipe_branch(base + " " + "a"*40, repo), "")
        self.assertEqual(recipe_branch(base + "\nnest packaging lp:other debian", repo), "main")
        self.assertEqual(recipe_branch(base + "\nnest-part packaging lp:other debian debian", repo), "main")
        self.assertEqual(recipe_branch(base + "\nunknown instruction", repo), "")
        self.assertEqual(recipe_branch("lp:other main", repo), "")

    def test_states_compare_last_success_not_only_import(self):
        old = SimpleNamespace(date_started="2026-12-05T12:00:00Z")
        new = SimpleNamespace(date_started="2026-12-07T12:00:00Z")
        date = "2026-12-06T12:00:00Z"
        def state(head="a", imported="a", comparison="", stale=False,
                  pending=False, failed=False, success=old, complete=True, commit=date, built="", built_comparison=""):
            return _build_state(head, imported, comparison, stale, pending, failed,
                                commit, success, complete, built, built_comparison)[0]
        self.assertEqual(state(), "build_available")  # already imported, old package
        self.assertEqual(state(success=new), "unknown")  # timestamps never prove current
        self.assertEqual(state(success=new, built="a"), "package_current")
        self.assertEqual(state(success=new, built="b", built_comparison="ahead"), "build_available")
        self.assertEqual(state(success=new, built="b", built_comparison="diverged"), "diverged")
        self.assertEqual(state(imported="b", comparison="ahead"), "import_available")
        self.assertEqual(state(imported="b", comparison="diverged"), "diverged")
        self.assertEqual(state(success=new, stale=True), "build_available")
        self.assertEqual(state(pending=True), "building")
        self.assertEqual(state(success=None), "build_available")
        self.assertEqual(state(success=None, complete=False), "unknown")
        self.assertEqual(state(success=new, failed=True), "failed")
        self.assertEqual(state(commit=""), "unknown")
        self.assertEqual(state(head="", imported=""), "unknown")
        self.assertIn("Zeitvergleich", _build_state("a", "a", "", False, False, False, date, old, True)[1])

    def target(self, state):
        return RefreshTarget("owner/project", "repo", "recipe", "project", "text",
                             "import", "stable", "a", "a",
                             "https://api.launchpad.net/devel/~owner/+archive/ubuntu/daily",
                             "https://api.launchpad.net/devel/ubuntu/noble", state)

    def test_existing_build_not_requested_twice(self):
        t = self.target("building")
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)), patch("launchpad_desktop.package_refresh.request_recipe_build") as build:
            self.assertIn("bereits", advance_refresh("owner", t, Event()))
            build.assert_not_called()

    def test_stale_recipe_uses_explicit_target(self):
        t = self.target("build_available")
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)), patch("launchpad_desktop.package_refresh.request_recipe_build", return_value=("build", "Needs building")) as build:
            cancel = Event()
            self.assertIn("Veröffentlichung noch nicht bestätigt", advance_refresh("owner", t, cancel))
            build.assert_called_once_with("owner", ("recipe", "daily", "noble"), cancel)

    def test_source_change_never_builds(self):
        t = self.target("build_available")
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(replace(t, github_sha="b"),)), patch("launchpad_desktop.package_refresh.request_recipe_build") as build:
            with self.assertRaises(RecipeChanged):
                advance_refresh("owner", t, Event())
            build.assert_not_called()

    def test_inline_review_only_offers_verified_targets(self):
        t = self.target("build_available")
        a = RefreshRow(("recipe",), github_name=t.github, reviewed=t)
        page = DetailPage("repo", ("Recipe",), (a,), 0, False)
        compared = comparison_from_page(t.github, page)
        self.assertEqual(compared.state, "available")
        self.assertEqual(compared.single, a)
        current = replace(a, reviewed=replace(t, state="package_current"))
        self.assertEqual(comparison_from_page(t.github, replace(page, rows=(current,))).state, "package_current")
        self.assertIsNone(comparison_from_page(t.github, replace(page, rows=(current,))).single)
        self.assertIsNone(comparison_from_page(t.github, replace(page, rows=(a, a))).single)
        self.assertEqual(comparison_from_page(t.github, replace(page, rows=())).state, "unmapped")

    def test_missing_standard_path_resolves_different_recipe_name(self):
        t = self.target("build_available")
        hint = DetailRow(("different-name",), recipe_link=t.recipe, repository_link=t.repository)
        missing = DetailPage("repo", (), (), 0, False)
        with patch("launchpad_desktop.package_refresh.repository_recipes", return_value=missing), patch("launchpad_desktop.package_refresh.account_recipe_matches", return_value=((hint,), True, "inventory")), patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)) as review:
            cancel = Event()
            page = refresh_page("owner", ("", t.github), cancel)
            review.assert_called_once_with("owner", t.github, t.repository, t.recipe, cancel)
            self.assertEqual(comparison_from_page(t.github, page).state, "available")

    def test_multiple_candidates_are_explicit_and_partial_is_not_unmapped(self):
        t = self.target("build_available")
        hints = (DetailRow(("first",), recipe_link="r1", repository_link="base1"),
                 DetailRow(("second",), recipe_link="r2", repository_link="base2"))
        missing = DetailPage("repo", (), (), 0, False)
        with patch("launchpad_desktop.package_refresh.repository_recipes", return_value=missing), patch("launchpad_desktop.package_refresh.account_recipe_matches", return_value=(hints, True, "inventory")) as scan, patch("launchpad_desktop.package_refresh.review_recipe") as review:
            page = refresh_page("owner", ("", t.github), Event())
            self.assertEqual(page.rows, hints)
            self.assertEqual(page.repository_link, "")
            self.assertEqual(comparison_from_page(t.github, page).state, "choose")
            review.assert_not_called()
            scan.return_value = ((), False, "Kontorezepte geprüft. Teilprüfung: HTTP 503.")
            page = refresh_page("owner", ("", t.github), Event())
            self.assertEqual(comparison_from_page(t.github, page).state, "unknown")

    def test_same_import_multiple_recipes_are_reviewed_without_guessing_paths(self):
        target = self.target("build_available")
        second = replace(target, recipe="recipe2", name="other", state="package_current")
        hints = (DetailRow(("first",), recipe_link=target.recipe, repository_link=target.repository),
                 DetailRow(("second",), recipe_link=second.recipe, repository_link=target.repository))
        with patch("launchpad_desktop.package_refresh.account_recipe_matches", return_value=(hints, True, "inventory")), patch("launchpad_desktop.package_refresh.repository_recipes") as guessed, patch("launchpad_desktop.package_refresh.review_recipe", side_effect=[(target,), (second,)]) as reader:
            page = refresh_page("owner", ("", target.github), Event())
        guessed.assert_not_called()
        self.assertEqual(reader.call_count, 2)
        self.assertEqual([r.reviewed.recipe for r in page.rows], [target.recipe, second.recipe])
        self.assertEqual(comparison_from_page(target.github, page).state, "available")

    def test_confirmed_mapping_without_configured_target_is_not_unmapped(self):
        page = DetailPage("repo", (), (), 0, False, repository_link="base")
        self.assertEqual(comparison_from_page("owner/source", page).state, "unknown")

    def test_recipe_accepts_verified_launchpad_shortcut(self):
        repo = SimpleNamespace(unique_name="~owner/project/+git/source",
                               git_identity="lp:project",
                               git_https_url="https://git.launchpad.net/project",
                               default_branch="refs/heads/main")
        self.assertEqual(recipe_branch("lp:project stable", repo), "stable")
        self.assertEqual(recipe_branch("https://git.launchpad.net/project", repo), "main")
        self.assertEqual(recipe_branch("lp:unrelated stable", repo), "")

    def test_import_receipt_survives_restart_and_is_scoped(self):
        t = replace(self.target("import_available"), imported_sha="b")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite3"
            Cache(path).save_refresh_import("owner", t, "accepted")
            reopened = Cache(path)
            self.assertEqual(reopened.load_refresh_import("owner", t)["outcome"], "accepted")
            self.assertIsNone(reopened.load_refresh_import("other", t))
            self.assertIsNone(reopened.load_refresh_import("owner", replace(t, github_sha="new")))
            self.assertIsNone(reopened.load_refresh_import("owner", replace(t, branch="other")))
            self.assertEqual(reopened.load_refresh_import("owner", replace(t, series="other"))["outcome"], "accepted")
            reopened.save_refresh_import("owner", t, "rejected")
            self.assertIsNone(reopened.load_refresh_import("owner", t))

    def test_reopen_pending_import_observes_without_resending_then_builds(self):
        t = replace(self.target("import_available"), imported_sha="b")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite3"
            Cache(path).save_refresh_import("owner", t, "accepted")
            cache = Cache(path)
            with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)) as review, patch("launchpad_desktop.package_refresh.request_import") as request, patch("launchpad_desktop.package_refresh.request_recipe_build", return_value=("build", "Needs building")) as build:
                page = refresh_page("owner", (t.repository, t.github), Event(), t.recipe, cache=cache)
                compared = comparison_from_page(t.github, page)
                self.assertEqual(compared.state, "import_waiting")
                self.assertIsNone(compared.single)
                self.assertIn("accepted", page.summary)
                self.assertIn("bereits angefordert", advance_refresh("owner", t, Event(), cache=cache))
                request.assert_not_called()
                build.assert_not_called()
                imported = replace(t, imported_sha=t.github_sha, state="build_available")
                review.return_value = (imported,)
                page = refresh_page("owner", (t.repository, t.github), Event(), t.recipe, cache=cache)
                self.assertEqual(comparison_from_page(t.github, page).state, "available")
                self.assertIsNone(cache.load_refresh_import("owner", t))
                self.assertIn("Build angefordert", advance_refresh("owner", page.rows[0].reviewed, Event(), cache=cache))
                request.assert_not_called()
                build.assert_called_once()

    def test_uncertain_import_post_is_not_resent_after_restart(self):
        t = replace(self.target("import_available"), imported_sha="b")
        details = SimpleNamespace(link=t.import_link, source_url="https://github.com/" + t.github)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite3"
            with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)), patch("launchpad_desktop.package_refresh.read_import", return_value=details), patch("launchpad_desktop.package_refresh.request_import", side_effect=WriteUnconfirmed()) as request, patch("launchpad_desktop.package_refresh.request_recipe_build") as build:
                with self.assertRaises(WriteUnconfirmed):
                    advance_refresh("owner", t, Event(), cache=Cache(path))
                self.assertEqual(Cache(path).load_refresh_import("owner", t)["outcome"], "unconfirmed")
                self.assertIn("unbestätigt", advance_refresh("owner", t, Event(), cache=Cache(path)))
                request.assert_called_once()
                build.assert_not_called()

    def test_known_rejection_does_not_leave_waiting_receipt(self):
        t = replace(self.target("import_available"), imported_sha="b")
        details = SimpleNamespace(link=t.import_link, source_url="https://github.com/" + t.github)
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory) / "cache.sqlite3")
            with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)), patch("launchpad_desktop.package_refresh.read_import", return_value=details), patch("launchpad_desktop.package_refresh.request_import", return_value=SimpleNamespace(outcome="forbidden")):
                self.assertIn("forbidden", advance_refresh("owner", t, Event(), cache=cache))
                self.assertIsNone(cache.load_refresh_import("owner", t))

    def test_optional_cache_failure_does_not_hide_remote_status(self):
        t = self.target("build_available")
        cache = SimpleNamespace(load_refresh_import=lambda *_: (_ for _ in ()).throw(OSError("disk")))
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(t,)):
            page = refresh_page("owner", (t.repository, t.github), Event(), t.recipe, cache=cache)
        self.assertEqual(comparison_from_page(t.github, page).state, "available")
        self.assertIn("Lokaler Importbeleg nicht lesbar", page.summary)

    def test_review_uses_successful_build_for_each_target(self):
        from launchpad_desktop.package_refresh import review_recipe
        base = "https://api.launchpad.net/devel/"
        repo_link = base + "~owner/+git/project"
        recipe_link = base + "~owner/+recipe/project"
        import_link = base + "import"
        archive = base + "~owner/+archive/ubuntu/daily"
        noble, resolute = base + "ubuntu/noble", base + "ubuntu/resolute"
        sha = "a" * 40
        repo = SimpleNamespace(self_link=repo_link, code_import_link=import_link,
                               unique_name="~owner/+git/project", default_branch="refs/heads/main",
                               getRefByPath=lambda **_: SimpleNamespace(commit_sha1=sha))
        entry = SimpleNamespace(self_link=import_link, git_repository_link=repo_link,
                                url="https://github.com/owner/project.git", review_status="Reviewed")
        def built(series, date, suffix, status="Successfully built"):
            return SimpleNamespace(archive_link=archive, distro_series_link=series, pocket="Release",
                                   buildstate=status, date_started=date, self_link=base+suffix)
        recent = built(noble, "2026-12-07T12:00:00Z", "new")
        old = built(resolute, "2026-12-05T12:00:00Z", "old")
        failed_other = built(resolute, "2026-12-07T13:00:00Z", "failed", "Failed to build")
        recipe = SimpleNamespace(self_link=recipe_link, base_git_repository_link=repo_link,
                                 owner_link=base+"~owner", name="project",
                                 recipe_text="lp:~owner/+git/project main", daily_build_archive_link=archive,
                                 distroseries=[noble, resolute], pending_builds=[],
                                 completed_builds=[failed_other, recent, old], is_stale=False)
        person = SimpleNamespace(self_link=recipe.owner_link,
                                 getPPAByName=lambda **_: SimpleNamespace(self_link=archive))
        ubuntu = SimpleNamespace(getSeries=lambda name_or_version: SimpleNamespace(self_link=base+"ubuntu/"+name_or_version))
        lp = SimpleNamespace(load={repo_link:repo, recipe_link:recipe, import_link:entry}.__getitem__,
                             people={"owner":person}, distributions={"ubuntu":ubuntu})
        branch = {"name":"main","commit":{"sha":sha,"commit":{"committer":{"date":"2026-12-06T12:00:00Z"}}}}
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), patch("launchpad_desktop.package_refresh._github_get", side_effect=[(branch, False), ({"status": "ahead"}, False)]), patch("launchpad_desktop.package_refresh.published_source_evidence", side_effect=[PublishedSourceEvidence(sha, "2", "built"), PublishedSourceEvidence("b"*40, "1")]):
            results = review_recipe("owner", "owner/project", repo_link, recipe_link, Event())
        self.assertEqual({t.series:t.state for t in results}, {noble:"package_current", resolute:"build_available"})
        self.assertEqual({t.series:t.last_build_link for t in results}, {noble:recent.self_link, resolute:old.self_link})
        by_series = {t.series: t for t in results}
        self.assertEqual(by_series[noble].failed_builds, ())
        self.assertEqual([(b.kind, b.link) for b in by_series[resolute].failed_builds],
                         [("recipe", failed_other.self_link)])
        self.assertEqual({t.series:t.published_version for t in results}, {noble:"2", resolute:"1"})
        self.assertTrue(all(t.recipe_check == "base_target_confirmed" for t in results))
        # The team path already reads exactly these objects to resolve the
        # source. The review must retain validation without reloading them.
        from launchpad_desktop.package_refresh import team_recipe_status
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp) as login, \
             patch.object(lp, "load", wraps=lp.load) as load, \
             patch("launchpad_desktop.package_refresh._github_get", side_effect=[(branch, False), ({"status": "ahead"}, False)]), \
             patch("launchpad_desktop.package_refresh.published_source_evidence", side_effect=[PublishedSourceEvidence(sha, "2", "built"), PublishedSourceEvidence("b"*40, "1")]):
            page = team_recipe_status("owner", recipe_link, Event(), expected_archive=archive)
            login.assert_called_once()
            self.assertCountEqual([call.args[0] for call in load.call_args_list],
                                  [recipe_link, repo_link, import_link])
            self.assertEqual({row.reviewed.series: row.reviewed.state for row in page.rows},
                             {noble: "package_current", resolute: "build_available"})
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), patch("launchpad_desktop.package_refresh._github_get", return_value=(branch, False)), patch("launchpad_desktop.package_refresh.published_source_evidence", return_value=PublishedSourceEvidence()), patch("launchpad_desktop.package_refresh._source_name_from_control", return_value=""), patch("launchpad_desktop.package_refresh._last_built_sha", return_value=(sha, "")):
            unconfirmed = review_recipe("owner", "owner/project", repo_link, recipe_link, Event())
        self.assertNotIn("package_current", {t.state for t in unconfirmed})
        from launchpad_desktop.package_refresh import PackageReadError, package_source_states
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), patch("launchpad_desktop.package_refresh._github_get", return_value=(branch, False)), patch("launchpad_desktop.package_refresh._read_package_phase", side_effect=lambda phase, cancel, reader: (_ for _ in ()).throw(PackageReadError(phase, 504)) if phase == "Launchpad-Buildhistorie" else reader()):
            partial = review_recipe("owner", "owner/project", repo_link, recipe_link, Event())
        self.assertEqual({t.state for t in partial}, {"import_current"})
        self.assertEqual({t.github_sha for t in partial}, {sha})
        self.assertEqual({t.imported_sha for t in partial}, {sha})
        self.assertTrue(all("HTTP 504" in t.evidence for t in partial))
        self.assertTrue(all(t.recipe_check == "target_unverified" for t in partial))
        # A transport timeout during source comparison retains configured targets,
        # without inventing a missing branch, a successful build or an action.
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), patch("launchpad_desktop.package_refresh._github_get", side_effect=TimeoutError), patch("launchpad_desktop.package_refresh.published_source_evidence") as publication:
            source_partial = review_recipe("owner", "owner/project", repo_link, recipe_link, Event())
        self.assertEqual({t.series for t in source_partial}, {noble, resolute})
        self.assertTrue(all(t.state == "unknown" and t.recipe_check == "github_ref_unverified" for t in source_partial))
        self.assertTrue(all("GitHub-Branch: TimeoutError" in t.evidence for t in source_partial))
        publication.assert_not_called()
        # A missing imported ref is distinct from an unsupported recipe base.
        repo.getRefByPath = lambda **_: None
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), patch("launchpad_desktop.package_refresh._github_get", return_value=(branch, False)), patch("launchpad_desktop.package_refresh.published_source_evidence", return_value=PublishedSourceEvidence(version="1")):
            no_ref = review_recipe("owner", "owner/project", repo_link, recipe_link, Event())
        self.assertTrue(all(t.recipe_check == "launchpad_ref_unverified" for t in no_ref))
        self.assertTrue(all(t.state == "unknown" for t in no_ref))
        # An outdated import and active build still expose the observed PPA
        # versions without downloading a manifest or granting write authority
        # to an unverified publication candidate.
        repo.getRefByPath = lambda **_: SimpleNamespace(commit_sha1="b"*40)
        recipe.pending_builds = [built(noble, "2026-12-08T12:00:00Z", "pending", "Needs building")]
        with patch("launchpad_desktop.package_refresh.public_session", return_value=lp), patch("launchpad_desktop.package_refresh._github_get", side_effect=[(branch, False), ({"status": "ahead"}, False)]), patch("launchpad_desktop.package_refresh.published_source_evidence", side_effect=[PublishedSourceEvidence(version="2"), PublishedSourceEvidence(version="1")]) as publication:
            observed = review_recipe("owner", "owner/project", repo_link, recipe_link, Event())
        self.assertEqual({t.series:t.state for t in observed}, {noble:"building", resolute:"import_available"})
        self.assertEqual({t.series:t.published_version for t in observed}, {noble:"2", resolute:"1"})
        self.assertTrue(all(not t.published_sha and "Zuordnung offen" in t.publication_version_label for t in observed))
        self.assertEqual([call.kwargs for call in publication.call_args_list], [{"verify_commit":False}, {"verify_commit":False}])

    def test_extract_checkout_only_from_recipe_base(self):
        aliases = {"lp:~owner/project/+git/source", "https://git.launchpad.net/~owner/project/+git/source"}
        log = ("INFO:root:Retrieving revision 'master' of 'lp:~owner/project/+git/source' to put at '/build/tree'.\n"
               "From https://git.launchpad.net/~owner/project/+git/source\n"
               " * [new branch] master -> source/master\n"
               "HEAD is now at abc1234 base checkout\n"
               "INFO:root:Retrieving 'lp:other' to put at '/build/tree/debian'.\n"
               "HEAD is now at 987abcd packaging checkout\n")
        self.assertEqual(_checkout_prefix(log, aliases, "master"), "abc1234")
        self.assertEqual(_checkout_prefix(log, aliases, "main"), "")
        self.assertEqual(_checkout_prefix(log.replace("lp:~owner/project/+git/source", "lp:wrong"), aliases, "master"), "")
        self.assertEqual(_checkout_prefix(log.replace("HEAD is now at abc1234 base checkout\n", ""), aliases, "master"), "")
        self.assertEqual(_checkout_prefix("HEAD is now at abc1234 unrelated checkout", aliases, "master"), "")
        fetch_only = "From https://git.launchpad.net/~owner/project/+git/source\n * [new branch] master -> source/master\nHEAD is now at abc1234 base checkout\n"
        self.assertEqual(_checkout_prefix(fetch_only, aliases, "master"), "abc1234")
        self.assertEqual(_checkout_prefix(fetch_only.replace("source/master", "source-packaging/master"), aliases, "master"), "")
        self.assertEqual(_checkout_prefix(fetch_only.replace("+git/source", "+git/wrong"), aliases, "master"), "")

    def test_built_commit_prefix_resolved_and_cached(self):
        _built_cache.clear()
        self.addCleanup(_built_cache.clear)
        repo = SimpleNamespace(unique_name="~owner/project/+git/source")
        build = SimpleNamespace(self_link="https://api.launchpad.net/devel/build/1",
                                build_log_url="https://launchpadlibrarian.net/1/buildlog.txt.gz")
        log = SimpleNamespace(text="INFO:root:Retrieving revision 'master' of 'lp:~owner/project/+git/source' to put at '/build/tree'.\nHEAD is now at abc1234 checkout\n")
        sha = "abc1234" + "0"*33
        with patch("launchpad_desktop.package_refresh.read_public_log", return_value=log) as reader, patch("launchpad_desktop.package_refresh._github_get", return_value=({"sha":sha}, False)) as github:
            self.assertEqual(_last_built_sha("owner/source", repo, "master", build, Event()), (sha, ""))
            self.assertEqual(_last_built_sha("owner/source", repo, "master", build, Event()), (sha, ""))
            reader.assert_called_once()
            github.assert_called_once()


    def test_batch_yields_first_result_before_next_read_and_isolates_errors(self):
        from launchpad_desktop.package_refresh import iter_repository_comparisons
        from urllib.error import HTTPError
        calls = []
        def reader(selection):
            calls.append(selection)
            if selection[1] == "owner/second":
                raise HTTPError("https://example.test", 503, "Unavailable", {}, None)
            return comparison_from_page(selection[1], DetailPage("Test", (), (), 0, False, "No mapping"))
        targets = (("", "owner/first"), ("", "owner/second"), ("", "owner/third"))
        results = iter_repository_comparisons(targets, Event(), reader)
        self.assertEqual(next(results).github, "owner/first")
        self.assertEqual(calls, [targets[0]])
        failed = next(results)
        self.assertEqual(failed.state, "unknown")
        self.assertIn("HTTP 503", failed.page.summary)
        self.assertEqual(next(results).github, "owner/third")
        self.assertEqual(list(results), [])

    def test_batch_reuses_anonymous_session_and_limits_dns_bootstrap_failure(self):
        from launchpad_desktop.launchpad import public_session
        from launchpad_desktop.package_refresh import iter_repository_comparisons, _read_package_phase

        class ServerNotFoundError(Exception):
            pass

        targets = (("", "owner/first"), ("", "owner/second"), ("", "owner/third"))
        cancel = Event()
        seen = []
        def reader(selection):
            seen.append(_read_package_phase("Launchpad-Verbindung", cancel, public_session))
            return comparison_from_page(selection[1], DetailPage("Test", (), (), 0, False))

        session = object()
        with patch("launchpad_desktop.launchpad._open_public_session", return_value=session) as login:
            self.assertEqual(len(list(iter_repository_comparisons(targets, cancel, reader))), 3)
            login.assert_called_once()
            self.assertEqual(seen, [session] * 3)
            public_session()
            self.assertEqual(login.call_count, 2)

        with patch.object(cancel, "wait", return_value=False), \
             patch("launchpad_desktop.launchpad._open_public_session",
                   side_effect=[ServerNotFoundError("DNS"), ServerNotFoundError("DNS"), session]) as login:
            failed = list(iter_repository_comparisons(targets, cancel, reader))
            self.assertEqual(login.call_count, 2)
            self.assertTrue(all(r.state == "unknown" and "ServerNotFoundError" in r.page.summary
                                and "Namensauflösung" in r.page.summary for r in failed))
            self.assertIs(public_session(), session)
            self.assertEqual(login.call_count, 3)

    def test_batch_cancellation_keeps_completed_result_and_skips_remaining(self):
        from launchpad_desktop.package_refresh import iter_repository_comparisons
        from launchpad_desktop.launchpad import Cancelled
        from unittest.mock import Mock
        cancel = Event()
        reader = Mock(return_value=comparison_from_page("owner/first", DetailPage("Test", (), (), 0, False)))
        results = iter_repository_comparisons((("", "owner/first"), ("", "owner/second")), cancel, reader)
        self.assertEqual(next(results).github, "owner/first")
        cancel.set()
        with self.assertRaises(Cancelled):
            next(results)
        reader.assert_called_once_with(("", "owner/first"))

    def test_desktop_batch_publishes_each_result_before_next_call(self):
        from launchpad_desktop.application import fetch_detail
        from unittest.mock import Mock
        publish = Mock()
        def compare(account, selection, cancel, cache=None):
            if selection[1] == "owner/second":
                self.assertEqual(publish.call_count, 1)
            return comparison_from_page(selection[1], DetailPage("Test", (), (), 0, False))
        with patch("launchpad_desktop.package_refresh.compare_repository", side_effect=compare):
            fetch_detail("repository_compare_batch", "owner", (("", "owner/first"), ("", "owner/second")),
                         0, "", "", Event(), publish)
        self.assertEqual([call.args[1].github for call in publish.call_args_list], ["owner/first", "owner/second"])

    def test_public_package_status_survives_restart_and_marks_changed_push(self):
        from launchpad_desktop.package_refresh import compare_repository, package_selection, with_cached_package_statuses
        public = DetailRow(("owner/project", "", "main", "Eigenständig", "Öffentlich", "Aktiv", "push1"),
                           github_name="owner/project", github_clone_url="https://github.com/owner/project.git")
        private = replace(public, github_name="owner/private", github_clone_url="")
        page = DetailPage("Repositories", (), (public, private), 0, False)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite"
            with patch("launchpad_desktop.package_refresh.refresh_page",
                       return_value=DetailPage("No mapping", (), (), 0, False)):
                result = compare_repository("owner", package_selection(public), Event(), Cache(path))
                compare_repository("owner", package_selection(private), Event(), Cache(path))
            cached = with_cached_package_statuses(Cache(path), "owner", page)
            self.assertEqual(cached.package_statuses, (("owner/project", "unmapped", result.checked_at, False),))
            self.assertEqual(with_cached_package_statuses(Cache(path), "other", page).package_statuses, ())
            changed = replace(public, cells=public.cells[:-1] + ("push2",))
            self.assertTrue(with_cached_package_statuses(Cache(path), "owner",
                            replace(page, rows=(changed,))).package_statuses[0][3])
            Cache(path).invalidate_package_status("owner", "owner/project")
            self.assertEqual(with_cached_package_statuses(Cache(path), "owner", page).package_statuses, ())


    def test_team_refresh_uses_team_target_and_personal_actor(self):
        target = self.target("build_available")
        cancel = Event()
        with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(target,)) as review, patch(
                "launchpad_desktop.package_refresh.request_recipe_build", return_value=("build", "Needs building")) as build:
            advance_refresh("member", target, cancel, owner="owner")
        review.assert_called_once_with("owner", target.github, target.repository, target.recipe, cancel)
        build.assert_called_once_with("member", ("recipe", "daily", "noble"), cancel,
                                      target_owner="owner", expected_archive=target.archive)


    def test_team_comparison_keeps_distinct_recipe_keys_for_same_source(self):
        from launchpad_desktop.package_refresh import compare_team_recipe
        target = self.target("build_available")
        page = DetailPage("Status", (), (RefreshRow(("plugin",), reviewed=target),), 0, False)
        with patch("launchpad_desktop.package_refresh.team_recipe_status", return_value=page):
            first = compare_team_recipe("owner", "recipe-one", Event())
            second = compare_team_recipe("owner", "recipe-two", Event())
        self.assertEqual((first.github, second.github), ("recipe-one", "recipe-two"))
        self.assertEqual(first.state, "available")
        self.assertEqual(second.single.reviewed.github, target.github)
        with patch("launchpad_desktop.package_refresh.team_recipe_status", return_value=DetailPage("Unsupported", (), (), 0, False)):
            self.assertEqual(compare_team_recipe("owner", "recipe-three", Event()).state, "unknown")

    def test_team_status_cache_survives_restart_without_mixing_owners_or_recipes(self):
        from launchpad_desktop.package_refresh import compare_team_recipe, with_cached_team_statuses, team_cache_key
        target = self.target("build_available")
        reviewed = DetailPage("Status", (), (RefreshRow(("plugin",), reviewed=target),), 0, False)
        listing = DetailPage("Team", ("Recipe",), (DetailRow(("one",), recipe_link="recipe-one"),
                          DetailRow(("two",), recipe_link="recipe-two")), 0, False)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite"
            with patch("launchpad_desktop.package_refresh.team_recipe_status", return_value=reviewed):
                result = compare_team_recipe("team", "recipe-one", Event(), Cache(path))
            cached = with_cached_team_statuses(Cache(path), "team", listing)
            self.assertEqual(cached.package_statuses, (("recipe-one", "available", result.checked_at, False),))
            self.assertEqual(with_cached_team_statuses(Cache(path), "other", listing).package_statuses, ())
            Cache(path).invalidate_package_status("team", team_cache_key("recipe-one"))
            self.assertEqual(with_cached_team_statuses(Cache(path), "team", listing).package_statuses, ())


    def test_upload_rejection_survives_cache_reload_and_clears_on_new_observation(self):
        from launchpad_desktop.package_refresh import compare_team_recipe, with_cached_team_statuses, team_cache_key
        from launchpad_desktop.package_overview import overview_page_counts
        target = replace(self.target("build_available"), recipe="recipe-one",
                         observed_recipe_build="recipe-build/1", observed_recipe_state="Failed to upload")
        reviewed = DetailPage("Status", (), (RefreshRow(("plugin",), reviewed=target),), 0, False)
        listing = DetailPage("Team", ("Recipe",), (DetailRow(("one",), recipe_link="recipe-one"),
                            DetailRow(("two",), recipe_link="recipe-two")), 0, False)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite"
            with patch("launchpad_desktop.package_refresh.team_recipe_status", return_value=reviewed):
                compare_team_recipe("team", "recipe-one", Event(), Cache(path))
            cached = with_cached_team_statuses(Cache(path), "team", listing)
            self.assertEqual(cached.package_upload_rejections, ("recipe-one",))
            counts = overview_page_counts(cached, "recipes")
            self.assertEqual((counts["available"], counts["failed"]), (1, 1))
            self.assertFalse(with_cached_team_statuses(Cache(path), "other", listing).package_upload_rejections)
            for partial in (replace(target, observed_recipe_build="", observed_recipe_state=""),
                            replace(target, observed_recipe_state="Needs building")):
                with patch("launchpad_desktop.package_refresh.team_recipe_status", return_value=replace(
                        reviewed, rows=(RefreshRow(("plugin",), reviewed=partial),))):
                    compare_team_recipe("team", "recipe-one", Event(), Cache(path))
                self.assertEqual(with_cached_team_statuses(Cache(path), "team", listing).package_upload_rejections,
                                 ("recipe-one",))
            healthy = replace(reviewed, rows=(RefreshRow(("plugin",), reviewed=replace(
                target, observed_recipe_state="Successfully built")),))
            with patch("launchpad_desktop.package_refresh.team_recipe_status", return_value=healthy):
                compare_team_recipe("team", "recipe-one", Event(), Cache(path))
            self.assertFalse(with_cached_team_statuses(Cache(path), "team", listing).package_upload_rejections)
            with patch("launchpad_desktop.package_refresh.team_recipe_status", return_value=reviewed):
                compare_team_recipe("team", "recipe-one", Event(), Cache(path))
            Cache(path).invalidate_package_status("team", team_cache_key("recipe-one"))
            self.assertFalse(with_cached_team_statuses(Cache(path), "team", listing).package_upload_rejections)

    def test_upload_rejection_evidence_is_independent_of_aggregate_status(self):
        from launchpad_desktop.package_refresh import comparison_from_page, review_upload_rejection, recipe_review_upload_cleared
        target = replace(self.target("build_available"), recipe="recipe-one",
                         observed_recipe_build="recipe-build/1", observed_recipe_state="Successfully built")
        def review(*targets):
            page = DetailPage("Status", (), tuple(RefreshRow(("plugin",), reviewed=t) for t in targets), 0, False)
            return replace(comparison_from_page("repo", page), checked_at="now")
        partial = replace(target, series="second", observed_recipe_build="", observed_recipe_state="")
        rejected = replace(partial, observed_recipe_build="recipe-build/2", observed_recipe_state="Failed to upload")
        self.assertIsNone(review_upload_rejection(review(target, partial)))
        self.assertIs(review_upload_rejection(review(target, rejected)), True)
        self.assertIs(review_upload_rejection(review(target)), False)
        self.assertEqual(recipe_review_upload_cleared(review(target, partial)), frozenset())
        self.assertEqual(recipe_review_upload_cleared(review(target)), frozenset(("recipe-one",)))

    def test_single_problem_uses_exact_nonstale_build_identity(self):
        from launchpad_desktop.build_management import FailedBuild
        from launchpad_desktop.package_refresh import comparison_from_page, package_single_problem
        target = replace(self.target("failed"), recipe="recipe-one",
                         observed_recipe_build="recipe-build/1", observed_recipe_state="Failed to build",
                         failed_builds=(FailedBuild("recipe", "recipe-build/1", "https://launchpad.net/log", "Failed to build"),))
        def review(*targets):
            return comparison_from_page("repo", DetailPage("Status", (), tuple(
                RefreshRow(("plugin",), reviewed=t) for t in targets), 0, False))
        self.assertEqual(package_single_problem(review(target))["link"], "recipe-build/1")
        self.assertEqual(package_single_problem(review(target, target))["link"], "recipe-build/1")
        other = replace(target, observed_recipe_build="recipe-build/2", failed_builds=())
        self.assertEqual(package_single_problem(review(target, other)), {})
        self.assertEqual(package_single_problem(review(replace(target, recipe_check="stale"))), {})
        self.assertEqual(package_single_problem(review(replace(target, observed_recipe_state="Cancelled build", failed_builds=()))), {})
        self.assertEqual(package_single_problem(None), {})

    def test_running_recipe_build_does_not_hide_last_completed_upload_rejection(self):
        from launchpad_desktop.build_management import FailedBuild
        from launchpad_desktop.package_refresh import (comparison_from_page, observed_upload_rejection,
            package_source_states, review_upload_rejection, recipe_review_upload_rejections)
        target = replace(self.target("building"), recipe="recipe-one",
                         observed_recipe_build="recipe-build/2", observed_recipe_state="Currently building",
                         failed_builds=(FailedBuild("recipe", "recipe-build/1", "", "Failed to upload"),))
        def review(value):
            page = DetailPage("Status", (), (RefreshRow(("plugin",), reviewed=value),), 0, False)
            return replace(comparison_from_page("repo", page), checked_at="now")
        self.assertTrue(observed_upload_rejection(target))
        self.assertIs(review_upload_rejection(review(target)), True)
        self.assertEqual(recipe_review_upload_rejections(review(target)), frozenset(("recipe-one",)))
        source = package_source_states(review(target))[0]
        self.assertTrue(source["uploadRejected"])
        self.assertEqual(source["buildState"], "Currently building")
        self.assertEqual([(b["link"], b["state"]) for b in source["builds"]],
                         [("recipe-build/2", "Currently building"), ("recipe-build/1", "Failed to upload")])
        self.assertFalse(observed_upload_rejection(replace(target, recipe_check="stale")))
        binary = replace(target, failed_builds=(FailedBuild("binary", "binary-build/1", "", "Failed to upload"),))
        self.assertFalse(observed_upload_rejection(binary))
        self.assertIsNone(review_upload_rejection(review(binary)))
        completed = replace(target, observed_recipe_state="Successfully built", failed_builds=())
        self.assertIs(review_upload_rejection(review(completed)), False)

    def test_batch_refresh_keeps_distinct_targets_and_uncertain_results(self):
        from launchpad_desktop.package_refresh import refresh_package_batch
        first = self.target("build_available")
        second = replace(first, recipe="other-recipe")
        cancel = Event()
        with patch("launchpad_desktop.package_refresh.advance_refresh",
                   side_effect=[WriteUnconfirmed(), "Build angefordert"]) as advance:
            result = refresh_package_batch("member", "owner", (first, first, second), cancel)
        self.assertEqual(len(result), 2)
        self.assertIn("unbestätigt", result[0][1])
        self.assertEqual(result[1], (second, "Build angefordert"))
        self.assertEqual(advance.call_count, 2)
        self.assertEqual(advance.call_args.kwargs["owner"], "owner")


    def test_public_repository_review_reuses_exact_recipe_status(self):
        from launchpad_desktop.package_refresh import compare_repository, with_cached_team_statuses
        target = self.target("build_available")
        reviewed = DetailPage("Status", (), (RefreshRow(("plugin",), reviewed=target),), 0, False)
        listing = DetailPage("Recipes", (), (DetailRow(("plugin",), recipe_link=target.recipe),
                             DetailRow(("unrelated",), recipe_link="unrelated")), 0, False)
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory) / "cache.sqlite")
            with patch("launchpad_desktop.package_refresh.refresh_page", return_value=reviewed):
                result = compare_repository("owner", ("", target.github, "push"), Event(), cache)
            self.assertEqual(with_cached_team_statuses(cache, "owner", listing).package_statuses,
                             ((target.recipe, "available", result.checked_at, False),))
            self.assertEqual(with_cached_team_statuses(cache, "other", listing).package_statuses, ())


    def test_gateway_read_retry_is_bounded_and_phase_specific(self):
        from unittest.mock import Mock
        from urllib.error import HTTPError
        from launchpad_desktop.package_refresh import _read_package_phase, PackageReadError
        from launchpad_desktop.launchpad import Cancelled
        error = HTTPError("https://example.invalid", 504, "Gateway timeout", {}, None)
        cancel = Mock()
        cancel.is_set.return_value = False
        cancel.wait.return_value = False
        reader = Mock(side_effect=[error, "observed"])
        self.assertEqual(_read_package_phase("Launchpad-Rezept", cancel, reader), "observed")
        self.assertEqual(reader.call_count, 2)
        reader = Mock(side_effect=error)
        with self.assertRaisesRegex(PackageReadError, "Launchpad-Rezept: HTTP 504"):
            _read_package_phase("Launchpad-Rezept", cancel, reader)
        self.assertEqual(reader.call_count, 2)
        reader = Mock(side_effect=HTTPError("https://example.invalid", 403, "Forbidden", {}, None))
        with self.assertRaisesRegex(PackageReadError, "GitHub-Branch: HTTP 403"):
            _read_package_phase("GitHub-Branch", cancel, reader)
        self.assertEqual(reader.call_count, 1)
        reader = Mock(side_effect=TimeoutError("private URL must not be copied"))
        with self.assertRaisesRegex(PackageReadError, "^Launchpad-Ref: TimeoutError$"):
            _read_package_phase("Launchpad-Ref", cancel, reader)
        self.assertEqual(reader.call_count, 1)
        cancel.wait.return_value = True
        reader = Mock(side_effect=error)
        with self.assertRaises(Cancelled):
            _read_package_phase("Launchpad-Rezept", cancel, reader)
        self.assertEqual(reader.call_count, 1)


    def test_import_equality_is_independent_of_package_currency(self):
        from launchpad_desktop.package_refresh import package_source_states
        target = self.target("build_available")
        def states(t):
            row = RefreshRow(("recipe",), reviewed=t)
            return package_source_states(comparison_from_page(t.github, DetailPage("Status", (), (row,), 0, False)))
        self.assertEqual(states(target)[0]["relation"], "equal")
        self.assertEqual(states(target)[0]["state"], "available")
        from launchpad_desktop.package_refresh import package_next_step
        changed = replace(target, evidence="Launchpad meldet weitere Rezeptänderungen. Quellpaket nicht vollständig lesbar: ModuleNotFoundError")
        advice = package_next_step(changed)
        self.assertIn("Änderungen am Baurezept", advice)
        self.assertIn("neuen Paketbau", advice)
        self.assertIn("kein nachgewiesener Baufehler", advice)
        self.assertNotIn("ModuleNotFoundError", advice)
        self.assertIn("Quellcode", package_next_step(replace(target, state="import_available")))
        self.assertIn("Fehlerprotokoll", package_next_step(replace(target, state="failed")))
        self.assertIn("Kein weiterer Bau", package_next_step(replace(target, state="building")))
        self.assertIn("erneut prüfen", package_next_step(replace(target, recipe_check="stale")))
        self.assertIn("new build", package_next_step(changed, False))
        self.assertEqual(states(replace(target, state="failed"))[0]["state"], "failed")
        self.assertEqual(states(replace(target, imported_sha="b", import_comparison="ahead"))[0]["relation"], "ahead")
        self.assertEqual(states(replace(target, imported_sha="b"))[0]["relation"], "different")
        self.assertEqual(states(replace(target, imported_sha=""))[0]["relation"], "unknown")
        self.assertEqual(states(target)[0]["built"], "")
        observed = states(replace(target, observed_recipe_build="recipe-build/1", observed_recipe_state="Needs building",
                                  binary_publication_state="waiting"))[0]
        self.assertEqual(observed["buildState"], "Needs building")
        self.assertEqual(observed["publicationState"], "waiting")
        self.assertEqual(observed["builds"], [{"kind": "recipe", "link": "recipe-build/1", "state": "Needs building", "architecture": ""}])
        self.assertFalse(observed["sourcePublished"])


class RecipeComponentNotesTests(unittest.TestCase):
    def test_explicit_and_default_launchpad_refs_are_read_once(self):
        from threading import Event
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.package_refresh import recipe_component_notes
        repo = Mock(default_branch="refs/heads/main")
        repo.getRefByPath.return_value = object()
        lp = SimpleNamespace(git_repositories=Mock())
        lp.git_repositories.getByPath.return_value = repo
        text = ("# git-build-recipe format 0.4 deb-version {revtime}\n"
                "lp:core main\nmerge packaging lp:~alice/core/+git/packaging debian\n"
                "nest nested lp:~alice/core/+git/packaging vendor debian\n"
                "nest-part default lp:~alice/core/+git/packaging debian\n")
        notes = recipe_component_notes(lp, text, Event())
        self.assertIn("refs/heads/debian vorhanden.", notes[1])
        self.assertIn("refs/heads/main vorhanden.", notes[3])
        self.assertEqual(lp.git_repositories.getByPath.call_count, 1)
        self.assertEqual(repo.getRefByPath.call_count, 2)

    def test_external_and_unresolved_revisions_do_not_trigger_requests(self):
        from threading import Event
        from types import SimpleNamespace
        from unittest.mock import Mock
        from launchpad_desktop.package_refresh import recipe_component_notes
        lp = SimpleNamespace(git_repositories=Mock())
        notes = recipe_component_notes(lp, "lp:core\nmerge external https://example.org/repo main\n"
                                      "merge pinned lp:other revtime:2355\nrun something\n", Event())
        self.assertIn("nicht als Launchpad", notes[1])
        self.assertIn("nicht automatisch auflösbar", notes[2])
        self.assertIn("Ausführung wird nicht geprüft", notes[3])
        lp.git_repositories.getByPath.assert_not_called()


class PackageChainTrackingTests(unittest.TestCase):
    target = PackageRefreshTests.target
    def test_build_receipt_is_persistent_and_exact_target_scoped(self):
        target = self.target("build_available")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite3"
            with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(target,)), \
                 patch("launchpad_desktop.package_refresh.request_recipe_build", return_value=("build-link", "Needs building")):
                advance_refresh("owner", target, Event(), cache=Cache(path))
            reopened = Cache(path)
            self.assertEqual(reopened.load_refresh_build("owner", target)["link"], "build-link")
            for changed in (replace(target, github_sha="b"), replace(target, series="other"),
                            replace(target, text="changed"), replace(target, archive="other")):
                self.assertIsNone(reopened.load_refresh_build("owner", changed))
            self.assertIsNone(reopened.load_refresh_build("other", target))
            with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(target,)):
                readback = refresh_page("owner", (target.repository, target.github), Event(), target.recipe, cache=reopened)
            self.assertEqual(readback.rows[0].reviewed.build_receipt[:3], ("accepted", "build-link", "Needs building"))
            self.assertEqual(readback.rows[0].reviewed.state, "build_available")

    def test_uncertain_build_receipt_never_claims_publication(self):
        from launchpad_desktop.package_refresh import package_chain_summary
        target = self.target("build_available")
        with TemporaryDirectory() as directory:
            cache = Cache(Path(directory) / "cache.sqlite3")
            with patch("launchpad_desktop.package_refresh.review_recipe", return_value=(target,)), \
                 patch("launchpad_desktop.package_refresh.request_recipe_build", side_effect=WriteUnconfirmed()):
                with self.assertRaises(WriteUnconfirmed):
                    advance_refresh("owner", target, Event(), cache=cache)
            self.assertEqual(cache.load_refresh_build("owner", target)["outcome"], "unconfirmed")
        chain = dict(package_chain_summary(replace(target, build_receipt=("unconfirmed", "", "", "now"))))
        self.assertIn("unbestätigt", chain["Lokaler Build-Auftragsbeleg"])
        self.assertEqual(chain["Quellpublikation"], "Nicht bestätigt")
        self.assertEqual(chain["Binär-Builds zum aktuellen Quellcommit"], "Nicht bestätigt")
        chain = dict(package_chain_summary(replace(target, recipe_check="stale", published_version="1",
                                                   published_sha=target.github_sha, binary_build_state="built")))
        self.assertTrue(chain["Quellpublikation"].startswith("Veraltet"))


    def test_exact_requested_build_reuses_matching_observation_or_reads_exact_link(self):
        from launchpad_desktop.package_refresh import observe_requested_build
        target = self.target("build_available")
        link = "https://api.launchpad.net/devel/~owner/+recipe/project/+build/42"
        target = replace(target, build_receipt=("accepted", link, "Needs building", "now"),
                         observed_recipe_build="older", observed_recipe_state="Failed to build")
        details = SimpleNamespace(link=link, kind="recipe", archive=target.archive,
                                  series="noble", state="Currently building")
        with patch("launchpad_desktop.package_refresh.read_build", return_value=details) as read:
            fresh = observe_requested_build(target, Event())
            read.assert_called_once_with(link, "recipe", unittest.mock.ANY)
            self.assertEqual(fresh.requested_build_state, "Currently building")
            self.assertEqual(fresh.state, "build_available")
            self.assertEqual(fresh.observed_recipe_state, "Failed to build")
            read.reset_mock()
            matching = replace(target, observed_recipe_build=link, observed_recipe_state="Successfully built")
            self.assertEqual(observe_requested_build(matching, Event()).requested_build_state, "Successfully built")
            read.assert_not_called()
            details.archive = "other"
            wrong = observe_requested_build(target, Event())
            self.assertFalse(wrong.requested_build_state)
            self.assertIn("stimmt nicht", wrong.requested_build_note)
            read.side_effect = TimeoutError()
            self.assertIn("nicht bestätigt", observe_requested_build(target, Event()).requested_build_note)


class KnownRecipeSelectionTests(unittest.TestCase):
    def test_known_selection_avoids_preliminary_team_lookup(self):
        from launchpad_desktop.package_refresh import compare_team_recipe
        selection = ("repo", "owner/project")
        target = PackageRefreshTests.target(self, "build_available")
        page = DetailPage("Test", (), (RefreshRow((), reviewed=target),), 0, False)
        cancelled = Event()
        with patch("launchpad_desktop.package_refresh.refresh_page", return_value=page) as refresh, \
             patch("launchpad_desktop.package_refresh.team_recipe_status") as lookup:
            result = compare_team_recipe("owner", "recipe", cancelled, known_selection=selection)
            refresh.assert_called_once_with("owner", selection, cancelled, "recipe", cache=None)
            lookup.assert_not_called()
            self.assertEqual(result.github, "recipe")
            self.assertEqual(result.state, "available")
        with patch("launchpad_desktop.package_refresh.refresh_page", side_effect=RecipeChanged("Import source changed")):
            with self.assertRaises(RecipeChanged):
                compare_team_recipe("owner", "recipe", cancelled, known_selection=selection)


class PackageGitHubReadTests(unittest.TestCase):
    def test_scoped_verified_actor_token_and_public_fallback(self):
        from launchpad_desktop.package_refresh import package_github_reads, _package_github_get
        cancelled = Event()
        with patch("launchpad_desktop.package_refresh._github_token", return_value="test-token") as token, \
             patch("launchpad_desktop.package_refresh._github_get", return_value=({}, False)) as read:
            with package_github_reads("alice"):
                _package_github_get("/repos/alice/core/branches/main", cancelled)
            token.assert_called_once_with("alice")
            read.assert_called_once_with("/repos/alice/core/branches/main", cancelled, token="test-token")
            read.reset_mock()
            _package_github_get("/repos/alice/core/branches/main", cancelled)
            read.assert_called_once_with("/repos/alice/core/branches/main", cancelled)
            token.side_effect = LookupError()
            read.reset_mock()
            with package_github_reads("alice"):
                _package_github_get("/repos/alice/core/branches/main", cancelled)
            read.assert_called_once_with("/repos/alice/core/branches/main", cancelled)

    def test_rate_limit_is_not_a_generic_forbidden_result(self):
        from urllib.error import HTTPError
        from launchpad_desktop.package_refresh import _read_package_phase, PackageReadError
        for code, headers, expected in ((403, {"X-RateLimit-Remaining": "0"}, "Anfragelimit erreicht"),
                                        (403, {}, "Zugriff verweigert"),
                                        (429, {}, "Anfragelimit erreicht")):
            def read():
                raise HTTPError("https://api.github.com", code, "", headers, None)
            with self.assertRaisesRegex(PackageReadError, expected):
                _read_package_phase("GitHub-Branch", Event(), read)


class BinaryRepairRecipeResolutionTests(unittest.TestCase):
    def test_missing_install_reference_uses_verified_public_repo_and_pinned_head(self):
        from launchpad_desktop.package_refresh import _missing_file_references, RepairReferenceRow
        from launchpad_desktop.launchpad import LogPreview
        path = "tools/helper.py"
        absent = "no literal entry in reconstructed archive tree"
        reconstructed = SimpleNamespace(patch_state="native", states={path: absent})
        preview = LogPreview("", False, (path, "../outside"))
        identity = (object(), "owner/demo", "a"*40)
        metadata = {"full_name": "owner/demo", "private": False, "default_branch": "main"}
        ref = {"name": "main", "commit": {"sha": "b"*40}}
        with patch("launchpad_desktop.package_refresh._package_github_get",
                   side_effect=[(metadata, {}), (ref, {})]) as getter, \
             patch("launchpad_desktop.packaging_draft.PinnedTree") as tree:
            tree.return_value.read.return_value = ("original script\n", "100755")
            rows = _missing_file_references(identity, reconstructed, preview, Event())
            tree.return_value.read.assert_called_once_with(path)
            self.assertEqual(tree.call_args.args[1], "b"*40)
        self.assertIn("not a verified current recipe target", rows[0].cells[1])
        self.assertIsInstance(rows[1], RepairReferenceRow)
        self.assertEqual(rows[1].content, "original script\n")
        self.assertIn("/blob/" + "b"*40, rows[1].cells[2])
        with patch("launchpad_desktop.package_refresh._package_github_get",
                   return_value=(dict(metadata, private=True), {})) as getter, \
             patch("launchpad_desktop.packaging_draft.PinnedTree") as tree:
            self.assertEqual(_missing_file_references(identity, reconstructed, preview, Event()), ())
            tree.assert_not_called()

    def test_missing_install_reference_falls_back_to_listed_descendant(self):
        from launchpad_desktop.package_refresh import _missing_file_references, RepairReferenceRow
        from launchpad_desktop.launchpad import LogPreview
        path = "tools/helper.py"
        reconstructed = SimpleNamespace(patch_state="native",
            states={path: "no literal entry in reconstructed archive tree"})
        identity = (object(), "owner/demo", "a"*40)
        metadata = {"full_name": "owner/demo", "private": False, "default_branch": "master"}
        ref = {"name": "master", "commit": {"sha": "b"*40}}
        listed = [{"name": "master", "commit": {"sha": "b"*40}},
                  {"name": "main", "commit": {"sha": "c"*40}}]
        with patch("launchpad_desktop.package_refresh._package_github_get",
                   side_effect=[(metadata, {}), (ref, {}), (listed, {}), ({"status": "ahead"}, {})]) as getter, \
             patch("launchpad_desktop.packaging_draft.PinnedTree") as tree:
            tree.return_value.read.side_effect = [(None, None), ("script\n", "100755")]
            rows = _missing_file_references(identity, reconstructed, LogPreview("", False, (path,)), Event())
        refs = [row for row in rows if isinstance(row, RepairReferenceRow)]
        self.assertEqual([(r.path, r.commit, r.mode) for r in refs], [(path, "c"*40, "100755")])
        self.assertTrue(any(r.cells[0] == "Reference fallback" for r in rows))
        self.assertIn("/compare/" + "a"*40 + "..." + "c"*40, getter.call_args.args[0])
        with patch("launchpad_desktop.package_refresh._package_github_get",
                   side_effect=[(metadata, {}), (ref, {}), (listed, {}), ({"status": "diverged"}, {})]), \
             patch("launchpad_desktop.packaging_draft.PinnedTree") as tree:
            tree.return_value.read.return_value = (None, None)
            rows = _missing_file_references(identity, reconstructed, LogPreview("", False, (path,)), Event())
            self.assertFalse(any(isinstance(r, RepairReferenceRow) for r in rows))
            self.assertEqual(tree.call_count, 1)

    def test_missing_install_restoration_and_newer_recipe_source(self):
        from launchpad_desktop.package_refresh import (_review_missing_install_repair, PackagingRepair,
            RepairReferenceRow, PackagingRepairRow, RepairExistingSourceRow)
        from launchpad_desktop.packaging_draft import DraftFile
        from launchpad_desktop.launchpad import LogPreview, missing_install_files
        from unittest.mock import Mock
        path, manifest = "tools/helper.sh", "debian/install"
        text = path + " usr/bin\n"
        payload = "#!/bin/sh\necho original\n"
        raw = ("dh_install: warning: demo missing files: " + path + "\n"
               "dh_install: error: missing files, aborting\n")
        preview = LogPreview(raw, False, missing_install_files(raw))
        reconstructed = SimpleNamespace(patch_state="native",
            states={path: "no literal entry in reconstructed archive tree"}, files={manifest: text})
        target = PackagingRepair("owner/demo", "packaging", "a"*40, "a"*40, "", "", "", "id")
        reference = RepairReferenceRow(("Reference file", path, ""), path=path, content=payload,
                                       repository="owner/demo", commit="b"*40, mode="100755")
        historical = Mock()
        historical.read.side_effect = lambda p: (text, "100644") if p == manifest else (None, None)
        new = Mock()
        new.read.side_effect = lambda p: (text, "100644") if p == manifest else (payload, "100755")
        with patch("launchpad_desktop.package_refresh._package_github_get",
                   return_value=({"name": "packaging", "commit": {"sha": "a"*40}}, {})), \
             patch("launchpad_desktop.packaging_draft.PinnedTree", return_value=historical), \
             patch("launchpad_desktop.packaging_draft.prepare_files",
                   return_value=("id", "c"*40, (DraftFile(path, None, payload, "100755"),), "diff", None)) as prepare:
            row = _review_missing_install_repair(target, reconstructed, preview, (reference,), Event())
            self.assertIsInstance(row, PackagingRepairRow)
            self.assertEqual(row.reviewed.draft.repair_paths, (path,))
            self.assertEqual(prepare.call_args.kwargs["repair_restorations"], {path: (payload, "100755")})
            self.assertIn("b"*40, row.reviewed.diff)
        with patch("launchpad_desktop.package_refresh._package_github_get",
                   side_effect=[({"name": "packaging", "commit": {"sha": "d"*40}}, {}),
                                ({"status": "ahead"}, {})]), \
             patch("launchpad_desktop.packaging_draft.PinnedTree", side_effect=[historical, new]), \
             patch("launchpad_desktop.packaging_draft.prepare_files") as prepare:
            row = _review_missing_install_repair(target, reconstructed, preview, (), Event())
            self.assertIsInstance(row, RepairExistingSourceRow)
            self.assertEqual(row.reviewed.head, "d"*40)
            self.assertIsNone(row.reviewed.draft)
            prepare.assert_not_called()
        # A newer branch that still lacks the file is eligible only when
        # the historical installation declaration has not changed.
        with patch("launchpad_desktop.package_refresh._package_github_get",
                   side_effect=[({"name": "packaging", "commit": {"sha": "d"*40}}, {}),
                                ({"status": "ahead"}, {})]), \
             patch("launchpad_desktop.packaging_draft.PinnedTree", side_effect=[historical, historical]), \
             patch("launchpad_desktop.packaging_draft.prepare_files",
                   return_value=("id", "c"*40, (DraftFile(path, None, payload, "100755"),), "diff", None)) as prepare:
            row = _review_missing_install_repair(target, reconstructed, preview, (reference,), Event())
            self.assertIsInstance(row, PackagingRepairRow)
            self.assertEqual(row.reviewed.base_sha, "a"*40)
            self.assertEqual(row.reviewed.head, "d"*40)
            self.assertEqual(row.reviewed.draft.head, "d"*40)
            self.assertEqual(prepare.call_args.args[0].head, "d"*40)
        changed = Mock()
        changed.read.side_effect = lambda p: ("different\n", "100644") if p == manifest else (None, None)
        with patch("launchpad_desktop.package_refresh._package_github_get",
                   side_effect=[({"name": "packaging", "commit": {"sha": "d"*40}}, {}),
                                ({"status": "ahead"}, {})]), \
             patch("launchpad_desktop.packaging_draft.PinnedTree", side_effect=[historical, changed]), \
             patch("launchpad_desktop.packaging_draft.prepare_files") as prepare:
            self.assertIsNone(_review_missing_install_repair(target, reconstructed, preview, (reference,), Event()))
            prepare.assert_not_called()

    def test_alternative_main_has_exact_packaging_and_missing_scripts(self):
        from launchpad_desktop.package_refresh import (_review_recipe_branch_update, PackagingRepair,
            RepairReferenceRow, RepairExistingSourceRow, _replace_recipe_branch)
        from unittest.mock import Mock
        old, new, tree_sha = "4d6371681eaae7fa00fd82434edc9564fcafd6fe", "f3f4412d750fdc62319e95fcc4886b7218e8f5ad", "f"*40
        paths = ("tools/apply_cefbrowser_zdf_controls_fix.py", "tools/detect_cefbrowser_static_root.py",
                 "tools/install_cefbrowser_zdf_controls_fix.sh")
        text = "# git-build-recipe format 0.4 deb-version 1\nlp:~owner/demo/+git/demo work/old\n"
        base = "https://api.launchpad.net/devel/"
        target = PackagingRepair("owner/demo", "work/old", old, old, "", "", "", "id",
            lp_repository=base+"repository", recipe=base+"recipe", recipe_owner="owner",
            recipe_text=text, import_link=base+"import", archive=base+"archive", series=base+"noble")
        recipe = SimpleNamespace(self_link=target.recipe, recipe_text=text,
            base_git_repository_link=target.lp_repository, daily_build_archive_link=target.archive,
            distroseries=(base+"noble", base+"resolute"), build_daily=True, deb_version_template="1")
        reference = RepairReferenceRow(("Reference file", paths[0], ""), path=paths[0], content="script\n",
                                       repository=target.repository, commit=new, mode="100755", branch="main")
        def tree(sha):
            pinned = Mock(root="root")
            pinned._tree.side_effect = lambda key: (
                {"debian": {"type": "tree", "mode": "040000", "sha": sha}} if key == "root" else
                {name: {"type": "blob", "mode": mode, "sha": "a"*40}
                 for name, mode in (("control", "100644"), ("rules", "100755"), ("changelog", "100644"))})
            pinned.read.return_value = ("script\n", "100755")
            return pinned
        with patch("launchpad_desktop.package_refresh._package_github_get", return_value=({"status": "ahead"}, {})), \
             patch("launchpad_desktop.packaging_draft.PinnedTree", return_value=tree(tree_sha)):
            row = _review_recipe_branch_update(target, recipe, old, tree(tree_sha), paths, (reference,), Event())
        self.assertIsInstance(row, RepairExistingSourceRow)
        self.assertEqual(row.reviewed.branch, "main")
        self.assertEqual(row.reviewed.head, new)
        self.assertEqual(row.reviewed.recipe_update.series, (base+"noble", base+"resolute"))
        self.assertEqual(row.reviewed.recipe_text, text.replace("work/old", "main"))
        self.assertIn("Kein GitHub-Commit", row.reviewed.diff)
        self.assertIn(base+"resolute", row.reviewed.diff)
        self.assertEqual(_replace_recipe_branch(text + "nest-part pkg lp:other debian debian master\n", "work/old", "main"), "")
        for state, sha in (("diverged", tree_sha), ("ahead", "e"*40)):
            with patch("launchpad_desktop.package_refresh._package_github_get", return_value=({"status": state}, {})), \
                 patch("launchpad_desktop.packaging_draft.PinnedTree", return_value=tree(sha)):
                self.assertIsNone(_review_recipe_branch_update(target, recipe, old, tree(tree_sha), paths, (reference,), Event()))

    def test_existing_dependency_candidate_uses_current_recipe_before_other_branches(self):
        from launchpad_desktop.package_refresh import (_review_existing_control_repair,
            PackagingRepair, RepairExistingSourceRow, _control_candidate)
        from launchpad_desktop.launchpad import LogPreview, build_log_findings
        from unittest.mock import Mock
        raw = "/usr/bin/ld: cannot find -lssl: No such file or directory\n"
        preview = LogPreview(raw, False, findings=build_log_findings(raw))
        before = "Source: demo\nBuild-Depends: debhelper-compat (= 13)\n"
        _, _, after = _control_candidate(preview, before)
        target = PackagingRepair("owner/demo", "main", "a"*40, "a"*40, "", "", "", "id")
        old, new = Mock(), Mock()
        old.read.return_value = (before, "100644")
        new.read.return_value = (after, "100644")
        with patch("launchpad_desktop.package_refresh._package_github_get",
                   side_effect=[({"name": "main", "commit": {"sha": "b"*40}}, {}), ({"status": "ahead"}, {})]), \
             patch("launchpad_desktop.packaging_draft.PinnedTree", side_effect=[old, new]), \
             patch("launchpad_desktop.package_refresh._review_recipe_branch_update") as alternative:
            row = _review_existing_control_repair(target, preview, before, None, Event())
        self.assertIsInstance(row, RepairExistingSourceRow)
        self.assertEqual(row.reviewed.head, "b"*40)
        self.assertIn("libssl-dev", row.cells[1])
        alternative.assert_not_called()

    def test_alternative_dependency_change_only_allows_exact_control(self):
        from launchpad_desktop.package_refresh import (_review_recipe_branch_update,
            PackagingRepair, RepairExistingSourceRow)
        from unittest.mock import Mock
        base = "https://api.launchpad.net/devel/"
        text = "lp:~owner/demo/+git/demo old\n"
        target = PackagingRepair("owner/demo", "old", "a"*40, "a"*40, "", "", "", "id",
            lp_repository=base+"repo", recipe=base+"recipe", recipe_owner="owner",
            recipe_text=text, import_link=base+"import", archive=base+"archive", series=base+"noble")
        recipe = SimpleNamespace(self_link=target.recipe, recipe_text=text, base_git_repository_link=target.lp_repository,
            daily_build_archive_link=target.archive, distroseries=(target.series,), build_daily=False, deb_version_template="1")
        before = "Source: demo\nBuild-Depends: debhelper-compat (= 13)\n"
        after = before.replace("13)", "13), libssl-dev")
        def tree(sha, control, rules_sha="c"*40):
            pinned = Mock(root="root")
            pinned._tree.side_effect = lambda key: (
                {"debian": {"type": "tree", "mode": "040000", "sha": sha}} if key == "root" else {
                    "control": {"type": "blob", "mode": "100644", "sha": sha},
                    "rules": {"type": "blob", "mode": "100755", "sha": rules_sha},
                    "changelog": {"type": "blob", "mode": "100644", "sha": "d"*40},
                    "patches": {"type": "tree", "mode": "040000", "sha": "e"*40}})
            pinned.read.return_value = (control, "100644")
            return pinned
        old = tree("f"*40, before)
        listed = [{"name": "main", "commit": {"sha": "b"*40}}]
        def getter(path, cancelled, params=None):
            if path.endswith("/branches"):
                return listed, {}
            if "/compare/" in path:
                return {"status": "ahead"}, {}
            return {"name": "unavailable"}, {}
        for candidate, valid in ((tree("9"*40, after), True),
                                 (tree("9"*40, after, "1"*40), False),
                                 (tree("9"*40, before), False)):
            with patch("launchpad_desktop.package_refresh._package_github_get", side_effect=getter), \
                 patch("launchpad_desktop.packaging_draft.PinnedTree", return_value=candidate):
                result = _review_recipe_branch_update(target, recipe, target.head, old, (), (), Event(),
                                                      expected_control=after)
            if valid:
                self.assertIsInstance(result, RepairExistingSourceRow)
                self.assertEqual(result.reviewed.branch, "main")
                self.assertIn("Build-Depends", result.cells[1])
            else:
                self.assertIsNone(result)

    def test_branch_update_uses_recipe_owner_once_before_refresh(self):
        from launchpad_desktop.package_refresh import (PackagingRepair, RepairReceipt, RecipeBranchUpdate,
            RepairCycle, advance_repair_cycle, apply_recipe_branch_update)
        base = "https://api.launchpad.net/devel/"
        old_text = "lp:~owner/demo/+git/demo old\n"
        new_text = old_text.replace(" old", " main")
        update = RecipeBranchUpdate("old", "a"*40, old_text, (base+"noble", base+"resolute"), True, "1", "c"*40)
        target = PackagingRepair("owner/demo", "main", "a"*40, "b"*40, "", "", "", "id",
            lp_repository=base+"repo", recipe=base+"recipe", recipe_owner="owner", recipe_text=new_text,
            import_link=base+"import", archive=base+"archive", series=base+"noble", recipe_update=update, auto_followup=True)
        receipt = RepairReceipt(target, target.head)
        with patch("launchpad_desktop.package_refresh.apply_recipe_branch_update") as write, \
             patch("launchpad_desktop.package_refresh.repair_followup_page") as follow:
            first = advance_repair_cycle("owner", RepairCycle(receipt), Event())
            self.assertTrue(first.cycle.recipe_updated)
            self.assertEqual(first.cycle.receipt, receipt)
            write.assert_called_once()
            follow.assert_not_called()
            follow.return_value = SimpleNamespace(phase="waiting", rows=())
            advance_repair_cycle("owner", first.cycle, Event())
            write.assert_called_once()
            follow.assert_called_once()
        with patch("launchpad_desktop.operations.save_recipe_text") as save:
            apply_recipe_branch_update("owner", receipt, Event())
        self.assertEqual(save.call_args.args[1], (target.recipe, old_text, new_text))
        verify = save.call_args.kwargs["verify"]
        recipe = SimpleNamespace(self_link=target.recipe, recipe_text=old_text+"# changed\n",
            owner_link=base+"~owner", base_git_repository_link=target.lp_repository,
            daily_build_archive_link=target.archive, distroseries=update.series,
            build_daily=True, deb_version_template="1")
        with self.assertRaises(RecipeChanged):
            verify(None, recipe)
        recipe.recipe_text = old_text
        recipe.distroseries = (base+"noble",)
        with self.assertRaises(RecipeChanged):
            verify(None, recipe)

    def test_manifest_target_must_be_unique_and_complete(self):
        from launchpad_desktop.package_refresh import _recipe_from_binary_manifest
        base = "https://api.launchpad.net/devel/"
        repo = SimpleNamespace(unique_name="~owner/demo/+git/demo", self_link=base+"repo",
                               code_import_link=base+"import", default_branch="refs/heads/main")
        url = "lp:" + repo.unique_name
        manifest = "# git-build-recipe format 0.4 deb-version 1\n" + url + " git-commit:" + "a"*40
        entry = SimpleNamespace(url="https://github.com/owner/demo.git", git_repository_link=repo.self_link,
                                review_status="Reviewed")
        archive, series = base+"archive", base+"series"
        recipe = SimpleNamespace(self_link=base+"recipe", base_git_repository_link=repo.self_link,
                                 daily_build_archive_link=archive, distroseries=(series,), recipe_text=url+" main")
        other = replace(DetailRow(("other", "owner", "Basisrepository", archive), recipe_link=base+"other"))
        row = DetailRow(("demo", "owner", "Basisrepository", archive), recipe_link=recipe.self_link)
        page = DetailPage("recipes", (), (row,), 0, False, repository_link=repo.self_link)
        values = {repo.code_import_link: entry, recipe.self_link: recipe,
                  base+"other": SimpleNamespace(**{**vars(recipe), "self_link": base+"other"})}
        lp = SimpleNamespace(git_repositories=SimpleNamespace(getByPath=lambda path: repo), load=values.__getitem__)
        with patch("launchpad_desktop.package_refresh.repository_recipes", return_value=page):
            self.assertEqual(_recipe_from_binary_manifest(lp, manifest, archive, series, Event()), recipe.self_link)
            self.assertEqual(_recipe_from_binary_manifest(lp, manifest, archive, "other-series", Event()), "")
        for invalid in (replace(page, has_next=True), replace(page, rows=(row, other))):
            with patch("launchpad_desktop.package_refresh.repository_recipes", return_value=invalid):
                self.assertEqual(_recipe_from_binary_manifest(lp, manifest, archive, series, Event()), "")


class CompactPackagePresentationTests(unittest.TestCase):
    def test_four_stage_summary_never_infers_publication_from_build_success(self):
        from dataclasses import replace
        from launchpad_desktop.package_refresh import RefreshTarget, package_stage_summary
        target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "", "import", "main",
                               "head", "head", "ppa", "noble", "package_current",
                               observed_recipe_build="build/1", observed_recipe_state="Successfully built",
                               published_version="1", published_sha="old", binary_build_state="built",
                               binary_publication_state="observed")
        de = package_stage_summary(target)
        self.assertIn("Git-Import: Aktueller Quellcode übernommen", de)
        self.assertIn("Letzter Quellpaketbau: Erfolgreich gebaut", de)
        self.assertIn("Binärpaketbau (aktueller Quellstand): Nicht bestätigt", de)
        self.assertNotIn("Binärpakete im PPA nachgewiesen", de)
        exact = replace(target, published_sha="head")
        self.assertIn("Publication: Binary packages verified in PPA", package_stage_summary(exact, False))
        waiting = replace(exact, binary_publication_state="waiting")
        self.assertIn("Veröffentlichung: Veröffentlichung ausstehend", package_stage_summary(waiting))
        self.assertTrue(package_stage_summary(replace(exact, recipe_check="stale")).startswith("Letzter bekannter Stand"))
        no_attempt = replace(exact, observed_recipe_build="")
        self.assertIn("Letzter Quellpaketbau: Nicht bestätigt", package_stage_summary(no_attempt))

    def test_only_exact_current_publication_is_presented_as_current(self):
        from dataclasses import replace
        from launchpad_desktop.package_refresh import RefreshTarget, RefreshRow, package_status_card
        target = RefreshTarget("owner/demo", "repo", "recipe", "demo", "", "import", "main",
                               "head", "head", "ppa", "noble", "package_current",
                               published_version="1", published_sha="old", binary_publication_state="observed")
        card = lambda t: package_status_card(RefreshRow((), reviewed=t))
        self.assertEqual(card(target)["state"], "publication_unknown")
        self.assertFalse(card(target)["publicationConfirmed"])
        self.assertEqual(card(replace(target, published_sha="head"))["state"], "package_current")
        self.assertEqual(card(replace(target, recipe_check="stale"))["state"], "unknown")
