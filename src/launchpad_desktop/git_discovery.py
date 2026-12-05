"""Account-scoped Launchpad discovery and read-only public GitHub REST access."""
import json
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from .launchpad import Cancelled, DetailPage, DetailRow, PAGE_SIZE, _page, _text, public_session


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def owned_projects(account, offset, cancelled):
    _check(cancelled)
    lp = public_session()
    projects = lp.people[account].getOwnedProjects()
    return _page(projects, offset, cancelled, lambda project: DetailRow((
        project.name, _text(project.title), _text(project.summary),
    ), project_name=project.name),
        f"{account} · Eigene Launchpad-Projekte",
        ("Projekt", "Titel", "Beschreibung"))


def personal_repositories(account, offset, cancelled):
    _check(cancelled)
    lp = public_session()
    repos = lp.git_repositories.getRepositories(target=lp.people[account])
    return _page(repos, offset, cancelled, lambda repo: DetailRow((
        _text(repo.unique_name), _text(repo.repository_type), _text(repo.default_branch),
        _text(repo.date_last_modified),
    ), repository_link=repo.self_link),
        f"{account} · Persönliche Launchpad-Repositories",
        ("Repository", "Typ", "Standardbranch", "Geändert"))


def _github_page(path, offset, cancelled, extra=None):
    """Fixed public GitHub origin; one API page, no credentials or fan-out."""
    _check(cancelled)
    if offset < 0 or offset % PAGE_SIZE:
        raise ValueError("Invalid page offset")
    params = dict(per_page=PAGE_SIZE, page=offset // PAGE_SIZE + 1)
    params.update(extra or {})
    request = Request("https://api.github.com" + path + "?" + urlencode(params),
                      headers={"Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28",
                               "User-Agent": "Launchpad-Desktop"})
    with urlopen(request, timeout=30) as response:
        values = json.load(response)
        next_page = any('rel="next"' in entry for entry in response.headers.get("Link", "").split(","))
    _check(cancelled)
    if not isinstance(values, list):
        raise ValueError("Expected GitHub collection")
    return values, next_page


def github_repositories(owner, offset, cancelled):
    values, has_next = _github_page("/users/" + quote(owner, safe="") + "/repos",
                                    offset, cancelled, {"type": "owner", "sort": "full_name",
                                                        "direction": "asc"})
    rows = []
    for value in values:
        _check(cancelled)
        if value["private"]:
            continue
        rows.append(DetailRow((
            value["full_name"], _text(value.get("description")),
            _text(value.get("default_branch")), "Fork" if value["fork"] else "Eigenständig",
            "Archiviert" if value["archived"] else "Aktiv", _text(value.get("pushed_at")),
        ), github_name=value["full_name"], github_clone_url=value["clone_url"]))
    return DetailPage(f"{owner} · Öffentliche GitHub-Repositories",
                      ("Repository", "Beschreibung", "Standardbranch", "Typ", "Status", "Letzter Push"),
                      tuple(rows), offset, has_next,
                      "Nur öffentliche Repositories dieses Eigentümers; private Repositories benötigen einen separaten GitHub-Zugang.")


def github_branches(full_name, offset, cancelled):
    owner, name = full_name.split("/")
    path = "/repos/" + quote(owner, safe="") + "/" + quote(name, safe="") + "/branches"
    values, has_next = _github_page(path, offset, cancelled)
    rows = []
    for value in values:
        _check(cancelled)
        rows.append(DetailRow((value["name"], value["commit"]["sha"],
                               "Ja" if value["protected"] else "Nein")))
    return DetailPage(f"{full_name} · GitHub-Branches",
                      ("Branch", "HEAD-Commit", "Geschützt"), tuple(rows), offset, has_next,
                      "GitHub-Branch-HEADs; kein Nachweis des von Launchpad gebauten Commits.")
