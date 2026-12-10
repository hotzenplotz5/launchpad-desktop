"""Launchpad adapter; all calls belong to the I/O worker."""
from contextlib import contextmanager
from dataclasses import dataclass
from threading import Event
import re

from .dashboard_metrics import DashboardMetrics


API_VERSION = "devel"
_public_cache_directory = None


def configure_public_cache(directory):
    """Use a dedicated anonymous HTTP cache in the application data directory."""
    global _public_cache_directory
    _public_cache_directory = str(directory)


@dataclass(frozen=True)
class Archive:
    name: str
    display_name: str


class Cancelled(Exception):
    """The caller superseded a read operation."""


def public_session():
    from launchpadlib.launchpad import Launchpad

    options = {"version": API_VERSION, "timeout": 30}
    if _public_cache_directory is not None:
        options["launchpadlib_dir"] = _public_cache_directory
    return Launchpad.login_anonymously("Launchpad Desktop", "production", **options)


def list_public_archives(account: str, cancelled: Event) -> tuple[Archive, ...]:
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    person = lp.people[account]
    result = []
    for archive in person.ppas:
        if cancelled.is_set():
            raise Cancelled()
        result.append(Archive(archive.name, archive.displayname))
    if cancelled.is_set():
        raise Cancelled()
    return tuple(sorted(result, key=lambda a: a.name.casefold()))


PAGE_SIZE = 50


@dataclass(frozen=True)
class SourcePublication:
    name: str
    version: str
    series: str
    pocket: str
    status: str
    link: str = ""


@dataclass(frozen=True)
class SourcePage:
    rows: tuple[SourcePublication, ...]
    offset: int
    has_next: bool
    description: str


def list_public_sources(account: str, ppa: str, offset: int,
                        cancelled: Event) -> SourcePage:
    """Load at most one page plus lookahead, no per-package series lookup."""
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    archive = lp.people[account].getPPAByName(name=ppa)
    if cancelled.is_set():
        raise Cancelled()
    description = archive.description or ""
    publications = archive.getPublishedSources(status="Published")
    batch = publications[offset:offset + PAGE_SIZE + 1]
    rows = []
    for record in batch:
        if cancelled.is_set():
            raise Cancelled()
        series = record.distro_series_link
        rows.append(SourcePublication(
            record.source_package_name, record.source_package_version,
            series.rstrip("/").rsplit("/", 1)[-1] if series else "",
            record.pocket, record.status, getattr(record, "self_link", ""),
        ))
    if cancelled.is_set():
        raise Cancelled()
    return SourcePage(tuple(rows[:PAGE_SIZE]), offset, len(rows) > PAGE_SIZE, description)


@dataclass(frozen=True)
class DetailRow:
    cells: tuple[str, ...]
    recipe_link: str = ""
    log_url: str = ""
    build_link: str = ""
    build_kind: str = ""
    repository_link: str = ""
    project_name: str = ""
    github_name: str = ""
    github_clone_url: str = ""
    action_id: int = 0
    action_attempt: int = 0
    action_steps: tuple[str, ...] = ()
    archive_link: str = ""


@dataclass(frozen=True)
class DetailPage:
    title: str
    headers: tuple[str, ...]
    rows: tuple[DetailRow, ...]
    offset: int
    has_next: bool
    summary: str = ""
    repository_link: str = ""
    dashboard_metrics: DashboardMetrics | None = None
    package_statuses: tuple[tuple[str, str, str, bool], ...] = ()


BUILD_HEADERS = ("Paket / Build", "Version", "Ubuntu-Serie", "Architektur", "Build-Status", "Erstellt", "Ziel-PPA")


def _text(value):
    return "" if value is None else str(value)


def _tail(link):
    return _text(link).rstrip("/").rsplit("/", 1)[-1]


def _page(collection, offset, cancelled, mapper, title, headers):
    rows = []
    for entry in collection[offset:offset + PAGE_SIZE + 1]:
        if cancelled.is_set():
            raise Cancelled()
        rows.append(mapper(entry))
    if cancelled.is_set():
        raise Cancelled()
    return DetailPage(title, headers, tuple(rows[:PAGE_SIZE]), offset, len(rows) > PAGE_SIZE)


def recipe_list_row(recipe):
    return DetailRow((
        _text(recipe.name), _tail(recipe.daily_build_archive_link),
        "Ja" if recipe.build_daily else "Nein",
        _text(recipe.deb_version_template), _text(recipe.date_last_modified),
    ), recipe_link=_text(recipe.self_link), archive_link=_text(recipe.daily_build_archive_link))


def list_public_recipes(account, offset, cancelled):
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    recipes = lp.people[account].recipes

    return _page(recipes, offset, cancelled, recipe_list_row, f"{account} · öffentliche Rezepte",
                 ("Rezept", "Daily-Ziel-PPA", "Daily", "Versionsmuster", "Geändert"))


def list_public_builds(account, ppa, offset, cancelled, source_name="", build_state=""):
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    archive = lp.people[account].getPPAByName(name=ppa)
    filters = {}
    if source_name:
        filters["source_name"] = source_name
    if build_state:
        filters["build_state"] = build_state
    builds = archive.getBuildRecords(**filters)

    return _page(builds, offset, cancelled, lambda build: binary_build_row(build, ppa),
                 f"{ppa} · Binär-Builds", BUILD_HEADERS)


def binary_build_row(build, ppa):
    return DetailRow((
        _text(build.source_package_name), _text(build.source_package_version),
        _tail(build.distro_series_link), _text(build.arch_tag),
        _text(build.buildstate), _text(build.datecreated), ppa,
    ), log_url=_text(build.build_log_url or build.upload_log_url),
        build_link=_text(getattr(build, "self_link", "")), build_kind="binary")


def list_public_recipe_builds(recipe_link, offset, cancelled):
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    recipe = lp.load(_api_link(recipe_link))

    def row(build):
        return DetailRow((
            _text(build.title), _tail(build.distro_series_link),
            _tail(build.archive_link), _text(build.buildstate),
            _text(build.datecreated), _text(build.datebuilt),
        ), log_url=_text(build.build_log_url or build.upload_log_url),
            build_link=_text(getattr(build, "self_link", "")), build_kind="recipe")

    return _page(recipe.builds, offset, cancelled, row,
                 f"{recipe.name} · Rezept-Builds",
                 ("Build", "Ubuntu-Serie", "Ziel-PPA", "Build-Status", "Erstellt", "Beendet"))


def missing_install_files(text):
    """Report only explicitly named missing files for a fatal dh_install failure."""
    if not re.search(r"(?m)^dh_install: error: missing files, aborting\r?$", text):
        return ()
    return tuple(dict.fromkeys(re.findall(
        r"(?m)^dh_install: warning: [^\r\n]+? missing files: ([^\r\n]+)\r?$", text)))


@dataclass(frozen=True)
class LogPreview:
    text: str
    truncated: bool
    missing_install_files: tuple[str, ...] = ()


LOG_PREVIEW_BYTES = 2 * 1024 * 1024


@contextmanager
def _open_public_log(url):
    """One public HTTPS download/decoding path for preview and export."""
    import gzip
    import io
    from urllib.parse import urlsplit
    from urllib.request import urlopen

    if urlsplit(url).scheme != "https":
        raise ValueError("Expected HTTPS log URL")
    with urlopen(url, timeout=30) as response:
        if urlsplit(response.geturl()).scheme != "https":
            raise ValueError("Expected HTTPS log response")
        if response.headers.get_content_type() == "text/html":
            raise ValueError("Expected a build log, got HTML")
        with io.BufferedReader(response) as buffered:
            if buffered.peek(2)[:2] == b"\x1f\x8b":
                with gzip.GzipFile(fileobj=buffered) as decoded:
                    yield decoded
            else:
                yield buffered


def read_public_log(url, cancelled):
    if cancelled.is_set():
        raise Cancelled()
    with _open_public_log(url) as stream:
        data = stream.read(LOG_PREVIEW_BYTES + 1)
    if cancelled.is_set():
        raise Cancelled()
    preview = data[:LOG_PREVIEW_BYTES].decode("utf-8", errors="replace")
    return LogPreview(preview, len(data) > LOG_PREVIEW_BYTES,
                      missing_install_files(preview))


def export_public_log(url, destination, cancelled):
    """Stream complete decoded bytes; publish file only after success."""
    import os
    from pathlib import Path
    from tempfile import NamedTemporaryFile

    if cancelled.is_set():
        raise Cancelled()
    destination = Path(destination)
    temporary = None
    size = 0
    try:
        with _open_public_log(url) as stream:
            with NamedTemporaryFile(dir=destination.parent, prefix=".launchpad-log-",
                                    delete=False) as output:
                temporary = Path(output.name)
                while True:
                    if cancelled.is_set():
                        raise Cancelled()
                    chunk = stream.read(64 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
                    size += len(chunk)
        if cancelled.is_set():
            raise Cancelled()
        os.replace(temporary, destination)
        return str(destination), size
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@dataclass(frozen=True)
class RecipeTarget:
    name: str
    link: str


@dataclass(frozen=True)
class RecipeDetails:
    name: str
    link: str
    current_target: str
    daily: bool
    text: str
    targets: tuple[RecipeTarget, ...]
    component_notes: tuple[str, ...] = ()


class RecipeChanged(Exception):
    """The recipe target differs from the one the user reviewed."""


class WriteUnconfirmed(Exception):
    """A mutation was attempted but its outcome could not be established."""


def _api_link(link):
    from urllib.parse import urlsplit
    parts = urlsplit(link)
    if parts.scheme != "https" or parts.netloc != "api.launchpad.net" or not parts.path.startswith("/devel/"):
        raise ValueError("Unexpected Launchpad API resource link")
    return link


def read_recipe_details(account, link, cancelled):
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    recipe = lp.load(_api_link(link))
    targets = []
    for archive in lp.people[account].ppas:
        if cancelled.is_set():
            raise Cancelled()
        targets.append(RecipeTarget(archive.name, _text(archive.self_link)))
    if cancelled.is_set():
        raise Cancelled()
    from .package_refresh import recipe_component_notes
    text = _text(recipe.recipe_text)
    notes = recipe_component_notes(lp, text, cancelled)
    return RecipeDetails(_text(recipe.name), _text(recipe.self_link),
                         _text(recipe.daily_build_archive_link), bool(recipe.build_daily),
                         text, tuple(sorted(targets, key=lambda a: a.name.casefold())), notes)


def set_recipe_target(account, request, cancelled, session_factory=None):
    """Write exactly the selected Daily target, with a fresh readback."""
    if session_factory is None:
        from .auth import authenticated_session
        session_factory = authenticated_session
    link, expected, target = request
    _api_link(link)
    _api_link(target)
    if cancelled.is_set():
        raise Cancelled()
    attempted = False
    failure = None
    try:
        with session_factory(account) as lp:
            recipe = lp.load(link)
            actual = _text(recipe.daily_build_archive_link)
            if actual == target:
                return target
            if actual != expected:
                raise RecipeChanged()
            archive = lp.load(target)
            if cancelled.is_set():
                raise Cancelled()
            recipe.daily_build_archive = archive
            attempted = True
            recipe.lp_save()
    except Exception as exc:
        if not attempted:
            raise
        failure = exc
        # A transport error may occur after the server has committed the change.
        # Always read back once, never repeat the write.
    try:
        with session_factory(account) as lp:
            actual = _text(lp.load(link).daily_build_archive_link)
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    if actual != target:
        raise WriteUnconfirmed() from failure
    return actual
