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


# Optional local intent, separate from discovered Launchpad identities.
POLICY_KEY = "project_package_policy/v1/"

@dataclass(frozen=True)
class PackageExpectation:
    repository: str
    mode: str = "package"
    recipe: str = ""
    ppa: str = ""
    series: str = ""
    branch: str = ""


def package_expectations(values, project):
    members = {v.casefold(): v for v in project.repositories if not v.endswith("/*")}
    result = []
    for value in values:
        repo = members.get(value.repository.strip().casefold())
        if not repo:
            raise ValueError("Repository ist nicht Teil dieses Projekts.")
        mode = value.mode
        recipe, ppa, series, branch = (v.strip() for v in (value.recipe, value.ppa, value.series, value.branch))
        if mode not in ("package", "github_only"):
            raise ValueError("Unbekannte Paketierungsart.")
        if mode == "github_only":
            recipe = ppa = series = branch = ""
        else:
            if not recipe or not re.fullmatch(LP, recipe):
                raise ValueError("Bitte einen erwarteten Launchpad-Rezeptnamen angeben.")
            if not re.fullmatch(LP + "/" + LP, ppa):
                raise ValueError("PPA bitte als Eigentümer/Name angeben.")
            if not re.fullmatch(LP, series):
                raise ValueError("Bitte eine Ubuntu-Zielserie pro Zeile angeben.")
            if branch and (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch) or ".." in branch or branch.startswith("refs/")):
                raise ValueError("Ungültiger Branchname.")
        rule = PackageExpectation(repo, mode, recipe, ppa, series, branch)
        if rule not in result:
            result.append(rule)
    for rule in result:
        same = [v for v in result if v.repository == rule.repository and v != rule]
        if rule.mode == "github_only" and same:
            raise ValueError("Nur GitHub und erwartete Pakete widersprechen sich.")
        if rule.mode == "package" and any(v.mode == "package" and
                (v.recipe, v.ppa, v.series) == (rule.recipe, rule.ppa, rule.series) for v in same):
            raise ValueError("Widersprüchliche Branch-Erwartung für dasselbe Ziel.")
    return tuple(result)


def load_package_expectations(settings, account, project):
    if not account or not project:
        return ()
    try:
        values = json.loads(settings.value(POLICY_KEY + account.casefold() + "/" + project.id, "[]", type=str))
        members = {r.casefold() for r in project.repositories}
        return package_expectations([PackageExpectation(**v) for v in values
                                     if v["repository"].casefold() in members], project)
    except (ValueError, KeyError, TypeError, AttributeError):
        return ()


def save_package_expectations(settings, account, project, values):
    if not account or not project:
        raise ValueError("Projekt und Launchpad-Konto erforderlich.")
    rules = package_expectations(values, project)
    settings.setValue(POLICY_KEY + account.casefold() + "/" + project.id,
                      json.dumps([asdict(v) for v in rules], ensure_ascii=False))
    return rules


def planned_ppa_targets(settings, account, ppa):
    """Read only existing account-scoped expectations, not project co-membership."""
    return tuple((project.name, rule) for project in load_profiles(settings, account)
                 for rule in load_package_expectations(settings, account, project)
                 if rule.mode == "package" and rule.ppa == ppa)


def planned_repository_targets(settings, account, repository):
    """Reuse the local project policy store, with exact repository membership."""
    return tuple((project.name, rule) for project in repository_policy_projects(settings, account, repository)
                 for rule in load_package_expectations(settings, account, project)
                 if rule.repository.casefold() == repository.casefold())


def repository_policy_projects(settings, account, repository):
    """Exact repository membership; a wildcard alone is not target intent."""
    return tuple(project for project in load_profiles(settings, account)
                 if not repository.endswith("/*") and any(ref.casefold() == repository.casefold()
                                                           for ref in project.repositories))


def save_repository_expectations(settings, account, project_id, repository, values):
    """Replace only this repository's rules in the existing project store."""
    project = next((p for p in repository_policy_projects(settings, account, repository) if p.id == project_id), None)
    if project is None:
        raise ValueError("Repository ist nicht Teil dieses Projekts.")
    values = tuple(values)
    if any(v.repository.casefold() != repository.casefold() for v in values):
        raise ValueError("Repository-Zuordnung hat sich geändert.")
    remaining = tuple(v for v in load_package_expectations(settings, account, project)
                      if v.repository.casefold() != repository.casefold())
    return save_package_expectations(settings, account, project, (*remaining, *values))
