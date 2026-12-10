"""Exact read-only multi-file preparation of an AI Debian packaging proposal."""
from base64 import b64decode
from dataclasses import dataclass, replace
from difflib import unified_diff
from hashlib import sha1
import re

from .git_discovery import _github_get, _repo_path
from .launchpad import Cancelled, RecipeChanged
from .project_assistant import PackageSetupValidation, packaging_identity, review_package_setup
from .source_patches import parse_unified_patch, _apply_hunks, SourcePatchUnsupported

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

    def read(self, path):
        if not _path_ok(path, self.repair_paths):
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
        if repair_preimages is None and path == "debian/rules" and mode != "100755":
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
