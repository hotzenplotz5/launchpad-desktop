"""Local project bookmarks; no credentials or remote mutations."""
from dataclasses import dataclass, asdict
import json
import re
from uuid import uuid4

KEY = "project_profiles/v1/"
LP = r"[a-z0-9][a-z0-9.+-]*"
GH = r"[A-Za-z0-9][A-Za-z0-9-]*/(?:[A-Za-z0-9_.-]+|\*)"

@dataclass(frozen=True)
class ProjectProfile:
    id: str
    name: str
    repositories: tuple[str, ...] = ()
    projects: tuple[str, ...] = ()
    ppas: tuple[str, ...] = ()
    icon: str = ""

def _items(values, pattern):
    result = []
    for value in values:
        value = value.strip()
        if not value:
            continue
        if not re.fullmatch(pattern, value) or any(part in (".", "..") for part in value.split("/")):
            raise ValueError("Invalid resource: " + value)
        if value.casefold() not in {v.casefold() for v in result}:
            result.append(value)
    return tuple(result)

def profile(name, repositories=(), projects=(), ppas=(), icon="", identity=None):
    if not name.strip():
        raise ValueError("Project name required")
    return ProjectProfile(identity or uuid4().hex, name.strip(), _items(repositories, GH),
                          _items(projects, LP), _items(ppas, LP + "/" + LP), icon)

def load_profiles(settings, account):
    if not account:
        return ()
    try:
        values = json.loads(settings.value(KEY + account.casefold(), "[]", type=str))
        if not isinstance(values, list):
            return ()
        return tuple(profile(v["name"], v.get("repositories", ()), v.get("projects", ()),
                             v.get("ppas", ()), v.get("icon", ""), v["id"]) for v in values)
    except (ValueError, KeyError, TypeError, AttributeError):
        return ()

def save_profiles(settings, account, profiles):
    if not account:
        raise ValueError("Launchpad account required")
    settings.setValue(KEY + account.casefold(), json.dumps([asdict(p) for p in profiles], ensure_ascii=False))
