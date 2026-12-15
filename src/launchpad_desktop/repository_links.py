"""Read recipes associated with an explicitly selected Launchpad Git repository."""
from dataclasses import replace
import re
from time import monotonic
from threading import Lock
from contextvars import ContextVar
from contextlib import contextmanager

from .launchpad import Cancelled, DetailPage, DetailRow, PAGE_SIZE, _api_link, _page, _text, public_session
from .project_overview import github_source_name


_package_progress = ContextVar("package_read_progress", default=None)
_recipe_inventory_scope = ContextVar("recipe_inventory_scope", default=None)


@contextmanager
def recipe_inventory_scope(state):
    """Reuse complete plain recipe metadata only inside one read batch."""
    token = _recipe_inventory_scope.set(state)
    try:
        yield
    finally:
        _recipe_inventory_scope.reset(token)


@contextmanager
def package_read_progress(callback):
    """Report actual read phases in the current worker; other callers unchanged."""
    token = _package_progress.set(callback)
    try:
        yield
    finally:
        _package_progress.reset(token)


def report_package_progress(message):
    callback = _package_progress.get()
    if callback is not None:
        callback(message)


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


# Only an explicitly requested comparison can populate this bounded public
# recipe inventory. Cache plain identities, not launchpadlib session objects.
_RECIPE_INDEX_LIMIT = 200
_RECIPE_INDEX_TTL = 120
_RECIPE_LOOKUP_BASE_LIMIT = 8
_RECIPE_LOOKUP_SECONDS = 12
_recipe_index_lock = Lock()
_recipe_index = {}


def invalidate_recipe_matches(account):
    """Discard account-scoped cached discoveries after confirmed setup writes."""
    key = account.casefold()
    with _recipe_index_lock:
        for entry in tuple(_recipe_index):
            if entry == key or (isinstance(entry, tuple) and entry[0] == key):
                del _recipe_index[entry]


def account_recipe_matches(account, github, cancelled, full_inventory=False, *, project_refs=()):
    """Read recipe metadata once, then verify matching base references first.

    Names are hints only. Resolve the real import URL and back-reference
    before accepting any candidate. Only fall back to unrelated bases if
    the inexpensive candidates do not identify a recipe.
    """
    _check(cancelled)
    key = account.casefold()
    source_key = github.casefold()
    project_scan = bool(project_refs)
    full_inventory = full_inventory or project_scan
    target_key = (key, source_key)
    with _recipe_index_lock:
        cached = _recipe_index.get(key) if full_inventory else (_recipe_index.get(target_key) or _recipe_index.get(key))
    if cached and monotonic() - cached[0] < _RECIPE_INDEX_TTL:
        report_package_progress("Rezeptindex aus lokalem Cache")
        return (cached[1] if project_scan else cached[1].get(source_key, ())), True, "Rezeptindex (lokal zwischengespeichert)."

    deadline = monotonic() + _RECIPE_LOOKUP_SECONDS
    report_package_progress("Launchpad-Verbindung öffnen")
    lp = public_session()
    errors = []
    complete = True

    def error(exc):
        _check(cancelled)
        status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
        errors.append("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__)

    scope = _recipe_inventory_scope.get()
    snapshot = scope.get(key) if scope is not None else None
    if snapshot is not None:
        candidates = snapshot
        report_package_progress("Rezeptbestand dieser Sammelprüfung wiederverwenden")
    else:
        report_package_progress("Launchpad-Konto lesen: " + account)
        person = lp.people[account]
        report_package_progress("Rezeptliste des Kontos öffnen")
        recipes = person.recipes
        candidates, seen = [], set()
        for offset in range(0, _RECIPE_INDEX_LIMIT, PAGE_SIZE):
            _check(cancelled)
            if monotonic() >= deadline:
                complete = False
                break
            report_package_progress(f"Rezeptliste lesen · ab Eintrag {offset + 1}")
            batch = recipes[offset:offset + PAGE_SIZE + 1]
            for recipe in batch[:PAGE_SIZE]:
                _check(cancelled)
                try:
                    if recipe.owner_link != person.self_link:
                        continue
                    base = _text(recipe.base_git_repository_link)
                    link = _api_link(recipe.self_link)
                    if not base or link in seen:
                        continue
                    seen.add(link)
                    row = DetailRow((_text(recipe.name), _text(recipe.owner_link), "Basisrepository",
                                     _text(recipe.daily_build_archive_link), "Ja" if recipe.build_daily else "Nein",
                                     _text(recipe.deb_version_template)), recipe_link=link,
                                    repository_link=base, archive_link=_text(recipe.daily_build_archive_link))
                    candidates.append(row)
                except Cancelled:
                    raise
                except Exception as exc:
                    error(exc)
            if len(batch) <= PAGE_SIZE:
                break
        else:
            complete = False
        if scope is not None and complete and not errors:
            _check(cancelled)
            scope[key] = tuple(candidates)

    matches, bases = {}, {}

    def inspect(rows):
        nonlocal complete
        for row in rows:
            _check(cancelled)
            base = row.repository_link
            try:
                if base not in bases:
                    if len(bases) >= _RECIPE_LOOKUP_BASE_LIMIT or monotonic() >= deadline:
                        complete = False
                        break
                    # One load per unique candidate. Record failure too so
                    # that duplicate recipes don't repeat a failed request.
                    bases[base] = ""
                    report_package_progress(f"Basisrepository {len(bases)}/{min(len({r.repository_link for r in candidates}), _RECIPE_LOOKUP_BASE_LIMIT)} · {row.cells[0]}")
                    repo = lp.load(_api_link(base))
                    if repo.self_link != base:
                        raise ValueError("Repository identity mismatch")
                    if repo.code_import_link:
                        _check(cancelled)
                        if monotonic() >= deadline:
                            complete = False
                            break
                        report_package_progress("Git-Import-Zuordnung lesen · " + row.cells[0])
                        entry = lp.load(_api_link(repo.code_import_link))
                        if entry.git_repository_link != base:
                            raise ValueError("Import back-reference mismatch")
                        bases[base] = github_source_name(entry.url)
                source = bases[base]
                if source:
                    matches.setdefault(source.casefold(), []).append(replace(row, github_name=source))
            except Cancelled:
                raise
            except Exception as exc:
                error(exc)

    names = {ref.casefold().rsplit("/", 1)[-1] for ref in project_refs} if project_scan else {source_key.rsplit("/", 1)[-1]}
    hinted = {row.repository_link for row in candidates
              if row.repository_link.rstrip("/").rsplit("/", 1)[-1].casefold() in names
              or any(row.cells[0].casefold() == name or row.cells[0].casefold().startswith(name + "-") for name in names)}
    inspect(row for row in candidates if row.repository_link in hinted)
    targeted = bool(matches.get(source_key))
    if full_inventory or not targeted:
        inspect(row for row in candidates if row.repository_link not in hinted)
    _check(cancelled)
    frozen = {source: tuple(rows) for source, rows in matches.items()}
    complete = complete and not errors
    if complete:
        with _recipe_index_lock:
            if targeted and not full_inventory:
                _recipe_index[target_key] = (monotonic(), {source_key: frozen[source_key]})
            else:
                _recipe_index[key] = (monotonic(), frozen)
            while len(_recipe_index) > 128:
                _recipe_index.pop(next(iter(_recipe_index)))
    note = ("Passende Rezeptreferenzen über tatsächliche Git-Import-URLs geprüft." if targeted
            else "Kontorezepte über tatsächliche Git-Import-URLs geprüft.")
    if errors:
        note += " Teilprüfung: " + ", ".join(dict.fromkeys(errors)) + "."
    elif not complete:
        note += " Teilprüfung: automatische Suche begrenzt; weitere Rezepte oder Importe möglich. Vorhandenen Launchpad-Import gezielt zuordnen."
    report_package_progress(f"Rezeptinventur beendet · {sum(len(v) for v in frozen.values())} Zuordnungen · " + ("vollständig" if complete else "Teilprüfung"))
    return (frozen if project_scan else frozen.get(source_key, ())), complete, note


def project_recipe_inventory(account, repositories, cancelled):
    """One bounded discovery per project read, including incomplete observations."""
    if not repositories:
        return {}, True, ""
    return account_recipe_matches(account, repositories[0], cancelled, full_inventory=True, project_refs=repositories)


def ppa_repository_links(owner, ppa, offset, cancelled, planned=()):
    """One explicit owner recipe page, exact Daily target and bounded import reads.

    A configured recipe/import is not a published package or built commit.
    Local expectations are independent, never used to infer remote identities.
    """
    from .project_profiles import LP
    if not re.fullmatch(LP, owner) or not re.fullmatch(LP, ppa) or offset < 0 or offset % PAGE_SIZE:
        raise ValueError("Invalid PPA or page offset")
    _check(cancelled)
    archive = "https://api.launchpad.net/devel/~" + owner + "/+archive/ubuntu/" + ppa
    lp = public_session()
    person = lp.people[owner]
    _check(cancelled)
    batch = person.recipes[offset:offset + PAGE_SIZE + 1]
    bases, rows = {}, []
    deadline = monotonic() + _RECIPE_LOOKUP_SECONDS
    unresolved = 0
    for recipe in batch[:PAGE_SIZE]:
        _check(cancelled)
        if recipe.owner_link != person.self_link or _text(recipe.daily_build_archive_link) != archive:
            continue
        base = _text(recipe.base_git_repository_link)
        if base and base not in bases:
            if len(bases) >= _RECIPE_LOOKUP_BASE_LIMIT or monotonic() >= deadline:
                github, evidence = "", "Importprüfung begrenzt"
            else:
                github, evidence = "", "Keine GitHub-Importquelle nachgewiesen"
                try:
                    repo = lp.load(_api_link(base))
                    _check(cancelled)
                    if repo.self_link != base:
                        raise ValueError("Repository identity mismatch")
                    if repo.code_import_link:
                        if monotonic() >= deadline:
                            evidence = "Importprüfung begrenzt"
                        else:
                            entry = lp.load(_api_link(repo.code_import_link))
                            _check(cancelled)
                            if entry.git_repository_link != base:
                                raise ValueError("Import back-reference mismatch")
                            github = github_source_name(entry.url)
                            if github:
                                evidence = "Import-URL und Rückreferenz bestätigt"
                except Cancelled:
                    raise
                except Exception as exc:
                    _check(cancelled)
                    status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
                    evidence = "Import nicht geprüft: " + ("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__)
                bases[base] = (github, evidence)
        elif base:
            github, evidence = bases[base]
        else:
            github, evidence = "", "Kein Git-Basisrepository"
        unresolved += not bool(github)
        rows.append(DetailRow((github or "Nicht nachgewiesen", _text(recipe.name),
                               "Rezeptziel beobachtet", "Aktiv" if recipe.build_daily else "Inaktiv",
                               "", "", evidence),
                              recipe_link=_api_link(recipe.self_link), repository_link=base,
                              github_name=github, archive_link=archive))
    _check(cancelled)
    if offset == 0:
        for project_name, rule in planned:
            if rule.mode == "package" and rule.ppa == owner + "/" + ppa:
                rows.append(DetailRow((rule.repository, rule.recipe, "Lokal geplant", "",
                                       rule.series, rule.branch, project_name),
                                      github_name=rule.repository))
    note = ("Rezepte des PPA-Eigentümers · exaktes konfiguriertes Daily-Ziel · "
            "keine Aussage über tatsächlich veröffentlichte Pakete, gebaute Commits oder Rezepte anderer Eigentümer. "
            "Lokale Ziele nur auf der ersten Seite. Rezeptliste seitenweise, maximal acht verschiedene Basisimporte pro Seite.")
    if unresolved:
        note += " Nicht nachgewiesene Importquellen auf dieser Seite: " + str(unresolved) + "."
    if len(batch) > PAGE_SIZE:
        note += " Weitere Rezepte auf Folgeseiten möglich."
    return DetailPage(owner + "/" + ppa + " · GitHub-Quellen und Ziele",
                      ("GitHub-Repository", "Rezept", "Zuordnung", "Daily", "Ubuntu-Serie (Plan)",
                       "Branch (Plan)", "Nachweis / lokales Projekt"),
                      tuple(rows), offset, len(batch) > PAGE_SIZE, note)


def observed_recipe_target(row):
    """Return exact configured archive and recipe owner, not publication proof."""
    from .package_overview import archive_policy_name
    from .project_profiles import LP
    if not row.recipe_link or len(row.cells) != len(HEADERS):
        return None
    archive = archive_policy_name(row.archive_link)
    if not re.fullmatch(LP + "/" + LP, archive):
        return None
    prefix = "https://api.launchpad.net/devel/~"
    owner_link = row.cells[1]
    if not owner_link.startswith(prefix):
        return None
    recipe_owner = owner_link[len(prefix):]
    if not re.fullmatch(LP, recipe_owner):
        return None
    owner, ppa = archive.split("/", 1)
    return owner, ppa, recipe_owner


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
        archive = _text(recipe.daily_build_archive_link)
        return DetailRow((_text(recipe.name), _text(recipe.owner_link), relation,
                          archive, "Ja" if recipe.build_daily else "Nein",
                          _text(recipe.deb_version_template)), recipe_link=_api_link(recipe.self_link),
                         archive_link=archive)

    page = _page(repo.recipes, offset, cancelled, row, name + " · Assoziierte Rezepte",
                 HEADERS)
    return replace(page, summary="\n".join(notes), repository_link=link)
