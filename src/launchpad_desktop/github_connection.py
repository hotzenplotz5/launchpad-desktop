"""Separate verified GitHub identity from the repository browsing filter."""
from dataclasses import dataclass
from urllib.error import HTTPError

from .git_discovery import _github_get, _github_token, GitHubLoginRequired
from .launchpad import Cancelled
from .application import error_summary

ACCOUNT_KEY = "github/connected_owner"


def account_candidates(configured, previous, launchpad):
    """Legacy migration only when no explicit account selection exists."""
    values = (configured,) if configured is not None else (previous, launchpad)
    return tuple(dict.fromkeys(value.strip().casefold() for value in values if value and value.strip()))


@dataclass(frozen=True)
class GitHubConnection:
    owner: str = ""
    state: str = "unknown"
    detail: str = ""


def probe_connection(candidates, cancelled):
    saved = []
    for owner in candidates:
        if cancelled.is_set():
            raise Cancelled()
        try:
            token = _github_token(owner)
        except GitHubLoginRequired:
            continue
        saved.append((owner, token))
    if not saved:
        return GitHubConnection(candidates[0] if len(candidates) == 1 else "", "missing")
    if len(saved) != 1:
        return GitHubConnection("", "ambiguous", "Mehrere gespeicherte Zugänge: GitHub-Konto auswählen.")
    owner, token = saved[0]
    try:
        identity, _ = _github_get("/user", cancelled, token=token)
        if identity.get("login", "").casefold() != owner:
            return GitHubConnection(owner, "invalid", "Gespeicherter Token gehört zu einem anderen Konto.")
    except HTTPError as exc:
        if exc.code == 401:
            return GitHubConnection(owner, "invalid", "Token ungültig oder abgelaufen (HTTP 401).")
        return GitHubConnection(owner, "unverified", "Zugang gespeichert; Prüfung: HTTP " + str(exc.code))
    except Cancelled:
        raise
    except Exception as exc:
        return GitHubConnection(owner, "unverified", "Zugang gespeichert; Prüfung: " + error_summary(exc))
    return GitHubConnection(owner, "connected")


def connection_action(candidates, cancelled, publish):
    try:
        state = probe_connection(candidates, cancelled)
    except Cancelled:
        return
    except Exception as exc:
        state = GitHubConnection("", "unknown", "Zugang konnte nicht geprüft werden: " + error_summary(exc))
    if not cancelled.is_set():
        publish("github_connection_status", state)
