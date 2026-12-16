"""Exact read-only preparation of Debian packaging drafts."""
from base64 import b64decode
from dataclasses import dataclass, replace
from difflib import unified_diff
from hashlib import sha1
import re
from urllib.parse import quote

from .git_discovery import _github_get, _repo_path
from .launchpad import Cancelled, RecipeChanged
from .project_assistant import PackageSetupValidation, packaging_identity, review_package_setup
from .source_patches import parse_unified_patch, _apply_hunks, SourcePatchUnsupported
from .quilt_series import valid_patch_name, series_rows

SHA = re.compile(r"[a-f0-9]{40}")
REQUIRED = ("debian/control", "debian/changelog", "debian/rules")


@dataclass(frozen=True)
class DraftFile:
    path: str
    before: str | None
    after: str
    mode: str


@dataclass(frozen=True)
class PackagingDraft:
    repository: str
    branch: str
    head: str
    repo_id: str
    tree: str
    files: tuple[DraftFile, ...]
    diff: str
    request: tuple
    setup: object
    repair_paths: tuple[str, ...] = ()
    quilt_evidence: tuple[str, ...] = ()


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _sha(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise PackageSetupValidation("GitHub-Objekt nicht eindeutig bestätigt.")
    return value


def _path_ok(path, repair_paths=()):
    return ((path.startswith("debian/") or path in repair_paths)
            and all(part not in ("", ".", "..")
                    and part.casefold() not in (".git", ".github", ".pc")
                    for part in path.split("/"))
            and re.fullmatch(r"[A-Za-z0-9._+/-]{1,240}", path))


def _blob_hash(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


class PinnedTree:
    def __init__(self, base, head, cancelled, getter, repair_paths=()):
        self.base, self.cancelled, self.getter = base, cancelled, getter
        self.repair_paths = repair_paths
        self.trees = {}
        commit, _ = getter(base + "/git/commits/" + _sha(head), cancelled)
        if commit.get("sha") != head:
            raise RecipeChanged()
        self.root = _sha((commit.get("tree") or {}).get("sha"))

    def _tree(self, sha):
        if sha not in self.trees:
            _check(self.cancelled)
            result, _ = self.getter(self.base + "/git/trees/" + _sha(sha), self.cancelled)
            if result.get("sha") != sha or result.get("truncated") is not False:
                raise PackageSetupValidation("GitHub-Dateibaum nicht vollständig bestätigt.")
            entries = result.get("tree")
            if not isinstance(entries, list):
                raise PackageSetupValidation("GitHub-Dateibaum fehlt.")
            table = {entry["path"]: entry for entry in entries}
            if len(table) != len(entries):
                raise PackageSetupValidation("Mehrdeutige GitHub-Dateipfade.")
            self.trees[sha] = table
        return self.trees[sha]

    def read(self, path, *, extra_read_paths=()):
        if not _path_ok(path, (*self.repair_paths, *extra_read_paths)):
            raise PackageSetupValidation("Dateipfad liegt außerhalb des geprüften Änderungskontexts: " + path)
        tree = self.root
        parts = path.split("/")
        for i, part in enumerate(parts):
            entries = self._tree(tree)
            item = entries.get(part)
            if any(name.casefold() == part.casefold() and name != part for name in entries):
                raise PackageSetupValidation("Mehrdeutige Groß-/Kleinschreibung: " + path)
            if item is None:
                return None, None
            if i < len(parts) - 1:
                if item.get("type") != "tree" or item.get("mode") != "040000":
                    raise PackageSetupValidation("Kein reguläres Verzeichnis: " + path)
                tree = _sha(item.get("sha"))
                continue
            mode = item.get("mode")
            if item.get("type") != "blob" or mode not in ("100644", "100755"):
                raise PackageSetupValidation("Keine reguläre Textdatei: " + path)
            sha = _sha(item.get("sha"))
            blob, _ = self.getter(self.base + "/git/blobs/" + sha, self.cancelled)
            if (blob.get("sha") != sha or blob.get("encoding") != "base64"
                    or not isinstance(blob.get("size"), int) or not 0 <= blob["size"] <= 65536):
                raise PackageSetupValidation("Datei nicht als kleiner Text bestätigt: " + path)
            raw = b64decode("".join(blob["content"].split()), validate=True)
            if len(raw) != blob["size"] or _blob_hash(raw) != sha:
                raise PackageSetupValidation("GitHub-Dateiprüfsumme stimmt nicht: " + path)
            value = raw.decode("utf-8")
            if "\x00" in value or "\r" in value:
                raise PackageSetupValidation("Nur LF-Textdateien unterstützt: " + path)
            return value, mode
        raise AssertionError(path)


def prepare_files(source, patch, cancelled, getter=None, *, repair_preimages=None, repair_restorations=None):
    """Bind repair edits to exact preimages, or missing paths to verified original blobs."""
    getter = getter or _github_get
    restorations = repair_restorations or {}
    if restorations and repair_preimages is None:
        raise PackageSetupValidation("Dateiwiederherstellung benötigt einen bestätigten Reparaturkontext.")
    repair_paths = tuple(dict.fromkeys((*repair_preimages, *restorations))) if repair_preimages is not None else ()
    base = _repo_path(source.github)
    metadata, _ = getter(base, cancelled)
    if (str(metadata.get("full_name", "")).casefold() != source.github.casefold()
            or metadata.get("private") is not False or metadata.get("archived") is not False
            or not metadata.get("node_id")):
        raise PackageSetupValidation("Öffentliche GitHub-Quelle nicht bestätigt.")
    pinned = PinnedTree(base, source.head, cancelled, getter, repair_paths)
    ops = parse_unified_patch(patch, cancelled, packaging_metadata=True)
    if len(ops) > 24:
        raise PackageSetupValidation("Zu viele Dateien im KI-Entwurf.")
    changed = {}
    seen = set()
    for old, new, hunks in ops:
        _check(cancelled)
        path = old or new
        if not _path_ok(path, repair_paths) or new is None or path.casefold() in seen:
            raise PackageSetupValidation("Dateiänderung außerhalb des geprüften Kontexts: " + path)
        seen.add(path.casefold())
        before, mode = pinned.read(path)
        restoration = restorations.get(path)
        if restoration is not None:
            if old is not None or before is not None or mode is not None:
                raise PackageSetupValidation("Wiederherstellungsdatei fehlt nicht eindeutig: " + path)
        elif repair_preimages is not None and (path not in repair_preimages
                or before is None or before != repair_preimages[path]):
            raise PackageSetupValidation("Fehlerquellstand nicht als exakte Dateivorlage bestätigt: " + path)
        if (old is None) != (before is None):
            raise PackageSetupValidation("Dateizustand stimmt nicht mit KI-Diff überein: " + path)
        after = _apply_hunks(before or "", hunks)
        if not after or "\x00" in after:
            raise PackageSetupValidation("Leere oder binäre Paketdatei: " + path)
        new_mode = "100755" if path == "debian/rules" else (mode or "100644")
        if restoration is not None:
            expected, new_mode = restoration
            if after != expected or new_mode not in ("100644", "100755"):
                raise PackageSetupValidation("Wiederherstellung weicht vom bestätigten Original ab: " + path)
        if after != before or new_mode != mode:
            changed[path] = DraftFile(path, before, after, new_mode)
    if not set(restorations).issubset(changed):
        raise PackageSetupValidation("Wiederherstellungsentwurf enthält nicht alle bestätigten Dateien.")
    return _finalize_files(source, metadata, pinned, changed, repair_preimages)


def _finalize_files(source, metadata, pinned, changed, repair_preimages=None, *, preserve_modes=False):
    """Single package validation and exact diff projection for all draft inputs."""
    keys = sorted(changed)
    if any(b.casefold().startswith(a.casefold() + "/") for a in keys for b in keys):
        raise PackageSetupValidation("Datei-/Verzeichniskonflikt im KI-Entwurf.")
    if not changed:
        raise PackageSetupValidation("KI-Entwurf enthält keine Änderungen.")
    files = {}
    for path in REQUIRED:
        value, mode = (changed[path].after, changed[path].mode) if path in changed else pinned.read(path)
        if not value:
            raise PackageSetupValidation("KI-Entwurf unvollständig: " + path)
        if not preserve_modes and repair_preimages is None and path == "debian/rules" and mode != "100755":
            changed[path] = DraftFile(path, value, value, "100755")
        files[path.split("/", 1)[1]] = value
    issues = []
    package, version = packaging_identity(files, issues)
    if issues or not package or not version:
        raise PackageSetupValidation("\n".join(issues) or "Debian-Paketidentität fehlt.")
    changes = tuple(changed[path] for path in sorted(changed))
    diffs = []
    for item in changes:
        diffs.append(item.path + " · Git-Modus " + item.mode + "\n" +
            "".join(unified_diff((item.before or "").splitlines(keepends=True),
                item.after.splitlines(keepends=True),
                fromfile="/dev/null" if item.before is None else "a/" + item.path,
                tofile="b/" + item.path)))
    return metadata["node_id"], pinned.root, changes, "\n\n".join(diffs), replace(
        source, package=package, version=version, issues=())


@dataclass(frozen=True)
class DebianEditorSource:
    target: object
    repo_id: str
    tree: str
    files: tuple[DraftFile, ...]
    omitted: tuple[str, ...] = ()


def editor_control_fields(text):
    """Bounded, advisory Deb822 projection; never resolve or validate dependencies."""
    if not isinstance(text, str) or not text or len(text) > 65536 or "\x00" in text:
        return None
    paragraphs, fields, key = [], {}, None
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        if not line.strip():
            if fields:
                paragraphs.append(fields)
            fields, key = {}, None
            continue
        if line.startswith((" ", "\t")):
            if key is None:
                return None
            fields[key] += "\n" + line.strip()
            continue
        match = re.fullmatch(r"([!-9;-~]+):[ \t]*(.*)", line)
        if not match:
            return None
        key = match.group(1).casefold()
        if key in fields:
            return None
        fields[key] = match.group(2).strip()
    if fields:
        paragraphs.append(fields)
    if not paragraphs or not paragraphs[0].get("source"):
        return None
    if any(not row.get("package") or "source" in row for row in paragraphs[1:]):
        return None
    if len({row["package"] for row in paragraphs[1:]}) != len(paragraphs) - 1:
        return None
    return tuple(paragraphs)


def editor_package_metadata(files):
    """Read declared metadata from local editor text, not installed or built packages."""
    control = files.get("debian/control")
    changelog = files.get("debian/changelog")
    paragraphs = editor_control_fields(control)
    if paragraphs is None:
        return None
    source = paragraphs[0]
    identity_files = {"control": control}
    if isinstance(changelog, str) and len(changelog) <= 65536:
        identity_files["changelog"] = changelog
    issues = []
    package, version = packaging_identity(identity_files, issues)
    if not package or package != source["source"]:
        return None
    return (source, paragraphs[1:], version if not issues else "")


def editor_target_supported(target):
    return bool(target and target.recipe_check == "base_target_confirmed"
                and target.github_sha and target.branch and target.recipe
                and len([line for line in target.text.splitlines()
                         if line.strip() and not line.lstrip().startswith("#")]) == 1)


def _editor_source(target, cancelled, getter, reviewer):
    from .chain_execution import _owner
    owner = _owner(target.recipe)
    if not owner or not editor_target_supported(target):
        raise PackageSetupValidation("Nur ein bestätigtes Basisrezept mit eindeutigem Git-Zweig wird unterstützt.")
    values = reviewer(owner, target.github, target.repository, target.recipe, cancelled)
    fresh = next((t for t in values if t.identity == target.identity
                  and editor_target_supported(t)), None)
    if fresh is None:
        raise RecipeChanged("Rezept oder Quellstand geändert; Paketstände erneut prüfen.")
    base = _repo_path(fresh.github)
    metadata, _ = getter(base, cancelled)
    if (str(metadata.get("full_name", "")).casefold() != fresh.github.casefold()
            or metadata.get("private") is not False or metadata.get("archived") is not False
            or not metadata.get("node_id")):
        raise PackageSetupValidation("Öffentliche GitHub-Quelle nicht bestätigt.")
    ref, _ = getter(base + "/branches/" + quote(fresh.branch, safe=""), cancelled)
    if ref.get("name") != fresh.branch or (ref.get("commit") or {}).get("sha") != fresh.github_sha:
        raise RecipeChanged("GitHub-Zweig geändert.")
    return fresh, metadata, PinnedTree(base, fresh.github_sha, cancelled, getter)


def read_debian_editor(target, cancelled, *, getter=None, reviewer=None):
    """Read bounded regular text files from the exact selected recipe HEAD."""
    from .package_refresh import _package_github_get, review_recipe
    getter, reviewer = getter or _package_github_get, reviewer or review_recipe
    fresh, metadata, pinned = _editor_source(target, cancelled, getter, reviewer)
    entry = pinned._tree(pinned.root).get("debian")
    if not entry or entry.get("type") != "tree" or entry.get("mode") != "040000":
        raise PackageSetupValidation("Kein reguläres debian-Verzeichnis im bestätigten Quellstand.")
    entries = pinned._tree(_sha(entry.get("sha")))
    paths = ["debian/" + name for name, value in entries.items()
             if value.get("type") == "blob" and _path_ok("debian/" + name)]
    patches = entries.get("patches")
    if patches and patches.get("type") == "tree" and patches.get("mode") == "040000":
        paths.extend("debian/patches/" + name for name, value in pinned._tree(_sha(patches.get("sha"))).items()
                     if value.get("type") == "blob" and _path_ok("debian/patches/" + name))
    order = (*REQUIRED, "debian/install", "debian/copyright", "debian/patches/series")
    paths.sort(key=lambda path: (order.index(path) if path in order else len(order), path))
    files, omitted = [], list(paths[24:])
    for path in paths[:24]:
        _check(cancelled)
        try:
            value, mode = pinned.read(path)
            if value is not None:
                files.append(DraftFile(path, value, value, mode))
            else:
                omitted.append(path)
        except (PackageSetupValidation, UnicodeError, ValueError):
            omitted.append(path)
    if not files:
        raise PackageSetupValidation("Keine unterstützten Debian-Textdateien im Quellstand gefunden.")
    return DebianEditorSource(fresh, metadata["node_id"], pinned.root, tuple(files), tuple(omitted))


def _new_editor_patch(path, snapshot, edits):
    prefix = "debian/patches/"
    if not path.startswith(prefix) or not valid_patch_name(path[len(prefix):]):
        return False
    if not path.endswith((".patch", ".diff")):
        return False
    known = {f.path.casefold() for f in snapshot.files} | {p.casefold() for p in snapshot.omitted}
    if path.casefold() in known:
        return False
    name = path[len(prefix):]
    return any(f.path.startswith(prefix) and (f.path == prefix + "series" or f.path.endswith(".series"))
               and any(row[1] == name for row in series_rows(edits.get(f.path, f.before)))
               for f in snapshot.files)


def prepare_debian_editor(snapshot, edits, cancelled, *, getter=None, reviewer=None):
    """Fresh exact preimage review; use the same draft and commit contract as AI repairs."""
    from .package_refresh import _package_github_get, review_recipe, PackagingRepair
    from .project_assistant import PackagingSource
    from .chain_execution import _owner
    getter, reviewer = getter or _package_github_get, reviewer or review_recipe
    fresh, metadata, pinned = _editor_source(snapshot.target, cancelled, getter, reviewer)
    if metadata["node_id"] != snapshot.repo_id or pinned.root != snapshot.tree:
        raise RecipeChanged("Geprüfter Quellbaum geändert.")
    original = {f.path: f for f in snapshot.files}
    if not edits or len(edits) > 24 or len(dict(edits)) != len(edits):
        raise PackageSetupValidation("Keine oder mehrdeutige Dateiänderungen.")
    changed = {}
    edits_by_path = dict(edits)
    if len({path.casefold() for path in edits_by_path}) != len(edits):
        raise PackageSetupValidation("Mehrdeutige Groß-/Kleinschreibung im Entwurf.")
    for path, after in edits:
        _check(cancelled)
        old = original.get(path)
        new_patch = old is None and _new_editor_patch(path, snapshot, edits_by_path)
        if ((old is None and not new_patch) or not _path_ok(path) or not isinstance(after, str)
                or not after or "\x00" in after or "\r" in after or len(after.encode("utf-8")) > 65536):
            raise PackageSetupValidation("Nicht unterstützte Dateiänderung: " + path)
        before, mode = pinned.read(path)
        if new_patch:
            if (before, mode) != (None, None):
                raise RecipeChanged("Patch-Datei existiert bereits: " + path)
            mode = "100644"
        elif (before, mode) != (old.before, old.mode):
            raise RecipeChanged("Datei geändert: " + path)
        if before != after:
            changed[path] = DraftFile(path, before, after, mode)
    source = PackagingSource(fresh.github, fresh.branch, fresh.github_sha, "", "", ())
    repo_id, tree, changes, diff, _ = _finalize_files(source, metadata, pinned, changed, preserve_modes=True)
    from .quilt_review import review_quilt
    evidence = review_quilt(pinned, changed, cancelled)
    draft = PackagingDraft(fresh.github, fresh.branch, fresh.github_sha, repo_id, tree, changes, diff, (), None,
                           quilt_evidence=evidence)
    return PackagingRepair(fresh.github, fresh.branch, fresh.github_sha, fresh.github_sha, "", "", diff, repo_id,
        lp_repository=fresh.repository, recipe=fresh.recipe, recipe_owner=_owner(fresh.recipe),
        recipe_text=fresh.text, import_link=fresh.import_link, archive=fresh.archive, series=fresh.series, draft=draft)


def adoption_version(donor, versions, requested="") :
    """Increase the observed maximum without claiming a different upstream release."""
    from functools import cmp_to_key
    from .build_management import compare_debian_versions, _version_parts
    candidates = (donor, *versions)
    highest = max(candidates, key=cmp_to_key(compare_debian_versions))
    if requested:
        _version_parts(requested)
        if any(compare_debian_versions(requested, value) <= 0 for value in candidates):
            raise PackageSetupValidation("Gewählte Version muss höher als alle beobachteten Versionen sein.")
        return requested
    if _version_parts(highest)[:2] != _version_parts(donor)[:2]:
        raise PackageSetupValidation("Eine andere Upstream-Version ist bereits veröffentlicht. Passende Paketierung auswählen.")
    suffix = re.search(r"\+lpdesktop([0-9]+)$", highest)
    proposal = (highest[:suffix.start()] + "+lpdesktop" + str(int(suffix.group(1)) + 1)
                if suffix else highest + "+lpdesktop1")
    if any(compare_debian_versions(proposal, value) <= 0 for value in candidates):
        raise PackageSetupValidation("Keine höhere Debian-Version bestätigt.")
    return proposal


def adoption_changelog(original, package, version, candidate, author, distribution, now=None):
    from datetime import datetime, timezone
    from email.utils import format_datetime
    if not re.fullmatch(r"[^<>\r\n]+ <[^<>\s@]+@[^<>\s@]+>", author):
        raise PackageSetupValidation("Changelog-Autor als Name <E-Mail> angeben.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", distribution):
        raise PackageSetupValidation("Ubuntu-Serie nicht bestätigt.")
    date = format_datetime(now or datetime.now(timezone.utc))
    return (f"{package} ({version}) {distribution}; urgency=medium\n\n"
            f"  * Adopt Debian packaging from {candidate.archive} ({candidate.version}).\n"
            "  * Build using the selected GitHub source.\n\n"
            f" -- {author}  {date}\n\n" + original)


def prepare_adoption(account, source, request, candidate, author, cancelled, *, getter=None, requested_version="") :
    from .launchpad import public_session, _api_link
    from .publication_chain import reconstruct_published_source
    from .packaging_templates import adoption_versions
    from .quilt_review import review_quilt
    getter = getter or _github_get
    _check(cancelled)
    lp = public_session()
    record = lp.load(_api_link(candidate.link))
    if (record.self_link != candidate.link or record.archive_link != candidate.archive
            or record.source_package_name != candidate.name or record.source_package_version != candidate.version
            or record.distro_series_link != candidate.series or record.status != candidate.status
            or record.hasRestrictedFiles()):
        raise PackageSetupValidation("Ausgewählte öffentliche Quellpublikation nicht bestätigt.")
    snapshot = reconstruct_published_source(record, (), cancelled, collect_packaging=True)
    if snapshot is None or not snapshot.packaging_files:
        raise PackageSetupValidation("Kein vollständig lesbarer DSC-geprüfter Debian-Dateibaum.")
    base = _repo_path(source.github)
    metadata, _ = getter(base, cancelled)
    if (str(metadata.get("full_name", "")).casefold() != source.github.casefold()
            or metadata.get("private") is not False or metadata.get("archived") is not False or not metadata.get("node_id")):
        raise PackageSetupValidation("Öffentliche GitHub-Quelle nicht bestätigt.")
    pinned = PinnedTree(base, source.head, cancelled, getter)
    if any(name.casefold() == "debian" for name in pinned._tree(pinned.root)):
        raise PackageSetupValidation("debian/ ist bereits vorhanden. Bestehenden Editor verwenden.")
    raw = {path: (value, mode) for path, value, mode in snapshot.packaging_files}
    required = (*REQUIRED, "debian/copyright")
    if any(not raw.get(path, ("", ""))[0] for path in required):
        raise PackageSetupValidation("Paketierung unvollständig (Control, Rules, Changelog oder Lizenz fehlt).")
    versions, notes = adoption_versions(lp, request[5], candidate.name, request[6], cancelled)
    version = adoption_version(candidate.version, versions, requested_version)
    distribution = str(request[6][0]).rsplit("/", 1)[-1]
    old, mode = raw["debian/changelog"]
    raw["debian/changelog"] = (adoption_changelog(old, candidate.name, version, candidate, author, distribution), mode)
    # The recipe builder generates this provenance file for the new source.
    raw.pop("debian/git-build-recipe.manifest", None)
    changed = {}
    for path, (value, mode) in raw.items():
        _check(cancelled)
        if not _path_ok(path) or len(value.encode("utf-8")) > 65536:
            raise PackageSetupValidation("Nicht unterstützte Debian-Datei: " + path)
        if path.casefold() in {key.casefold() for key in changed}:
            raise PackageSetupValidation("Mehrdeutige Debian-Dateipfade.")
        changed[path] = DraftFile(path, None, value, mode)
    repo_id, tree, changes, diff, projected = _finalize_files(source, metadata, pinned, changed, preserve_modes=True)
    if projected.package != candidate.name or projected.version != version:
        raise PackageSetupValidation("Übernommene Paketidentität stimmt nicht.")
    evidence = review_quilt(pinned, changed, cancelled)
    args = list(request[:9])
    args[1] = source.branch
    args[2] = version + "+{revtime}"
    setup = review_package_setup(account, *args, cancelled, prepared_source=projected)
    draft = PackagingDraft(source.github, source.branch, source.head, repo_id, tree, changes, diff, tuple(args), setup,
                           quilt_evidence=evidence)
    return draft, notes


def revise_adoption(draft, path, text, cancelled, *, getter=None):
    """Review one explicit edit in the uncommitted adopted tree."""
    from .quilt_review import review_quilt
    getter = getter or _github_get
    if not draft.setup or not draft.request or any(item.before is not None for item in draft.files):
        raise PackageSetupValidation("Kein übernommener Paketierungsentwurf.")
    files = {item.path: item for item in draft.files}
    if (path not in files or not path.startswith("debian/patches/") or not text
            or "\x00" in text or "\r" in text or len(text.encode("utf-8")) > 65536):
        raise PackageSetupValidation("Nicht unterstützte Patch-Änderung.")
    base = _repo_path(draft.repository)
    metadata, _ = getter(base, cancelled)
    branch, _ = getter(base + "/branches/" + quote(draft.branch, safe=""), cancelled)
    if (metadata.get("node_id") != draft.repo_id or metadata.get("private") is not False
            or metadata.get("archived") is not False or branch.get("name") != draft.branch
            or (branch.get("commit") or {}).get("sha") != draft.head):
        raise RecipeChanged("Quellbranch wurde geändert.")
    pinned = PinnedTree(base, draft.head, cancelled, getter)
    if pinned.root != draft.tree:
        raise RecipeChanged()
    files[path] = replace(files[path], after=text)
    _, _, changes, diff, _ = _finalize_files(draft.setup.source, metadata, pinned, files, preserve_modes=True)
    return replace(draft, files=changes, diff=diff, quilt_evidence=review_quilt(pinned, files, cancelled))


def commit_setup_draft(actor, account, draft, cancelled):
    from .git_discovery import commit_packaging_draft
    if draft.setup.account != account or draft.setup.source.github != draft.repository:
        raise ValueError("Paketierungsentwurf gehört nicht zu diesem Konto.")
    sha = commit_packaging_draft(actor, draft, cancelled)
    try:
        setup = review_package_setup(account, *draft.request, cancelled)
        if setup.source.head != sha:
            raise ValueError("GitHub-Branch wurde nach dem Commit geändert.")
        return sha, setup, ""
    except Cancelled:
        raise
    except Exception as exc:
        from .application import error_summary
        return sha, None, error_summary(exc)


def prepare_draft(account, source, result, request, cancelled):
    if not result.proposal_patch:
        return None, ""
    try:
        repo_id, tree, changes, diff, projected = prepare_files(source, result.proposal_patch, cancelled)
        args = list(request[:9])
        args[1] = source.branch
        setup = review_package_setup(account, *args, cancelled, prepared_source=projected)
        return PackagingDraft(source.github, source.branch, source.head, repo_id, tree,
                              changes, diff, tuple(args), setup), ""
    except Cancelled:
        raise
    except (PackageSetupValidation, SourcePatchUnsupported) as exc:
        return None, str(exc)
    except Exception as exc:
        return None, "KI-Entwurf konnte nicht gegen GitHub/Launchpad geprüft werden (" + type(exc).__name__ + ")."
