"""Read-only evidence chain for a selected source-package recipe."""
import re
from urllib.parse import quote, urlsplit

from .git_discovery import _github_get, _repo_path
from .launchpad import Cancelled, DetailPage, DetailRow, _api_link, _text, public_session


UNKNOWN = "Nicht nachgewiesen"


def github_source_name(url):
    """Only an explicit, anonymous GitHub repository URL is a relation."""
    try:
        parts = urlsplit(url or "")
        if (parts.scheme not in ("http", "https", "git")
                or parts.netloc.lower() != "github.com" or parts.query or parts.fragment):
            return ""
    except ValueError:
        return ""
    match = re.fullmatch(r"/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9_.-]+)/?", parts.path)
    if not match:
        return ""
    owner, name = match.groups()
    name = name.removesuffix(".git")
    return owner + "/" + name if name and name not in (".", "..") else ""


def _sha(value):
    return value.lower() if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{40}", value) else ""


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def project_overview(recipe_link, cancelled, planned=()):
    """Resolve only explicit references; do not scan other projects or PPAs."""
    _check(cancelled)
    lp = public_session()
    recipe = lp.load(_api_link(recipe_link))
    if recipe.self_link != recipe_link:
        raise ValueError("Recipe identity mismatch")
    rows = []
    actual_branch = ""
    verified_source = ""

    def add(label, value, evidence=""):
        rows.append(DetailRow((label, _text(value) or UNKNOWN, evidence)))

    def read(label, action):
        _check(cancelled)
        try:
            result = action()
        except Cancelled:
            raise
        except Exception as exc:
            _check(cancelled)
            status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            reason = "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__
            add(label, UNKNOWN, "Abruf fehlgeschlagen: " + reason)
            return None
        _check(cancelled)
        return result

    add("Build-Rezept", recipe.name, recipe.self_link)
    add("Daily-Builds", "Aktiv" if recipe.build_daily else "Inaktiv")
    add("Daily-Ziel-PPA", recipe.daily_build_archive_link)
    series = read("Ubuntu-Serien", lambda: tuple(_text(getattr(s, "self_link", s)) for s in recipe.distroseries))
    if series is not None:
        add("Ubuntu-Serien", ", ".join(s.rstrip("/").rsplit("/", 1)[-1] for s in series) or "Keine konfiguriert")
    add("Versionsmuster", recipe.deb_version_template, "Konfiguration, keine Paketveröffentlichung")
    base = _text(recipe.base_git_repository_link)
    add("Launchpad-Basisrepository", base, "Explizite Rezeptreferenz" if base else "Kein Git-Basisrepository angegeben")
    repo = read("Launchpad-Repository", lambda: lp.load(_api_link(base))) if base else None
    if repo is not None:
        add("Launchpad-Ziel (Projekt / Paket / Person)", repo.target_link)
        add("Repository-Typ", repo.repository_type)
        ref_path = _text(repo.default_branch)
        add("Launchpad-Standardbranch", ref_path, "Nicht zwingend der im Rezept gebaute Ref")
        from .package_refresh import recipe_branch
        if getattr(repo, "self_link", "") == base and getattr(repo, "unique_name", ""):
            actual_branch = recipe_branch(_text(getattr(recipe, "recipe_text", "")), repo)
        add("Rezept-Basisbranch", actual_branch, "Aus Rezepttext; kein Nachweis eines gebauten Commits")
        imported_sha = ""
        if ref_path.startswith("refs/heads/"):
            ref = read("Launchpad-Ref-Commit", lambda: repo.getRefByPath(path=ref_path))
            if ref is not None:
                imported_sha = _sha(ref.commit_sha1)
                add("Launchpad-Ref-Commit", imported_sha, "Aktueller Ref, kein historischer Import- oder Build-Nachweis")
        else:
            add("Launchpad-Ref-Commit", UNKNOWN, "Kein eindeutiger Standardbranch")
        import_link = _text(repo.code_import_link)
        add("Git-Import", import_link, "Explizite Repositoryreferenz" if import_link else "Kein Import verknüpft")
        entry = read("Importdetails", lambda: lp.load(_api_link(import_link))) if import_link else None
        if entry is not None:
            add("Import-Review-Status", entry.review_status, "Kein Queue-/Laufstatus")
            add("Letzter erfolgreicher Import", entry.date_last_successful)
            name = github_source_name(entry.url)
            if (name and getattr(repo, "self_link", "") == base
                    and getattr(entry, "self_link", "") == import_link
                    and getattr(entry, "git_repository_link", "") == base):
                verified_source = name
            if name:
                add("GitHub-Importquelle", name, "Import-URL und Rückreferenz bestätigt" if verified_source
                    else "Import-URL beobachtet; Rückreferenz nicht bestätigt")
                remote = read("GitHub-Repository", lambda: _github_get(_repo_path(name), cancelled)[0])
                if remote is not None:
                    if _text(remote.get("full_name")).casefold() != name.casefold():
                        add("GitHub-Repository", UNKNOWN, "API-Identität weicht von Import-URL ab")
                    else:
                        add("GitHub-Repository", remote["full_name"], "Öffentliche GitHub-API")
                        add("GitHub-Upstream", (remote.get("parent") or {}).get("full_name") if remote.get("fork") else "Kein Fork")
                        add("GitHub-Standardbranch", remote.get("default_branch"))
                        if ref_path.startswith("refs/heads/") and ref_path != "refs/heads/":
                            branch = ref_path.removeprefix("refs/heads/")
                            path = _repo_path(name) + "/branches/" + quote(branch, safe="")
                            head = read("GitHub-HEAD", lambda: _github_get(path, cancelled)[0])
                            if head is not None:
                                sha = _sha((head.get("commit") or {}).get("sha")) if head.get("name") == branch else ""
                                add("GitHub-HEAD (" + branch + ")", sha)
                                add("HEAD / Launchpad-Ref", ("Identisch" if sha == imported_sha else "Unterschiedlich")
                                    if sha and imported_sha else UNKNOWN, "Momentaufnahme gleicher Branchname; keine Build-Provenienz")
                        else:
                            add("GitHub-HEAD", UNKNOWN, "Kein vergleichbarer Launchpad-Standardbranch")
            else:
                add("GitHub-Importquelle", UNKNOWN, "Keine eindeutige öffentliche GitHub-Repository-URL")
        else:
            add("GitHub-Importquelle", UNKNOWN, "Kein nachgewiesener GitHub-Import")
    else:
        add("GitHub-Importquelle", UNKNOWN, "Kein lesbares Git-Basisrepository")

    add("Letzter Recipe-Build (Referenz)", recipe.last_build_link)
    builds = read("Recipe-Builds", lambda: recipe.builds[:5])
    if builds is not None:
        if not builds:
            add("Recipe-Builds", "Keine sichtbaren Builds")
        for build in builds:
            _check(cancelled)
            target = _text(build.archive_link).rstrip("/").rsplit("/", 1)[-1]
            build_series = _text(build.distro_series_link).rstrip("/").rsplit("/", 1)[-1]
            add("Recipe-Build", " · ".join((_text(build.buildstate), build_series, target, _text(build.datebuilt or build.datecreated))), build.self_link)
    if planned:
        from .package_overview import archive_policy_name
        archive = archive_policy_name(_text(recipe.daily_build_archive_link))
        observed_series = None if series is None else {s.rstrip("/").rsplit("/", 1)[-1] for s in series}
        for project_name, rule in planned:
            _check(cancelled)
            if rule.mode != "package" or rule.recipe != recipe.name:
                continue
            label = project_name + " · " + rule.recipe + " · " + rule.ppa + " · " + rule.series
            if not verified_source or verified_source.casefold() != rule.repository.casefold():
                result = "Offen: GitHub-Importquelle nicht für Soll-Repository bestätigt"
            elif not archive or observed_series is None:
                result = "Offen: PPA oder Ubuntu-Serie nicht bestätigt"
            elif archive != rule.ppa or rule.series not in observed_series:
                result = "Abweichung: PPA / Ubuntu-Serie"
            elif rule.branch and not actual_branch:
                result = "Offen: Rezept-Basisbranch nicht bestätigt"
            elif rule.branch and rule.branch != actual_branch:
                result = "Abweichung: Branch " + actual_branch
            else:
                result = "Konfiguration stimmt überein"
            add("Soll/Ist · " + label, result, "Soll-Branch: " + (rule.branch or "Nicht festgelegt")
                + " · Nur Rezeptkonfiguration, kein Build-/Publikationsnachweis")
    add("Gebauter Git-Commit", UNKNOWN, "Source-Package-Recipe-Build exportiert keinen Commit-SHA")
    add("Binär-Builds / Paketversionen", UNKNOWN, "Paketkette separat verfügbar; kein eindeutiger API-Link vom Recipe-Build zur Quellpublikation")
    _check(cancelled)
    return DetailPage(recipe.name + " · Projektkette", ("Stufe", "Wert / Status", "Nachweis / Hinweis"),
                      tuple(rows), 0, False, "Lesende Übersicht des ausgewählten Rezepts · maximal fünf Recipe-Builds · keine Namenszuordnung oder Mutation.")
