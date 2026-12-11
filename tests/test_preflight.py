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

    def test_pinned_metadata_and_missing_patch(self):
        with patch("launchpad_desktop.preflight.PinnedTree", return_value=self.tree()):
            report = inspect_target(self.target, Event(), getter=self.get)
        self.assertTrue(report.control_verified)
        self.assertEqual(report.source, "demo")
        self.assertEqual(report.binaries, ("demo-bin",))
        self.assertEqual(report.dependencies, ("libfoo-dev (>= 2), libbar-dev | libbaz-dev",))
        self.assertTrue(any(s == "warning" and p == "debian/rules" for s,p,d in report.checks))
        self.assertTrue(any(s == "warning" and p == "debian/patches/fix.patch" for s,p,d in report.checks))
        self.assertTrue(any(s == "unknown" and p == "APT / architecture / build" for s,p,d in report.checks))

    def test_moved_branch_or_composed_recipe_never_reads_files(self):
        with patch("launchpad_desktop.preflight.PinnedTree") as tree:
            moved = replace(self.target, github_sha="b"*40)
            self.assertFalse(inspect_target(moved, Event(), getter=self.get).control_verified)
            composed = replace(self.target, text=self.target.text + "\nnest-part packaging lp:other debian debian main")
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
