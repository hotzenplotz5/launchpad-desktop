"""Recipe settings, creation and project-scoped Git import management."""
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from .launchpad import (
    Cancelled, DetailRow, RecipeChanged, RecipeTarget, WriteUnconfirmed,
    _api_link, _page, _text, public_session,
)
from .operations import _session


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _series_links(values):
    return tuple(sorted({_api_link(str(getattr(value, "self_link", value))) for value in values}))


@dataclass(frozen=True)
class RecipeSettings:
    description: str
    daily: bool
    series: tuple[str, ...]


@dataclass(frozen=True)
class RecipeOptions:
    archives: tuple[RecipeTarget, ...]
    series: tuple[RecipeTarget, ...]


@dataclass(frozen=True)
class RecipeConfig:
    link: str
    name: str
    settings: RecipeSettings
    options: RecipeOptions
    base_repository: str
    version_template: str
    current_target: str


@dataclass(frozen=True)
class CreateRecipe:
    name: str
    text: str
    target: str
    settings: RecipeSettings


def _settings(recipe):
    return RecipeSettings(_text(recipe.description), bool(recipe.build_daily),
                          _series_links(recipe.distroseries))


def _options(lp, account, cancelled):
    archives = []
    for archive in lp.people[account].ppas:
        _check(cancelled)
        archives.append(RecipeTarget(archive.name, archive.self_link))
    series = []
    for item in lp.distributions["ubuntu"].series:
        _check(cancelled)
        if item.active:
            series.append(RecipeTarget(item.name, item.self_link))
    return RecipeOptions(tuple(sorted(archives, key=lambda a: a.name)),
                         tuple(series))


def recipe_options(account, cancelled):
    _check(cancelled)
    return _options(public_session(), account, cancelled)


def recipe_config(account, link, cancelled):
    _check(cancelled)
    lp = public_session()
    recipe = lp.load(_api_link(link))
    settings = _settings(recipe)
    options = _options(lp, account, cancelled)
    _check(cancelled)
    return RecipeConfig(recipe.self_link, recipe.name, settings, options,
                        _text(recipe.base_git_repository_link), _text(recipe.deb_version_template),
                        _text(recipe.daily_build_archive_link))


def save_recipe_settings(account, request, cancelled, session_factory=None):
    before, desired = request
    factory = _session(session_factory)
    link = _api_link(before.link)
    _check(cancelled)
    failure = None
    with factory(account) as lp:
        recipe = lp.load(link)
        actual = _settings(recipe)
        if _text(recipe.daily_build_archive_link) != before.current_target:
            raise RecipeChanged()
        if actual == desired:
            return desired
        if actual != before.settings:
            raise RecipeChanged()
        if actual.description != desired.description:
            recipe.description = desired.description
        if actual.daily != desired.daily:
            recipe.build_daily = desired.daily
        if actual.series != desired.series:
            recipe.distroseries = list(_series_links(desired.series))
        _check(cancelled)
        try:
            recipe.lp_save()
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            recipe = lp.load(link)
            if _settings(recipe) == desired and _text(recipe.daily_build_archive_link) == before.current_target:
                return desired
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure


class NameAlreadyUsed(Exception):
    """The selected remote name already exists; no creation attempted."""


def _get_recipe(person, name):
    try:
        return person.getRecipe(name=name)
    except Exception as exc:
        if str(getattr(getattr(exc, "response", None), "status", "")) == "404":
            return None
        raise


def create_recipe(account, request, cancelled, session_factory=None):
    factory = _session(session_factory)
    _check(cancelled)
    failure = None
    with factory(account) as lp:
        person = lp.people[account]
        if _get_recipe(person, request.name) is not None:
            raise NameAlreadyUsed()
        target = lp.load(_api_link(request.target)) if request.target else None
        series = list(_series_links(request.settings.series))
        _check(cancelled)
        try:
            params = dict(name=request.name, description=request.settings.description,
                          recipe_text=request.text, distroseries=series,
                          build_daily=request.settings.daily)
            if target is not None:
                params["daily_build_archive"] = target
            person.createRecipe(**params)
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            recipe = _get_recipe(lp.people[account], request.name)
            if (recipe is not None and _settings(recipe) == request.settings
                    and recipe.recipe_text == request.text
                    and _text(recipe.daily_build_archive_link) == request.target):
                return recipe.self_link
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure


def list_project_repositories(project, offset, cancelled):
    _check(cancelled)
    lp = public_session()
    repos = lp.git_repositories.getRepositories(target=lp.projects[project])
    return _page(repos, offset, cancelled, lambda repo: DetailRow((
        _text(repo.unique_name), _text(repo.repository_type), _text(repo.default_branch),
        _text(repo.date_last_modified),
    ), repository_link=repo.self_link),
        f"{project} · Git-Repositories", ("Repository", "Typ", "Standardbranch", "Geändert"))


@dataclass(frozen=True)
class ImportDetails:
    repository: str
    name: str
    link: str
    source_url: str
    review_status: str
    last_success: str
    branch: str
    web_link: str


def _public_url(url):
    # Display only public origin/path; never include URL credentials or query tokens.
    parts = urlsplit(url or "")
    host = parts.netloc.rsplit("@", 1)[-1]
    return urlunsplit((parts.scheme, host, parts.path, "", ""))


def _import_details(lp, repository_link):
    repo = lp.load(_api_link(repository_link))
    link = _text(repo.code_import_link)
    if not link:
        return ImportDetails(repo.self_link, repo.unique_name, "", "", "", "",
                             _text(repo.default_branch), _text(repo.web_link))
    entry = lp.load(_api_link(link))
    return ImportDetails(repo.self_link, repo.unique_name, entry.self_link,
                         _public_url(entry.url), _text(entry.review_status),
                         _text(entry.date_last_successful), _text(repo.default_branch),
                         _text(repo.web_link))


def read_import(repository_link, cancelled):
    _check(cancelled)
    result = _import_details(public_session(), repository_link)
    _check(cancelled)
    return result


def read_import_by_path(path, cancelled):
    _check(cancelled)
    lp = public_session()
    repo = lp.git_repositories.getByPath(path=path.removeprefix("lp:"))
    if repo is None:
        raise LookupError("Git repository not found")
    result = _import_details(lp, repo.self_link)
    _check(cancelled)
    return result


@dataclass(frozen=True)
class ImportRequestResult:
    details: ImportDetails
    outcome: str


def _import_error(exc):
    if str(getattr(getattr(exc, "response", None), "status", "")) == "400":
        body = getattr(exc, "content", "")
        if isinstance(body, bytes):
            body = body.decode("utf-8", errors="replace")
        for code, outcome in (("CodeImportAlreadyRunning", "running"),
                              ("CodeImportNotInReviewedState", "not_reviewed")):
            if code in str(body):
                return outcome
    return ""


def request_import(account, before, cancelled, session_factory=None):
    factory = _session(session_factory)
    _check(cancelled)
    failure = None
    with factory(account) as lp:
        actual = _import_details(lp, before.repository)
        if (not actual.link or actual.link != before.link
                or actual.source_url != before.source_url
                or actual.review_status != "Reviewed"):
            raise RecipeChanged("Import no longer in reviewed state")
        entry = lp.load(_api_link(actual.link))
        _check(cancelled)
        try:
            entry.requestImport()
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            after = _import_details(lp, before.repository)
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    # Review status is not a queue/running state. A successful POST may also
    # mean the request was already queued. Never infer completion from it.
    if after.link != before.link:
        raise WriteUnconfirmed()
    if failure is not None:
        outcome = _import_error(failure)
        if not outcome:
            raise WriteUnconfirmed() from failure
        return ImportRequestResult(after, outcome)
    return ImportRequestResult(after, "accepted")


@dataclass(frozen=True)
class CreateImport:
    project: str
    name: str
    url: str


def create_import(account, request, cancelled, session_factory=None):
    """Create a public Git-to-Git import in an explicitly selected project."""
    parts = urlsplit(request.url)
    if (parts.scheme not in ("http", "https", "git") or not parts.hostname
            or parts.username or parts.password or parts.query or parts.fragment):
        raise ValueError("An anonymous public Git URL is required")
    factory = _session(session_factory)
    _check(cancelled)
    failure = None
    created_link = ""
    with factory(account) as lp:
        person = lp.people[account]
        project = lp.projects[request.project]
        path = f"~{person.name}/{project.name}/+git/{request.name}"
        if lp.git_repositories.getByPath(path=path) is not None:
            raise NameAlreadyUsed()
        _check(cancelled)
        try:
            created = project.newCodeImport(owner=person, branch_name=request.name,
                                           url=request.url, rcs_type="Git", target_rcs_type="Git")
            created_link = _text(created.self_link)
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            repo = lp.git_repositories.getByPath(path=path)
            if repo is not None:
                details = _import_details(lp, repo.self_link)
                if (details.link and details.source_url == request.url
                        and (not created_link or details.link == created_link)):
                    return details
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure
