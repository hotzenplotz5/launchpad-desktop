"""Build dashboard and commands; Launchpad objects stay in the worker."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from .dashboard_metrics import DashboardMetrics
from .launchpad import (
    BUILD_HEADERS, Cancelled, RecipeChanged, WriteUnconfirmed,
    _api_link, _page, _tail, _text, binary_build_row, public_session,
)


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def dashboard(account, ppa, offset, cancelled):
    _check(cancelled)
    lp = public_session()
    archive = lp.people[account].getPPAByName(name=ppa)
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
    return FailedBuild(kind, link, _text(getattr(build, "build_log_url", "") or
                                      getattr(build, "upload_log_url", "")),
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


def _details(build, kind, link):
    expected_type = {"binary": "build", "recipe": "source_package_recipe_build"}[kind]
    if (build.resource_type_link.rsplit("#", 1)[-1] != expected_type
            or build.self_link != link):
        raise ValueError("Unexpected build resource")
    return BuildDetails(
        link, kind, _text(build.title), _text(build.archive_link),
        _tail(build.distro_series_link),
        _text(build.arch_tag) if kind == "binary" else "Quellpaket",
        _text(build.buildstate), _text(build.datecreated), _text(build.date_started),
        _text(build.datebuilt), _text(build.duration), _text(build.web_link),
        _text(build.build_log_url or build.upload_log_url),
        bool(build.can_be_retried), bool(build.can_be_cancelled),
    )


def read_build(link, kind, cancelled):
    _check(cancelled)
    lp = public_session()
    result = _details(lp.load(_api_link(link)), kind, link)
    _check(cancelled)
    return result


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
