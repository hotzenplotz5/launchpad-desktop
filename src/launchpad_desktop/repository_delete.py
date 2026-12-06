"""Explicit single-repository deletion with identity readback; never cascade client-side."""
from dataclasses import dataclass
from urllib.error import HTTPError

from .git_discovery import _check, _github_get, _repo_path, _verified_token
from .launchpad import RecipeChanged, WriteUnconfirmed, _api_link, _text
from .operations import _session

@dataclass(frozen=True)
class DeletePreview:
    provider: str
    account: str
    name: str
    target: str
    identity: str
    allowed: bool
    warning: str = ""

def _status(exc):
    return str(getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None)))

def _github_preview(account, target, token, cancelled):
    data, _ = _github_get(_repo_path(target), cancelled, token=token)
    if data.get("full_name", "").casefold() != target.casefold() or type(data.get("id")) is not int:
        raise RecipeChanged()
    return DeletePreview("github", account, data["full_name"], target, str(data["id"]),
                         (data.get("permissions") or {}).get("admin") is True,
                         "Quellcode, Branches, Issues und weitere GitHub-Daten können verloren gehen.")

def _launchpad_preview(account, target, repo):
    if (repo.self_link != target or repo.resource_type_link.rsplit("#", 1)[-1] != "git_repository"):
        raise RecipeChanged()
    # The devel representation exports the immutable numeric repository ID.
    identity = _text(repo.id)
    if not identity.isdecimal() or int(identity) <= 0:
        raise RecipeChanged()
    return DeletePreview("launchpad", account, repo.unique_name, target, identity,
                         repo.canBeDeleted() is True,
                         "Launchpad kann verbundene Importdaten und weitere Abhängigkeiten entfernen. Rezepte und PPAs werden nicht separat gelöscht.")

def preview_repository(account, target, cancelled, session_factory=None):
    provider, owner, link = target
    _check(cancelled)
    if provider == "github":
        return _github_preview(owner, link, _verified_token(owner, cancelled), cancelled)
    if provider != "launchpad":
        raise ValueError("Unknown provider")
    with _session(session_factory)(account) as lp:
        result = _launchpad_preview(account, link, lp.load(_api_link(link)))
    _check(cancelled)
    return result

def delete_repository(account, before, cancelled, session_factory=None):
    _check(cancelled)
    if not before.allowed:
        raise RecipeChanged()
    if before.provider == "github":
        token = _verified_token(before.account, cancelled)
        current = _github_preview(before.account, before.target, token, cancelled)
        if current != before:
            raise RecipeChanged()
        path = _repo_path(before.target)
        _check(cancelled)
        try:
            _github_get(path, cancelled, token=token, method="DELETE", accepted_statuses=(204,))
        except HTTPError as exc:
            if _status(exc) in ("400", "401", "403", "404", "409", "422", "429"):
                raise
            raise WriteUnconfirmed() from exc
        except Exception as exc:
            raise WriteUnconfirmed() from exc
        try:
            _github_get(path, cancelled, token=token)
        except HTTPError as exc:
            if exc.code == 404:
                return before
            raise WriteUnconfirmed() from exc
        except Exception as exc:
            raise WriteUnconfirmed() from exc
        raise WriteUnconfirmed()
    if before.provider != "launchpad" or before.account != account:
        raise RecipeChanged()
    factory = _session(session_factory)
    with factory(account) as lp:
        repo = lp.load(_api_link(before.target))
        if _launchpad_preview(account, before.target, repo) != before:
            raise RecipeChanged()
        _check(cancelled)
        try:
            repo.lp_delete()
        except Exception as exc:
            if _status(exc) in ("400", "401", "403", "404", "405", "409", "422", "429"):
                raise
            raise WriteUnconfirmed() from exc
    try:
        with factory(account) as lp:
            # Loading can be lazy; force a fresh server response.
            lp.load(_api_link(before.target)).lp_refresh()
    except Exception as exc:
        if _status(exc) == "404":
            return before
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed()
