"""Account-scoped Launchpad discovery and GitHub REST access."""
from dataclasses import dataclass
import json
import re
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from .launchpad import Cancelled, DetailPage, DetailRow, PAGE_SIZE, RecipeChanged, WriteUnconfirmed, _page, _text, public_session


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


def launchpad_teams(account, offset, cancelled, authenticated=False):
    """Visible direct/indirect memberships; authenticated data stays in memory."""
    _check(cancelled)
    def read(lp):
        return _page(lp.people[account].super_teams, offset, cancelled,
                     lambda team: DetailRow((team.name, _text(team.display_name)), project_name=team.name),
                     "Launchpad · Teams", ("Team", "Name"))
    if authenticated:
        from .auth import authenticated_session
        with authenticated_session(account) as lp:
            return read(lp)
    return read(public_session())


def github_organizations(account, offset, cancelled):
    """Only organizations returned for the authenticated identity/token."""
    note = ""
    try:
        values, has_next = _github_page("/user/orgs", offset, cancelled, token=_github_token(account))
    except HTTPError as exc:
        if exc.code != 403:
            raise
        values, has_next = [], False
    # Fine-grained tokens can return HTTP 200 with an empty list. Public
    # memberships are an independent fallback, not proof of no other memberships.
    if not values:
        values, has_next = _github_page("/users/" + quote(account, safe="") + "/orgs", offset, cancelled)
        note = "Nur öffentliche Mitgliedschaften sichtbar; Tokenberechtigungen können weitere verbergen."
    rows = []
    for value in values:
        _check(cancelled)
        if value.get("login"):
            rows.append(DetailRow((value["login"], _text(value.get("description"))), project_name=value["login"]))
    return DetailPage("GitHub · Organisationen", ("Organisation", "Beschreibung"), tuple(rows), offset, has_next, note)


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


GITHUB_SERVICE = "Launchpad Desktop / GitHub / metadata-read"


class GitHubLoginRequired(Exception):
    pass


class GitHubAccountMismatch(Exception):
    pass


def _github_get(path, cancelled, params=None, token=None, *, method="GET", body=None, accepted_statuses=None):
    """Fixed GitHub API origin. Bearer header is never copied to redirects."""
    _check(cancelled)
    url = "https://api.github.com" + path
    if params:
        url += "?" + urlencode(params)
    request = Request(url, method=method, data=json.dumps(body).encode("utf-8") if body is not None else None, headers={"Accept": "application/vnd.github+json",
                                   "X-GitHub-Api-Version": "2022-11-28",
                                   "User-Agent": "Launchpad-Desktop"})
    if body is not None:
        request.add_header("Content-Type", "application/json")
    if token:
        request.add_unredirected_header("Authorization", "Bearer " + token)
    with urlopen(request, timeout=30) as response:
        if accepted_statuses is not None:
            # Commands may return an empty body; never treat a redirected GET as acceptance.
            if response.geturl() != url or response.status not in accepted_statuses:
                raise WriteUnconfirmed()
            values = response.status
        else:
            values = json.load(response)
        next_page = any('rel="next"' in entry for entry in response.headers.get("Link", "").split(","))
    _check(cancelled)
    return values, next_page


def _github_store(store):
    if store is not None:
        return store
    from .auth import credential_store
    return credential_store()


def connect_github(owner, token, cancelled, store=None):
    owner = owner.casefold()
    if not owner or not token.strip():
        raise ValueError("GitHub account and token are required")
    identity, _ = _github_get("/user", cancelled, token=token)
    if identity["login"].casefold() != owner:
        raise GitHubAccountMismatch()
    _check(cancelled)
    _github_store(store).set_password(GITHUB_SERVICE, owner, token)
    return owner


def forget_github(owner, cancelled, store=None):
    _check(cancelled)
    store = _github_store(store)
    owner = owner.casefold()
    if store.get_password(GITHUB_SERVICE, owner) is not None:
        store.delete_password(GITHUB_SERVICE, owner)
    return owner


def _github_token(owner, store=None):
    token = _github_store(store).get_password(GITHUB_SERVICE, owner.casefold())
    if not token:
        raise GitHubLoginRequired()
    return token


def _github_page(path, offset, cancelled, extra=None, token=None):
    """One bounded API page, no fan-out."""
    _check(cancelled)
    if offset < 0 or offset % PAGE_SIZE:
        raise ValueError("Invalid page offset")
    params = dict(per_page=PAGE_SIZE, page=offset // PAGE_SIZE + 1)
    params.update(extra or {})
    values, next_page = _github_get(path, cancelled, params, token)
    if not isinstance(values, list):
        raise ValueError("Expected GitHub collection")
    return values, next_page


def github_repositories(owner, offset, cancelled, authenticated=False, include_shared=False, organization_actor=None, exact_name="", recent=False):
    if exact_name:
        name = exact_name.strip()
        if "/" in name:
            parts = name.split("/")
            if len(parts) != 2 or parts[0].casefold() != owner.casefold():
                raise ValueError("Repository must belong to the selected personal owner")
            name = parts[1]
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", name) or name in (".", ".."):
            raise ValueError("Enter the exact GitHub repository name")
        path = "/repos/" + quote(owner, safe="") + "/" + quote(name, safe="")
        try:
            value, _ = _github_get(path, cancelled, token=_github_token(owner) if authenticated else None)
        except HTTPError as exc:
            if not authenticated or exc.code != 404:
                raise
            value, _ = _github_get(path, cancelled)
            if value.get("private"):
                raise ValueError("Public lookup returned a private repository")
        if value.get("full_name", "").casefold() != (owner + "/" + name).casefold():
            raise ValueError("GitHub repository identity changed")
        values, has_next = [value], False
    elif organization_actor:
        values, has_next = _github_page("/orgs/" + quote(owner, safe="") + "/repos", offset, cancelled,
                                       {"type": "all", "sort": "full_name", "direction": "asc"},
                                       _github_token(organization_actor))
    elif authenticated:
        token = _github_token(owner)
        values, has_next = _github_page("/user/repos", offset, cancelled,
                                       {"affiliation": "owner,collaborator,organization_member" if include_shared else "owner", "visibility": "all",
                                        "sort": "pushed" if recent else "full_name", "direction": "desc" if recent else "asc"}, token)
    else:
        values, has_next = _github_page("/users/" + quote(owner, safe="") + "/repos",
                                        offset, cancelled, {"type": "owner", "sort": "pushed" if recent else "full_name",
                                                            "direction": "desc" if recent else "asc"})
    rows = []
    for value in values:
        _check(cancelled)
        if value["private"] and not (authenticated or organization_actor):
            continue
        if not (authenticated and include_shared) and value["full_name"].split("/", 1)[0].casefold() != owner.casefold():
            continue
        rows.append(DetailRow((
            value["full_name"], _text(value.get("description")),
            _text(value.get("default_branch")), "Fork" if value["fork"] else "Eigenständig",
            "Privat" if value["private"] else "Öffentlich",
            "Archiviert" if value["archived"] else "Aktiv", _text(value.get("pushed_at")),
        ), github_name=value["full_name"], github_clone_url="" if value["private"] else value["clone_url"]))
    scope = "Organisation" if organization_actor else (("Freigegebene eigene und gemeinsame" if include_shared else "Freigegebene eigene") if authenticated else "Öffentliche")
    note = ("Exakter Repository-Abruf; keine privaten Daten im Cache." if exact_name else
            "Nur für den gespeicherten Token freigegebene Repositories; keine privaten Daten im Cache."
            if authenticated else "Nur öffentliche Repositories dieses Eigentümers.")
    return DetailPage(f"{owner} · {scope} GitHub-Repositories",
                      ("Repository", "Beschreibung", "Standardbranch", "Typ", "Sichtbarkeit", "Status", "Letzter Push"),
                      tuple(rows), offset, has_next, note)


def repository_inventory(owner, cancelled, authenticated=False, max_pages=20):
    """Explicit picker metadata only; no package comparisons or mutations."""
    from dataclasses import replace
    first = None
    rows = {}
    for offset in range(0, max_pages * PAGE_SIZE, PAGE_SIZE):
        _check(cancelled)
        page = github_repositories(owner, offset, cancelled, authenticated=authenticated)
        if first is None:
            first = page
        if page.offset != offset:
            raise ValueError("Unexpected repository inventory page offset")
        for row in page.rows:
            if row.github_name:
                rows[row.github_name.casefold()] = row
        if not page.has_next:
            break
    _check(cancelled)
    if first is None:
        raise ValueError("No repository inventory requested")
    return replace(first, rows=tuple(rows.values()), has_next=page.has_next)


def project_repositories(owner, references, offset, cancelled, authenticated=False, name=""):
    """Read the selected explicit project members, not a filtered account page."""
    from .application import error_summary
    refs = tuple(dict.fromkeys(ref.casefold() for ref in references))
    rows, errors = [], []
    headers = ("Repository", "Beschreibung", "Standardbranch", "Typ", "Sichtbarkeit", "Status", "Letzter Push")
    for ref in refs[offset:offset + PAGE_SIZE]:
        _check(cancelled)
        try:
            member_owner, member_name = ref.split("/", 1)
            page = github_repositories(member_owner, 0, cancelled,
                                       authenticated=authenticated and member_owner == owner.casefold(),
                                       exact_name=member_name)
            rows.extend(page.rows)
            if not page.rows:
                errors.append(ref + ": kein lesbares Repository")
        except Cancelled:
            raise
        except Exception as exc:
            errors.append(ref + ": " + error_summary(exc))
    return DetailPage((name or "Projekt") + " · GitHub", headers, tuple(rows), offset,
                      offset + PAGE_SIZE < len(refs),
                      "Ausgewählte Projekt-Repositories" + ("\n" + "\n".join(errors) if errors else ""))


BRANCH_DATE_HEADER = "Letzter Commit (UTC)"
BRANCH_SORT_NOTE = "Datum des HEAD-Commits; Sortierung der geladenen Seite."
BRANCH_DATE_LOGIN = "Commit-Daten benötigen einen angemeldeten GitHub-Zugang."
BRANCH_DATE_MISSING = "Nicht alle Commit-Daten verfügbar; unbekannte Daten stehen am Ende."


def sort_branch_rows(rows, order="newest", date_index=-1, cells=lambda row: row):
    """Stable local order. Missing dates always follow known dates."""
    rows = sorted(rows, key=lambda row: (cells(row)[0].casefold(), cells(row)[0]))
    if order == "name":
        return tuple(rows)
    known = [row for row in rows if cells(row)[date_index]]
    missing = [row for row in rows if not cells(row)[date_index]]
    return tuple(sorted(known, key=lambda row: cells(row)[date_index], reverse=order == "newest") + missing)


def _branch_commit_dates(full_name, values, token, cancelled):
    """One read-only GraphQL request for the exact, deduplicated REST HEAD SHAs."""
    from datetime import datetime, timezone
    shas = tuple(dict.fromkeys(value["commit"]["sha"] for value in values
                               if re.fullmatch(r"[a-f0-9]{40}", value["commit"]["sha"])))
    if not token or not shas:
        return {}
    owner, name = full_name.split("/")
    fields = " ".join(f'c{i}: object(oid: "{sha}") {{ ... on Commit {{ oid committedDate }} }}'
                      for i, sha in enumerate(shas))
    body = {"query": "query($owner:String!,$name:String!){ repository(owner:$owner,name:$name){ nameWithOwner "
                     + fields + " } }", "variables": {"owner": owner, "name": name}}
    try:
        response, _ = _github_get("/graphql", cancelled, token=token, method="POST", body=body)
    except Cancelled:
        raise
    except (OSError, ValueError):
        _check(cancelled)
        return {}
    payload = response.get("data") if isinstance(response, dict) else None
    repository = payload.get("repository") if isinstance(payload, dict) else None
    if not isinstance(repository, dict) or str(repository.get("nameWithOwner", "")).casefold() != full_name.casefold():
        return {}
    dates = {}
    for i, sha in enumerate(shas):
        _check(cancelled)
        commit = repository.get(f"c{i}")
        if not isinstance(commit, dict) or commit.get("oid") != sha:
            continue
        try:
            date = datetime.fromisoformat(commit["committedDate"].replace("Z", "+00:00"))
            if date.tzinfo is not None:
                dates[sha] = date.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    return dates


def _branch_page(full_name, offset, cancelled, token):
    values, more = _github_page(_repo_path(full_name) + "/branches", offset, cancelled, token=token)
    dates = _branch_commit_dates(full_name, values, token, cancelled)
    rows = []
    for value in values:
        _check(cancelled)
        sha = value["commit"]["sha"]
        rows.append((value["name"], sha, "Ja" if value.get("protected") else "Nein", dates.get(sha, "")))
    note = BRANCH_SORT_NOTE
    if rows and not token:
        note += "\n" + BRANCH_DATE_LOGIN
    elif any(not row[-1] for row in rows):
        note += "\n" + BRANCH_DATE_MISSING
    return sort_branch_rows(rows), more, note


def github_branches(full_name, offset, cancelled, account=None):
    rows, has_next, note = _branch_page(full_name, offset, cancelled, _github_token(account) if account else None)
    return DetailPage(f"{full_name} · GitHub-Branches",
                      ("Branch", "HEAD-Commit", "Geschützt", BRANCH_DATE_HEADER),
                      tuple(DetailRow(row) for row in rows), offset, has_next,
                      "GitHub-Branch-HEADs; kein Nachweis des von Launchpad gebauten Commits.\n" + note)


class GitHubRepositoryExists(Exception):
    pass


def _repo_path(full_name):
    owner, name = full_name.split("/")
    return "/repos/" + quote(owner, safe="") + "/" + quote(name, safe="")


def _verified_token(owner, cancelled):
    token = _github_token(owner)
    identity, _ = _github_get("/user", cancelled, token=token)
    if identity["login"].casefold() != owner.casefold():
        raise GitHubAccountMismatch()
    return token


def _write(path, cancelled, token, method, body):
    # No automatic repeat after an uncertain network response.
    try:
        result, _ = _github_get(path, cancelled, token=token, method=method, body=body)
    except HTTPError as exc:
        if exc.code in (400, 401, 403, 404, 409, 422, 429):
            raise
        raise WriteUnconfirmed() from exc
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    return result


def commit_packaging_repair(actor, repair, cancelled):
    """Commit only the reviewed control file using GitHub's atomic HEAD check."""
    from base64 import b64encode
    from .package_refresh import PackagingRepair, _control_at
    if not isinstance(repair, PackagingRepair) or not re.fullmatch(r"[a-f0-9]{40}", repair.head):
        raise ValueError("Invalid reviewed repair")
    if repair.draft is not None:
        draft = repair.draft
        if (draft.repository, draft.branch, draft.head, draft.repo_id, draft.diff) != (
                repair.repository, repair.branch, repair.head, repair.repo_id, repair.diff):
            raise ValueError("Repair and reviewed draft differ")
        sha = commit_packaging_draft(actor, draft, cancelled)
        return "https://github.com/" + repair.repository + "/commit/" + sha
    token = _verified_token(actor, cancelled)
    path = _repo_path(repair.repository)
    def get(path, cancelled, params=None):
        return _github_get(path, cancelled, params, token)
    def head():
        branch, _ = get(path + "/branches/" + quote(repair.branch, safe=""), cancelled)
        if branch.get("name") != repair.branch:
            raise RecipeChanged()
        sha = (branch.get("commit") or {}).get("sha", "")
        if not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise RecipeChanged()
        return sha
    metadata, _ = get(path, cancelled)
    if (metadata.get("node_id") != repair.repo_id
            or metadata.get("full_name", "").casefold() != repair.repository.casefold()
            or metadata.get("archived") is not False):
        raise RecipeChanged()
    if head() != repair.head or _control_at(repair.repository, repair.head, cancelled, get) != repair.before:
        raise RecipeChanged()
    if repair.after == repair.before or not repair.diff:
        raise ValueError("Empty repair")
    mutation = """mutation($input: CreateCommitOnBranchInput!) {
        createCommitOnBranch(input: $input) { commit { oid } ref { name repository { id } } }
    }"""
    body = {"query": mutation, "variables": {"input": {
        "branch": {"repositoryNameWithOwner": repair.repository, "branchName": repair.branch},
        "expectedHeadOid": repair.head,
        "message": {"headline": "Add reviewed Debian build dependencies"},
        "fileChanges": {"additions": [{"path": "debian/control",
                                      "contents": b64encode(repair.after.encode("utf-8")).decode("ascii")}]}}}}
    _check(cancelled)
    try:
        result = _write("/graphql", cancelled, token, "POST", body)
        response = (result.get("data") or {}).get("createCommitOnBranch") or {}
        sha = (response.get("commit") or {}).get("oid", "")
        ref = response.get("ref") or {}
        if (result.get("errors") or not re.fullmatch(r"[a-f0-9]{40}", sha)
                or ref.get("name") != repair.branch
                or (ref.get("repository") or {}).get("id") != repair.repo_id):
            raise WriteUnconfirmed()
        # Verify the exact commit contents, and that the branch still points to it.
        if head() != sha or _control_at(repair.repository, sha, cancelled, get) != repair.after:
            raise WriteUnconfirmed()
    except Exception as exc:
        # Never resend, including GraphQL HTTP-200 errors or lost responses.
        # Read current branch state if possible before returning uncertainty.
        try:
            head()
        except Exception:
            pass
        raise WriteUnconfirmed() from exc
    return "https://github.com/" + repair.repository + "/commit/" + sha


def commit_packaging_draft(actor, draft, cancelled):
    """Create one multi-file Git commit, preserving executable Debian rules.

    Git Data API supports modes. Use a fresh HEAD check and a non-forced
    ref update; never retry the mutation after an uncertain result.
    """
    from base64 import b64encode
    from .packaging_draft import (PackagingDraft, PinnedTree, _sha, _path_ok, _blob_hash,
                                  packaging_payload_valid, packaging_text)
    if not isinstance(draft, PackagingDraft) or not draft.files:
        raise ValueError("Invalid reviewed draft")
    token = _verified_token(actor, cancelled)
    path = _repo_path(draft.repository)
    def get(endpoint, cancelled, params=None):
        return _github_get(endpoint, cancelled, params, token)
    def head():
        branch, _ = get(path + "/branches/" + quote(draft.branch, safe=""), cancelled)
        if branch.get("name") != draft.branch:
            raise RecipeChanged()
        return _sha((branch.get("commit") or {}).get("sha"))
    metadata, _ = get(path, cancelled)
    if (metadata.get("node_id") != draft.repo_id or metadata.get("archived") is not False
            or metadata.get("private") is not False
            or metadata.get("full_name", "").casefold() != draft.repository.casefold()
            or head() != draft.head):
        raise RecipeChanged()
    pinned = PinnedTree(path, draft.head, cancelled, get, draft.repair_paths)
    if pinned.root != draft.tree:
        raise RecipeChanged()
    allow_packaging_entries = not draft.repair_paths and bool(draft.setup or draft.sync_target)
    def read_entry(reader, name):
        return (reader.read(name, allow_packaging_entries=True)
                if allow_packaging_entries else reader.read(name))
    for item in draft.files:
        if (not _path_ok(item.path, draft.repair_paths)
                or (draft.repair_paths and item.path not in draft.repair_paths)
                or (not packaging_payload_valid(item.path, item.after, item.mode)
                    if allow_packaging_entries else not packaging_text(item.after, item.mode))):
            raise ValueError("Invalid reviewed file")
        before, _ = read_entry(pinned, item.path)
        if before != item.before:
            raise RecipeChanged()
    entries = []
    for item in draft.files:
        entry = {"path": item.path, "mode": item.mode, "type": "blob"}
        if packaging_text(item.after, item.mode):
            entry["content"] = item.after
        else:
            raw = item.after if isinstance(item.after, bytes) else item.after.encode("utf-8")
            blob = _write(path + "/git/blobs", cancelled, token, "POST",
                          {"content": b64encode(raw).decode("ascii"), "encoding": "base64"})
            if blob.get("sha") != _blob_hash(raw):
                raise WriteUnconfirmed()
            entry["sha"] = blob["sha"]
        entries.append(entry)
    tree = _write(path + "/git/trees", cancelled, token, "POST",
                  {"base_tree": draft.tree, "tree": entries})
    tree_sha = _sha(tree.get("sha"))
    commit = _write(path + "/git/commits", cancelled, token, "POST",
                    {"message": "Repair reviewed package build" if draft.repair_paths else "Add reviewed Debian packaging",
                     "tree": tree_sha, "parents": [draft.head]})
    sha = _sha(commit.get("sha"))
    if ((commit.get("tree") or {}).get("sha") != tree_sha
            or [item.get("sha") for item in commit.get("parents", [])] != [draft.head]):
        raise WriteUnconfirmed()
    check = PinnedTree(path, sha, cancelled, get, draft.repair_paths)
    if check.root != tree_sha or any(read_entry(check, item.path) != (item.after, item.mode) for item in draft.files):
        raise WriteUnconfirmed()
    if head() != draft.head:
        raise RecipeChanged()
    try:
        response = _write(path + "/git/refs/heads/" + quote(draft.branch, safe="/"),
                          cancelled, token, "PATCH", {"sha": sha, "force": False})
        if (response.get("ref") != "refs/heads/" + draft.branch
                or (response.get("object") or {}).get("sha") != sha or head() != sha):
            raise WriteUnconfirmed()
    except Exception as exc:
        try:
            if head() == sha:
                return sha
        except Exception:
            pass
        raise WriteUnconfirmed() from exc
    return sha


def update_github_description(owner, full_name, previous, description, cancelled):
    # owner denotes the authenticated actor, not necessarily the repository owner.
    token = _verified_token(owner, cancelled)
    path = _repo_path(full_name)
    current, _ = _github_get(path, cancelled, token=token)
    if current["full_name"].casefold() != full_name.casefold():
        raise RecipeChanged()
    actual = _text(current.get("description"))
    if actual == description:
        return full_name, description
    if actual != previous:
        raise RecipeChanged()
    result = _write(path, cancelled, token, "PATCH", {"description": description})
    if (result.get("id") != current["id"] or
            result.get("full_name", "").casefold() != full_name.casefold() or
            _text(result.get("description")) != description):
        raise WriteUnconfirmed()
    return full_name, description


def create_github_repository(owner, name, description, private, auto_init, cancelled):
    token = _verified_token(owner, cancelled)
    full_name = owner + "/" + name
    path = _repo_path(full_name)
    try:
        _github_get(path, cancelled, token=token)
    except HTTPError as exc:
        if exc.code != 404:
            raise
    else:
        raise GitHubRepositoryExists()
    result = _write("/user/repos", cancelled, token, "POST",
                    {"name": name, "description": description,
                     "private": private, "auto_init": auto_init})
    if (not result.get("id") or result.get("full_name", "").casefold() != full_name.casefold()
            or result.get("private") is not private
            or _text(result.get("description")) != description):
        raise WriteUnconfirmed()
    return result["full_name"], private


def change_github_archived(actor, full_name, previous, desired, cancelled):
    """Change only archived, checking the observed state and response identity."""
    if type(previous) is not bool or type(desired) is not bool or previous == desired:
        raise ValueError("Invalid archive transition")
    token = _verified_token(actor, cancelled)
    path = _repo_path(full_name)
    current, _ = _github_get(path, cancelled, token=token)
    identity = current.get("id")
    if (type(identity) is not int or identity <= 0
            or current.get("full_name", "").casefold() != full_name.casefold()
            or current.get("archived") is not previous):
        raise RecipeChanged()
    _check(cancelled)
    result = _write(path, cancelled, token, "PATCH", {"archived": desired})
    if (result.get("id") != identity
            or result.get("full_name", "").casefold() != full_name.casefold()
            or result.get("archived") is not desired):
        raise WriteUnconfirmed()
    return full_name, desired


@dataclass(frozen=True)
class GitHubSourcePage:
    repository: str
    head: str
    kind: str
    path: str
    rows: tuple = ()
    text: str = ""
    offset: int = 0
    has_next: bool = False


@dataclass(frozen=True)
class ForkPullWatch:
    repository: str
    fork: bool
    rows: tuple = ()
    partial: bool = False
    changes: tuple = ()
    checked_at: str = ""
    unread: tuple = ()

    @property
    def open_count(self):
        return sum(row[3] == "open" for row in self.rows)

    @property
    def label(self):
        if not self.fork:
            return ""
        prefix = "PR " + str(self.open_count) + ("+" if self.partial else "") + " offen"
        if any(row[4] == "CHANGES_REQUESTED" for row in self.rows if row[3] == "open"):
            prefix += " · Änderungen angefordert"
        elif any(row[4] for row in self.rows if row[3] == "open"):
            prefix += " · Upstream-Reaktion"
        if self.unread:
            prefix += " · " + str(len(self.unread)) + " ungelesen"
        elif self.changes:
            prefix += " · PR-Aktivität"
        return prefix


def fork_pull_watch(repository, actor, cancelled, cache=None):
    """Bounded fork-specific PR observation, using existing GitHub REST owner."""
    from datetime import datetime, timezone
    from hashlib import sha256
    token = _github_token(actor) if actor else None
    base = _repo_path(repository)
    meta, _ = _github_get(base, cancelled, token=token)
    identity = meta.get("id")
    if meta.get("full_name", "").casefold() != repository.casefold() or type(identity) is not int:
        raise RecipeChanged("Repository-Identität geändert.")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if meta.get("fork") is not True:
        return ForkPullWatch(repository, False, checked_at=now)
    destinations = {repository.casefold(): (repository, identity, "incoming")}
    for relation in ("parent", "source"):
        target = meta.get(relation) or {}
        name, identifier = target.get("full_name"), target.get("id")
        if (isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", name)
                and type(identifier) is int and identifier != identity):
            destinations[name.casefold()] = (name, identifier, "outgoing")
    previous = cache.fork_pull_evidence(actor, repository) if cache is not None and actor else {}
    scan = cache.fork_pull_scan(actor, repository) if cache is not None and actor else {}
    next_scan = {}
    rows, evidence = [], {}
    partial = len(destinations) == 1
    reaction_budget = 6
    detail_budget = 4
    for target, target_id, direction in destinations.values():
        endpoint = _repo_path(target)
        params = {"state": "all", "sort": "updated", "direction": "desc", "per_page": 50, "page": 1}
        # GitHub's head filter accepts owner:branch, not owner alone.
        # Inspect a bounded recent page, verifying exact repository IDs.
        values, more = _github_get(endpoint + "/pulls", cancelled, params, token)
        if not isinstance(values, list):
            raise ValueError("Invalid pull request collection")
        partial |= bool(more)
        if cache is not None and actor:
            # Traverse a second, creation-ordered collection incrementally.
            # Unlike updated order, a new comment cannot move an older PR
            # between the already scanned pages. Restart after reaching the end.
            old_scan = scan.get(target.casefold(), {})
            cursor = old_scan.get("next", 1) if old_scan.get("id") == target_id else 1
            cursor = max(1, int(cursor))
            older, older_more = _github_get(endpoint + "/pulls", cancelled,
                {"state": "all", "sort": "created", "direction": "asc", "per_page": 50, "page": cursor}, token)
            if not isinstance(older, list):
                raise ValueError("Invalid pull request discovery collection")
            unique = {v.get("number"): v for v in older}
            unique.update({v.get("number"): v for v in values})
            values = list(unique.values())
            next_scan[target.casefold()] = {"id": target_id, "next": cursor + 1 if older_more else 1,
                                             "complete": not older_more or bool(old_scan.get("complete"))}
            partial |= bool(older_more)
        visible_numbers = {v.get("number") for v in values}
        prefix = target.casefold() + "#"
        # Revisit known open PRs even if an active upstream has pushed them
        # beyond the recent page. Oldest attempted first, bounded per pass.
        missing = sorted(((key, old) for key, old in previous.items()
                          if key.startswith(prefix) and old.get("state") == "open"
                          and key[len(prefix):].isdigit() and int(key[len(prefix):]) not in visible_numbers),
                         key=lambda item: item[1].get("checked_at", ""))
        if len(missing) > detail_budget:
            partial = True
        for key, old in missing[:detail_budget]:
            _check(cancelled)
            number = key[len(prefix):]
            value, _ = _github_get(endpoint + "/pulls/" + number, cancelled, token=token)
            if value.get("number") != int(number):
                raise RecipeChanged("Pull request identity changed")
            values.append(value)
            detail_budget -= 1
        # Rotate reaction reads across the open PRs, rather than starving
        # older entries on a busy upstream.
        values.sort(key=lambda value: previous.get(prefix + str(value.get("number")), {}).get("reaction_checked", ""))
        for value in values:
            _check(cancelled)
            source = (value.get("head") or {}).get("repo") or {}
            destination = (value.get("base") or {}).get("repo") or {}
            if destination.get("id") != target_id or destination.get("full_name", "").casefold() != target.casefold():
                continue
            if direction == "outgoing" and source.get("id") != identity:
                continue
            number = value.get("number")
            if type(number) is not int or number < 1:
                continue
            state = "merged" if value.get("merged_at") else str(value.get("state") or "unknown")
            author = str((value.get("user") or {}).get("login") or "").casefold()
            excluded = {author, repository.split("/")[0].casefold(), (actor or "").casefold()}
            key = target.casefold() + "#" + str(number)
            old = previous.get(key, {})
            reactions, verdict = None, old.get("verdict", "")
            reaction_checked = ""
            reaction_pages = dict(old.get("reaction_pages", {}))
            review_votes = dict(old.get("review_votes", {}))
            if direction == "outgoing" and (state == "open" or old.get("state") == "open"):
                if reaction_budget > 0:
                    reaction_budget -= 1
                    reaction_checked = now
                    observed = []
                    completed_review = None
                    for category, suffix in (("review", "/pulls/" + str(number) + "/reviews"),
                                             ("comment", "/issues/" + str(number) + "/comments"),
                                             ("inline", "/pulls/" + str(number) + "/comments")):
                        # Keep the existing request budget: one page per category
                        # and pass. Continue a persisted scan before restarting.
                        cursor = max(1, int(reaction_pages.get(category, 1))) if cache is not None and actor else 1
                        if category == "review" and cursor == 1:
                            review_votes = {}
                        events, extra = _github_get(endpoint + suffix, cancelled,
                                                     {"per_page": 100, "page": cursor}, token)
                        if not isinstance(events, list):
                            raise ValueError("Invalid PR reaction collection")
                        reaction_pages[category] = cursor + 1 if extra else 1
                        partial |= bool(extra) or cursor > 1
                        for event in events:
                            login = str((event.get("user") or {}).get("login") or "").casefold()
                            event_id = event.get("id")
                            if (not login or login in excluded or type(event_id) is not int
                                    or event.get("author_association") not in ("OWNER", "MEMBER", "COLLABORATOR")):
                                continue
                            status = str(event.get("state") or "") if category == "review" else ""
                            if status in ("PENDING", "DISMISSED"):
                                continue
                            observed.append(category + ":" + str(event_id) + ":" + status)
                            if status in ("APPROVED", "CHANGES_REQUESTED"):
                                # Reviews are returned chronologically. Retain
                                # only a reviewer digest and the latest vote
                                # during a multi-page scan, never review bodies.
                                reviewer = sha256(login.encode("utf-8")).hexdigest()
                                review_votes[reviewer] = status
                        if category == "review" and not extra:
                            completed_review = ("CHANGES_REQUESTED" if "CHANGES_REQUESTED" in review_votes.values()
                                                else "APPROVED" if "APPROVED" in review_votes.values() else "")
                            review_votes = {}
                    reactions = sorted(set(observed))
                    if completed_review is not None:
                        verdict = completed_review or ("COMMENT" if reactions or old.get("reactions") else "")
                    elif not verdict and reactions:
                        verdict = "COMMENT"
                else:
                    partial = True
            evidence[key] = {"state": state, "reactions": reactions, "direction": direction,
                             "checked_at": now, "reaction_checked": reaction_checked, "verdict": verdict,
                             "reaction_pages": reaction_pages, "review_votes": review_votes}
            rows.append((target, str(number), direction, state, verdict,
                         str(value.get("title") or "")[:1000], str(value.get("updated_at") or "")))
    changes, unread = (), ()
    if cache is not None and actor:
        changes = cache.observe_fork_pulls(actor, repository, evidence, scan=next_scan)
        saved = cache.fork_pull_evidence(actor, repository)
        unread = tuple((key, generation, message) for key, value in saved.items()
                       if key.rsplit("#", 1)[0] in destinations
                       for generation, message in value.get("unread", ()))
        # Retain known open PR counts with explicit stale evidence.
        for key, old in saved.items():
            dest, number = key.rsplit("#", 1)
            if key not in evidence and dest in destinations and old["state"] == "open":
                target, _, direction = destinations[dest]
                rows.append((target, number, direction, "open", old.get("verdict", ""),
                             "Zuletzt beobachtet · erneut prüfen", old.get("checked_at", "")))
                partial = True
    return ForkPullWatch(repository, True, tuple(rows), partial, changes, now, unread)


ISSUE_METADATA_VIEWS = ("issue_labels", "issue_assignees", "issue_milestones")
ISSUE_CATALOG_VIEWS = ("repo_labels", "repo_milestones")


def _catalog_row(kind, item):
    identifier = item.get("id")
    if type(identifier) is not int or identifier <= 0:
        raise ValueError("Invalid catalog ID")
    if kind == "repo_labels":
        name = item["name"]
        color = item["color"].lower()
        if not re.fullmatch(r"[0-9a-f]{6}", color):
            raise ValueError("Invalid label color")
        return (name, str(item.get("description") or ""), color, "", str(identifier), name)
    if kind == "repo_milestones":
        number = item.get("number")
        if type(number) is not int or number <= 0 or item.get("state") not in ("open", "closed"):
            raise ValueError("Invalid milestone identity")
        return (item["title"], str(item.get("description") or ""), item["state"],
                str(item.get("due_on") or ""), str(identifier), str(number))
    raise ValueError("Invalid catalog kind")


def _write_issue_catalog(repository, snapshot, actor, token, values, cancelled):
    from datetime import date
    kind, offset, previous, fields = values
    if kind not in ISSUE_CATALOG_VIEWS or not isinstance(fields, dict):
        raise ValueError("Invalid catalog command")
    base = _repo_path(repository)
    collection = base + "/" + kind.removeprefix("repo_")
    label = kind == "repo_labels"
    keys = {"name", "description", "color"} if label else {"name", "description", "state", "due"}
    if set(fields) != keys or any(not isinstance(value, str) for value in fields.values()):
        raise ValueError("Invalid catalog fields")
    name = fields["name"].strip()
    description = fields["description"]
    if not name:
        raise ValueError("Name or title is required")
    if label:
        color = fields["color"].strip().removeprefix("#").lower()
        if not re.fullmatch(r"[0-9a-f]{6}", color):
            raise ValueError("Label color must be six hexadecimal digits")
        expected = (name, description, color, "")
        payload = {"new_name" if previous else "name": name, "description": description, "color": color}
    else:
        state, due = fields["state"], fields["due"].strip()
        if state not in ("open", "closed"):
            raise ValueError("Invalid milestone state")
        old_due = previous[3] if previous else ""
        if due == old_due:
            desired_due = old_due
        elif due:
            desired_due = date.fromisoformat(due).isoformat() + "T00:00:00Z"
        elif old_due:
            raise ValueError("Removing an existing due date is not supported by this form")
        else:
            desired_due = ""
        expected = (name, description, state, desired_due)
        payload = {"title": name, "description": description, "state": state}
        if desired_due and desired_due != old_due:
            payload["due_on"] = desired_due

    def read(endpoint):
        return _github_get(endpoint, cancelled, token=token)[0]

    metadata = read(base)
    if metadata.get("full_name", "").casefold() != repository.casefold():
        raise RecipeChanged("Repository identity changed")
    if previous:
        if len(previous) != 6:
            raise ValueError("Invalid catalog selection")
        endpoint = collection + "/" + quote(previous[5], safe="")
        if _catalog_row(kind, read(endpoint)) != previous:
            raise RecipeChanged("Catalog entry changed")
        method = "PATCH"
    else:
        endpoint, method = collection, "POST"
    response = _write(endpoint, cancelled, token, method, payload)
    try:
        reported = _catalog_row(kind, response)
        if previous and reported[4] != previous[4]:
            raise RecipeChanged("Catalog identity changed")
        observed = _catalog_row(kind, read(collection + "/" + quote(reported[5], safe="")))
        if observed != reported or observed[:4] != expected:
            raise RecipeChanged("Catalog readback differs")
        page = github_source_page(repository, snapshot, kind, "", offset, actor, cancelled)
        return page
    except Exception as exc:
        raise WriteUnconfirmed() from exc


def _issue_metadata_value(item, kind):
    if kind == "issue_milestones":
        milestone = item.get("milestone") or {}
        return str(milestone.get("number") or "")
    field = "labels" if kind == "issue_labels" else "assignees"
    return frozenset(str(entry["id"]) for entry in item.get(field) or ())


def _issue_metadata_rows(kind, item, values, offset):
    assigned = _issue_metadata_value(item, kind)
    rows = []
    if kind == "issue_milestones" and offset == 0:
        rows.append(("Kein Meilenstein", "yes" if not assigned else "no", "", "0", "", assigned))
    for value in values:
        identifier = value.get("id")
        if type(identifier) is not int or identifier <= 0:
            raise ValueError("Invalid issue metadata identity")
        if kind == "issue_milestones":
            number = value.get("number")
            if type(number) is not int or number <= 0:
                raise ValueError("Invalid milestone number")
            key = str(number)
            name, info = value["title"], str(value.get("state") or "")
            selected = key == assigned
            previous = assigned
        else:
            key = value["name"] if kind == "issue_labels" else value["login"]
            name, info = key, str(value.get("description") or "") if kind == "issue_labels" else ""
            selected = str(identifier) in assigned
            previous = ""
        if not isinstance(name, str) or not name or not isinstance(key, str) or not key:
            raise ValueError("Invalid issue metadata name")
        rows.append((name, "yes" if selected else "no", info, str(identifier), key, previous))
    return tuple(rows)


def github_source_page(repository, head, kind, path, offset, actor, cancelled, *, cache=None):
    """Read one immutable Git snapshot or one bounded commit page.

    Use the existing credential, REST and pinned-tree owners; no checkout,
    execution or write path. Browsing does not use packaging path restrictions.
    """
    from base64 import b64decode
    from .packaging_draft import PinnedTree, _sha, _blob_hash
    base = _repo_path(repository)
    token = _github_token(actor) if actor else None

    def get(api_path, event):
        return _github_get(api_path, event, token=token)

    if kind == "fork_pulls":
        watch = fork_pull_watch(repository, actor, cancelled, cache)
        summary = watch.label + (" · begrenzte Abfrage" if watch.partial else "")
        if watch.unread:
            summary += "\n" + "\n".join(message for _, _, message in watch.unread)
        return GitHubSourcePage(repository, head, kind, "", watch.rows,
                                summary if watch.fork else "Keine Fork-Beziehung bestätigt.")
    if kind in ISSUE_CATALOG_VIEWS:
        if head:
            head = _sha(head)
        resource = kind.removeprefix("repo_")
        values, more = _github_page(base + "/" + resource, offset, cancelled,
                                    {"state": "all"} if resource == "milestones" else None, token)
        rows = tuple(_catalog_row(kind, value) for value in values)
        return GitHubSourcePage(repository, head, kind, "", rows, offset=offset, has_next=more)

    if kind in ("issues", "issue_detail", "issue_comments", *ISSUE_METADATA_VIEWS):
        # Issues are repository resources, not immutable Git snapshots.
        # Keep head only for the caller's existing source-navigation context.
        if head:
            head = _sha(head)
        issue_base = base + "/issues"
        expected_repo = "https://api.github.com" + base

        def issue_row(item):
            number = item.get("number")
            if ("pull_request" in item or type(number) is not int or number <= 0
                    or item.get("repository_url", "").casefold() != expected_repo.casefold()):
                raise RecipeChanged("Unexpected issue identity")
            labels = ", ".join(str(label.get("name") or "") for label in item.get("labels") or ())
            assignees = ", ".join(str(user.get("login") or "") for user in item.get("assignees") or ())
            milestone = (item.get("milestone") or {}).get("title") or ""
            return (str(number), str(item.get("title") or ""), str(item.get("state") or ""),
                    str((item.get("user") or {}).get("login") or ""), labels, assignees,
                    str(milestone), str(item.get("updated_at") or ""), str(item.get("comments") or 0),
                    str(item.get("state_reason") or ""), str(item.get("body") or ""))

        if kind == "issues":
            state = path or "open"
            if state not in ("open", "closed", "all"):
                raise ValueError("Invalid issue state")
            values, more = _github_page(issue_base, offset, cancelled,
                                        {"state": state, "sort": "updated", "direction": "desc"}, token)
            rows = []
            for item in values:
                _check(cancelled)
                if "pull_request" not in item:
                    rows.append(issue_row(item))
            return GitHubSourcePage(repository, head, kind, state, tuple(rows), offset=offset, has_next=more)
        if not re.fullmatch(r"[1-9][0-9]{0,11}", path):
            raise ValueError("Invalid issue number")
        endpoint = issue_base + "/" + path
        item, _ = get(endpoint, cancelled)
        row = issue_row(item)
        if row[0] != path:
            raise RecipeChanged("Issue number changed")
        if kind == "issue_detail":
            return GitHubSourcePage(repository, head, kind, path, (row,), row[-1])
        if kind in ISSUE_METADATA_VIEWS:
            resource = kind.removeprefix("issue_")
            values, more = _github_page(base + "/" + resource, offset, cancelled,
                                        {"state": "all"} if resource == "milestones" else None, token)
            rows = _issue_metadata_rows(kind, item, values, offset)
            return GitHubSourcePage(repository, head, kind, path, rows, offset=offset, has_next=more)
        values, more = _github_page(endpoint + "/comments", offset, cancelled, token=token)
        rows = []
        for comment in values:
            _check(cancelled)
            identifier = comment.get("id")
            if (type(identifier) is not int or identifier <= 0
                    or comment.get("issue_url", "").casefold() != ("https://api.github.com" + endpoint).casefold()):
                raise RecipeChanged("Unexpected issue comment identity")
            rows.append((str((comment.get("user") or {}).get("login") or ""),
                         str(comment.get("created_at") or ""), str(comment.get("updated_at") or ""),
                         str(comment.get("body") or ""), str(identifier)))
        return GitHubSourcePage(repository, head, kind, path, tuple(rows), offset=offset, has_next=more)

    if not head:
        metadata, _ = get(base, cancelled)
        if metadata["full_name"].casefold() != repository.casefold():
            raise RecipeChanged("GitHub-Repository stimmt nicht überein.")
        branch = metadata["default_branch"]
        ref, _ = get(base + "/branches/" + quote(branch, safe=""), cancelled)
        if ref["name"] != branch:
            raise RecipeChanged("GitHub-Branch stimmt nicht überein.")
        head = _sha(ref["commit"]["sha"])
    head = _sha(head)
    if kind == "checks":
        if offset < 0 or offset % PAGE_SIZE:
            raise ValueError("Invalid page offset")
        value, more = _github_get(base + "/commits/" + head + "/check-runs", cancelled,
                                  {"per_page": PAGE_SIZE, "page": offset // PAGE_SIZE + 1,
                                   "filter": "all"}, token)
        if not isinstance(value, dict) or not isinstance(value.get("check_runs"), list):
            raise ValueError("Invalid check run collection")
        rows = []
        for check in value["check_runs"]:
            _check(cancelled)
            identifier = check.get("id")
            if type(identifier) is not int or identifier <= 0 or check.get("head_sha") != head:
                raise RecipeChanged("Check run identity changed")
            output = check.get("output") or {}
            rows.append((str(identifier), str(check.get("name") or ""),
                         str(check.get("status") or ""), str(check.get("conclusion") or ""),
                         str(output.get("annotations_count", "?")), str(check.get("completed_at") or ""),
                         str(output.get("title") or "")[:4000],
                         str(output.get("summary") or "")[:65536],
                         str(output.get("text") or "")[:65536]))
        return GitHubSourcePage(repository, head, kind, "", tuple(rows),
                                offset=offset, has_next=more)
    if kind == "annotations":
        if not re.fullmatch(r"[1-9][0-9]{0,19}", path):
            raise ValueError("Invalid check run ID")
        endpoint = base + "/check-runs/" + path
        check, _ = get(endpoint, cancelled)
        if check.get("id") != int(path) or check.get("head_sha") != head:
            raise RecipeChanged("Check run does not belong to selected commit")
        values, more = _github_page(endpoint + "/annotations", offset, cancelled, token=token)
        rows = []
        for item in values:
            _check(cancelled)
            rows.append((str(item.get("annotation_level") or ""), str(item.get("path") or ""),
                         str(item.get("start_line") or ""), str(item.get("end_line") or ""),
                         str(item.get("title") or "")[:4000], str(item.get("message") or "")[:65536],
                         str(item.get("raw_details") or "")[:65536],
                         str(item.get("start_column") or ""), str(item.get("end_column") or "")))
        return GitHubSourcePage(repository, head, kind, path, tuple(rows),
                                offset=offset, has_next=more)
    if kind == "pulls":
        state = path or "open"
        if state not in ("open", "closed", "all"):
            raise ValueError("Invalid pull request state")
        values, more = _github_page(base + "/pulls", offset, cancelled,
                                    {"state": state, "sort": "updated", "direction": "desc"}, token=token)
        rows = []
        for value in values:
            _check(cancelled)
            number = value["number"]
            if type(number) is not int or number <= 0:
                raise ValueError("Invalid pull request number")
            rows.append((str(number), str(value.get("title") or "")[:1000],
                         str(value.get("state") or ""), str((value.get("user") or {}).get("login") or ""),
                         str(value.get("updated_at") or ""), "draft" if value.get("draft") else ""))
        return GitHubSourcePage(repository, head, kind, state, tuple(rows), offset=offset, has_next=more)
    if kind in ("pull_detail", "pull_files", "pull_reviews", "pull_comments", "pull_inline"):
        number, separator, expected = path.partition("@")
        if not re.fullmatch(r"[1-9][0-9]{0,11}", number):
            raise ValueError("Invalid pull request number")
        endpoint = base + "/pulls/" + number

        def read_pull():
            value, _ = get(endpoint, cancelled)
            if (value.get("number") != int(number)
                    or ((value.get("base") or {}).get("repo") or {}).get("full_name", "").casefold()
                    != repository.casefold()):
                raise RecipeChanged("Pull request identity changed")
            return value, _sha(value["head"]["sha"]), _sha(value["base"]["sha"])

        value, pr_head, pr_base = read_pull()
        identity = number + "@" + pr_head + ":" + pr_base
        if separator and path != identity:
            raise RecipeChanged("Pull request head or base changed; reopen the pull request")
        if kind == "pull_detail":
            base_ref = value["base"]
            head_ref = value["head"]
            source = (head_ref.get("repo") or {}).get("full_name") or "unavailable"
            mergeable = value.get("mergeable")
            summary = (
                f"#{number} · {value.get('title') or ''}\n"
                f"State: {value.get('state')} · Draft: {bool(value.get('draft'))} · Merged: {bool(value.get('merged'))}\n"
                f"Mergeable: {mergeable if mergeable is not None else 'unknown'} · {value.get('mergeable_state') or 'unknown'}\n"
                f"{source}:{head_ref.get('ref')} @ {pr_head}\n"
                f"→ {repository}:{base_ref.get('ref')} @ {pr_base}\n"
                f"Files: {value.get('changed_files', '?')} · +{value.get('additions', '?')} / -{value.get('deletions', '?')}\n\n"
                + str(value.get("body") or "")[:65536])
            return GitHubSourcePage(repository, head, kind, identity, text=summary)
        collection = {"pull_files": endpoint + "/files", "pull_reviews": endpoint + "/reviews",
                      "pull_comments": base + "/issues/" + number + "/comments",
                      "pull_inline": endpoint + "/comments"}[kind]
        values, more = _github_page(collection, offset, cancelled, token=token)
        if kind == "pull_files":
            rows = tuple((str(item.get("filename") or ""), str(item.get("status") or ""),
                          str(item.get("patch") or "")[:65536]) for item in values)
        else:
            rows = tuple((str((item.get("user") or {}).get("login") or ""),
                          str(item.get("state") or item.get("path") or ""),
                          str(item.get("submitted_at") or item.get("created_at") or ""),
                          str(item.get("body") or "")[:65536],
                          str(item.get("commit_id") or "")) for item in values)
        _, after_head, after_base = read_pull()
        if (pr_head, pr_base) != (after_head, after_base):
            raise RecipeChanged("Pull request changed during read")
        return GitHubSourcePage(repository, head, kind, identity, rows, offset=offset, has_next=more)
    if kind == "branches":
        branches, more, note = _branch_page(repository, offset, cancelled, token)
        rows = tuple((name, _sha(sha), date) for name, sha, protected, date in branches)
        return GitHubSourcePage(repository, head, kind, "", rows, note, offset=offset, has_next=more)
    if kind == "tags":
        values, more = _github_page(base + "/" + kind, offset, cancelled, token=token)
        rows = tuple((str(value["name"]), _sha(value["commit"]["sha"])) for value in values)
        return GitHubSourcePage(repository, head, kind, "", rows, offset=offset, has_next=more)
    if kind in ("upstreams", "upstream_compare"):
        metadata, _ = get(base, cancelled)
        if metadata["full_name"].casefold() != repository.casefold():
            raise RecipeChanged("GitHub-Repository stimmt nicht überein.")
        upstreams = {}
        if metadata.get("fork") is True:
            for relation in ("parent", "source"):
                upstream = metadata.get(relation) or {}
                name, branch, identity = (upstream.get("full_name"), upstream.get("default_branch"), upstream.get("id"))
                if (isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", name)
                        and name.casefold() != repository.casefold() and isinstance(branch, str)
                        and branch and isinstance(identity, int) and identity != metadata.get("id")):
                    upstreams[relation] = (name, branch, identity)
        if kind == "upstreams":
            rows = tuple((relation, *values[:2]) for relation, values in upstreams.items())
            return GitHubSourcePage(repository, head, kind, "", rows,
                "GitHub fork metadata: parent = direct upstream; source = original repository."
                if rows else "No upstream relationship confirmed by GitHub.")
        if path not in upstreams:
            raise RecipeChanged("Upstream-Beziehung nicht bestätigt.")
        name, branch, identity = upstreams[path]
        upstream_base = _repo_path(name)
        upstream, _ = get(upstream_base, cancelled)
        if (upstream.get("id") != identity or upstream.get("full_name", "").casefold() != name.casefold()
                or upstream.get("default_branch") != branch):
            raise RecipeChanged("Upstream-Repository oder Standardbranch wurde geändert.")
        ref, _ = get(upstream_base + "/branches/" + quote(branch, safe=""), cancelled)
        if ref.get("name") != branch:
            raise RecipeChanged("Upstream-Branch stimmt nicht überein.")
        selected = _sha(ref["commit"]["sha"])
        upstream_label = name + " · " + branch + " (" + path + ")"
    elif kind == "compare":
        selected = _sha(path)
        upstream_label = ""
    if kind in ("compare", "upstream_compare"):
        value, _ = _github_get(base + "/compare/" + head + "..." + selected, cancelled,
                               {"per_page": 50, "page": 1}, token=token)
        if (value.get("base_commit") or {}).get("sha") != head:
            raise RecipeChanged("GitHub-Vergleich stimmt nicht mit dem gewählten Basiscommit überein.")
        rows = tuple((str(item.get("filename") or ""), str(item.get("status") or ""),
                      str(item.get("patch") or "")[:65536]) for item in value.get("files", ())[:300])
        status = str(value.get("status") or "")
        if status not in ("ahead", "behind", "diverged", "identical"):
            raise ValueError("Unbekannter GitHub-Vergleichsstatus.")
        summary = (f"Base: {repository} · {head}\n"
                   f"Head: {upstream_label or repository} · {selected}\n"
                   f"{status} · ahead: {value['ahead_by']} · behind: {value['behind_by']}\n"
                   "GitHub compare: up to 300 reported files; available patches only.")
        if kind == "upstream_compare":
            summary += ("\nUpstream-only commits: " + str(value["ahead_by"])
                        + " · selected fork snapshot-only commits: " + str(value["behind_by"])
                        + "\nCommit divergence does not prove that an individual patch is obsolete.")
        return GitHubSourcePage(repository, head, kind, selected, rows, summary)
    if kind == "history":
        values, more = _github_page(base + "/commits", offset, cancelled,
                                    {"sha": head}, token=token)
        rows = []
        for value in values:
            _check(cancelled)
            commit = value["commit"]
            author = commit.get("author") or {}
            rows.append((_sha(value["sha"]), str(author.get("date") or ""),
                         str(author.get("name") or ""),
                         str(commit.get("message") or "")[:4000]))
        return GitHubSourcePage(repository, head, kind, "", tuple(rows),
                                offset=offset, has_next=more)
    if kind == "commit":
        selected = _sha(path)
        value, more = _github_get(base + "/commits/" + selected, cancelled,
                                  {"per_page": 50, "page": offset // 50 + 1}, token=token)
        if value.get("sha") != selected:
            raise RecipeChanged()
        rows = tuple((str(item.get("filename") or ""), str(item.get("status") or ""),
                      str(item.get("patch") or "")[:65536]) for item in value.get("files", ()))
        return GitHubSourcePage(repository, head, kind, selected, rows,
                                str(value["commit"].get("message") or "")[:16000],
                                offset, more)
    if kind not in ("tree", "blob") or not isinstance(path, str):
        raise ValueError("Unbekannte GitHub-Quellansicht.")
    parts = path.split("/") if path else []
    if len(parts) > 40 or any(part in ("", ".", "..") or "\x00" in part for part in parts):
        raise ValueError("Ungültiger Git-Pfad.")
    pinned = PinnedTree(base, head, cancelled, get)
    current = pinned.root
    for i, part in enumerate(parts):
        entry = pinned._tree(current).get(part)
        if entry is None:
            raise RecipeChanged("Git-Pfad nicht im ausgewählten Commit vorhanden.")
        if i < len(parts) - 1 or kind == "tree":
            if entry.get("type") != "tree" or entry.get("mode") != "040000":
                raise ValueError("Kein Git-Verzeichnis.")
        else:
            if (entry.get("type") != "blob" or entry.get("mode") not in ("100644", "100755")
                    or not isinstance(entry.get("size"), int) or not 0 <= entry["size"] <= 262144):
                raise ValueError("Keine reguläre kleine Textdatei (max. 256 KiB).")
        current = _sha(entry.get("sha"))
    if kind == "tree":
        rows = tuple((name, entry.get("type", ""), entry.get("mode", ""),
                      entry.get("size"), _sha(entry.get("sha")))
                     for name, entry in sorted(pinned._tree(current).items(),
                         key=lambda item: (item[1].get("type") != "tree", item[0].casefold(), item[0])))
        return GitHubSourcePage(repository, head, kind, path, rows)
    if not parts:
        raise ValueError("Datei auswählen.")
    blob, _ = get(base + "/git/blobs/" + current, cancelled)
    if (blob.get("sha") != current or blob.get("encoding") != "base64"
            or not isinstance(blob.get("size"), int) or not 0 <= blob["size"] <= 262144):
        raise ValueError("Git-Datei nicht als kleiner Text bestätigt.")
    raw = b64decode("".join(blob["content"].split()), validate=True)
    if len(raw) != blob["size"] or _blob_hash(raw) != current:
        raise ValueError("Git-Dateiprüfsumme stimmt nicht.")
    content = raw.decode("utf-8")
    if "\x00" in content:
        raise ValueError("Binärdatei – keine Textvorschau.")
    return GitHubSourcePage(repository, head, kind, path, text=content)



def pull_diff_lines(patch):
    """Selectable single-line anchors in complete unified diff hunks.

    GitHub uses old line numbers for deletions and new ones for additions
    and context. Ignore incomplete or malformed hunks rather than guessing.
    """
    result = []
    pending = []
    old = new = old_end = new_end = None
    valid = False
    def finish():
        if valid and old == old_end and new == new_end:
            result.extend(pending)
    for raw in patch.split("\n"):
        if raw.startswith("@@"):
            finish()
            pending = []
            match = re.fullmatch(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@.*", raw)
            valid = bool(match)
            if valid:
                old, new = int(match[1]), int(match[3])
                old_end = old + int(match[2] if match[2] is not None else 1)
                new_end = new + int(match[4] if match[4] is not None else 1)
            continue
        if not valid or raw == r"\ No newline at end of file":
            continue
        if raw == "" and old == old_end and new == new_end:
            continue
        prefix = raw[:1]
        if prefix == "-" and 0 < old < old_end:
            pending.append(("LEFT", old, raw))
            old += 1
        elif prefix == "+" and 0 < new < new_end:
            pending.append(("RIGHT", new, raw))
            new += 1
        elif prefix == " " and 0 < old < old_end and 0 < new < new_end:
            pending.append(("RIGHT", new, raw))
            old += 1
            new += 1
        else:
            valid = False
    finish()
    return tuple(result)


def write_github_pull(repository, snapshot, identity, actor, action, values, cancelled):
    """One explicit PR mutation through the existing authenticated transport.

    Check the displayed PR identity before writing; never automatically retry.
    Return the fresh detail only after verifying the specific mutation.
    """
    from .packaging_draft import _sha
    if not actor:
        raise GitHubLoginRequired()
    token = _verified_token(actor, cancelled)
    base = _repo_path(repository)
    def read(endpoint):
        return _github_get(endpoint, cancelled, token=token)[0]

    def pull(number):
        value = read(base + "/pulls/" + str(number))
        if (value.get("number") != number or
                ((value.get("base") or {}).get("repo") or {}).get("full_name", "").casefold()
                != repository.casefold()):
            raise RecipeChanged("Pull request identity changed")
        return value

    workspace = repository
    upstream_target = None
    if action == "create_upstream":
        relation, target, head_ref, base_ref, title, body, draft = values
        metadata = read(base)
        upstream = metadata.get(relation) if relation in ("parent", "source") else None
        if (metadata.get("full_name", "").casefold() != repository.casefold()
                or metadata.get("fork") is not True or not upstream
                or upstream.get("full_name", "").casefold() != target.casefold()
                or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", target)
                or target.casefold() == repository.casefold()
                or not isinstance(upstream.get("id"), int)):
            raise RecipeChanged("Upstream relationship changed")
        fresh = read(_repo_path(target))
        if (fresh.get("id") != upstream["id"]
                or fresh.get("full_name", "").casefold() != target.casefold()):
            raise RecipeChanged("Upstream repository changed")
        upstream_target = target
        values = (repository, head_ref, base_ref, title, body, draft)
        repository, base, action = target, _repo_path(target), "create"

    if action == "create":
        source, head_ref, base_ref, title, body, draft = values
        if not title.strip() or not head_ref or not base_ref:
            raise ValueError("Title, head and base are required")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", source):
            raise ValueError("Invalid source repository")
        source_path = _repo_path(source)
        for name, endpoint, ref in ((source, source_path, head_ref), (repository, base, base_ref)):
            metadata = read(endpoint)
            if metadata.get("full_name", "").casefold() != name.casefold():
                raise RecipeChanged("Repository identity changed")
            branch = read(endpoint + "/branches/" + quote(ref, safe=""))
            if branch.get("name") != ref:
                raise RecipeChanged("Branch identity changed")
            _sha(branch["commit"]["sha"])
        if source.casefold() == repository.casefold() and head_ref == base_ref:
            raise ValueError("Head and base must differ")
        same = source.casefold() == repository.casefold()
        payload = {"title": title, "body": body, "base": base_ref,
                   "head": head_ref if same else source.split("/")[0] + ":" + head_ref,
                   "draft": bool(draft)}
        if not same and source.split("/")[0].casefold() == repository.split("/")[0].casefold():
            payload["head_repo"] = source.split("/")[1]
        response = _write(base + "/pulls", cancelled, token, "POST", payload)
        try:
            number = response["number"]
            if type(number) is not int or number <= 0:
                raise ValueError("Invalid PR number")
            observed = pull(number)
            if (observed["base"]["ref"] != base_ref or observed["head"]["ref"] != head_ref
                    or (observed["head"].get("repo") or {}).get("full_name", "").casefold() != source.casefold()
                    or observed.get("title") != title or bool(observed.get("draft")) != bool(draft)):
                raise RecipeChanged("Created PR differs from request")
        except Exception as exc:
            raise WriteUnconfirmed() from exc
    else:
        match = re.fullmatch(r"([1-9][0-9]{0,11})@([0-9a-f]{40}):([0-9a-f]{40})", identity)
        if not match:
            raise ValueError("Select a pull request first")
        number = int(match[1])
        current = pull(number)
        if (_sha(current["head"]["sha"]), _sha(current["base"]["sha"])) != (match[2], match[3]):
            raise RecipeChanged("Pull request head or base changed")
        endpoint = base + "/pulls/" + str(number)
        if action == "comment":
            body, = values
            if not body.strip():
                raise ValueError("Comment is empty")
            response = _write(base + "/issues/" + str(number) + "/comments",
                              cancelled, token, "POST", {"body": body})
            try:
                observed = read(base + "/issues/comments/" + str(int(response["id"])))
                if (observed.get("body") != body or observed.get("id") != response["id"]
                        or (observed.get("user") or {}).get("login", "").casefold() != actor.casefold()
                        or observed.get("issue_url") != "https://api.github.com" + base + "/issues/" + str(number)):
                    raise RecipeChanged("Comment readback differs")
            except Exception as exc:
                raise WriteUnconfirmed() from exc
        elif action == "inline":
            filename, offset, side, line, text, body = values
            if (not body.strip() or side not in ("LEFT", "RIGHT") or type(line) is not int
                    or line <= 0 or type(offset) is not int or offset < 0 or offset % PAGE_SIZE):
                raise ValueError("Invalid inline comment")
            items, _ = _github_page(endpoint + "/files", offset, cancelled, token=token)
            candidates = [item for item in items if item.get("filename") == filename]
            if (len(candidates) != 1 or (side, line, text) not in
                    pull_diff_lines(str(candidates[0].get("patch") or "")[:65536])):
                raise RecipeChanged("Diff line changed or unavailable")
            after = pull(number)
            if (_sha(after["head"]["sha"]), _sha(after["base"]["sha"])) != (match[2], match[3]):
                raise RecipeChanged("Pull request changed during diff read")
            response = _write(endpoint + "/comments", cancelled, token, "POST",
                              {"body": body, "commit_id": match[2], "path": filename,
                               "line": line, "side": side})
            try:
                observed = read(base + "/pulls/comments/" + str(int(response["id"])))
                if (observed.get("id") != response["id"] or observed.get("body") != body
                        or observed.get("path") != filename or observed.get("side") != side
                        or observed.get("original_line", observed.get("line")) != line
                        or observed.get("original_commit_id", observed.get("commit_id")) != match[2]
                        or (observed.get("user") or {}).get("login", "").casefold() != actor.casefold()
                        or observed.get("pull_request_url") != "https://api.github.com" + endpoint):
                    raise RecipeChanged("Inline comment readback differs")
            except Exception as exc:
                raise WriteUnconfirmed() from exc
        elif action == "review":
            event, body = values
            states = {"APPROVE": "APPROVED", "COMMENT": "COMMENTED", "REQUEST_CHANGES": "CHANGES_REQUESTED"}
            if event not in states or (event != "APPROVE" and not body.strip()):
                raise ValueError("Invalid review")
            response = _write(endpoint + "/reviews", cancelled, token, "POST",
                              {"event": event, "body": body, "commit_id": match[2]})
            try:
                observed = read(endpoint + "/reviews/" + str(int(response["id"])))
                if (observed.get("id") != response["id"] or observed.get("state") != states[event]
                        or observed.get("commit_id") != match[2]
                        or (observed.get("user") or {}).get("login", "").casefold() != actor.casefold()
                        or (observed.get("body") or "") != body):
                    raise RecipeChanged("Review readback differs")
            except Exception as exc:
                raise WriteUnconfirmed() from exc
        elif action == "merge":
            method, = values
            if method not in ("merge", "squash", "rebase"):
                raise ValueError("Invalid merge method")
            response = _write(endpoint + "/merge", cancelled, token, "PUT",
                              {"sha": match[2], "merge_method": method})
            try:
                observed = pull(number)
                if (response.get("merged") is not True or observed.get("merged") is not True
                        or _sha(observed["merge_commit_sha"]) != _sha(response["sha"])):
                    raise RecipeChanged("Merge not confirmed")
            except Exception as exc:
                raise WriteUnconfirmed() from exc
        else:
            raise ValueError("Unknown pull request action")
    try:
        if action == "inline":
            return github_source_page(repository, snapshot, "pull_inline", str(number), 0, actor, cancelled)
        detail = github_source_page(repository, snapshot, "pull_detail", str(number), 0, actor, cancelled)
        if upstream_target:
            # Show confirmed upstream details in the original fork workspace.
            return GitHubSourcePage(workspace, snapshot, "upstream_created", detail.path,
                                    ((upstream_target, str(number)),),
                                    "Upstream: " + upstream_target + "\n\n" + detail.text)
        return detail
    except Exception as exc:
        raise WriteUnconfirmed() from exc



def write_github_issue(repository, snapshot, number, actor, action, values, cancelled):
    """Perform one explicit issue mutation and return verified current details.

    Issues are repository resources, not Git snapshots. Do not retry writes.
    Compare only the fields being edited with the user's observed values.
    """
    if not actor:
        raise GitHubLoginRequired()
    token = _verified_token(actor, cancelled)
    base = _repo_path(repository)
    issues = base + "/issues"
    if action == "catalog":
        return _write_issue_catalog(repository, snapshot, actor, token, values, cancelled)

    def read(endpoint):
        return _github_get(endpoint, cancelled, token=token)[0]

    def detail(issue_number):
        return github_source_page(repository, snapshot, "issue_detail",
                                  str(issue_number), 0, actor, cancelled)

    if action == "create":
        title, body = values
        if not title.strip():
            raise ValueError("Issue title is required")
        metadata = read(base)
        if metadata.get("full_name", "").casefold() != repository.casefold():
            raise RecipeChanged("Repository identity changed")
        response = _write(issues, cancelled, token, "POST", {"title": title, "body": body})
        try:
            number = response["number"]
            if type(number) is not int or number <= 0:
                raise ValueError("Invalid issue number")
            page = detail(number)
            row = page.rows[0]
            if (row[1] != title or row[10] != body or row[2] != "open"
                    or row[3].casefold() != actor.casefold()):
                raise RecipeChanged("Created issue differs from request")
            return page
        except Exception as exc:
            raise WriteUnconfirmed() from exc

    if not isinstance(number, str) or not re.fullmatch(r"[1-9][0-9]{0,11}", number):
        raise ValueError("Select an issue first")
    endpoint = issues + "/" + number
    if action == "metadata":
        kind, offset, selected = values
        if kind not in ISSUE_METADATA_VIEWS or len(selected) != 6:
            raise ValueError("Invalid issue metadata selection")
        # Refresh exactly the observed catalog page; avoid stale names or IDs.
        page = github_source_page(repository, snapshot, kind, number, offset, actor, cancelled)
        if selected not in page.rows:
            raise RecipeChanged("Issue metadata selection changed")
        _, status, _, identifier, key, previous = selected
        desired = status != "yes"
        if kind == "issue_labels":
            if desired:
                _write(endpoint + "/labels", cancelled, token, "POST", {"labels": [key]})
            else:
                _write(endpoint + "/labels/" + quote(key, safe=""), cancelled, token, "DELETE", None)
        elif kind == "issue_assignees":
            _write(endpoint + "/assignees", cancelled, token, "POST" if desired else "DELETE",
                   {"assignees": [key]})
        else:
            if not desired:
                raise ValueError("Milestone already selected")
            _write(endpoint, cancelled, token, "PATCH", {"milestone": int(key) if key else None})
        try:
            item = read(endpoint)
            if ("pull_request" in item or item.get("number") != int(number)
                    or item.get("repository_url", "").casefold() != ("https://api.github.com" + base).casefold()):
                raise RecipeChanged("Issue identity changed")
            observed = _issue_metadata_value(item, kind)
            if (observed != key if kind == "issue_milestones" else (identifier in observed) != desired):
                raise RecipeChanged("Issue metadata readback differs")
            return detail(number)
        except Exception as exc:
            raise WriteUnconfirmed() from exc

    current = detail(number).rows[0]
    if action == "edit":
        old_title, old_body, title, body = values
        if not title.strip():
            raise ValueError("Issue title is required")
        if (current[1], current[10]) != (old_title, old_body):
            raise RecipeChanged("Issue text changed")
        payload = {"title": title, "body": body}
    elif action == "state":
        previous, desired = values
        if previous not in ("open", "closed") or desired not in ("open", "closed") or previous == desired:
            raise ValueError("Invalid issue state transition")
        if current[2] != previous:
            raise RecipeChanged("Issue state changed")
        payload = {"state": desired}
    elif action == "comment":
        body, = values
        if not body.strip():
            raise ValueError("Comment is empty")
        response = _write(endpoint + "/comments", cancelled, token, "POST", {"body": body})
        try:
            identifier = response["id"]
            if type(identifier) is not int or identifier <= 0:
                raise ValueError("Invalid comment ID")
            comment = read(issues + "/comments/" + str(identifier))
            if (comment.get("id") != identifier or comment.get("body") != body
                    or (comment.get("user") or {}).get("login", "").casefold() != actor.casefold()
                    or comment.get("issue_url", "").casefold() != ("https://api.github.com" + endpoint).casefold()):
                raise RecipeChanged("Comment readback differs")
            return detail(number)
        except Exception as exc:
            raise WriteUnconfirmed() from exc
    else:
        raise ValueError("Unknown issue action")
    _write(endpoint, cancelled, token, "PATCH", payload)
    try:
        page = detail(number)
        row = page.rows[0]
        if action == "edit" and (row[1], row[10]) != (title, body):
            raise RecipeChanged("Issue text readback differs")
        if action == "state" and row[2] != desired:
            raise RecipeChanged("Issue state readback differs")
        return page
    except Exception as exc:
        raise WriteUnconfirmed() from exc
