"""Offline update discovery and exact artifact/ABI handling; no live downloads."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

from mobile_updates import MobileBuild, MobileUpdate, MobileUpdates, discover_update, download_update, eligible_run, extract_apk, reviewed_artifact
from launchpad_desktop.launchpad import Cancelled


class MobileUpdateTests(TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 7, tzinfo=timezone.utc)
        self.installed = MobileBuild("a" * 40, "arm64-v8a", 30)
        self.new = MobileBuild("b" * 40, "arm64-v8a", 31)
        self.digest = "sha256:" + "c" * 64
        self.expiry = self.now + timedelta(days=1)
        self.row = {"id": 13, "name": f"launchpad-mobile-arm64-v8a-{self.new.head}", "expired": False,
                    "expires_at": self.expiry.isoformat(), "digest": self.digest, "size_in_bytes": 100,
                    "workflow_run": {"id": 12, "head_sha": self.new.head, "head_branch": "main",
                                     "repository_id": 1484478987, "head_repository_id": 1484478987}}
        self.run = {"id": 12, "workflow_id": 443058416, "head_sha": self.new.head, "head_branch": "main",
                    "status": "completed", "conclusion": "success", "run_number": 31}
        self.selected = MobileUpdate(self.new, 12, 13, self.digest, self.expiry)
        self.failed_run = dict(self.run, conclusion="failure")
        self.jobs = {"total_count": 4, "jobs": [
            {"name": name, "run_id": 12, "head_sha": self.new.head,
             "status": "completed", "conclusion": conclusion}
            for name, conclusion in (("mobile-workspace", "success"),
                                     ("android-mobile (aarch64, arm64-v8a)", "success"),
                                     ("android-mobile (x86_64, x86_64)", "failure"),
                                     ("emulator", "skipped"))]}

    def test_exact_repository_workflow_abi_and_newer_version(self):
        self.assertEqual(self.new.version_code, 100031)
        self.assertIsNone(reviewed_artifact(dict(self.row, expired=True), self.installed, self.now))
        self.assertIsNone(reviewed_artifact(dict(self.row, name="launchpad-mobile-x86_64-" + self.new.head),
                                            self.installed, self.now))
        for run, expected in ((self.run, self.selected), (dict(self.run, conclusion="cancelled"), None),
                              (dict(self.run, run_number=29), None), (dict(self.run, workflow_id=7), None)):
            with patch("mobile_updates._github_token", return_value="fixture"), \
                 patch("mobile_updates._github_get", side_effect=[({"artifacts": [self.row]}, False), (run, False)]):
                self.assertEqual(discover_update("actor", self.installed, Event(), self.now), expected)

    def test_phone_update_when_only_other_abi_failed(self):
        cancel = Event()
        with patch("mobile_updates._github_token", return_value="fixture"), \
             patch("mobile_updates._github_get", side_effect=[({"artifacts": [self.row]}, False),
                   (self.failed_run, False), (self.jobs, False)]) as get:
            self.assertEqual(discover_update("actor", self.installed, cancel, self.now), self.selected)
            from mobile_updates import ROOT
            get.assert_called_with(ROOT + "/actions/runs/12/jobs", cancel,
                                   {"per_page": 100, "filter": "latest"}, "fixture")

    def test_partial_run_rejects_missing_wrong_or_failed_required_jobs(self):
        from copy import deepcopy
        from dataclasses import replace
        variants = []
        for index, field, value in ((0, "conclusion", "failure"), (1, "conclusion", "failure"),
                                    (1, "head_sha", "d" * 40), (1, "run_id", 99),
                                    (1, "status", "in_progress"), (2, "conclusion", "cancelled"),
                                    (3, "conclusion", "failure"), (3, "name", "mobile-workspace")):
            jobs = deepcopy(self.jobs)
            jobs["jobs"][index][field] = value
            variants.append(jobs)
        variants.extend([None, {}, {"total_count": 4, "jobs": self.jobs["jobs"][:3]},
                         {"total_count": 5, "jobs": self.jobs["jobs"]}])
        for jobs in variants:
            with self.subTest(jobs=jobs):
                self.assertFalse(eligible_run(self.failed_run, 12, self.new.head, self.installed, jobs=jobs))
        self.assertFalse(eligible_run(self.failed_run, 12, self.new.head,
                                      replace(self.installed, abi="x86_64"), jobs=self.jobs))
        self.assertFalse(eligible_run(dict(self.failed_run, status="in_progress"), 12,
                                      self.new.head, self.installed, jobs=self.jobs))
        self.assertFalse(eligible_run(dict(self.failed_run, head_branch="other"), 12,
                                      self.new.head, self.installed, jobs=self.jobs))

    def test_partial_run_revalidated_before_download(self):
        with TemporaryDirectory() as directory:
            bridge = Mock()
            bridge.directory.return_value = directory
            def fetch(aid, token, destination, limit, cancelled):
                with ZipFile(destination, "w") as archive:
                    archive.writestr(self.selected.filename, b"synthetic-apk")
                return "c" * 64
            with patch("mobile_updates._github_token", return_value="fixture"), \
                 patch("mobile_updates._github_get", side_effect=[(self.failed_run, False),
                       (self.jobs, False), ({"artifacts": [self.row]}, False)]), \
                 patch("mobile_updates.fetch_artifact", side_effect=fetch):
                self.assertEqual(download_update("actor", self.installed, self.selected,
                                                 bridge, Event(), self.now), self.selected)
            bridge.validate.assert_called_once()
            self.assertEqual(bridge.validate.call_args.args[1], self.new.version_code)
            bridge.reset_mock()
            with patch("mobile_updates._github_token", return_value="fixture"), \
                 patch("mobile_updates._github_get", side_effect=[(self.failed_run, False),
                       ({"total_count": 0, "jobs": []}, False)]), \
                 patch("mobile_updates.fetch_artifact") as download:
                with self.assertRaises(ValueError):
                    download_update("actor", self.installed, self.selected, bridge, Event(), self.now)
                download.assert_not_called()
            bridge.validate.assert_not_called()

    def test_download_checks_digest_and_native_package_before_publish(self):
        with TemporaryDirectory() as directory:
            bridge = Mock()
            bridge.directory.return_value = directory
            def fetch(aid, token, destination, limit, cancelled):
                with ZipFile(destination, "w") as archive:
                    archive.writestr(self.selected.filename, b"synthetic-apk")
                return "c" * 64
            with patch("mobile_updates._github_token", return_value="fixture"), \
                 patch("mobile_updates._github_get", side_effect=[(self.run, False), ({"artifacts": [self.row]}, False)]), \
                 patch("mobile_updates.fetch_artifact", side_effect=fetch):
                self.assertEqual(download_update("actor", self.installed, self.selected, bridge, Event(), self.now), self.selected)
            self.assertEqual((Path(directory) / "ready.apk").read_bytes(), b"synthetic-apk")
            self.assertEqual(bridge.validate.call_args.args[1], 100031)
            self.assertEqual([p.name for p in Path(directory).iterdir()], ["ready.apk"])
            bridge.validate.reset_mock()
            with patch("mobile_updates._github_token", return_value="fixture"), \
                 patch("mobile_updates._github_get", side_effect=[(self.run, False), ({"artifacts": [self.row]}, False)]), \
                 patch("mobile_updates.fetch_artifact", return_value="d" * 64):
                with self.assertRaises(ValueError):
                    download_update("actor", self.installed, self.selected, bridge, Event(), self.now)
            bridge.validate.assert_not_called()
            self.assertEqual((Path(directory) / "ready.apk").read_bytes(), b"synthetic-apk")

    def test_artifact_download_reuses_verified_android_context(self):
        import ssl
        from launchpad_desktop.update_download import fetch_artifact
        context = ssl.create_default_context()
        with TemporaryDirectory() as directory:
            dest = Path(directory) / "artifact.zip"
            with patch("launchpad_desktop.update_download.build_opener") as build:
                response = build.return_value.open.return_value.__enter__.return_value
                response.geturl.return_value = "https://example.invalid/artifact"
                response.read.side_effect = [b"fixture", b""]
                fetch_artifact(13, "fixture", dest, 1024, Event(), https_context=context)
                from urllib.request import HTTPSHandler
                self.assertIsInstance(build.call_args.args[1], HTTPSHandler)
                self.assertIs(build.call_args.args[1]._context, context)
                self.assertEqual(dest.read_bytes(), b"fixture")
                context.check_hostname = False
                context.verify_mode = ssl.CERT_NONE
                with self.assertRaises(ValueError):
                    fetch_artifact(13, "fixture", dest, 1024, Event(), https_context=context)
                self.assertEqual(build.call_count, 1)

    def test_mobile_download_passes_android_context_to_shared_transport(self):
        context = object()
        with TemporaryDirectory() as directory:
            bridge = Mock()
            bridge.directory.return_value = directory
            with patch("mobile_updates._github_token", return_value="fixture"), \
                 patch("mobile_updates._github_get", side_effect=[(self.run, False), ({"artifacts": [self.row]}, False)]), \
                 patch("mobile_updates.fetch_artifact", return_value="wrong") as fetch:
                with self.assertRaises(ValueError):
                    download_update("actor", self.installed, self.selected, bridge, Event(), self.now,
                                    https_context=context)
                self.assertIs(fetch.call_args.kwargs["https_context"], context)
                bridge.validate.assert_not_called()

    def test_archive_rejects_debug_and_extra_members(self):
        with TemporaryDirectory() as directory:
            archive, dest = Path(directory) / "archive.zip", Path(directory) / "apk"
            with ZipFile(archive, "w") as out:
                out.writestr(self.selected.filename.replace("signed-test", "debug"), b"fixture")
            with self.assertRaises(ValueError):
                extract_apk(archive, self.selected.filename, dest, Event())
            self.assertFalse(dest.exists())
            with ZipFile(archive, "w") as out:
                out.writestr(self.selected.filename, b"fixture")
                out.writestr("../other", b"fixture")
            with self.assertRaises(ValueError):
                extract_apk(archive, self.selected.filename, dest, Event())
            self.assertFalse(dest.exists())


    def test_explicit_check_without_verified_identity_reports_reason(self):
        from PySide6.QtCore import QObject, Signal
        class Auth(QObject):
            identityChanged = Signal()
            githubAccount = ""
            storeState = "ready"
        auth = Auth()
        settings = Mock()
        settings.value.return_value = False
        updates = MobileUpdates(auth, settings, self.installed, Mock())
        with patch("mobile_updates.UpdateJob") as job:
            updates.checkNow()
            self.assertEqual(updates.status, "login-required")
            auth.storeState = "unavailable"
            updates.checkNow()
            self.assertEqual(updates.status, "store-unavailable")
            job.assert_not_called()
        updates.shutdown()
