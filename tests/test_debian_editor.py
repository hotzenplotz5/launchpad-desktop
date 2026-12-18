"""Native Debian editor contracts: exact text, target and multi-file draft."""
from dataclasses import replace
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch

from launchpad_desktop.launchpad import RecipeChanged
from launchpad_desktop.package_refresh import RefreshTarget
from launchpad_desktop.packaging_draft import (DebianEditorSource, DraftFile,
    editor_target_supported, prepare_debian_editor, read_debian_editor, editor_package_metadata)
from launchpad_desktop.project_assistant import PackageSetupValidation


class DebianEditorTests(TestCase):
    def setUp(self):
        self.target = RefreshTarget("owner/demo", "repo",
            "https://api.launchpad.net/devel/~owner/+recipe/demo", "demo",
            "# git-build-recipe format 0.4 deb-version {debupstream}\nlp:demo main",
            "import", "main", "a"*40, "a"*40, "ppa", "noble", "build_available",
            recipe_check="base_target_confirmed")
        self.files = {
            "debian/control": ("Source: demo\nPackage: demo\nBuild-Depends: make\n", "100644"),
            "debian/changelog": ("demo (1.0-1) unstable; urgency=medium\n", "100644"),
            "debian/rules": ("#!/usr/bin/make -f\n%:\n\tdh $@\n", "100755"),
            "debian/copyright": ("License: GPL-2+\n", "100644")}
        self.pinned = Mock(root="b"*40)
        self.pinned.read.side_effect = lambda path: self.files[path]
        self.meta = {"node_id": "id"}
        self.snapshot = DebianEditorSource(self.target, "id", self.pinned.root,
            tuple(DraftFile(path, value, value, mode) for path, (value, mode) in self.files.items()))

    def test_metadata_keeps_declared_dependency_scope_and_syntax(self):
        files = {
            "debian/control": "Source: demo\nMaintainer: Example <x@example.invalid>\n"
                              "Build-Depends: make,\n gcc (>= 12) | clang [amd64] <!nocheck>\n"
                              "# comment\n\nPackage: demo\nArchitecture: any\n"
                              "Depends: \u0024{shlibs:Depends}, libc6\n\nPackage: demo-data\n"
                              "Architecture: all\nDepends: demo (= \u0024{binary:Version})\n",
            "debian/changelog": "demo (1:2.0-3) unstable; urgency=medium\n"}
        source, binaries, version = editor_package_metadata(files)
        self.assertEqual(version, "1:2.0-3")
        self.assertEqual(source["build-depends"], "make,\ngcc (>= 12) | clang [amd64] <!nocheck>")
        self.assertEqual(binaries[0]["depends"], "\u0024{shlibs:Depends}, libc6")
        self.assertEqual(binaries[1]["depends"], "demo (= \u0024{binary:Version})")
        self.assertNotIn("depends", source)
        self.assertEqual(editor_package_metadata({**files, "debian/changelog": "other (1) unstable; urgency=low\n"})[2], "")
        self.assertEqual(editor_package_metadata({"debian/control": files["debian/control"]})[2], "")
        self.assertIsNone(editor_package_metadata({}))
        self.assertIsNone(editor_package_metadata({"debian/control": "Source: demo\nsource: other\n"}))
        self.assertIsNone(editor_package_metadata({"debian/control": "Source: demo\n\nDepends: foo\n"}))

    def test_common_editor_facts_and_bounded_local_diff(self):
        from launchpad_desktop.packaging_draft import editor_metadata_facts, editor_local_diff
        control = ("Source: demo\nMaintainer: Example <example@example.org>\n"
                   "Build-Depends: make\nBuild-Conflicts: old-tool\n\n"
                   "Package: demo-bin\nArchitecture: any\nDepends: libc6\nRecommends: extra\n")
        facts, dependencies = editor_metadata_facts({"debian/control": control,
            "debian/changelog": "demo (1.2-3) unstable; urgency=medium\n"})
        self.assertIn(("Changelog-Version", "1.2-3"), facts)
        self.assertIn(("Package", "demo-bin"), facts)
        self.assertIn(("Architecture", "any"), facts)
        self.assertEqual(dict(dependencies)["demo"], (("Build-Depends", "make"), ("Build-Conflicts", "old-tool")))
        self.assertEqual(dict(dependencies)["demo-bin"], (("Depends", "libc6"), ("Recommends", "extra")))
        self.assertIsNone(editor_metadata_facts({}))
        self.assertEqual(editor_local_diff("debian/control", control, control), "")
        preview = editor_local_diff("debian/control", control, control.replace("make", "gcc"))
        self.assertIn("-Build-Depends: make", preview)
        self.assertIn("+Build-Depends: gcc", preview)
        self.assertIn("--- /dev/null", editor_local_diff("debian/patches/fix.patch", None, "patch\n"))
        self.assertIsNone(editor_local_diff("debian/control", "a\n"*2401, "b\n"))

    def test_selected_exact_single_base_recipe_only(self):
        self.assertTrue(editor_target_supported(self.target))
        self.assertFalse(editor_target_supported(replace(self.target, recipe_check="stale")))
        self.assertFalse(editor_target_supported(replace(self.target, text=self.target.text + "\nnest packaging lp:pack debian main")))
        self.assertFalse(editor_target_supported(None))

    def test_multi_file_changes_use_existing_draft_contract_and_preserve_unedited_files(self):
        control = self.files["debian/control"][0].replace("make", "make, gcc")
        rules = self.files["debian/rules"][0].replace("dh $@", "dh $@ --parallel")
        edits = (("debian/control", control), ("debian/rules", rules))
        with patch("launchpad_desktop.packaging_draft._editor_source",
                   return_value=(self.target, self.meta, self.pinned)) as check:
            repair = prepare_debian_editor(self.snapshot, edits, Event())
        check.assert_called_once()
        self.assertEqual(repair.recipe, self.target.recipe)
        self.assertEqual(repair.head, self.target.github_sha)
        self.assertEqual(repair.draft.tree, self.snapshot.tree)
        self.assertEqual([(x.path, x.after, x.mode) for x in repair.draft.files],
            [("debian/control", control, "100644"), ("debian/rules", rules, "100755")])
        self.assertIn("+Build-Depends: make, gcc", repair.diff)
        self.assertNotIn("copyright", repair.diff)
        self.assertFalse(repair.auto_followup)

    def test_changed_source_or_outside_file_cannot_create_reviewed_draft(self):
        edits = (("debian/control", self.files["debian/control"][0] + "# edit\n"),)
        with patch("launchpad_desktop.packaging_draft._editor_source",
                   return_value=(self.target, self.meta, self.pinned)):
            for change in ((), (("README.md", "edit"),), (("debian/control", ""),),
                           (("debian/control", "Source: wrong\n"),), edits + edits):
                with self.assertRaises(PackageSetupValidation):
                    prepare_debian_editor(self.snapshot, change, Event())
            self.files["debian/control"] = ("Source: changed\n", "100644")
            with self.assertRaises(RecipeChanged):
                prepare_debian_editor(self.snapshot, edits, Event())
        with patch("launchpad_desktop.packaging_draft._editor_source",
                   return_value=(self.target, {"node_id": "other"}, self.pinned)):
            with self.assertRaises(RecipeChanged):
                prepare_debian_editor(self.snapshot, edits, Event())

    def test_new_patch_is_bound_to_existing_series_and_missing_preimage(self):
        series = "debian/patches/series"
        path = "debian/patches/fix.patch"
        self.files[series] = ("# patches\n", "100644")
        self.pinned.read.side_effect = lambda name, **kwargs: self.files.get(name, (None, None))
        snapshot = replace(self.snapshot, files=self.snapshot.files +
                           (DraftFile(series, "# patches\n", "# patches\n", "100644"),))
        payload = "--- a/foo\n+++ b/foo\n@@ -1 +1 @@\n-old\n+new\n"
        with patch("launchpad_desktop.packaging_draft._editor_source",
                   return_value=(self.target, self.meta, self.pinned)), \
             patch("launchpad_desktop.quilt_review.review_quilt", return_value=("advisory",)):
            with self.assertRaises(PackageSetupValidation):
                prepare_debian_editor(snapshot, ((path, payload),), Event())
            repair = prepare_debian_editor(snapshot, ((series, "# patches\nfix.patch\n"),
                                                      (path, payload)), Event())
            patch_file = next(f for f in repair.draft.files if f.path == path)
            self.assertIsNone(patch_file.before)
            self.assertEqual(patch_file.mode, "100644")
            self.assertEqual(patch_file.after, payload)
            self.assertEqual(repair.draft.quilt_evidence, ("advisory",))
            self.files[path] = ("already there", "100644")
            with self.assertRaises(RecipeChanged):
                prepare_debian_editor(snapshot, ((series, "fix.patch\n"), (path, payload)), Event())

    def test_read_uses_pinned_debian_tree_and_preserves_exact_text(self):
        self.pinned._tree.side_effect = lambda sha: (
            {"debian": {"type": "tree", "mode": "040000", "sha": "c"*40}}
            if sha == self.pinned.root else
            {path.split("/", 1)[1]: {"type": "blob"} for path in self.files})
        with patch("launchpad_desktop.packaging_draft._editor_source",
                   return_value=(self.target, self.meta, self.pinned)):
            snapshot = read_debian_editor(self.target, Event())
        self.assertEqual({f.path: (f.before, f.mode) for f in snapshot.files}, self.files)

    def test_nested_debian_files_share_editor_and_review(self):
        nested = {
            "debian/source/format": ("3.0 (quilt)\n", "100644"),
            "debian/tests/control": ("Tests: smoke\n", "100644"),
            "debian/tests/scripts/smoke": ("#!/bin/sh\ntrue\n", "100755"),
            "debian/upstream/metadata": ("Name: demo\n", "100644"),
        }
        self.files.update(nested)
        def directory(sha):
            return {"type": "tree", "mode": "040000", "sha": sha * 40}
        def blob():
            return {"type": "blob", "mode": "100644"}
        trees = {
            self.pinned.root: {"debian": directory("c")},
            "c"*40: {**{path.split("/")[1]: blob() for path in self.files if path.count("/") == 1},
                     "source": directory("d"), "tests": directory("e"),
                     "upstream": directory("f"), "link": {"type": "blob", "mode": "120000"}},
            "d"*40: {"format": blob()},
            "e"*40: {"control": blob(), "scripts": directory("1")},
            "1"*40: {"smoke": blob()},
            "f"*40: {"metadata": blob()},
        }
        self.pinned._tree.side_effect = trees.__getitem__
        with patch("launchpad_desktop.packaging_draft._editor_source",
                   return_value=(self.target, self.meta, self.pinned)):
            snapshot = read_debian_editor(self.target, Event())
            self.assertEqual({f.path: (f.before, f.mode) for f in snapshot.files}, self.files)
            self.assertIn("debian/link", snapshot.omitted)
            self.pinned.read.assert_any_call("debian/tests/scripts/smoke")
            self.assertNotIn("debian/link", [call.args[0] for call in self.pinned.read.call_args_list])

    def test_nested_directory_scan_retains_file_budget_and_reports_unvisited(self):
        def directory(sha):
            return {"type": "tree", "mode": "040000", "sha": sha * 40}
        self.files.update({f"debian/file{i:02d}": ("text\n", "100644") for i in range(30)})
        dirs = {f"dir{i:02d}": directory("d") for i in range(14)}
        trees = {
            self.pinned.root: {"debian": directory("c")},
            "c"*40: {**{path.split("/")[1]: {"type": "blob"} for path in self.files}, **dirs},
            "d"*40: {},
        }
        self.pinned._tree.side_effect = trees.__getitem__
        with patch("launchpad_desktop.packaging_draft._editor_source",
                   return_value=(self.target, self.meta, self.pinned)):
            snapshot = read_debian_editor(self.target, Event())
        self.assertEqual(len(snapshot.files), 24)
        self.assertEqual(self.pinned.read.call_count, 24)
        self.assertEqual(self.pinned._tree.call_count, 13)
        self.assertIn("debian/dir13/", snapshot.omitted)
        self.assertIn("debian/file29", snapshot.omitted)

    def test_review_recipe_identity_is_rechecked_before_github_reads(self):
        reviewer = Mock(return_value=(replace(self.target, github_sha="d"*40),))
        getter = Mock()
        with self.assertRaises(RecipeChanged):
            read_debian_editor(self.target, Event(), getter=getter, reviewer=reviewer)
        getter.assert_not_called()
