"""Project setup using existing read and creation adapters; no implicit writes."""
from dataclasses import dataclass
from urllib.error import HTTPError

from .git_discovery import _github_get, _repo_path, create_github_repository
from .launchpad import Cancelled, _api_link, _text, public_session
from .project_overview import github_source_name
from .recipe_admin import CreateImport, CreateRecipe, _get_recipe, _options, create_import, create_recipe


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


def _reason(exc):
    status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
    return "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__


def inspect_project(account, plan, cancelled):
    _validate(plan)
    _check(cancelled)
    try:
        data = _public_repo(plan, cancelled)
        github = "Öffentlich bestätigt · Standardbranch: " + _text(data.get("default_branch"))
    except Cancelled:
        raise
    except HTTPError as exc:
        github = "Öffentlich nicht sichtbar (HTTP 404; Existenz nicht ausgeschlossen)" if exc.code == 404 else "Nicht bestätigt: " + _reason(exc)
    except Exception as exc:
        github = "Nicht bestätigt: " + _reason(exc)
    _check(cancelled)
    project = imported = recipe = "Nicht geprüft"
    options = None
    options_error = ""
    try:
        lp = public_session()
    except Exception as exc:
        _check(cancelled)
        return ProjectStatus(github, "Launchpad nicht erreichbar: " + _reason(exc), imported, recipe)
    repo = None
    for stage in ("project", "import", "recipe", "options"):
        _check(cancelled)
        try:
            if stage == "project":
                project = "Vorhanden: " + _text(lp.projects[plan.project].name)
            elif stage == "import":
                repo, _, imported = _import_state(lp, account, plan)
            elif stage == "recipe":
                entry = _get_recipe(lp.people[account], plan.recipe_name)
                if entry is None:
                    recipe = "Nicht vorhanden"
                elif repo is not None and entry.base_git_repository_link == repo.self_link:
                    recipe = "Vorhanden · Basisrepository bestätigt"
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
    return ProjectStatus(github, project, imported, recipe, options, options_error)


def recipe_template(account, plan):
    _validate(plan)
    return "# git-build-recipe format 0.4 deb-version {debupstream}-0~{revtime}\nlp:" + plan.path(account) + "\n"


def execute_project_step(account, target, cancelled):
    """One explicit operation, existing adapters own remote writes and readback."""
    plan, step, payload = target
    _validate(plan)
    _check(cancelled)
    if step == "repository":
        name, private = create_github_repository(plan.github_owner, plan.repository, payload, False, True, cancelled)
        return "GitHub-Repository bestätigt: " + name + (" (privat)" if private else " (öffentlich)")
    if step == "import":
        _public_repo(plan, cancelled)
        result = create_import(account, CreateImport(plan.project, plan.import_name, plan.clone_url), cancelled)
        return "Import-Ressource bestätigt: " + result.name + " · Review/Import-Erfolg separat prüfen."
    if step == "recipe":
        if not isinstance(payload, CreateRecipe) or payload.name != plan.recipe_name or payload.settings.daily:
            raise ValueError("Unexpected recipe request")
        _public_repo(plan, cancelled)
        repo, matches, _ = _import_state(public_session(), account, plan)
        if repo is None or not matches:
            raise ValueError("Launchpad import source not confirmed")
        _check(cancelled)
        link = create_recipe(account, payload, cancelled)
        return "Rezept bestätigt: " + link + " · Daily-Builds aus; kein Build angefordert."
    raise ValueError("Unknown setup step")
