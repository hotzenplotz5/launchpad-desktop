"""Project setup using existing read and creation adapters; no implicit writes."""
from base64 import b64decode
from dataclasses import dataclass
from urllib.error import HTTPError
from urllib.parse import quote

from .git_discovery import _github_get, _repo_path, _verified_token, create_github_repository
from .launchpad import Cancelled, WriteUnconfirmed, _api_link, _text, public_session
from .operations import _session, request_recipe_build
from .project_overview import github_source_name
from .recipe_admin import CreateImport, CreateRecipe, NameAlreadyUsed, _get_recipe, _options, _series_links, create_import, create_recipe
import re


@dataclass(frozen=True)
class ProjectPlan:
    github_owner: str
    repository: str
    project: str
    import_name: str
    recipe_name: str

    @property
    def full_name(self):
        return self.github_owner + "/" + self.repository

    @property
    def clone_url(self):
        return "https://github.com/" + self.full_name + ".git"

    def path(self, account):
        return f"~{account}/{self.project}/+git/{self.import_name}"


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _validate(plan):
    for value in (plan.github_owner, plan.repository, plan.project, plan.import_name, plan.recipe_name):
        if not value or any(c.isspace() or c in "/:?#\\" for c in value) or value in (".", ".."):
            raise ValueError("Invalid project identifier")
    if github_source_name(plan.clone_url).casefold() != plan.full_name.casefold():
        raise ValueError("Invalid GitHub repository name")


def _public_repo(plan, cancelled):
    data, _ = _github_get(_repo_path(plan.full_name), cancelled)
    if data.get("private") is not False or _text(data.get("full_name")).casefold() != plan.full_name.casefold():
        raise ValueError("Public GitHub repository identity not confirmed")
    return data


def _import_state(lp, account, plan):
    repo = lp.git_repositories.getByPath(path=plan.path(account))
    if repo is None:
        return None, False, "Nicht vorhanden"
    link = _api_link(repo.self_link)
    if not repo.code_import_link:
        return repo, False, "Vorhanden, aber kein Code-Import"
    entry = lp.load(_api_link(repo.code_import_link))
    actual = github_source_name(entry.url)
    matches = entry.git_repository_link == link and actual.casefold() == plan.full_name.casefold()
    status = ("Quelle bestätigt" if matches else "ABWEICHENDE / UNBESTÄTIGTE QUELLE")
    return repo, matches, (status + " · Review: " + _text(entry.review_status)
                           + " · letzter Erfolg: " + (_text(entry.date_last_successful) or "unbekannt"))


@dataclass(frozen=True)
class ProjectStatus:
    github: str
    project: str
    imported: str
    recipe: str
    options: object = None
    options_error: str = ""
    github_exists: bool = False
    github_public: bool = False
    project_exists: bool = False
    import_matches: bool = False
    recipe_matches: bool = False
    default_branch: str = ""
    recipe_link: str = ""
    recipe_target: str = ""
    recipe_text: str = ""
    recipe_daily: bool | None = None
    recipe_series: tuple[str, ...] = ()


def _reason(exc):
    status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
    return "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__


def _project_or_none(lp, name):
    try:
        return lp.projects[name]
    except KeyError:
        return None
    except Exception as exc:
        status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
        if str(status) == "404":
            return None
        raise


def create_project(account, plan, payload, cancelled, session_factory=None):
    """Documented devel projects.new_project; explicit public registration."""
    title, summary, description = (value.strip() for value in payload)
    if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", plan.project) or not title or not summary:
        raise ValueError("Launchpad project name, title and summary required")
    factory = _session(session_factory)
    failure = None
    _check(cancelled)
    with factory(account) as lp:
        if _project_or_none(lp, plan.project) is not None:
            raise NameAlreadyUsed()
        _check(cancelled)
        try:
            lp.projects.new_project(name=plan.project, display_name=title, title=title,
                                    summary=summary, description=description)
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            project = _project_or_none(lp, plan.project)
            if (project is not None and project.name == plan.project
                    and project.display_name == title and project.title == title
                    and project.summary == summary and _text(project.description) == description
                    and project.registrant_link == lp.me.self_link):
                return _api_link(project.self_link)
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure


def inspect_project(account, plan, cancelled):
    _validate(plan)
    _check(cancelled)
    github_exists = github_public = False
    branch = ""
    try:
        data = _public_repo(plan, cancelled)
        github_exists = github_public = True
        branch = _text(data.get("default_branch"))
        github = "Öffentlich bestätigt · Standardbranch: " + branch
    except Cancelled:
        raise
    except HTTPError as exc:
        github = "Öffentlich nicht sichtbar (HTTP 404; Existenz nicht ausgeschlossen)" if exc.code == 404 else "Nicht bestätigt: " + _reason(exc)
        if exc.code == 404:
            try:
                token = _verified_token(plan.github_owner, cancelled)
                data, _ = _github_get(_repo_path(plan.full_name), cancelled, token=token)
                if _text(data.get("full_name")).casefold() == plan.full_name.casefold():
                    github_exists = True
                    github_public = data.get("private") is False
                    branch = _text(data.get("default_branch"))
                    github = ("Öffentlich bestätigt" if github_public else "Privat bestätigt · anonymer Git-Import nicht verfügbar") + " · Standardbranch: " + branch
            except Cancelled:
                raise
            except Exception:
                pass  # Public 404 never proves absence; creation adapter checks authenticated identity.
    except Exception as exc:
        github = "Nicht bestätigt: " + _reason(exc)
    _check(cancelled)
    project = imported = recipe = "Nicht geprüft"
    if github_exists and not github_public:
        return ProjectStatus(github, project, imported, recipe,
                             github_exists=True, github_public=False, default_branch=branch)
    options = None
    options_error = ""
    project_exists = import_matches = recipe_matches = False
    recipe_link = recipe_target = recipe_text = ""
    recipe_daily = None
    recipe_series = ()
    try:
        lp = public_session()
    except Exception as exc:
        _check(cancelled)
        return ProjectStatus(github, "Launchpad nicht erreichbar: " + _reason(exc), imported, recipe,
                             github_exists=github_exists, github_public=github_public, default_branch=branch)
    repo = None
    for stage in ("project", "import", "recipe", "options"):
        _check(cancelled)
        try:
            if stage == "project":
                entry = _project_or_none(lp, plan.project)
                project_exists = entry is not None
                project = "Vorhanden: " + _text(entry.name) if project_exists else "Nicht vorhanden"
            elif stage == "import":
                repo, import_matches, imported = _import_state(lp, account, plan)
                if repo is not None and import_matches:
                    branch = _text(getattr(repo, "default_branch", "")) or branch
            elif stage == "recipe":
                entry = _get_recipe(lp.people[account], plan.recipe_name)
                if entry is None:
                    recipe = "Nicht vorhanden"
                elif repo is not None and entry.base_git_repository_link == repo.self_link:
                    recipe = "Vorhanden · Basisrepository bestätigt"
                    recipe_matches = import_matches
                    recipe_link = _text(getattr(entry, "self_link", ""))
                    recipe_target = _text(getattr(entry, "daily_build_archive_link", ""))
                    recipe_text = _text(getattr(entry, "recipe_text", ""))
                    recipe_daily = getattr(entry, "build_daily", None)
                    recipe_series = _series_links(getattr(entry, "distroseries", ()))
                else:
                    recipe = "Vorhanden · Basisrepository nicht bestätigt"
            else:
                options = _options(lp, account, cancelled)
        except Cancelled:
            raise
        except Exception as exc:
            message = "Nicht bestätigt: " + _reason(exc)
            if stage == "project":
                project = message
            elif stage == "import":
                imported = message
            elif stage == "recipe":
                recipe = message
            else:
                options_error = message
    _check(cancelled)
    return ProjectStatus(github, project, imported, recipe, options, options_error,
                         github_exists, github_public, project_exists, import_matches,
                         recipe_matches, branch, recipe_link, recipe_target,
                         recipe_text, recipe_daily, recipe_series)


def recipe_template(account, plan, branch="", version="{debupstream}-0~{revtime}",
                    packaging_ref="", packaging_source=""):
    _validate(plan)
    if not version or any(any(c.isspace() for c in value) for value in
                          (branch, version, packaging_ref, packaging_source)):
        raise ValueError("Recipe template fields must be single tokens")
    source = "lp:" + plan.path(account)
    text = "# git-build-recipe format 0.4 deb-version " + version + "\n"
    text += source + (" " + branch if branch else "") + "\n"
    if packaging_ref or packaging_source:
        text += "nest-part packaging " + (packaging_source or source) + " debian debian"
        text += (" " + packaging_ref if packaging_ref else "") + "\n"
    return text


def execute_project_step(account, target, cancelled):
    """One explicit operation, existing adapters own remote writes and readback."""
    plan, step, payload = target
    _validate(plan)
    _check(cancelled)
    if step == "repository":
        description, visibility, auto_init = (payload, False, True) if isinstance(payload, str) else payload
        name, private = create_github_repository(plan.github_owner, plan.repository, description, visibility, auto_init, cancelled)
        return "GitHub-Repository bestätigt: " + name + (" (privat)" if private else " (öffentlich)")
    if step == "project":
        link = create_project(account, plan, payload, cancelled)
        return "Launchpad-Projekt bestätigt: " + link
    if step == "import":
        _public_repo(plan, cancelled)
        result = create_import(account, CreateImport(plan.project, plan.import_name, plan.clone_url), cancelled)
        from .repository_links import invalidate_recipe_matches
        invalidate_recipe_matches(account)
        return "Import-Ressource bestätigt: " + result.name + " · Review/Import-Erfolg separat prüfen."
    if step == "recipe":
        if not isinstance(payload, CreateRecipe) or payload.name != plan.recipe_name:
            raise ValueError("Unexpected recipe request")
        if payload.settings.daily and (not payload.target or not payload.settings.series):
            raise ValueError("Daily-Builds require an explicit target and series")
        _public_repo(plan, cancelled)
        repo, matches, _ = _import_state(public_session(), account, plan)
        if repo is None or not matches:
            raise ValueError("Launchpad import source not confirmed")
        _check(cancelled)
        link = create_recipe(account, payload, cancelled)
        from .repository_links import invalidate_recipe_matches
        invalidate_recipe_matches(account)
        return "Rezept bestätigt: " + link + (" · Daily-Builds aktiv" if payload.settings.daily else " · Daily-Builds aus") + "; kein manueller Build angefordert."
    if step == "build":
        _public_repo(plan, cancelled)
        lp = public_session()
        repo, matches, _ = _import_state(lp, account, plan)
        recipe = _get_recipe(lp.people[account], plan.recipe_name)
        if not matches or repo is None or recipe is None or recipe.base_git_repository_link != repo.self_link:
            raise ValueError("Recipe and import source not confirmed")
        archive, series = payload
        if not archive or not series:
            raise ValueError("Build target and Ubuntu series required")
        link, state = request_recipe_build(account, (recipe.self_link, archive, series), cancelled)
        return "Build angefordert: " + link + " · " + state
    raise ValueError("Unknown setup step")


@dataclass(frozen=True)
class PackagingSource:
    github: str
    branch: str
    head: str
    package: str
    version: str
    issues: tuple[str, ...]

    @property
    def ready(self):
        return not self.issues and bool(self.package and self.version)


def inspect_packaging_source(plan, branch, cancelled):
    """Read only the selected public GitHub branch and its three Debian files.

    Pin the contents reads to one observed commit, not a moving branch.
    A positive result is packaging evidence, not proof that a build succeeds.
    """
    _validate(plan)
    data = _public_repo(plan, cancelled)
    branch = branch or _text(data.get("default_branch"))
    if not branch or any(c.isspace() for c in branch):
        raise ValueError("GitHub-Quellbranch fehlt oder ist ungültig.")
    path = _repo_path(plan.full_name)
    ref, _ = _github_get(path + "/branches/" + quote(branch, safe=""), cancelled)
    head = _text((ref.get("commit") or {}).get("sha"))
    if ref.get("name") != branch or not re.fullmatch(r"[a-fA-F0-9]{40}", head):
        raise ValueError("GitHub-Branch oder Commit nicht bestätigt.")
    files = {}
    issues = []
    for name in ("control", "changelog", "rules"):
        _check(cancelled)
        try:
            item, _ = _github_get(path + "/contents/debian/" + name, cancelled, {"ref": head})
        except HTTPError as exc:
            if exc.code != 404:
                raise
            issues.append("debian/" + name + " fehlt im gewählten Quellbranch.")
            continue
        if (not isinstance(item, dict) or item.get("type") != "file"
                or item.get("path") != "debian/" + name or item.get("encoding") != "base64"):
            issues.append("debian/" + name + " konnte nicht als Datei bestätigt werden.")
            continue
        try:
            raw = b64decode("".join(item["content"].split()), validate=True)
            if not raw or len(raw) != item.get("size"):
                raise ValueError("File size mismatch")
            files[name] = raw.decode("utf-8")
        except (KeyError, TypeError, ValueError):
            issues.append("debian/" + name + " ist leer oder nicht lesbar.")
    package = version = ""
    if "control" in files:
        names = re.findall(r"^Source:[ \t]*([a-z0-9][a-z0-9+.-]+)[ \t]*\r?$",
                           files["control"], re.MULTILINE)
        if len(names) == 1:
            package = names[0]
        else:
            issues.append("Debian-Quellpaketname in debian/control nicht eindeutig.")
    if "changelog" in files:
        match = re.match(r"^([a-z0-9][a-z0-9+.-]+) \(([^()\s]+)\)[ \t]+\S+;", files["changelog"])
        if match and package and match.group(1) == package:
            version = match.group(2)
        else:
            issues.append("debian/changelog stimmt nicht eindeutig mit dem Quellpaket überein.")
    if "rules" in files and not files["rules"].strip():
        issues.append("debian/rules ist leer.")
    _check(cancelled)
    return PackagingSource(plan.full_name, branch, head.lower(), package, version, tuple(issues))


@dataclass(frozen=True)
class PackagingImport:
    state: str
    repository: str = ""
    imported_head: str = ""


def observe_packaging_import(account, plan, source, cancelled):
    """Confirm import identity, successful import and selected exact Git ref."""
    _validate(plan)
    if source.github.casefold() != plan.full_name.casefold() or not source.ready:
        raise ValueError("Packaging source does not match the confirmed plan")
    _check(cancelled)
    lp = public_session()
    repo, matches, _ = _import_state(lp, account, plan)
    if repo is None:
        return PackagingImport("missing")
    link = _api_link(repo.self_link)
    if not matches:
        return PackagingImport("conflict", link)
    entry = lp.load(_api_link(repo.code_import_link))
    if entry.review_status != "Reviewed" or not entry.date_last_successful:
        return PackagingImport("waiting", link)
    _check(cancelled)
    ref = repo.getRefByPath(path="refs/heads/" + source.branch)
    imported = _text(getattr(ref, "commit_sha1", "")).lower()
    _check(cancelled)
    return PackagingImport("ready" if imported == source.head else "waiting", link, imported)
