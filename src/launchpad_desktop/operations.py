"""Explicit package copy and recipe commands using the existing Launchpad adapter."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from .launchpad import Cancelled, RecipeChanged, WriteUnconfirmed, _api_link, public_session, DetailRow, BinaryPublicationRow, _page, _text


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
    observed_binaries: tuple = ()
    checked_at: str = ""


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


def _binary_rows(record):
    if record is None:
        return ()
    return tuple(sorted({
        (b.binary_package_name, b.binary_package_version,
         b.distro_arch_series_link.rstrip("/").rsplit("/", 1)[-1], b.status)
        for b in record.getPublishedBinaries()
    }))


def _copy_status(lp, request, expected, state, account=None):
    target = lp.people[account or lp.me.name].getPPAByName(name=request.target)
    series = lp.distributions["ubuntu"].getSeries(name_or_version=request.to_series)
    publication = _publication(target, series, request.name, request.version, "Release")
    if publication is None:
        if state in ("published", "source_published"):
            state = "not_published"
        return CopyResult(request, state, expected, expected)
    if not request.include_binaries:
        return CopyResult(request, "published")
    observed = _binary_rows(publication)
    published = {row[:3] for row in observed if row[3] == "Published"}
    missing = tuple(sorted(set(expected) - published))
    return CopyResult(request, "published" if expected and not missing else "source_published",
                      expected, missing, observed)


def copy_package(account, request, cancelled, session_factory=None, record_intent=None):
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
            return replace(initial, checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        _check(cancelled)
        state = "accepted"
        if record_intent is not None:
            record_intent(CopyResult(request, "unconfirmed", expected, expected))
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
        return replace(_copy_status(lp, result.request, result.expected_binaries, result.state),
                       checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))


def save_recipe_text(account, request, cancelled, session_factory=None, *, verify=None):
    link, expected, new_text = request
    _api_link(link)
    factory = _session(session_factory)
    _check(cancelled)
    failure = None
    with factory(account) as lp:
        recipe = lp.load(link)
        if verify is not None:
            verify(lp, recipe)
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
            recipe = lp.load(link)
            if verify is not None:
                verify(lp, recipe)
            if recipe.recipe_text == new_text:
                return link
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure


def request_recipe_build(account, request, cancelled, session_factory=None, *, target_owner=None, expected_archive=None, verify=None):
    link, archive_name, series_name = request
    _api_link(link)
    _check(cancelled)
    with _session(session_factory)(account) as lp:
        recipe = lp.load(link)
        person = lp.people[target_owner or account]
        archive = person.getPPAByName(name=archive_name)
        if target_owner and (recipe.owner_link != person.self_link or archive.self_link != expected_archive
                             or recipe.daily_build_archive_link != expected_archive):
            raise RecipeChanged("Team recipe or target PPA changed")
        series = lp.distributions["ubuntu"].getSeries(name_or_version=series_name)
        _check(cancelled)
        if verify is not None:
            verify(lp, recipe, archive, series)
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


def compare_publications(account, request, cancelled):
    """Compare today's visible source and target; never submit a copy."""
    _check(cancelled)
    lp = public_session()
    source = lp.people[account].getPPAByName(name=request.source)
    series = lp.distributions["ubuntu"].getSeries(name_or_version=request.from_series)
    publication = _publication(source, series, request.name, request.version, request.from_pocket)
    if publication is None:
        raise RecipeChanged("Source publication no longer available")
    expected = _binaries(publication) if request.include_binaries else ()
    _check(cancelled)
    result = _copy_status(lp, request, expected, "not_published", account)
    return replace(result, checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))


def list_binary_publications(account, ppa, offset, cancelled, binary_name="", status="Published"):
    _check(cancelled)
    lp = public_session()
    archive = lp.people[account].getPPAByName(name=ppa)
    filters = {"status": status} if status else {}
    if binary_name:
        filters.update(binary_name=binary_name, exact_match=True)
    records = archive.getPublishedBinaries(**filters)

    def row(record):
        parts = record.distro_arch_series_link.rstrip("/").split("/")
        build_link = _text(getattr(record, "build_link", ""))
        return BinaryPublicationRow((record.binary_package_name, record.binary_package_version,
                                     parts[-2], parts[-1], record.pocket, record.status),
                                    build_link=build_link, build_kind="binary" if build_link else "",
                                    publication_link=_text(getattr(record, "self_link", "")))

    return _page(records, offset, cancelled, row, f"{ppa} · Binärpublikationen ({status or 'alle'})",
                 ("Binärpaket", "Version", "Ubuntu-Serie", "Architektur", "Pocket", "Status"))


def remove_publication(account, request, cancelled, session_factory=None):
    """Remove only the selected source publication, including its binaries."""
    archive_name, publication, comment = request
    _check(cancelled)
    factory = _session(session_factory)
    link = _api_link(publication.link)
    failure = None
    with factory(account) as lp:
        archive = lp.people[account].getPPAByName(name=archive_name)
        record = lp.load(link)
        if (record.archive_link != archive.self_link
                or record.source_package_name != publication.name
                or record.source_package_version != publication.version
                or record.distro_series_link.rstrip("/").rsplit("/", 1)[-1] != publication.series
                or record.pocket != publication.pocket):
            raise RecipeChanged()
        if record.status == "Deleted":
            return "Deleted"
        if record.status != "Published":
            raise RecipeChanged()
        if record.scheduled_deletion_date or record.date_made_pending:
            return "Scheduled"
        _check(cancelled)
        try:
            record.requestDeletion(removal_comment=comment)
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            record = lp.load(link)
            if record.status == "Deleted":
                return "Deleted"
            if record.scheduled_deletion_date or record.date_made_pending:
                return "Scheduled"
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure
