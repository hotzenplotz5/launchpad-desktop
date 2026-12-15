"""Launchpad adapter; all calls belong to the I/O worker."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from threading import Event
import re
import socket

from .dashboard_metrics import DashboardMetrics


API_VERSION = "devel"
_public_cache_directory = None
_public_read_scope = ContextVar("public_read_scope", default=None)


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


@contextmanager
def public_read_scope(state, cancelled):
    """Reuse an anonymous session only inside the current sequential read batch."""
    token = _public_read_scope.set((state, cancelled))
    try:
        yield
    finally:
        _public_read_scope.reset(token)


def public_session():
    scope = _public_read_scope.get()
    if scope is None:
        return _open_public_session()
    state, cancelled = scope
    if cancelled.is_set():
        raise Cancelled()
    if "session" in state:
        return state["session"]
    if "dns_failure" in state:
        error_type, args = state["dns_failure"]
        raise error_type(*args)
    for attempt in range(2):
        try:
            state["session"] = _open_public_session()
            return state["session"]
        except Exception as exc:
            if not (isinstance(exc, socket.gaierror) or type(exc).__name__ == "ServerNotFoundError"):
                raise
            if cancelled.is_set():
                raise Cancelled() from exc
            if attempt == 0:
                if cancelled.wait(0.75):
                    raise Cancelled() from exc
                continue
            # One failed bootstrap for this batch is not evidence that every
            # recipe is missing. A new individual/batch read can try again.
            state["dns_failure"] = (type(exc), exc.args)
            raise


def _open_public_session():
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
class BinaryPublicationRow(DetailRow):
    publication_link: str = ""


@dataclass(frozen=True)
class SourceDetailRow(DetailRow):
    source: SourcePublication | None = None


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
    # Last observed source-upload rejection; not a current HEAD failure or action authority.
    package_upload_rejections: tuple[str, ...] = ()


@dataclass(frozen=True)
class LaunchpadBugRow(DetailRow):
    task_link: str = ""
    bug_link: str = ""
    target_link: str = ""
    assignee_link: str = ""
    milestone_link: str = ""
    tags: tuple = ()

    @property
    def bug_identity(self):
        return self.task_link, self.bug_link, self.target_link


LAUNCHPAD_BUG_STATES = ("New", "Incomplete", "Opinion", "Invalid", "Won't Fix", "Expired",
                        "Confirmed", "Triaged", "In Progress", "Deferred", "Fix Committed",
                        "Fix Released", "Does Not Exist", "Unknown")
LAUNCHPAD_BUG_HEADERS = ("Titel", "Nr.", "Ziel", "Status", "Wichtigkeit", "Zuweisung", "Meilenstein")
LAUNCHPAD_BUG_IMPORTANCES = ("Unknown", "Undecided", "Critical", "High", "Medium", "Low", "Wishlist")


@contextmanager
def _bug_session(account):
    if account:
        from .auth import authenticated_session
        with authenticated_session(account) as lp:
            yield lp
    else:
        yield public_session()


def _bug_api_link(value):
    from urllib.parse import urlsplit
    link = _text(value)
    parsed = urlsplit(link)
    if (parsed.scheme != "https" or parsed.netloc != "api.launchpad.net"
            or not parsed.path.startswith("/" + API_VERSION + "/")
            or parsed.query or parsed.fragment or any(part in (".", "..") for part in parsed.path.split("/"))):
        raise ValueError("Invalid Launchpad bug resource link")
    return link


def _bug_task_row(task):
    task_link = _bug_api_link(task.self_link)
    bug_link = _bug_api_link(task.bug_link)
    target_link = _bug_api_link(task.target_link)
    number = _tail(bug_link)
    if (not re.fullmatch(r"[1-9][0-9]*", number)
            or bug_link != "https://api.launchpad.net/" + API_VERSION + "/bugs/" + number
            or not task_link.endswith("/+bug/" + number)):
        raise ValueError("Invalid bug/task identity")
    return LaunchpadBugRow((_text(task.title), number, _text(task.bug_target_display_name),
                            _text(task.status), _text(task.importance), _tail(task.assignee_link),
                            _tail(task.milestone_link)),
                           action_id=int(number), task_link=task_link, bug_link=bug_link,
                           target_link=target_link, assignee_link=_text(task.assignee_link),
                           milestone_link=_text(task.milestone_link))


def launchpad_bug_page(kind, value, state, offset, cancelled, account=""):
    """Use the selected project/archive search operation; do not fetch each bug."""
    if offset < 0 or offset % PAGE_SIZE or state not in ("open", "all"):
        raise ValueError("Invalid bug page")
    if cancelled.is_set():
        raise Cancelled()
    with _bug_session(account) as lp:
        return _launchpad_bug_page(lp, kind, value, state, offset, cancelled)


def _launchpad_bug_target(lp, kind, value):
    if kind == "project":
        if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", value):
            raise ValueError("Invalid Launchpad project")
        target = lp.projects[value]
        if target.name != value:
            raise RecipeChanged("Project identity changed")
    elif kind == "ppa":
        owner, name = value.split("/", 1)
        if not all(re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", part) for part in (owner, name)):
            raise ValueError("Invalid PPA")
        target = lp.people[owner].getPPAByName(name=name)
        if target.name != name or _tail(target.owner_link).removeprefix("~") != owner:
            raise RecipeChanged("PPA identity changed")
    else:
        raise ValueError("Invalid bug target")
    return target


def _launchpad_bug_page(lp, kind, value, state, offset, cancelled):
    target = _launchpad_bug_target(lp, kind, value)
    # Omitting status uses Launchpad's unresolved-task default. Explicit
    # all states includes resolved tasks; returned targets may be more specific.
    tasks = target.searchTasks(**({"status": list(LAUNCHPAD_BUG_STATES)} if state == "all" else {}))
    return _page(tasks, offset, cancelled, _bug_task_row,
                 value + " · Launchpad Bugs", LAUNCHPAD_BUG_HEADERS)


def launchpad_bug_detail(identity, view, offset, cancelled, account=""):
    """Revalidate the selected task separately from its shared bug report."""
    if view not in ("lp_bug_detail", "lp_bug_comments") or offset < 0 or offset % PAGE_SIZE:
        raise ValueError("Invalid bug detail request")
    if cancelled.is_set():
        raise Cancelled()
    with _bug_session(account) as lp:
        return _launchpad_bug_detail(lp, identity, view, offset, cancelled)


def _bug_resources(lp, identity, cancelled):
    task_link, bug_link, target_link = tuple(_bug_api_link(link) for link in identity)
    task = lp.load(task_link)
    row = _bug_task_row(task)
    if row.bug_identity != (task_link, bug_link, target_link):
        raise RecipeChanged("Bug target or identity changed")
    if cancelled.is_set():
        raise Cancelled()
    bug = lp.load(bug_link)
    if _text(bug.self_link) != bug_link or bug.id != row.action_id:
        raise RecipeChanged("Bug identity changed")
    if cancelled.is_set():
        raise Cancelled()
    return task, bug, row


def _launchpad_bug_detail(lp, identity, view, offset, cancelled):
    task, bug, row = _bug_resources(lp, identity, cancelled)
    if view == "lp_bug_comments":
        def message_row(message):
            # Keep deleted/hidden message bodies out of the public projection.
            content = _text(message.content) if message.visible and not message.date_deleted else ""
            return DetailRow((_tail(message.owner_link), _text(message.date_created), _text(message.subject)),
                             action_steps=(content,))
        return _page(bug.messages, offset, cancelled, message_row,
                     "Launchpad Bug #" + str(bug.id) + " · Kommentare", ("Autor", "Erstellt", "Betreff"))
    from dataclasses import replace
    detail = replace(row, cells=(*row.cells, ", ".join(bug.tags or ()), _tail(bug.owner_link),
                                 _text(bug.date_last_updated), _text(bug.message_count)),
                     action_steps=(_text(bug.description),), tags=tuple(bug.tags or ()))
    return DetailPage("Launchpad Bug #" + str(bug.id),
                      (*LAUNCHPAD_BUG_HEADERS, "Tags", "Melder", "Geändert", "Kommentare"),
                      (detail,), 0, False)


def project_bug_milestone_supported(row):
    return bool(isinstance(row, LaunchpadBugRow) and re.fullmatch(
        r"https://api\.launchpad\.net/devel/[a-z0-9][a-z0-9.+-]*", row.target_link))


def create_launchpad_bug(account, scope, fields, cancelled):
    """Create one project bug with an explicit information type; verify its exact task."""
    kind, value = scope
    if not account or kind != "project" or not isinstance(fields, dict) or set(fields) != {"title", "body", "tags", "information_type"}:
        raise ValueError("Invalid project bug creation")
    if not all(isinstance(v, str) for v in fields.values()) or not fields["title"].strip() or not fields["body"].strip():
        raise ValueError("Title and description are required")
    if fields["information_type"] not in ("Public", "Private"):
        raise ValueError("Choose bug visibility")
    if cancelled.is_set():
        raise Cancelled()
    with _bug_session(account) as lp:
        target = _launchpad_bug_target(lp, kind, value)
        target_link = _bug_api_link(target.self_link)
        if cancelled.is_set():
            raise Cancelled()
        try:
            created = lp.bugs.createBug(target=target, title=fields["title"].strip(),
                                        description=fields["body"], tags=fields["tags"].split(),
                                        information_type=fields["information_type"])
            link = _bug_api_link(created.self_link)
        except Exception as exc:
            raise WriteUnconfirmed() from exc
    try:
        with _bug_session(account) as lp:
            bug = lp.load(link)
            if (_text(bug.self_link) != link or _text(bug.title) != fields["title"].strip()
                    or _text(bug.description) != fields["body"]
                    or frozenset(bug.tags or ()) != frozenset(fields["tags"].split())
                    or bug.information_type != fields["information_type"]
                    or _tail(bug.owner_link).removeprefix("~") != account):
                raise RecipeChanged("Created bug readback differs")
            rows = [_bug_task_row(task) for task in bug.bug_tasks[:PAGE_SIZE]]
            matches = [row for row in rows if row.bug_link == link and row.target_link == target_link]
            if len(matches) != 1:
                raise RecipeChanged("Created bug target not confirmed")
            return _launchpad_bug_detail(lp, matches[0].bug_identity, "lp_bug_detail", 0, cancelled)
    except Exception as exc:
        raise WriteUnconfirmed() from exc


def write_launchpad_bug(account, reviewed, action, fields, cancelled):
    """One explicit bug or task mutation, with account-bound readback."""
    if not account or not isinstance(reviewed, LaunchpadBugRow) or not isinstance(fields, dict):
        raise ValueError("Invalid reviewed bug command")
    if cancelled.is_set():
        raise Cancelled()
    if action == "comment":
        if set(fields) != {"body"} or not isinstance(fields["body"], str) or not fields["body"].strip():
            raise ValueError("Comment is empty")
    elif action == "edit":
        if set(fields) != {"title", "body", "tags"} or not all(isinstance(v, str) for v in fields.values()) or not fields["title"].strip():
            raise ValueError("Invalid bug text")
    elif action == "task":
        if set(fields) != {"status", "importance", "assignee"} or not all(isinstance(v, str) for v in fields.values()):
            raise ValueError("Invalid bug task fields")
        if fields["status"] not in LAUNCHPAD_BUG_STATES or fields["importance"] not in LAUNCHPAD_BUG_IMPORTANCES:
            raise ValueError("Invalid bug task state")
        if fields["assignee"] and not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", fields["assignee"]):
            raise ValueError("Invalid Launchpad assignee")
    elif action == "milestone":
        if not project_bug_milestone_supported(reviewed) or set(fields) != {"name"} or not isinstance(fields["name"], str):
            raise ValueError("Invalid project milestone command")
    else:
        raise ValueError("Unknown bug action")
    failure = None
    with _bug_session(account) as lp:
        task, bug, row = _bug_resources(lp, reviewed.bug_identity, cancelled)
        if action == "edit":
            previous = (reviewed.cells[0], reviewed.action_steps[0], frozenset(reviewed.tags))
            actual = (_text(bug.title), _text(bug.description), frozenset(bug.tags or ()))
            desired = (fields["title"].strip(), fields["body"], frozenset(fields["tags"].split()))
            if actual != previous:
                raise RecipeChanged("Bug text changed")
            resource = bug
            names = ("title", "description", "tags")
        elif action == "task":
            previous = (reviewed.cells[3], reviewed.cells[4], reviewed.assignee_link)
            actual = (row.cells[3], row.cells[4], row.assignee_link)
            if actual != previous:
                raise RecipeChanged("Bug task changed")
            assignee = ""
            if fields["assignee"]:
                person = lp.people[fields["assignee"]]
                if person.name != fields["assignee"]:
                    raise RecipeChanged("Assignee identity changed")
                assignee = _bug_api_link(person.self_link)
            desired = (fields["status"], fields["importance"], assignee)
            resource = task
            names = ("status", "importance", "assignee_link")
        elif action == "milestone":
            actual = (row.milestone_link,)
            if actual != (reviewed.milestone_link,):
                raise RecipeChanged("Bug milestone changed")
            name = fields["name"].strip()
            link = ""
            if name:
                project = _launchpad_bug_target(lp, "project", _tail(row.target_link))
                if _bug_api_link(project.self_link) != row.target_link:
                    raise RecipeChanged("Milestone project changed")
                milestone = project.getMilestone(name=name)
                if milestone is None or milestone.name != name:
                    raise RecipeChanged("Milestone not found")
                link = _bug_api_link(milestone.self_link)
            desired = (link,)
            resource = task
            names = ("milestone_link",)
        else:
            if cancelled.is_set():
                raise Cancelled()
            try:
                message = bug.newMessage(content=fields["body"])
                link = _bug_api_link(message.self_link)
            except Exception as exc:
                raise WriteUnconfirmed() from exc
        if action != "comment":
            for name, old, new in zip(names, actual, desired):
                if old != new:
                    setattr(resource, name, sorted(new) if name == "tags" else (new or None) if name in ("assignee_link", "milestone_link") else new)
            if cancelled.is_set():
                raise Cancelled()
            if actual != desired:
                try:
                    resource.lp_save()
                except Exception as exc:
                    failure = exc
    try:
        with _bug_session(account) as lp:
            task, bug, row = _bug_resources(lp, reviewed.bug_identity, cancelled)
            if action == "edit":
                observed = (_text(bug.title), _text(bug.description), frozenset(bug.tags or ()))
            elif action == "task":
                observed = (row.cells[3], row.cells[4], row.assignee_link)
            elif action == "milestone":
                observed = (row.milestone_link,)
            else:
                message = lp.load(link)
                if (_text(message.self_link) != link or _text(message.content) != fields["body"]
                        or _tail(message.owner_link).removeprefix("~") != account
                        or not message.visible or message.date_deleted
                        or not any(_text(m.self_link) == link for m in bug.messages[:PAGE_SIZE])):
                    raise RecipeChanged("Comment readback differs")
                observed = desired = True
            if observed != desired:
                raise RecipeChanged("Bug write readback differs")
            return _launchpad_bug_detail(lp, reviewed.bug_identity, "lp_bug_detail", 0, cancelled)
    except Exception as exc:
        raise WriteUnconfirmed() from (failure or exc)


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


def preferred_build_log(build):
    """For upload rejection, prefer the server-provided upload diagnostic."""
    build_log = _text(getattr(build, "build_log_url", ""))
    upload_log = _text(getattr(build, "upload_log_url", ""))
    if build.buildstate == "Failed to upload":
        return upload_log or build_log
    return build_log or upload_log


def binary_build_row(build, ppa):
    return DetailRow((
        _text(build.source_package_name), _text(build.source_package_version),
        _tail(build.distro_series_link), _text(build.arch_tag),
        _text(build.buildstate), _text(build.datecreated), ppa,
    ), log_url=preferred_build_log(build),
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
        ), log_url=preferred_build_log(build),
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


# Launchpad archive rejection: the server explicitly reports a filename collision.
_UPLOAD_COLLISION = re.compile(r"\bFile\s+(?P<filename>\S+)\s+already exists in\s+[^\r\n]+?,\s*but uploaded version has different contents\b", re.I)


# Explicit tool messages only; generic make/dpkg exit-status lines are not causes.
_BUILD_LOG_RULES = tuple((code, re.compile(pattern, re.I)) for code, pattern in (
    ("vdr_abi", r"\b(?:Depends|PreDepends|Breaks|Conflicts):\s*vdr-abi-[\w.+~:-]+.*(?:but |not installable|not installed)|\b(?:undefined symbol|version mismatch).*\bvdr[_ -]?abi\b"),
    ("build_depends", r"^dpkg-checkbuilddeps: error: Unmet build dependencies:|^dpkg-buildpackage: error: build dependencies/conflicts unsatisfied|^E: (?:Could not satisfy|Unable to satisfy) build-dep"),
    ("linker", r"^(?!.*\bwarning:)(?:.*\bld(?:\.lld|\.gold)?:.*|.*\.(?:o|a|so)(?:\([^)]*\))?:.*|.*:\(\.[^)]*\):.*)\bundefined reference to\b|\b(?:ld(?:\.lld|\.gold)?|lld): (?:error: )?(?:cannot find|unable to find library|duplicate symbol|multiple definition|undefined symbol)|\bld(?:\.lld|\.gold)?:.*\b(?:undefined symbol|multiple definition of)\b"),
    ("compiler", r"^.+?:\d+(?::\d+)?:\s*(?:fatal error|error):\s*\S|^(?:[\w.+-]+-)?(?:gcc|g\+\+|clang(?:\+\+)?|cc1(?:plus)?):\s*fatal error:|^(?:[\w.+-]+-)?(?:gcc|g\+\+|clang(?:\+\+)?):\s*error: (?!linker command failed\b)"),
    ("patch", r"^Patch .+ does not apply\b|^Hunk #\d+ FAILED\b|^dpkg-source: error: .*\b(?:patch .* does not apply|cannot apply patch|failed to apply patch)\b|^quilt: (?:error: )?.*\b(?:does not apply|failed to apply|cannot apply)\b"),
    ("apt", r"^E: (?:Unable to locate package|Package .+ has no installation candidate|Unable to correct problems|Unmet dependencies|Error, pkgProblemResolver::Resolve generated breaks|Could not resolve dependencies)|^\s*(?:[\w.+:-]+\s*:\s*)?(?:Depends|PreDepends): .+ but (?:it is not (?:going to be installed|installable)|.+ is to be installed)\b"),
    ("tests", r"^FAIL: \S|^(?:FAILED|ERROR) (?:[^\s]+::[^\s]+|tests?[/\\][^\s]+)|^FAILED \((?:failures|errors)=[1-9]\d*|^=+\s*(?:\d+ passed,\s*)?[1-9]\d* failed\b|^\s*\d+% tests passed,\s*[1-9]\d* tests failed out of\b|^not ok\s+\d+\b(?!.*#\s*(?:TODO|SKIP)\b)"),
    ("chroot", r"^(?:E: |ERROR: )?(?:Failed to (?:unpack|mount|create|start|set up|prepare) (?:the )?chroot|Chroot setup failed|Chroot problem)\b|^schroot: (?:E: |error: )"),
    ("upload", r"^(?:E: |ERROR: )?(?:Failed to upload\b|Upload (?:failed|rejected)\b|Error uploading\b)|^dput: (?:error: |fatal: )"),
))

_BUILD_LOG_TITLES = {
    "vdr_abi": ("VDR-ABI: Abhängigkeits- oder Versionskonflikt", "VDR ABI: dependency or version conflict"),
    "build_depends": ("Build-Depends: unerfüllte Build-Abhängigkeiten", "Build-Depends: unsatisfied build dependencies"),
    "linker": ("Linker: Symbol- oder Bibliotheksfehler", "Linker: symbol or library error"),
    "compiler": ("Compiler: GCC-/Clang-Fehlermeldung", "Compiler: GCC/Clang error"),
    "patch": ("Patch-Fehler: Quilt/patch", "Patch error: quilt/patch"),
    "apt": ("APT: Paket- oder Abhängigkeitsfehler", "APT: package or dependency error"),
    "tests": ("Tests: fehlgeschlagener Test", "Tests: test failure"),
    "chroot": ("Launchpad: Chroot-Fehler", "Launchpad: chroot error"),
    "upload": ("Launchpad: Upload-Fehler", "Launchpad: upload error"),
}


@dataclass(frozen=True)
class BuildLogFinding:
    code: str
    evidence: tuple[tuple[int, str], ...]


def build_log_findings(text):
    """Classify concrete messages in the loaded preview, not inferred root causes."""
    groups = {}
    for number, line in enumerate(text.splitlines(), 1):
        if len(line) > 4096:
            continue
        for code, pattern in _BUILD_LOG_RULES:
            if pattern.search(line) or (code == "upload" and _UPLOAD_COLLISION.search(line)):
                evidence = groups.setdefault(code, [])
                if len(evidence) < 3 and all(previous != line for _, previous in evidence):
                    evidence.append((number, line))
                break
    return tuple(BuildLogFinding(code, tuple(evidence)) for code, evidence in groups.items())


def upload_collision_summary(findings, german):
    """Explain an explicit archive rejection, not a guessed cause from status."""
    collision = next((match for finding in findings if finding.code == "upload"
                      for _, line in finding.evidence
                      if (match := _UPLOAD_COLLISION.search(line))), None)
    if not collision:
        return ""
    filename = collision.group("filename")
    if ".orig.tar." in filename or re.search(r"\.orig-[^/]+\.tar\.", filename):
        next_step = ("Wenn sich der Originalquellcode geändert hat, eine neue Upstream-Version verwenden. "
                     "Andernfalls das bereits vorhandene unveränderte Originalarchiv wiederverwenden."
                     if german else
                     "Use a new upstream version if the original source changed. "
                     "Otherwise reuse the existing identical original archive.")
    else:
        next_step = ("Für geänderte Quellen eine neue eindeutige Paketversion bzw. das Rezept-Versionsmuster prüfen. "
                     "Nicht dieselbe Version erneut hochladen." if german else
                     "For changed source, use a new unique package version or check the recipe version template. "
                     "Do not upload the same version again.")
    if german:
        return ("Paketdatei existiert bereits mit anderem Inhalt\n"
                "Das PPA hat das Paket abgelehnt, weil der Dateiname bereits vergeben ist.\n\n"
                "Nächster Schritt: " + next_step + "\n\nBetroffene Datei: " + filename)
    return ("Package file already exists with different content\n"
            "The PPA rejected the package because the filename is already in use.\n\n"
            "Next step: " + next_step + "\n\nAffected file: " + filename)


def format_build_log_findings(findings, german):
    """Bound the UI projection; the full raw preview remains unchanged."""
    sections = []
    for finding in findings:
        title = _BUILD_LOG_TITLES[finding.code][0 if german else 1]
        lines = [f"L{number}: {line[:240]}" + ("…" if len(line) > 240 else "")
                 for number, line in finding.evidence]
        collision = upload_collision_summary((finding,), german)
        if collision:
            sections.append(collision + "\n\n" + "\n".join(lines))
            continue
        sections.append("\n".join((title, *lines)))
    return "\n\n".join(sections)


@dataclass(frozen=True)
class LogPreview:
    text: str
    truncated: bool
    missing_install_files: tuple[str, ...] = ()
    findings: tuple[BuildLogFinding, ...] = ()


_BUILD_LOG_REPAIR_HINTS = {
    "missing_install": (
        "Die genannten Pfade in debian/install bzw. debian/*.install mit dem tatsächlich ausgepackten Source-Paket vergleichen (dpkg-source -x). Prüfen, ob ein Recipe-Nest, Export oder Quilt-Patch die Dateien auslässt. Einträge erst entfernen, wenn die Dateien nachweislich entbehrlich sind.",
        "Compare the reported paths in debian/install or debian/*.install with the actual unpacked source package (dpkg-source -x). Check whether a recipe nest, export or quilt patch omits the files. Remove entries only if the files are demonstrably unnecessary."),
    "build_depends": (
        "Die gemeldeten Pakete und Versionsbedingungen in debian/control (Build-Depends) prüfen. Verfügbarkeit für die Zielserie und Architektur einschließlich PPA-Abhängigkeiten kontrollieren; dpkg-checkbuilddeps in einer passenden Buildumgebung wiederholen.",
        "Check the reported packages and version constraints in debian/control (Build-Depends). Verify availability for the target series and architecture, including PPA dependencies; repeat dpkg-checkbuilddeps in a matching build environment."),
    "compiler": (
        "Die im Beleg genannte Datei und Quellzeile im tatsächlich gebauten Commit öffnen. Bei fehlenden Headern Include-Pfade, Entwicklungsbibliotheken und Build-Depends prüfen; bei API-Fehlern die verwendeten Header-/Compiler-Versionen vergleichen.",
        "Open the file and source line reported in the evidence at the commit actually built. For missing headers, check include paths, development libraries and Build-Depends; for API errors, compare the header and compiler versions used."),
    "linker": (
        "Das gemeldete Symbol oder die Bibliothek in Makefile/CMakeLists.txt bzw. den Buildregeln suchen. Linkerreihenfolge, -l/-L-Optionen, Bibliotheksversion und Architektur prüfen; ein fehlendes Entwicklungs-Paket von einem ABI-Konflikt unterscheiden.",
        "Find the reported symbol or library in Makefile/CMakeLists.txt or the build rules. Check link order, -l/-L options, library version and architecture; distinguish a missing development package from an ABI conflict."),
    "patch": (
        "Den betroffenen Patch und debian/patches/series gegen die exakte Upstream-Quelle prüfen. In einer sauberen Kopie mit quilt push bzw. dpkg-source -x reproduzieren. Prüfen, ob der Patch bereits enthalten ist; nicht ungeprüft erzwingen oder entfernen.",
        "Compare the affected patch and debian/patches/series with the exact upstream source. Reproduce in a clean copy using quilt push or dpkg-source -x. Check whether the patch is already included; do not force or remove it without verification."),
    "vdr_abi": (
        "VDR-, vdr-dev- und vdr-abi-Versionen sowie Architektur und Zielserie der beteiligten PPAs vergleichen. Generierte Paketabhängigkeiten und pkg-config --variable=apiversion vdr prüfen; Plugin und VDR gegen dieselbe ABI bauen, nicht die ABI-Abhängigkeit umgehen.",
        "Compare VDR, vdr-dev and vdr-abi versions, architecture and target series of the relevant PPAs. Check generated package dependencies and pkg-config --variable=apiversion vdr; build the plugin and VDR against the same ABI rather than bypassing the ABI dependency."),
    "apt": (
        "Paketnamen, Zielserie, Architektur, aktivierte Quellen und PPA-Abhängigkeiten prüfen. In der passenden Buildumgebung apt-cache policy für die gemeldeten Pakete verwenden; fehlende Kandidaten von Versionskonflikten unterscheiden.",
        "Check package names, target series, architecture, enabled sources and PPA dependencies. Use apt-cache policy for the reported packages in the matching build environment; distinguish missing candidates from version conflicts."),
    "tests": (
        "Den gemeldeten Test und seinen vollständigen Traceback im Original-Log öffnen. In einer passenden isolierten Umgebung denselben Test mit denselben Abhängigkeiten reproduzieren; Assertions und Testdaten prüfen, nicht den Test abschalten.",
        "Open the reported test and its full traceback in the original log. Reproduce the same test with the same dependencies in a matching isolated environment; check assertions and fixtures rather than disabling the test."),
    "chroot": (
        "Build-Details und vorhergehende Chroot-/APT-Meldungen prüfen. Zielserie, Architektur und Launchpad-Status kontrollieren. Erst klären, ob ein temporäres Infrastrukturproblem oder eine Paketkonfiguration vorliegt; einen Retry bewusst auslösen.",
        "Review build details and preceding chroot/APT messages. Check target series, architecture and Launchpad status. Determine whether this is a temporary infrastructure problem or a package configuration issue before explicitly retrying."),
    "upload": (
        "Upload-Log, Quellpaketversion und vorhandene Publikationen im Ziel-PPA vergleichen. Ablehnungsgrund, .changes/.dsc und ggf. Signatur prüfen; keine Version überschreiben oder Uploads unkontrolliert wiederholen.",
        "Compare the upload log, source package version and existing publications in the target PPA. Check the rejection reason, .changes/.dsc and signature if applicable; do not overwrite a version or blindly repeat uploads."),
}


def format_build_log_repair_hints(preview, german):
    """Advisory next checks only for observed classes; no guessed remote path/ref."""
    index = 0 if german else 1
    codes = (["missing_install"] if preview.missing_install_files else [])
    codes.extend(finding.code for finding in preview.findings)
    sections = []
    for code in dict.fromkeys(codes):
        title = (("Packaging: fehlende Quelldateien", "Packaging: missing source files")[index]
                 if code == "missing_install" else _BUILD_LOG_TITLES[code][index])
        sections.append(title + "\n" + _BUILD_LOG_REPAIR_HINTS[code][index])
    return "\n\n".join(sections)


# Compact next actions for the existing evidence classes; no new classifier.
_BUILD_LOG_NEXT_ACTIONS = {
    "missing_install": ("Prüfe, warum die Dateien im Quellpaket fehlen, und korrigiere die betroffenen Installationslisten.",
                        "Check why the files are absent from the source package and correct the affected install lists."),
    "build_depends": ("Prüfe die gemeldeten Build-Abhängigkeiten für die betroffene Ubuntu-Version und das Ziel-PPA.",
                      "Check the reported build dependencies for the affected Ubuntu release and target PPA."),
    "vdr_abi": ("Vergleiche die VDR-Version und die Plugin-Abhängigkeiten im Ziel-PPA.",
                "Compare the VDR version and plugin dependencies in the target PPA."),
    "compiler": ("Öffne die gemeldete Quellzeile und prüfe den Compilerfehler im tatsächlich gebauten Stand.",
                 "Open the reported source line and check the compiler error in the actual built revision."),
    "linker": ("Prüfe die gemeldeten fehlenden oder widersprüchlichen Symbole und Bibliotheken.",
               "Check the reported missing or conflicting symbols and libraries."),
    "patch": ("Prüfe den betroffenen Patch gegen den tatsächlich verwendeten Quellstand.",
              "Check the affected patch against the actual source revision."),
    "apt": ("Prüfe die gemeldeten Paketversionen und verfügbaren Paketquellen für dieses Build-Ziel.",
            "Check the reported package versions and available repositories for this build target."),
    "tests": ("Öffne den fehlgeschlagenen Test und reproduziere ihn vor einer Korrektur.",
              "Open and reproduce the failing test before making a correction."),
    "chroot": ("Prüfe die Buildumgebung und unterscheide einen Infrastrukturfehler von einer Paketkonfiguration.",
               "Check the build environment and distinguish an infrastructure failure from package configuration."),
    "upload": ("Öffne die genaue Ablehnung im Upload-Protokoll. Prüfe Version und vorhandene Paketdateien, bevor du den Build erneut anforderst.",
               "Open the exact rejection in the upload log. Check the version and existing package files before requesting another build."),
}


def build_log_problem_summary(preview, german):
    """Task-oriented explanation of observed messages, not an inferred root cause."""
    collision = upload_collision_summary(preview.findings, german)
    if collision:
        return collision
    index = 0 if german else 1
    sections = []
    next_step = "Nächster Schritt: " if german else "Next step: "
    if preview.missing_install_files:
        files = preview.missing_install_files
        names = ", ".join(name[:160] for name in files[:2])
        if len(files) > 2:
            names += f" (+{len(files) - 2})"
        sections.append(("Dateien fehlen im Paket: " if german else "Files missing from package: ")
                        + names + "\n" + next_step + _BUILD_LOG_NEXT_ACTIONS["missing_install"][index])
    for finding in preview.findings:
        if finding.code not in _BUILD_LOG_NEXT_ACTIONS:
            continue
        sections.append(_BUILD_LOG_TITLES[finding.code][index] + "\n"
                        + next_step + _BUILD_LOG_NEXT_ACTIONS[finding.code][index])
    if len(sections) > 3:
        omitted = len(sections) - 3
        sections = sections[:3] + [(f"{omitted} weitere Hinweise in den technischen Details." if german else
                                   f"{omitted} additional findings in technical details.")]
    if preview.truncated and sections:
        sections.append("Nur Log-Vorschau geprüft." if german else "Only the log preview was checked.")
    return "\n\n".join(sections)


def build_log_search_needle(preview):
    """Return an exact observed text fragment for the existing log search."""
    if preview.findings:
        return preview.findings[0].evidence[0][1]
    if preview.missing_install_files:
        return "missing files: " + preview.missing_install_files[0]
    return ""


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
    complete_lines = preview
    if len(data) > LOG_PREVIEW_BYTES:
        complete_lines = preview.rpartition("\n")[0]
    return LogPreview(preview, len(data) > LOG_PREVIEW_BYTES,
                      missing_install_files(complete_lines), build_log_findings(complete_lines))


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
