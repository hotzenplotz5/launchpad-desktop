"""Public Ubuntu PPA administration through the existing authenticated adapter."""
from dataclasses import dataclass
import re

from .launchpad import Cancelled, RecipeChanged, WriteUnconfirmed, _text, public_session
from .operations import _session
from .recipe_admin import NameAlreadyUsed


@dataclass(frozen=True)
class PPASettings:
    displayname: str
    description: str
    publish: bool
    build_debug_symbols: bool
    publish_debug_symbols: bool


@dataclass(frozen=True)
class PPAInfo:
    name: str
    link: str
    settings: PPASettings
    status: str
    processors: tuple[str, ...] | None = None
    dependencies: tuple[tuple[str, ...], ...] | None = None
    dependencies_more: bool = False


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _lookup(lp, account, name):
    person = lp.people[account]
    ubuntu = lp.distributions["ubuntu"]
    try:
        archive = person.getPPAByName(name=name, distribution=ubuntu)
    except Exception as exc:
        if str(getattr(getattr(exc, "response", None), "status", "")) == "404":
            return None
        raise
    if archive is not None and (archive.name != name or archive.owner_link != person.self_link
                                or archive.distribution_link != ubuntu.self_link):
        raise RecipeChanged()
    return archive


def _settings(archive):
    return PPASettings(_text(archive.displayname), _text(archive.description),
                       archive.publish, archive.build_debug_symbols, archive.publish_debug_symbols)


def _public(archive):
    if archive is None or archive.private is not False:
        raise RecipeChanged()
    return archive


def read_ppa(account, name, cancelled):
    _check(cancelled)
    archive = _public(_lookup(public_session(), account, name))
    settings = _settings(archive)
    processors = dependencies = None
    more = False
    try:
        processors = tuple(sorted(_text(p.name) for p in archive.processors))
    except Exception:
        _check(cancelled)
    _check(cancelled)
    try:
        batch = archive.dependencies[:51]
        dependencies = tuple((_text(d.dependency_link), _text(d.pocket), _text(d.component_name),
                              _text(d.pin_priority)) for d in batch[:50])
        more = len(batch) > 50
    except Exception:
        _check(cancelled)
    _check(cancelled)
    return PPAInfo(name, archive.self_link, settings, _text(archive.status), processors, dependencies, more)


def save_ppa(account, request, cancelled, session_factory=None):
    before, desired = request
    factory = _session(session_factory)
    _check(cancelled)
    failure = None
    with factory(account) as lp:
        archive = _public(_lookup(lp, account, before.name))
        actual = _settings(archive)
        if archive.self_link != before.link:
            raise RecipeChanged()
        if actual == desired:
            return before.name
        if actual != before.settings:
            raise RecipeChanged()
        for field in PPASettings.__dataclass_fields__:
            if getattr(actual, field) != getattr(desired, field):
                setattr(archive, field, getattr(desired, field))
        _check(cancelled)
        try:
            archive.lp_save()
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            archive = _public(_lookup(lp, account, before.name))
            if archive.self_link == before.link and _settings(archive) == desired:
                return before.name
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure


def create_ppa(account, request, cancelled, session_factory=None):
    name, title, description = request
    if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", name) or not title.strip():
        raise ValueError("Invalid PPA name or title")
    factory = _session(session_factory)
    _check(cancelled)
    failure = None
    with factory(account) as lp:
        if _lookup(lp, account, name) is not None:
            raise NameAlreadyUsed()
        _check(cancelled)
        try:
            lp.people[account].createPPA(name=name, displayname=title, description=description,
                                         distribution=lp.distributions["ubuntu"], private=False)
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            archive = _public(_lookup(lp, account, name))
            if _text(archive.displayname) == title and _text(archive.description) == description:
                return name
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure
