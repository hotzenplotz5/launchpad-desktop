"""Read recipes associated with an explicitly selected Launchpad Git repository."""
from dataclasses import replace
import re

from .launchpad import Cancelled, DetailRow, PAGE_SIZE, _api_link, _page, _text, public_session
from .project_overview import github_source_name


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


HEADERS = ("Rezept", "Eigentümer (API)", "Beziehung", "Daily-Ziel-PPA (API)", "Daily", "Versionsmuster")


def _automatic_repository(lp, account, github, cancelled):
    """Bounded hints only: prove identity with the actual import back-reference."""
    name = github.rsplit("/", 1)[-1].lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", name) or not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", account):
        return None, None, "Keine passenden Standardpfade; Launchpad-Zuordnung manuell wählen."
    paths = (f"~{account}/{name}/+git/{name}", f"~{account}/+git/{name}")
    found = {}
    failures = []
    for path in paths:
        _check(cancelled)
        try:
            repo = lp.git_repositories.getByPath(path=path)
            if repo is None or not repo.code_import_link:
                continue
            link = _api_link(repo.self_link)
            if link in found:
                continue
            entry = lp.load(_api_link(repo.code_import_link))
            _check(cancelled)
            if (entry.git_repository_link == link
                    and github_source_name(entry.url).casefold() == github.casefold()):
                found[link] = (repo, entry)
        except Cancelled:
            raise
        except Exception as exc:
            status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            failures.append("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__)
    _check(cancelled)
    if len(found) == 1 and not failures:
        repo, entry = next(iter(found.values()))
        return repo, entry, "Automatische Zuordnung über bestätigte Import-URL."
    if len(found) > 1:
        reason = "Mehrere passende Importe; bitte Launchpad-Zuordnung auswählen."
    elif failures:
        reason = "Automatische Zuordnung nicht eindeutig geprüft: " + ", ".join(dict.fromkeys(failures))
    else:
        reason = "Kein bestätigter Import an den beiden Standardpfaden."
    return None, None, reason + " Andere Namen/Eigentümer sind möglich; Launchpad-Zuordnung manuell wählen."


def repository_recipes(selection, offset, cancelled, account=""):
    """One repository, one optional import, one bounded recipe page; no scans."""
    source, expected_github = selection
    if offset < 0 or offset % PAGE_SIZE:
        raise ValueError("Invalid page offset")
    _check(cancelled)
    lp = public_session()
    automatic_entry = None
    automatic_note = ""
    if not source and expected_github:
        repo, automatic_entry, automatic_note = _automatic_repository(lp, account, expected_github, cancelled)
        if repo is None:
            from .launchpad import DetailPage
            return DetailPage(expected_github + " · Projektverwaltung", HEADERS, (), 0, False,
                              automatic_note)
    elif source.startswith("https://api.launchpad.net/"):
        repo = lp.load(_api_link(source))
        if repo is not None and repo.self_link != source:
            raise ValueError("Unexpected repository identity")
    else:
        path = source.strip().removeprefix("lp:")
        if not path or ":" in path or "?" in path or "#" in path:
            raise ValueError("Expected Launchpad repository path")
        repo = lp.git_repositories.getByPath(path=path)
    _check(cancelled)
    if repo is None:
        raise LookupError("Launchpad Git repository not found")
    link = _api_link(repo.self_link)
    name = _text(repo.unique_name)
    notes = ([automatic_note] if automatic_note else []) + ["Launchpad-Repository: " + name, "API: " + link]
    actual = ""
    import_link = _text(repo.code_import_link)
    if import_link:
        try:
            entry = automatic_entry if automatic_entry is not None else lp.load(_api_link(import_link))
            _check(cancelled)
            if entry.git_repository_link == link:
                actual = github_source_name(entry.url)
                notes.append("Import-Review: " + _text(entry.review_status))
                notes.append("Letzter erfolgreicher Import: " + (_text(entry.date_last_successful) or "Nicht nachgewiesen"))
            else:
                notes.append("Import-Rückreferenz stimmt nicht überein.")
        except Cancelled:
            raise
        except Exception as exc:
            _check(cancelled)
            status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            reason = "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__
            notes.append("Import nicht lesbar: " + reason)
    else:
        notes.append("Kein Code-Import verknüpft.")
    notes.append("GitHub-Importquelle: " + (actual or "Nicht nachgewiesen"))
    if expected_github:
        notes.append("Ausgewähltes GitHub-Repository: " + expected_github)
        if actual and actual.casefold() == expected_github.casefold():
            notes.append("Zuordnung: Import-URL stimmt überein (kein Build-Provenienznachweis).")
        else:
            notes.append("Zuordnung: NICHT BESTÄTIGT. Die Liste gehört ausschließlich zum Launchpad-Repository.")
    notes.append("Alle öffentlich sichtbaren assoziierten Rezepte, auch anderer Eigentümer; kein Nachweis des gebauten Commits.")

    def row(recipe):
        base = _text(recipe.base_git_repository_link)
        relation = "Basisrepository" if base == link else "Assoziiert (nicht als Basis belegt)"
        return DetailRow((_text(recipe.name), _text(recipe.owner_link), relation,
                          _text(recipe.daily_build_archive_link), "Ja" if recipe.build_daily else "Nein",
                          _text(recipe.deb_version_template)), recipe_link=_api_link(recipe.self_link))

    page = _page(repo.recipes, offset, cancelled, row, name + " · Assoziierte Rezepte",
                 HEADERS)
    return replace(page, summary="\n".join(notes), repository_link=link)
