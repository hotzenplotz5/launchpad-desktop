"""Download an exact private test installer and verify it before offering execution."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile, is_zipfile

from .git_discovery import _github_get, _github_token
from .launchpad import Cancelled
from .updates import ROOT, WORKFLOW_ID, artifact_identity, version_key
from .application import error_summary

MAX_SETUP = 512 * 1024 * 1024
MAX_MANIFEST = 8 * 1024 * 1024


@dataclass(frozen=True)
class DownloadedInstaller:
    version: str
    path: Path
    sha256: str


def release_notes(manifest):
    value = manifest.get("release_notes", "")
    return value.strip() if isinstance(value, str) and len(value) <= 12000 else ""


def check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


class HTTPSRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlsplit(newurl)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Invalid artifact redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_artifact(artifact_id, token, destination, limit, cancelled, *, https_context=None, repository_path=ROOT):
    check(cancelled)
    request = Request("https://api.github.com" + repository_path + f"/actions/artifacts/{artifact_id}/zip",
                      headers={"Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28",
                               "User-Agent": "Launchpad-Desktop"})
    if token:
        request.add_unredirected_header("Authorization", "Bearer " + token)
    total = 0
    digest = hashlib.sha256()
    handlers = [HTTPSRedirect()]
    if https_context is not None:
        if https_context.verify_mode != ssl.CERT_REQUIRED or not https_context.check_hostname:
            raise ValueError("Verified HTTPS context required")
        handlers.append(HTTPSHandler(context=https_context))
    with build_opener(*handlers).open(request, timeout=30) as response:
        if urlsplit(response.geturl()).scheme != "https":
            raise ValueError("Insecure download")
        with destination.open("xb") as stream:
            while True:
                check(cancelled)
                chunk = response.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if limit is not None and total > limit:
                    raise ValueError("Artifact exceeds size limit")
                digest.update(chunk)
                stream.write(chunk)
    check(cancelled)
    return digest.hexdigest()


def read_single_zip(path, name, limit):
    with ZipFile(path) as archive:
        members = archive.infolist()
        if len(members) != 1 or members[0].filename != name or members[0].file_size > limit:
            raise ValueError("Unexpected archive contents")
        return archive.read(members[0])


def manifest_hash(manifest, update, filename):
    installer = manifest.get("installer") or {}
    digest = installer.get("sha256")
    if (manifest.get("app_version") != update.version or manifest.get("git_head") != update.head
            or manifest.get("platform") != "windows-x64"
            or manifest.get("source_dirty_at_start") is not False
            or installer.get("file") != filename or not isinstance(digest, str)
            or not re.fullmatch(r"[a-f0-9]{64}", digest)):
        raise ValueError("Manifest does not describe the selected installer")
    return digest


def verify_file(path, expected):
    with path.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError("Not a Windows executable")
        stream.seek(0)
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Installer SHA-256 mismatch")


def eligible_artifacts(owner, installed, update, cancelled):
    check(cancelled)
    if version_key(update.version) <= version_key(installed):
        raise ValueError("Not a newer version")
    now = datetime.now(timezone.utc)
    if update.expires_at <= now:
        raise ValueError("Installer expired")
    token = _github_token(owner)
    run, _ = _github_get(ROOT + f"/actions/runs/{update.run_id}", cancelled, token=token)
    if (run.get("id") != update.run_id or run.get("workflow_id") != WORKFLOW_ID
            or run.get("head_sha") != update.head or run.get("head_branch") != "main"
            or run.get("status") != "completed" or run.get("conclusion") != "success"):
        raise ValueError("Build is no longer eligible")
    listing, _ = _github_get(ROOT + f"/actions/runs/{update.run_id}/artifacts",
                             cancelled, {"per_page": 100}, token)
    filename = f"LaunchpadDesktop-{update.version}-win-x64-setup.exe"
    valid = []
    for row in listing["artifacts"]:
        identity = artifact_identity(row, now)
        if identity and identity[:2] == (update.run_id, update.head):
            valid.append(row)
    setup = [row for row in valid if row["name"] == filename
             and row["id"] == update.artifact_id and row.get("digest") == update.digest]
    ready = [row for row in valid if row["name"] == "windows-update-ready-" + update.version]
    if len(setup) != 1 or len(ready) != 1:
        raise ValueError("Installer or ready manifest no longer available")
    ready_digest = ready[0].get("digest", "")
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", ready_digest):
        raise ValueError("Missing ready manifest digest")
    return token, filename, ready[0]["id"], ready_digest


def read_verified_manifest(token, filename, ready_id, ready_digest, update, work, cancelled):
    manifest_zip = work / "manifest.zip"
    actual = fetch_artifact(ready_id, token, manifest_zip, MAX_MANIFEST, cancelled)
    if "sha256:" + actual != ready_digest:
        raise ValueError("Manifest artifact SHA-256 mismatch")
    manifest = json.loads(read_single_zip(manifest_zip, "build-manifest.json", MAX_MANIFEST))
    expected = manifest_hash(manifest, update, filename)
    manifest_zip.unlink()
    return manifest, expected


def notes_action(owner, installed, update, cancelled, publish):
    try:
        token, filename, ready_id, ready_digest = eligible_artifacts(owner, installed, update, cancelled)
        with tempfile.TemporaryDirectory(prefix="lpd-notes-") as directory:
            manifest, _ = read_verified_manifest(token, filename, ready_id, ready_digest, update, Path(directory), cancelled)
        result = (update.version, release_notes(manifest), "")
    except Cancelled:
        return
    except Exception as exc:
        result = (update.version, "", "Änderungen konnten nicht geladen werden: " + error_summary(exc))
    if not cancelled.is_set():
        publish("update_notes", result)


def download_update(owner, installed, update, cancelled, directory):
    token, filename, ready_id, ready_digest = eligible_artifacts(owner, installed, update, cancelled)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="update-", dir=directory))
    try:
        _, expected = read_verified_manifest(token, filename, ready_id, ready_digest, update, work, cancelled)
        partial = work / "installer.download"
        actual = fetch_artifact(update.artifact_id, token, partial, MAX_SETUP, cancelled)
        destination = work / filename
        if is_zipfile(partial):
            # Some API clients return a ZIP even for a single-file upload.
            with ZipFile(partial) as archive:
                members = archive.infolist()
                if len(members) != 1 or members[0].filename != filename or members[0].file_size > MAX_SETUP:
                    raise ValueError("Unexpected installer archive")
                with archive.open(members[0]) as source, destination.open("xb") as target:
                    while True:
                        check(cancelled)
                        chunk = source.read(65536)
                        if not chunk:
                            break
                        target.write(chunk)
        else:
            partial.replace(destination)
        verify_file(destination, expected)
        check(cancelled)
        if os.name == "nt":
            # Preserve Windows internet-origin checks for programmatic downloads.
            with open(str(destination) + ":Zone.Identifier", "w", encoding="ascii") as zone:
                zone.write("[ZoneTransfer]\nZoneId=3\n")
        partial.unlink(missing_ok=True)
        return DownloadedInstaller(update.version, destination, expected)
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise


def download_action(owner, installed, update, cancelled, directory, publish):
    try:
        result = download_update(owner, installed, update, cancelled, directory)
    except Cancelled:
        return
    except Exception as exc:
        if not cancelled.is_set():
            publish("update_download", (None, "Update-Download fehlgeschlagen: " + error_summary(exc)))
        return
    if cancelled.is_set():
        shutil.rmtree(result.path.parent, ignore_errors=True)
        return
    publish("update_download", (result, ""))
