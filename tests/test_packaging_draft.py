from threading import Event
from unittest import TestCase

from launchpad_desktop.packaging_draft import prepare_files
from launchpad_desktop.project_assistant import PackagingSource, PackageSetupValidation
from launchpad_desktop.source_patches import SourcePatchUnsupported


class PackagingDraftTests(TestCase):
    def setUp(self):
        self.head = "a" * 40
        self.root = "b" * 40
        self.source = PackagingSource("owner/demo", "main", self.head, "", "", ("missing",))
        self.entries = []

    def getter(self, path, cancelled, params=None):
        if path == "/repos/owner/demo":
            return {"full_name": "owner/demo", "private": False, "archived": False, "node_id": "id"}, False
        if path.endswith("/git/commits/" + self.head):
            return {"sha": self.head, "tree": {"sha": self.root}}, False
        if path.endswith("/git/trees/" + self.root):
            return {"sha": self.root, "truncated": False, "tree": self.entries}, False
        raise AssertionError(path)

    def patch(self, path, lines):
        return ("--- /dev/null\n+++ b/" + path + "\n@@ -0,0 +1," + str(len(lines)) + " @@\n"
                + "".join("+" + line + "\n" for line in lines))

    def complete(self):
        return (self.patch("debian/control", ["Source: demo", "Package: demo"]) +
                self.patch("debian/changelog", ["demo (1.0-1) unstable; urgency=medium"]) +
                self.patch("debian/rules", ["#!/usr/bin/make -f", "%:", "\tdh $@"]))

    def test_exact_new_files_and_executable_rules(self):
        repo, tree, files, diff, projected = prepare_files(self.source, self.complete(), Event(), self.getter)
        self.assertEqual(repo, "id")
        self.assertEqual(tree, self.root)
        self.assertTrue(projected.ready)
        self.assertEqual(projected.package, "demo")
        self.assertEqual(dict((item.path, item.mode) for item in files)["debian/rules"], "100755")
        self.assertIn("Git-Modus 100755", diff)

    def test_outside_debian_and_incomplete_rejected(self):
        for patch in (self.complete() + self.patch("README.md", ["outside"]),
                      self.patch("debian/control", ["Source: demo"])):
            with self.assertRaises(PackageSetupValidation):
                prepare_files(self.source, patch, Event(), self.getter)

    def test_symlink_ancestor_rejected(self):
        self.entries = [{"path": "debian", "mode": "120000", "type": "blob", "sha": "c" * 40}]
        with self.assertRaises(PackageSetupValidation):
            prepare_files(self.source, self.complete(), Event(), self.getter)

    def test_patch_metadata_only_enabled_for_packaging(self):
        from launchpad_desktop.source_patches import parse_unified_patch
        patch = self.patch("debian/patches/series", ["fix.patch"])
        with self.assertRaises(SourcePatchUnsupported):
            parse_unified_patch(patch, Event())
        self.assertEqual(parse_unified_patch(patch, Event(), packaging_metadata=True)[0][1],
                         "debian/patches/series")
