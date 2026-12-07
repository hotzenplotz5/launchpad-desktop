"""Shared, explicit GitHub-to-Launchpad package refresh."""
from dataclasses import dataclass, replace
import re
import sqlite3
from urllib.parse import quote

from .git_discovery import _github_get, _repo_path
from .launchpad import Cancelled, DetailPage, DetailRow, RecipeChanged, WriteUnconfirmed, _api_link, public_session
from .operations import request_recipe_build
from .project_overview import github_source_name, _sha
from .recipe_admin import read_import, request_import
from .repository_links import repository_recipes, account_recipe_matches, HEADERS

ACTIONABLE = ("import_available", "build_available")
LABELS = {
    "import_available": "Aktualisierbar: Git-Import fehlt",
    "import_waiting": "Import angefordert / unbestätigt · erneut prüfen",
    "build_available": "Aktualisierbar: Rezept veraltet",
    "building": "Build läuft / wartet",
    "import_current": "Import aktuell; Paketstand nicht nachgewiesen",
    "unknown": "Paketstand unbekannt",
    "diverged": "Refs abweichend; kein bestätigter neuerer Stand",
    "failed": "Letzter Recipe-Build fehlgeschlagen",
}


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


@dataclass(frozen=True)
class RefreshTarget:
    github: str
    repository: str
    recipe: str
    name: str
    text: str
    import_link: str
    branch: str
    github_sha: str
    imported_sha: str
    archive: str
    series: str
    state: str

    @property
    def target(self):
        return self.name + " · " + self.archive + " · " + self.series

    @property
    def identity(self):
        return (self.github, self.repository, self.recipe, self.text,
                self.import_link, self.branch, self.github_sha, self.archive, self.series)


@dataclass(frozen=True)
class RefreshRow(DetailRow):
    reviewed: RefreshTarget | None = None


def recipe_branch(text, repo):
    """Recognize simple recipes; never substitute default branch for a pin."""
    lines = [line.strip() for line in text.splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    if len(lines) != 1:
        return ""
    fields = lines[0].split()
    if len(fields) not in (1, 2):
        return ""
    name = str(repo.unique_name).removeprefix("lp:")
    aliases = {"lp:" + name, "https://git.launchpad.net/" + name,
               "git://git.launchpad.net/" + name}
    # Launchpad exposes its canonical default-repository shortcut and HTTPS URL.
    aliases.update(value for value in (getattr(repo, "git_identity", ""),
                                        getattr(repo, "git_https_url", "")) if value)
    if fields[0] not in aliases:
        return ""
    path = fields[1] if len(fields) == 2 else str(repo.default_branch or "")
    if len(fields) == 1 and not path.startswith("refs/heads/"):
        return ""
    branch = path.removeprefix("refs/heads/")
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch)
            or ".." in branch or branch.startswith("refs/")
            or re.fullmatch(r"[0-9a-fA-F]{7,40}", branch)):
        return ""
    return branch


def _state(head, imported, comparison, stale, pending, last_failed):
    if pending:
        return "building"
    if not head or not imported:
        return "unknown"
    if head != imported:
        return "import_available" if comparison == "ahead" else "diverged"
    if stale is True:
        return "build_available"
    if last_failed:
        return "failed"
    return "import_current" if stale is False else "unknown"


def review_recipe(account, github, repository, recipe_link, cancelled):
    _check(cancelled)
    lp = public_session()
    repo = lp.load(_api_link(repository))
    recipe = lp.load(_api_link(recipe_link))
    person = lp.people[account]
    if (repo.self_link != repository or recipe.self_link != recipe_link
            or recipe.base_git_repository_link != repository
            or recipe.owner_link != person.self_link or not repo.code_import_link):
        raise RecipeChanged("Recipe/import association or owner not confirmed")
    entry = lp.load(_api_link(repo.code_import_link))
    if (entry.git_repository_link != repository
            or github_source_name(entry.url).casefold() != github.casefold()
            or entry.review_status != "Reviewed"):
        raise RecipeChanged("Reviewed GitHub import not confirmed")
    branch = recipe_branch(recipe.recipe_text, repo)
    head = imported = comparison = ""
    if branch:
        response, _ = _github_get(_repo_path(github) + "/branches/" + quote(branch, safe=""), cancelled)
        head = _sha((response.get("commit") or {}).get("sha")) if response.get("name") == branch else ""
        ref = repo.getRefByPath(path="refs/heads/" + branch)
        if ref is not None:
            imported = _sha(ref.commit_sha1)
        if head and imported and head != imported:
            response, _ = _github_get(_repo_path(github) + "/compare/" + imported + "..." + head,
                                      cancelled, {"per_page": 1})
            comparison = response.get("status", "")
    archive = str(recipe.daily_build_archive_link or "")
    series = tuple(sorted(set(str(getattr(s, "self_link", s)) for s in recipe.distroseries)))
    if not archive or not series:
        return ()
    archive_name = archive.rstrip("/").rsplit("/", 1)[-1]
    if person.getPPAByName(name=archive_name).self_link != archive:
        raise RecipeChanged("Configured PPA is not owned by selected account")
    pending = tuple(recipe.pending_builds[:51])
    if len(pending) > 50:
        raise ValueError("Pending build list exceeds bounded review")
    latest = tuple(recipe.completed_builds[:10])
    result = []
    for series_link in series:
        _check(cancelled)
        series_name = series_link.rstrip("/").rsplit("/", 1)[-1]
        if lp.distributions["ubuntu"].getSeries(name_or_version=series_name).self_link != series_link:
            raise RecipeChanged("Configured Ubuntu series does not match")
        active = any(b.archive_link == archive and b.distro_series_link == series_link
                     and b.pocket == "Release" for b in pending)
        last = next((b for b in latest if b.archive_link == archive
                     and b.distro_series_link == series_link and b.pocket == "Release"), None)
        failed = bool(last and last.buildstate in ("Failed to build", "Failed to upload", "Chroot problem", "Dependency wait"))
        result.append(RefreshTarget(github, repository, recipe_link, recipe.name,
                                    recipe.recipe_text, entry.self_link, branch, head, imported,
                                    archive, series_link,
                                    _state(head, imported, comparison, recipe.is_stale, active, failed)))
    _check(cancelled)
    return tuple(result)


@dataclass(frozen=True)
class RepositoryComparison:
    github: str
    page: DetailPage
    state: str

    @property
    def actionable(self):
        return tuple(r for r in self.page.rows if isinstance(r, RefreshRow)
                     and r.reviewed and r.reviewed.state in ACTIONABLE)

    @property
    def single(self):
        return self.actionable[0] if len(self.actionable) == 1 else None


def comparison_from_page(github, page):
    targets = [r.reviewed for r in page.rows if isinstance(r, RefreshRow) and r.reviewed]
    states = {t.state for t in targets}
    if states.intersection(ACTIONABLE):
        state = "available"
    elif "import_waiting" in states:
        state = "import_waiting"
    elif "building" in states:
        state = "building"
    elif "failed" in states:
        state = "failed"
    elif states == {"import_current"}:
        state = "import_current"
    elif targets:
        state = "unknown"
    elif page.rows:
        state = "choose"
    elif page.repository_link or (page.summary.startswith("Kontorezepte") and "Teilprüfung:" in page.summary):
        state = "unknown"
    else:
        state = "unmapped"
    return RepositoryComparison(github, page, state)


COMPARISON_LABELS = {
    "available": ("Update available", "Aktualisierbar"),
    "import_waiting": ("Check requested import", "Import erneut prüfen"),
    "building": ("Build running / queued", "Build läuft / wartet"),
    "failed": ("Build failed", "Build fehlgeschlagen"),
    "import_current": ("Import current; package unverified", "Import aktuell · Paket nicht bestätigt"),
    "unknown": ("Package status unknown", "Paketstand unbekannt"),
    "choose": ("Select recipe / target", "Rezept / Ziel auswählen"),
    "unmapped": ("No confirmed mapping", "Keine bestätigte Zuordnung"),
}


def _read_receipt(cache, account, target):
    if cache is None or not target.github_sha:
        return None, ""
    try:
        return cache.load_refresh_import(account, target), ""
    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        return None, "Lokaler Importbeleg nicht lesbar: " + type(exc).__name__


def _save_receipt(cache, account, target, outcome):
    if cache is None:
        return ""
    try:
        cache.save_refresh_import(account, target, outcome)
        return ""
    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        return "Lokaler Importbeleg nicht gespeichert: " + type(exc).__name__


def compare_repository(account, selection, cancelled, cache=None):
    page = refresh_page(account, selection, cancelled, cache=cache)
    return comparison_from_page(selection[1], page)


def refresh_page(account, selection, cancelled, recipe_link="", cache=None):
    repository, github = selection
    if not account or not github:
        raise ValueError("Launchpad workspace and GitHub repository required")
    if not recipe_link:
        page = repository_recipes(selection, 0, cancelled, account)
        owned = [r for r in page.rows if r.recipe_link and len(r.cells) >= 3
                 and r.cells[1].rstrip("/").rsplit("/", 1)[-1] == "~" + account
                 and r.cells[2] == "Basisrepository"]
        if not repository and (not page.repository_link or not owned):
            # Search the actual owned recipe base references on explicit
            # comparison, not another guessed recipe name.
            owned, complete, note = account_recipe_matches(account, github, cancelled)
            links = {r.repository_link for r in owned}
            mapped = next(iter(links)) if len(links) == 1 else (page.repository_link if not links else "")
            page = DetailPage(github + " · Paketstatus", HEADERS, tuple(owned), 0, False,
                              note, repository_link=mapped)
            if not complete or len(owned) != 1:
                return page
            repository, recipe_link = owned[0].repository_link, owned[0].recipe_link
        elif not page.repository_link or len(owned) != 1 or page.has_next:
            return replace(page, rows=tuple(replace(r, repository_link=page.repository_link) for r in owned),
                           has_next=False, summary=page.summary + "\nBitte ein eigenes Basisrezept auswählen.")
        else:
            repository, recipe_link = page.repository_link, owned[0].recipe_link
    targets = review_recipe(account, github, repository, recipe_link, cancelled)
    notes = []
    observed = []
    for t in targets:
        _check(cancelled)
        receipt, warning = _read_receipt(cache, account, t)
        if warning and warning not in notes:
            notes.append(warning)
        if receipt and t.imported_sha == t.github_sha:
            warning = _save_receipt(cache, account, t, "observed")
            if warning and warning not in notes:
                notes.append(warning)
        elif receipt and t.state == "import_available":
            t = replace(t, state="import_waiting")
            notes.append(t.target + ": lokaler Importbeleg " + receipt["outcome"] + " · " + receipt["checked_at"] +
                         ". Erneut vergleichen; bei Bedarf Import separat in der Importverwaltung anfordern.")
        observed.append(t)
    rows = tuple(RefreshRow((t.name, t.archive, t.series, t.branch,
                             t.github_sha, t.imported_sha, LABELS[t.state]),
                            recipe_link=t.recipe, repository_link=t.repository,
                            github_name=t.github, reviewed=t) for t in observed)
    return DetailPage(github + " · Paketstatus",
                      ("Rezept", "Ziel-PPA", "Ubuntu-Serie", "Branch", "GitHub-HEAD", "Launchpad-Ref", "Status"),
                      rows, 0, False,
                      "Git-Import und Rezeptstatus sind keine Publikationsnachweise. "
                      "Nur bestätigte Aktualisierungsschritte sind ausführbar." +
                      ("" if targets else " Kein konfiguriertes Daily-Ziel-PPA oder keine Ubuntu-Serie.") +
                      ("\n" + "\n".join(notes) if notes else ""),
                      repository_link=repository)


def advance_refresh(account, before, cancelled, cache=None):
    """Explicit target action: observe import before requesting one build."""
    def current():
        values = review_recipe(account, before.github, before.repository, before.recipe, cancelled)
        target = next((t for t in values if t.series == before.series), None)
        if target is None or target.identity != before.identity:
            raise RecipeChanged("Source or configured target changed; review again")
        return target

    fresh = current()
    warnings = []

    def message(text):
        return text + ("\n" + "\n".join(dict.fromkeys(warnings)) if warnings else "")

    def remember(outcome):
        warning = _save_receipt(cache, account, fresh, outcome)
        if warning:
            warnings.append(warning)

    if fresh.state == "building":
        return message("Build läuft bereits; kein weiterer Auftrag.")
    if fresh.state == "import_available":
        receipt, warning = _read_receipt(cache, account, fresh)
        if warning:
            warnings.append(warning)
        if receipt:
            return message("Import bereits angefordert oder unbestätigt. Erneut vergleichen; bei Bedarf separat in der Importverwaltung anfordern.")
        details = read_import(fresh.repository, cancelled)
        if details.link != fresh.import_link or github_source_name(details.source_url).casefold() != fresh.github.casefold():
            raise RecipeChanged("Import source changed")
        # Persist an unconfirmed intent before the POST; a process exit or
        # uncertain transport result must not silently resend the same import.
        _check(cancelled)
        remember("unconfirmed")
        try:
            result = request_import(account, details, cancelled)
        except WriteUnconfirmed:
            raise
        except (Cancelled, RecipeChanged):
            remember("rejected")
            raise
        if result.outcome not in ("accepted", "running"):
            remember("rejected")
            return message("Import nicht bestätigt: " + result.outcome)
        remember(result.outcome)
        for _ in range(3):
            if cancelled.wait(10):
                raise Cancelled()
            fresh = current()
            if fresh.imported_sha == fresh.github_sha:
                remember("observed")
                break
        else:
            return message("Import angefordert; noch nicht abgeschlossen. Paketstatus erneut prüfen.")
    if fresh.state == "building":
        return message("Build läuft bereits; kein weiterer Auftrag.")
    if fresh.state != "build_available" or fresh.github_sha != fresh.imported_sha:
        return message("Kein veralteter Recipe-Build eindeutig bestätigt. Paketstatus erneut prüfen.")
    _check(cancelled)
    link, state = request_recipe_build(account, (fresh.recipe,
        fresh.archive.rstrip("/").rsplit("/", 1)[-1],
        fresh.series.rstrip("/").rsplit("/", 1)[-1]), cancelled)
    return message("Build angefordert: " + link + " · " + state + " · Veröffentlichung noch nicht bestätigt.")
