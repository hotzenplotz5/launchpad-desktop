"""Project setup using existing read and creation adapters; no implicit writes."""
from base64 import b64decode
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from urllib.error import HTTPError
from urllib.parse import quote

from .git_discovery import _github_get, _repo_path, _verified_token, create_github_repository
from .launchpad import Cancelled, WriteUnconfirmed, _api_link, _text, public_session
from .operations import _session, request_recipe_build
from .project_overview import github_source_name
from .recipe_admin import CreateImport, CreateRecipe, RecipeSettings, NameAlreadyUsed, _settings, _get_recipe, _options, _series_links, create_import, create_recipe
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


class PackageSetupValidation(ValueError):
    """A local, user-correctable packaging-plan diagnostic."""


class PackagingTemplateResult(PackageSetupValidation):
    def __init__(self, message, result, source):
        super().__init__(message)
        self.result = result
        self.source = source


def _setup_public_repo(plan, cancelled):
    try:
        return _public_repo(plan, cancelled)
    except HTTPError as exc:
        if exc.code == 404:
            raise PackageSetupValidation("GitHub-Quelle öffentlich nicht erreichbar (HTTP 404). Private Repositories können nicht anonym importiert werden.") from exc
        raise
    except ValueError as exc:
        raise PackageSetupValidation("Öffentliche GitHub-Identität nicht bestätigt. Private Quellen werden nicht automatisch importiert.") from exc


@dataclass(frozen=True)
class PackagingSource:
    github: str
    branch: str
    head: str
    package: str
    version: str
    issues: tuple[str, ...]
    packaging_github: str = ""
    packaging_branch: str = ""
    packaging_head: str = ""

    @property
    def ready(self):
        return not self.issues and bool(self.package and self.version)


def inspect_packaging_source(plan, branch, cancelled, *, packaging_plan=None, packaging_branch=""):
    """Read only the selected public GitHub branch and its three Debian files.

    Pin the contents reads to one observed commit, not a moving branch.
    A positive result is packaging evidence, not proof that a build succeeds.
    """
    _validate(plan)
    data = _setup_public_repo(plan, cancelled)
    branch = branch or _text(data.get("default_branch"))
    if not branch or any(c.isspace() for c in branch):
        raise PackageSetupValidation("GitHub-Quellbranch fehlt oder ist ungültig.")
    path = _repo_path(plan.full_name)
    ref, _ = _github_get(path + "/branches/" + quote(branch, safe=""), cancelled)
    head = _text((ref.get("commit") or {}).get("sha"))
    if ref.get("name") != branch or not re.fullmatch(r"[a-fA-F0-9]{40}", head):
        raise PackageSetupValidation("GitHub-Branch oder Commit nicht bestätigt.")
    source_head = head.lower()
    packaging_github = packaging_head = ""
    if packaging_plan is not None or packaging_branch:
        provider = packaging_plan or plan
        _validate(provider)
        metadata = _setup_public_repo(provider, cancelled) if provider.full_name.casefold() != plan.full_name.casefold() else data
        packaging_branch = packaging_branch or _text(metadata.get("default_branch"))
        if not packaging_branch or any(ch.isspace() for ch in packaging_branch):
            raise PackageSetupValidation("Packaging-Branch fehlt oder ist ungültig.")
        path = _repo_path(provider.full_name)
        ref, _ = _github_get(path + "/branches/" + quote(packaging_branch, safe=""), cancelled)
        head = _text((ref.get("commit") or {}).get("sha"))
        if ref.get("name") != packaging_branch or not re.fullmatch(r"[a-fA-F0-9]{40}", head):
            raise PackageSetupValidation("Packaging-Branch oder Commit nicht bestätigt.")
        packaging_github, packaging_head = provider.full_name, head.lower()
        # nest-part needs an absent target directory in the base checkout.
        # Do not silently overwrite an existing or ambiguous debian/ tree.
        if provider.full_name.casefold() != plan.full_name.casefold() or packaging_branch != branch:
            try:
                _github_get(_repo_path(plan.full_name) + "/contents/debian", cancelled, {"ref": source_head})
            except HTTPError as exc:
                if exc.code != 404:
                    raise
            else:
                raise PackageSetupValidation("Der Quellbranch enthält bereits debian/. Bitte direkte Paketierung verwenden oder einen eindeutigen Quellbranch wählen.")
        else:
            packaging_github = packaging_branch = packaging_head = ""
    files = {}
    issues = []
    for name in ("control", "changelog", "rules"):
        _check(cancelled)
        try:
            item, _ = _github_get(path + "/contents/debian/" + name, cancelled, {"ref": head})
        except HTTPError as exc:
            if exc.code != 404:
                raise
            issues.append("debian/" + name + " fehlt im gewählten Quell-/Packaging-Branch.")
            continue
        if (not isinstance(item, dict) or item.get("type") != "file"
                or item.get("path") != "debian/" + name or item.get("encoding") != "base64"):
            issues.append("debian/" + name + " konnte nicht als Datei bestätigt werden.")
            continue
        try:
            raw = b64decode("".join(item["content"].split()), validate=True)
            if not raw or len(raw) != item.get("size"):
                raise PackageSetupValidation("File size mismatch")
            files[name] = raw.decode("utf-8")
        except (KeyError, TypeError, ValueError):
            issues.append("debian/" + name + " ist leer oder nicht lesbar.")
    package, version = packaging_identity(files, issues)
    _check(cancelled)
    return PackagingSource(plan.full_name, branch, source_head, package, version, tuple(issues),
                           packaging_github, packaging_branch, packaging_head)


def packaging_identity(files, issues):
    """Shared Debian control/changelog/rules identity validation."""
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
    return package, version


@dataclass(frozen=True)
class PackagingImport:
    state: str
    repository: str = ""
    imported_head: str = ""


def observe_packaging_import(account, plan, source, cancelled):
    """Confirm import identity, successful import and selected exact Git ref."""
    _validate(plan)
    if source.github.casefold() != plan.full_name.casefold() or not source.ready:
        raise PackageSetupValidation("Packaging source does not match the confirmed plan")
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
    try:
        ref = repo.getRefByPath(path="refs/heads/" + source.branch)
    except Exception as exc:
        if _reason(exc) != "HTTP 404":
            raise
        ref = None
    imported = _text(getattr(ref, "commit_sha1", "")).lower()
    _check(cancelled)
    return PackagingImport("ready" if imported == source.head else "waiting", link, imported)


@dataclass(frozen=True)
class PackageSetupPlan:
    account: str
    project: ProjectPlan
    source: PackagingSource
    project_payload: tuple[str, str, str]
    project_link: str
    import_link: str
    recipe_link: str
    recipe: CreateRecipe
    archive_name: str
    series_names: tuple[tuple[str, str], ...]
    first_build: bool
    packaging_project: ProjectPlan | None = None
    packaging_import_link: str = ""

    @property
    def job_id(self):
        payload = asdict(self)
        # Keep identifiers of pre-existing direct-packaging journal entries.
        if not self.source.packaging_github:
            for key in ("packaging_github", "packaging_branch", "packaging_head"):
                payload["source"].pop(key)
        if self.packaging_project is None:
            payload.pop("packaging_project")
            payload.pop("packaging_import_link")
        return sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    @classmethod
    def from_payload(cls, payload):
        data = dict(payload)
        data["project"] = ProjectPlan(**data["project"])
        source = dict(data["source"])
        source["issues"] = tuple(source["issues"])
        data["source"] = PackagingSource(**source)
        recipe = dict(data["recipe"])
        settings = dict(recipe["settings"])
        settings["series"] = tuple(settings["series"])
        recipe["settings"] = RecipeSettings(**settings)
        data["recipe"] = CreateRecipe(**recipe)
        data["project_payload"] = tuple(data["project_payload"])
        data["series_names"] = tuple(tuple(item) for item in data["series_names"])
        if data.get("packaging_project"):
            data["packaging_project"] = ProjectPlan(**data["packaging_project"])
        return cls(**data)


def _same_recipe(entry, person, imported, desired):
    return (entry is not None and bool(imported)
            and entry.owner_link == person.self_link
            and entry.base_git_repository_link == imported
            and entry.recipe_text == desired.text
            and _settings(entry) == desired.settings
            and _text(entry.daily_build_archive_link) == desired.target)


def review_package_setup(account, plan, branch, version, project_payload,
                         description, target, series, daily, first_build, cancelled, *, packaging=None, template_owners=None, prepared_source=None):
    """Prepare a concrete plan; this function never performs a remote write."""
    packaging_plan = None
    packaging_branch = ""
    if packaging:
        github, packaging_branch, import_name = (v.strip() for v in packaging)
        if github and github.casefold() != plan.full_name.casefold():
            if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", github):
                raise PackageSetupValidation("Packaging-Repository als owner/repository angeben.")
            owner, repository = github.split("/", 1)
            packaging_plan = ProjectPlan(owner, repository, plan.project,
                                         import_name or plan.import_name + "-packaging", plan.recipe_name)
            _validate(packaging_plan)
            if packaging_plan.import_name.casefold() == plan.import_name.casefold():
                raise PackageSetupValidation("Quell- und Packaging-Import benötigen unterschiedliche Namen.")
        elif github and not packaging_branch:
            raise PackageSetupValidation("Separaten Packaging-Branch auswählen.")
        if packaging_plan is None and not packaging_branch and import_name:
            raise PackageSetupValidation("Separaten Packaging-Branch oder Repository auswählen.")
    if prepared_source is not None:
        provider = packaging_plan or plan
        separate = bool(packaging_plan or (packaging_branch and packaging_branch != branch))
        if (prepared_source.github != plan.full_name or prepared_source.branch != branch or not prepared_source.ready
                or (separate and (prepared_source.packaging_github != provider.full_name
                    or (packaging_branch and prepared_source.packaging_branch != packaging_branch)
                    or not prepared_source.packaging_head or not prepared_source.packaging_branch))
                or (not separate and prepared_source.packaging_github)):
            raise PackageSetupValidation("Paketierungsentwurf stimmt nicht mit der gewählten Quelle überein.")
        source = prepared_source
    else:
        source = (inspect_packaging_source(plan, branch, cancelled, packaging_plan=packaging_plan,
                                           packaging_branch=packaging_branch)
                  if packaging_plan is not None or packaging_branch else inspect_packaging_source(plan, branch, cancelled))
    if not source.ready:
        message = "\n".join(source.issues)
        if (not packaging_plan and not packaging_branch) or template_owners is not None:
            from .packaging_templates import search_templates, template_summary
            candidate_name = source.package or plan.repository
            result = search_templates(candidate_name, series, cancelled, owners=template_owners,
                                      github=source.github, target_archive=target)
            if template_owners is not None:
                raise PackagingTemplateResult(message, result, source)
            message += "\n\n" + template_summary(result)
        raise PackageSetupValidation(message + "\nBitte Packaging-Branch/-Repository auswählen oder debian/ in GitHub ergänzen; es wurde nichts verändert.")
    lp = public_session()
    person = lp.people[account]
    options = _options(lp, account, cancelled)
    target = _api_link(target)
    archive = next((a for a in options.archives if a.link == target), None)
    if archive is None:
        raise PackageSetupValidation("Ziel-PPA nicht bestätigt.")
    selected = _series_links(series)
    series_names = tuple((item.link, item.name) for item in options.series if item.link in selected)
    if not selected or {link for link, _ in series_names} != set(selected):
        raise PackageSetupValidation("Ubuntu-Serien nicht bestätigt.")
    desired = CreateRecipe(plan.recipe_name, recipe_template(account, plan, source.branch, version,
                           source.packaging_branch, "lp:" + packaging_plan.path(account) if packaging_plan else ""),
                           target, RecipeSettings(description, bool(daily), selected))
    project = _project_or_none(lp, plan.project)
    project_link = _api_link(project.self_link) if project is not None else ""
    payload = tuple(value.strip() for value in project_payload)
    if not project_link and (len(payload) != 3 or not payload[0] or not payload[1]
                             or not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", plan.project)):
        raise PackageSetupValidation("Für das neue Launchpad-Projekt Name, Titel und Kurzbeschreibung angeben.")
    imported, matches, _ = _import_state(lp, account, plan)
    if imported is not None and not matches:
        raise PackageSetupValidation("Vorhandener Git-Import hat eine andere Quelle.")
    import_link = _api_link(imported.self_link) if imported is not None else ""
    packaging_import_link = ""
    if packaging_plan:
        packaging_repo, matches, _ = _import_state(lp, account, packaging_plan)
        if packaging_repo is not None:
            if not matches:
                raise PackageSetupValidation("Vorhandener Packaging-Import hat eine andere Quelle.")
            packaging_import_link = _api_link(packaging_repo.self_link)
    recipe = _get_recipe(person, plan.recipe_name)
    if recipe is not None and not _same_recipe(recipe, person, import_link, desired):
        raise PackageSetupValidation("Vorhandenes Rezept weicht vom Plan ab. Bitte vorhandenes Rezept prüfen.")
    recipe_link = _api_link(recipe.self_link) if recipe is not None else ""
    _check(cancelled)
    return PackageSetupPlan(account, plan, source, payload, project_link, import_link,
                            recipe_link, desired, archive.name, series_names, bool(first_build),
                            packaging_plan, packaging_import_link)


@dataclass(frozen=True)
class PackageSetupProgress:
    job_id: str
    state: str
    message: str
    steps: tuple[tuple[str, str, str], ...]


def confirm_package_setup(account, plan, cache, cancelled):
    """Called only after the client has presented and confirmed this exact plan."""
    _check(cancelled)
    if account.casefold() != plan.account.casefold() or not plan.source.ready:
        raise PackageSetupValidation("Paketierungsplan gehört nicht zum gewählten Konto.")
    if cache is None:
        raise PackageSetupValidation("Paketierungsauftrag kann nicht gespeichert werden.")
    return start_package_setup(account, plan, cache, cancelled)


def advance_package_setup(account, job_id, cache, cancelled, *, actor=""):
    """One bounded worker pass; all writes use existing adapters.

    The journal claims a step before its first POST. A subsequent pass only
    reads back an uncertain step; it never replays a possibly accepted POST.
    """
    _check(cancelled)
    record = cache.load_package_setup(account, job_id)
    if record is None:
        raise PackageSetupValidation("Kein bestätigter Paketierungsauftrag für dieses Konto.")
    if record["plan"].get("kind") == "sync-commit":
        from .packaging_draft import sync_commit_progress
        return sync_commit_progress(account, job_id, record)
    if record["plan"].get("kind") == "sync-build":
        from .packaging_draft import advance_sync_job
        return advance_sync_job(account, job_id, record, cache, cancelled)
    if record["plan"].get("kind") == "repair-build":
        from .repair_tracking import advance_durable_repair
        return advance_durable_repair(account, actor, job_id, record, cache, cancelled)
    setup = PackageSetupPlan.from_payload(record["plan"])
    if setup.job_id != job_id or setup.account.casefold() != account.casefold():
        raise PackageSetupValidation("Paketierungsauftrag stimmt nicht mit seiner Identität überein.")
    plan = setup.project

    def snapshot(state, message):
        return _setup_progress(record, job_id, state, message)

    def remember(step, state, link="", remote_state=""):
        nonlocal record
        receipt = {"state": state, "link": link}
        if remote_state:
            receipt["remote_state"] = remote_state
        if record["steps"].get(step) == receipt:
            return
        desired = dict(record, steps=dict(record["steps"], **{step: receipt}))
        cache.update_package_setup(account, job_id, record, desired)
        record = desired

    def can_write(step):
        nonlocal record
        _check(cancelled)
        if step in record["steps"]:
            return False
        claimed = cache.claim_package_setup_step(account, job_id, record, step)
        if claimed is None:
            return False
        record = claimed
        return True

    if record.get("cancelled"):
        return snapshot("cancelled", "Paketierungsauftrag angehalten.")
    if record.get("complete"):
        return snapshot("complete", "Paketierungsauftrag abgeschlossen; Paketstatus separat prüfen.")

    # The reviewed source commit is evidence for the selected packaging. A
    # changed branch must be reviewed again rather than silently approved.
    _setup_public_repo(plan, cancelled)
    response, _ = _github_get(_repo_path(plan.full_name) + "/branches/" +
                              quote(setup.source.branch, safe=""), cancelled)
    if (response.get("name") != setup.source.branch or
            _text((response.get("commit") or {}).get("sha")).lower() != setup.source.head):
        return snapshot("conflict", "GitHub-Quellbranch hat sich geändert. Paketierungsplan erneut prüfen.")

    packaging_source = None
    if setup.source.packaging_github:
        packaging_plan = setup.packaging_project or plan
        _setup_public_repo(packaging_plan, cancelled)
        ref, _ = _github_get(_repo_path(packaging_plan.full_name) + "/branches/" +
                             quote(setup.source.packaging_branch, safe=""), cancelled)
        if (ref.get("name") != setup.source.packaging_branch or
                _text((ref.get("commit") or {}).get("sha")).lower() != setup.source.packaging_head):
            return snapshot("conflict", "Packaging-Branch hat sich geändert. Paketierungsplan erneut prüfen.")
        packaging_source = replace(setup.source, github=packaging_plan.full_name,
                                   branch=setup.source.packaging_branch, head=setup.source.packaging_head)

    lp = public_session()
    person = lp.people[account]
    project = _project_or_none(lp, plan.project)
    if project is None:
        if setup.project_link:
            return snapshot("conflict", "Bestätigtes Launchpad-Projekt fehlt.")
        if not can_write("project"):
            return snapshot("unconfirmed", "Projektanlage unbestätigt; zuerst Remote-Zustand klären.")
        try:
            link = create_project(account, plan, setup.project_payload, cancelled)
        except (NameAlreadyUsed, WriteUnconfirmed):
            return snapshot("unconfirmed", "Projektanlage noch nicht bestätigt.")
        remember("project", "confirmed", link)
        # Re-read with a new session; creation adapters also confirm their result.
        lp = public_session()
        person = lp.people[account]
        project = _project_or_none(lp, plan.project)
        if project is None:
            return snapshot("waiting", "Launchpad-Projekt noch nicht lesbar.")
    project_link = _api_link(project.self_link)
    if setup.project_link and project_link != setup.project_link:
        return snapshot("conflict", "Launchpad-Projektidentität geändert.")
    if not setup.project_link:
        title, summary, description = setup.project_payload
        if (project.display_name, project.title, project.summary, _text(project.description),
                project.registrant_link) != (title, title, summary, description, person.self_link):
            return snapshot("conflict", "Neu beobachtetes Launchpad-Projekt weicht vom Plan ab.")
    remember("project", "confirmed", project_link)

    def ensure_import(step, source_plan, source, expected):
        observed = observe_packaging_import(account, source_plan, source, cancelled)
        if observed.state == "missing":
            if expected:
                return observed, snapshot("conflict", "Bestätigter Git-Import fehlt: " + source_plan.import_name)
            if not can_write(step):
                return observed, snapshot("unconfirmed", "Git-Importanlage unbestätigt: " + source_plan.import_name)
            try:
                result = create_import(account, CreateImport(source_plan.project, source_plan.import_name,
                                                             source_plan.clone_url), cancelled)
            except (NameAlreadyUsed, WriteUnconfirmed):
                return observed, snapshot("unconfirmed", "Git-Importanlage noch nicht bestätigt: " + source_plan.import_name)
            remember(step, "confirmed", _api_link(result.repository))
            from .repository_links import invalidate_recipe_matches
            invalidate_recipe_matches(account)
            return observed, snapshot("waiting", "Git-Import angelegt; warte auf Branch: " + source.branch)
        if observed.state == "conflict" or (expected and expected != observed.repository):
            return observed, snapshot("conflict", "Git-Import stimmt nicht mit dem bestätigten Plan überein: " + source_plan.import_name)
        remember(step, "confirmed", observed.repository)
        if observed.state != "ready":
            return observed, snapshot("waiting", "Git-Import noch nicht abgeschlossen; warte auf Branch: " + source.branch)
        remember(step + "_ref", "confirmed", observed.repository)
        return observed, None

    observed, progress = ensure_import("import", plan, setup.source, setup.import_link)
    if progress is not None:
        return progress
    if packaging_source is not None:
        if setup.packaging_project:
            _, progress = ensure_import("packaging_import", setup.packaging_project,
                                        packaging_source, setup.packaging_import_link)
            if progress is not None:
                return progress
        else:
            packaging_observed = observe_packaging_import(account, plan, packaging_source, cancelled)
            if packaging_observed.state == "conflict" or packaging_observed.repository != observed.repository:
                return snapshot("conflict", "Packaging-Branch gehört nicht zum bestätigten Import.")
            if packaging_observed.state != "ready":
                return snapshot("waiting", "Warte auf importierten Packaging-Branch: " + packaging_source.branch)
            remember("packaging_ref", "confirmed", packaging_observed.repository)

    lp = public_session()
    person = lp.people[account]
    entry = _get_recipe(person, plan.recipe_name)
    if entry is None:
        if setup.recipe_link:
            return snapshot("conflict", "Bestätigtes Rezept fehlt.")
        if not can_write("recipe"):
            return snapshot("unconfirmed", "Rezeptanlage unbestätigt; kein erneuter Schreibversuch.")
        try:
            link = create_recipe(account, setup.recipe, cancelled)
        except (NameAlreadyUsed, WriteUnconfirmed):
            return snapshot("unconfirmed", "Rezeptanlage noch nicht bestätigt.")
        remember("recipe", "confirmed", _api_link(link))
        from .repository_links import invalidate_recipe_matches
        invalidate_recipe_matches(account)
        lp = public_session()
        person = lp.people[account]
        entry = _get_recipe(person, plan.recipe_name)
        if entry is None:
            return snapshot("waiting", "Rezept erstellt; warte auf lesbaren Remote-Zustand.")
    if not _same_recipe(entry, person, observed.repository, setup.recipe):
        return snapshot("conflict", "Vorhandenes Rezept weicht von bestätigtem Rezepttext, PPA oder Serien ab.")
    recipe_link = _api_link(entry.self_link)
    if setup.recipe_link and setup.recipe_link != recipe_link:
        return snapshot("conflict", "Rezeptidentität geändert.")
    remember("recipe", "confirmed", recipe_link)
    from .repository_links import invalidate_recipe_matches
    invalidate_recipe_matches(account)

    if setup.first_build:
        archive = person.getPPAByName(name=setup.archive_name)
        if archive.self_link != setup.recipe.target:
            return snapshot("conflict", "Ziel-PPA-Identität geändert.")
        pending = tuple(entry.pending_builds[:51])
        completed = tuple(entry.completed_builds[:51])
        for series_link, series_name in setup.series_names:
            _check(cancelled)
            step = "build:" + series_name
            if record["steps"].get(step, {}).get("state") in ("accepted", "observed"):
                continue
            series = lp.distributions["ubuntu"].getSeries(name_or_version=series_name)
            if series.self_link != series_link:
                return snapshot("conflict", "Ubuntu-Serie geändert: " + series_name)
            existing = next((build for build in (*pending, *completed)
                             if build.archive_link == setup.recipe.target and
                             build.distro_series_link == series_link and build.pocket == "Release"), None)
            if existing is not None:
                # A daily or previous build satisfies the initial-build request.
                # It is an observed build, not a claim that this job submitted it.
                remember(step, "observed", _api_link(existing.self_link), _text(existing.buildstate))
                continue
            if len(pending) > 50 or len(completed) > 50:
                return snapshot("unconfirmed", "Buildbestand nicht vollständig geprüft: " + series_name)
            if not can_write(step):
                return snapshot("unconfirmed", "Buildanforderung unbestätigt: " + series_name)
            try:
                link, state = request_recipe_build(account, (recipe_link, setup.archive_name, series_name),
                                                   cancelled, target_owner=account,
                                                   expected_archive=setup.recipe.target)
            except WriteUnconfirmed:
                return snapshot("unconfirmed", "Buildanforderung noch nicht bestätigt: " + series_name)
            remember(step, "accepted", _api_link(link), _text(state))
    desired = dict(record, complete=True)
    cache.update_package_setup(account, job_id, record, desired)
    record = desired
    return snapshot("complete", "Rezept und Zielkonfiguration bestätigt; Build und Veröffentlichung separat prüfen.")


@dataclass(frozen=True)
class PackageSetupChoices:
    default_branch: str
    branches: tuple[str, ...]
    has_more: bool
    options: object


def package_setup_choices(account, plan, cancelled, offset=0):
    """Only the chosen repository and current Launchpad account."""
    from .git_discovery import github_branches
    _validate(plan)
    data = _setup_public_repo(plan, cancelled)
    page = github_branches(plan.full_name, offset, cancelled)
    default = _text(data.get("default_branch"))
    return PackageSetupChoices(default, tuple(row.cells[0] for row in page.rows),
                               page.has_next, _options(public_session(), account, cancelled))


def package_setup_summary(setup):
    """Shared, exact pre-confirmation presentation; no provider calls."""
    p, s = setup.project, setup.source
    return "\n".join((
        "GitHub: " + s.github + " · " + s.branch + " @ " + s.head,
        "Debian: " + s.package + " (" + s.version + ")",
        ("Packaging: " + s.packaging_github + " · " + s.packaging_branch + " @ " + s.packaging_head
         if s.packaging_github else "Packaging: debian/ im Quellbranch"),
        ("Packaging-Import: " + setup.packaging_project.path(setup.account) +
         (" · übernehmen: " + setup.packaging_import_link if setup.packaging_import_link else
          " · erstellen, Quelle: " + setup.packaging_project.clone_url)
         if setup.packaging_project else "Kein zusätzlicher Git-Import"),
        "Launchpad: ~" + setup.account,
        "Projekt: " + p.project + (" · übernehmen: " + setup.project_link if setup.project_link
                                   else " · erstellen: " + " / ".join(setup.project_payload)),
        "Git-Import: " + p.path(setup.account) + (" · übernehmen: " + setup.import_link
                                                  if setup.import_link else " · erstellen, Quelle: " + p.clone_url),
        "Rezept: " + p.recipe_name + (" · übernehmen: " + setup.recipe_link if setup.recipe_link else " · erstellen"),
        "Ziel-PPA: " + setup.recipe.target,
        "Ubuntu: " + ", ".join(name for _, name in setup.series_names),
        "Daily: " + ("Ja" if setup.recipe.settings.daily else "Nein"),
        "Erste Builds: " + ("Ja, pro Serie (Release)" if setup.first_build else "Nein"),
        "Beschreibung: " + setup.recipe.settings.description,
        setup.recipe.text,
        "Keine GitHub-Änderungen. Keine Löschungen. Build-Erfolg und Veröffentlichung separat prüfen.",
    ))


@dataclass(frozen=True)
class PackageSetupJob:
    github: str
    branch: str
    archive: str
    progress: PackageSetupProgress
    sync_recipe: str = ""
    sync_build: str = ""
    sync_series: str = ""
    sync_imports: tuple = ()
    sync_text: str = ""
    repair_receipt: object = None
    repair_actor: str = ""
    repair_phase: str = ""
    repair_signature: str = ""
    sync_commit: tuple = ()


def _setup_progress(record, job_id, state, message):
    if record["plan"].get("kind") == "sync-commit":
        from .packaging_draft import sync_commit_progress
        return sync_commit_progress(record["plan"]["account"], job_id, record)
    if record["plan"].get("kind") == "sync-build":
        from .packaging_draft import sync_job_progress
        return sync_job_progress(record, job_id, state, message)
    if record["plan"].get("kind") == "repair-build":
        from .repair_tracking import durable_repair_progress
        return durable_repair_progress(record, job_id, state, message)
    setup = PackageSetupPlan.from_payload(record["plan"])
    expected = ["project", "import", "import_ref"]
    if setup.packaging_project:
        expected += ["packaging_import", "packaging_import_ref"]
    elif setup.source.packaging_github:
        expected.append("packaging_ref")
    expected.append("recipe")
    if setup.first_build:
        expected += ["build:" + name for _, name in setup.series_names]
    steps = record["steps"]
    return PackageSetupProgress(job_id, state, message, tuple(
        (key, steps.get(key, {}).get("state", "pending") +
         (" · " + steps[key]["remote_state"] if steps.get(key, {}).get("remote_state") else ""),
         steps.get(key, {}).get("link", "")) for key in expected))


def package_setup_jobs(account, cache):
    """Local journal projection; not a remote inventory."""
    result = []
    for job_id, record in cache.list_package_setups(account):
        if record["plan"].get("kind") == "sync-commit":
            from .packaging_draft import sync_commit_context, sync_commit_progress
            try:
                draft, sha = sync_commit_context(account, job_id, record)
            except (ValueError, KeyError, TypeError):
                continue
            result.append(PackageSetupJob(draft.repository, draft.branch, draft.sync_target,
                sync_commit_progress(account, job_id, record), sync_commit=(draft, sha)))
            continue
        if record["plan"].get("kind") == "repair-build":
            from .repair_tracking import durable_repair_context
            try:
                receipt = durable_repair_context(account, job_id, record)
            except (ValueError, KeyError, TypeError):
                continue
            p = receipt.repair
            state = ("cancelled" if record.get("cancelled") else "complete" if record.get("complete")
                     else record.get("last_state", "waiting"))
            message = ("Reparaturfortsetzung angehalten." if state == "cancelled" else
                       record.get("last_message", "Bestätigte Reparaturfortsetzung."))
            result.append(PackageSetupJob(p.repository, p.branch, p.archive,
                          _setup_progress(record, job_id, state, message), repair_receipt=receipt,
                          repair_actor=record["plan"]["actor"],
                          repair_phase="paused" if state == "cancelled" else record.get("repair_observation", {}).get("phase", "waiting"),
                          repair_signature=record.get("repair_observation", {}).get("signature", "")))
            continue
        if record["plan"].get("kind") == "sync-build":
            from .packaging_draft import sync_job_id
            plan = record["plan"]
            if sync_job_id(plan) != job_id or plan.get("account") != account.casefold():
                continue
            state = ("cancelled" if record.get("cancelled") else "complete" if record.get("complete")
                     else record.get("last_state", "waiting"))
            message = ("Synchronisierungsauftrag angehalten; Remote-Aufträge bleiben erhalten."
                       if state == "cancelled" else record.get("last_message", "Bestätigte Import-/Build-Fortsetzung."))
            draft = plan["draft"]
            step = record["steps"].get("sync-build", {})
            build = step.get("link", "") if step.get("state") == "accepted" else ""
            result.append(PackageSetupJob(draft["repository"], draft["branch"], draft["sync_target"],
                                          _setup_progress(record, job_id, state, message),
                                          sync_recipe=plan["recipe"], sync_build=build,
                                          sync_series=plan["series"],
                                          sync_imports=tuple((item["repository"], item["github"], item["branch"],
                                                              item["expected"], item["import_link"]) for item in plan["imports"]),
                                          sync_text=plan["text"]))
            continue
        setup = PackageSetupPlan.from_payload(record["plan"])
        if setup.job_id != job_id or setup.account.casefold() != account.casefold():
            continue
        state = ("cancelled" if record.get("cancelled") else "complete" if record.get("complete")
                 else record.get("last_state", "waiting"))
        message = record.get("last_message", "Bestätigter Auftrag · Remote-Zustand noch prüfen.")
        if state == "cancelled":
            message = "Paketierungsauftrag angehalten; vorhandene Ressourcen bleiben erhalten."
        result.append(PackageSetupJob(setup.source.github, setup.source.branch, setup.recipe.target,
                                     _setup_progress(record, job_id, state, message)))
    return tuple(result)


def run_package_setup(account, job_id, cache, cancelled, interval=30, now=None, *, actor=""):
    """Observe/advance an authorized job once and persist bounded backoff."""
    from time import time
    from .application import error_summary
    now = time() if now is None else now
    before = cache.load_package_setup(account, job_id)
    if before is None:
        raise PackageSetupValidation("Kein bestätigter Paketierungsauftrag für dieses Konto.")
    try:
        progress = (advance_package_setup(account, job_id, cache, cancelled, actor=actor)
                    if before["plan"].get("kind") == "repair-build" else
                    advance_package_setup(account, job_id, cache, cancelled))
    except Cancelled:
        raise
    except Exception as exc:
        after = cache.load_package_setup(account, job_id)
        if after is None:
            raise
        progress = _setup_progress(after, job_id, "error", "Paketierungsauftrag: " + error_summary(exc))
    _check(cancelled)
    current = cache.load_package_setup(account, job_id)
    if current is None:
        raise PackageSetupValidation("Paketierungsauftrag nicht mehr vorhanden.")
    if current.get("cancelled"):
        return _setup_progress(current, job_id, "cancelled", "Paketierungsauftrag angehalten.")
    unchanged = before.get("steps") == current.get("steps") and before.get("last_state") == progress.state
    attempts = min(4, int(before.get("attempts", 0)) + 1) if unchanged else 0
    delay = min(900, max(30, int(interval)) * 2 ** attempts)
    desired = dict(current, last_state=progress.state, last_message=progress.message,
                   attempts=attempts, next_check=now + delay)
    cache.update_package_setup(account, job_id, current, desired)
    return progress


def start_package_setup(account, setup, cache, cancelled, interval=30):
    """Persist the exact confirmed plan before any automatic operation."""
    _check(cancelled)
    if account.casefold() != setup.account.casefold() or not setup.source.ready:
        raise PackageSetupValidation("Paketierungsplan gehört nicht zum gewählten Konto.")
    cache.create_package_setup(account, setup.job_id, asdict(setup))
    return run_package_setup(account, setup.job_id, cache, cancelled, interval)


def poll_package_setups(account, cache, cancelled, interval=30, *, authorized=True, now=None, actor=""):
    """At most one due job per pass; no sleep, no network on an empty journal."""
    from time import time
    now = time() if now is None else now
    _check(cancelled)
    if authorized:
        due = [(float(record.get("next_check", 0)), job_id)
               for job_id, record in cache.list_package_setups(account)
               if record["plan"].get("kind") != "sync-commit"
               and not record.get("complete") and not record.get("cancelled")
               and record.get("last_state") != "conflict"
               and (record["plan"].get("kind") != "repair-build" or
                    (actor and actor.casefold() == record["plan"].get("actor")))
               and float(record.get("next_check", 0)) <= now]
        if due:
            _, job_id = min(due)
            run_package_setup(account, job_id, cache, cancelled, interval, now, actor=actor)
    return package_setup_jobs(account, cache)
