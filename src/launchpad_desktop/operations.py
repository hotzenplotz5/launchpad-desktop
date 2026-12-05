"""Explicit package copy and recipe commands using the existing Launchpad adapter."""
from dataclasses import dataclass

from .launchpad import Cancelled, RecipeChanged, WriteUnconfirmed, _api_link, public_session


@dataclass(frozen=True)
class Choices:
    archives: tuple[str, ...]
    series: tuple[str, ...]


@dataclass(frozen=True)
class CopyRequest:
    source: str
    target: str
    name: str
    version: str
    from_series: str
    to_series: str
    from_pocket: str
    include_binaries: bool


@dataclass(frozen=True)
class CopyResult:
    request: CopyRequest
    state: str
    expected_binaries: tuple = ()
    missing_binaries: tuple = ()


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def read_choices(account, cancelled):
    _check(cancelled)
    lp = public_session()
    archives = tuple(sorted(a.name for a in lp.people[account].ppas))
    series = tuple(s.name for s in lp.distributions["ubuntu"].series if s.active)
    _check(cancelled)
    return Choices(archives, series)


def _session(factory):
    if factory is None:
        from .auth import authenticated_session
        return authenticated_session
    return factory


def _publication(archive, series, name, version, pocket):
    records = archive.getPublishedSources(source_name=name, version=version,
                                          exact_match=True, distro_series=series,
                                          pocket=pocket, status="Published")
    return next(iter(records), None)


def _binaries(record):
    if record is None:
        return ()
    return tuple(sorted({
        (b.binary_package_name, b.binary_package_version,
         b.distro_arch_series_link.rstrip("/").rsplit("/", 1)[-1])
        for b in record.getPublishedBinaries() if b.status == "Published"
    }))


def _copy_status(lp, request, expected, state):
    target = lp.people[lp.me.name].getPPAByName(name=request.target)
    series = lp.distributions["ubuntu"].getSeries(name_or_version=request.to_series)
    publication = _publication(target, series, request.name, request.version, "Release")
    if publication is None:
        if state in ("published", "source_published"):
            state = "not_published"
        return CopyResult(request, state, expected, expected)
    if not request.include_binaries:
        return CopyResult(request, "published")
    missing = tuple(sorted(set(expected) - set(_binaries(publication))))
    return CopyResult(request, "published" if expected and not missing else "source_published",
                      expected, missing)


def copy_package(account, request, cancelled, session_factory=None):
    """Submit exactly one asynchronous copy, never move or delete the source."""
    factory = _session(session_factory)
    if request.source == request.target and request.from_series == request.to_series and request.from_pocket == "Release":
        raise ValueError("Source and destination are identical")
    _check(cancelled)
    with factory(account) as lp:
        person = lp.people[account]
        source = person.getPPAByName(name=request.source)
        target = person.getPPAByName(name=request.target)
        series = lp.distributions["ubuntu"].getSeries(name_or_version=request.from_series)
        publication = _publication(source, series, request.name, request.version, request.from_pocket)
        if publication is None:
            raise RecipeChanged("Source publication no longer available")
        expected = _binaries(publication) if request.include_binaries else ()
        initial = _copy_status(lp, request, expected, "not_published")
        if initial.state in ("published", "source_published"):
            return initial
        _check(cancelled)
        state = "accepted"
        try:
            target.copyPackage(from_archive=source, source_name=request.name,
                               version=request.version, from_series=request.from_series,
                               from_pocket=request.from_pocket, to_series=request.to_series,
                               to_pocket="Release", include_binaries=request.include_binaries,
                               move=False)
        except Exception:
            state = "unconfirmed"
    result = CopyResult(request, state, expected, expected)
    try:
        return check_copy(account, result, cancelled, factory)
    except Exception:
        return result


def check_copy(account, result, cancelled, session_factory=None):
    _check(cancelled)
    with _session(session_factory)(account) as lp:
        return _copy_status(lp, result.request, result.expected_binaries, result.state)


def save_recipe_text(account, request, cancelled, session_factory=None):
    link, expected, new_text = request
    _api_link(link)
    factory = _session(session_factory)
    _check(cancelled)
    failure = None
    with factory(account) as lp:
        recipe = lp.load(link)
        if recipe.recipe_text == new_text:
            return link
        if recipe.recipe_text != expected:
            raise RecipeChanged()
        _check(cancelled)
        recipe.recipe_text = new_text
        try:
            recipe.lp_save()
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            if lp.load(link).recipe_text == new_text:
                return link
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure


def request_recipe_build(account, request, cancelled, session_factory=None):
    link, archive_name, series_name = request
    _api_link(link)
    _check(cancelled)
    with _session(session_factory)(account) as lp:
        recipe = lp.load(link)
        archive = lp.people[account].getPPAByName(name=archive_name)
        series = lp.distributions["ubuntu"].getSeries(name_or_version=series_name)
        _check(cancelled)
        try:
            build = recipe.requestBuild(archive=archive, distroseries=series, pocket="Release")
            return str(build.self_link), str(build.buildstate)
        except Exception as exc:
            # Read pending requests without repeating the POST. A matching build
            # cannot be attributed to this request without a returned identity.
            try:
                recipe.getPendingBuildInfo()
            except Exception:
                pass
            raise WriteUnconfirmed() from exc
