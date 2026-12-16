from contextlib import contextmanager
from email.message import Message
import gzip
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from launchpad_desktop.build_management import _details, change_build, dashboard, read_build
from launchpad_desktop.launchpad import Cancelled, PAGE_SIZE, RecipeChanged, WriteUnconfirmed, export_public_log, read_public_log

ROOT = "https://api.launchpad.net/devel/~test/+archive/ubuntu/daily"
LINK = ROOT + "/+build/123"
LOG = "https://launchpad.net/log"


def build(state="Failed to build", kind="binary", **overrides):
    fields = dict(resource_type_link="https://api.launchpad.net/devel/#" +
                  ("build" if kind == "binary" else "source_package_recipe_build"),
                  self_link=LINK, title="Example build", archive_link=ROOT,
                  source_package_name="example", source_package_version="1",
                  distro_series_link="https://api.launchpad.net/devel/ubuntu/noble",
                  arch_tag="amd64", buildstate=state, datecreated="2026-12-05",
                  date_started="start", datebuilt="finish", duration="10 seconds",
                  web_link="https://launchpad.net/example", build_log_url=LOG,
                  upload_log_url=None, can_be_retried=state == "Failed to build",
                  can_be_cancelled=state == "Currently building")
    fields.update(overrides)
    return Mock(**fields)


def sessions(*builds):
    clients = iter(builds)

    @contextmanager
    def factory(account):
        yield Mock(load=Mock(return_value=next(clients)))
    return factory


class BuildManagementTests(unittest.TestCase):
    def test_dashboard_uses_server_counters_and_one_page(self):
        archive = Mock()
        archive.getBuildCounters.return_value = dict(total=350, pending=5, failed=4, succeeded=340)
        archive.getBuildRecords.return_value = [build() for _ in range(PAGE_SIZE + 1)]
        client = SimpleNamespace(people={"test": Mock(getPPAByName=Mock(return_value=archive))})
        with patch("launchpad_desktop.build_management.public_session", return_value=client):
            page = dashboard("test", "daily", 0, Event())
        archive.getBuildCounters.assert_called_once_with(include_needsbuild=True)
        archive.getBuildRecords.assert_called_once_with()
        self.assertIn("Gesamt: 350", page.summary)
        self.assertIn("Überholt: unbekannt", page.summary)
        self.assertEqual(page.dashboard_metrics.ppa, "daily")
        self.assertEqual(page.dashboard_metrics.values, (350, 5, 4, 340, None))
        self.assertEqual(len(page.rows), PAGE_SIZE)
        self.assertTrue(page.has_next)
        self.assertEqual(page.rows[0].build_link, LINK)

    def test_debian_versions_match_policy(self):
        from launchpad_desktop.build_management import compare_debian_versions
        for older, newer in (("1.9", "1.10"), ("1.0~rc1", "1.0"),
                             ("1.0", "1.0-1"), ("1.0-2", "1.0-10"),
                             ("99.0", "1:1.0"), ("1.0a", "1.0+"),
                             ("1.0+git9", "1.0+git10"),
                             ("1.0-1~ubuntu24.04.1", "1.0-1")):
            self.assertLess(compare_debian_versions(older, newer), 0)
            self.assertGreater(compare_debian_versions(newer, older), 0)
        self.assertEqual(compare_debian_versions("0:1.01-0", "1.1"), 0)

    def test_current_dashboard_resolves_across_history_pages_before_filtering(self):
        old = build(source_package_version="1.9", self_link=LINK + "old")
        newer = build("Successfully built", source_package_version="1.10", self_link=LINK + "new")
        noble = build(source_package_version="1.10", self_link=LINK + "noble",
                      distro_series_link="https://api.launchpad.net/devel/ubuntu/resolute")
        arm = build(source_package_version="1.10", self_link=LINK + "arm", arch_tag="arm64")
        filler = [build("Successfully built", source_package_name="other",
                        source_package_version=str(i + 1), self_link=LINK + str(i)) for i in range(PAGE_SIZE + 1)]
        archive = Mock()
        archive.getBuildRecords.return_value = [old, noble, arm, *filler, newer]
        client = SimpleNamespace(people={"test": Mock(getPPAByName=Mock(return_value=archive))})
        with patch("launchpad_desktop.build_management.public_session", return_value=client):
            page = dashboard("test", "daily", 0, Event(), current=True)
        self.assertEqual({row.build_link for row in page.rows},
                         {LINK + "new", LINK + "noble", LINK + "arm", LINK + str(PAGE_SIZE)})
        self.assertEqual(page.dashboard_metrics.values, (4, 0, 2, 2, PAGE_SIZE + 1))
        self.assertTrue(page.dashboard_metrics.current)
        self.assertFalse(page.has_next)
        archive.getBuildRecords.assert_called_once_with()
        archive.getBuildCounters.assert_not_called()

    def test_newest_pending_or_failed_remains_current_and_partial_counts_unknown(self):
        from launchpad_desktop.build_management import current_build_snapshot, CURRENT_BUILD_LIMIT
        old = build("Successfully built", source_package_version="1", self_link=LINK + "old")
        new = build("Needs building", source_package_version="2", self_link=LINK + "new")
        archive = Mock()
        archive.getBuildRecords.return_value = [old, new]
        rows, metrics, _ = current_build_snapshot(archive, "daily", Event(), "now")
        self.assertEqual([row.build_link for row in rows], [LINK + "new"])
        self.assertEqual(metrics.values, (1, 1, 0, 0, 1))
        archive.getBuildRecords.return_value = [old, new] + [
            build("Successfully built", source_package_name="other",
                  source_package_version=str(i + 1), self_link=LINK + str(i))
            for i in range(CURRENT_BUILD_LIMIT)]
        rows, metrics, note = current_build_snapshot(archive, "daily", Event(), "now")
        self.assertEqual(metrics.values, (None,) * 5)
        self.assertIn("Teilansicht", note)

    def test_historical_repair_requires_newer_success_in_exact_target(self):
        from launchpad_desktop.build_management import newer_successful_build
        old = build(source_package_version="1.9", self_link=LINK + "old")
        new = build("Successfully built", source_package_version="1.10", self_link=LINK + "new")
        other = build("Successfully built", source_package_version="99", arch_tag="arm64", self_link=LINK + "arm")
        foreign = build("Successfully built", source_package_version="99", archive_link=ROOT + "other", self_link=LINK + "foreign")
        series = build("Successfully built", source_package_version="99", distro_series_link="https://api.launchpad.net/devel/ubuntu/resolute", self_link=LINK + "series")
        archive = Mock(self_link=ROOT)
        archive.getBuildRecords.return_value = [old, other, foreign, series, new]
        self.assertEqual(newer_successful_build(archive, old, Event()).build_link, new.self_link)
        archive.getBuildRecords.assert_called_once_with(source_name="example")
        archive.getBuildRecords.return_value = [old, other, foreign, series]
        self.assertIsNone(newer_successful_build(archive, old, Event()))
        archive.getBuildRecords.return_value = [old, new, build(source_package_version="2", self_link=LINK + "failed")]
        self.assertIsNone(newer_successful_build(archive, old, Event()))
        archive.getBuildRecords.return_value = [old, new, build(source_package_version="1.10", self_link=LINK + "tie", datecreated=None)]
        self.assertIsNone(newer_successful_build(archive, old, Event()))

    def test_equal_versions_do_not_hide_an_attempt_with_unknown_date(self):
        from launchpad_desktop.build_management import current_build_snapshot
        archive = Mock()
        earlier = build(self_link=LINK + "earlier", datecreated="2026-12-01")
        unknown = build(self_link=LINK + "unknown", datecreated=None)
        latest = build("Successfully built", self_link=LINK + "latest", datecreated="2026-12-02")
        archive.getBuildRecords.return_value = [earlier, unknown, latest]
        rows, metrics, note = current_build_snapshot(archive, "daily", Event(), "now")
        self.assertIn(LINK + "unknown", [row.build_link for row in rows])
        self.assertEqual(metrics.values, (None,) * 5)
        archive.getBuildRecords.return_value = [earlier, latest]
        rows, metrics, _ = current_build_snapshot(archive, "daily", Event(), "now")
        self.assertEqual([row.build_link for row in rows], [LINK + "latest"])
        self.assertEqual(metrics.values, (1, 0, 0, 1, 1))

    def test_upload_filename_collision_explains_rejection_and_next_action(self):
        from launchpad_desktop.launchpad import build_log_findings, format_build_log_findings, upload_collision_summary
        filename = "example_1.0~dev-0~202612111939~ubuntu24.04.1.tar.xz"
        rejection = f"File {filename} already exists in Example Daily Builds, but uploaded version has different contents."
        findings = build_log_findings(rejection)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].code, "upload")
        self.assertIn(filename, format_build_log_findings(findings, True))
        self.assertIn("neue eindeutige Paketversion", format_build_log_findings(findings, True))
        self.assertIn("new unique package version", format_build_log_findings(findings, False))
        self.assertNotIn("existiert bereits", format_build_log_findings(build_log_findings("Failed to upload"), True))
        self.assertIn("Nächster Schritt:", upload_collision_summary(findings, True))
        self.assertIn("Next step:", upload_collision_summary(findings, False))
        self.assertEqual(upload_collision_summary(build_log_findings("Failed to upload"), True), "")
        orig = build_log_findings("File example_1.0.orig.tar.xz already exists in Example PPA, but uploaded version has different contents.")
        self.assertIn("Upstream-Version", upload_collision_summary(orig, True))

    def test_problem_summary_uses_observed_findings_and_next_steps(self):
        from launchpad_desktop.launchpad import LogPreview, build_log_findings, build_log_problem_summary
        raw = "foo.cpp:3:9: error: missing declaration"
        preview = LogPreview(raw, True, ("tools/missing.py",), build_log_findings(raw))
        german = build_log_problem_summary(preview, True)
        english = build_log_problem_summary(preview, False)
        self.assertIn("tools/missing.py", german)
        self.assertIn("Nächster Schritt:", german)
        self.assertIn("Compiler", german)
        self.assertIn("Nur Log-Vorschau", german)
        self.assertIn("Next step:", english)
        self.assertIn("tools/missing.py", english)
        self.assertEqual(build_log_problem_summary(LogPreview("exit code 1", False), True), "")
        upload = LogPreview("Failed to upload", False, (), build_log_findings("Failed to upload"))
        self.assertIn("Upload-Protokoll", build_log_problem_summary(upload, True))
        self.assertNotIn("existiert bereits", build_log_problem_summary(upload, True))

    def test_upload_failure_prefers_upload_log_across_existing_views(self):
        from launchpad_desktop.build_management import failed_build_reference
        from launchpad_desktop.launchpad import binary_build_row, list_public_recipe_builds
        upload = "https://launchpad.net/upload-log"
        for kind in ("binary", "recipe"):
            for state, upload_url, expected in (
                ("Failed to upload", upload, upload),
                ("Failed to upload", None, LOG),
                ("Failed to build", upload, LOG),
            ):
                with self.subTest(kind=kind, state=state, upload=upload_url):
                    record = build(state, kind, upload_log_url=upload_url)
                    self.assertEqual(_details(record, kind, LINK).log_url, expected)
                    self.assertEqual(failed_build_reference(record, kind).log_url, expected)
                    if kind == "binary":
                        self.assertEqual(binary_build_row(record, "daily").log_url, expected)
                    else:
                        recipe = SimpleNamespace(name="daily", builds=[record])
                        with patch("launchpad_desktop.launchpad.public_session",
                                   return_value=Mock(load=Mock(return_value=recipe))):
                            page = list_public_recipe_builds(LINK, 0, Event())
                        self.assertEqual(page.rows[0].log_url, expected)

    def test_binary_details_keep_current_source_publication(self):
        ref = ROOT + "/+sourcepub/42"
        details = _details(build(current_source_publication_link=ref), "binary", LINK)
        self.assertTrue(details.has_source_publication)
        self.assertEqual((details.source_publication_link, details.source_name, details.source_version),
                         (ref, "example", "1"))
        historical = _details(build(current_source_publication_link=None), "binary", LINK)
        self.assertFalse(historical.has_source_publication)
        self.assertTrue(historical.can_lookup_source_publication)
        self.assertFalse(_details(build(kind="recipe"), "recipe", LINK).can_lookup_source_publication)

    def test_recipe_details_distinguish_source_build(self):
        with patch("launchpad_desktop.build_management.public_session",
                   return_value=Mock(load=Mock(return_value=build(kind="recipe")))):
            details = read_build(LINK, "recipe", Event())
        self.assertEqual(details.architecture, "Quellpaket")
        self.assertEqual(details.kind, "recipe")
        self.assertTrue(details.can_retry)

    def test_retry_once_and_readback(self):
        old = build()
        new = build("Needs building", date_started=None, datebuilt=None, build_log_url=None)
        result = change_build("test", (_details(old, "binary", LINK), "retry"),
                              Event(), sessions(old, new))
        old.retry.assert_called_once_with()
        self.assertEqual(result.state, "Needs building")
        self.assertEqual(result.log_url, "")

    def test_recipe_cancel_readback(self):
        old = build("Currently building", "recipe")
        new = build("Cancelling build", "recipe")
        result = change_build("test", (_details(old, "recipe", LINK), "cancel"),
                              Event(), sessions(old, new))
        old.cancel.assert_called_once_with()
        self.assertEqual(result.state, "Cancelling build")

    def test_stale_attempt_does_not_mutate(self):
        old = build()
        current = build("Currently building")
        with self.assertRaises(RecipeChanged):
            change_build("test", (_details(old, "binary", LINK), "retry"),
                         Event(), sessions(current))
        current.retry.assert_not_called()

    def test_unavailable_action_does_not_mutate(self):
        old = build(can_be_retried=False)
        with self.assertRaises(RecipeChanged):
            change_build("test", (_details(old, "binary", LINK), "retry"),
                         Event(), sessions(old))
        old.retry.assert_not_called()

    def test_lost_response_is_not_retried(self):
        old = build()
        old.retry.side_effect = TimeoutError()
        with self.assertRaises(WriteUnconfirmed):
            change_build("test", (_details(old, "binary", LINK), "retry"),
                         Event(), sessions(old, build()))
        old.retry.assert_called_once()

    def test_timeout_after_cancel_can_be_confirmed(self):
        old = build("Currently building")
        old.cancel.side_effect = TimeoutError()
        result = change_build("test", (_details(old, "binary", LINK), "cancel"),
                              Event(), sessions(old, build("Cancelled build")))
        old.cancel.assert_called_once()
        self.assertEqual(result.state, "Cancelled build")

    def test_resource_type_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):
            _details(build(kind="recipe"), "binary", LINK)


class Response(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.headers = Message()
        self.headers["Content-Type"] = "application/octet-stream"

    def geturl(self):
        return LOG


class ExportTests(unittest.TestCase):
    def test_full_export_is_not_limited_to_preview(self):
        raw = b"build log\n" * 300000
        with TemporaryDirectory() as directory:
            path = Path(directory) / "build.log"
            with patch("urllib.request.urlopen", return_value=Response(gzip.compress(raw))):
                self.assertTrue(read_public_log(LOG, Event()).truncated)
            with patch("urllib.request.urlopen", return_value=Response(gzip.compress(raw))):
                self.assertEqual(export_public_log(LOG, path, Event()), (str(path), len(raw)))
            self.assertEqual(path.read_bytes(), raw)

    def test_failed_export_preserves_original(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "build.log"
            path.write_bytes(b"old")
            with patch("urllib.request.urlopen", return_value=Response(gzip.compress(b"new")[:-5])):
                with self.assertRaises(EOFError):
                    export_public_log(LOG, path, Event())
            self.assertEqual(path.read_bytes(), b"old")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_cancelled_export_does_not_open_network(self):
        cancelled = Event()
        cancelled.set()
        with patch("urllib.request.urlopen") as network:
            with self.assertRaises(Cancelled):
                export_public_log(LOG, "unused", cancelled)
            network.assert_not_called()


class ScopedRecipeBuildTests(unittest.TestCase):
    def test_scope(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from launchpad_desktop.build_management import read_scoped_recipe_build
        good = SimpleNamespace(link="build", kind="recipe", archive="archive", series="noble")
        with patch("launchpad_desktop.build_management.read_build", return_value=good):
            self.assertIs(read_scoped_recipe_build("build", "archive", "ubuntu/noble", Event()), good)
            with self.assertRaises(ValueError):
                read_scoped_recipe_build("build", "other", "ubuntu/noble", Event())
            with self.assertRaises(ValueError):
                read_scoped_recipe_build("build", "archive", "ubuntu/jammy", Event())

if __name__ == "__main__":
    unittest.main()
