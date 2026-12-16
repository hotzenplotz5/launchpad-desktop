"""Build dashboard and commands; Launchpad objects stay in the worker."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import re

from .dashboard_metrics import DashboardMetrics
from .launchpad import (
    BUILD_HEADERS, Cancelled, DetailPage, RecipeChanged, WriteUnconfirmed,
    _api_link, _page, _tail, _text, binary_build_row, preferred_build_log, public_session,
)


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


CURRENT_BUILD_LIMIT = 250
ACTIVE_BUILD_STATES = frozenset(("Needs building", "Currently building", "Gathering build output",
                                "Uploading build", "Cancelling build"))
SUPERSEDED_BUILD_STATE = "Build for superseded Source"


def _version_parts(value):
    """Debian Policy 5.6.12: epoch, upstream version, Debian revision."""
    epoch, sep, version = value.partition(":")
    if sep:
        if not re.fullmatch(r"[0-9]+", epoch):
            raise ValueError("Invalid Debian epoch")
        epoch = int(epoch)
    else:
        version, epoch = epoch, 0
    upstream, sep, revision = version.rpartition("-")
    if not sep:
        upstream, revision = revision, "0"
    if (not re.fullmatch(r"[0-9][A-Za-z0-9.+:~\-]*", upstream)
            or not re.fullmatch(r"[A-Za-z0-9+.~]+", revision)):
        raise ValueError("Invalid Debian version")
    return epoch, upstream, revision


def _version_order(char):
    if char == "~":
        return -1
    if not char or "0" <= char <= "9":
        return 0
    return ord(char) if char.isascii() and char.isalpha() else ord(char) + 256


def _compare_version_part(left, right):
    i = j = 0
    while i < len(left) or j < len(right):
        while ((i < len(left) and not left[i].isdigit())
               or (j < len(right) and not right[j].isdigit())):
            a = _version_order(left[i] if i < len(left) else "")
            b = _version_order(right[j] if j < len(right) else "")
            if a != b:
                return (a > b) - (a < b)
            if i < len(left):
                i += 1
            if j < len(right):
                j += 1
        start_i, start_j = i, j
        while i < len(left) and left[i].isdigit():
            i += 1
        while j < len(right) and right[j].isdigit():
            j += 1
        a, b = left[start_i:i].lstrip("0"), right[start_j:j].lstrip("0")
        if len(a) != len(b):
            return (len(a) > len(b)) - (len(a) < len(b))
        if a != b:
            return (a > b) - (a < b)
    return 0


def compare_debian_versions(left, right):
    a, b = _version_parts(left), _version_parts(right)
    return ((a[0] > b[0]) - (a[0] < b[0])
            or _compare_version_part(a[1], b[1])
            or _compare_version_part(a[2], b[2]))


def _build_date(value):
    try:
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return date if date.tzinfo else date.replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return None


def current_build_snapshot(archive, ppa, cancelled, observed, *, scope=None):
    """One bounded unfiltered collection read, grouped before any status filter.

    Never infer a newer version from dates alone. An ambiguous identity or
    exhausted read budget makes the aggregate unknown, not zero.
    """
    _check(cancelled)
    filters = {"source_name": scope[0]} if scope else {}
    records = archive.getBuildRecords(**filters)[:CURRENT_BUILD_LIMIT + 1]
    complete = len(records) <= CURRENT_BUILD_LIMIT
    rows = []
    groups = {}
    unknown = []
    seen = set()
    for build in records[:CURRENT_BUILD_LIMIT]:
        _check(cancelled)
        if scope and (getattr(build, "source_package_name", None),
                      getattr(build, "distro_series_link", None),
                      getattr(build, "arch_tag", None),
                      getattr(build, "archive_link", None)) != scope:
            continue
        row = binary_build_row(build, ppa)
        if row.build_link and row.build_link in seen:
            complete = False
            continue
        if row.build_link:
            seen.add(row.build_link)
        index = len(rows)
        rows.append(row)
        name, version, series, arch = row.cells[:4]
        key = (name, _text(build.distro_series_link), arch)
        try:
            _version_parts(version)
            if not all(key) or not row.build_link:
                raise ValueError("Incomplete identity")
        except ValueError:
            unknown.append(index)
            complete = False
            continue
        groups.setdefault(key, []).append(index)
    selected = set(unknown)
    for indices in groups.values():
        best = [indices[0]]
        for index in indices[1:]:
            left, right = rows[index], rows[best[0]]
            order = compare_debian_versions(left.cells[1], right.cells[1])
            if order > 0:
                best = [index]
            elif order == 0:
                best.append(index)
        # Compare dates only after selecting the highest Debian version.
        # If any equal-version timestamp is unknown, no attempt can be
        # safely dismissed merely because a different timestamp is newer.
        if len(best) > 1:
            dates = [_build_date(rows[index].cells[5]) for index in best]
            if all(date is not None for date in dates):
                latest = max(dates)
                best = [index for index, date in zip(best, dates) if date == latest]
        if len(best) > 1:
            complete = False
        selected.update(index for index in best
                        if rows[index].cells[4] != SUPERSEDED_BUILD_STATE)
    current = tuple(row for index, row in enumerate(rows) if index in selected)
    states = [row.cells[4] for row in current]
    historical = len(rows) - len(current)
    counts = (len(current), sum(s in ACTIVE_BUILD_STATES for s in states),
              sum(s in FAILED_BUILD_STATES and s != "Cancelled build" for s in states),
              states.count("Successfully built"), historical)
    metrics = DashboardMetrics(ppa, counts if complete else (None,) * 5, observed, current=True)
    note = (f"{len(current)} aktuelle Builds · {historical} historische Builds ausgeblendet"
            if complete else f"Teilansicht: {len(rows)} Builddatensätze geprüft · "
            "weitere oder nicht eindeutig zuordenbare Builds möglich. Gesamtzähler unbekannt.")
    return current, metrics, note


def newer_successful_build(archive, failed, cancelled):
    """Reuse current-build ordering for one exact binary target, not its date.

    A newer failed/pending or ambiguous current attempt is not evidence that
    the old error is resolved. A successful build is not publication proof.
    """
    scope = tuple(getattr(failed, key, None) for key in
                  ("source_package_name", "distro_series_link", "arch_tag", "archive_link"))
    version = getattr(failed, "source_package_version", None)
    if (not all(isinstance(value, str) and value for value in (*scope, version))
            or getattr(archive, "self_link", None) != scope[-1]):
        return None
    rows, _, _ = current_build_snapshot(archive, scope[-1].rsplit("/", 1)[-1],
                                         cancelled, "", scope=scope)
    if len(rows) != 1 or rows[0].cells[4] != "Successfully built":
        return None
    try:
        return rows[0] if compare_debian_versions(rows[0].cells[1], version) > 0 else None
    except ValueError:
        return None


def dashboard(account, ppa, offset, cancelled, *, current=False):
    _check(cancelled)
    lp = public_session()
    archive = lp.people[account].getPPAByName(name=ppa)
    if current:
        observed = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rows, metrics, note = current_build_snapshot(archive, ppa, cancelled, observed)
        return DetailPage(f"{ppa} · Aktuelle Builds", BUILD_HEADERS, rows, 0, False,
                          note, dashboard_metrics=metrics)
    counts = archive.getBuildCounters(include_needsbuild=True)
    _check(cancelled)
    # These are server counters, not a sum of the visible page or recipe builds.
    metrics = DashboardMetrics.from_counters(
        ppa, counts, datetime.now(timezone.utc).isoformat(timespec="seconds"))
    page = _page(archive.getBuildRecords(), offset, cancelled,
                 lambda build: binary_build_row(build, ppa),
                 f"{ppa} · Build-Dashboard (Binär-Builds)", BUILD_HEADERS)
    return replace(page, summary=metrics.summary(), dashboard_metrics=metrics)


@dataclass(frozen=True)
class FailedBuild:
    """Observed failed build identity, independent of the last successful build."""
    kind: str
    link: str
    log_url: str
    state: str
    architecture: str = ""


FAILED_BUILD_STATES = frozenset(("Failed to build", "Failed to upload", "Chroot problem", "Dependency wait", "Cancelled build"))


def failed_build_reference(build, kind):
    if build is None or build.buildstate not in FAILED_BUILD_STATES:
        return None
    link = _text(getattr(build, "self_link", ""))
    if not link:
        return None
    return FailedBuild(kind, link, preferred_build_log(build),
                       _text(build.buildstate),
                       _text(getattr(build, "arch_tag", "")) if kind == "binary" else "")


@dataclass(frozen=True)
class BuildDetails:
    link: str
    kind: str
    title: str
    archive: str
    series: str
    architecture: str
    state: str
    created: str
    started: str
    finished: str
    duration: str
    web_link: str
    log_url: str
    can_retry: bool
    can_cancel: bool
    source_publication_link: str = ""
    source_name: str = ""
    source_version: str = ""

    @property
    def has_source_publication(self):
        return self.can_lookup_source_publication and bool(self.source_publication_link)

    @property
    def can_lookup_source_publication(self):
        return self.kind == "binary" and bool(self.link and self.source_name
                                              and self.source_version and self.series and self.archive)


def _details(build, kind, link):
    expected_type = {"binary": "build", "recipe": "source_package_recipe_build"}[kind]
    if (build.resource_type_link.rsplit("#", 1)[-1] != expected_type
            or build.self_link != link):
        raise ValueError("Unexpected build resource")
    source_link = getattr(build, "current_source_publication_link", None) if kind == "binary" else None
    source_link = source_link if isinstance(source_link, str) else ""
    return BuildDetails(
        link, kind, _text(build.title), _text(build.archive_link),
        _tail(build.distro_series_link),
        _text(build.arch_tag) if kind == "binary" else "Quellpaket",
        _text(build.buildstate), _text(build.datecreated), _text(build.date_started),
        _text(build.datebuilt), _text(build.duration), _text(build.web_link),
        preferred_build_log(build),
        bool(build.can_be_retried), bool(build.can_be_cancelled), source_link,
        _text(getattr(build, "source_package_name", "")) if kind == "binary" else "",
        _text(getattr(build, "source_package_version", "")) if kind == "binary" else "",
    )


def read_build(link, kind, cancelled):
    _check(cancelled)
    lp = public_session()
    result = _details(lp.load(_api_link(link)), kind, link)
    _check(cancelled)
    return result


def read_scoped_recipe_build(link, archive, series, cancelled):
    """Read the exact receipt target, never guess from the recipe history."""
    details = read_build(link, "recipe", cancelled)
    if (not archive or not series or details.link != link or details.kind != "recipe"
            or details.archive != archive or details.series != series.rstrip("/").rsplit("/", 1)[-1]):
        raise ValueError("Build target does not match the synchronization receipt")
    return details


def _same_attempt(before, current):
    return (before.link, before.kind, before.archive, before.series,
            before.architecture, before.state, before.started, before.finished) == (
            current.link, current.kind, current.archive, current.series,
            current.architecture, current.state, current.started, current.finished)


def change_build(account, request, cancelled, session_factory=None):
    """Retry/cancel exactly the reviewed build, then verify in a fresh session."""
    before, action = request
    if action not in ("retry", "cancel"):
        raise ValueError("Unknown build command")
    _api_link(before.link)
    if session_factory is None:
        from .auth import authenticated_session
        session_factory = authenticated_session
    _check(cancelled)
    failure = None
    with session_factory(account) as lp:
        build = lp.load(before.link)
        current = _details(build, before.kind, before.link)
        if not _same_attempt(before, current):
            raise RecipeChanged("Build has changed")
        if not (current.can_retry if action == "retry" else current.can_cancel):
            raise RecipeChanged("Build action no longer available")
        _check(cancelled)
        try:
            if action == "retry":
                build.retry()
            else:
                build.cancel()
        except Exception as exc:
            failure = exc
    # Never resend the POST on an ambiguous response.
    try:
        with session_factory(account) as lp:
            after = _details(lp.load(before.link), before.kind, before.link)
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    if action == "cancel":
        confirmed = after.state in ("Cancelling build", "Cancelled build")
    else:
        confirmed = (not _same_attempt(before, after)
                     and after.state in ("Needs building", "Currently building",
                                         "Gathering build output", "Uploading build",
                                         "Successfully built"))
    if not confirmed:
        raise WriteUnconfirmed() from failure
    return after
