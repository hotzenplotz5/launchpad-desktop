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

    def test_adoption_version_and_changelog_preserve_history(self):
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from launchpad_desktop.packaging_draft import adoption_version, adoption_changelog
        self.assertEqual(adoption_version("1.0-1", ("1.0-10", "1.0-2")), "1.0-10+lpdesktop1")
        self.assertEqual(adoption_version("1.0-1", ("1.0-1+lpdesktop9",)), "1.0-1+lpdesktop10")
        self.assertEqual(adoption_version("1.0-1", ("2.0-1",), "2.0-2"), "2.0-2")
        with self.assertRaises(PackageSetupValidation):
            adoption_version("1.0-1", ("2.0-1",), "2.0-1")
        with self.assertRaises(PackageSetupValidation):
            adoption_version("1.0-1", ("2.0-1",))
        old = "demo (1.0-1) noble; urgency=medium\n\n  * Original\n"
        text = adoption_changelog(old, "demo", "1.0-2", SimpleNamespace(archive="ppa", version="1.0-1"),
                                  "Example <example@example.org>", "noble", datetime(2026, 12, 16, tzinfo=timezone.utc))
        self.assertTrue(text.startswith("demo (1.0-2) noble;"))
        self.assertTrue(text.endswith(old))
        self.assertIn("Example <example@example.org>", text)

    def test_sync_changelog_merges_new_donor_entries_and_preserves_local(self):
        from launchpad_desktop.packaging_draft import merge_adoption_history
        def stanza(v, text):
            return f"demo ({v}) noble; urgency=medium\n\n  * {text}\n\n -- A <a@example.org>  Wed, 16 Dec 2026 10:00:00 +0000\n\n"
        local = stanza("1-2+local1", "own") + stanza("1-1", "old")
        donor = stanza("1-3", "new donor") + stanza("1-1", "old")
        text, notes = merge_adoption_history(local, donor, "demo")
        self.assertIn("new donor", text)
        self.assertIn("own", text)
        self.assertEqual(text.count("demo (1-1)"), 1)
        self.assertFalse(notes)
        text, notes = merge_adoption_history(local, stanza("1-1", "changed donor"), "demo")
        self.assertIn("own", text)
        self.assertNotIn("changed donor", text)
        self.assertTrue(notes)

    def test_sync_classification_preserves_local_changes_and_deletions(self):
        from launchpad_desktop.packaging_draft import packaging_sync_state
        absent = (None, None)
        old, local, new = ("old", "100644"), ("local", "100644"), ("new", "100644")
        self.assertEqual(packaging_sync_state(old, old, new), "donor-update")
        self.assertEqual(packaging_sync_state(old, local, old), "local-only")
        self.assertEqual(packaging_sync_state(old, local, new), "conflict")
        self.assertEqual(packaging_sync_state(old, old, absent), "donor-delete")
        self.assertEqual(packaging_sync_state(old, absent, new), "conflict")
        self.assertEqual(packaging_sync_state(absent, absent, new), "donor-update")
        self.assertEqual(packaging_sync_state(old, new, new), "identical")
        self.assertEqual(packaging_sync_state(old, local, ("old", "100755")), "conflict")

    def test_separate_adoption_commit_checks_both_heads(self):
        from dataclasses import replace
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        from launchpad_desktop.packaging_draft import PackagingDraft, commit_setup_draft
        from launchpad_desktop.launchpad import RecipeChanged
        source = replace(self.source, package="demo", version="1-1", issues=(),
                         packaging_github="owner/packaging", packaging_branch="debian", packaging_head="c"*40)
        request = (None, "main", "1-1", (), "", "archive", (), False, True, ("owner/packaging", "debian", "pkg"))
        setup = NS(account="lp", source=source)
        draft = PackagingDraft("owner/packaging", "debian", "c"*40, "id", "b"*40, (), "", request, setup)
        with patch("launchpad_desktop.packaging_draft._github_get", return_value=({"name":"main","commit":{"sha":self.head}}, False)), \
             patch("launchpad_desktop.git_discovery.commit_packaging_draft", return_value="d"*40) as write, \
             patch("launchpad_desktop.packaging_draft.review_package_setup", return_value=NS(source=replace(source, packaging_head="d"*40))) as review:
            sha, confirmed, error = commit_setup_draft("actor", "lp", draft, Event())
            self.assertEqual((sha, confirmed.source.head, error), ("d"*40, self.head, ""))
            write.assert_called_once()
            self.assertEqual(review.call_args.kwargs["packaging"], request[9])
        with patch("launchpad_desktop.packaging_draft._github_get", return_value=({"name":"main","commit":{"sha":"e"*40}}, False)), \
             patch("launchpad_desktop.git_discovery.commit_packaging_draft") as write:
            with self.assertRaises(RecipeChanged):
                commit_setup_draft("actor", "lp", draft, Event())
            write.assert_not_called()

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


    def test_confirmed_commit_uses_modes_and_nonforced_ref(self):
        from unittest.mock import patch, Mock
        from launchpad_desktop.git_discovery import commit_packaging_draft
        from launchpad_desktop.packaging_draft import PackagingDraft
        repo, tree, files, diff, _ = prepare_files(self.source, self.complete(), Event(), self.getter)
        next_tree, next_head = "c" * 40, "d" * 40
        draft = PackagingDraft(self.source.github, "main", self.head, repo, tree, files, diff, (), None)
        heads = iter((self.head, self.head, next_head))
        before = Mock(root=tree)
        before.read.side_effect = [(file.before, None) for file in files]
        after = Mock(root=next_tree)
        after.read.side_effect = [(file.after, file.mode) for file in files]
        def get(endpoint, *args):
            if endpoint.endswith("/branches/main"):
                return {"name": "main", "commit": {"sha": next(heads)}}, False
            return {"node_id": repo, "archived": False, "private": False, "full_name": "owner/demo"}, False
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="token"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=get), \
             patch("launchpad_desktop.packaging_draft.PinnedTree", side_effect=(before, after)), \
             patch("launchpad_desktop.git_discovery._write", side_effect=(
                 {"sha": next_tree}, {"sha": next_head, "tree": {"sha": next_tree},
                 "parents": [{"sha": self.head}]},
                 {"ref": "refs/heads/main", "object": {"sha": next_head}})) as write:
            self.assertEqual(commit_packaging_draft("actor", draft, Event()), next_head)
        entries = write.call_args_list[0].args[4]["tree"]
        self.assertEqual(next(item["mode"] for item in entries if item["path"] == "debian/rules"), "100755")
        self.assertEqual(write.call_args_list[2].args[4], {"sha": next_head, "force": False})

    def test_adoption_literal_binary_and_symlink_commit_readback(self):
        from base64 import b64encode
        from unittest.mock import patch, Mock
        from launchpad_desktop.git_discovery import commit_packaging_draft
        from launchpad_desktop.packaging_draft import (PackagingDraft, DraftFile, _blob_hash,
            packaging_payload, packaging_payload_valid, packaging_entry_diff)
        data = b"\xff\x00\r\n"
        binary = DraftFile("debian/assets/logo", None, data, "100644")
        link = DraftFile("debian/link", None, "assets/logo", "120000")
        self.assertEqual(packaging_payload(data, binary.mode, binary.path), data)
        self.assertEqual(packaging_payload(b"a\r\n", binary.mode, binary.path), b"a\r\n")
        self.assertTrue(packaging_payload_valid(link.path, link.after, link.mode))
        self.assertFalse(packaging_payload_valid(link.path, "../../outside", link.mode))
        self.assertFalse(packaging_payload_valid(link.path, "../.git/config", link.mode))
        self.assertFalse(packaging_payload_valid(link.path, "/etc/passwd", link.mode))
        self.assertIn("SHA-256", packaging_entry_diff(None, data, fromfile="/dev/null", tofile=binary.path))
        self.assertIn("assets/logo", packaging_entry_diff(None, link.after, fromfile="/dev/null",
                                                         tofile=link.path, after_mode=link.mode))
        tree, next_tree, next_head = "b"*40, "c"*40, "d"*40
        draft = PackagingDraft("owner/demo", "main", self.head, "id", tree, (binary, link),
                               "diff", (), None, sync_target="ppa")
        heads = iter((self.head, self.head, next_head))
        before, after = Mock(root=tree), Mock(root=next_tree)
        before.read.side_effect = [(None, None), (None, None)]
        after.read.side_effect = [(data, binary.mode), (link.after, link.mode)]
        binary_sha, link_sha = _blob_hash(data), _blob_hash(link.after.encode())
        def get(endpoint, *args):
            if endpoint.endswith("/branches/main"):
                return {"name": "main", "commit": {"sha": next(heads)}}, False
            return {"node_id": "id", "archived": False, "private": False, "full_name": "owner/demo"}, False
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="token"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=get), \
             patch("launchpad_desktop.packaging_draft.PinnedTree", side_effect=(before, after)), \
             patch("launchpad_desktop.git_discovery._write", side_effect=(
                 {"sha": binary_sha}, {"sha": link_sha}, {"sha": next_tree},
                 {"sha": next_head, "tree": {"sha": next_tree}, "parents": [{"sha": self.head}]},
                 {"ref": "refs/heads/main", "object": {"sha": next_head}})) as write:
            self.assertEqual(commit_packaging_draft("actor", draft, Event()), next_head)
        self.assertEqual(write.call_args_list[0].args[4], {"content": b64encode(data).decode(), "encoding": "base64"})
        self.assertEqual(write.call_args_list[2].args[4]["tree"], [
            {"path": binary.path, "mode": binary.mode, "type": "blob", "sha": binary_sha},
            {"path": link.path, "mode": link.mode, "type": "blob", "sha": link_sha}])
        after.read.assert_any_call(link.path, allow_packaging_entries=True)
        self.assertEqual(write.call_args_list[4].args[4], {"sha": next_head, "force": False})

    def test_stale_branch_refuses_any_write(self):
        from unittest.mock import patch
        from launchpad_desktop.git_discovery import commit_packaging_draft
        from launchpad_desktop.packaging_draft import PackagingDraft
        from launchpad_desktop.launchpad import RecipeChanged
        repo, tree, files, diff, _ = prepare_files(self.source, self.complete(), Event(), self.getter)
        draft = PackagingDraft(self.source.github, "main", self.head, repo, tree, files, diff, (), None)
        with patch("launchpad_desktop.git_discovery._verified_token", return_value="token"), \
             patch("launchpad_desktop.git_discovery._github_get", side_effect=(
                 ({"node_id": repo, "archived": False, "private": False, "full_name": "owner/demo"}, False),
                 ({"name": "main", "commit": {"sha": "d" * 40}}, False))), \
             patch("launchpad_desktop.git_discovery._write") as write:
            with self.assertRaises(RecipeChanged):
                commit_packaging_draft("actor", draft, Event())
            write.assert_not_called()

    def test_repair_uses_observed_preimages_for_multiple_files(self):
        from unittest.mock import patch, Mock
        values = {"debian/control": "Source: demo\nBuild-Depends: make\n",
                  "debian/changelog": "demo (1.0-1) unstable; urgency=medium\n",
                  "debian/rules": "#!/usr/bin/make -f\n",
                  "src/main.c": "int value = 0;\n"}
        tree = Mock(root=self.root)
        tree.read.side_effect = lambda path: (values.get(path), "100755" if path == "debian/rules" else "100644")
        control = "--- a/debian/control\n+++ b/debian/control\n@@ -1,2 +1,2 @@\n Source: demo\n-Build-Depends: make\n+Build-Depends: make, gcc\n"
        code = "--- a/src/main.c\n+++ b/src/main.c\n@@ -1 +1 @@\n-int value = 0;\n+int value = 1;\n"
        with patch("launchpad_desktop.packaging_draft.PinnedTree", return_value=tree):
            _, _, changes, _, _ = prepare_files(self.source, control + code, Event(), self.getter,
                repair_preimages={"debian/control": values["debian/control"], "src/main.c": values["src/main.c"]})
            self.assertEqual([item.path for item in changes], ["debian/control", "src/main.c"])
            for preimages in ({"debian/control": values["debian/control"]},
                              {"debian/control": values["debian/control"], "src/main.c": "different\n"}):
                with self.assertRaises(PackageSetupValidation):
                    prepare_files(self.source, control + code, Event(), self.getter, repair_preimages=preimages)

    def test_restore_only_verified_missing_file_with_original_mode(self):
        from unittest.mock import patch, Mock
        values = {"debian/control": "Source: demo\nPackage: demo\n",
                  "debian/changelog": "demo (1.0-1) unstable; urgency=medium\n",
                  "debian/rules": "#!/usr/bin/make -f\n"}
        tree = Mock(root=self.root)
        tree.read.side_effect = lambda path: (values[path], "100644") if path in values else (None, None)
        path = "tools/helper.sh"
        diff = self.patch(path, ["#!/bin/sh", "echo test"])
        exact = "#!/bin/sh\necho test\n"
        with patch("launchpad_desktop.packaging_draft.PinnedTree", return_value=tree):
            _, _, changes, _, _ = prepare_files(self.source, diff, Event(), self.getter,
                repair_preimages={}, repair_restorations={path: (exact, "100755")})
            self.assertEqual([(x.path, x.before, x.after, x.mode) for x in changes],
                             [(path, None, exact, "100755")])
            for references in ({}, {path: ("different\n", "100755")}, {path: (exact, "120000")}):
                with self.assertRaises(PackageSetupValidation):
                    prepare_files(self.source, diff, Event(), self.getter,
                                  repair_preimages={}, repair_restorations=references)
            values[path] = exact
            with self.assertRaises(PackageSetupValidation):
                prepare_files(self.source, diff, Event(), self.getter,
                    repair_preimages={}, repair_restorations={path: (exact, "100755")})

    def test_binary_repair_needs_verified_archive_and_unchanged_quilt_preimage(self):
        from types import SimpleNamespace
        from launchpad_desktop.package_refresh import repair_preimages
        files = {"debian/control": "control\n", "src/main.c": "old\n"}
        self.assertEqual(repair_preimages("binary", files, None), ())
        partial = SimpleNamespace(patch_state="partial", files=files)
        self.assertEqual(repair_preimages("binary", files, partial), ())
        exact = SimpleNamespace(patch_state="exact", files=files,
                                patched_files={"debian/control": "control\n", "src/main.c": "patched\n"})
        self.assertEqual(repair_preimages("binary", files, exact), (("debian/control", "control\n"),))
        native = SimpleNamespace(patch_state="native", files=files)
        self.assertEqual(repair_preimages("binary", files, native), tuple(files.items()))



    def test_sync_followup_rejects_changed_head_before_launchpad_read(self):
        from unittest.mock import patch
        from launchpad_desktop.packaging_draft import PackagingDraft, sync_recipe_matches
        from launchpad_desktop.launchpad import RecipeChanged
        draft = PackagingDraft("owner/demo", "main", self.head, "id", self.root, (), "", (), None,
                               sync_target="archive", sync_series=("noble",), sync_version="1-2")
        def getter(path, cancelled):
            return {"name": "main", "commit": {"sha": "e"*40}}, False
        with patch("launchpad_desktop.repository_links.account_recipe_matches") as lookup:
            with self.assertRaises(RecipeChanged):
                sync_recipe_matches("lp", draft, "d"*40, Event(), getter=getter)
            lookup.assert_not_called()

    def test_sync_followup_matches_recipe_scope_and_split_component(self):
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        from launchpad_desktop.packaging_draft import PackagingDraft, sync_recipe_matches
        from launchpad_desktop.launchpad import DetailRow
        sha = "d"*40
        draft = PackagingDraft("owner/pack", "debian", self.head, "id", self.root, (), "", (), None,
                               sync_source=("owner/demo", "main", self.head), sync_target="archive",
                               sync_series=("noble",), sync_version="1-2")
        def getter(path, cancelled):
            branch = path.rsplit("/", 1)[-1]
            return {"name": branch, "commit": {"sha": sha if branch == "debian" else self.head}}, False
        row = DetailRow(("demo", "person", "base", "archive", "Nein", "old"), recipe_link="recipe",
                        repository_link="root", archive_link="archive")
        recipe = NS(self_link="recipe", owner_link="person", base_git_repository_link="root",
                    daily_build_archive_link="archive", recipe_text="# git-build-recipe format 0.4 deb-version old\nbase main\nnest-part package source debian debian debian\n", distroseries=("noble",),
                    name="demo", build_daily=False, deb_version_template="old")
        root = NS(self_link="root", code_import_link="import", getRefByPath=lambda **kw: NS(commit_sha1=self.head))
        pack = NS(self_link="pack", code_import_link="pack-import", getRefByPath=lambda **kw: NS(commit_sha1=sha))
        entry = NS(self_link="import", git_repository_link="root", review_status="Reviewed",
                   url="https://github.com/owner/demo.git")
        lp = NS(people={"lp": NS(self_link="person")}, load=lambda link: {"recipe": recipe, "root": root, "import": entry}[link])
        with patch("launchpad_desktop.repository_links.account_recipe_matches", return_value=((row,), True, "note")), \
             patch("launchpad_desktop.launchpad.public_session", return_value=lp), \
             patch("launchpad_desktop.launchpad._api_link", side_effect=lambda link: link), \
             patch("launchpad_desktop.package_refresh.recipe_branch", return_value="main"), \
             patch("launchpad_desktop.package_refresh._resolve_packaging_component", return_value=("pack", pack, "owner/pack", "debian")) as component:
            result = sync_recipe_matches("lp", draft, sha, Event(), getter=getter)
            self.assertEqual(len(result.rows), 1)
            self.assertEqual(result.rows[0].recipe_link, "recipe")
            self.assertIn("1-2+{revtime}", result.summary)
            self.assertIn("\nZiel-PPA: archive", result.summary)
            observed = result.rows[0]
            self.assertTrue(observed.imports_ready)
            self.assertEqual([item.repository for item in observed.imports], ["root", "pack"])
            self.assertEqual(observed.proposed_text, recipe.recipe_text.replace("deb-version old", "deb-version 1-2+{revtime}"))
            pack.getRefByPath = lambda **kw: NS(commit_sha1=self.head)
            stale = sync_recipe_matches("lp", draft, sha, Event(), getter=getter).rows[0]
            self.assertFalse(stale.imports_ready)
            self.assertEqual(stale.imports[1].imported, self.head)
            component.return_value = ("pack", pack, "owner/other", "debian")
            self.assertFalse(sync_recipe_matches("lp", draft, sha, Event(), getter=getter).rows)


    def test_sync_version_changes_only_header_and_never_overwrites_changed_recipe(self):
        from types import SimpleNamespace as NS
        from launchpad_desktop.packaging_draft import sync_version_proposal, applicable_sync_version, SyncRecipeRow
        original = "# git-build-recipe format 0.4 deb-version old\n# retain old\nlp:demo main\nnest-part p lp:demo debian debian pack\n"
        proposed = sync_version_proposal(original, "old", "1-2")
        self.assertEqual(proposed, original.replace("deb-version old", "deb-version 1-2+{revtime}"))
        self.assertEqual(sync_version_proposal(original, "different", "1-2"), "")
        row = SyncRecipeRow(("demo",), recipe_link="recipe", archive_link="archive",
                            previous_text=original, proposed_text=proposed)
        detail = NS(link="recipe", current_target="archive", text=original)
        self.assertEqual(applicable_sync_version(row, detail), proposed)
        detail.text += "# changed"
        self.assertEqual(applicable_sync_version(row, detail), "")


    def test_guided_build_checks_both_imports_and_reuses_receipt(self):
        from types import SimpleNamespace as NS
        from unittest.mock import patch, Mock
        from dataclasses import replace
        from launchpad_desktop.packaging_draft import (PackagingDraft, SyncRecipeRow, SyncImport,
                                                       request_sync_build, SyncBuildKey)
        from launchpad_desktop.launchpad import RecipeChanged
        draft = PackagingDraft("owner/pack", "debian", self.head, "id", self.root, (), "", (), None)
        source = SyncImport("root", "owner/demo", "main", self.head, self.head, "source-import")
        pack = SyncImport("pack", "owner/pack", "debian", "d"*40, "d"*40, "pack-import")
        row = SyncRecipeRow(("demo",), recipe_link="recipe", archive_link="archive",
                            previous_text="text", imports=(source, pack), selected_series=("noble",))
        cache = Mock()
        cache.load_refresh_build.return_value = None
        recipe = NS(self_link="recipe", recipe_text="text", pending_builds=[])
        def build(account, request, cancelled, **kwargs):
            kwargs["verify"](None, recipe, NS(self_link="archive"), NS(self_link="noble"))
            return "build", "Needs building"
        with patch("launchpad_desktop.packaging_draft._current_sync_recipe", return_value=row) as review, \
             patch("launchpad_desktop.operations.request_recipe_build", side_effect=build) as writer:
            message = request_sync_build("lp", draft, "d"*40, row, "noble", Event(), cache)
            self.assertIn("Build angefordert: build", message)
            self.assertEqual(cache.save_refresh_build.call_args_list[0].args[2], "unconfirmed")
            self.assertEqual(cache.save_refresh_build.call_args_list[1].args[2], "accepted")
            key = cache.save_refresh_build.call_args_list[0].args[1]
            self.assertNotEqual(key.identity, SyncBuildKey(replace(row, imports=(replace(source, expected="e"*40), pack)), "noble").identity)
            review.return_value = replace(row, imports=(source, replace(pack, imported=self.head)))
            with self.assertRaises(RecipeChanged):
                request_sync_build("lp", draft, "d"*40, row, "noble", Event(), cache)
            cache.load_refresh_build.return_value = {"outcome": "accepted", "link": "build", "state": "Needs building", "checked_at": "now"}
            count = writer.call_count
            self.assertIn("bereits angefordert", request_sync_build("lp", draft, "d"*40, row, "noble", Event(), cache))
            self.assertEqual(writer.call_count, count)


    def test_sync_build_status_reads_exact_receipt_and_keeps_mismatch_unknown(self):
        from types import SimpleNamespace as NS
        from unittest.mock import patch, Mock
        from launchpad_desktop.packaging_draft import SyncRecipeRow, SyncImport, observe_sync_builds
        from dataclasses import replace
        row = SyncRecipeRow(("demo",), recipe_link="recipe", archive_link="archive", selected_series=("ubuntu/noble",),
                            imports=(SyncImport("root", "owner/demo", "main", self.head, self.head, "import"),))
        cache = Mock()
        cache.load_refresh_build.return_value = {"outcome": "accepted", "link": "build", "state": "Needs building", "checked_at": "now"}
        details = NS(link="build", kind="recipe", archive="archive", series="noble", state="Failed to build", log_url="log")
        with patch("launchpad_desktop.build_management.read_build", return_value=details) as reader:
            observed = observe_sync_builds("lp", (row,), cache, Event())[0].builds[0]
            self.assertTrue(observed.failed)
            self.assertEqual(observed.details, details)
            reader.assert_called_once_with("build", "recipe", reader.call_args.args[2])
            reader.return_value = NS(link="build", kind="recipe", archive="other", series="noble", state="Failed to build")
            wrong = observe_sync_builds("lp", (row,), cache, Event())[0].builds[0]
            self.assertIsNone(wrong.details)
            self.assertFalse(wrong.failed)
            cache.load_refresh_build.return_value = {"outcome": "unconfirmed", "link": "", "state": "", "checked_at": "now"}
            count = reader.call_count
            unknown = observe_sync_builds("lp", (row,), cache, Event())[0].builds[0]
            self.assertEqual(unknown.outcome, "unconfirmed")
            self.assertEqual(reader.call_count, count)


    def test_sync_job_persists_waits_for_both_refs_and_reuses_scheduler(self):
        from unittest.mock import patch
        from dataclasses import replace
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.project_assistant import poll_package_setups
        from launchpad_desktop.packaging_draft import (PackagingDraft, SyncRecipeRow, SyncImport,
                                                       continue_sync_build, SyncBuildKey)
        root = SyncImport("repo", "owner/demo", "main", self.head, "", "import")
        pack = SyncImport("repo", "owner/demo", "debian", self.root, "", "import")
        draft = PackagingDraft("owner/demo", "debian", self.head, "", "", (), "", (), None,
                               sync_source=("owner/demo", "main", self.head), sync_target="archive",
                               sync_series=("noble",), sync_version="1-2")
        row = SyncRecipeRow(("demo",), recipe_link="recipe", repository_link="repo", archive_link="archive",
                            selected_series=("noble",), imports=(root, pack))
        partial = replace(row, imports=(replace(root, imported=self.head), pack))
        ready = replace(partial, imports=(partial.imports[0], replace(pack, imported=self.root)))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache.sqlite"
            cache = Cache(path)
            def import_once(account, draft, sha, fresh, index, cancelled, cache):
                for item in fresh.imports:
                    cache.save_refresh_import(account, item, "accepted")
                return "Import: accepted"
            def build_once(account, draft, sha, fresh, series, cancelled, cache):
                cache.save_refresh_build(account, SyncBuildKey(fresh, series), "accepted", "build", "Needs building")
                return "Build angefordert: build"
            with patch("launchpad_desktop.packaging_draft._current_sync_recipe", side_effect=(row, partial, ready)), \
                 patch("launchpad_desktop.packaging_draft.request_sync_import", side_effect=import_once) as importer, \
                 patch("launchpad_desktop.packaging_draft.request_sync_build", side_effect=build_once) as builder:
                first = continue_sync_build("lp", draft, self.root, row, "noble", Event(), cache)
                self.assertEqual(first.state, "waiting")
                importer.assert_called_once()
                builder.assert_not_called()
                # New cache instance models a restarted client.
                cache = Cache(path)
                self.assertEqual(poll_package_setups("other", cache, Event(), now=10**12), ())
                self.assertEqual(poll_package_setups("lp", cache, Event(), authorized=False, now=10**12)[0].progress.state, "waiting")
                self.assertEqual(poll_package_setups("lp", cache, Event(), now=10**12)[0].progress.state, "waiting")
                builder.assert_not_called()
                self.assertEqual(poll_package_setups("lp", cache, Event(), now=10**12+1000)[0].progress.state, "complete")
                importer.assert_called_once()
                builder.assert_called_once()
                job = poll_package_setups("lp", cache, Event(), now=10**12+2000)[0]
                self.assertEqual(job.progress.state, "complete")
                self.assertEqual(job.sync_recipe, row.recipe_link)
                self.assertEqual(job.sync_build, "build")
                self.assertEqual(job.sync_series, "noble")
                builder.assert_called_once()

    def test_sync_job_cancelled_or_changed_does_not_dispatch_build(self):
        from unittest.mock import patch
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.project_assistant import poll_package_setups
        from launchpad_desktop.packaging_draft import (PackagingDraft, SyncRecipeRow, SyncImport,
                                                       continue_sync_build)
        from launchpad_desktop.launchpad import RecipeChanged
        draft = PackagingDraft("owner/demo", "main", self.head, "", "", (), "", (), None,
                               sync_target="archive", sync_series=("noble",), sync_version="1-2")
        row = SyncRecipeRow(("demo",), recipe_link="recipe", repository_link="repo", archive_link="archive",
                            selected_series=("noble",),
                            imports=(SyncImport("repo", "owner/demo", "main", self.head, "", "import"),))
        with TemporaryDirectory() as tmp:
            cache = Cache(Path(tmp) / "cache.sqlite")
            with patch("launchpad_desktop.packaging_draft._current_sync_recipe", side_effect=RecipeChanged("changed")), \
                 patch("launchpad_desktop.packaging_draft.request_sync_build") as builder:
                first = continue_sync_build("lp", draft, self.head, row, "noble", Event(), cache)
                self.assertEqual(first.state, "conflict")
                self.assertEqual(poll_package_setups("lp", cache, Event(), now=10**12)[0].progress.state, "conflict")
                cache.cancel_package_setup("lp", first.job_id)
                self.assertEqual(poll_package_setups("lp", cache, Event(), now=10**12)[0].progress.state, "cancelled")
                builder.assert_not_called()


class SyncCommitJournalTests(TestCase):
    def test_confirmed_commit_context_survives_restart_without_write_authority(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.packaging_draft import PackagingDraft, remember_sync_commit
        from launchpad_desktop.project_assistant import package_setup_jobs, poll_package_setups
        draft = PackagingDraft("owner/packaging", "main", "a"*40, "id", "tree", (), "private diff", (), None,
                               sync_source=("owner/source", "stable", "b"*40), sync_target="ppa",
                               sync_series=("noble",), sync_version="1.2-3")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache.sqlite"
            cache = Cache(path)
            key = remember_sync_commit("alice", "actor", draft, "c"*40, cache)
            self.assertEqual(remember_sync_commit("alice", "actor", draft, "c"*40, cache), key)
            cache = Cache(path)
            jobs = package_setup_jobs("alice", cache)
            self.assertEqual(len(jobs), 1)
            restored, sha = jobs[0].sync_commit
            self.assertEqual(sha, "c"*40)
            self.assertEqual(restored.sync_source, draft.sync_source)
            self.assertEqual(restored.sync_target, draft.sync_target)
            self.assertEqual(restored.sync_series, draft.sync_series)
            self.assertEqual(restored.sync_version, draft.sync_version)
            self.assertEqual(restored.files, ())
            self.assertEqual(restored.diff, "")
            self.assertEqual(jobs[0].progress.state, "complete")
            self.assertEqual(package_setup_jobs("bob", cache), ())
            with patch("launchpad_desktop.project_assistant.run_package_setup") as run:
                self.assertEqual(poll_package_setups("alice", cache, Event()), jobs)
                run.assert_not_called()
