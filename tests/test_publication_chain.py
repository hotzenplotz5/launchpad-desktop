from threading import Event
from io import BytesIO
import tarfile
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from launchpad_desktop.launchpad import Cancelled, RecipeChanged
from launchpad_desktop.publication_chain import publication_chain, _archive_manifest, published_source_evidence

BASE = "https://api.launchpad.net/devel/"


class PublicationChainTests(TestCase):
    def test_exact_quilt_replay_from_verified_archives(self):
        from hashlib import sha256
        from launchpad_desktop.publication_chain import reconstruct_published_source
        def packed(entries):
            result = BytesIO()
            with tarfile.open(fileobj=result, mode="w:gz") as archive:
                for name, data in entries:
                    member = tarfile.TarInfo(name)
                    member.size = len(data)
                    archive.addfile(member, BytesIO(data))
            return result.getvalue()
        fix = (b"--- a/tools/helper.py\n+++ b/tools/helper.py\n@@ -1 +1 @@\n-old\n+new\n"
               b"--- /dev/null\n+++ b/tools/created.py\n@@ -0,0 +1 @@\n+created\n")
        remove = b"--- a/tools/remove.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-gone\n"
        payloads = {
            "demo_1.orig.tar.gz": packed([("demo-1/tools/helper.py", b"old\n"),
                                           ("demo-1/tools/remove.py", b"gone\n")]),
            "demo_1-1.debian.tar.gz": packed([("debian/control", b"Source: demo\n"),
                ("debian/patches/series", b"wrong.patch\n"),
                ("debian/patches/ubuntu.series", b"fix.patch\nremove.patch\n"),
                ("debian/patches/fix.patch", fix), ("debian/patches/remove.patch", remove)])
        }
        payloads["demo_1-1.dsc"] = ("Format: 3.0 (quilt)\nSource: demo\nVersion: 1-1\nChecksums-Sha256:\n" +
            "".join(f" {sha256(value).hexdigest()} {len(value)} {name}\n"
                    for name, value in payloads.items())).encode()
        record = NS(source_package_name="demo", source_package_version="1-1",
                    distro_series_link=BASE + "ubuntu/noble",
                    sourceFileUrls=Mock(return_value=[
                        {"url": "https://launchpadlibrarian.net/1/" + name,
                         "size": len(payload), "sha256": sha256(payload).hexdigest()}
                        for name, payload in payloads.items()]))
        with patch("launchpad_desktop.publication_chain._download_source_file",
                   side_effect=lambda url, *args: payloads[url.rsplit("/", 1)[-1]]) as download:
            result = reconstruct_published_source(record, ("tools/helper.py", "tools/created.py",
                                                           "tools/remove.py"), Event())
        self.assertEqual(download.call_count, 3)
        self.assertEqual(result.patch_state, "exact")
        self.assertEqual(result.applied_patches, ("fix.patch", "remove.patch"))
        self.assertEqual(result.files["tools/helper.py"], "old\n")
        self.assertEqual(result.patched_files["tools/helper.py"], "new\n")
        self.assertEqual(result.patched_files["tools/created.py"], "created\n")
        self.assertIn("no literal entry", result.patched_states["tools/remove.py"])

    def test_lzma_source_archive_set_and_packaging_reader(self):
        import lzma
        from hashlib import sha256
        from launchpad_desktop.publication_chain import reconstruct_published_source, read_source_packaging

        def packed(path, content):
            result = BytesIO()
            with tarfile.open(fileobj=result, mode="w") as archive:
                member = tarfile.TarInfo(path)
                member.size = len(content)
                archive.addfile(member, BytesIO(content))
            return lzma.compress(result.getvalue(), format=lzma.FORMAT_ALONE)

        for fmt, version, archives in (
            ("3.0 (native)", "1", {"demo_1.tar.lzma": packed("demo-1/debian/control", b"Source: demo\n")}),
            ("3.0 (quilt)", "1-1", {
                "demo_1.orig.tar.lzma": packed("demo-1/README", b"upstream\n"),
                "demo_1.orig-extra.tar.lzma": packed("extra-1/file", b"component\n"),
                "demo_1-1.debian.tar.lzma": packed("debian/control", b"Source: demo\n"),
            }),
        ):
            with self.subTest(format=fmt):
                payloads = dict(archives)
                payloads["demo_" + version + ".dsc"] = (
                    f"Format: {fmt}\nSource: demo\nVersion: {version}\nChecksums-Sha256:\n"
                    + "".join(f" {sha256(value).hexdigest()} {len(value)} {name}\n"
                              for name, value in archives.items())
                ).encode()
                urls = ["https://launchpadlibrarian.net/1/" + name for name in payloads]
                record = NS(source_package_name="demo", source_package_version=version,
                            sourceFileUrls=Mock(return_value=urls))
                with patch("launchpad_desktop.publication_chain._download_source_file",
                           side_effect=lambda url, *args: payloads[url.rsplit("/", 1)[-1]]):
                    adoption = reconstruct_published_source(record, (), Event(), collect_packaging=True)
                    self.assertEqual(set(adoption.verified_files), set(archives))
                    self.assertEqual(adoption.packaging_files, (("debian/control", "Source: demo\n", "100644"),))
                    self.assertEqual(read_source_packaging(record, ("debian/control",), Event())["debian/control"],
                                     "Source: demo\n")

    def test_lzma_decoder_rejects_truncation_trailing_data_and_expansion_limit(self):
        import lzma
        from launchpad_desktop.publication_chain import _expanded_source
        compressed = lzma.compress(b"a" * 2048, format=lzma.FORMAT_ALONE)
        self.assertEqual(_expanded_source(compressed), b"a" * 2048)
        self.assertEqual(_expanded_source(compressed[:-1]), b"")
        self.assertEqual(_expanded_source(compressed + b"extra"), b"")
        with patch("launchpad_desktop.publication_chain._EXPANDED_LIMIT", 1024):
            self.assertEqual(_expanded_source(compressed), b"")
        oversized_dictionary = compressed[:1] + (128 * 1024 * 1024).to_bytes(4, "little") + compressed[5:]
        self.assertEqual(_expanded_source(oversized_dictionary), b"")

    def test_quilt_exact_context_and_atomic_failure(self):
        from launchpad_desktop.source_patches import (parse_unified_patch, apply_quilt_plan,
                                                     SourcePatchUnsupported)
        first = parse_unified_patch("--- a/a\n+++ b/a\n@@ -1 +1 @@\n-old\n+new\n", Event())
        second = parse_unified_patch("--- a/a\n+++ b/a\n@@ -1 +1 @@\n-new\n+final\n", Event())
        tree = {"a": ("file", "old\n")}
        self.assertEqual(apply_quilt_plan(tree, (("first", first), ("second", second)), Event())["a"],
                         ("file", "final\n"))
        with self.assertRaises(SourcePatchUnsupported):
            apply_quilt_plan(tree, (("first", first), ("again", first)), Event())
        self.assertEqual(tree["a"], ("file", "old\n"))
        with self.assertRaises(SourcePatchUnsupported):
            parse_unified_patch("--- a/../a\n+++ b/../a\n@@ -1 +1 @@\n-old\n+new\n", Event())
        with self.assertRaises(SourcePatchUnsupported):
            parse_unified_patch("GIT binary patch\nliteral 4\n", Event())
        with self.assertRaises(SourcePatchUnsupported):
            parse_unified_patch("diff --git a/a b/a\n"
                                "--- a/a\n+++ b/a\n@@ -1 +1 @@\n-old\n+new\n"
                                "diff --git a/another b/another\nnew file mode 100644\n", Event())
        with self.assertRaises(SourcePatchUnsupported):
            parse_unified_patch("diff --git a/other b/other\n"
                                "--- a/a\n+++ b/a\n@@ -1 +1 @@\n-old\n+new\n", Event())
        from launchpad_desktop.source_patches import quilt_plan
        with self.assertRaises(SourcePatchUnsupported):
            quilt_plan({"debian/patches": ("link or special entry", None)}, "ubuntu", Event())
        with self.assertRaises(SourcePatchUnsupported):
            apply_quilt_plan({"a": ("file", "prefix\nold\n")}, (("first", first),), Event())
        no_lf = parse_unified_patch("--- a/a\n+++ b/a\n@@ -1 +1 @@\n-old\n"
                                    "\\ No newline at end of file\n+new\n"
                                    "\\ No newline at end of file\n", Event())
        self.assertEqual(apply_quilt_plan({"a": ("file", "old")}, (("fix", no_lf),), Event())["a"],
                         ("file", "new"))


    def test_dsc_verified_quilt_overlay_and_checksum_mismatch(self):
        from hashlib import sha256
        from launchpad_desktop.publication_chain import reconstruct_published_source, SourceIntegrityError
        def packed(entries):
            result = BytesIO()
            with tarfile.open(fileobj=result, mode="w:gz") as archive:
                for name, data in entries:
                    member = tarfile.TarInfo(name)
                    member.size = len(data)
                    archive.addfile(member, BytesIO(data))
            return result.getvalue()
        payloads = {
            "demo_1.orig.tar.gz": packed([("demo-1/tools/helper.py", b"original\n"),
                                           ("demo-1/debian/control", b"old\n"),
                                           ("demo-1/debian/obsolete", b"old\n"),
                                           ("demo-1/addon/old", b"old\n")]),
            "demo_1.orig-addon.tar.gz": packed([("addon-1/new", b"component\n")]),
            "demo_1-1.debian.tar.gz": packed([("debian/control", b"Source: demo\n"),
                                               ("debian/patches/series", b"fix.patch\n"),
                                               ("tools/helper.py", b"overlaid\n")])
        }
        dsc = ("Format: 3.0 (quilt)\nSource: demo\nVersion: 1-1\nChecksums-Sha256:\n" +
               "".join(f" {sha256(value).hexdigest()} {len(value)} {name}\n"
                       for name, value in payloads.items())).encode()
        payloads["demo_1-1.dsc"] = dsc
        record = NS(source_package_name="demo", source_package_version="1-1",
                    sourceFileUrls=Mock(return_value=[
                        {"url": "https://launchpadlibrarian.net/1/" + name,
                         "size": len(payload), "sha256": sha256(payload).hexdigest()}
                        for name, payload in payloads.items()]))
        def download(url, limit, deadline, cancelled):
            return payloads[url.rsplit("/", 1)[-1]]
        paths = ("tools/helper.py", "debian/obsolete", "addon/old", "addon/new")
        with patch("launchpad_desktop.publication_chain._download_source_file", side_effect=download):
            result = reconstruct_published_source(record, paths, Event())
            self.assertEqual(result.format, "3.0 (quilt)")
            self.assertEqual(len(result.verified_files), 3)
            self.assertEqual(result.patch_state, "partial")
            self.assertIn("fix.patch", result.patch_note)
            self.assertFalse(result.patched_states)
            self.assertEqual(result.files["tools/helper.py"], "overlaid\n")
            self.assertEqual(result.files["debian/control"], "Source: demo\n")
            self.assertEqual(result.files["addon/new"], "component\n")
            self.assertNotIn("addon/old", result.files)
            self.assertNotIn("debian/obsolete", result.files)
            self.assertIn("no literal entry", result.states["debian/obsolete"])
            adoption = reconstruct_published_source(record, (), Event(), collect_packaging=True)
            self.assertEqual(dict((path, value) for path, value, mode in adoption.packaging_files),
                             {"debian/control": "Source: demo\n", "debian/patches/series": "fix.patch\n"})
            payloads["demo_1.orig.tar.gz"] += b"x"
            with self.assertRaises(SourceIntegrityError):
                reconstruct_published_source(record, paths, Event())
        record.sourceFileUrls.assert_called_with(include_meta=True)

    def test_native_adoption_retains_binary_and_literal_symlink(self):
        from hashlib import sha256
        from launchpad_desktop.publication_chain import reconstruct_published_source, SourceReconstructionUnavailable
        def packed(target):
            result = BytesIO()
            with tarfile.open(fileobj=result, mode="w:gz") as archive:
                data = b"\xff\x00\r\n"
                member = tarfile.TarInfo("demo-1/debian/assets/logo")
                member.size = len(data)
                archive.addfile(member, BytesIO(data))
                link = tarfile.TarInfo("demo-1/debian/link")
                link.type = tarfile.SYMTYPE
                link.linkname = target
                archive.addfile(link)
            return result.getvalue()
        record = NS(source_package_name="demo", source_package_version="1",
                    sourceFileUrls=Mock(return_value=["https://launchpadlibrarian.net/1/demo_1.dsc",
                                                      "https://launchpadlibrarian.net/1/demo_1.tar.gz"]))
        for target in ("assets/logo", "../../outside"):
            data = packed(target)
            dsc = ("Format: 3.0 (native)\nSource: demo\nVersion: 1\nChecksums-Sha256:\n"
                   f" {sha256(data).hexdigest()} {len(data)} demo_1.tar.gz\n").encode()
            with patch("launchpad_desktop.publication_chain._download_source_file",
                       side_effect=lambda url, *args: dsc if url.endswith(".dsc") else data):
                if target == "assets/logo":
                    result = reconstruct_published_source(record, ("debian/assets/logo", "debian/link"),
                                                          Event(), collect_packaging=True)
                    self.assertEqual(result.packaging_files, (
                        ("debian/assets/logo", b"\xff\x00\r\n", "100644"),
                        ("debian/link", "assets/logo", "120000")))
                    self.assertIsNone(result.files["debian/assets/logo"])
                    self.assertNotIn("debian/link", result.files)
                else:
                    with self.assertRaisesRegex(SourceReconstructionUnavailable, "Unsupported packaging payload"):
                        reconstruct_published_source(record, (), Event(), collect_packaging=True)

    def test_reconstruction_rejects_malformed_metadata_without_download(self):
        from launchpad_desktop.publication_chain import reconstruct_published_source, SourceReconstructionUnavailable
        for entry in ({"size": 20}, {"url": None}, {"url": "https://unrelated.example/demo.dsc"},
                      {"url": ["https://launchpadlibrarian.net/demo.dsc"]}):
            record = NS(sourceFileUrls=Mock(return_value=[entry]))
            with patch("launchpad_desktop.publication_chain._download_source_file") as download:
                with self.assertRaisesRegex(SourceReconstructionUnavailable, "Invalid source file URL"):
                    reconstruct_published_source(record, (), Event())
            download.assert_not_called()

    def test_dsc_identity_and_signed_envelope(self):
        from launchpad_desktop.publication_chain import _parse_dsc, SourceIntegrityError
        body = ("Format: 3.0 (native)\nSource: demo\nVersion: 2:1.0\n"
                "Checksums-Sha256:\n " + "a" * 64 + " 20 demo_1.0.tar.xz\n")
        signed = ("-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\n" + body +
                  "-----BEGIN PGP SIGNATURE-----\nnot-verified\n-----END PGP SIGNATURE-----\n").encode()
        self.assertEqual(_parse_dsc(signed, "demo", "2:1.0"),
                         ("3.0 (native)", {"demo_1.0.tar.xz": (20, "a" * 64)}))
        with self.assertRaises(SourceIntegrityError):
            _parse_dsc(signed, "demo", "1.0")
        with self.assertRaises(SourceIntegrityError):
            _parse_dsc((body + " " + "b" * 64 + " 20 demo_1.0.tar.xz\n").encode(), "demo", "2:1.0")


    def test_published_packaging_archive_reads_exact_text_and_rejects_duplicates(self):
        from launchpad_desktop.publication_chain import _archive_packaging_files
        def packed(entries):
            result = BytesIO()
            with tarfile.open(fileobj=result, mode="w:gz") as archive:
                for name, data in entries:
                    member = tarfile.TarInfo(name)
                    member.size = len(data)
                    archive.addfile(member, BytesIO(data))
            return result.getvalue()
        paths = ("debian/control", "debian/patches/series")
        data = packed([("demo-1/debian/control", b"Source: demo\n"),
                       ("demo-1/debian/patches/series", b"fix.patch\n"),
                       ("demo-1/debian/../control", b"wrong"),
                       ("demo-1/other/control", b"wrong")])
        self.assertEqual(_archive_packaging_files(data, paths, Event()),
                         {"debian/control": "Source: demo\n", "debian/patches/series": "fix.patch\n"})
        with self.assertRaises(ValueError):
            _archive_packaging_files(packed([("debian/control", b"a"),
                                             ("debian/control", b"b")]), paths, Event())
        with self.assertRaises(ValueError):
            _archive_packaging_files(packed([("a/debian/control", b"a"),
                                             ("b/debian/patches/series", b"b")]), paths, Event())
        cancelled = Event()
        cancelled.set()
        with self.assertRaises(Cancelled):
            _archive_packaging_files(data, paths, cancelled)


    def setUp(self):
        self.cancel = Event()
        self.selected = NS(link=BASE + "pub", name="source", version="1.2", series="noble", pocket="Release")
        self.build = NS(source_package_name="source", source_package_version="1.2",
                        distro_series_link=BASE + "ubuntu/noble", arch_tag="amd64", buildstate="Successfully built",
                        datecreated="now", archive_link=BASE + "original-archive", self_link=BASE + "build",
                        build_log_url="https://logs.example.test/file", upload_log_url=None)
        self.binary = NS(binary_package_name="different-binary", binary_package_version="1.2",
                         distro_arch_series_link=BASE + "ubuntu/noble/amd64", status="Superseded",
                         source_package_name="source", source_package_version="1.2", build_link=BASE + "build",
                         self_link=BASE + "binary", archive_link=BASE + "ppa", pocket="Release")
        self.record = NS(self_link=self.selected.link, archive_link=BASE + "ppa", source_package_name="source",
                         source_package_version="1.2", distro_series_link=BASE + "ubuntu/noble", pocket="Release",
                         status="Published", getBuilds=Mock(return_value=[self.build]),
                         getPublishedBinaries=Mock(return_value=[self.binary]))
        self.person = NS(getPPAByName=Mock(return_value=NS(self_link=BASE + "ppa")))
        self.lp = NS(people={"owner": self.person}, load=Mock(return_value=self.record))
        p = patch("launchpad_desktop.publication_chain.public_session", return_value=self.lp)
        self.session = p.start()
        self.addCleanup(p.stop)
        self.target = ("ppa", self.selected, 0)

    def test_build_navigation_uses_exact_current_source_reference(self):
        from launchpad_desktop.build_management import BuildDetails
        from launchpad_desktop.publication_chain import build_publication_chain
        details = BuildDetails(BASE + "build", "binary", "build", BASE + "ppa", "noble", "amd64",
                               "Successfully built", "", "", "", "", "", "", False, False,
                               self.selected.link, "source", "1.2")
        self.record.resource_type_link = BASE + "#source_package_publishing_history"
        page = build_publication_chain(details, "Binärpublikationen", 0, self.cancel)
        self.lp.load.assert_called_once_with(self.selected.link)
        self.person.getPPAByName.assert_not_called()
        self.assertEqual(page.rows[0].build_link, details.link)
        self.record.getPublishedBinaries.reset_mock()
        self.record.archive_link = BASE + "other"
        with self.assertRaises(RecipeChanged):
            build_publication_chain(details, "Binärpublikationen", 0, self.cancel)
        self.record.getPublishedBinaries.assert_not_called()

    def test_historical_build_resolves_only_its_latest_source(self):
        from launchpad_desktop.build_management import BuildDetails
        from launchpad_desktop.publication_chain import build_publication_chain
        details = BuildDetails(BASE + "build", "binary", "build", BASE + "ppa", "noble", "amd64",
                               "Successfully built", "", "", "", "", "", "", False, False,
                               "", "source", "1.2")
        self.build.resource_type_link = BASE + "#build"
        self.build.archive_link = BASE + "ppa"
        self.record.resource_type_link = BASE + "#source_package_publishing_history"
        self.record.status = "Superseded"
        self.build.getLatestSourcePublication = Mock(return_value=self.record)
        self.lp.load.return_value = self.build
        page = build_publication_chain(details, "Binärpublikationen", 0, self.cancel)
        self.lp.load.assert_called_once_with(details.link)
        self.build.getLatestSourcePublication.assert_called_once_with()
        self.assertIn("Superseded", page.summary)
        self.assertEqual(page.rows[0].build_link, details.link)
        self.record.getPublishedBinaries.reset_mock()
        self.build.getLatestSourcePublication.return_value = None
        page = build_publication_chain(details, "Binärpublikationen", 0, self.cancel)
        self.assertFalse(page.rows)
        self.assertIn("keine Quellpublikation", page.summary)
        self.record.getPublishedBinaries.assert_not_called()
        self.build.getLatestSourcePublication.reset_mock()
        self.build.source_package_version = "other"
        with self.assertRaises(RecipeChanged):
            build_publication_chain(details, "Binärpublikationen", 0, self.cancel)
        self.build.getLatestSourcePublication.assert_not_called()
        self.build.source_package_version = "1.2"
        self.build.getLatestSourcePublication.return_value = self.record
        self.record.archive_link = BASE + "other"
        with self.assertRaises(RecipeChanged):
            build_publication_chain(details, "Binärpublikationen", 0, self.cancel)
        self.record.getPublishedBinaries.assert_not_called()

    def test_exact_build_relation_keeps_original_archive(self):
        page = publication_chain("owner", self.target, "Binär-Builds", 0, self.cancel)
        self.lp.load.assert_called_once_with(self.selected.link)
        self.record.getBuilds.assert_called_once_with()
        self.record.getPublishedBinaries.assert_not_called()
        self.assertEqual(page.rows[0].build_link, BASE + "build")
        self.assertEqual(page.rows[0].cells[-1], "original-archive")
        self.assertIn("kein Nachweis", page.summary)

    def test_binary_history_keeps_build_identity(self):
        page = publication_chain("owner", self.target, "Binärpublikationen", 0, self.cancel)
        self.record.getPublishedBinaries.assert_called_once_with(active_binaries_only=False)
        self.record.getBuilds.assert_not_called()
        self.assertEqual(page.rows[0].cells[0], "different-binary")
        self.assertEqual(page.rows[0].cells[3], "Superseded")
        self.assertEqual(page.rows[0].cells[6], BASE + "build")
        self.assertEqual(page.rows[0].build_link, BASE + "build")
        self.assertEqual(page.rows[0].build_kind, "binary")
        self.assertEqual(page.rows[0].publication_link, BASE + "binary")
        self.assertFalse(page.rows[0].log_url)

    def test_binary_without_build_reference_has_no_build_action(self):
        self.binary.build_link = None
        page = publication_chain("owner", self.target, "Binärpublikationen", 0, self.cancel)
        self.assertEqual(page.rows[0].build_link, "")
        self.assertEqual(page.rows[0].build_kind, "")

    def test_pagination(self):
        self.record.getBuilds.return_value = [self.build] * 51
        page = publication_chain("owner", self.target, "Binär-Builds", 0, self.cancel)
        self.assertEqual(len(page.rows), 50)
        self.assertTrue(page.has_next)
        page = publication_chain("owner", self.target, "Binär-Builds", 50, self.cancel)
        self.assertEqual(len(page.rows), 1)
        self.assertFalse(page.has_next)

    def test_wrong_archive_or_version_not_followed(self):
        self.record.archive_link = BASE + "other"
        with self.assertRaises(RecipeChanged):
            publication_chain("owner", self.target, "Binär-Builds", 0, self.cancel)
        self.record.archive_link = BASE + "ppa"
        self.record.source_package_version = "1.3"
        with self.assertRaises(RecipeChanged):
            publication_chain("owner", self.target, "Binärpublikationen", 0, self.cancel)
        self.record.getBuilds.assert_not_called()
        self.record.getPublishedBinaries.assert_not_called()

    def test_cancel_before_network(self):
        self.cancel.set()
        with self.assertRaises(Cancelled):
            publication_chain("owner", self.target, "Binär-Builds", 0, self.cancel)
        self.session.assert_not_called()

    def test_native_source_manifest_exact_root_commit(self):
        url = "https://git.launchpad.net/~owner/project/+git/source"
        sha = "a" * 40
        payload = ("# git-build-recipe format 0.4 deb-version 1.2\n" + url + " git-commit:" + sha + "\n  nest packaging lp:other debian git-commit:" + "b"*40 + "\n").encode()
        buf = BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as archive:
            info = tarfile.TarInfo("source-1.2/debian/git-build-recipe.manifest")
            info.size = len(payload)
            archive.addfile(info, BytesIO(payload))
        self.assertEqual(_archive_manifest(buf.getvalue(), {url}, self.cancel), sha)
        self.assertEqual(_archive_manifest(buf.getvalue(), {"lp:wrong"}, self.cancel), "")

    def test_exact_published_source_precedes_recipe_dates(self):
        archive = NS(self_link=self.record.archive_link, getPublishedSources=Mock(return_value=[self.record]))
        series = NS(self_link=self.record.distro_series_link)
        head, old = "a"*40, "b"*40
        with patch("launchpad_desktop.publication_chain._read_manifest", return_value=old):
            evidence = published_source_evidence(archive, series, "source", {"lp:source"}, head, self.cancel)
        self.assertEqual((evidence.sha, evidence.version), (old, "1.2"))
        self.record.getBuilds.assert_not_called()
        with patch("launchpad_desktop.publication_chain._read_manifest", return_value=head):
            self.assertEqual(published_source_evidence(archive, series, "source", {"lp:source"}, head, self.cancel).state, "built")
            failed = NS(buildstate="Failed to build", self_link=BASE + "failed",
                        build_log_url="https://launchpadlibrarian.net/123/buildlog.txt.gz", arch_tag="arm64")
            self.record.getBuilds.return_value = [self.build, failed]
            evidence = published_source_evidence(archive, series, "source", {"lp:source"}, head, self.cancel)
            self.assertEqual(evidence.state, "failed")
            self.assertEqual(evidence.binary_builds, (("amd64", "Successfully built", self.build.self_link),
                                                     ("arm64", "Failed to build", failed.self_link)))
            self.assertEqual([(b.kind, b.link, b.log_url, b.architecture) for b in evidence.failed_builds],
                             [("binary", failed.self_link, failed.build_log_url, "arm64")])
            self.record.getBuilds.return_value = []
            self.assertEqual(published_source_evidence(archive, series, "source", {"lp:source"}, head, self.cancel).state, "unknown")
        with patch("launchpad_desktop.publication_chain._read_manifest", return_value=""):
            self.assertEqual(published_source_evidence(archive, series, "source", {"lp:source"}, head, self.cancel).sha, "")


    def test_metadata_only_version_does_not_read_manifest_or_builds(self):
        archive = NS(self_link=self.record.archive_link, getPublishedSources=Mock(return_value=[self.record]))
        series = NS(self_link=self.record.distro_series_link)
        with patch("launchpad_desktop.publication_chain._read_manifest") as manifest:
            evidence = published_source_evidence(archive, series, "source", {"lp:source"},
                                                "a"*40, self.cancel, verify_commit=False)
            manifest.assert_not_called()
        self.assertEqual((evidence.sha, evidence.version, evidence.state), ("", "1.2", "unknown"))
        self.assertIn("nicht bestätigt", evidence.note)
        self.record.getBuilds.assert_not_called()

    def test_missing_archive_codec_keeps_observed_version_and_names_module(self):
        archive = NS(self_link=self.record.archive_link, getPublishedSources=Mock(return_value=[self.record]))
        series = NS(self_link=self.record.distro_series_link)
        with patch("launchpad_desktop.publication_chain._read_manifest",
                   side_effect=ModuleNotFoundError("missing", name="_lzma")):
            evidence = published_source_evidence(archive, series, "source", {"lp:source"}, "a"*40, self.cancel)
        self.assertEqual((evidence.sha, evidence.version, evidence.state), ("", "1.2", "unknown"))
        self.assertIn("ModuleNotFoundError (_lzma)", evidence.note)
        self.record.getBuilds.assert_not_called()

    def test_debian_archive_codecs_are_supported(self):
        import bz2
        import lzma
        import io
        import tarfile
        from launchpad_desktop.publication_chain import _expanded_source
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w") as archive:
            data = b"source metadata"
            member = tarfile.TarInfo("debian/control")
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        for codec in (lzma, bz2):
            self.assertEqual(_expanded_source(codec.compress(raw.getvalue())), raw.getvalue())

    def test_version_and_manifest_survive_binary_read_failure(self):
        from urllib.error import HTTPError
        archive = NS(self_link=self.record.archive_link, getPublishedSources=Mock(return_value=[self.record]))
        series = NS(self_link=self.record.distro_series_link)
        self.record.getBuilds.side_effect = HTTPError("https://example.invalid", 504, "timeout", {}, None)
        with patch("launchpad_desktop.publication_chain._read_manifest", return_value="a"*40):
            evidence = published_source_evidence(archive, series, "source", {"lp:source"}, "a"*40, self.cancel)
        self.assertEqual((evidence.sha, evidence.version, evidence.state), ("a"*40, "1.2", "unknown"))
        self.assertIn("HTTP 504", evidence.note)


    def test_binary_publication_coverage_is_independent_of_build_success(self):
        from launchpad_desktop.publication_chain import binary_publication_coverage
        state, note = binary_publication_coverage(self.record, (self.build,), self.cancel)
        self.assertEqual(state, "waiting")
        self.assertIn("0/1", note)
        self.binary.status = "Published"
        state, note = binary_publication_coverage(self.record, (self.build,), self.cancel)
        self.assertEqual(state, "observed")
        self.assertIn("1/1", note)
        self.assertIn("nicht geprüft", note)
        self.binary.build_link = BASE + "different-build"
        self.assertEqual(binary_publication_coverage(self.record, (self.build,), self.cancel)[0], "waiting")
        self.binary.archive_link = BASE + "wrong-archive"
        self.assertEqual(binary_publication_coverage(self.record, (self.build,), self.cancel)[0], "unknown")

    def test_binary_publication_partial_or_failed_read_is_not_success(self):
        from launchpad_desktop.publication_chain import binary_publication_coverage
        self.record.getPublishedBinaries.return_value = [self.binary] * 201
        self.assertEqual(binary_publication_coverage(self.record, (self.build,), self.cancel)[0], "unknown")
        self.record.getPublishedBinaries.side_effect = TimeoutError()
        self.assertEqual(binary_publication_coverage(self.record, (self.build,), self.cancel)[0], "unknown")
        archive = NS(self_link=self.record.archive_link, getPublishedSources=Mock(return_value=[self.record]))
        series = NS(self_link=self.record.distro_series_link)
        with patch("launchpad_desktop.publication_chain._read_manifest", return_value="a"*40):
            evidence = published_source_evidence(archive, series, "source", {"lp:source"}, "a"*40, self.cancel)
        self.assertEqual(evidence.state, "built")
        self.assertEqual(evidence.binary_publication_state, "unknown")
        self.assertEqual(evidence.source_link, self.record.self_link)


class PackagingManifestTests(TestCase):
    def test_exact_component_and_base_are_required(self):
        from launchpad_desktop.publication_chain import _packaging_manifest_sha
        root = "a" * 40
        packaging = "b" * 40
        manifest = ("# git-build-recipe format 0.4 deb-version 1\n"
                    "lp:base git-commit:" + root + "\n"
                    "nest-part packaging lp:pack debian debian git-commit:" + packaging + "\n")
        args = ({"lp:base"}, root, "packaging", {"lp:pack"})
        self.assertEqual(_packaging_manifest_sha(manifest, *args), packaging)
        for invalid in (manifest.replace(root, "c"*40), manifest.replace("lp:pack", "lp:wrong"),
                        manifest.replace("debian debian", "debian other"),
                        manifest + "merge extra lp:other git-commit:" + root + "\n"):
            self.assertEqual(_packaging_manifest_sha(invalid, *args), "")


class PublishedBinaryControlTests(TestCase):
    @staticmethod
    def deb(control):
        from io import BytesIO
        import tarfile
        packed = BytesIO()
        with tarfile.open(fileobj=packed, mode="w:gz") as archive:
            member = tarfile.TarInfo("./control")
            member.size = len(control)
            archive.addfile(member, BytesIO(control))
        def ar(name, payload):
            header = (name.ljust(16) + "0".ljust(12) + "0".ljust(6) +
                      "0".ljust(6) + "100644".ljust(8) + str(len(payload)).ljust(10) + "`\n")
            return header.encode("ascii") + payload + (b"\n" if len(payload) % 2 else b"")
        return b"!<arch>\n" + ar("debian-binary", b"2.0\n") + ar("control.tar.gz", packed.getvalue()) + ar("data.tar.gz", b"fixture")

    def test_hash_verified_binary_metadata_and_rejected_mismatch(self):
        from hashlib import sha256
        from time import monotonic
        from launchpad_desktop.publication_chain import read_published_binary_control
        control = b"Package: demo-bin\nVersion: 1\nArchitecture: amd64\nProvides: virtual-api (= 2)\n"
        data = self.deb(control)
        digest = sha256(data).hexdigest()
        entry = {"url": "https://launchpadlibrarian.net/1/demo.deb", "size": len(data), "sha256": digest}
        record = NS(status="Published", binaryFileUrls=Mock(return_value=[entry]))
        with patch("launchpad_desktop.publication_chain._download_source_file", return_value=data) as download:
            self.assertEqual(read_published_binary_control(record, Event(), monotonic()+10), (control.decode(), digest))
            record.binaryFileUrls.assert_called_once_with(include_meta=True)
            download.assert_called_once()
            entry["sha256"] = "0"*64
            with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                read_published_binary_control(record, Event(), monotonic()+10)
            entry["size"] = 100000000
            download.reset_mock()
            with self.assertRaises(ValueError):
                read_published_binary_control(record, Event(), monotonic()+10)
            download.assert_not_called()


class PublishedDebInspectionTests(TestCase):
    def test_exact_published_choices_and_verified_artifact(self):
        from hashlib import sha256
        from types import SimpleNamespace as NS
        from launchpad_desktop.publication_chain import published_deb_choices, inspect_published_deb
        from launchpad_desktop.launchpad import RecipeChanged
        from test_deb_inspection import ar, tar, CONTROL
        root = "https://api.launchpad.net/devel/"
        archive = root + "~owner/+archive/ubuntu/daily"
        series = root + "ubuntu/noble"
        source_link = archive + "/+sourcepub/1"
        target = NS(archive=archive, series=series, source_publication_link=source_link,
                    source_publication_name="demo", published_version="1.2-3")
        payload = ar((("debian-binary", b"2.0\n"), ("control.tar", tar((("control", CONTROL),))),
                      ("data.tar", tar((("usr/bin/demo", b"data"),)))))
        binary = NS(self_link=archive + "/+binarypub/2", archive_link=archive,
                    pocket="Release", source_package_name="demo", source_package_version="1.2-3",
                    binary_package_name="demo", binary_package_version="1.2-3", status="Published",
                    architecture_specific=True, distro_arch_series_link=series + "/amd64",
                    build_link=archive + "/+build/3",
                    binaryFileUrls=Mock(return_value=[{"url": "https://launchpadlibrarian.net/1/demo.deb",
                        "size": len(payload), "sha256": sha256(payload).hexdigest()}]))
        source = NS(self_link=source_link, archive_link=archive, distro_series_link=series,
                    source_package_name="demo", source_package_version="1.2-3", status="Published",
                    pocket="Release", getPublishedBinaries=Mock(return_value=[binary]))
        lp = Mock()
        lp.load.return_value = source
        with patch("launchpad_desktop.publication_chain.public_session", return_value=lp), \
             patch("launchpad_desktop.publication_chain._download_source_file", return_value=payload) as fetch:
            choices, partial = published_deb_choices(target, Event())
            self.assertFalse(partial)
            self.assertEqual(len(choices), 1)
            fetch.assert_not_called()
            result = inspect_published_deb(target, choices[0], Event())
            self.assertEqual(result.control, CONTROL.decode())
            self.assertIn(binary.self_link, result.provenance)
            self.assertIn(sha256(payload).hexdigest(), result.provenance)
            self.assertEqual(result.data_members[0].name, "usr/bin/demo")
            binary.binary_package_version = "2"
            fetch.reset_mock()
            with self.assertRaises(RecipeChanged):
                inspect_published_deb(target, choices[0], Event())
            fetch.assert_not_called()
            binary.binary_package_version = "1.2-3"
            source.status = "Superseded"
            with self.assertRaises(RecipeChanged):
                published_deb_choices(target, Event())

