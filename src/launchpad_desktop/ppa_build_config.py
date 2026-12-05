"""Explicit public PPA architecture and dependency configuration."""
from dataclasses import dataclass
from urllib.parse import urlsplit

from .launchpad import RecipeChanged, WriteUnconfirmed, _text, public_session
from .operations import _session
from .ppa_admin import _check, _lookup, _public
from .recipe_admin import NameAlreadyUsed


@dataclass(frozen=True)
class ArchitectureInfo:
    name: str
    link: str
    enabled: tuple[str, ...]
    choices: tuple[tuple[str, bool], ...]


def _names(archive):
    return tuple(sorted(p.name for p in archive.processors))


def read_architectures(account, name, cancelled):
    _check(cancelled)
    lp = public_session()
    archive = _public(_lookup(lp, account, name))
    enabled = _names(archive)
    choices = []
    for processor in lp.processors:
        _check(cancelled)
        choices.append((processor.name, bool(processor.supports_virtualized and not processor.restricted)))
    _check(cancelled)
    return ArchitectureInfo(name, archive.self_link, enabled, tuple(sorted(choices)))


def _archive(lp, account, name, link):
    archive = _public(_lookup(lp, account, name))
    if archive.self_link != link:
        raise RecipeChanged()
    return archive


def save_architectures(account, request, cancelled, session_factory=None):
    before, desired = request
    desired = tuple(sorted(set(desired)))
    factory = _session(session_factory)
    _check(cancelled)
    failure = None
    with factory(account) as lp:
        archive = _archive(lp, account, before.name, before.link)
        actual = _names(archive)
        if actual == desired:
            return before.name
        if actual != before.enabled:
            raise RecipeChanged()
        processors = []
        for name in desired:
            _check(cancelled)
            processor = lp.processors.getByName(name=name)
            if processor is None or processor.name != name:
                raise RecipeChanged()
            processors.append(processor)
        _check(cancelled)
        try:
            archive.setProcessors(processors=processors)
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            if _names(_archive(lp, account, before.name, before.link)) == desired:
                return before.name
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure


@dataclass(frozen=True)
class DependencyChange:
    name: str
    link: str
    action: str
    dependency: str
    pocket: str = "Release"
    component: str = "main"
    priority: int = 500
    previous: tuple[str, ...] | None = None


def _source(lp, value):
    if value.startswith("https://"):
        parsed = urlsplit(value)
        parts = parsed.path.split("/")
        if (parsed.netloc != "api.launchpad.net" or parsed.query or parsed.fragment
                or len(parts) != 6 or parts[1] != "devel" or not parts[2].startswith("~")
                or parts[3:5] != ["ubuntu", "+archive"]):
            raise ValueError("Expected public Ubuntu PPA link")
        owner, name = parts[2][1:], parts[5]
    else:
        owner, name = value.removeprefix("~").split("/", 1)
    if not owner or not name or "/" in name:
        raise ValueError("Expected owner/ppa")
    archive = _public(_lookup(lp, owner, name))
    if value.startswith("https://") and archive.self_link != value:
        raise RecipeChanged()
    return archive


def _dependency(archive, source):
    try:
        entry = archive.getArchiveDependency(dependency=source)
    except Exception as exc:
        if str(getattr(getattr(exc, "response", None), "status", getattr(exc, "code", ""))) == "404":
            return None
        raise
    if entry is not None and (entry.archive_link != archive.self_link or entry.dependency_link != source.self_link):
        raise RecipeChanged()
    return entry


def _signature(entry):
    if entry is None:
        return None
    return tuple(_text(getattr(entry, field)) for field in ("dependency_link", "pocket", "component_name", "pin_priority"))


def change_dependency(account, request, cancelled, session_factory=None):
    if request.action not in ("add", "priority", "remove"):
        raise ValueError("Unknown dependency action")
    factory = _session(session_factory)
    _check(cancelled)
    failure = None
    with factory(account) as lp:
        archive = _archive(lp, account, request.name, request.link)
        source = _source(lp, request.dependency)
        if source.self_link == archive.self_link:
            raise ValueError("A PPA cannot depend on itself")
        entry = _dependency(archive, source)
        actual = _signature(entry)
        if request.action == "add":
            if entry is not None:
                raise NameAlreadyUsed()
            desired = (source.self_link, request.pocket, request.component, str(request.priority))
        else:
            if actual is None or actual != request.previous:
                raise RecipeChanged()
            desired = None if request.action == "remove" else (*actual[:3], str(request.priority))
        if actual == desired:
            return request.name
        source_link = source.self_link
        _check(cancelled)
        try:
            if request.action == "add":
                archive.addArchiveDependency(dependency=source, pocket=request.pocket,
                                             component=request.component, pin_priority=request.priority)
            elif request.action == "remove":
                archive.removeArchiveDependency(dependency=source)
            else:
                entry.pin_priority = request.priority
                entry.lp_save()
        except Exception as exc:
            failure = exc
    try:
        with factory(account) as lp:
            archive = _archive(lp, account, request.name, request.link)
            source = _source(lp, source_link)
            if _signature(_dependency(archive, source)) == desired:
                return request.name
    except Exception as exc:
        raise WriteUnconfirmed() from exc
    raise WriteUnconfirmed() from failure
