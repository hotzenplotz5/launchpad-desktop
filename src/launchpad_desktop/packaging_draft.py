"""Exact read-only preparation of Debian packaging drafts."""
from base64 import b64decode
from dataclasses import dataclass, replace
from difflib import unified_diff
from hashlib import sha1, sha256
import posixpath
import re
from urllib.parse import quote

from .git_discovery import _github_get, _repo_path
from .launchpad import Cancelled, RecipeChanged, DetailRow
from .project_assistant import PackageSetupValidation, packaging_identity, review_package_setup
from .source_patches import parse_unified_patch, _apply_hunks, SourcePatchUnsupported
from .quilt_series import valid_patch_name, series_rows

SHA = re.compile(r"[a-f0-9]{40}")
REQUIRED = ("debian/control", "debian/changelog", "debian/rules")


@dataclass(frozen=True)
class DraftFile:
    path: str
    before: str | bytes | None
    after: str | bytes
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
    sync_source: tuple = ()
    sync_target: str = ""
    sync_series: tuple = ()
    sync_version: str = ""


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


def packaging_text(value, mode):
    return isinstance(value, str) and mode in ("100644", "100755")


def packaging_payload_valid(path, value, mode):
    """Bounded literal packaging entry; no link resolution or file execution."""
    if not _path_ok(path):
        return False
    if mode == "120000":
        if (not isinstance(value, str) or not value or value.startswith("/")
                or "\\" in value or re.match(r"^[A-Za-z]:", value)
                or any(ord(c) < 32 or ord(c) == 127 for c in value)):
            return False
        target = posixpath.normpath(posixpath.join(posixpath.dirname(path), value))
        if (target == ".." or target.startswith("../")
                or any(p.casefold() in (".git", ".github", ".pc") for p in target.split("/"))):
            return False
    elif mode in ("100644", "100755"):
        if isinstance(value, bytes):
            return len(value) <= 65536
        if not isinstance(value, str) or "\x00" in value or "\r" in value:
            return False
    else:
        return False
    try:
        return len(value.encode("utf-8")) <= 65536
    except UnicodeError:
        return False


def packaging_payload(raw, mode, path):
    try:
        value = raw.decode("utf-8")
    except UnicodeError:
        value = raw
    if mode != "120000" and isinstance(value, str) and ("\x00" in value or "\r" in value):
        value = raw
    if not packaging_payload_valid(path, value, mode):
        raise PackageSetupValidation("Nicht unterstützte Debian-Datei: " + path)
    return value


def packaging_entry_diff(before, after, *, fromfile, tofile, before_mode="", after_mode=""):
    if isinstance(before, bytes) or isinstance(after, bytes) or "120000" in (before_mode, after_mode):
        def describe(value, mode):
            if value is None:
                return "nicht vorhanden"
            if mode == "120000":
                return "Symbolischer Link → " + repr(value)
            raw = value if isinstance(value, bytes) else value.encode("utf-8")
            return ("Binärdatei" if isinstance(value, bytes) else "Textdatei") + \
                " · " + str(len(raw)) + " Bytes · SHA-256 " + sha256(raw).hexdigest()
        return "--- " + fromfile + "\n+++ " + tofile + "\n- " + describe(before, before_mode) + \
            "\n+ " + describe(after, after_mode) + "\n"
    return "".join(unified_diff((before or "").splitlines(keepends=True),
                                (after or "").splitlines(keepends=True),
                                fromfile=fromfile, tofile=tofile))


def sync_text_editable(item):
    return (packaging_text(*item.new)
            and (item.local[0] is None or packaging_text(*item.local)))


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

    def read(self, path, *, extra_read_paths=(), allow_packaging_entries=False):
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
            modes = ("100644", "100755", "120000") if allow_packaging_entries else ("100644", "100755")
            if item.get("type") != "blob" or mode not in modes:
                raise PackageSetupValidation("Keine reguläre Textdatei: " + path)
            sha = _sha(item.get("sha"))
            blob, _ = self.getter(self.base + "/git/blobs/" + sha, self.cancelled)
            if (blob.get("sha") != sha or blob.get("encoding") != "base64"
                    or not isinstance(blob.get("size"), int) or not 0 <= blob["size"] <= 65536):
                raise PackageSetupValidation("Datei nicht als kleiner Text bestätigt: " + path)
            raw = b64decode("".join(blob["content"].split()), validate=True)
            if len(raw) != blob["size"] or _blob_hash(raw) != sha:
                raise PackageSetupValidation("GitHub-Dateiprüfsumme stimmt nicht: " + path)
            if allow_packaging_entries:
                return packaging_payload(raw, mode, path), mode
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
        if not value or not packaging_text(value, mode):
            raise PackageSetupValidation("Debian-Entwurf benötigt reguläre Textdatei: " + path)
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
            packaging_entry_diff(item.before, item.after,
                fromfile="/dev/null" if item.before is None else "a/" + item.path,
                tofile="b/" + item.path, after_mode=item.mode))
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


def editor_metadata_facts(files):
    """Common presentation facts; declarations only, never dependency resolution."""
    result = editor_package_metadata(files)
    if result is None:
        return None
    source, binaries, version = result
    facts = [("Source", source["source"]), ("Changelog-Version", version or "—")]
    for field in ("maintainer", "uploaders", "homepage", "section", "priority", "standards-version"):
        if source.get(field):
            facts.append((field.title(), source[field]))
    for binary in binaries:
        facts.append(("Package", binary["package"]))
        for field in ("architecture", "section", "priority"):
            if binary.get(field):
                facts.append((field.title(), binary[field]))
    groups = ((source["source"], source, ("build-depends", "build-depends-arch",
                "build-depends-indep", "build-conflicts", "build-conflicts-arch", "build-conflicts-indep")),)
    groups += tuple((row["package"], row, ("pre-depends", "depends", "recommends",
                    "suggests", "enhances", "breaks", "conflicts", "provides", "replaces"))
                    for row in binaries)
    dependencies = []
    for name, fields, keys in groups:
        present = tuple((key.title(), fields[key]) for key in keys if fields.get(key))
        if present:
            dependencies.append((name, present))
    return tuple(facts), tuple(dependencies)


def editor_local_diff(path, before, after):
    """Bounded local preview, separate from the verified remote draft."""
    old, new = before or "", after or ""
    if old == new:
        return ""
    if len(old) + len(new) > 160000 or old.count("\n") + new.count("\n") > 2400:
        return None
    return "".join(unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                fromfile="a/" + path if before is not None else "/dev/null", tofile="b/" + path))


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
    # Inspect only the selected Debian subtree, breadth-first and bounded.
    # Keep the existing 24-blob read budget and report unvisited directories.
    pending = [("debian", _sha(entry.get("sha")))]
    paths, omitted = [], []
    preferred_dirs = ("debian/patches", "debian/source", "debian/tests", "debian/upstream")
    for _ in range(12):
        if not pending:
            break
        _check(cancelled)
        parent, tree = pending.pop(0)
        children = []
        for name, value in sorted(pinned._tree(tree).items()):
            path = parent + "/" + name
            if "/" in name or not _path_ok(path):
                omitted.append(path)
                continue
            if value.get("type") == "tree" and value.get("mode") == "040000":
                children.append((path, _sha(value.get("sha"))))
            elif value.get("type") == "blob" and value.get("mode") != "120000":
                paths.append(path)
            else:
                omitted.append(path)
        children.sort(key=lambda child: (preferred_dirs.index(child[0])
                                        if child[0] in preferred_dirs else len(preferred_dirs), child[0]))
        pending.extend(children)
    omitted.extend(path + "/" for path, _ in pending)
    order = (*REQUIRED, "debian/install", "debian/copyright", "debian/patches/series",
             "debian/source/format", "debian/source/options", "debian/tests/control",
             "debian/upstream/metadata")
    paths.sort(key=lambda path: (order.index(path) if path in order else len(order), path))
    files = []
    omitted.extend(paths[24:])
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


def adoption_version(donor, versions, requested=""):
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
    provenance = getattr(candidate, "link", "")
    return (f"{package} ({version}) {distribution}; urgency=medium\n\n"
            f"  * Adopt Debian packaging from {candidate.archive} ({candidate.version}).\n"
            + (f"  * Packaging source publication: {provenance}\n" if provenance else "")
            + "  * Build using the selected GitHub source.\n\n"
            f" -- {author}  {date}\n\n" + original)


def prepare_adoption(account, source, request, candidate, author, cancelled, *, getter=None, requested_version=""):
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
    destination = source.packaging_github or source.github
    destination_branch = source.packaging_branch or source.branch
    destination_head = source.packaging_head or source.head
    base = _repo_path(destination)
    metadata, _ = getter(base, cancelled)
    if (str(metadata.get("full_name", "")).casefold() != destination.casefold()
            or metadata.get("private") is not False or metadata.get("archived") is not False or not metadata.get("node_id")):
        raise PackageSetupValidation("Öffentliches Packaging-Repository nicht bestätigt.")
    pinned = PinnedTree(base, destination_head, cancelled, getter)
    if any(name.casefold() == "debian" for name in pinned._tree(pinned.root)):
        raise PackageSetupValidation("debian/ ist bereits vorhanden. Bestehenden Editor verwenden.")
    raw = {path: (value, mode) for path, value, mode in snapshot.packaging_files}
    required = (*REQUIRED, "debian/copyright")
    if any(not raw.get(path, ("", ""))[0] or not packaging_text(*raw.get(path, ("", "")))
           for path in required):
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
        if not packaging_payload_valid(path, value, mode):
            raise PackageSetupValidation("Nicht unterstützte Debian-Datei: " + path)
        if path.casefold() in {key.casefold() for key in changed}:
            raise PackageSetupValidation("Mehrdeutige Debian-Dateipfade.")
        changed[path] = DraftFile(path, None, value, mode)
    repo_id, tree, changes, diff, projected = _finalize_files(source, metadata, pinned, changed, preserve_modes=True)
    if projected.package != candidate.name or projected.version != version:
        raise PackageSetupValidation("Übernommene Paketidentität stimmt nicht.")
    source_tree = PinnedTree(_repo_path(source.github), source.head, cancelled, getter) if source.packaging_github else pinned
    evidence = review_quilt(source_tree, changed, cancelled,
                            packaging=pinned if source.packaging_github else None)
    args = list(request[:9])
    args[1] = source.branch
    args[2] = version + "+{revtime}"
    packaging = request[9] if len(request) > 9 else None
    setup = review_package_setup(account, *args, cancelled, prepared_source=projected, packaging=packaging)
    if packaging and any(packaging):
        args.append(packaging)
    draft = PackagingDraft(destination, destination_branch, destination_head, repo_id, tree, changes, diff, tuple(args), setup,
                           quilt_evidence=evidence)
    return draft, notes


def revise_adoption(draft, path, text, cancelled, *, getter=None):
    """Review one explicit edit in the uncommitted adopted tree."""
    from .quilt_review import review_quilt
    getter = getter or _github_get
    if not draft.setup or not draft.request or any(item.before is not None for item in draft.files):
        raise PackageSetupValidation("Kein übernommener Paketierungsentwurf.")
    files = {item.path: item for item in draft.files}
    if (path not in files or not packaging_text(files[path].after, files[path].mode)
            or not path.startswith("debian/patches/") or not isinstance(text, str) or not text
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
    source = draft.setup.source
    source_tree = PinnedTree(_repo_path(source.github), source.head, cancelled, getter) if source.packaging_github else pinned
    return replace(draft, files=changes, diff=diff, quilt_evidence=review_quilt(
        source_tree, files, cancelled, packaging=pinned if source.packaging_github else None))


def commit_setup_draft(actor, account, draft, cancelled):
    from .git_discovery import commit_packaging_draft
    source = draft.setup.source
    if (draft.setup.account != account or (source.packaging_github or source.github) != draft.repository
            or (source.packaging_branch or source.branch) != draft.branch
            or (source.packaging_head or source.head) != draft.head):
        raise ValueError("Paketierungsentwurf gehört nicht zu diesem Konto oder Quellstand.")
    if source.packaging_github:
        ref, _ = _github_get(_repo_path(source.github) + "/branches/" + quote(source.branch, safe=""), cancelled)
        if ref.get("name") != source.branch or (ref.get("commit") or {}).get("sha") != source.head:
            raise RecipeChanged("Quellbranch wurde geändert.")
    sha = commit_packaging_draft(actor, draft, cancelled)
    try:
        setup = review_package_setup(account, *draft.request[:9], cancelled,
                                     packaging=draft.request[9] if len(draft.request) > 9 else None)
        if ((setup.source.packaging_head or setup.source.head) != sha
                or (source.packaging_github and setup.source.head != source.head)):
            raise ValueError("GitHub-Branch wurde nach dem Commit geändert.")
        return sha, setup, ""
    except Cancelled:
        raise
    except Exception as exc:
        from .application import error_summary
        return sha, None, error_summary(exc)


def packaging_sync_state(old, local, new):
    """Compare complete text and Git modes; never infer permission to delete."""
    if local == new:
        return "identical"
    if old == new:
        return "local-only"
    if local == old:
        return "donor-delete" if new == (None, None) else "donor-update"
    return "conflict"


@dataclass(frozen=True)
class SyncFile:
    path: str
    old: tuple
    local: tuple
    new: tuple
    state: str


@dataclass(frozen=True)
class SyncReview:
    repository: str
    branch: str
    head: str
    repo_id: str
    tree: str
    package: str
    version: str
    candidate: object
    files: tuple[SyncFile, ...]
    report: str
    source_context: tuple = ()


def compare_adoption(repository, branch, old_link, new_link, cancelled, *, getter=None, source_context=()):
    """Read-only three-way comparison against two exact published source trees."""
    from .launchpad import public_session, _api_link
    from .publication_chain import reconstruct_published_source
    from .build_management import compare_debian_versions
    getter = getter or _github_get
    base = _repo_path(repository)
    metadata, _ = getter(base, cancelled)
    if (str(metadata.get("full_name", "")).casefold() != repository.casefold()
            or metadata.get("private") is not False or metadata.get("archived") is not False):
        raise PackageSetupValidation("Öffentliche GitHub-Quelle nicht bestätigt.")
    ref, _ = getter(base + "/branches/" + quote(branch, safe=""), cancelled)
    if ref.get("name") != branch:
        raise RecipeChanged("Branch nicht bestätigt.")
    head = _sha((ref.get("commit") or {}).get("sha"))
    pinned = PinnedTree(base, head, cancelled, getter)
    changelog, _ = pinned.read("debian/changelog")
    if not changelog:
        raise PackageSetupValidation("Kein vorhandenes Debian-Changelog.")
    if not old_link:
        match = re.search(r"^  \* Packaging source publication: (\S+)$", changelog, re.MULTILINE)
        old_link = match.group(1) if match else ""
    def source_link(link):
        canonical = _api_link(link)
        if not re.fullmatch(r"https://api\.launchpad\.net/devel/(?:~[A-Za-z0-9.+-]+/\+archive/ubuntu/[A-Za-z0-9.+-]+|ubuntu/\+archive/primary)/\+sourcepub/[0-9]+", canonical):
            raise PackageSetupValidation("Exakte Launchpad-Quellpublikationsreferenz erforderlich.")
        return canonical
    from functools import cmp_to_key
    from .packaging_templates import TemplateCandidate
    old_link = source_link(old_link)
    lp = public_session()
    old_record = lp.load(old_link)
    if old_record.self_link != old_link or old_record.hasRestrictedFiles():
        raise PackageSetupValidation("Bisherige öffentliche Quellpublikation nicht bestätigt.")
    discovery_note = ""
    if not new_link:
        archive = lp.load(old_record.archive_link)
        if archive.self_link != old_record.archive_link or getattr(archive, "private", True) is not False:
            raise PackageSetupValidation("Fremdarchiv nicht öffentlich bestätigt.")
        rows = archive.getPublishedSources(source_name=old_record.source_package_name, exact_match=True, status="Published")[:51]
        if len(rows) > 50:
            discovery_note = "Weitere Fremdpublikationen nicht geprüft (50er-Grenze)."
        candidates = [r for r in rows[:50] if r.archive_link == old_record.archive_link
                      and r.source_package_name == old_record.source_package_name and r.status == "Published"
                      and r.distro_series_link == old_record.distro_series_link
                      and compare_debian_versions(r.source_package_version, old_record.source_package_version) > 0]
        if not candidates:
            raise PackageSetupValidation("Keine neuere Veröffentlichung in den geprüften Fremdpublikationen gefunden. " + discovery_note)
        latest = max(candidates, key=cmp_to_key(lambda a, b: compare_debian_versions(a.source_package_version, b.source_package_version)))
        new_link = latest.self_link
    new_link = source_link(new_link)
    new_record = lp.load(new_link)
    if (old_record.self_link != old_link or new_record.self_link != new_link
            or old_record.archive_link != new_record.archive_link
            or old_record.source_package_name != new_record.source_package_name
            or old_record.distro_series_link != new_record.distro_series_link
            or old_record.hasRestrictedFiles() or new_record.hasRestrictedFiles()
            or compare_debian_versions(new_record.source_package_version, old_record.source_package_version) <= 0):
        raise PackageSetupValidation("Keine neuere öffentliche Publikation derselben Paketierung bestätigt.")
    control, _ = pinned.read("debian/control")
    issues = []
    package, local_version = packaging_identity({"control": control or "", "changelog": changelog}, issues)
    if issues or package != old_record.source_package_name:
        raise PackageSetupValidation("Lokale Paketidentität weicht von der Vorlage ab.")
    def snapshot(record):
        value = reconstruct_published_source(record, (), cancelled, collect_packaging=True)
        if value is None or not value.packaging_files:
            raise PackageSetupValidation("Kein DSC-geprüfter Debian-Dateibaum.")
        return {p: (text, mode) for p, text, mode in value.packaging_files
                if p != "debian/git-build-recipe.manifest"}
    old, new = snapshot(old_record), snapshot(new_record)
    absent = (None, None)
    labels = {"identical": "Unverändert / bereits übernommen", "local-only": "Eigene Änderung behalten",
              "donor-update": "Neue Fremdänderung übernehmbar", "donor-delete": "Fremddatei entfernt – separat entscheiden",
              "conflict": "Konflikt – eigene und fremde Änderungen prüfen"}
    source_snapshot = ()
    if source_context and tuple(source_context) != (repository, branch):
        source_repo, source_branch = source_context
        source_base = _repo_path(source_repo)
        source_meta, _ = getter(source_base, cancelled)
        source_ref, _ = getter(source_base + "/branches/" + quote(source_branch, safe=""), cancelled)
        if (str(source_meta.get("full_name", "")).casefold() != source_repo.casefold()
                or source_meta.get("private") is not False or source_meta.get("archived") is not False
                or source_ref.get("name") != source_branch):
            raise PackageSetupValidation("Separater Quellbranch nicht bestätigt.")
        source_snapshot = (source_repo, source_branch, _sha((source_ref.get("commit") or {}).get("sha")))
    files = []
    lines = [repository + " · " + branch + " @ " + head,
             "Basis: " + old_link + " · " + old_record.source_package_version,
             "Neu: " + new_link + " · " + new_record.source_package_version,
             discovery_note, "Nur Vergleich; keine Dateien geändert. Eigene zusätzliche Dateien bleiben erhalten.\n"]
    for path in sorted(set(old) | set(new)):
        _check(cancelled)
        try:
            local = pinned.read(path, allow_packaging_entries=True)
        except (PackageSetupValidation, UnicodeError, ValueError) as exc:
            lines.append(path + " · nicht eindeutig prüfbar: " + str(exc))
            continue
        before, after = old.get(path, absent), new.get(path, absent)
        state = packaging_sync_state(before, local, after)
        files.append(SyncFile(path, before, local, after, state))
        if path == "debian/changelog" and state != "identical":
            lines.append(path + " · Historie zusammenführen, nicht ersetzen")
        else:
            lines.append(path + " · " + labels[state])
        if state in ("donor-update", "conflict", "donor-delete"):
            for title, left, right in (("Fremdänderung", before, after), ("Eigene Änderung", before, local)):
                if left == right:
                    continue
                diff = packaging_entry_diff(left[0], right[0], fromfile=title + "/alt",
                                            tofile=title + "/neu", before_mode=left[1], after_mode=right[1])
                lines.append(title + " · Modi: " + str(left[1]) + " → " + str(right[1]) + "\n" + diff[:6000] + ("\nDiff gekürzt." if len(diff) > 6000 else ""))
    candidate = TemplateCandidate(package, new_record.source_package_version, new_record.archive_link,
                                  new_record.distro_series_link, new_link, new_record.status)
    return SyncReview(repository, branch, head, metadata["node_id"], pinned.root, package, local_version,
                      candidate, tuple(files), "\n".join(lines), source_snapshot)


def merge_adoption_history(local, incoming, package):
    """Preserve existing entries, add unseen donor versions, and keep local on same-version differences."""
    from functools import cmp_to_key
    from .build_management import compare_debian_versions
    pattern = re.compile(r"^" + re.escape(package) + r" \(([^()\s]+)\)[ \t]+\S+;", re.MULTILINE)
    def entries(text):
        matches = list(pattern.finditer(text))
        if not matches or text[:matches[0].start()].strip():
            raise PackageSetupValidation("Changelog-Historie nicht eindeutig lesbar.")
        return [(m.group(1), text[m.start():matches[i+1].start() if i+1 < len(matches) else len(text)])
                for i, m in enumerate(matches)]
    old = entries(local)
    merged = list(old)
    notes = []
    for version, stanza in entries(incoming):
        equal = [s for v, s in merged if compare_debian_versions(v, version) == 0]
        if equal:
            if not any(s.strip() == stanza.strip() for s in equal):
                notes.append("Changelog " + version + ": lokale Fassung beibehalten; Fremdfassung abweichend.")
            continue
        index = next((i for i, (v, _) in enumerate(merged) if compare_debian_versions(version, v) > 0), len(merged))
        merged.insert(index, (version, stanza))
    return "\n\n".join(s.rstrip("\n") for _, s in merged) + "\n", tuple(notes)


def prepare_sync_draft(review, selected, edits, author, requested_version, target, series, cancelled, *, getter=None):
    from .launchpad import public_session
    from .packaging_templates import adoption_versions
    from .project_assistant import PackagingSource
    from .quilt_review import review_quilt
    getter = getter or _github_get
    if not target or not series:
        raise PackageSetupValidation("Ziel-PPA und Ubuntu-Serien für Versionsprüfung auswählen.")
    base = _repo_path(review.repository)
    metadata, _ = getter(base, cancelled)
    ref, _ = getter(base + "/branches/" + quote(review.branch, safe=""), cancelled)
    if (metadata.get("node_id") != review.repo_id or metadata.get("private") is not False
            or metadata.get("archived") is not False or ref.get("name") != review.branch
            or (ref.get("commit") or {}).get("sha") != review.head):
        raise RecipeChanged("Packaging-Branch wurde geändert. Vergleich erneut öffnen.")
    pinned = PinnedTree(base, review.head, cancelled, getter)
    if pinned.root != review.tree:
        raise RecipeChanged()
    files = {f.path: f for f in review.files}
    chosen = set(selected)
    overrides = dict(edits)
    if any(p not in files or p == "debian/changelog" or files[p].new[0] is None
           or files[p].state not in ("donor-update", "conflict") for p in chosen | overrides.keys()):
        raise PackageSetupValidation("Dateiauswahl stimmt nicht mit dem Vergleich überein.")
    changed = {}
    for path in sorted(chosen | overrides.keys()):
        _check(cancelled)
        item = files[path]
        if pinned.read(path, allow_packaging_entries=True) != item.local:
            raise RecipeChanged("Datei geändert: " + path)
        if path not in chosen and (not sync_text_editable(item) or not isinstance(overrides[path], str)):
            raise PackageSetupValidation("Binärdatei oder Link kann nicht als Text zusammengeführt werden: " + path)
        text = item.new[0] if path in chosen else overrides[path]
        mode = item.new[1] if path in chosen else item.local[1] or item.new[1]
        if not packaging_payload_valid(path, text, mode):
            raise PackageSetupValidation("Nicht unterstützte Dateiänderung: " + path)
        if (text, mode) != item.local:
            changed[path] = DraftFile(path, item.local[0], text, mode)
    item = files.get("debian/changelog")
    if (not item or not packaging_text(*item.local) or not packaging_text(*item.new)
            or not item.local[0] or not item.new[0] or pinned.read(item.path) != item.local):
        raise PackageSetupValidation("Changelog nicht bestätigt.")
    history, history_notes = merge_adoption_history(item.local[0], item.new[0], review.package)
    versions, notes = adoption_versions(public_session(), target, review.package, series, cancelled)
    version = adoption_version(review.candidate.version, (*versions, review.version), requested_version)
    log = adoption_changelog(history, review.package, version, review.candidate, author, str(series[0]).rsplit("/", 1)[-1])
    if len(log.encode("utf-8")) > 65536:
        raise PackageSetupValidation("Zusammengeführtes Changelog überschreitet das Textlimit.")
    changed[item.path] = DraftFile(item.path, item.local[0], log, item.local[1])
    source = PackagingSource(review.repository, review.branch, review.head, review.package, review.version, ())
    repo_id, tree, changes, diff, projected = _finalize_files(source, metadata, pinned, changed, preserve_modes=True)
    if projected.package != review.package or projected.version != version:
        raise PackageSetupValidation("Synchronisierte Paketidentität stimmt nicht.")
    source_tree = pinned
    if review.source_context:
        repo, branch, head = review.source_context
        source_base = _repo_path(repo)
        ref, _ = getter(source_base + "/branches/" + quote(branch, safe=""), cancelled)
        if ref.get("name") != branch or (ref.get("commit") or {}).get("sha") != head:
            raise RecipeChanged("Separater Quellbranch wurde geändert.")
        source_tree = PinnedTree(source_base, head, cancelled, getter)
    quilt = review_quilt(source_tree, changed, cancelled, full=True,
                         packaging=pinned if review.source_context else None)
    return PackagingDraft(review.repository, review.branch, review.head, repo_id, tree, changes, diff, (), None,
                          quilt_evidence=(*notes, *history_notes, *quilt), sync_source=review.source_context,
                          sync_target=target, sync_series=tuple(series), sync_version=version)


def commit_sync_draft(actor, draft, cancelled, *, account="", cache=None):
    from .git_discovery import commit_packaging_draft
    if draft.setup is not None or not draft.files or not any(f.path == "debian/changelog" for f in draft.files):
        raise PackageSetupValidation("Kein geprüfter Synchronisierungsentwurf.")
    if draft.sync_source:
        repo, branch, head = draft.sync_source
        ref, _ = _github_get(_repo_path(repo) + "/branches/" + quote(branch, safe=""), cancelled)
        if ref.get("name") != branch or (ref.get("commit") or {}).get("sha") != head:
            raise RecipeChanged("Separater Quellbranch wurde geändert.")
    sha = commit_packaging_draft(actor, draft, cancelled)
    if cache is not None and account:
        try:
            remember_sync_commit(account, actor, draft, sha, cache)
        except Exception as exc:
            raise PackageSetupValidation("GitHub-Commit " + sha + " bestätigt; lokaler Synchronisierungsbeleg konnte nicht gespeichert werden. Commit nicht erneut senden.") from exc
    return sha


def remember_sync_commit(account, actor, draft, sha, cache):
    """Only a confirmed source commit, not consent to recipe/import/build writes."""
    if not (account and actor and _sha(sha) and draft.sync_target and draft.sync_series
            and draft.sync_version and draft.setup is None):
        raise PackageSetupValidation("Synchronisierungsbeleg unvollständig.")
    plan = {"kind": "sync-commit", "account": account.casefold(), "actor": actor.casefold(),
            "commit": sha, "draft": {"repository": draft.repository, "branch": draft.branch,
            "sync_source": list(draft.sync_source), "sync_target": draft.sync_target,
            "sync_series": list(draft.sync_series), "sync_version": draft.sync_version}}
    job_id = sync_job_id(plan)
    cache.create_package_setup(account, job_id, plan, complete=True)
    return job_id


def sync_commit_context(account, job_id, record):
    plan = record["plan"]
    if (plan.get("kind") != "sync-commit" or plan.get("account") != account.casefold()
            or sync_job_id(plan) != job_id or not record.get("complete") or not plan.get("actor")):
        raise PackageSetupValidation("Synchronisierungsbeleg stimmt nicht mit seiner Identität überein.")
    fields = plan["draft"]
    sha = _sha(plan["commit"])
    if not sha:
        raise PackageSetupValidation("Synchronisierungscommit nicht bestätigt.")
    draft = PackagingDraft(fields["repository"], fields["branch"], sha, "", "", (), "", (), None,
                           sync_source=tuple(fields["sync_source"]), sync_target=fields["sync_target"],
                           sync_series=tuple(fields["sync_series"]), sync_version=fields["sync_version"])
    return draft, sha


def sync_commit_progress(account, job_id, record):
    from .project_assistant import PackageSetupProgress
    draft, sha = sync_commit_context(account, job_id, record)
    return PackageSetupProgress(job_id, "complete",
        "GitHub-Commit bestätigt; Rezept prüfen. Kein Import oder Build beauftragt.",
        (("sync-commit", "confirmed", "https://github.com/" + draft.repository + "/commit/" + sha),))


@dataclass(frozen=True)
class SyncImport:
    repository: str
    github: str
    branch: str
    expected: str
    imported: str = ""
    import_link: str = ""

    @property
    def github_sha(self):
        return self.expected

    @property
    def identity(self):
        return (self.repository, self.github.casefold(), self.branch, self.expected, self.import_link)

    @property
    def ready(self):
        return bool(self.expected and self.imported == self.expected)

    @property
    def summary(self):
        return (self.github + " · " + self.branch + "\n  GitHub: " + self.expected
                + "\n  Launchpad: " + (self.imported or "Nicht bestätigt")
                + (" · Import aktuell" if self.ready else " · Import prüfen"))


@dataclass(frozen=True)
class SyncBuildObservation:
    recipe: str
    series: str
    outcome: str
    link: str = ""
    state: str = ""
    details: object = None
    note: str = ""

    @property
    def failed(self):
        from .build_management import FAILED_BUILD_STATES
        return bool(self.details and self.details.state in FAILED_BUILD_STATES)

    @property
    def summary(self):
        return ("Build · " + self.series.rsplit("/", 1)[-1] + " · " + self.outcome
                + (" · " + self.state if self.state else "")
                + (" · " + self.link if self.link else "")
                + (" · " + self.note if self.note else ""))


@dataclass(frozen=True)
class SyncRecipeRow(DetailRow):
    previous_text: str = ""
    proposed_text: str = ""
    imports: tuple[SyncImport, ...] = ()
    selected_series: tuple[str, ...] = ()
    builds: tuple[SyncBuildObservation, ...] = ()

    @property
    def imports_ready(self):
        return bool(self.imports and all(item.ready for item in self.imports))


def sync_version_proposal(text, current_template, version):
    """Replace only the exact existing header token; unsupported headers stay manual."""
    from .build_management import _version_parts
    try:
        _version_parts(version)
    except (ValueError, TypeError):
        return ""
    if not text or not version or any(c.isspace() for c in version):
        return ""
    first, separator, rest = text.partition("\n")
    match = re.fullmatch(r"(# git-build-recipe format [0-9]+\.[0-9]+ deb-version )(\S+)([ \t\r]*)", first)
    if not match or match[2] != current_template:
        return ""
    proposed = match[1] + version + "+{revtime}" + match[3] + separator + rest
    return proposed if proposed != text else ""


def applicable_sync_version(row, details):
    """Never prefill a proposal over a recipe that changed after its review."""
    if (isinstance(row, SyncRecipeRow) and row.recipe_link == details.link
            and row.archive_link == details.current_target and row.previous_text == details.text):
        return row.proposed_text
    return ""


def _sync_import(repo, github, branch, expected, cancelled):
    _check(cancelled)
    try:
        ref = repo.getRefByPath(path="refs/heads/" + branch)
        value = str(getattr(ref, "commit_sha1", "") or "").lower()
        imported = value if SHA.fullmatch(value) else ""
    except Cancelled:
        raise
    except Exception:
        imported = ""
    _check(cancelled)
    return SyncImport(repo.self_link, github, branch, expected, imported, str(repo.code_import_link or ""))


def sync_recipe_matches(account, draft, sha, cancelled, *, getter=None, candidate=None, lp=None, cache=None):
    """Explicit, read-only follow-up: match the committed source and recipe scope."""
    from .launchpad import DetailPage, public_session, _api_link
    from .repository_links import account_recipe_matches, HEADERS
    from .package_refresh import recipe_branch, _resolve_packaging_component
    from .project_overview import github_source_name
    getter = getter or _github_get
    if not draft.sync_target or not draft.sync_series or not draft.sync_version or draft.setup is not None:
        raise PackageSetupValidation("Kein bestätigter Synchronisierungskontext.")
    sha = _sha(sha)
    source_repo, source_branch, source_head = draft.sync_source or (draft.repository, draft.branch, sha)
    for repo, branch, expected in dict.fromkeys(((draft.repository, draft.branch, sha),
                                                 (source_repo, source_branch, source_head))):
        _check(cancelled)
        ref, _ = getter(_repo_path(repo) + "/branches/" + quote(branch, safe=""), cancelled)
        if ref.get("name") != branch or (ref.get("commit") or {}).get("sha") != expected:
            raise RecipeChanged("Quell- oder Packaging-Branch wurde nach dem Commit geändert.")
    if candidate is None:
        candidates, complete, note = account_recipe_matches(account, source_repo, cancelled)
    else:
        candidates, complete, note = (candidate,), True, "Ausgewähltes Rezept erneut geprüft."
    lp = public_session() if lp is None else lp
    person = lp.people[account]
    rows = []
    skipped = 0
    observed_imports = {}
    def observe(repo, github, branch, expected):
        key = (repo.self_link, github, branch, expected)
        if key not in observed_imports:
            observed_imports[key] = _sync_import(repo, github, branch, expected, cancelled)
        return observed_imports[key]
    scoped = [row for row in candidates if row.archive_link == draft.sync_target]
    if len(scoped) > 8:
        note += " Weitere passende PPA-Kandidaten nicht geprüft (8er-Grenze)."
    for row in scoped[:8]:
        _check(cancelled)
        try:
            recipe = lp.load(_api_link(row.recipe_link))
            root = lp.load(_api_link(row.repository_link))
            if (recipe.self_link != row.recipe_link or recipe.owner_link != person.self_link
                    or root.self_link != row.repository_link or recipe.base_git_repository_link != root.self_link
                    or recipe.daily_build_archive_link != draft.sync_target or not root.code_import_link):
                continue
            entry = lp.load(_api_link(root.code_import_link))
            if (entry.self_link != root.code_import_link or entry.git_repository_link != root.self_link
                    or entry.review_status != "Reviewed"
                    or github_source_name(entry.url).casefold() != source_repo.casefold()
                    or recipe_branch(recipe.recipe_text, root) != source_branch):
                continue
            series = {str(getattr(item, "self_link", item)) for item in recipe.distroseries}
            if not set(draft.sync_series).issubset(series):
                continue
            packaging_repo = None
            if draft.sync_source:
                _, packaging_repo, component, branch = _resolve_packaging_component(lp, recipe, root, cancelled)
                if component.casefold() != draft.repository.casefold() or branch != draft.branch:
                    continue
            elif len([line for line in recipe.recipe_text.splitlines()
                      if line.strip() and not line.lstrip().startswith("#")]) != 1:
                continue
            imports = [observe(root, source_repo, source_branch, source_head)]
            if packaging_repo is not None:
                imports.append(observe(packaging_repo, draft.repository, draft.branch, sha))
            current = str(recipe.deb_version_template or "")
            proposal = sync_version_proposal(recipe.recipe_text, current, draft.sync_version)
            import_note = ("Import-Refs aktuell" if all(item.ready for item in imports)
                           else "Import-Refs noch nicht vollständig bestätigt")
            rows.append(SyncRecipeRow(
                (recipe.name, person.self_link, "Basis und Packaging bestätigt · " + import_note,
                 draft.sync_target, "Ja" if recipe.build_daily else "Nein", current),
                recipe_link=row.recipe_link, repository_link=root.self_link, archive_link=draft.sync_target,
                previous_text=recipe.recipe_text, proposed_text=proposal, imports=tuple(imports),
                selected_series=tuple(draft.sync_series)))
        except Cancelled:
            raise
        except Exception:
            skipped += 1
    summary = ("GitHub-Commit: " + sha + "\nZiel-PPA: " + draft.sync_target
               + "\nUbuntu-Serien: " + ", ".join(draft.sync_series)
               + "\nVersionsvorschlag zur Prüfung: " + draft.sync_version + "+{revtime}\n"
               + note)
    if cache is not None:
        rows = observe_sync_builds(account, rows, cache, cancelled)
    for row in rows:
        summary += "\n\n" + row.cells[0] + " · " + row.cells[-1]
        if row.proposed_text:
            summary += "\nVersionsvorschlag: " + row.proposed_text.splitlines()[0]
        for item in row.imports:
            summary += "\n" + item.summary
        for observation in row.builds:
            summary += "\n" + observation.summary
    if skipped:
        summary += "\nNicht vollständig prüfbare Kandidaten: " + str(skipped)
    if not rows:
        summary += "\nKein passendes Rezept in den geprüften Kandidaten bestätigt. Vorhandene Rezeptverwaltung bleibt verfügbar."
    summary += "\nKeine Rezeptänderung oder Build-Anforderung ausgeführt."
    return DetailPage("Vorhandene Rezepte prüfen", HEADERS, tuple(rows), 0, False, summary)


def _current_sync_recipe(account, draft, sha, row, cancelled, *, lp=None, allowed_texts=None):
    if not isinstance(row, SyncRecipeRow) or not row.imports:
        raise RecipeChanged("Kein eindeutig geprüftes Synchronisierungsrezept.")
    result = sync_recipe_matches(account, draft, sha, cancelled, candidate=row, lp=lp)
    fresh = result.rows[0] if len(result.rows) == 1 else None
    if (fresh is None or fresh.recipe_link != row.recipe_link or fresh.archive_link != row.archive_link
            or fresh.selected_series != row.selected_series
            or fresh.previous_text not in (allowed_texts if allowed_texts is not None else (row.previous_text,))
            or tuple(item.identity for item in fresh.imports) != tuple(item.identity for item in row.imports)):
        raise RecipeChanged("Rezept oder Quell-/Packaging-Kontext geändert. Erneut prüfen.")
    return fresh


def apply_sync_version(account, draft, sha, row, cancelled):
    """Apply just the reviewed version token through the existing recipe writer."""
    from .operations import save_recipe_text
    if not isinstance(row, SyncRecipeRow) or not row.proposed_text:
        raise RecipeChanged("Kein geprüfter Versionsvorschlag.")
    old = row.previous_text.partition("\n")[0].split(" deb-version ", 1)[-1].strip()
    if sync_version_proposal(row.previous_text, old, draft.sync_version) != row.proposed_text:
        raise RecipeChanged("Versionsvorschlag stimmt nicht mit dem Entwurf überein.")
    def verify(lp, recipe):
        fresh = _current_sync_recipe(account, draft, sha, row, cancelled, lp=lp,
                                     allowed_texts=(row.previous_text, row.proposed_text))
        if recipe.self_link != row.recipe_link or recipe.recipe_text != fresh.previous_text:
            raise RecipeChanged("Rezept wurde geändert.")
    link = save_recipe_text(account, (row.recipe_link, row.previous_text, row.proposed_text),
                            cancelled, verify=verify)
    return "Rezeptversion von Launchpad bestätigt: " + link


def request_sync_import(account, draft, sha, row, index, cancelled, cache=None):
    """Explicit component import using the existing adapter and import receipts."""
    from .recipe_admin import read_import, request_import
    from .project_overview import github_source_name
    from .package_refresh import _read_receipt, _save_receipt
    fresh = _current_sync_recipe(account, draft, sha, row, cancelled)
    if type(index) is not int or not 0 <= index < len(fresh.imports):
        raise RecipeChanged("Importauswahl nicht bestätigt.")
    item = fresh.imports[index]
    if item.ready:
        return "Import-Ref bereits aktuell: " + item.branch
    if cache is None:
        raise ValueError("Kein lokaler Auftragsbeleg verfügbar.")
    related = tuple(i for i in fresh.imports if not i.ready and i.repository == item.repository
                    and i.import_link == item.import_link)
    for target in related:
        receipt, warning = _read_receipt(cache, account, target)
        if warning:
            raise ValueError(warning)
        if receipt:
            return "Import bereits angefordert oder unbestätigt. Erneut prüfen."
    details = read_import(item.repository, cancelled)
    if (details.repository != item.repository or details.link != item.import_link
            or details.review_status != "Reviewed"
            or github_source_name(details.source_url).casefold() != item.github.casefold()):
        raise RecipeChanged("Git-Importidentität geändert.")
    for target in related:
        warning = _save_receipt(cache, account, target, "unconfirmed")
        if warning:
            raise ValueError(warning)
    try:
        result = request_import(account, details, cancelled)
    except (Cancelled, RecipeChanged):
        for target in related:
            _save_receipt(cache, account, target, "rejected")
        raise
    state = result.outcome if result.outcome in ("accepted", "running") else "rejected"
    warnings = [_save_receipt(cache, account, target, state) for target in related]
    return ("Import: " + result.outcome + " · Abschluss der Ref-Übernahme separat prüfen."
            + "".join("\n" + warning for warning in warnings if warning))


@dataclass(frozen=True)
class SyncBuildKey:
    row: SyncRecipeRow
    series: str

    @property
    def github_sha(self):
        return self.row.imports[-1].expected

    @property
    def identity(self):
        return ("sync-recipe", self.row.recipe_link, self.row.archive_link, self.series,
                self.row.previous_text, tuple(item.identity for item in self.row.imports))


def observe_sync_builds(account, rows, cache, cancelled):
    """Read only exact returned build links; old builds are not attributed to this sync."""
    from .package_refresh import _read_build_receipt
    from .build_management import read_build
    budget = 8
    observed = {}
    result = []
    for row in rows:
        builds = []
        for series in row.selected_series:
            _check(cancelled)
            receipt, warning = _read_build_receipt(cache, account, SyncBuildKey(row, series))
            if warning:
                builds.append(SyncBuildObservation(row.recipe_link, series, "unverified", note=warning))
            if not receipt:
                continue
            outcome, link, state, _ = receipt
            details = None
            note = ""
            if outcome == "accepted" and link:
                if link not in observed and budget:
                    budget -= 1
                    try:
                        observed[link] = read_build(link, "recipe", cancelled)
                    except Cancelled:
                        raise
                    except Exception:
                        observed[link] = None
                actual = observed.get(link)
                if (actual is not None and actual.link == link and actual.kind == "recipe"
                        and actual.archive == row.archive_link and actual.series == series.rsplit("/", 1)[-1]):
                    details = actual
                    state = actual.state
                    note = "Veröffentlichung separat prüfen."
                else:
                    note = "Aktueller Buildstatus nicht bestätigt."
            elif outcome == "unconfirmed":
                note = "Kein sicher zugeordneter Build-Link; nicht erneut senden."
            builds.append(SyncBuildObservation(row.recipe_link, series, outcome, link, state, details, note))
        result.append(replace(row, builds=tuple(builds)))
    return result


def request_sync_build(account, draft, sha, row, series, cancelled, cache=None):
    """Request one explicitly selected build only from freshly confirmed imports."""
    from .operations import request_recipe_build
    from .package_refresh import _read_build_receipt, _save_build_receipt
    if not isinstance(row, SyncRecipeRow) or not row.imports_ready or series not in row.selected_series:
        raise RecipeChanged("Import-Refs oder gewählte Ubuntu-Serie nicht bestätigt.")
    if cache is None:
        raise ValueError("Kein lokaler Build-Auftragsbeleg verfügbar.")
    key = SyncBuildKey(row, series)
    receipt, warning = _read_build_receipt(cache, account, key)
    if warning:
        raise ValueError(warning)
    if receipt and receipt[0] in ("accepted", "unconfirmed"):
        return "Build bereits angefordert oder unbestätigt." + (" · " + receipt[1] if receipt[1] else "")

    def verify(lp, recipe, archive, distroseries):
        fresh = _current_sync_recipe(account, draft, sha, row, cancelled, lp=lp)
        if (not fresh.imports_ready or recipe.self_link != row.recipe_link
                or recipe.recipe_text != fresh.previous_text
                or archive.self_link != row.archive_link or distroseries.self_link != series):
            raise RecipeChanged("Recipe, Ziel oder importierter Commit geändert.")
        pending = tuple(recipe.pending_builds[:51])
        if any(b.archive_link == row.archive_link and b.distro_series_link == series and b.pocket == "Release"
               for b in pending):
            raise RecipeChanged("Für diese Serie läuft bereits ein Build. Buildverlauf prüfen.")
        if len(pending) > 50:
            raise RecipeChanged("Laufende Builds nicht vollständig geprüft.")
        warning = _save_build_receipt(cache, account, key, "unconfirmed")
        if warning:
            raise ValueError(warning)

    link, state = request_recipe_build(account, (row.recipe_link, row.archive_link.rsplit("/", 1)[-1],
                                      series.rsplit("/", 1)[-1]), cancelled, target_owner=account,
                                      expected_archive=row.archive_link, verify=verify)
    warning = _save_build_receipt(cache, account, key, "accepted", link, state)
    return ("Build angefordert: " + link + " · " + state + " · Veröffentlichung noch nicht bestätigt."
            + ("\n" + warning if warning else ""))


def sync_job_id(plan):
    """Stable identity for the exact authorized recipe, refs and target."""
    from hashlib import sha256
    import json
    return "sync-" + sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _sync_job_plan(account, draft, sha, row, series):
    if (not isinstance(row, SyncRecipeRow) or not row.imports or series not in row.selected_series
            or row.archive_link != draft.sync_target or tuple(row.selected_series) != tuple(draft.sync_series)):
        raise RecipeChanged("Synchronisierungsrezept oder Ubuntu-Serie nicht bestätigt.")
    return {"kind": "sync-build", "account": account.casefold(),
            "draft": {"repository": draft.repository, "branch": draft.branch,
                      "sync_source": list(draft.sync_source), "sync_target": draft.sync_target,
                      "sync_series": list(draft.sync_series), "sync_version": draft.sync_version},
            "commit": _sha(sha), "recipe": row.recipe_link, "repository": row.repository_link,
            "name": row.cells[0], "text": row.previous_text, "series": series,
            "imports": [{"repository": item.repository, "github": item.github, "branch": item.branch,
                         "expected": _sha(item.expected), "import_link": item.import_link} for item in row.imports]}


def _sync_job_context(account, job_id, record):
    plan = record["plan"]
    if plan.get("kind") != "sync-build" or plan.get("account") != account.casefold() or sync_job_id(plan) != job_id:
        raise PackageSetupValidation("Synchronisierungsauftrag stimmt nicht mit seiner Identität überein.")
    fields = plan["draft"]
    draft = PackagingDraft(fields["repository"], fields["branch"], plan["commit"], "", "", (), "", (), None,
                           sync_source=tuple(fields["sync_source"]), sync_target=fields["sync_target"],
                           sync_series=tuple(fields["sync_series"]), sync_version=fields["sync_version"])
    row = SyncRecipeRow((plan["name"],), recipe_link=plan["recipe"], repository_link=plan["repository"],
                        archive_link=draft.sync_target, previous_text=plan["text"],
                        imports=tuple(SyncImport(**item) for item in plan["imports"]),
                        selected_series=draft.sync_series)
    return draft, plan["commit"], row, plan["series"]


def sync_job_progress(record, job_id, state, message):
    from .project_assistant import PackageSetupProgress
    plan = record["plan"]
    steps = record["steps"]
    expected = [("sync-ref:" + str(i), item["github"] + " · " + item["branch"])
                for i, item in enumerate(plan["imports"])]
    expected.append(("sync-build", plan["series"].rsplit("/", 1)[-1]))
    return PackageSetupProgress(job_id, state, message, tuple(
        (key, steps.get(key, {}).get("state", "pending") + " · " + label
         + (" · " + steps[key]["remote_state"] if steps.get(key, {}).get("remote_state") else ""),
         steps.get(key, {}).get("link", "")) for key, label in expected))


def continue_sync_build(account, draft, sha, row, series, cancelled, cache=None):
    """Persist the authorized continuation in the existing setup journal."""
    from .project_assistant import run_package_setup
    _check(cancelled)
    if cache is None:
        raise ValueError("Kein lokaler Auftragsbeleg verfügbar.")
    plan = _sync_job_plan(account, draft, sha, row, series)
    job_id = sync_job_id(plan)
    cache.create_package_setup(account, job_id, plan)
    return run_package_setup(account, job_id, cache, cancelled)


def advance_sync_job(account, job_id, record, cache, cancelled):
    """One bounded scheduler pass; all remote operations keep their existing owners."""
    from .package_refresh import _read_build_receipt, _read_receipt
    from .launchpad import WriteUnconfirmed
    draft, sha, row, series = _sync_job_context(account, job_id, record)

    def progress(state, message):
        return sync_job_progress(record, job_id, state, message)

    def remember(step, state, link="", remote_state=""):
        nonlocal record
        value = {"state": state, "link": link}
        if remote_state:
            value["remote_state"] = remote_state
        if record["steps"].get(step) != value:
            desired = dict(record, steps=dict(record["steps"], **{step: value}))
            cache.update_package_setup(account, job_id, record, desired)
            record = desired

    def claim(step):
        nonlocal record
        _check(cancelled)
        if step in record["steps"]:
            return False
        claimed = cache.claim_package_setup_step(account, job_id, record, step)
        if claimed is None:
            return False
        record = claimed
        return True

    if record.get("cancelled"):
        return progress("cancelled", "Synchronisierungsauftrag angehalten.")
    if record.get("complete"):
        return progress("complete", "Build-Auftrag bestätigt; Veröffentlichung separat prüfen.")

    try:
        fresh = _current_sync_recipe(account, draft, sha, row, cancelled)
    except RecipeChanged as exc:
        return progress("conflict", str(exc))

    # Observe all refs first. An import may serve two branches.
    for index, item in enumerate(fresh.imports):
        if item.ready:
            remember("sync-ref:" + str(index), "observed", item.repository, item.imported)

    receipt, warning = _read_build_receipt(cache, account, SyncBuildKey(fresh, series))
    if warning:
        raise ValueError(warning)
    if receipt and receipt[0] == "accepted":
        remember("sync-build", "accepted", receipt[1], receipt[2])
        desired = dict(record, complete=True)
        cache.update_package_setup(account, job_id, record, desired)
        record = desired
        return progress("complete", "Build-Auftrag bestätigt: " + receipt[1] + " · Veröffentlichung separat prüfen.")
    if receipt and receipt[0] == "unconfirmed":
        remember("sync-build", "unconfirmed")
        return progress("unconfirmed", "Build-Auftrag unbestätigt; kein erneuter Auftrag. Buildverlauf prüfen.")

    if not fresh.imports_ready:
        seen = set()
        for index, item in enumerate(fresh.imports):
            _check(cancelled)
            key = (item.repository, item.import_link)
            if item.ready or key in seen:
                continue
            seen.add(key)
            step = "sync-import:" + str(index)
            # Previous uncertain/accepted POSTs are never replayed, even after restart.
            if step in record["steps"]:
                continue
            existing, warning = _read_receipt(cache, account, item)
            if warning:
                raise ValueError(warning)
            if existing:
                remember(step, existing["outcome"], item.import_link)
                continue
            if not claim(step):
                continue
            try:
                message = request_sync_import(account, draft, sha, fresh, index, cancelled, cache=cache)
            except WriteUnconfirmed:
                return progress("waiting", "Importauftrag unbestätigt; warte auf beobachtete Ref-Stände.")
            except RecipeChanged as exc:
                return progress("conflict", str(exc))
            if message.startswith("Import: not_reviewed"):
                remember(step, "rejected", item.import_link)
                return progress("conflict", message)
            observed, warning = _read_receipt(cache, account, item)
            if warning:
                raise ValueError(warning)
            if observed:
                remember(step, observed["outcome"], item.import_link)
        return progress("waiting", "Warte auf bestätigte Quell- und Packaging-Refs; kein Build angefordert.")

    if not claim("sync-build"):
        return progress("unconfirmed", "Build-Schritt bereits beansprucht; Auftragsbeleg oder Buildverlauf prüfen.")
    try:
        message = request_sync_build(account, draft, sha, fresh, series, cancelled, cache=cache)
    except WriteUnconfirmed:
        return progress("unconfirmed", "Build-Auftrag unbestätigt; kein erneuter Auftrag.")
    except RecipeChanged as exc:
        return progress("conflict", str(exc))
    receipt, warning = _read_build_receipt(cache, account, SyncBuildKey(fresh, series))
    if warning:
        raise ValueError(warning)
    if receipt and receipt[0] == "accepted":
        remember("sync-build", "accepted", receipt[1], receipt[2])
        desired = dict(record, complete=True)
        cache.update_package_setup(account, job_id, record, desired)
        record = desired
        return progress("complete", message)
    return progress("unconfirmed", message + " · Auftragsbeleg noch nicht bestätigt.")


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
