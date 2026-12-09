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
    recipes: tuple[str, ...] = ()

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

def profile(name, repositories=(), projects=(), ppas=(), icon="", identity=None, recipes=()):
    if not name.strip():
        raise ValueError("Project name required")
    return ProjectProfile(identity or uuid4().hex, name.strip(), _items(repositories, GH),
                          _items(projects, LP), _items(ppas, LP + "/" + LP), icon,
                          _items(recipes, r"https://api\.launchpad\.net/devel/~" + LP + r"/\+recipe/" + LP))

def load_profiles(settings, account):
    if not account:
        return ()
    try:
        values = json.loads(settings.value(KEY + account.casefold(), "[]", type=str))
        if not isinstance(values, list):
            return ()
        return tuple(profile(v["name"], v.get("repositories", ()), v.get("projects", ()),
                             v.get("ppas", ()), v.get("icon", ""), v["id"], v.get("recipes", ())) for v in values)
    except (ValueError, KeyError, TypeError, AttributeError):
        return ()

def save_profiles(settings, account, profiles):
    if not account:
        raise ValueError("Launchpad account required")
    settings.setValue(KEY + account.casefold(), json.dumps([asdict(p) for p in profiles], ensure_ascii=False))

def selected_profile(settings, account, profiles):
    if not account:
        return None
    identity = settings.value(KEY + account.casefold() + "/selected", "", type=str)
    return next((p for p in profiles if p.id == identity), None)

def save_selection(settings, account, selected):
    if account:
        settings.setValue(KEY + account.casefold() + "/selected", selected.id if selected else "")

def move_profile(profiles, selected, delta):
    values = list(profiles)
    if selected not in values or delta not in (-1, 1):
        return tuple(values)
    index = values.index(selected)
    target = index + delta
    if 0 <= target < len(values):
        values[index], values[target] = values[target], values[index]
    return tuple(values)


def resource_entries(selected):
    """Stable explicit resource identities, shared by both navigation surfaces."""
    if selected is None:
        return ()
    values = []
    for repo in selected.repositories:
        if repo.endswith("/*"):
            values.append(("GitHub · " + repo, "github_owner", repo[:-2]))
        else:
            values.append(("GitHub · " + repo, "github", repo))
    values.extend(("Launchpad · " + value, "project", value) for value in selected.projects)
    values.extend(("PPA · " + value, "ppa", value) for value in selected.ppas)
    return tuple(values)


def single_navigation_resource(selected, index):
    """Use a project shortcut only when the requested provider has one explicit target."""
    kinds = {0: ("ppa",), 6: ("project",), 7: ("github", "github_owner")}.get(index, ())
    matches = [(kind, value) for _, kind, value in resource_entries(selected) if kind in kinds]
    return matches[0] if len(matches) == 1 else None


# Independent provider identities. Selecting a team never changes the login.
OWNER_KEY = "owner_workspace/v1/"


@dataclass(frozen=True)
class OwnerWorkspace:
    name: str = ""
    github: str = ""
    launchpad: str = ""
    team: bool = False


def owner_workspace(name="", github="", launchpad="", team=False):
    name, github, launchpad = name.strip(), github.strip().lower(), launchpad.strip().lower()
    if github and not re.fullmatch(r"[a-z0-9][a-z0-9-]*", github):
        raise ValueError("Invalid GitHub organization")
    if launchpad and not re.fullmatch(LP, launchpad):
        raise ValueError("Invalid Launchpad team")
    if team and not (github or launchpad):
        raise ValueError("Choose at least one team identity")
    return OwnerWorkspace(name or github or launchpad, github, launchpad, bool(team))


def load_owner_workspace(settings, account):
    if not account:
        return OwnerWorkspace()
    try:
        value = json.loads(settings.value(OWNER_KEY + account.casefold(), "{}", type=str))
        return owner_workspace(**value)
    except (ValueError, TypeError, AttributeError):
        return OwnerWorkspace()


def save_owner_workspace(settings, account, value):
    if account:
        settings.setValue(OWNER_KEY + account.casefold(), json.dumps(asdict(value), ensure_ascii=False))
