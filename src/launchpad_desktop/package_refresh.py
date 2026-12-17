"""Shared, explicit GitHub-to-Launchpad package refresh."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from collections import OrderedDict
from base64 import b64decode
from threading import Lock
from contextvars import ContextVar
from contextlib import contextmanager
from time import monotonic
import logging
import re
import sqlite3
from urllib.parse import quote

from .git_discovery import _github_get, _repo_path, _github_token
from .launchpad import PAGE_SIZE, Cancelled, DetailPage, DetailRow, RecipeChanged, WriteUnconfirmed, _api_link, public_session, public_read_scope, read_public_log
from .operations import request_recipe_build
from .project_overview import github_source_name, _sha
from .recipe_admin import read_import, request_import
from .repository_links import repository_recipes, account_recipe_matches, HEADERS, report_package_progress, recipe_inventory_scope
from .publication_chain import PublishedSourceEvidence, published_source_evidence
from .build_management import FailedBuild, ACTIVE_BUILD_STATES, FAILED_BUILD_STATES, failed_build_reference, read_build

# Only the explicitly selected, verified actor may supply credentials.
# The token stays in this worker's context, never a request DTO or cache.
_package_github_token = ContextVar("package_github_token", default=None)


@contextmanager
def package_github_reads(actor):
    token = None
    if actor:
        try:
            token = _github_token(actor)
        except Exception:
            report_package_progress("GitHub-Anmeldung nicht verfügbar · öffentliche Abfragen")
    scope = _package_github_token.set(token)
    try:
        yield
    finally:
        _package_github_token.reset(scope)


def _package_github_get(path, cancelled, params=None):
    token = _package_github_token.get()
    # Existing public-only callers retain their exact transport.
    if token:
        return _github_get(path, cancelled, **({"params": params} if params is not None else {}), token=token)
    return _github_get(path, cancelled, params) if params is not None else _github_get(path, cancelled)


ACTIONABLE = ("import_available", "build_available")
LABELS = {
    "import_available": "Aktualisierbar: Git-Import fehlt",
    "import_waiting": "Import angefordert / unbestätigt · erneut prüfen",
    "build_available": "Aktualisierbar: neuer Paketbau erforderlich",
    "package_current": "Paket aktuell: Quellcommit und Binär-Build bestätigt",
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
    head_date: str = ""
    last_build_date: str = ""
    last_build_link: str = ""
    evidence: str = ""
    built_sha: str = ""
    published_version: str = ""
    published_sha: str = ""
    import_comparison: str = ""
    build_history: str = ""
    recipe_check: str = ""
    failed_builds: tuple[FailedBuild, ...] = ()
    observed_recipe_build: str = ""
    observed_recipe_state: str = ""
    binary_build_state: str = ""
    source_publication_link: str = ""
    source_publication_name: str = ""
    binary_publication_state: str = ""
    binary_publication_note: str = ""
    build_receipt: tuple[str, str, str, str] = ()
    requested_build_state: str = ""
    requested_build_note: str = ""
    binary_builds: tuple[tuple[str, str, str], ...] = ()

    @property
    def publication_version_label(self):
        if not self.published_version:
            return ""
        return self.published_version + ("" if self.published_sha else " (Zuordnung offen)")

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


class PackageReadError(Exception):
    """Sanitized, phase-specific diagnostic for a failed read."""
    def __init__(self, phase, status, detail=""):
        self.phase = phase
        self.code = int(status) if str(status).isdigit() else None
        reason = "HTTP " + str(self.code) if self.code is not None else str(status)
        super().__init__(phase + ": " + reason + (" · " + detail if detail else ""))


def package_read_error(exc):
    if isinstance(exc, PackageReadError):
        return str(exc)
    status = getattr(exc, "code", None)
    if status is None:
        status = getattr(getattr(exc, "response", None), "status", None)
    return "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__


def _read_package_phase(phase, cancelled, reader):
    """Retry a transient gateway failure once, only for idempotent reads."""
    for attempt in range(2):
        _check(cancelled)
        report_package_progress(phase + (" · erneuter Leseversuch" if attempt else " lesen"))
        try:
            value = reader()
            report_package_progress(phase + " · OK")
            return value
        except (Cancelled, RecipeChanged):
            raise
        except Exception as exc:
            _check(cancelled)
            status = getattr(exc, "code", None)
            if status is None:
                status = getattr(getattr(exc, "response", None), "status", None)
            if not str(status).isdigit():
                report_package_progress(phase + " · " + type(exc).__name__)
                reason = type(exc).__name__
                detail = ("Namensauflösung fehlgeschlagen; erneut prüfen"
                          if reason in ("ServerNotFoundError", "gaierror") else "")
                raise PackageReadError(phase, reason, detail) from exc
            report_package_progress(phase + " · HTTP " + str(status))
            if str(status) in ("502", "503", "504") and attempt == 0:
                if cancelled.wait(0.75):
                    raise Cancelled()
                continue
            headers = getattr(exc, "headers", None)
            remaining = headers.get("X-RateLimit-Remaining") if headers is not None else None
            detail = ("Anfragelimit erreicht" if str(status) == "429" or
                      (phase.startswith("GitHub-") and str(status) == "403" and remaining == "0")
                      else "Anmeldung nicht bestätigt" if str(status) == "401"
                      else "Zugriff verweigert" if str(status) == "403" else "")
            raise PackageReadError(phase, int(status), detail) from exc


def recipe_branch(text, repo):
    """Recognize the base branch, also in recipes with additional packaging.

    This comparison concerns the selected GitHub base only; the original
    complete recipe (including packaging branches) is used for the build.
    Never substitute the default branch for a pinned commit or tag.
    """
    lines = [line.strip() for line in text.splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    if not lines:
        return ""
    fields = lines[0].split()
    if len(fields) not in (1, 2):
        return ""
    if any(line.split()[0] not in ("merge", "nest", "nest-part", "run") for line in lines[1:]):
        return ""
    if fields[0] not in _repo_aliases(repo):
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


def recipe_component_notes(lp, text, cancelled):
    """Bounded advisory check of observed recipe text; never execute a recipe.

    Format 0.4 syntax:
    https://ubuntu.com/docs/launchpad/user/explanation/packaging/packaging/
    Only Launchpad-hosted Git references can be read by this adapter.
    """
    from time import monotonic
    from urllib.parse import urlsplit

    lines = [(number, line.strip()) for number, line in enumerate(text.splitlines(), 1) if line.strip()]
    if not lines:
        return ("Rezepttext leer.",)
    header = re.fullmatch(r"#\s*git-build-recipe\s+format\s+0\.4\s+deb-version\s+(\S+)", lines[0][1])
    notes = ["Versionsmuster vorhanden; Auswertung nicht geprüft." if header else
             "Format-/Versionskopf nicht als bekanntes Format 0.4 bestätigt."]
    body = [(n, line) for n, line in lines if not line.startswith("#")]
    if not body:
        return tuple(notes + ["Basisrepository nicht im Text gefunden."])

    def source_path(source):
        if source.startswith("lp:"):
            path = source[3:]
        else:
            url = urlsplit(source)
            if url.scheme not in ("https", "git") or url.netloc != "git.launchpad.net" or url.query or url.fragment:
                return ""
            path = url.path.lstrip("/")
        return path if re.fullmatch(r"[A-Za-z0-9~+._/-]+", path) and ".." not in path else ""

    deadline = monotonic() + 8
    refs, repos = {}, {}
    for number, line in body[1:]:
        _check(cancelled)
        fields = line.split()
        command = fields[0]
        label = f"Zeile {number} · {command}"
        if len(notes) >= 24:
            notes.append("Weitere Rezeptzeilen nicht geprüft (Anzeigelimit).")
            break
        if command == "run":
            notes.append(label + ": Ausführung wird nicht geprüft.")
            continue
        limits = {"merge": (3, 4), "nest": (4, 5), "nest-part": (4, 6)}
        if command not in limits:
            notes.append(label + ": Anweisung nicht unterstützt; Prüfung offen.")
            continue
        minimum, maximum = limits[command]
        if not minimum <= len(fields) <= maximum or any("'" in f or '"' in f for f in fields):
            notes.append(label + ": Aufbau nicht bestätigt; Rezepttext prüfen.")
            continue
        label += " " + fields[1]
        path = source_path(fields[2])
        if not path:
            notes.append(label + ": Quelle nicht als Launchpad-Git-Pfad bestätigt.")
            continue
        revision = fields[-1] if len(fields) == maximum else ""
        if revision.startswith("tag:"):
            ref = "refs/tags/" + revision[4:]
        elif revision.startswith(("refs/heads/", "refs/tags/")):
            ref = revision
        elif revision and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", revision) and not re.fullmatch(r"[0-9a-fA-F]{7,40}", revision):
            ref = "refs/heads/" + revision
        else:
            ref = ""
        if revision and (not ref or ".." in ref):
            notes.append(label + ": Revisionsausdruck nicht automatisch auflösbar: " + revision)
            continue
        key = (path, revision)
        if key not in refs:
            if len(refs) >= 6 or monotonic() >= deadline:
                notes.append(label + ": Prüfung begrenzt; Ref nicht bestätigt.")
                continue
            try:
                if path not in repos:
                    repos[path] = lp.git_repositories.getByPath(path=path)
                _check(cancelled)
                repo = repos[path]
                if not repo:
                    refs[key] = "Repository nicht gefunden."
                else:
                    actual = ref or str(repo.default_branch or "")
                    if not actual.startswith(("refs/heads/", "refs/tags/")):
                        refs[key] = "Default-Ref nicht bestätigt."
                    elif monotonic() >= deadline:
                        refs[key] = "Prüfzeit begrenzt; Ref nicht bestätigt."
                    else:
                        value = repo.getRefByPath(path=actual)
                        _check(cancelled)
                        refs[key] = (actual + " vorhanden." if value is not None else
                                     actual + " nicht gefunden; Revisionsausdruck prüfen.")
            except Cancelled:
                raise
            except Exception as exc:
                _check(cancelled)
                status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
                refs[key] = "Ref nicht bestätigt: " + ("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__)
        notes.append(label + ": " + refs[key])
    if len(body) == 1:
        notes.append("Keine zusätzlichen Rezeptanweisungen.")
    return tuple(notes)


def _repo_aliases(repo):
    name = str(repo.unique_name).removeprefix("lp:")
    aliases = {"lp:" + name, "https://git.launchpad.net/" + name,
               "git://git.launchpad.net/" + name}
    aliases.update(value for value in (getattr(repo, "git_identity", ""),
                                        getattr(repo, "git_https_url", "")) if value)
    return aliases


def _checkout_prefix(log, aliases, branch):
    """Recognize the git-build-recipe base checkout, not packaging checkouts.

    The first retrieval or the root fetch into source/* identifies the
    repository. Some versions do not emit INFO messages.
    """
    retrieval = re.compile(r"(?:^|:\s*)Retrieving (?:revision '([^']+)' of )?'([^']+)' to put at '[^']+'\.\s*$")
    checkout = re.compile(r"^HEAD is now at ([0-9a-fA-F]{7,40})(?:\s|$)")
    fetch = re.compile(r"^From (\S+)\s*$")
    root_ref = re.compile(r"->\s+source/\S+\s*$")
    child_ref = re.compile(r"->\s+source-[^/]+/")
    selected = False
    remote = ""
    root_fetched = False
    for raw in log.splitlines():
        line = raw.strip()
        match = retrieval.search(line)
        if match:
            if selected or root_fetched:
                return ""
            revision, url = match.groups()
            if url not in aliases or (revision and revision.removeprefix("refs/heads/") != branch):
                return ""
            selected = True
            continue
        match = fetch.match(line)
        if match:
            if root_fetched:
                return ""
            remote = match.group(1).rstrip("/")
            if selected and remote not in aliases:
                return ""
            continue
        if child_ref.search(line):
            return ""
        if root_ref.search(line):
            if remote not in aliases:
                return ""
            root_fetched = True
            continue
        match = checkout.match(line)
        if match:
            # Never skip an unrelated checkout to use a later one.
            return match.group(1).lower() if selected or root_fetched else ""
    return ""

# Completed build logs are immutable evidence. Keep only confirmed identities,
# not whole logs, and reuse them when the same build is compared again.
_built_cache = OrderedDict()
_built_lock = Lock()


def _last_built_sha(github, repo, branch, success, cancelled):
    if success is None or not getattr(success, "build_log_url", None):
        return "", "Kein Recipe-Build-Log verfügbar."
    aliases = _repo_aliases(repo)
    key = (github.casefold(), tuple(sorted(aliases)), branch, success.self_link, success.build_log_url)
    with _built_lock:
        cached = _built_cache.get(key)
        if cached:
            _built_cache.move_to_end(key)
            return cached, ""
    try:
        log = read_public_log(success.build_log_url, cancelled)
        prefix = _checkout_prefix(log.text, aliases, branch)
        if not prefix:
            return "", "Basis-Checkout im Recipe-Build-Log nicht eindeutig."
        response, _ = _package_github_get(_repo_path(github) + "/commits/" + prefix, cancelled)
        sha = _sha(response.get("sha"))
        if not sha.startswith(prefix):
            return "", "Checkout-Commit nicht eindeutig auf GitHub auflösbar."
    except Cancelled:
        raise
    except Exception as exc:
        _check(cancelled)
        status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
        return "", "Build-Commit nicht lesbar: " + ("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__)
    with _built_lock:
        _built_cache[key] = sha
        _built_cache.move_to_end(key)
        while len(_built_cache) > 128:
            _built_cache.popitem(last=False)
    return sha, ""


def _diagnostic_dependency_names(preview):
    """Only explicit names, not an attempted Debian dependency solver."""
    names = []
    for finding in preview.findings:
        if finding.code not in ("apt", "build_depends", "vdr_abi"):
            continue
        for _, line in finding.evidence:
            match = re.search(r"(?:Unable to locate package|Package)\s+([a-z0-9][a-z0-9+.-]+)(?=\s|$)", line)
            if not match:
                match = re.search(r"(?:Depends|PreDepends|Unmet build dependencies):\s*([a-z0-9][a-z0-9+.-]+)(?=\s|:|$)", line)
            if match:
                names.append(match.group(1))
    return tuple(dict.fromkeys(names))[:2]


# Small explicit header-to-package candidate table, not a dependency solver.
# Ubuntu package file lists: vdr-dev, libssl-dev, libsqlite3-dev.
_HEADER_DEPENDENCY_CANDIDATES = {
    "vdr/plugin.h": "vdr-dev",
    "vdr/config.h": "vdr-dev",
    "vdr/device.h": "vdr-dev",
    "vdr/osd.h": "vdr-dev",
    "vdr/recording.h": "vdr-dev",
    "vdr/channels.h": "vdr-dev",
    "vdr/timers.h": "vdr-dev",
    "vdr/tools.h": "vdr-dev",
    "openssl/ssl.h": "libssl-dev",
    "sqlite3.h": "libsqlite3-dev",
    "zlib.h": "zlib1g-dev",
}

# Exact missing linker libraries only; undefined symbols are not evidence
# that a development package is absent.
_LINK_DEPENDENCY_CANDIDATES = {
    "-lssl": "libssl-dev",
    "-lcrypto": "libssl-dev",
    "-lsqlite3": "libsqlite3-dev",
    "-lz": "zlib1g-dev",
}


def _control_candidate(preview, control):
    """Return one advisory patch against verified base bytes, never apply it.

    A missing header is evidence of a compiler problem, not proof of a
    missing Build-Depends. A dpkg-checkbuilddeps failure is deliberately
    not a reason to append its already-declared dependency.
    """
    from difflib import unified_diff

    if not control.endswith("\n") or "\r" in control or "\x00" in control:
        return "", (), ""
    lines = control.splitlines(keepends=True)
    # Only the first, unambiguous Debian source stanza. Refuse comments,
    # duplicate fields and complex dependency expressions rather than rewrite them.
    end = next((i for i, line in enumerate(lines) if not line.strip()), len(lines))
    source = lines[:end]
    if sum(bool(re.match(r"(?i)^Source:[ \t]*[a-z0-9][a-z0-9+.-]*[ \t]*\n$", line))
           for line in source) != 1:
        return "", (), ""
    if any(line.startswith("#") for line in source):
        return "", (), ""
    fields = [i for i, line in enumerate(source) if re.match(r"(?i)^Build-Depends:", line)]
    if len(fields) != 1:
        return "", (), ""
    start = fields[0]
    stop = start + 1
    while stop < end and source[stop].startswith((" ", "\t")):
        stop += 1
    expression = source[start].split(":", 1)[1] + "".join(source[start + 1:stop])
    simple = r"[a-z0-9][a-z0-9+.-]*(?:\s*\((?:<<|<=|=|>=|>>)\s*[^()\s]+\))?"
    if not re.fullmatch(r"\s*" + simple + r"(?:\s*,\s*" + simple + r")*\s*", expression):
        return "", (), ""
    candidates = []
    for finding in preview.findings:
        if finding.code not in ("compiler", "linker"):
            continue
        for number, line in finding.evidence:
            if finding.code == "compiler":
                match = re.search(r"\bfatal error:\s*([A-Za-z0-9_./+-]+): No such file or directory\s*$", line)
                package = _HEADER_DEPENDENCY_CANDIDATES.get(match.group(1)) if match else None
            else:
                match = re.search(r"\b(?:ld(?:\.lld|\.gold)?|lld): (?:error: )?(?:cannot find|unable to find library)\s+(-l[A-Za-z0-9_+-]+)(?:: No such file or directory)?\s*$", line)
                package = _LINK_DEPENDENCY_CANDIDATES.get(match.group(1)) if match else None
            if not package:
                continue
            # Including Build-Depends-Arch/Indep and alternatives: never add
            # a duplicate or relax an existing constraint.
            if re.search(r"(?<![A-Za-z0-9+.-])" + re.escape(package) + r"(?![A-Za-z0-9+.-])",
                         "".join(source), re.I):
                continue
            if package not in {p for _, _, p in candidates}:
                candidates.append((number, match.group(1), package))
    if not candidates:
        return "", (), ""
    # Preserve the exact layout and all other bytes. Keep the candidate
    # patch small; do not normalize the existing control file.
    last = lines[stop - 1]
    if last.rstrip("\n").endswith((" ", "\t")):
        return "", (), ""
    addition = ", ".join(package for _, _, package in candidates)
    if stop == start + 1:
        replacement = last.rstrip("\n") + ", " + addition + "\n"
    else:
        indent = re.match(r"[ \t]+", last).group()
        replacement = last.rstrip("\n") + ",\n" + indent + addition + "\n"
    updated = lines[:stop - 1] + replacement.splitlines(keepends=True) + lines[stop:]
    diff = "".join(unified_diff(lines, updated, fromfile="a/debian/control",
                                tofile="b/debian/control", n=3))
    return diff, tuple(candidates), "".join(updated)


def propose_control_diff(preview, control):
    diff, evidence, _ = _control_candidate(preview, control)
    return diff, evidence


@dataclass(frozen=True)
class PackagingComponent:
    root_github: str
    root_repository: str
    root_branch: str
    root_sha: str
    name: str
    source_name: str


@dataclass(frozen=True)
class RecipeBranchUpdate:
    previous_branch: str
    previous_head: str
    previous_text: str
    series: tuple[str, ...]
    daily: bool
    version_template: str
    debian_tree: str
    candidate_debian_tree: str = ""


@dataclass(frozen=True)
class PackagingRepair:
    repository: str
    branch: str
    base_sha: str
    head: str
    before: str
    after: str
    diff: str
    repo_id: str
    lp_repository: str = ""
    recipe: str = ""
    recipe_owner: str = ""
    recipe_text: str = ""
    import_link: str = ""
    archive: str = ""
    series: str = ""
    draft: object = None
    auto_followup: bool = False
    attempt: int = 1
    component: PackagingComponent | None = None
    recipe_update: RecipeBranchUpdate | None = None
    failure_signature: str = ""
    failure_kind: str = ""
    failure_architecture: str = ""
    failure_build: str = ""
    fix_digest: str = ""


@dataclass(frozen=True)
class PackagingRepairRow(DetailRow):
    reviewed: PackagingRepair | None = None


@dataclass(frozen=True)
class RepairSourceRow(DetailRow):
    """Observed failure source, separate from a model's untrusted suggestion."""
    target: PackagingRepair | None = None
    preimages: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class RepairReferenceRow(DetailRow):
    """Verified reference text, never an editable target preimage."""
    path: str = ""
    content: str = ""
    repository: str = ""
    commit: str = ""
    mode: str = ""
    branch: str = ""


@dataclass(frozen=True)
class RepairSupersededRow(DetailRow):
    """A newer successful binary build for the exact failed target."""


@dataclass(frozen=True)
class RepairExistingSourceRow(DetailRow):
    """An existing newer commit on the actual recipe branch, not a new patch."""
    reviewed: PackagingRepair | None = None


def prepare_codex_repair(page, patch, cancelled):
    """Prepare a reviewed repair using the existing multi-file draft owner."""
    from .packaging_draft import PackagingDraft, prepare_files
    from .project_assistant import PackagingSource, PackageSetupValidation

    sources = [row for row in page.rows if isinstance(row, RepairSourceRow) and row.target]
    if len(sources) != 1:
        raise PackageSetupValidation("Kein eindeutig belegter Reparaturquellstand.")
    row = sources[0]
    target = row.target
    ref, _ = _package_github_get(_repo_path(target.repository) + "/branches/" +
                                 quote(target.branch, safe=""), cancelled)
    if ref.get("name") != target.branch or _sha((ref.get("commit") or {}).get("sha")) != target.base_sha:
        raise RecipeChanged("GitHub-Branch entspricht nicht mehr dem fehlgeschlagenen Quellstand.")
    source = PackagingSource(target.repository, target.branch, target.base_sha, "", "", ())
    repo_id, tree, changes, diff, _ = prepare_files(
        source, patch, cancelled, _package_github_get, repair_preimages=dict(row.preimages))
    if repo_id != target.repo_id:
        raise RecipeChanged("GitHub-Repository-Identität hat sich geändert.")
    draft = PackagingDraft(target.repository, target.branch, target.base_sha, repo_id, tree,
                           changes, diff, (), None, tuple(path for path, _ in row.preimages))
    repair = replace(target, head=target.base_sha, repo_id=repo_id, diff=diff, draft=draft)
    return PackagingRepairRow(("Geprüfter KI-Reparaturvorschlag",
        repair.repository + " · " + repair.branch + "\nHEAD: " + repair.head + "\n" + repair.diff,
        "https://github.com/" + repair.repository + "/commit/" + repair.head), reviewed=repair)


def repair_preimages(kind, files, reconstructed):
    """Only existing, attributable file text; never promote partial archive evidence."""
    from .packaging_draft import _path_ok
    if kind == "binary" and (reconstructed is None or reconstructed.patch_state not in ("native", "exact")):
        return ()
    result = []
    for path, value in files.items():
        if not _path_ok(path, (path,)) or not value or len(value) > 16000:
            continue
        if kind == "binary":
            if reconstructed.files.get(path) != value:
                continue
            if (reconstructed.patch_state == "exact" and
                    reconstructed.patched_files.get(path) != value):
                continue
        result.append((path, value))
    return tuple(result)


def _launchpad_git_path(url):
    from urllib.parse import urlsplit
    if url.startswith("lp:"):
        path = url[3:]
    else:
        parts = urlsplit(url)
        path = parts.path.lstrip("/") if (parts.scheme in ("https", "git")
                and parts.netloc == "git.launchpad.net" and not parts.query and not parts.fragment) else ""
    return path if re.fullmatch(r"[A-Za-z0-9~+._/-]+", path) and ".." not in path else ""


def _resolve_packaging_component(lp, recipe, root_repo, cancelled):
    """Only the existing assistant's explicit single nest-part recipe shape."""
    body = [line.strip().split() for line in recipe.recipe_text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    if len(body) != 2 or not recipe_branch(recipe.recipe_text, root_repo):
        raise RecipeChanged("Nicht eindeutig unterstützter Recipe-Aufbau.")
    fields = body[1]
    if (len(fields) != 6 or fields[0] != "nest-part" or fields[3:5] != ["debian", "debian"]
            or not re.fullmatch(r"[A-Za-z0-9._-]+", fields[1])):
        raise RecipeChanged("Packaging muss genau als nest-part debian debian eingebunden sein.")
    repo, github, branch = _resolve_recipe_component(lp, fields[2], fields[5], cancelled)
    return fields[1], repo, github, branch


def _resolve_recipe_component(lp, url, ref, cancelled):
    """Resolve an explicit Launchpad Git import and moving GitHub branch."""
    path = _launchpad_git_path(url)
    if not path:
        raise RecipeChanged("Packaging-Repository nicht eindeutig.")
    _check(cancelled)
    repo = lp.git_repositories.getByPath(path=path)
    if not repo or url not in _repo_aliases(repo) or not repo.code_import_link:
        raise RecipeChanged("Packaging-Git-Import nicht bestätigt.")
    branch = recipe_branch(url + " " + ref, repo)
    if not branch:
        raise RecipeChanged("Packaging-Branch ist kein beweglicher Git-Branch.")
    entry = lp.load(_api_link(repo.code_import_link))
    github = github_source_name(entry.url)
    if not github or entry.git_repository_link != repo.self_link or entry.review_status != "Reviewed":
        raise RecipeChanged("Packaging-GitHub-Quelle nicht bestätigt.")
    return repo, github, branch


def _control_at(repository, sha, cancelled, getter):
    item, _ = getter(_repo_path(repository) + "/contents/debian/control", cancelled, {"ref": sha})
    if (not isinstance(item, dict) or item.get("type") != "file" or item.get("path") != "debian/control"
            or item.get("encoding") != "base64" or not 0 < item.get("size", 0) <= 65536):
        raise ValueError("Control file not verified")
    raw = b64decode("".join(item["content"].split()), validate=True)
    if len(raw) != item["size"]:
        raise ValueError("Control file size mismatch")
    return raw.decode("utf-8")


def prepare_packaging_repair(repository, branch, base_sha, before, preview, cancelled):
    """Review the exact current branch, retaining the already observed diff."""
    diff, _, after = _control_candidate(preview, before)
    if not diff or not branch or not _sha(base_sha):
        raise ValueError("No supported repair candidate")
    repo, _ = _package_github_get(_repo_path(repository), cancelled)
    if repo.get("full_name", "").casefold() != repository.casefold() or not repo.get("node_id") or repo.get("archived") is not False:
        raise ValueError("Repository identity not confirmed")
    ref, _ = _package_github_get(_repo_path(repository) + "/branches/" + quote(branch, safe=""), cancelled)
    head = _sha((ref.get("commit") or {}).get("sha"))
    if ref.get("name") != branch or not head:
        raise ValueError("Branch not confirmed")
    if _control_at(repository, head, cancelled, _package_github_get) != before:
        raise RecipeChanged("debian/control changed; review manually")
    return PackagingRepair(repository, branch, base_sha, head, before, after, diff, repo["node_id"])



def _diagnostic_path(path):
    return bool(re.fullmatch(r"[A-Za-z0-9._+/-]{1,240}", path)
                and all(part not in ("", ".", "..") for part in path.split("/")))


def _missing_install_entries(preview):
    """Only explicit fatal dh_install entries with literal, safe source paths."""
    if not preview.missing_install_files:
        return ()
    result = []
    for line in preview.text.splitlines():
        match = re.fullmatch(r"dh_install: warning: ([a-z0-9][a-z0-9+.-]+) missing files: (.+)", line)
        if match:
            package, path = match.groups()
            path = path.removeprefix("./")
            if _diagnostic_path(path) and match.group(2) in preview.missing_install_files:
                result.append((package, path))
    return tuple(dict.fromkeys(result))[:3]


def _diagnostic_patch_paths(preview):
    paths = []
    for finding in preview.findings:
        if finding.code != "patch":
            continue
        for _, line in finding.evidence:
            match = re.search(r"(?:\bPatch |\bpatch )([A-Za-z0-9._+/-]+) (?:does not apply|failed to apply)", line)
            if match:
                name = match.group(1).removeprefix("debian/patches/")
                if _diagnostic_path(name):
                    paths.append("debian/patches/" + name)
    return tuple(dict.fromkeys(paths))[:2]


def _diagnostic_paths(preview):
    codes = {f.code for f in preview.findings}
    paths = []
    if preview.missing_install_files:
        paths.extend("debian/" + package + ".install" for package, _ in _missing_install_entries(preview))
        paths.append("debian/install")
        paths.extend(path.removeprefix("./") for path in preview.missing_install_files[:3])
    if codes & {"build_depends", "apt", "vdr_abi", "compiler", "linker"}:
        paths.append("debian/control")
    if "patch" in codes:
        paths.extend(("debian/patches/series", *_diagnostic_patch_paths(preview)))
    if "linker" in codes:
        paths.extend(("Makefile", "CMakeLists.txt"))
    if "upload" in codes:
        paths.append("debian/changelog")
    for finding in preview.findings:
        if finding.code == "compiler":
            for _, line in finding.evidence:
                match = re.match(r"^([^:]+):\d+(?::\d+)?:", line)
                if match:
                    paths.append(match.group(1).removeprefix("./"))
    return tuple(dict.fromkeys(p for p in paths if _diagnostic_path(p)))


def _packaging_evidence(preview, files, missing):
    """Describe only actually read base files; 404 is not proof of absence."""
    rows = []
    def add(label, text, path=""):
        rows.append((label, text, path))
    for package, path in _missing_install_entries(preview):
        manifests = ("debian/" + package + ".install", "debian/install")
        references = []
        referenced_manifest = ""
        for manifest in manifests:
            for n, line in enumerate(files.get(manifest, "").splitlines(), 1):
                fields = line.split()
                if fields and not fields[0].startswith("#") and path in [
                        field.removeprefix("./") for field in (fields[:-1] if len(fields) > 1 else fields)]:
                    references.append(f"{manifest}:{n}: {line[:240]}")
                    referenced_manifest = referenced_manifest or manifest
        state = ("present in base checkout" if path in files else
                 "not found or inaccessible at base checkout (HTTP 404)" if path in missing else
                 "not verified in base checkout")
        add("Install manifest evidence", package + " · " + path + "\n" + state + "\n" +
            ("\n".join(references) if references else "No exact literal source entry observed in the inspected manifests.") +
            "\nCompare the assembled source and generated files; do not remove a required install entry.",
            referenced_manifest or next((m for m in manifests if m in files), ""))
    if "debian/control" in files and any(f.code == "vdr_abi" for f in preview.findings):
        control = files["debian/control"]
        declarations = [(n, line) for n, line in enumerate(control.splitlines(), 1)
                        if re.search(r"\b(?:vdr-dev|vdr-abi-[A-Za-z0-9.+~:-]+)|\$\{vdr:Depends\}", line)]
        add("VDR ABI declarations", "\n".join(f"L{n}: {line[:240]}" for n, line in declarations[:8]) or
            "No literal VDR dependency declaration observed in the base control file.",
            "debian/control")
        add("VDR ABI interpretation", "vdr-abi-* may be a virtual dependency. Compare the Provides and ABI of the actual vdr/vdr-dev packages for the target series and architecture. Do not replace the required ABI with an arbitrary available version.")
    if "debian/patches/series" in files:
        series = files["debian/patches/series"]
        for path in _diagnostic_patch_paths(preview):
            name = path.removeprefix("debian/patches/")
            entries = [(n, line) for n, line in enumerate(series.splitlines(), 1)
                       if line.split() and line.split()[0] == name]
            status = ("present in base checkout" if path in files else
                      "not found or inaccessible (HTTP 404)" if path in missing else "not verified")
            add("Quilt series evidence", path + " · " + status + "\n" +
                ("\n".join(f"L{n}: {line[:240]}" for n, line in entries) if entries else
                 "No exact entry observed in the base series file.") +
                "\nCheck patch context and order on the assembled source; do not drop a failing patch automatically.",
                "debian/patches/series")
    if "debian/changelog" in files:
        first = files["debian/changelog"].splitlines()
        match = re.fullmatch(r"([a-z0-9][a-z0-9+.-]+) \(([^()\s]+)\) ([^;]+);.*", first[0]) if first else None
        if match:
            add("Base changelog version", match.group(1) + " · " + match.group(2) + " · " + match.group(3)
                + "\nRecipe-generated source versions may differ. Compare exact upload rejection and existing publications before choosing a version.",
                "debian/changelog")
    return tuple(rows)


def _matching_binary_source(lp, build, build_link, archive_link, cancelled):
    """Require one exact publication linked to this observed binary build."""
    archive = lp.load(_api_link(archive_link))
    if archive.self_link != archive_link:
        raise ValueError("Archive identity mismatch")
    candidates = archive.getPublishedSources(source_name=build.source_package_name,
        version=build.source_package_version, exact_match=True,
        distro_series=build.distro_series_link)[:6]
    if len(candidates) > 5:
        return None
    matched = []
    for source in candidates:
        _check(cancelled)
        if (source.archive_link == archive_link and source.distro_series_link == build.distro_series_link
                and source.source_package_name == build.source_package_name
                and source.source_package_version == build.source_package_version
                and any(b.self_link == build_link for b in source.getBuilds()[:51])):
            matched.append(source)
    return matched[0] if len(matched) == 1 else None


def _related_failed_log(source, selected_link, cancelled):
    """At most one readable sibling log from the same exact source publication.

    Different architecture/attempt is advisory context only, never the selected
    build's evidence. No guessed log URLs or unrelated source versions.
    """
    from .build_management import FAILED_BUILD_STATES, _details
    for sibling in source.getBuilds()[:10]:
        _check(cancelled)
        link = str(getattr(sibling, "self_link", "") or "")
        if (not link or link == selected_link
                or getattr(sibling, "buildstate", "") not in FAILED_BUILD_STATES
                or not (getattr(sibling, "build_log_url", "") or getattr(sibling, "upload_log_url", ""))):
            continue
        if (sibling.archive_link != source.archive_link
                or sibling.distro_series_link != source.distro_series_link
                or sibling.source_package_name != source.source_package_name
                or sibling.source_package_version != source.source_package_version):
            continue
        details = _details(sibling, "binary", link)
        return details, read_public_log(details.log_url, cancelled)
    return None


def _manifest_repository(lp, manifest, cancelled):
    """Historical base identity independently of today's recipe inventory."""
    from .publication_chain import _manifest_sha
    body = [line.strip().split() for line in manifest.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    if not body or len(body[0]) != 2:
        return None
    path = _launchpad_git_path(body[0][0])
    if not path:
        return None
    _check(cancelled)
    repo = lp.git_repositories.getByPath(path=path)
    if repo is None or not repo.code_import_link:
        return None
    aliases = _repo_aliases(repo)
    root_sha = _manifest_sha(manifest, aliases)
    if not root_sha:
        return None
    entry = lp.load(_api_link(repo.code_import_link))
    github = github_source_name(entry.url)
    if not github or entry.git_repository_link != repo.self_link or entry.review_status != "Reviewed":
        return None
    return repo, github, root_sha


def _repair_read_error(exc):
    code = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
    return "HTTP " + str(code) if str(code).isdigit() else type(exc).__name__


def _missing_file_references(identity, reconstructed, preview, cancelled):
    """Look up only the exact missing install paths in the verified public repository.

    Default branch and bounded descendant alternatives are references,
    never recipe targets or repair preimages. Works without a unique recipe.
    """
    from .packaging_draft import PinnedTree, _path_ok
    if not identity or reconstructed.patch_state not in ("native", "exact"):
        return ()
    paths = []
    states = reconstructed.patched_states if reconstructed.patch_state == "exact" else reconstructed.states
    for raw in preview.missing_install_files[:3]:
        path = raw.removeprefix("./")
        if (_path_ok(path, (path,)) and states.get(path) == "no literal entry in reconstructed archive tree"):
            paths.append(path)
    if not paths:
        return ()
    _, github, historical = identity
    base = _repo_path(github)
    meta, _ = _package_github_get(base, cancelled)
    if (str(meta.get("full_name", "")).casefold() != github.casefold()
            or meta.get("private") is not False):
        return ()
    default = meta.get("default_branch")
    if not isinstance(default, str) or not default:
        return ()
    paths = tuple(dict.fromkeys(paths))

    def inspect(branch, head, *, alternative=False):
        if not _sha(head):
            return ()
        if alternative and head != historical:
            comparison, _ = _package_github_get(base + "/compare/" + historical + "..." + head,
                                                cancelled, {"per_page": 1})
            if comparison.get("status") != "ahead":
                return ()
        pinned = PinnedTree(base, head, cancelled, _package_github_get, paths)
        rows = [DetailRow(("Reference checkout", github + " · " + branch + " @ " + head
                           + "\nHistorical base: " + historical
                           + "\nReference only; not a verified current recipe target.",
                           "https://github.com/" + github + "/commit/" + head))]
        for path in paths:
            _check(cancelled)
            try:
                content, mode = pinned.read(path)
                if content is None:
                    rows.append(DetailRow(("Reference file", path + " · absent from reference checkout", "")))
                else:
                    rows.append(RepairReferenceRow(("Reference file", path + " · found in reference checkout · " + mode,
                        "https://github.com/" + github + "/blob/" + head + "/" + quote(path, safe="/")),
                        path=path, content=content, repository=github, commit=head, mode=mode, branch=branch))
            except Cancelled:
                raise
            except Exception as exc:
                rows.append(DetailRow(("Reference file", path + " · unavailable: " + _repair_read_error(exc), "")))
        return tuple(rows)

    ref, _ = _package_github_get(base + "/branches/" + quote(default, safe=""), cancelled)
    head = _sha((ref.get("commit") or {}).get("sha"))
    if ref.get("name") != default or not head:
        return ()
    primary = inspect(default, head)
    def complete(rows):
        return {r.path for r in rows if isinstance(r, RepairReferenceRow) and r.content} == set(paths)
    if complete(primary):
        return primary
    # Bounded fallback: actual listed descendants only. Never change recipe.
    try:
        listed, _ = _package_github_get(base + "/branches", cancelled, {"per_page": 30})
        if not isinstance(listed, list):
            return primary
        candidates = sorted((r for r in listed[:30] if isinstance(r, dict)
                             and isinstance(r.get("name"), str) and r["name"] != default),
                            key=lambda r: (r["name"] != "main", r["name"]))
        for candidate in candidates[:3]:
            _check(cancelled)
            branch = candidate["name"]
            sha = _sha((candidate.get("commit") or {}).get("sha"))
            try:
                alternative = inspect(branch, sha, alternative=True)
                if complete(alternative):
                    return (DetailRow(("Reference fallback",
                        "Default branch incomplete; all missing paths found in one verified descendant checkout.", "")),) + alternative
            except Cancelled:
                raise
            except Exception as exc:
                primary += (DetailRow(("Reference fallback", branch + " · " + _repair_read_error(exc), "")),)
    except Cancelled:
        raise
    except Exception as exc:
        return primary + (DetailRow(("Reference fallback", "Unavailable: " + _repair_read_error(exc), "")),)
    return primary


def _replace_recipe_branch(text, previous, proposed):
    """Replace only the explicit base ref of a single-component recipe."""
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", proposed)
            or ".." in proposed or proposed.startswith("refs/")
            or re.fullmatch(r"[0-9a-fA-F]{7,40}", proposed)):
        return ""
    lines = text.splitlines(keepends=True)
    body = [i for i, line in enumerate(lines) if line.strip() and not line.lstrip().startswith("#")]
    if len(body) != 1:
        return ""
    index = body[0]
    match = re.fullmatch(r"([ \t]*\S+[ \t]+)(\S+)([ \t]*(?:\r?\n)?)", lines[index])
    if not match or match[2] not in (previous, "refs/heads/" + previous):
        return ""
    prefix = "refs/heads/" if match[2].startswith("refs/heads/") else ""
    lines[index] = match[1] + prefix + proposed + match[3]
    return "".join(lines)


def _debian_tree_sha(pinned):
    """Exact subtree identity covers every packaging file, mode and Quilt patch."""
    root = pinned._tree(pinned.root)
    entry = root.get("debian")
    if (not entry or entry.get("type") != "tree" or entry.get("mode") != "040000"
            or any(name.casefold() == "debian" and name != "debian" for name in root)):
        return ""
    sha = _sha(entry.get("sha"))
    if not sha:
        return ""
    files = pinned._tree(sha)
    for name in ("control", "rules", "changelog"):
        item = files.get(name, {})
        if (item.get("type") != "blob" or item.get("mode") not in ("100644", "100755")
                or (name == "rules" and item.get("mode") != "100755")
                or not _sha(item.get("sha"))):
            return ""
    return sha


def _recipe_update_settings(recipe):
    series = tuple(sorted(set(str(getattr(s, "self_link", s)) for s in recipe.distroseries)))
    daily, version = getattr(recipe, "build_daily", None), getattr(recipe, "deb_version_template", None)
    if not series or not isinstance(daily, bool) or not isinstance(version, str) or not version:
        return None
    return series, daily, version


def _review_recipe_branch_update(target, recipe, head, current, wanted, rows, cancelled, *, expected_control=None):
    """Prefer a forward branch with compatible, exactly reviewed packaging.

    Missing files require the identical Debian tree. A known compiler/linker
    dependency candidate may change exactly control to the reviewed text;
    every other packaging entry must remain identical. Neither proves a build.
    """
    from .packaging_draft import PinnedTree
    settings = _recipe_update_settings(recipe)
    if (not settings or target.series not in settings[0]
            or recipe.self_link != target.recipe or recipe.recipe_text != target.recipe_text
            or recipe.base_git_repository_link != target.lp_repository
            or recipe.daily_build_archive_link != target.archive):
        return None
    old_debian = _debian_tree_sha(current)
    if not old_debian or (not wanted and expected_control is None):
        return None
    def entries_except_control(pinned, tree_sha):
        return {name: (item.get("type"), item.get("mode"), item.get("sha"))
                for name, item in pinned._tree(tree_sha).items() if name != "control"}
    base = _repo_path(target.repository)
    tried = set()

    def inspect(branch, sha):
        if not branch or branch == target.branch or branch in tried or not _sha(sha):
            return None
        tried.add(branch)
        _check(cancelled)
        new_text = _replace_recipe_branch(target.recipe_text, target.branch, branch)
        if not new_text or new_text == target.recipe_text or sha == head:
            return None
        comparison, _ = _package_github_get(base + "/compare/" + head + "..." + sha,
                                           cancelled, {"per_page": 1})
        if comparison.get("status") != "ahead":
            return None
        candidate = PinnedTree(base, sha, cancelled, _package_github_get, wanted)
        new_debian = _debian_tree_sha(candidate)
        if not new_debian:
            return None
        if expected_control is None:
            if new_debian != old_debian:
                return None
            proof = "Vollständiger debian/-Git-Baum unverändert: " + old_debian
        else:
            before_control, before_mode = current.read("debian/control")
            after_control, after_mode = candidate.read("debian/control")
            if (not before_control or before_control == after_control or after_control != expected_control
                    or before_mode != after_mode or
                    entries_except_control(current, old_debian) != entries_except_control(candidate, new_debian)):
                return None
            proof = ("Der bekannte Build-Depends-Kandidat ist exakt in debian/control enthalten. "
                     "Alle übrigen Debian-Dateien und Modi unverändert; "
                     "Abhängigkeitsauflösung und Build bleiben ungeprüft.\n" + old_debian + " → " + new_debian)
        for path in wanted:
            content, mode = candidate.read(path)
            if not content or mode not in ("100644", "100755"):
                return None
        series, daily, version = settings
        update = RecipeBranchUpdate(target.branch, head, target.recipe_text,
                                    series, daily, version, old_debian, new_debian)
        evidence = ("Bisheriger Rezeptzweig: " + target.branch + " @ " + head
                    + "\nEmpfohlener Rezeptzweig: " + branch + " @ " + sha
                    + "\nHistorischer Fehlerstand: " + target.base_sha
                    + ("\nAlle fehlenden Dateien vorhanden: " + ", ".join(wanted) if wanted else "")
                    + "\n" + proof
                    + "\nZiel-PPA: " + target.archive
                    + "\nBetroffene Rezeptserien: " + ", ".join(series)
                    + "\nExpliziter Neubau nur für: " + target.series
                    + "\nDaily-Build: " + ("aktiv" if daily else "inaktiv")
                    + " · Versionsmuster: " + version
                    + "\nGit-Import: " + target.import_link
                    + "\n\nVorher:\n" + target.recipe_text
                    + "\n\nNachher:\n" + new_text
                    + "\n\nKein GitHub-Commit. Ein erfolgreicher Neubau ist noch nicht nachgewiesen.")
        reviewed = replace(target, branch=branch, head=sha, recipe_text=new_text,
                           diff=evidence, recipe_update=update)
        return RepairExistingSourceRow(("Vorhandene Fehlerkorrektur gefunden", evidence,
                    "https://github.com/" + target.repository + "/commit/" + sha), reviewed=reviewed)

    def try_branch(branch, sha):
        try:
            return inspect(branch, sha)
        except Cancelled:
            raise
        except Exception:
            return None

    # Reuse reference lookup provenance first; only search further if that
    # checkout is not a suitable recipe source. No repository-wide file scan.
    references = tuple(dict.fromkeys((r.branch, r.commit) for r in rows
        if isinstance(r, RepairReferenceRow) and r.repository.casefold() == target.repository.casefold()
        and r.branch))
    for branch, sha in references[:3]:
        result = try_branch(branch, sha)
        if result is not None:
            return result
    listed, _ = _package_github_get(base + "/branches", cancelled, {"per_page": 30})
    candidates = {r["name"]: _sha((r.get("commit") or {}).get("sha"))
                  for r in listed[:30] if isinstance(r, dict) and isinstance(r.get("name"), str)} if isinstance(listed, list) else {}
    names = tuple(dict.fromkeys(("main", "master", *sorted(candidates))))
    for branch in [name for name in names if name != target.branch and name not in tried][:3]:
        sha = candidates.get(branch)
        if not sha:
            try:
                ref, _ = _package_github_get(base + "/branches/" + quote(branch, safe=""), cancelled)
                sha = _sha((ref.get("commit") or {}).get("sha")) if ref.get("name") == branch else ""
            except Cancelled:
                raise
            except Exception:
                continue
        result = try_branch(branch, sha)
        if result is not None:
            return result
    return None


def _review_existing_control_repair(target, preview, before, recipe, cancelled):
    """Reuse an exact known dependency addition instead of generating it again."""
    from .packaging_draft import PinnedTree
    if target.component or not before or preview.missing_install_files:
        return None
    diff, evidence, after = _control_candidate(preview, before)
    if not diff:
        return None
    base = _repo_path(target.repository)
    ref, _ = _package_github_get(base + "/branches/" + quote(target.branch, safe=""), cancelled)
    head = _sha((ref.get("commit") or {}).get("sha"))
    if ref.get("name") != target.branch or not head:
        return None
    historical = PinnedTree(base, target.base_sha, cancelled, _package_github_get)
    text, mode = historical.read("debian/control")
    if text != before or mode not in ("100644", "100755"):
        return None
    current = historical
    if head != target.base_sha:
        comparison, _ = _package_github_get(base + "/compare/" + target.base_sha + "..." + head,
                                           cancelled, {"per_page": 1})
        if comparison.get("status") != "ahead":
            return None
        current = PinnedTree(base, head, cancelled, _package_github_get)
        current_text, current_mode = current.read("debian/control")
        if current_mode != mode:
            return None
        if current_text == after:
            reviewed = replace(target, head=head)
            return RepairExistingSourceRow(("Vorhandener neuer Quellstand",
                target.repository + " · " + target.branch + "\nAlt: " + target.base_sha + "\nNeu: " + head
                + "\nDer bekannte Build-Depends-Kandidat ist bereits exakt enthalten: "
                + ", ".join(package for _, _, package in evidence)
                + "\nKein GitHub-Commit nötig. Abhängigkeitsauflösung, Import, Build und Publikation sind noch zu prüfen.",
                "https://github.com/" + target.repository + "/commit/" + head), reviewed=reviewed)
        if current_text != before:
            return None
    return _review_recipe_branch_update(target, recipe, head, current, (), (), cancelled,
                                        expected_control=after)


def _review_missing_install_repair(target, reconstructed, preview, rows, cancelled, *, recipe=None, alternatives=None):
    """Offer one exact repair: existing descendant or original-file restoration.

    Only a single-base recipe is supported here. An archived install declaration
    and absent source path must both be verified before touching the target.
    Never restore files from a different repository or from an AI excerpt.
    """
    from difflib import unified_diff
    from .packaging_draft import PinnedTree, PackagingDraft, prepare_files, _path_ok
    from .project_assistant import PackagingSource
    if target.component or reconstructed is None or reconstructed.patch_state not in ("native", "exact"):
        return None
    entries = _missing_install_entries(preview)
    wanted = tuple(dict.fromkeys(raw.removeprefix("./") for raw in preview.missing_install_files))
    if (not wanted or len(wanted) > 3 or set(wanted) != {path for _, path in entries}
            or any(not _path_ok(path, (path,)) for path in wanted)):
        return None
    absent = "no literal entry in reconstructed archive tree"
    for path in wanted:
        if (reconstructed.states.get(path) != absent or
                (reconstructed.patch_state == "exact" and reconstructed.patched_states.get(path) != absent)):
            return None

    def declares(content, path):
        return isinstance(content, str) and any(
            path in [field.removeprefix("./") for field in (fields[:-1] if len(fields) > 1 else fields)]
            for line in content.splitlines()
            if (fields := line.split()) and not fields[0].startswith("#"))

    base = _repo_path(target.repository)
    ref, _ = _package_github_get(base + "/branches/" + quote(target.branch, safe=""), cancelled)
    head = _sha((ref.get("commit") or {}).get("sha"))
    if ref.get("name") != target.branch or not head:
        return None
    pinned = PinnedTree(base, target.base_sha, cancelled, _package_github_get, wanted)
    manifests = {}
    for package, path in entries:
        for name in ("debian/" + package + ".install", "debian/install"):
            text = reconstructed.files.get(name)
            if (declares(text, path) and
                    (reconstructed.patch_state == "native" or reconstructed.patched_files.get(name) == text)
                    and pinned.read(name)[0] == text):
                manifests[path] = name
                break
    if set(manifests) != set(wanted) or any(pinned.read(path) != (None, None) for path in wanted):
        return None

    remaining = wanted
    current = pinned
    if head != target.base_sha:
        comparison, _ = _package_github_get(base + "/compare/" + target.base_sha + "..." + head,
                                           cancelled, {"per_page": 1})
        if comparison.get("status") != "ahead":
            return None
        current = PinnedTree(base, head, cancelled, _package_github_get, wanted)
        current_files = {path: current.read(path) for path in wanted}
        current_manifests = {name: current.read(name)[0] for name in set(manifests.values())}
        if all(current_files[path][0] and declares(current_manifests[manifests[path]], path) for path in wanted):
            reviewed = replace(target, head=head)
            return RepairExistingSourceRow(("Vorhandener neuer Quellstand",
                target.repository + " · " + target.branch + "\nAlt: " + target.base_sha + "\nNeu: " + head
                + "\nAlle fehlenden Installationsdateien im tatsächlichen neueren Rezeptzweig vorhanden: "
                + ", ".join(wanted) + "\nKein GitHub-Commit nötig. Import, Build und Publikation sind noch zu prüfen.",
                "https://github.com/" + target.repository + "/commit/" + head), reviewed=reviewed)
        # Rebase only the literal file additions, never an old patch against
        # changed packaging declarations or a divergent recipe branch.
        if any(current_manifests[name] != reconstructed.files.get(name)
               for name in current_manifests):
            return None
        if any(not value and (value, mode) != (None, None)
               for value, mode in current_files.values()):
            return None
        remaining = tuple(path for path in wanted if current_files[path] == (None, None))
        if not remaining:
            return None

    preferred = None
    if recipe is not None:
        try:
            preferred = _review_recipe_branch_update(target, recipe, head, current, wanted, rows, cancelled)
        except Cancelled:
            raise
        except Exception:
            # An unavailable alternative must not remove the ordinary repair.
            pass
    if preferred is not None and alternatives is None:
        return preferred
    refs = {row.path: row for row in rows if isinstance(row, RepairReferenceRow)
            and row.repository.casefold() == target.repository.casefold()
            and _sha(row.commit) and row.mode in ("100644", "100755")}
    if not all(path in refs for path in remaining):
        return preferred
    if len({refs[path].commit for path in remaining}) != 1:
        return preferred
    restorations = {path: (refs[path].content, refs[path].mode) for path in remaining}
    if (any(not content or not content.endswith("\n") or len(content.encode("utf-8")) > 16000
            for content, mode in restorations.values())):
        return preferred
    patch = "".join("".join(unified_diff([], content.splitlines(keepends=True),
                                fromfile="/dev/null", tofile="b/" + path))
                    for path, (content, mode) in restorations.items())
    source = PackagingSource(target.repository, target.branch, head, "", "", ())
    try:
        repo_id, tree, changes, diff, _ = prepare_files(source, patch, cancelled, _package_github_get,
            repair_preimages={}, repair_restorations=restorations)
        if repo_id != target.repo_id:
            raise RecipeChanged("GitHub-Repository-Identität hat sich geändert.")
    except Cancelled:
        raise
    except Exception:
        if preferred is not None:
            return preferred
        raise
    # Keep the original blob reference visible in the reviewed confirmation.
    diff = "Originaldateien aus " + target.repository + " @ " + refs[remaining[0]].commit + "\n\n" + diff
    draft = PackagingDraft(target.repository, target.branch, head, repo_id, tree,
                           changes, diff, (), None, remaining)
    reviewed = replace(target, head=head, diff=diff, draft=draft)
    fallback = PackagingRepairRow(("Geprüfte Wiederherstellung fehlender Dateien",
        target.repository + " · " + target.branch + "\nHEAD: " + head + "\nFehlerstand: " + target.base_sha + "\n" + diff,
        "https://github.com/" + target.repository + "/commit/" + head), reviewed=reviewed)
    if preferred is not None:
        alternatives.append(fallback)
        return preferred
    return fallback


def _recipe_from_binary_manifest(lp, manifest, archive, series, cancelled, *, identity=None):
    """Resolve the current repair target from the verified historical source.

    A unique current recipe is a target candidate, not proof of its historical
    configuration. Never select by package name or a guessed GitHub repository.
    """
    from .publication_chain import _packaging_manifest_sha
    body = [line.strip().split() for line in manifest.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    if len(body) not in (1, 2) or len(body[0]) != 2:
        return ""
    identity = identity or _manifest_repository(lp, manifest, cancelled)
    if identity is None:
        return ""
    repo, github, root_sha = identity
    aliases = _repo_aliases(repo)
    page = repository_recipes((repo.self_link, github), 0, cancelled)
    if page.has_next or page.repository_link != repo.self_link:
        return ""
    candidates = []
    for row in page.rows:
        _check(cancelled)
        if len(row.cells) < 4 or row.cells[2] != "Basisrepository" or row.cells[3] != archive or not row.recipe_link:
            continue
        recipe = lp.load(_api_link(row.recipe_link))
        if (recipe.self_link != row.recipe_link or recipe.base_git_repository_link != repo.self_link
                or recipe.daily_build_archive_link != archive
                or series not in tuple(str(getattr(s, "self_link", s)) for s in recipe.distroseries)
                or not recipe_branch(recipe.recipe_text, repo)):
            continue
        instructions = [line.strip() for line in recipe.recipe_text.splitlines()
                        if line.strip() and not line.lstrip().startswith("#")]
        if len(instructions) != len(body):
            continue
        if len(body) == 2:
            try:
                name, component, _, _ = _resolve_packaging_component(lp, recipe, repo, cancelled)
                if not _packaging_manifest_sha(manifest, aliases, root_sha, name, _repo_aliases(component)):
                    continue
            except RecipeChanged:
                continue
        candidates.append(recipe.self_link)
    unique = tuple(dict.fromkeys(candidates))
    return unique[0] if len(unique) == 1 else ""


def analyze_failed_packaging(build_link, kind, log_url, preview, recipe_link, cancelled):
    """Explicit, bounded read of the observed build and current configuration.

    A recognized recipe checkout or exact binary source manifest can establish
    base provenance. Current recipe settings alone cannot.
    """
    from urllib.error import HTTPError
    from time import monotonic
    from .build_management import FAILED_BUILD_STATES, _details
    from .ppa_admin import read_ppa
    from urllib.parse import urlsplit

    rows = []
    def add(label, value, link=""):
        rows.append(DetailRow((label, str(value), link)))
    def page():
        # Stamp only freshly attributable repair targets, not arbitrary log rows.
        from .repair_tracking import stamp_repair_evidence
        stamped = stamp_repair_evidence(rows, preview, kind, getattr(details, "architecture", ""), build_link)
        return DetailPage("Packaging analysis", ("Check", "Evidence", "Link"), stamped, 0, False,
                          "Read-only; current configuration is not historical build configuration.")
    def error(exc):
        _check(cancelled)
        code = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
        return "HTTP " + str(code) if str(code).isdigit() else type(exc).__name__

    _check(cancelled)
    lp = public_session()
    build = lp.load(_api_link(build_link))
    details = _details(build, kind, build_link)
    if details.state not in FAILED_BUILD_STATES or (log_url and details.log_url != log_url):
        add("Build", "Build/log changed or no longer failed; reopen the build log.")
        return page()
    add("Build", details.state + " · " + details.series + " · " + details.architecture, details.web_link)
    if kind == "binary":
        try:
            from .build_management import newer_successful_build
            newer = newer_successful_build(lp.load(_api_link(details.archive)), build, cancelled)
            if newer is not None:
                rows.append(RepairSupersededRow(("Fehler durch neueren erfolgreichen Build abgelöst",
                    str(build.source_package_version) + " → " + newer.cells[1]
                    + "\n" + details.archive + " · " + details.series + " · " + details.architecture
                    + "\nNeuerer Binär-Build erfolgreich; Veröffentlichung nicht geprüft. Keine Reparatur erforderlich.",
                    newer.build_link), build_link=newer.build_link, build_kind="binary"))
                return page()
        except Cancelled:
            raise
        except Exception as exc:
            add("Aktueller Buildstand", "Nicht bestätigt: " + error(exc))
    if preview is None:
        log_url = details.log_url
        if log_url:
            try:
                preview = read_public_log(log_url, cancelled)
            except Cancelled:
                raise
            except Exception as exc:
                add("Build error", "Build log unavailable: " + error(exc), log_url)
    log_missing = preview is None
    if log_missing:
        from .launchpad import LogPreview
        rows.append(DetailRow(("Build log unavailable",
            "Launchpad stellt für diesen Build kein lesbares Log bereit. "
            "Quellpaket und Konfiguration werden trotzdem geprüft. "
            "Ohne Fehlerbeleg keine gesicherte Korrektur; Builddetails erlauben ggf. einen neuen Versuch.",
            details.web_link), build_link=build_link, build_kind=kind))
        preview = LogPreview("", False)
    from .launchpad import format_build_log_findings
    if preview.missing_install_files:
        add("Missing install files", "\n".join(preview.missing_install_files[:12]), log_url)
    if preview.findings:
        add("Build error evidence", format_build_log_findings(preview.findings, True), log_url)
    elif not preview.missing_install_files and not log_missing:
        lines = [line[:240] for line in preview.text.splitlines() if line.strip()]
        add("Build error", "No recognized cause. Last lines of the loaded log preview:\n" +
            "\n".join(lines[-15:]), log_url)
    if preview.truncated:
        add("Log scope", "Preview is limited to 2 MiB; later error lines may be missing.", log_url)
    add("Target PPA", details.archive)
    if kind == "binary":
        version = str(getattr(build, "source_package_version", "") or "")
        if version:
            add("Observed build source version", version)
    paths_for_source = _diagnostic_paths(preview)
    if log_missing:
        paths_for_source = ("debian/control", "debian/rules", "debian/changelog")
    # Reuse the public PPA reader; its dependency list is explicitly bounded.
    ppa = None
    parsed = urlsplit(details.archive)
    match = re.fullmatch(r"/devel/~([^/]+)/ubuntu/\+archive/([^/]+)", parsed.path)
    if parsed.scheme == "https" and parsed.netloc == "api.launchpad.net" and match and not parsed.query and not parsed.fragment:
        try:
            ppa = read_ppa(*match.groups(), cancelled)
            if ppa.link != details.archive:
                raise ValueError("PPA identity changed")
            add("Current PPA architectures", ", ".join(ppa.processors) if ppa.processors is not None else "Unknown")
            if ppa.dependencies is None:
                add("Current PPA dependencies", "Unknown")
            else:
                add("Current PPA dependencies", "\n".join(" · ".join(d) for d in ppa.dependencies)
                    or "No explicit additional archive dependencies observed")
                if ppa.dependencies_more:
                    add("PPA dependencies", "Partial list (50 entries)")
        except Cancelled:
            raise
        except Exception as exc:
            add("Current PPA configuration", "Unavailable: " + error(exc))
    # Query only the target and at most two explicitly configured archives.
    # This is publication evidence today, not historical APT solvability.
    packages = _diagnostic_dependency_names(preview)
    if any(name.startswith("vdr-abi-") for name in packages):
        add("VDR ABI lookup", ", ".join(name for name in packages if name.startswith("vdr-abi-"))
            + " · virtual dependency possible; checking vdr and vdr-dev publications, not asserting Provides.")
        packages = ("vdr", "vdr-dev")
    if ppa is not None and packages:
        archive_links = list(dict.fromkeys([details.archive] +
            [d[0] for d in (ppa.dependencies or ()) if d[0]]))
        deadline = monotonic() + 15
        for archive_link in archive_links[:3]:
            _check(cancelled)
            if monotonic() >= deadline:
                add("Package availability", "Further archive checks omitted (time budget).")
                break
            try:
                archive = lp.load(_api_link(archive_link))
                if archive.self_link != archive_link or archive.private is not False:
                    raise ValueError("Public archive identity not confirmed")
                for name in packages:
                    _check(cancelled)
                    if monotonic() >= deadline:
                        break
                    try:
                        filters = {"distro_series": build.distro_series_link}
                        arch_link = getattr(build, "distro_arch_series_link", None) if kind == "binary" else None
                        if arch_link:
                            filters = {"distro_arch_series": arch_link}
                        batch = archive.getPublishedBinaries(binary_name=name, exact_match=True,
                                                             status="Published", **filters)[:6]
                        versions = tuple(dict.fromkeys(str(b.binary_package_version) for b in batch
                                         if b.binary_package_name == name))
                        add("Current package publications", name + " · " + archive_link + "\n"
                            + (", ".join(versions[:5]) if versions else "No matching publication observed")
                            + (" · partial list" if len(batch) > 5 else ""))
                    except Cancelled:
                        raise
                    except Exception as exc:
                        add("Current package publications", name + " · unavailable: " + error(exc))
            except Cancelled:
                raise
            except Exception as exc:
                add("Current package publications", archive_link + " · unavailable: " + error(exc))
        if len(archive_links) > 3 or ppa.dependencies_more:
            add("Scope", "Archive scan partial; distribution mirrors and dependency resolution not proven.")
    # A binary build can identify its published source without any current
    # recipe or GitHub association. Read that archive once, independently.
    archived_files = {}
    reconstructed = None
    if kind == "binary":
        try:
            from .publication_chain import (read_source_packaging, reconstruct_published_source,
                                            SourceIntegrityError, SourceReconstructionUnavailable)
            source = _matching_binary_source(lp, build, build_link, details.archive, cancelled)
            if source is None:
                add("Source publication", "No unique matching source publication for this build.")
            else:
                add("Source publication", str(source.source_package_version), source.self_link)
                if log_missing:
                    try:
                        related = _related_failed_log(source, build_link, cancelled)
                        if related is not None:
                            related_details, related_preview = related
                            findings = format_build_log_findings(related_preview.findings, True)
                            if related_preview.missing_install_files:
                                findings += "\n" + "\n".join(related_preview.missing_install_files[:12])
                            if not findings.strip():
                                findings = "\n".join(line[:240] for line in
                                    related_preview.text.splitlines()[-15:])
                            if findings.strip():
                                add("Related build error evidence", "Anderer Build desselben Quellpakets; "
                                    "nicht der Fehlerbeleg des ausgewählten Builds. "
                                    + related_details.series + " · " + related_details.architecture
                                    + "\n" + findings, related_details.web_link)
                    except Cancelled:
                        raise
                    except Exception as exc:
                        add("Related build log", "Unavailable: " + error(exc))
                try:
                    reconstructed = reconstruct_published_source(source, paths_for_source, cancelled)
                except (Cancelled, SourceIntegrityError):
                    raise
                except SourceReconstructionUnavailable as exc:
                    add("Source reconstruction", "Partial: " + str(exc))
                except Exception as exc:
                    add("Source reconstruction", "Unavailable: " + error(exc))
                if reconstructed is not None:
                    add("Source archive integrity", reconstructed.format + " · SHA-256 and size match DSC for "
                        + ", ".join(reconstructed.verified_files)
                        + "\nOpenPGP signature not verified.")
                    add("Reconstructed source scope", str(reconstructed.entry_count)
                        + " logical archive entries · original and Debian archive overlay; "
                        "generated files, metadata/modes and link targets not verified.")
                    for path in _diagnostic_paths(preview):
                        if path in reconstructed.states:
                            add("Reconstructed source file", path + " · " + reconstructed.states[path]
                                + " (before Quilt/build)")
                    if reconstructed.patch_state == "exact":
                        add("Quilt replay", str(len(reconstructed.applied_patches)) + " patches replayed in series order"
                            + ("\n" + "\n".join(reconstructed.applied_patches) if reconstructed.applied_patches else "")
                            + "\n" + reconstructed.patch_note)
                        for path in _diagnostic_paths(preview):
                            if path in reconstructed.patched_states:
                                state = reconstructed.patched_states[path]
                                before = reconstructed.files.get(path)
                                after = reconstructed.patched_files.get(path)
                                changed = (state != reconstructed.states.get(path) or before != after)
                                add("Patched source file", path + " · " + state
                                    + (" · changed by Quilt" if changed else " · unchanged by Quilt")
                                    + ("\n" + after[:1200] if changed and isinstance(after, str) else "")
                                    + "\nReconstructed text, not generated build output.")
                    else:
                        add("Quilt replay", reconstructed.patch_state + " · " + reconstructed.patch_note)
                    archived_files = {path: content for path, content in reconstructed.files.items()
                                      if path.startswith("debian/")}
                else:
                    archived_files = read_source_packaging(source, paths_for_source, cancelled)
                    add("Published source scope", "Debian/native source archive from the exact publication; "
                        "not the unpacked or patched build tree. Orig archives, generated files and "
                        "actual Quilt application are not verified; archive checksums are not verified.")
                for path, content in archived_files.items():
                    add("Published source file", path + (" · text unavailable" if content is None
                        else " · archived text\n" + content[:1200]))
                for package, path in _missing_install_entries(preview):
                    for manifest in ("debian/" + package + ".install", "debian/install"):
                        for n, line in enumerate((archived_files.get(manifest) or "").splitlines(), 1):
                            fields = line.split()
                            if fields and not fields[0].startswith("#") and path in [
                                    field.removeprefix("./") for field in (fields[:-1] if len(fields) > 1 else fields)]:
                                add("Published install manifest evidence", f"{manifest}:{n}: {line[:240]}")
                series = archived_files.get("debian/patches/series") or ""
                for path in _diagnostic_patch_paths(preview):
                    name = path.removeprefix("debian/patches/")
                    for n, line in enumerate(series.splitlines(), 1):
                        if line.split() and line.split()[0] == name:
                            add("Published Quilt series evidence", f"{path} · L{n}: {line[:240]} (declared, not proven applied)")
        except Cancelled:
            raise
        except SourceIntegrityError as exc:
            add("Source archive integrity", "Mismatch: " + str(exc) + "; archive evidence not used.")
        except Exception as exc:
            add("Published source archive", "Unavailable: " + error(exc))
    if kind == "binary" and reconstructed is not None:
        manifest = reconstructed.files.get("debian/git-build-recipe.manifest") or ""
        identity = None
        try:
            identity = _manifest_repository(lp, manifest, cancelled)
            if preview.missing_install_files and identity:
                rows.extend(_missing_file_references(identity, reconstructed, preview, cancelled))
        except Cancelled:
            raise
        except Exception as exc:
            add("Reference lookup", "Not confirmed: " + error(exc))
        if not recipe_link and identity:
            try:
                recipe_link = _recipe_from_binary_manifest(lp, manifest, details.archive,
                    str(getattr(build, "distro_series_link", "") or ""), cancelled, identity=identity)
                if recipe_link:
                    add("Repair recipe", "Unique current target matches historical source manifest.", recipe_link)
            except Cancelled:
                raise
            except Exception as exc:
                add("Recipe resolution", "Not confirmed: " + error(exc))
        if preview.missing_install_files and not identity:
            add("Reference lookup", "No verified historical repository identity; no guessed GitHub source used.")
    if not recipe_link:
        add("Source provenance", "No unique verified current recipe target. Reference files, if available, are advisory only.")
        return page()

    try:
        # The recipe came from the selected build history/project association,
        # not a guessed name. Membership must be confirmed by the build's web
        # identity before its current configuration can be used.
        recipe = lp.load(_api_link(recipe_link))
        if recipe.self_link != recipe_link:
            raise ValueError("Recipe identity mismatch")
        recipe_web = str(recipe.web_link or "").rstrip("/")
        if kind == "recipe" and (not recipe_web or not details.web_link.startswith(recipe_web + "/+build/")):
            add("Source provenance", "Recipe/build association not confirmed; GitHub files not inspected.")
            return page()
        add("Current associated recipe", str(recipe.name), recipe_web)
        add("Current recipe target", str(recipe.daily_build_archive_link or ""))
        instructions = [line.strip() for line in recipe.recipe_text.splitlines()
                        if line.strip() and not line.lstrip().startswith("#")]
        if len(instructions) > 1:
            add("Current recipe composition", "\n".join(line[:300] for line in instructions[:8])
                + ("\nAdditional instructions omitted." if len(instructions) > 8 else "")
                + "\nCurrent configuration only. Merged/nested packaging is not reconstructed; no automatic commit.",
                recipe_web)
        repo = lp.load(_api_link(recipe.base_git_repository_link))
        if repo.self_link != recipe.base_git_repository_link or not repo.code_import_link:
            raise ValueError("Base repository not confirmed")
        entry = lp.load(_api_link(repo.code_import_link))
        if entry.git_repository_link != repo.self_link or entry.review_status != "Reviewed":
            raise ValueError("Git import not confirmed")
        github = github_source_name(entry.url)
        branch = recipe_branch(recipe.recipe_text, repo)
        aliases = _repo_aliases(repo)
        if kind == "recipe":
            prefix = _checkout_prefix(preview.text, aliases, branch) if branch and github else ""
        else:
            from .publication_chain import _manifest_sha
            manifest = archived_files.get("debian/git-build-recipe.manifest")
            prefix = _manifest_sha(manifest, aliases) if manifest and github else ""
        if not prefix:
            add("Source provenance", "No unambiguous base checkout or matching source manifest.")
            return page()
        # Full manifest SHAs refer to Git objects; avoid the commit diff endpoint.
        endpoint = "/git/commits/" if _sha(prefix) else "/commits/"
        try:
            response, _ = _package_github_get(_repo_path(github) + endpoint + prefix, cancelled)
        except Cancelled:
            raise
        except Exception as exc:
            add("Historical checkout", github + " @ " + prefix + " · " + endpoint
                + " · " + _repair_read_error(exc),
                "https://github.com/" + github + "/commit/" + prefix)
            return page()
        sha = _sha(response.get("sha"))
        if not sha or not sha.startswith(prefix):
            raise ValueError("Checkout commit not confirmed")
        add("Observed base checkout", github + " · " + sha, "https://github.com/" + github + "/commit/" + sha)
        add("Scope", "Base checkout only; general recipe merges and generated source files are not reconstructed.")
        component = None
        if kind == "binary" and reconstructed is not None and len(instructions) > 1:
            from .publication_chain import _packaging_manifest_sha
            from .packaging_draft import PinnedTree
            name, package_repo, package_github, package_branch = _resolve_packaging_component(lp, recipe, repo, cancelled)
            package_sha = _packaging_manifest_sha(manifest or "", aliases, sha, name, _repo_aliases(package_repo))
            if not package_sha:
                raise RecipeChanged("Historical packaging manifest is not an exact match.")
            root_tree = PinnedTree(_repo_path(github), sha, cancelled, _package_github_get)
            if any(path.casefold() == "debian" for path in root_tree._tree(root_tree.root)):
                raise RecipeChanged("Base checkout already contains debian; ownership ambiguous.")
            root_ref, _ = _package_github_get(_repo_path(github) + "/branches/" + quote(branch, safe=""), cancelled)
            if root_ref.get("name") != branch or _sha((root_ref.get("commit") or {}).get("sha")) != sha:
                raise RecipeChanged("Base branch changed since failed build.")
            component = PackagingComponent(github, repo.self_link, branch, sha, name, str(source.source_package_name))
            repo, github, branch, sha = package_repo, package_github, package_branch, package_sha
            add("Observed packaging checkout", github + " · " + branch + " @ " + sha,
                "https://github.com/" + github + "/commit/" + sha)
    except Cancelled:
        raise
    except Exception as exc:
        add("Source provenance", "Unavailable: " + error(exc))
        return page()

    paths = tuple(p for p in paths_for_source if not component or p.startswith("debian/"))
    files = {}
    missing = set()
    deadline = monotonic() + 10
    for path in paths:
        _check(cancelled)
        if sum(row.cells[0] == "Base file" for row in rows) >= 6 or monotonic() >= deadline:
            add("Scope", "Further file reads omitted (request limit).")
            break
        if not re.fullmatch(r"[A-Za-z0-9._+/-]{1,240}", path) or any(p in ("", ".", "..") for p in path.split("/")):
            continue
        try:
            item, _ = _package_github_get(_repo_path(github) + "/contents/" + quote(path, safe="/"),
                                           cancelled, {"ref": sha})
            if (not isinstance(item, dict) or item.get("type") != "file" or item.get("path") != path
                    or item.get("encoding") != "base64" or not 0 <= item.get("size", -1) <= 65536):
                add("Base file", path + " · not confirmed as a small text file")
                continue
            raw = b64decode("".join(item["content"].split()), validate=True)
            if len(raw) != item["size"]:
                raise ValueError("File size mismatch")
            value = raw.decode("utf-8")
            files[path] = value
            if isinstance(archived_files.get(path), str):
                add("Published/base comparison", path + (" · identical text" if archived_files[path] == value
                    else " · differs from the observed GitHub base; ownership and patch effects not established"))
            excerpt = ""
            if path == "debian/control":
                match = re.search(r"(?m)^Build-Depends(?:-Arch|-Indep)?:[^\n]*(?:\n[ \t][^\n]*)*", value)
                if match:
                    excerpt = "\n" + match.group(0)[:1200]
            elif path.endswith(".install") or path in ("debian/install", "debian/patches/series", "debian/changelog"):
                excerpt = "\n" + value[:1200]
            file_link = "https://github.com/" + github + "/blob/" + sha + "/" + quote(path, safe="/")
            add("Base file", path + " · present" + excerpt, file_link)
            if path == "debian/control":
                diff, evidence = propose_control_diff(preview, value)
                if diff:
                    add("Candidate rationale", "\n".join(f"L{n}: {header} → {package}" for n, header, package in evidence)
                        + "\nCandidate only: verify package availability, include paths, ABI and assembled recipe source. "
                          "The patch targets the observed base commit, not the current branch; no change applied.", file_link)
                    add("Candidate diff (not applied)", diff, file_link)
                    # Current recipe must be a single base checkout. Do not
                    # write to a guessed packaging branch or a merged tree.
                    body = [line for line in recipe.recipe_text.splitlines()
                            if line.strip() and not line.lstrip().startswith("#")]
                    if kind == "recipe" and len(body) == 1 and branch:
                        try:
                            repair = prepare_packaging_repair(github, branch, sha, value, preview, cancelled)
                            # Preserve exact failed target and current recipe identity
                            # for a subsequent explicitly reviewed Launchpad action.
                            owner = re.fullmatch(r"https://api\.launchpad\.net/devel/~([A-Za-z0-9][A-Za-z0-9+.-]*)",
                                                 str(getattr(recipe, "owner_link", "")))
                            repair = replace(repair, lp_repository=repo.self_link, recipe=recipe.self_link,
                                             recipe_owner=owner.group(1) if owner else "",
                                             recipe_text=recipe.recipe_text, import_link=repo.code_import_link,
                                             archive=details.archive,
                                             series=str(getattr(build, "distro_series_link", "") or ""))
                            rows.append(PackagingRepairRow(("Reviewed repair target",
                                f"{repair.repository} · {repair.branch}\nHEAD: {repair.head}\n"
                                f"Base: {repair.base_sha}\nOnly debian/control; commit requires explicit confirmation.\n"
                                + repair.diff, file_link), reviewed=repair))
                        except Cancelled:
                            raise
                        except RecipeChanged:
                            add("Repair target", "Current debian/control differs from the built base; manual review required.")
                        except Exception as exc:
                            add("Repair target", "Not confirmed: " + error(exc))
                    else:
                        add("Repair target", "Copy only: binary or composed recipe source ownership not proven.")
        except Cancelled:
            raise
        except HTTPError as exc:
            if exc.code == 404:
                missing.add(path)
            add("Base file", path + (" · not found or inaccessible (HTTP 404)" if exc.code == 404 else " · " + error(exc)))
        except Exception as exc:
            add("Base file", path + " · " + error(exc))
    for label, message, path in _packaging_evidence(preview, files, missing):
        add(label, message, "https://github.com/" + github + "/blob/" + sha + "/" + quote(path, safe="/") if path else "")

    # A single base recipe with an exact historical checkout is attributable.
    # A binary build additionally needs the checksum-verified source manifest
    # and identical pre-/post-Quilt text. Never infer ownership from a filename.
    try:
        owner = re.fullmatch(r"https://api\.launchpad\.net/devel/~([A-Za-z0-9][A-Za-z0-9+.-]*)",
                             str(getattr(recipe, "owner_link", "")))
        series = str(getattr(build, "distro_series_link", "") or "")
        manifest_body = [line for line in (archived_files.get("debian/git-build-recipe.manifest") or "").splitlines()
                         if line.strip() and not line.lstrip().startswith("#")]
        provenance = (kind == "recipe" or (reconstructed is not None and
                      (len(manifest_body) == 1 or component is not None)))
        if (not log_missing and (len(instructions) == 1 or component is not None) and branch and owner and series and provenance
                and recipe.daily_build_archive_link == details.archive
                and series in tuple(str(getattr(s, "self_link", s)) for s in recipe.distroseries)):
            metadata, _ = _package_github_get(_repo_path(github), cancelled)
            preimages = repair_preimages(kind, files, reconstructed)
            if (metadata.get("private") is False
                    and metadata.get("archived") is False and metadata.get("node_id")
                    and str(metadata.get("full_name", "")).casefold() == github.casefold()):
                target = PackagingRepair(github, branch, sha, sha, "", "", "", metadata["node_id"],
                    lp_repository=repo.self_link, recipe=recipe.self_link, recipe_owner=owner.group(1),
                    recipe_text=recipe.recipe_text, import_link=repo.code_import_link,
                    archive=details.archive, series=series, component=component)
                if kind == "binary" and len(instructions) == len(manifest_body) == 1 and preview.missing_install_files:
                    try:
                        alternatives = []
                        repair = _review_missing_install_repair(target, reconstructed, preview, rows, cancelled,
                                                               recipe=recipe, alternatives=alternatives)
                        if repair is not None:
                            rows.append(repair)
                            rows.extend(alternatives)
                    except Cancelled:
                        raise
                    except Exception as exc:
                        add("Dateiwiederherstellung", "Nicht bestätigt: " + error(exc))
                if not preview.missing_install_files and not component and len(instructions) == 1:
                    try:
                        repair = _review_existing_control_repair(target, preview,
                            dict(preimages).get("debian/control"), recipe, cancelled)
                        if repair is not None:
                            rows.append(repair)
                    except Cancelled:
                        raise
                    except Exception as exc:
                        add("Vorhandener Build-Depends-Kandidat", "Nicht bestätigt: " + error(exc))
                # A verified target can supply additional read-only GitHub
                # evidence even when no historical editable preimage survived.
                if preimages or target.repo_id:
                    rows.append(RepairSourceRow(("Exact repair source",
                        github + " · " + branch + " @ " + sha + "\n" +
                        "\n".join(path for path, _ in preimages), ""), target=target, preimages=preimages))
    except Cancelled:
        raise
    except Exception as exc:
        add("Repair source", "Not confirmed: " + error(exc))
    return page()


def _utc(value):
    if not value:
        return None
    try:
        date = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return date.astimezone(timezone.utc) if date.tzinfo is not None else None
    except (ValueError, TypeError, OverflowError):
        return None


def _build_state(head, imported, comparison, stale, pending, last_failed,
                 head_date, success, history_complete, built_sha="", built_comparison=""):
    """Exact checkout evidence takes priority; dates cannot prove equality."""
    if pending:
        return "building", "Launchpad meldet einen laufenden Auftrag."
    if not head or not imported:
        return "unknown", "GitHub- oder Launchpad-Ref fehlt."
    if head != imported:
        return ("import_available", "GitHub liegt vor dem importierten Ref.") if comparison == "ahead" else (
            "diverged", "GitHub und Launchpad sind nicht eindeutig vorwärts vergleichbar.")
    if built_sha:
        if built_sha == head:
            if last_failed:
                return "failed", "Letzter Recipe-Build fehlgeschlagen."
            if stale is True:
                return "build_available", "Launchpad meldet weitere Rezeptänderungen."
            return "package_current", "GitHub-HEAD entspricht dem Basis-Checkout des letzten erfolgreichen Recipe-Builds."
        if built_comparison == "ahead":
            return "build_available", "GitHub enthält neuere Commits als der letzte erfolgreiche Recipe-Build."
        return "diverged", "Gebauter Commit und GitHub-HEAD sind nicht eindeutig vorwärts vergleichbar."
    if success is None:
        if history_complete:
            return "build_available", "Noch kein erfolgreicher Recipe-Build für dieses Ziel."
        return "unknown", "Letzter erfolgreicher Build außerhalb der gelesenen Historie."
    # Use dispatch/start, not finish: a commit made during a build need not
    # have been included. Date comparison is heuristic (e.g. delayed imports).
    start = _utc(getattr(success, "date_started", None) or getattr(success, "date_first_dispatched", None))
    commit = _utc(head_date)
    if commit and start and commit > start:
        return "build_available", "GitHub-Commit ist neuer als der Start des letzten erfolgreichen Recipe-Builds (Zeitvergleich)."
    if stale is True:
        return "build_available", "Launchpad meldet das Rezept als veraltet."
    if last_failed:
        return "failed", "Letzter Recipe-Build fehlgeschlagen."
    return "unknown", "Gebauter Commit nicht nachgewiesen; ein passendes Datum oder ein aktueller Import beweist keinen aktuellen Paketstand."


def _source_name_from_control(github, head, cancelled):
    """Fallback for source packages named differently from their repository."""
    try:
        response, _ = _package_github_get(_repo_path(github) + "/contents/debian/control",
                                  cancelled, {"ref": head})
        if response.get("encoding") != "base64" or not 0 < response.get("size", 0) <= 65536:
            return ""
        data = b64decode(response.get("content", "")).decode("utf-8")
        match = re.search(r"^Source:\s*([a-z0-9][a-z0-9+.-]+)\s*$", data, re.MULTILINE)
        return match.group(1) if match else ""
    except Cancelled:
        raise
    except Exception:
        _check(cancelled)
        return ""


def review_recipe(account, github, repository, recipe_link, cancelled, *, allow_missing_ref=False, _observed=None):
    _check(cancelled)
    if _observed is None:
        lp = _read_package_phase("Launchpad-Verbindung", cancelled, public_session)
        repo = _read_package_phase("Launchpad-Git-Repository", cancelled, lambda: lp.load(_api_link(repository)))
        recipe = _read_package_phase("Launchpad-Rezept", cancelled, lambda: lp.load(_api_link(recipe_link)))
        person = _read_package_phase("Launchpad-Konto", cancelled, lambda: lp.people[account])
        entry = None
    else:
        # Same read operation/worker only; never use cached UI identities
        # as authority for a new review or a later write.
        lp, repo, recipe, person, entry = _observed
    if repo.self_link != repository or recipe.self_link != recipe_link:
        raise RecipeChanged("Launchpad-Repository oder Rezeptidentität stimmt nicht überein.")
    if recipe.base_git_repository_link != repository:
        raise RecipeChanged("Rezept verweist auf ein anderes Basisrepository.")
    if recipe.owner_link != person.self_link:
        raise RecipeChanged("Rezept gehört nicht zum gewählten Launchpad-Konto.")
    if not repo.code_import_link:
        raise RecipeChanged("Am Basisrepository ist kein Git-Import verknüpft.")
    if entry is None:
        entry = _read_package_phase("Launchpad-Git-Import", cancelled, lambda: lp.load(_api_link(repo.code_import_link)))
    elif entry.self_link != repo.code_import_link:
        raise RecipeChanged("Git-Importidentität stimmt nicht überein.")
    if entry.git_repository_link != repository:
        raise RecipeChanged("Git-Import verweist auf ein anderes Launchpad-Repository.")
    if github_source_name(entry.url).casefold() != github.casefold():
        raise RecipeChanged("GitHub-Quelle des Imports nicht für das ausgewählte Repository bestätigt.")
    if entry.review_status != "Reviewed":
        raise RecipeChanged("Git-Import besitzt keinen bestätigten Review-Status.")
    # Read the configured targets before comparing remote refs. A failed
    # source read must not erase the already observed Ubuntu target list.
    archive = str(recipe.daily_build_archive_link or "")
    series = _read_package_phase("Launchpad-Rezept-Zielserien", cancelled,
        lambda: tuple(sorted(set(str(getattr(s, "self_link", s)) for s in recipe.distroseries))))
    if not archive or not series:
        raise RecipeChanged("Kein Ziel-PPA konfiguriert." if not archive else "Keine Ubuntu-Zielserie konfiguriert.")
    archive_name = archive.rstrip("/").rsplit("/", 1)[-1]
    branch = recipe_branch(recipe.recipe_text, repo)
    head = imported = comparison = head_date = ""
    source_error = None
    import_ref_missing = False
    if branch:
        try:
            response, _ = _read_package_phase("GitHub-Branch", cancelled,
                lambda: _package_github_get(_repo_path(github) + "/branches/" + quote(branch, safe=""), cancelled))
            head = _sha((response.get("commit") or {}).get("sha")) if response.get("name") == branch else ""
            if head:
                head_date = str((((response.get("commit") or {}).get("commit") or {}).get("committer") or {}).get("date") or "")
            ref = _read_package_phase("Launchpad-Ref", cancelled,
                                      lambda: repo.getRefByPath(path="refs/heads/" + branch))
            if ref is not None:
                imported = _sha(ref.commit_sha1)
            else:
                import_ref_missing = True
            if head and imported and head != imported:
                response, _ = _read_package_phase("GitHub-Importvergleich", cancelled,
                    lambda: _package_github_get(_repo_path(github) + "/compare/" + imported + "..." + head,
                                        cancelled, {"per_page": 1}))
                comparison = response.get("status", "")
        except PackageReadError as exc:
            source_error = exc

    def recipe_diagnostic(target_verified=False):
        if not branch:
            return "base_ref_unverified", "Basis-Ref nicht als vergleichbarer Branch erkannt (z. B. Tag, Commit oder nicht unterstützter Rezeptaufbau)."
        if not head:
            return "github_ref_unverified", "GitHub-Branch/Commit nicht bestätigt."
        if not imported:
            return "launchpad_ref_unverified", "Launchpad-Import-Ref/Commit nicht bestätigt."
        if not target_verified:
            return "target_unverified", "PPA-/Ubuntu-Zielidentität nicht vollständig bestätigt."
        return "base_target_confirmed", ""

    def partial_target(series_link, exc, target_verified=False):
        # A partial read is not a negative result and never grants a write action.
        state = "import_current" if head and head == imported else "unknown"
        check, note = recipe_diagnostic(target_verified)
        return RefreshTarget(github, repository, recipe_link, recipe.name,
                             recipe.recipe_text, entry.self_link, branch, head, imported,
                             archive, series_link, state, head_date,
                             evidence="Paketprüfung unvollständig: " + package_read_error(exc) + (" " + note if note else ""),
                             import_comparison=comparison, recipe_check=check)

    if source_error is not None:
        _check(cancelled)
        return tuple(partial_target(link, source_error) for link in series)

    try:
        archive_object = _read_package_phase("Launchpad-Ziel-PPA", cancelled,
                                             lambda: person.getPPAByName(name=archive_name))
        if archive_object.self_link != archive:
            raise RecipeChanged("Konfiguriertes Ziel-PPA stimmt nicht mit dem PPA des gewählten Kontos überein.")
        pending = _read_package_phase("Launchpad-laufende Builds", cancelled,
                                       lambda: tuple(recipe.pending_builds[:51]))
        if len(pending) > 50:
            raise ValueError("Pending build list exceeds bounded review")
        latest = _read_package_phase("Launchpad-Buildhistorie", cancelled,
                                      lambda: tuple(recipe.completed_builds[:51]))
    except PackageReadError as exc:
        _check(cancelled)
        return tuple(partial_target(link, exc) for link in series)
    history_complete = len(latest) <= 50
    latest = latest[:50]
    result = []
    source_name = github.rsplit("/", 1)[-1].lower()
    control_checked = False
    alternate_source = ""
    for series_link in series:
        _check(cancelled)
        series_name = series_link.rstrip("/").rsplit("/", 1)[-1]
        try:
            series_object = _read_package_phase("Launchpad-Ubuntu-Serie", cancelled,
                lambda: lp.distributions["ubuntu"].getSeries(name_or_version=series_name))
        except PackageReadError as exc:
            result.append(partial_target(series_link, exc))
            continue
        if series_object.self_link != series_link:
            raise RecipeChanged("Konfigurierte Ubuntu-Zielserie stimmt nicht mit der gelesenen Serie überein.")
        active_build = next((b for b in pending if b.archive_link == archive
                             and b.distro_series_link == series_link and b.pocket == "Release"), None)
        active = active_build is not None
        last = next((b for b in latest if b.archive_link == archive
                     and b.distro_series_link == series_link and b.pocket == "Release"), None)
        failed = bool(last and last.buildstate in ("Failed to build", "Failed to upload", "Chroot problem", "Dependency wait"))
        success = next((b for b in latest if b.archive_link == archive
                        and b.distro_series_link == series_link and b.pocket == "Release"
                        and b.buildstate == "Successfully built"), None)
        built_sha = built_comparison = log_note = ""
        # Show the PPA version even when an import or build is pending.
        # Avoid downloading source archives when they cannot prove currency.
        verify = bool(not active and head and head == imported)
        def publication(name):
            report_package_progress(series_name + " · Quellpaket " + name + " im PPA lesen")
            args = (archive_object, series_object, name, _repo_aliases(repo), head, cancelled)
            return published_source_evidence(*args) if verify else published_source_evidence(*args, verify_commit=False)

        published = publication(source_name)
        if head and not (published.sha if verify else published.version):
            if not control_checked:
                control_checked = True
                alternate_source = _source_name_from_control(github, head, cancelled)
            if alternate_source and alternate_source != source_name:
                alternate = publication(alternate_source)
                if alternate.sha or (alternate.version and not published.version):
                    published = alternate
        if verify:
            if published.sha:
                built_sha = published.sha
            elif success is not None:
                report_package_progress(series_name + " · Commit im letzten erfolgreichen Build-Log prüfen")
                built_sha, log_note = _last_built_sha(github, repo, branch, success, cancelled)
            if built_sha and built_sha != head:
                try:
                    response, _ = _read_package_phase("GitHub-Buildvergleich", cancelled,
                        lambda: _package_github_get(_repo_path(github) + "/compare/" + built_sha + "..." + head,
                                            cancelled, {"per_page": 1}))
                    built_comparison = response.get("status", "")
                except PackageReadError as exc:
                    result.append(replace(partial_target(series_link, exc, target_verified=True), built_sha=built_sha,
                                          published_version=published.version, published_sha=published.sha))
                    continue
        state, evidence = _build_state(head, imported, comparison, recipe.is_stale, active,
                                      failed, head_date, success, history_complete, built_sha, built_comparison)
        if allow_missing_ref and import_ref_missing and head and not active:
            state, evidence = "import_available", "Bestätigter neuer Rezeptzweig fehlt im Launchpad-Import."
        if published.sha == head and head and head == imported and not active:
            state = {"built": "package_current", "building": "building", "failed": "failed"}.get(published.state, "unknown")
            evidence = published.note
        elif state == "package_current":
            state = "unknown"
            evidence = "Recipe-Build-Commit aktuell, aber Paketbau im Ziel-PPA nicht bestätigt."
        elif published.sha:
            evidence = "Vergleich mit veröffentlichtem Quellpaket: " + evidence
        if published.note and published.note not in evidence:
            evidence += " " + published.note
        if published.binary_publication_note:
            evidence += " " + published.binary_publication_note
        if log_note:
            evidence += " " + log_note
        recipe_check, recipe_note = recipe_diagnostic(target_verified=True)
        # Keep the actual failed attempt, not last_build_link (successful provenance).
        recipe_failure = failed_build_reference(last, "recipe") if failed else None
        failures = ((recipe_failure,) if recipe_failure else ()) + published.failed_builds
        if recipe_note:
            evidence += " " + recipe_note
        attempt = active_build if active_build is not None else last
        result.append(RefreshTarget(github, repository, recipe_link, recipe.name,
                                    recipe.recipe_text, entry.self_link, branch, head, imported,
                                    archive, series_link, state, head_date,
                                    str(getattr(success, "date_started", None) or getattr(success, "date_first_dispatched", None) or ""),
                                    str(getattr(success, "self_link", "") or ""), evidence, built_sha, published.version, published.sha, comparison,
                                    build_history=("building" if active else "failed" if failed else
                                                   "never" if history_complete and last is None and not published.version else
                                                   "no_success" if history_complete and success is None else
                                                   "successful" if success is not None else "incomplete"),
                                    recipe_check=recipe_check, failed_builds=failures,
                                    observed_recipe_build=str(getattr(attempt, "self_link", "") or ""),
                                    observed_recipe_state=str(getattr(attempt, "buildstate", "") or ""),
                                    binary_build_state=published.state if published.sha == head and head else "",
                                    source_publication_link=published.source_link,
                                    source_publication_name=published.source_name,
                                    binary_publication_state=published.binary_publication_state,
                                    binary_publication_note=published.binary_publication_note,
                                    binary_builds=published.binary_builds if published.sha == head and head else ()))
    _check(cancelled)
    return tuple(result)


@dataclass(frozen=True)
class RepositoryComparison:
    github: str
    page: DetailPage
    state: str
    checked_at: str = ""
    recipe_hint: DetailRow | None = None
    discovery_complete: bool = False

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
    elif states == {"package_current"}:
        state = "package_current"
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
    "package_current": ("Source build current", "Aktuell"),
    "import_current": ("Import current; package unverified", "Import aktuell · Paket nicht bestätigt"),
    "unknown": ("Package status unknown", "Paketstand unbekannt"),
    "choose": ("Select recipe / target", "Rezept / Ziel auswählen"),
    "unmapped": ("No confirmed mapping", "Keine bestätigte Zuordnung"),
}


# Presentation categories are deliberately weaker than a publication claim.
# Both clients use the same classification for their loaded-page filters.
def package_list_category(state, can_setup=False):
    if not state:
        return ""
    if can_setup or state == "unmapped":
        return "setup"
    if state in ("available", "package_current", "building", "failed"):
        return state
    return "unknown"


def package_list_matches(name, state, category, query="", can_setup=False):
    return (not query.strip() or query.strip().casefold() in name.casefold()) and (
        category == "all" or package_list_category(state, can_setup) == category)


def package_observed_builds(target):
    """Exact observed attempt, source rejection and failed binary references."""
    refs = {}
    if target.observed_recipe_build:
        refs[("recipe", target.observed_recipe_build)] = dict(kind="recipe", link=target.observed_recipe_build,
            state=target.observed_recipe_state, architecture="")
    if (target.recipe_check != "stale" and target.github_sha
            and target.published_sha == target.github_sha and target.source_publication_link):
        for arch, state, link in target.binary_builds:
            if arch and state and link:
                refs[("binary", link)] = dict(kind="binary", link=link, state=state, architecture=arch)
    for build in target.failed_builds:
        if build.link and (build.kind == "binary" or
                           (build.kind == "recipe" and build.state == "Failed to upload"
                            and target.recipe_check != "stale")):
            refs[(build.kind, build.link)] = dict(kind=build.kind, link=build.link,
                state=build.state, architecture=build.architecture)
    return list(refs.values())


def package_problem_builds(review):
    """Exact nonstale failed attempts, without guessing which target to repair."""
    refs = {}
    if review is None:
        return ()
    for row in review.page.rows:
        if not isinstance(row, RefreshRow) or not row.reviewed or row.reviewed.recipe_check == "stale":
            continue
        for build in package_observed_builds(row.reviewed):
            if build["state"] in FAILED_BUILD_STATES and build["state"] != "Cancelled build":
                refs[(build["kind"], build["link"])] = build
    return tuple(refs.values())


def package_single_problem(review):
    builds = package_problem_builds(review)
    return builds[0] if len(builds) == 1 else {}


def observed_upload_rejection(target):
    """Last observed source rejection, independent of the update classification.

    This is not a claim that the rejected attempt built today's GitHub HEAD.
    """
    return bool(target and target.recipe_check != "stale" and (
        (target.observed_recipe_build and target.observed_recipe_state == "Failed to upload")
        or any(build.kind == "recipe" and build.link and build.state == "Failed to upload"
               for build in target.failed_builds)))


def package_review_has_upload_rejection(review):
    return bool(review and any(observed_upload_rejection(row.reviewed)
                for row in review.page.rows if isinstance(row, RefreshRow)))


def package_next_step(target, german=True):
    """Explain the observed situation and next action without inventing a build cause."""
    def text(de, en):
        return de if german else en

    t = target
    if t.recipe_check == "stale":
        return text("Der letzte Stand ist veraltet. Paket erneut prüfen, bevor du etwas änderst.",
                    "The last observation is stale. Check the package again before making changes.")
    if observed_upload_rejection(t) or t.state == "failed":
        return text("Der letzte Bau oder Upload ist fehlgeschlagen. Problem ansehen: Die App prüft das Fehlerprotokoll und zeigt mögliche Korrekturen. Erst danach erneut bauen.",
                    "The last build or upload failed. View the problem: the app checks the log and shows possible fixes. Rebuild afterwards.")
    if t.state == "import_available":
        return text("Neuer Quellcode ist verfügbar. Aktualisieren übernimmt ihn in Launchpad; danach kann das Paket neu gebaut werden.",
                    "New source code is available. Update imports it into Launchpad; the package can then be rebuilt.")
    if t.state == "build_available":
        if t.evidence.startswith(("Launchpad meldet weitere Rezeptänderungen.", "Launchpad meldet das Rezept als veraltet.")):
            reason = text("Launchpad meldet Änderungen am Baurezept.", "Launchpad reports changes to the build recipe.")
        elif t.evidence.startswith("Noch kein erfolgreicher Recipe-Build"):
            reason = text("Für dieses Ubuntu-Ziel gibt es noch keinen bestätigten erfolgreichen Paketbau.",
                          "No successful package build is confirmed for this Ubuntu target yet.")
        elif t.evidence.startswith("GitHub enthält neuere Commits"):
            reason = text("Seit dem letzten erfolgreichen Paketbau gibt es neuen Quellcode.",
                          "There is new source code since the last successful package build.")
        else:
            reason = text("Ein neuer Paketbau ist erforderlich.", "A new package build is needed.")
        result = reason + " " + text("Aktualisieren startet einen neuen Paketbau für das gewählte Ubuntu-Ziel. Bei Erfolg veröffentlicht Launchpad die Pakete.",
                                      "Update requests a new build for the selected Ubuntu target. If successful, Launchpad publishes the packages.")
        if "ModuleNotFoundError" in t.evidence:
            result += " " + text("Die App konnte das vorhandene Paket nicht vollständig prüfen. Das ist kein nachgewiesener Baufehler.",
                                  "The app could not fully inspect the existing package. This is not a confirmed build failure.")
        return result
    if t.state == "building":
        return text("Launchpad baut das Paket bereits oder wartet auf einen freien Builder. Kein weiterer Bau nötig; Buildstatus ansehen.",
                    "Launchpad is building the package or waiting for a builder. No additional build is needed; view build status.")
    if t.state == "import_waiting":
        return text("Die Übernahme des Quellcodes wurde angefordert. Erneut prüfen, sobald Launchpad den Import bestätigt.",
                    "Source import has been requested. Check again once Launchpad confirms the import.")
    if t.github_sha and t.published_sha == t.github_sha and t.binary_publication_state == "waiting":
        return text("Das Paket wurde gebaut; die Veröffentlichung ist noch nicht abgeschlossen. Später erneut prüfen.",
                    "The package was built; publication is not yet complete. Check again later.")
    if t.state == "package_current" and t.github_sha and t.published_sha == t.github_sha and t.binary_publication_state == "observed":
        return text("Aktuelle Pakete sind im PPA nachgewiesen. Du musst nichts tun.",
                    "Current packages are verified in the PPA. No action needed.")
    if "ModuleNotFoundError" in t.evidence:
        return text("Die App konnte das vorhandene Paket wegen eines internen Fehlers nicht vollständig prüfen. Kein Baufehler nachgewiesen. App aktualisieren und erneut prüfen.",
                    "The app could not fully inspect the existing package due to an internal error. No build failure is confirmed. Update the app and check again.")
    if t.state == "diverged":
        return text("Quellstände weichen ab. Erst die Zuordnung prüfen; ein neuer Paketbau ist nicht eindeutig begründet.",
                    "Source revisions differ. Check the mapping first; a rebuild is not clearly justified.")
    return text("Der aktuelle Paketstand ist noch nicht bestätigt. Paket erneut prüfen oder die vorhandenen Builds ansehen.",
                "The current package status is not confirmed. Check again or view existing builds.")


def package_source_states(review):
    """Separate confirmed import equality from PPA publication/build evidence."""
    if review is None:
        return []
    result = []
    for row in review.page.rows:
        if not isinstance(row, RefreshRow) or row.reviewed is None:
            continue
        target = row.reviewed
        relation = "unknown"
        if target.github_sha and target.imported_sha:
            relation = ("equal" if target.github_sha == target.imported_sha else
                        "ahead" if target.import_comparison == "ahead" else "different")
        result.append(dict(relation=relation, branch=target.branch,
                           state="available" if target.state in ACTIONABLE else target.state,
                           archive=target.archive.rstrip("/").rsplit("/", 1)[-1], recipe=target.name,
                           github=target.github_sha[:12], imported=target.imported_sha[:12],
                           built=target.built_sha[:12], series=target.series.rstrip("/").rsplit("/", 1)[-1],
                           version=target.publication_version_label,
                           note=target.evidence if target.state != "package_current" else "",
                           nextStepDe=package_next_step(target), nextStepEn=package_next_step(target, False),
                           buildState=target.observed_recipe_state,
                           uploadRejected=observed_upload_rejection(target),
                           binaryState=target.binary_build_state,
                           publicationState=target.binary_publication_state,
                           sourcePublished=bool(target.published_version),
                           sourceCurrent=bool(target.github_sha and target.published_sha == target.github_sha),
                           archiveLink=target.archive, seriesLink=target.series,
                           stale=target.recipe_check == "stale",
                           architectureObserved=bool(target.recipe_check != "stale" and target.github_sha
                               and target.published_sha == target.github_sha and target.source_publication_link
                               and target.binary_builds),
                           architectureBuilds=[dict(architecture=arch, state=state, link=link)
                               for arch, state, link in target.binary_builds
                               if arch and state and link and target.recipe_check != "stale" and target.github_sha
                               and target.published_sha == target.github_sha and target.source_publication_link],
                           builds=package_observed_builds(target)))
    return result


def package_target_summary(review):
    """Only show observed recipe targets and proven publication versions."""
    if review is None:
        return ""
    return " | ".join(dict.fromkeys(
        " · ".join(part for part in (t.archive.rstrip("/").rsplit("/", 1)[-1], t.series.rstrip("/").rsplit("/", 1)[-1], t.publication_version_label, LABELS.get(t.state, t.state)) if part)
        for row in review.page.rows if isinstance(row, RefreshRow) and row.reviewed
        for t in (row.reviewed,)))


def package_history_targets(row, review):
    """Use exact observed recipe identities; never infer a failed build link."""
    if row.recipe_link:
        return ((row.recipe_link, row.cells[0] if row.cells else row.recipe_link),)
    targets = {}
    if review is not None:
        for item in review.page.rows:
            if isinstance(item, RefreshRow) and item.reviewed and item.reviewed.recipe:
                targets[item.reviewed.recipe] = item.reviewed.name
    return tuple(targets.items())


def package_stage_summary(target, german=True):
    """Four independent stages; an earlier success never proves publication."""
    def text(de, en):
        return de if german else en

    unknown = text("Nicht bestätigt", "Not verified")
    head = target.github_sha
    source_current = bool(head and target.published_sha == head)
    if head and target.imported_sha == head:
        imported = text("Aktueller Quellcode übernommen", "Current source imported")
    elif target.state == "import_waiting":
        imported = text("Angefordert, Bestätigung ausstehend", "Requested, awaiting confirmation")
    elif head and target.imported_sha:
        imported = text("Anderer Quellstand", "Different source revision")
    else:
        imported = unknown
    attempt = target.observed_recipe_state if target.observed_recipe_build else ""
    if attempt == "Successfully built":
        source = text("Erfolgreich gebaut", "Built successfully")
    elif attempt == "Failed to upload":
        source = text("Upload abgelehnt", "Upload rejected")
    elif attempt == "Cancelled build":
        source = text("Abgebrochen", "Cancelled")
    elif attempt in FAILED_BUILD_STATES:
        source = text("Fehlgeschlagen", "Failed")
    elif attempt in ACTIVE_BUILD_STATES:
        source = text("Läuft oder wartet", "Running or queued")
    else:
        source = unknown
    if attempt != "Failed to upload" and observed_upload_rejection(target):
        source += " · " + text("letzter Upload abgelehnt", "last upload rejected")
    binary = {
        "built": text("Erfolgreich gebaut", "Built successfully"),
        "building": text("Laufen oder warten", "Running or queued"),
        "failed": text("Fehlgeschlagen", "Failed"),
    }.get(target.binary_build_state, unknown) if source_current else unknown
    publication = unknown
    if source_current:
        publication = {
            "observed": text("Binärpakete im PPA nachgewiesen", "Binary packages verified in PPA"),
            "waiting": text("Veröffentlichung ausstehend", "Publication pending"),
        }.get(target.binary_publication_state, unknown)
    elif target.published_version:
        publication = text("Quellversion vorhanden, aktueller Stand offen",
                           "Source version present, current revision unverified")
    lines = (
        (text("Git-Import", "Git import"), imported),
        (text("Letzter Quellpaketbau", "Last source package build"), source),
        (text("Binärpaketbau (aktueller Quellstand)", "Binary build (current source)"), binary),
        (text("Veröffentlichung", "Publication"), publication),
    )
    summary = "\n".join(label + ": " + value for label, value in lines)
    if target.recipe_check == "stale":
        summary = text("Letzter bekannter Stand – erneut prüfen", "Last known state – check again") + "\n" + summary
    return summary


def package_status_card(row):
    """Compact read-only projection of an exact reviewed status row."""
    if not isinstance(row, RefreshRow) or row.reviewed is None:
        return {}
    t = row.reviewed
    confirmed = bool(t.github_sha and t.published_sha == t.github_sha
                     and t.binary_publication_state == "observed" and t.recipe_check != "stale")
    state = t.state if t.recipe_check != "stale" else "unknown"
    if state == "package_current" and not confirmed:
        state = "publishing" if t.binary_publication_state == "waiting" else "publication_unknown"
    return {"archive": t.archive.rstrip("/").rsplit("/", 1)[-1],
            "series": t.series.rstrip("/").rsplit("/", 1)[-1],
            "state": state, "version": t.published_version,
            "versionConfirmed": bool(t.published_sha),
            "publicationConfirmed": confirmed,
            "nextStepDe": package_next_step(t), "nextStepEn": package_next_step(t, False),
            "stagesDe": package_stage_summary(t, True),
            "stagesEn": package_stage_summary(t, False)}


def package_chain_summary(target):
    """Independent observed stages; no timestamp or local receipt proves publication."""
    t = target
    stale = t.recipe_check == "stale"
    head = t.github_sha
    rows = [
        ("GitHub-Commit", head or "Nicht bestätigt"),
        ("Git-Import", ("Commit stimmt überein" if head and t.imported_sha == head else
                         "Import angefordert / unbestätigt" if t.state == "import_waiting" else
                         "Importstand abweichend" if t.imported_sha and head else "Nicht bestätigt")
                         + (" · " + t.imported_sha if t.imported_sha else "")),
        ("Recipe-Build (zuletzt beobachtet)", t.observed_recipe_state or "Nicht bestätigt"),
        ("Gebauter Basiscommit", t.built_sha or "Nicht bestätigt"),
        ("Quellpublikation", (t.published_version + " · " +
                              ("Basiscommit bestätigt" if head and t.published_sha == head else
                               "Zuordnung zum aktuellen Commit offen")) if t.published_version else "Nicht bestätigt"),
        ("Binär-Builds zum aktuellen Quellcommit", {
            "built": "Erfolgreich gebaut", "building": "Laufen / warten", "failed": "Fehlgeschlagen"
        }.get(t.binary_build_state, "Nicht bestätigt")),
        ("Binärpublikation", t.binary_publication_note or "Einzelne Publikationszustände separat prüfen"),
    ]
    if t.build_receipt:
        outcome, link, state, checked = t.build_receipt
        label = {"accepted": "Auftrag angenommen", "unconfirmed": "Auftrag unbestätigt",
                 "rejected": "Auftrag nicht ausgeführt"}.get(outcome, "Unbekannt")
        rows.insert(2, ("Lokaler Build-Auftragsbeleg", label + " · " + checked +
                        (" · " + state if state else "") + (" · " + link if link else "")))
        rows.insert(3, ("Angeforderter Recipe-Build · aktueller API-Stand",
                        t.requested_build_state or t.requested_build_note or "Nicht bestätigt"))
    if stale:
        rows = [(label, "Veraltet · " + value) for label, value in rows]
    return tuple(rows)


def _read_build_receipt(cache, account, target):
    reader = getattr(cache, "load_refresh_build", None)
    if reader is None or not target.github_sha:
        return (), ""
    try:
        value = reader(account, target)
        return (tuple(value[k] for k in ("outcome", "link", "state", "checked_at")) if value else ()), ""
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError) as exc:
        return (), "Lokaler Buildbeleg nicht lesbar: " + type(exc).__name__


def observe_requested_build(target, cancelled):
    """Correlate only an exact returned build identity, never an older attempt."""
    receipt = target.build_receipt
    if not receipt or receipt[0] != "accepted" or not receipt[1]:
        return target
    link = receipt[1]
    if target.observed_recipe_build == link and target.observed_recipe_state:
        return replace(target, requested_build_state=target.observed_recipe_state)
    # A fully observed current package does not need another remote query.
    if target.state == "package_current" and target.binary_publication_state == "observed":
        return replace(target, requested_build_note="Paketstand bestätigt; einzelner Auftrag nicht erneut gelesen.")
    try:
        _check(cancelled)
        report_package_progress("Angeforderten Recipe-Build lesen")
        details = read_build(_api_link(link), "recipe", cancelled)
        if (details.link != link or details.kind != "recipe" or details.archive != target.archive
                or details.series != target.series.rstrip("/").rsplit("/", 1)[-1]):
            return replace(target, requested_build_note="Auftragsidentität oder Ziel stimmt nicht überein.")
        return replace(target, requested_build_state=details.state)
    except Cancelled:
        raise
    except Exception as exc:
        _check(cancelled)
        return replace(target, requested_build_note="Auftragsstand nicht bestätigt: " + package_read_error(exc))


def _save_build_receipt(cache, account, target, outcome, link="", state=""):
    writer = getattr(cache, "save_refresh_build", None)
    if writer is None:
        return ""
    try:
        writer(account, target, outcome, link, state)
        return ""
    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        return "Lokaler Buildbeleg nicht gespeichert: " + type(exc).__name__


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


# Existing GitHub list DTO exposes a clone URL only for public repositories.
def package_selection(row, source=""):
    return ((source, row.github_name, row.cells[-1]) if row.github_clone_url and
            len(row.cells) == 7 and row.cells[4] == "Öffentlich" else (source, row.github_name))


def package_status_stale(state, checked):
    observed = _utc(checked)
    return (not observed or not 0 <= (datetime.now(timezone.utc) - observed).total_seconds() < 900
            or state in ("unknown", "building", "import_waiting", "failed"))


def with_cached_package_statuses(cache, account, page):
    if cache is None or not account:
        return page
    public = {row.github_name: row.cells[-1] for row in page.rows
              if len(package_selection(row)) == 3}
    try:
        stored = cache.load_package_statuses(account, public, include_upload_rejections=True)
        statuses = []
        rejected = []
        for github, pushed in public.items():
            value = stored.get(github.casefold())
            if not value:
                continue
            state, checked, previous_push, upload_rejected = value
            if state not in COMPARISON_LABELS:
                continue
            stale = not pushed or previous_push != pushed or package_status_stale(state, checked)
            statuses.append((github, state, checked, bool(stale)))
            if upload_rejected:
                rejected.append(github)
        return replace(page, package_statuses=tuple(statuses), package_upload_rejections=tuple(rejected))
    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        return replace(page, summary=page.summary + "\nPaketstatus-Cache nicht lesbar: " + type(exc).__name__)


def recipe_review_observations(review):
    """Reuse only fully reviewed recipe targets, grouped by exact identity."""
    grouped = {}
    if not review.checked_at:
        return ()
    for row in review.page.rows:
        if isinstance(row, RefreshRow) and row.reviewed and row.reviewed.recipe:
            grouped.setdefault(row.reviewed.recipe, []).append(row)
    observations = []
    for key, rows in grouped.items():
        state = comparison_from_page(key, replace(review.page, rows=tuple(rows))).state
        observations.append((key, state, review.checked_at, False))
    return tuple(observations)


def review_upload_rejection(review, recipe=None):
    """True: observed rejection; False: complete contrary evidence; None: unresolved.

    A running attempt or a missing/partial history must not erase a last
    known rejection. The aggregate update classification is not evidence.
    """
    targets = [row.reviewed for row in review.page.rows
               if isinstance(row, RefreshRow) and row.reviewed
               and (recipe is None or row.reviewed.recipe == recipe)]
    if any(observed_upload_rejection(target) for target in targets):
        return True
    if targets and all(target.recipe_check != "stale" and target.observed_recipe_build
                       and target.observed_recipe_state in ("Successfully built", "Failed to build",
                                                            "Chroot problem", "Dependency wait")
                       for target in targets):
        return False
    return None


def recipe_review_upload_rejections(review):
    """Only exact observed recipe identities; no inferred repository/recipe match."""
    return frozenset(row.reviewed.recipe for row in review.page.rows
                     if isinstance(row, RefreshRow) and observed_upload_rejection(row.reviewed)
                     and row.reviewed.recipe)


def recipe_review_upload_cleared(review):
    return frozenset(key for key, _, _, _ in recipe_review_observations(review)
                     if review_upload_rejection(review, key) is False)


def merge_package_observations(page, observations, rejected, cleared=()):
    """Merge independent last-known rejection evidence alongside status observations."""
    keys = {item[0] for item in observations}
    flags = (set(page.package_upload_rejections) - (set(cleared) & keys)) | (set(rejected) & keys)
    return replace(page, package_statuses=tuple(s for s in page.package_statuses if s[0] not in keys)
                   + tuple(observations), package_upload_rejections=tuple(sorted(flags)))


def compare_repository(account, selection, cancelled, cache=None):
    page = refresh_page(account, selection[:2], cancelled, cache=cache)
    _check(cancelled)
    result = replace(comparison_from_page(selection[1], page),
                     checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if cache is not None and len(selection) == 3:
        try:
            rejection = review_upload_rejection(result)
            if result.state != "unknown" or rejection is not None:
                cache.save_package_status(account, result.github, result.state,
                                          result.checked_at, selection[2], upload_rejected=rejection)
            for key, state, checked, _ in recipe_review_observations(result):
                rejection = review_upload_rejection(result, key)
                if state != "unknown" or rejection is not None:
                    cache.save_package_status(account, team_cache_key(key), state, checked, "",
                                              upload_rejected=rejection)
        except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
            result = replace(result, page=replace(page, summary=page.summary +
                             "\nPaketstatus-Cache nicht gespeichert: " + type(exc).__name__))
    return result


def iter_repository_comparisons(selections, cancelled, reader):
    """Stream one read-only result at a time for an explicitly selected page."""
    selections = tuple(dict.fromkeys(selections))
    if len(selections) > PAGE_SIZE:
        raise ValueError("Repository comparison exceeds one page")
    session_state = {}
    inventory_state = {}
    for index, selection in enumerate(selections, 1):
        _check(cancelled)
        github = selection[1]
        started = monotonic()
        try:
            with public_read_scope(session_state, cancelled), recipe_inventory_scope(inventory_state):
                result = reader(selection)
            if result.github != github:
                raise ValueError("Unexpected repository comparison identity")
        except Cancelled:
            raise
        except Exception as exc:
            _check(cancelled)
            error = package_read_error(exc)
            page = DetailPage(github + " · Paketstatus", HEADERS, (), 0, False,
                              "Paketvergleich fehlgeschlagen: " + error)
            result = RepositoryComparison(github, page, "unknown")
        _check(cancelled)
        logging.getLogger(__name__).debug("Package comparison %d/%d: %.0f ms; %s",
                                         index, len(selections), (monotonic() - started) * 1000, result.state)
        yield result


def refresh_page(account, selection, cancelled, recipe_link="", cache=None, *, allow_missing_ref=False, _observed=None):
    repository, github = selection
    if not account or not github:
        raise ValueError("Launchpad workspace and GitHub repository required")
    if recipe_link:
        selections = ((repository, recipe_link),)
    elif not repository:
        # Start with real owned recipe references rather than guessed Git
        # paths. A complete, positive mapping needs no standard-path probe.
        owned, complete, note = _read_package_phase("Launchpad-Rezeptbestand", cancelled,
            lambda: account_recipe_matches(account, github, cancelled))
        links = {r.repository_link for r in owned}
        mapped = next(iter(links)) if len(links) == 1 else ""
        if not complete or len(owned) > 3 or len(links) > 1:
            if not complete and "Teilprüfung:" not in note:
                note += " Teilprüfung: Rezeptbestand nicht vollständig geprüft."
            if not complete and not note.startswith("Kontorezepte"):
                note = "Kontorezepte: " + note
            return DetailPage(github + " · Paketstatus", HEADERS, tuple(owned), 0, False,
                              note, repository_link=mapped)
        if owned:
            repository = mapped
            selections = tuple(dict.fromkeys((r.repository_link, r.recipe_link) for r in owned))
        else:
            page = _read_package_phase("Launchpad-Rezeptzuordnung", cancelled,
                                       lambda: repository_recipes(selection, 0, cancelled, account))
            owned = [r for r in page.rows if r.recipe_link and len(r.cells) >= 3
                     and r.cells[1].rstrip("/").rsplit("/", 1)[-1].casefold() == ("~" + account).casefold()
                     and r.cells[2] == "Basisrepository"]
            if not page.repository_link or not owned or len(owned) > 3 or page.has_next:
                return replace(page, rows=tuple(replace(r, repository_link=page.repository_link) for r in owned),
                               has_next=False, summary=note + "\n" + page.summary)
            repository = page.repository_link
            selections = tuple(dict.fromkeys((repository, r.recipe_link) for r in owned))
    else:
        page = _read_package_phase("Launchpad-Rezeptzuordnung", cancelled,
                                   lambda: repository_recipes(selection, 0, cancelled, account))
        owned = [r for r in page.rows if r.recipe_link and len(r.cells) >= 3
                 and r.cells[1].rstrip("/").rsplit("/", 1)[-1].casefold() == ("~" + account).casefold()
                 and r.cells[2] == "Basisrepository"]
        if not page.repository_link or not owned or len(owned) > 3 or page.has_next:
            return replace(page, rows=tuple(replace(r, repository_link=page.repository_link) for r in owned),
                           has_next=False, summary=page.summary + "\nBitte ein eigenes Basisrezept auswählen.")
        repository = page.repository_link
        selections = tuple(dict.fromkeys((repository, r.recipe_link) for r in owned))
    # A small number of recipes sharing the verified import is compared
    # directly, with each target retaining its own identity.
    if _observed is not None and not recipe_link:
        raise ValueError("Observed resources require one explicit recipe")
    options = {"allow_missing_ref": True} if allow_missing_ref else {}
    if _observed is not None:
        options["_observed"] = _observed
    targets = tuple(t for base, key in selections
                    for t in review_recipe(account, github, base, key, cancelled, **options))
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
        build_receipt, warning = _read_build_receipt(cache, account, t)
        if warning and warning not in notes:
            notes.append(warning)
        if build_receipt:
            t = observe_requested_build(replace(t, build_receipt=build_receipt), cancelled)
        if t.evidence:
            notes.append(t.target + ": " + t.evidence + "\nGitHub: " + (t.github_sha[:12] or "—") + " · Launchpad: " + (t.imported_sha[:12] or "—") + " · Build: " + (t.built_sha[:12] or "—") + (" · " + t.last_build_link if t.last_build_link else ""))
        observed.append(t)
    rows = tuple(RefreshRow((t.name, t.archive, t.series, t.branch,
                             t.github_sha, t.imported_sha, t.built_sha or "Nicht nachgewiesen", t.publication_version_label, t.head_date, t.last_build_date, LABELS[t.state]),
                            recipe_link=t.recipe, repository_link=t.repository,
                            github_name=t.github, reviewed=t) for t in observed)
    return DetailPage(github + " · Paketstatus",
                      ("Rezept", "Ziel-PPA", "Ubuntu-Serie", "Branch", "GitHub-HEAD", "Launchpad-Ref", "Gebauter Commit", "PPA-Quellversion", "GitHub-Commitdatum", "Letzter erfolgreicher Build (Start)", "Status"),
                      rows, 0, False,
                      "Vergleich des GitHub-Quellstands mit dem letzten erfolgreichen Recipe-Build je Ziel. "
                      "Aktuell nur mit übereinstimmendem Commit im PPA-Quellpaket und bestätigten Binär-Builds. Datum allein beweist keinen aktuellen Stand." +
                      ("" if targets else " Kein konfiguriertes Daily-Ziel-PPA oder keine Ubuntu-Serie.") +
                      ("\n" + "\n".join(notes) if notes else ""),
                      repository_link=repository)


def team_recipe_status(owner, recipe_link, cancelled, cache=None, expected_archive=""):
    """Start from an existing team-owned recipe, not a GitHub organization."""
    _check(cancelled)
    lp = _read_package_phase("Launchpad-Verbindung", cancelled, public_session)
    recipe = _read_package_phase("Launchpad-Rezept", cancelled, lambda: lp.load(_api_link(recipe_link)))
    person = _read_package_phase("Launchpad-Konto", cancelled, lambda: lp.people[owner])
    if recipe.self_link != recipe_link or recipe.owner_link != person.self_link:
        raise RecipeChanged("Recipe identity or owner does not match selected team")
    if expected_archive and str(recipe.daily_build_archive_link or "") != expected_archive:
        return DetailPage(recipe.name + " · Paketstatus", (), (), 0, False,
                          "Ziel-PPA hat sich geändert. Projektliste neu laden und Zuordnung prüfen.")
    repository = str(recipe.base_git_repository_link or "")
    github = ""
    if repository:
        repo = _read_package_phase("Launchpad-Git-Repository", cancelled,
                                   lambda: lp.load(_api_link(repository)))
        if repo.code_import_link:
            entry = _read_package_phase("Launchpad-Git-Import", cancelled,
                                        lambda: lp.load(_api_link(repo.code_import_link)))
            github = github_source_name(entry.url)
    if not github:
        return DetailPage(recipe.name + " · Paketstatus", (), (), 0, False,
                          "Kein unterstützter GitHub-Import für dieses Rezept nachgewiesen. Rezept und Builds bleiben verfügbar.")
    page = refresh_page(owner, (repository, github), cancelled, recipe_link, cache=cache,
                        _observed=(lp, repo, recipe, person, entry))
    if expected_archive and any(isinstance(row, RefreshRow) and row.reviewed and row.reviewed.archive != expected_archive for row in page.rows):
        return replace(page, rows=(), summary="Ziel-PPA hat sich während der Prüfung geändert. Projektliste neu laden.")
    return page


def team_cache_key(recipe_link):
    # Disjoint from owner/repository keys in the existing public status cache.
    return "recipe:" + recipe_link


def with_cached_team_statuses(cache, owner, page):
    if cache is None:
        return page
    keys = {team_cache_key(row.recipe_link): row.recipe_link for row in page.rows if row.recipe_link}
    try:
        stored = cache.load_package_statuses(owner, keys, include_upload_rejections=True)
        statuses = []
        rejected = []
        for key, link in keys.items():
            value = stored.get(key.casefold())
            if value and value[0] in COMPARISON_LABELS:
                state, checked, _, upload_rejected = value
                statuses.append((link, state, checked, bool(package_status_stale(state, checked))))
                if upload_rejected:
                    rejected.append(link)
        return replace(page, package_statuses=tuple(statuses), package_upload_rejections=tuple(rejected))
    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        return replace(page, summary=page.summary + "\nPaketstatus-Cache nicht lesbar: " + type(exc).__name__)


def compare_team_recipe(owner, recipe_link, cancelled, cache=None, expected_archive="", *, known_selection=None):
    """Use recipe identity; a known base still receives full review_recipe validation."""
    if known_selection and not expected_archive:
        page = refresh_page(owner, known_selection, cancelled, recipe_link, cache=cache)
    else:
        page = team_recipe_status(owner, recipe_link, cancelled, cache=cache, **({"expected_archive": expected_archive} if expected_archive else {}))
    _check(cancelled)
    result = comparison_from_page(recipe_link, page)
    result = replace(result, state="unknown" if result.state == "unmapped" else result.state,
                     checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    # team_recipe_status uses the anonymous public API only. No target or text is persisted.
    rejection = review_upload_rejection(result, recipe_link)
    if cache is not None and (result.state != "unknown" or rejection is not None):
        try:
            cache.save_package_status(owner, team_cache_key(recipe_link), result.state, result.checked_at, "",
                                      upload_rejected=rejection)
        except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
            result = replace(result, page=replace(page, summary=page.summary +
                             "\nPaketstatus-Cache nicht gespeichert: " + type(exc).__name__))
    return result


def advance_refresh(account, before, cancelled, cache=None, owner=None, *, repair_phase="", repair_context=None):

    """Explicit target action: observe import before requesting one build."""
    owner = owner or account
    def current():
        if repair_context is not None and repair_context.repair.component:
            target = _review_component_repair(repair_context, cancelled)
        else:
            update = repair_context.repair.recipe_update if repair_context is not None else None
            values = review_recipe(owner, before.github, before.repository, before.recipe, cancelled,
                                   **({"allow_missing_ref": True} if update else {}))
            if update and tuple(sorted(t.series for t in values)) != update.series:
                raise RecipeChanged("Rezept-Zielserien geändert.")
            target = next((t for t in values if t.series == before.series), None)
        if target is None or target.identity != before.identity:
            raise RecipeChanged("Source or configured target changed; review again")
        return target

    fresh = current()
    if repair_phase:
        if repair_phase not in ACTIONABLE or fresh.state != repair_phase:
            return "Reparaturstatus geändert; zunächst erneut lesen."
        if (cache is None or not callable(getattr(cache, "save_refresh_import", None))
                or not callable(getattr(cache, "save_refresh_build", None))):
            raise ValueError("Automatische Fortsetzung: lokaler Auftragsbeleg nicht verfügbar.")
    warnings = []
    if cache is not None:
        try:
            cache.invalidate_package_status(owner, before.github)
            cache.invalidate_package_status(owner, team_cache_key(before.recipe))
        except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
            warnings.append("Paketstatus-Cache nicht aktualisiert: " + type(exc).__name__)

    def message(text):
        return text + ("\n" + "\n".join(dict.fromkeys(warnings)) if warnings else "")

    def remember(outcome):
        warning = _save_receipt(cache, owner, fresh, outcome)
        if warning:
            if repair_phase and outcome == "unconfirmed":
                raise ValueError(warning + "; kein Import gesendet.")
            warnings.append(warning)

    if fresh.state == "building":
        return message("Build läuft bereits; kein weiterer Auftrag.")
    if fresh.state == "import_available":
        receipt, warning = _read_receipt(cache, owner, fresh)
        if warning:
            if repair_phase:
                raise ValueError(warning + "; kein Import gesendet.")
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
        if repair_phase == "import_available":
            return message("Git-Import angefordert; Paketbau erst nach bestätigtem Import.")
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
    if repair_phase:
        existing, warning = _read_build_receipt(cache, owner, fresh)
        if warning:
            raise ValueError(warning + "; kein Build gesendet.")
        if existing and existing[0] in ("accepted", "unconfirmed"):
            return message("Build bereits angefordert oder unbestätigt; Status erneut prüfen.")
    request = (fresh.recipe, fresh.archive.rstrip("/").rsplit("/", 1)[-1],
               fresh.series.rstrip("/").rsplit("/", 1)[-1])
    def remember_build(outcome, link="", state=""):
        warning = _save_build_receipt(cache, owner, fresh, outcome, link, state)
        if warning:
            if repair_phase and outcome == "unconfirmed":
                raise ValueError(warning + "; kein Build gesendet.")
            warnings.append(warning)

    remember_build("unconfirmed")
    try:
        if owner != account:
            link, state = request_recipe_build(account, request, cancelled,
                                               target_owner=owner, expected_archive=fresh.archive)
        else:
            link, state = request_recipe_build(account, request, cancelled)
    except (Cancelled, RecipeChanged):
        remember_build("rejected")
        raise
    remember_build("accepted", link, state)
    return message("Build angefordert: " + link + " · " + state + " · Veröffentlichung noch nicht bestätigt.")


@dataclass(frozen=True)
class RepairReceipt:
    repair: PackagingRepair
    commit: str

    @property
    def link(self):
        return "https://github.com/" + self.repair.repository + "/commit/" + self.commit


def repair_receipt(repair, link):
    prefix = "https://github.com/" + repair.repository + "/commit/"
    if not link.startswith(prefix) or not _sha(link[len(prefix):]):
        raise WriteUnconfirmed()
    return RepairReceipt(repair, _sha(link[len(prefix):]))


@dataclass(frozen=True)
class RepairFollowupRow(DetailRow):
    receipt: RepairReceipt | None = None
    reviewed: RefreshTarget | None = None


@dataclass(frozen=True)
class RepairFollowupPage(DetailPage):
    phase: str = "waiting"
    new_failures: tuple[FailedBuild, ...] = ()
    observed_target: RefreshTarget | None = None


def _repair_target_matches(receipt, target):
    p = receipt.repair
    return (target.github.casefold() == p.repository.casefold()
            and target.repository == p.lp_repository and target.recipe == p.recipe
            and target.text == p.recipe_text and target.import_link == p.import_link
            and target.branch == p.branch and target.github_sha == receipt.commit
            and target.archive == p.archive and target.series == p.series)


def _review_component_repair(receipt, cancelled):
    """Project the verified packaging ref onto the existing refresh action owner."""
    p = receipt.repair
    c = p.component
    base = next((t for t in review_recipe(p.recipe_owner, c.root_github, c.root_repository,
                 p.recipe, cancelled) if t.series == p.series), None)
    if (base is None or base.text != p.recipe_text or base.archive != p.archive
            or base.branch != c.root_branch or base.github_sha != c.root_sha
            or base.imported_sha != c.root_sha or base.recipe_check != "base_target_confirmed"
            or base.build_history not in ("building", "failed", "never", "no_success", "successful", "incomplete")):
        raise RecipeChanged("Basis-Recipe oder Basis-Commit nicht mehr bestätigt.")
    lp = public_session()
    recipe = lp.load(_api_link(p.recipe))
    root = lp.load(_api_link(c.root_repository))
    if (recipe.self_link != p.recipe or recipe.recipe_text != p.recipe_text
            or root.self_link != c.root_repository):
        raise RecipeChanged()
    name, repo, github, branch = _resolve_packaging_component(lp, recipe, root, cancelled)
    if (name, repo.self_link, github.casefold(), branch, repo.code_import_link) != (
            c.name, p.lp_repository, p.repository.casefold(), p.branch, p.import_link):
        raise RecipeChanged("Packaging-Quelle geändert.")
    meta, _ = _package_github_get(_repo_path(github), cancelled)
    ref, _ = _package_github_get(_repo_path(github) + "/branches/" + quote(branch, safe=""), cancelled)
    head = _sha((ref.get("commit") or {}).get("sha"))
    if meta.get("node_id") != p.repo_id or ref.get("name") != branch or head != receipt.commit:
        raise RecipeChanged("Packaging-Repository oder HEAD geändert.")
    imported = _sha(getattr(repo.getRefByPath(path="refs/heads/" + branch), "commit_sha1", ""))
    comparison = ""
    if imported and imported != head:
        response, _ = _package_github_get(_repo_path(github) + "/compare/" + imported + "..." + head,
                                           cancelled, {"per_page": 1})
        comparison = response.get("status", "")
    published = PublishedSourceEvidence()
    state = "unknown"
    if base.build_history == "building":
        state = "building"
    elif imported and imported != head and comparison == "ahead":
        state = "import_available"
    elif imported == head:
        archive = lp.load(_api_link(p.archive))
        series = lp.load(_api_link(p.series))
        if archive.self_link != p.archive or series.self_link != p.series:
            raise RecipeChanged()
        published = published_source_evidence(archive, series, c.source_name, _repo_aliases(root), head, cancelled,
            component=(c.root_sha, name, tuple(sorted(_repo_aliases(repo)))))
        if published.sha == head:
            state = {"built": "package_current", "building": "building", "failed": "failed"}.get(published.state, "unknown")
        elif published.sha == p.base_sha and base.build_history != "incomplete":
            state = "build_available"
    return replace(base, github=github, repository=repo.self_link, import_link=repo.code_import_link,
                   branch=branch, github_sha=head, imported_sha=imported, import_comparison=comparison,
                   state=state, evidence="Packaging-Komponente " + name + " · " + published.note,
                   built_sha=published.sha, published_sha=published.sha, published_version=published.version,
                   binary_build_state=published.state if published.sha == head else "",
                   binary_publication_state=published.binary_publication_state,
                   binary_publication_note=published.binary_publication_note,
                   binary_builds=published.binary_builds if published.sha == head and head else (),
                   source_publication_link=published.source_link, source_publication_name=published.source_name,
                   failed_builds=tuple(f for f in base.failed_builds if f.kind == "recipe") + published.failed_builds)


def repair_followup_page(receipt, cancelled, cache=None):
    """Reuse the existing package review and receipts for the exact failed target."""
    p = receipt.repair
    rows = [DetailRow(("Confirmed source commit", receipt.commit, receipt.link))]
    def add(label, value, link=""):
        rows.append(DetailRow((label, str(value), link)))
    def page(phase="waiting", failures=(), target=None):
        return RepairFollowupPage("Repair follow-up", ("Check", "Evidence", "Link"), tuple(rows), 0, False,
                          "Current observations for the confirmed repair commit; no build is requested by this read.",
                          phase=phase, new_failures=failures, observed_target=target)
    if not all((p.lp_repository, p.recipe, p.recipe_owner, p.recipe_text, p.import_link, p.archive, p.series)):
        add("Launchpad target", "Exact failed target not available; use the existing package view.")
        return page("stopped")
    add("Launchpad target", p.recipe_owner + " · " + p.archive + " · " + p.series)
    # Review only the explicit recipe; no discovery by repository name.
    if p.component:
        t = _review_component_repair(receipt, cancelled)
        stored, warning = _read_receipt(cache, p.recipe_owner, t)
        if warning:
            raise ValueError(warning)
        if stored and t.imported_sha == t.github_sha:
            _save_receipt(cache, p.recipe_owner, t, "observed")
        elif stored and t.state == "import_available":
            t = replace(t, state="import_waiting")
        build_receipt, warning = _read_build_receipt(cache, p.recipe_owner, t)
        if warning:
            raise ValueError(warning)
        if build_receipt:
            t = observe_requested_build(replace(t, build_receipt=build_receipt), cancelled)
        matches = [t] if _repair_target_matches(receipt, t) else []
    else:
        review = refresh_page(p.recipe_owner, (p.lp_repository, p.repository), cancelled,
                              p.recipe, cache=cache,
                              **({"allow_missing_ref": True} if p.recipe_update else {}))
        targets = [row.reviewed for row in review.rows if isinstance(row, RefreshRow) and row.reviewed]
        if p.recipe_update and tuple(sorted(t.series for t in targets)) != p.recipe_update.series:
            raise RecipeChanged("Rezept-Zielserien geändert.")
        matches = [t for t in targets if _repair_target_matches(receipt, t)]
    if len(matches) != 1:
        add("Target verification", "Recipe, target or GitHub HEAD changed or not confirmed. No repair build proposed.")
        return page("stopped")
    t = matches[0]
    add("GitHub HEAD", t.github_sha)
    add("Imported commit", t.imported_sha or "Unknown")
    add("Recipe build", (t.observed_recipe_state or "Unknown") + "\n" + (t.observed_recipe_build or ""))
    add("Built base commit", t.built_sha or "Unknown")
    add("Published source", t.publication_version_label or "Unknown")
    add("Source manifest commit", t.published_sha or "Unknown")
    add("Binary builds", t.binary_build_state or "Unknown")
    add("Binary publications", t.binary_publication_state or "Unknown")
    if t.binary_publication_note:
        add("Publication evidence", t.binary_publication_note)
    if t.build_receipt:
        outcome, link, state, checked = t.build_receipt
        add("Requested build", "\n".join(filter(None, (outcome, link, t.requested_build_state or state,
                                                        checked, t.requested_build_note))))
    for failed in t.failed_builds:
        rows.append(DetailRow(("Observed failed build", failed.state + " · " + failed.architecture + "\n" + failed.link, ""),
                              log_url=failed.log_url, build_link=failed.link, build_kind=failed.kind))
    verified = (t.state == "package_current" and t.imported_sha == receipt.commit
                and t.published_sha == receipt.commit and t.binary_build_state == "built"
                and t.binary_publication_state == "observed")
    add("Repair result", "Published binary packages confirmed for repair commit." if verified else
        "Not yet confirmed. " + LABELS.get(t.state, t.state) + "\n" + t.evidence)
    # A recorded build request is not permission to repeat the write.
    requested = bool(t.build_receipt and t.build_receipt[0] in ("accepted", "unconfirmed"))
    if not verified and t.state in ACTIONABLE and not requested:
        rows.append(RepairFollowupRow(("Reviewed repair build target",
             t.target + "\n" + t.branch + " · " + receipt.commit + "\n" +
             ("Request import, then build only after the commit is imported."
              if t.state == "import_available" else "Request package build for imported repair commit."),
             ""), receipt=receipt, reviewed=t))
    from .build_management import FAILED_BUILD_STATES
    requested_link = t.build_receipt[1] if requested and t.build_receipt[0] == "accepted" else ""
    failures = tuple(f for f in t.failed_builds if
        (f.kind == "binary" and t.published_sha == receipt.commit and t.binary_build_state == "failed")
        or (f.kind == "recipe" and f.link == requested_link and t.requested_build_state in FAILED_BUILD_STATES))
    if requested_link and t.requested_build_state in FAILED_BUILD_STATES and not any(
            f.kind == "recipe" for f in failures):
        # The exact request may no longer be the latest recipe attempt.
        try:
            details = read_build(_api_link(requested_link), "recipe", cancelled)
            if (details.link == requested_link and details.archive == t.archive
                    and details.series == t.series.rstrip("/").rsplit("/", 1)[-1]
                    and details.state in FAILED_BUILD_STATES):
                failures += (FailedBuild("recipe", details.link, details.log_url, details.state),)
        except Cancelled:
            raise
        except Exception:
            pass
    return page("published" if verified else "failed" if failures else "waiting", failures, t)


def advance_repair_followup(account, row, cancelled, cache=None, *, automatic=False):
    """Use the existing explicit refresh owner; do not retry an uncertain build."""
    if (not isinstance(row, RepairFollowupRow) or not row.receipt or not row.reviewed
            or not account or not _repair_target_matches(row.receipt, row.reviewed)
            or row.reviewed.state not in ACTIONABLE):
        raise RecipeChanged("Repair build target is not confirmed")
    owner = row.receipt.repair.recipe_owner
    if not owner:
        raise RecipeChanged()
    receipt, warning = _read_build_receipt(cache, owner, row.reviewed)
    if automatic and warning:
        raise ValueError(warning + "; kein Auftrag gesendet.")
    if receipt and receipt[0] in ("accepted", "unconfirmed"):
        return "Build already requested or unconfirmed; check repair status."
    options = {"repair_phase": row.reviewed.state} if automatic or row.receipt.repair.component else {}
    if row.receipt.repair.component or row.receipt.repair.recipe_update:
        options["repair_context"] = row.receipt
    return advance_refresh(account, row.reviewed, cancelled, cache=cache, owner=owner, **options)


MAX_REPAIR_ATTEMPTS = 3
MAX_REPAIR_CHECKS = 30


@dataclass(frozen=True)
class RepairCycle:
    receipt: RepairReceipt
    checks: int = 0
    import_dispatched: bool = False
    build_dispatched: bool = False
    recipe_updated: bool = False


@dataclass(frozen=True)
class RepairCycleStep:
    cycle: RepairCycle
    page: RepairFollowupPage | None
    phase: str
    message: str


def repair_progress(receipt, page=None, cycle=None, *, german=True):
    """Display-only projection of the exact repair observation, never write authority."""
    def tr(de, en):
        return de if german else en

    phase = getattr(page, "phase", "waiting")
    t = getattr(page, "observed_target", None)
    if t is not None and not _repair_target_matches(receipt, t):
        t = None
    published = phase == "published" and t is not None
    # The existing page owner is the sole authority for publication success.
    imported = bool(t and t.imported_sha == receipt.commit)
    recipe_done = bool(cycle and cycle.recipe_updated) or bool(t and receipt.repair.recipe_update)
    accepted = bool(t and t.build_receipt and t.build_receipt[0] == "accepted")
    uncertain = bool(t and t.build_receipt and t.build_receipt[0] == "unconfirmed")
    exact_source = bool(t and t.published_sha == receipt.commit)
    built = bool(exact_source and t.binary_build_state == "built")
    requested_state = t.requested_build_state or t.build_receipt[2] if accepted else ""
    steps = [("done", tr("Korrektur gefunden und Quellstand bestätigt", "Fix found and source revision confirmed"))]
    if receipt.repair.recipe_update:
        steps.append(("done" if recipe_done else "active",
                      tr("Launchpad-Rezept aktualisieren", "Update Launchpad recipe")))
    steps.append(("done" if imported else "active" if (not receipt.repair.recipe_update or recipe_done) else "pending",
                  tr("Korrigierten Quellcode importieren", "Import corrected source")))
    steps.append(("done" if accepted else "unknown" if uncertain else "active" if imported and not built else "pending",
                  tr("Neuen Paketbau anfordern", "Request a new package build")))
    steps.append(("done" if built else "failed" if phase == "failed" else "active" if accepted or exact_source else "pending",
                  tr("Paketbau erfolgreich", "Package build succeeds")))
    steps.append(("done" if published else "active" if built else "pending",
                  tr("Veröffentlichung bestätigt", "Publication confirmed")))
    if published:
        message = tr("Reparatur erfolgreich. Die korrigierten Pakete sind veröffentlicht.",
                     "Repair successful. The corrected packages are published.")
    elif phase == "failed":
        message = tr("Der neue Paketbau ist fehlgeschlagen. Die nächste Korrektur kann vorbereitet werden.",
                     "The new build failed. Prepare the next repair.")
    elif phase == "stopped":
        message = tr("Der aktuelle Stand konnte nicht eindeutig bestätigt werden. Status erneut prüfen.",
                     "The current status could not be confirmed. Check status again.")
    elif uncertain:
        message = tr("Bauauftrag noch nicht bestätigt. Die App prüft den Status, ohne ihn erneut zu senden.",
                     "Build request not confirmed yet. The app checks status without resending it.")
    elif built:
        message = tr("Paketbau erfolgreich. Die App prüft die Veröffentlichung.",
                     "Build successful. The app checks publication.")
    elif accepted and requested_state == "Needs building":
        message = tr("Der Bauauftrag wurde angenommen. Launchpad wartet auf einen freien Buildserver.",
                     "Build request accepted. Launchpad is waiting for a free builder.")
    elif accepted or exact_source:
        message = tr("Launchpad bearbeitet den Paketbau. Die App prüft den Fortschritt.",
                     "Launchpad is processing the build. The app checks progress.")
    elif imported:
        message = tr("Quellcode importiert. Die App prüft den nächsten Paketbau.",
                     "Source imported. The app checks the next build.")
    elif receipt.repair.recipe_update and not recipe_done:
        message = tr("Die App aktualisiert das Launchpad-Rezept.", "The app updates the Launchpad recipe.")
    else:
        message = tr("Die App prüft die Übernahme des korrigierten Quellcodes.",
                     "The app checks the import of corrected source.")
    return tuple(steps), message


def _recipe_branch_update_target(receipt):
    p, update = receipt.repair, receipt.repair.recipe_update
    if (update is None or p.component or receipt.commit != p.head
            or not _sha(update.previous_head) or not _sha(p.head)
            or p.branch == update.previous_branch
            or _replace_recipe_branch(update.previous_text, update.previous_branch, p.branch) != p.recipe_text):
        raise RecipeChanged("Rezeptänderung nicht eindeutig bestätigt.")
    return p, update


def _verify_recipe_branch_state(lp, recipe, receipt, cancelled, *, previous, check_heads):
    p, update = _recipe_branch_update_target(receipt)
    _check(cancelled)
    expected = update.previous_text if previous else p.recipe_text
    if (recipe.self_link != p.recipe or recipe.recipe_text != expected
            or recipe.owner_link != "https://api.launchpad.net/devel/~" + p.recipe_owner
            or recipe.base_git_repository_link != p.lp_repository
            or recipe.daily_build_archive_link != p.archive
            or _recipe_update_settings(recipe) != (update.series, update.daily, update.version_template)
            or p.series not in update.series):
        raise RecipeChanged("Rezeptkonfiguration geändert.")
    repo = lp.load(_api_link(p.lp_repository))
    if repo.self_link != p.lp_repository or repo.code_import_link != p.import_link:
        raise RecipeChanged("Git-Importzuordnung geändert.")
    entry = lp.load(_api_link(p.import_link))
    if (entry.self_link != p.import_link or entry.git_repository_link != p.lp_repository
            or entry.review_status != "Reviewed"
            or github_source_name(entry.url).casefold() != p.repository.casefold()
            or recipe_branch(recipe.recipe_text, repo) != (update.previous_branch if previous else p.branch)):
        raise RecipeChanged("Git-Import oder Rezeptzweig geändert.")
    if check_heads:
        base = _repo_path(p.repository)
        meta, _ = _package_github_get(base, cancelled)
        if (meta.get("node_id") != p.repo_id or meta.get("private") is not False
                or meta.get("archived") is not False
                or str(meta.get("full_name", "")).casefold() != p.repository.casefold()):
            raise RecipeChanged("GitHub-Repository geändert.")
        refs = ((update.previous_branch, update.previous_head), (p.branch, p.head)) if previous else ((p.branch, p.head),)
        for branch, sha in refs:
            ref, _ = _package_github_get(base + "/branches/" + quote(branch, safe=""), cancelled)
            if ref.get("name") != branch or _sha((ref.get("commit") or {}).get("sha")) != sha:
                raise RecipeChanged("GitHub-Branch geändert.")


def observe_recipe_branch_update(receipt, cancelled):
    """Read back the exact old/new recipe configuration, never issue a write."""
    p, update = _recipe_branch_update_target(receipt)
    _check(cancelled)
    lp = public_session()
    recipe = lp.load(_api_link(p.recipe))
    previous = recipe.recipe_text == update.previous_text
    _verify_recipe_branch_state(lp, recipe, receipt, cancelled, previous=previous, check_heads=True)
    return "previous" if previous else "observed"


def apply_recipe_branch_update(account, receipt, cancelled):
    """One explicit recipe mutation using the existing recipe-text owner."""
    from .operations import save_recipe_text
    p, update = _recipe_branch_update_target(receipt)
    if not p.auto_followup or not account:
        raise RecipeChanged("Rezeptänderung nicht eindeutig bestätigt.")
    first = True

    def verify(lp, recipe):
        nonlocal first
        _verify_recipe_branch_state(lp, recipe, receipt, cancelled, previous=first, check_heads=first)
        first = False

    return save_recipe_text(account, (p.recipe, update.previous_text, p.recipe_text),
                            cancelled, verify=verify)


def advance_repair_cycle(account, cycle, cancelled, cache=None):
    """One bounded read/dispatch step; never automatically repeat a mutation."""
    _check(cancelled)
    repair = cycle.receipt.repair
    if not repair.auto_followup or not 1 <= repair.attempt <= MAX_REPAIR_ATTEMPTS or not account:
        return RepairCycleStep(cycle, None, "stopped", "Keine bestätigte automatische Reparaturfortsetzung.")
    if cycle.checks >= MAX_REPAIR_CHECKS:
        return RepairCycleStep(cycle, None, "stopped", "Prüflimit erreicht. Remote-Status kann manuell geprüft werden.")
    cycle = replace(cycle, checks=cycle.checks + 1)
    if repair.recipe_update and not cycle.recipe_updated:
        apply_recipe_branch_update(account, cycle.receipt, cancelled)
        return RepairCycleStep(replace(cycle, recipe_updated=True), None, "waiting",
                               "Rezeptänderung bestätigt. Git-Import und Paketbau werden geprüft.")
    page = repair_followup_page(cycle.receipt, cancelled, cache=cache)
    if page.phase != "waiting":
        message = {"published": "Veröffentlichte Binärpakete bestätigt.",
                   "failed": "Der reparierte Quellstand ist erneut fehlgeschlagen.",
                   "stopped": "Reparaturziel nicht mehr eindeutig bestätigt."}[page.phase]
        return RepairCycleStep(cycle, page, page.phase, message)
    row = next((r for r in page.rows if isinstance(r, RepairFollowupRow)), None)
    if row is None:
        return RepairCycleStep(cycle, page, "waiting", "Import, Build oder Veröffentlichung wird beobachtet.")
    if row.reviewed.state == "import_available":
        if cycle.import_dispatched or cycle.build_dispatched:
            return RepairCycleStep(cycle, page, "stopped", "Import bereits versucht; kein erneuter automatischer Auftrag.")
        cycle = replace(cycle, import_dispatched=True)
    else:
        if cycle.build_dispatched:
            return RepairCycleStep(cycle, page, "stopped", "Build bereits versucht; kein erneuter automatischer Auftrag.")
        cycle = replace(cycle, build_dispatched=True)
    # The existing refresh owner persists intent before POST and stops after
    # the import in automatic mode; a later fresh read authorizes the build.
    message = advance_repair_followup(account, row, cancelled, cache=cache, automatic=True)
    return RepairCycleStep(cycle, page, "waiting", message)


def refresh_package_batch(account, owner, targets, cancelled, cache=None):
    """Submit explicitly selected, reviewed targets independently; never retry a write."""
    targets = tuple(dict.fromkeys(targets))
    if not targets or len(targets) > PAGE_SIZE:
        raise ValueError("Select targets on one page")
    results = []
    for target in targets:
        _check(cancelled)
        if target.state not in ACTIONABLE:
            results.append((target, "Kein bestätigter Aktualisierungsbedarf"))
            continue
        try:
            message = advance_refresh(account, target, cancelled, cache=cache, owner=owner)
        except Cancelled:
            raise
        except WriteUnconfirmed:
            message = "Auftrag unbestätigt; Status erneut prüfen, nicht automatisch wiederholen."
        except Exception as exc:
            status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            message = "Fehlgeschlagen: " + ("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__)
        results.append((target, message))
    return tuple(results)
