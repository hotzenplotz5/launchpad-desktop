"""Read-only discovery of eligible private Windows test installers."""
from dataclasses import dataclass
from datetime import datetime, timezone
import re
import sys
import time
from urllib.error import HTTPError

from .git_discovery import _github_get, _github_token, GitHubLoginRequired
from .launchpad import Cancelled

REPOSITORY = "hotzenplotz5/launchpad-desktop"
ROOT = "/repos/" + REPOSITORY
WORKFLOW_ID = 442742678
REPOSITORY_ID = 1484478987
CHECK_INTERVAL = 86400
VERSION = r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})"
SETUP = re.compile(r"LaunchpadDesktop-(" + VERSION + r")-win-x64-setup\.exe")
READY = re.compile(r"windows-update-ready-(" + VERSION + r")")


def version_key(value):
    if not isinstance(value, str) or not re.fullmatch(VERSION, value):
        raise ValueError("Invalid version")
    return tuple(map(int, value.split(".")))


def check_due(last, now):
    return not last or now < last or now - last >= CHECK_INTERVAL


def expiry(value):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result if result.tzinfo is not None else None
    except (ValueError, AttributeError, TypeError):
        return None


@dataclass(frozen=True)
class AvailableUpdate:
    version: str
    run_id: int
    artifact_id: int
    head: str
    expires_at: datetime
    digest: str

    @property
    def download_url(self):
        return f"https://github.com/{REPOSITORY}/actions/runs/{self.run_id}/artifacts/{self.artifact_id}"

    @property
    def run_url(self):
        return f"https://github.com/{REPOSITORY}/actions/runs/{self.run_id}"


def artifact_identity(row, now):
    if not isinstance(row, dict) or row.get("expired") is not False:
        return None
    expires = expiry(row.get("expires_at"))
    run = row.get("workflow_run") or {}
    if not isinstance(run, dict):
        return None
    aid, rid, head = row.get("id"), run.get("id"), run.get("head_sha")
    if (expires is None or expires <= now or type(aid) is not int or aid <= 0
            or type(rid) is not int or rid <= 0
            or run.get("repository_id") != REPOSITORY_ID
            or run.get("head_repository_id") != REPOSITORY_ID
            or run.get("head_branch") != "main"
            or not isinstance(head, str) or not re.fullmatch(r"[a-f0-9]{40}", head)
            or not isinstance(row.get("name"), str)):
        return None
    return rid, head, expires


def candidates(rows, installed, now):
    current = version_key(installed)
    ready = set()
    setups = []
    for row in rows:
        identity = artifact_identity(row, now)
        if identity is None:
            continue
        rid, head, expires = identity
        name = row["name"]
        match = READY.fullmatch(name)
        if match:
            ready.add((rid, head, match[1]))
        match = SETUP.fullmatch(name)
        if match and version_key(match[1]) > current:
            digest = row.get("digest")
            if not isinstance(digest, str) or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
                continue
            if type(row.get("size_in_bytes")) is not int or row["size_in_bytes"] <= 0:
                continue
            setups.append(AvailableUpdate(match[1], rid, row["id"], head, expires, digest))
    return sorted((s for s in setups if (s.run_id, s.head, s.version) in ready),
                  key=lambda s: (version_key(s.version), s.run_id, s.artifact_id), reverse=True)


def discover_update(owner, installed, cancelled, now=None):
    token = _github_token(owner)
    now = now or datetime.now(timezone.utc)
    result, _ = _github_get(ROOT + "/actions/artifacts", cancelled, {"per_page": 100}, token)
    rows = result.get("artifacts")
    if not isinstance(rows, list):
        raise ValueError("Invalid artifact list")
    options = candidates(rows, installed, now)
    # Bound verification of candidates even if old/incomplete runs are present.
    for candidate in options[:3]:
        run, _ = _github_get(ROOT + f"/actions/runs/{candidate.run_id}", cancelled, token=token)
        if (run.get("id") == candidate.run_id and run.get("workflow_id") == WORKFLOW_ID
                and run.get("head_sha") == candidate.head and run.get("head_branch") == "main"
                and run.get("status") == "completed" and run.get("conclusion") == "success"):
            return candidate
    return None


def check_update_action(owner, installed, cancelled, publish):
    try:
        update = discover_update(owner, installed, cancelled)
        result = (update, "")
    except Cancelled:
        return
    except GitHubLoginRequired:
        result = (None, f"Kein gespeicherter Token für GitHub-Konto {owner}. Zugang oben prüfen.")
    except HTTPError as exc:
        if exc.code == 401:
            result = (None, f"Update-Zugang {owner}: Token ungültig/abgelaufen (HTTP 401).")
        elif exc.code in (403, 404):
            result = (None, f"Update-Zugang {owner}: HTTP {exc.code}. Zugriff auf {REPOSITORY} und Actions: Read prüfen.")
        else:
            result = (None, f"Updateprüfung fehlgeschlagen: HTTP {exc.code}.")
    except Exception as exc:
        result = (None, "Updateprüfung nicht möglich: " + type(exc).__name__)
    if not cancelled.is_set():
        publish("update_check", result)
