from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch
import json
from zipfile import ZipFile

from launchpad_desktop.updates import AvailableUpdate, REPOSITORY_ID, WORKFLOW_ID
from launchpad_desktop.update_download import download_update, verify_file, manifest_hash, read_single_zip, release_notes, notes_action


class DownloadTests(TestCase):
    def setUp(self):
        self.payload = b"MZ" + b"test installer"
        self.digest = hashlib.sha256(self.payload).hexdigest()
        self.head = "a" * 40
        self.expires = datetime.now(timezone.utc) + timedelta(days=1)
        self.update = AvailableUpdate("0.1.33", 10, 20, self.head, self.expires, "sha256:" + self.digest)
        self.name = "LaunchpadDesktop-0.1.33-win-x64-setup.exe"
        self.manifest = dict(app_version=self.update.version, git_head=self.head, platform="windows-x64",
                             source_dirty_at_start=False, installer=dict(file=self.name, sha256=self.digest))

    def test_manifest_exact_identity(self):
        self.assertEqual(manifest_hash(self.manifest, self.update, self.name), self.digest)
        for key, value in (("app_version", "0.1.34"), ("git_head", "b"*40), ("source_dirty_at_start", True)):
            with self.assertRaises(ValueError):
                manifest_hash(dict(self.manifest, **{key: value}), self.update, self.name)

    def test_verify_executable_and_digest(self):
        with TemporaryDirectory() as d:
            p = Path(d) / self.name
            p.write_bytes(self.payload)
            verify_file(p, self.digest)
            with self.assertRaises(ValueError):
                verify_file(p, "0"*64)
            p.write_bytes(b"not exe")
            with self.assertRaises(ValueError):
                verify_file(p, hashlib.sha256(b"not exe").hexdigest())

    def test_archive_rejects_unexpected_path(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "manifest.zip"
            with ZipFile(p, "w") as z:
                z.writestr("../build-manifest.json", "{}")
            with self.assertRaises(ValueError):
                read_single_zip(p, "build-manifest.json", 100)

    def test_download_and_cleanup_on_corruption(self):
        for corrupt in (False, True):
            with TemporaryDirectory() as d:
                root = Path(d)
                source = root / "source.zip"
                with ZipFile(source, "w") as z:
                    z.writestr("build-manifest.json", json.dumps(self.manifest))
                manifest_bytes = source.read_bytes()
                ready_digest = "sha256:" + hashlib.sha256(manifest_bytes).hexdigest()
                workflow = dict(id=10, repository_id=REPOSITORY_ID, head_repository_id=REPOSITORY_ID,
                                head_branch="main", head_sha=self.head)
                def row(name, aid, digest):
                    return dict(name=name, id=aid, digest=digest, expired=False,
                                expires_at=self.expires.isoformat(), workflow_run=workflow)
                run = dict(id=10, workflow_id=WORKFLOW_ID, head_sha=self.head,
                           head_branch="main", status="completed", conclusion="success")
                listing = dict(artifacts=[row(self.name, 20, self.update.digest),
                                          row("windows-update-ready-0.1.33", 21, ready_digest)])
                def fetch(aid, token, path, limit, cancelled):
                    data = manifest_bytes if aid == 21 else (b"MZcorrupt" if corrupt else self.payload)
                    path.write_bytes(data)
                    return hashlib.sha256(data).hexdigest()
                with patch("launchpad_desktop.update_download._github_token", return_value="token"), \
                     patch("launchpad_desktop.update_download._github_get", side_effect=[(run, False), (listing, False)]), \
                     patch("launchpad_desktop.update_download.fetch_artifact", side_effect=fetch):
                    if corrupt:
                        with self.assertRaises(ValueError):
                            download_update("owner", "0.1.32", self.update, Event(), root / "updates")
                        self.assertEqual(list((root / "updates").iterdir()), [])
                    else:
                        result = download_update("owner", "0.1.32", self.update, Event(), root / "updates")
                        self.assertEqual(result.path.read_bytes(), self.payload)
                        self.assertEqual(result.sha256, self.digest)

    def test_release_notes_optional_and_bounded(self):
        self.assertEqual(release_notes({}), "")
        self.assertEqual(release_notes({"release_notes": "  Version notes  "}), "Version notes")
        self.assertEqual(release_notes({"release_notes": ["unexpected"]}), "")
        self.assertEqual(release_notes({"release_notes": "x" * 12001}), "")

    def test_notes_action_reads_only_verified_manifest(self):
        results = []
        manifest = dict(self.manifest, release_notes="Neue Version")
        with patch("launchpad_desktop.update_download.eligible_artifacts",
                   return_value=("token", self.name, 21, "sha256:" + "a"*64)), \
             patch("launchpad_desktop.update_download.read_verified_manifest",
                   return_value=(manifest, self.digest)) as read:
            notes_action("owner", "0.1.32", self.update, Event(), lambda *x: results.append(x))
            read.assert_called_once()
        self.assertEqual(results, [("update_notes", ("0.1.33", "Neue Version", ""))])
