"""Advisory exact Quilt replay on the selected pinned source plus local edits.

No checkout, subprocess, additional write owner or build guarantee. Existing
Quilt parser/replayer is authoritative for the bounded supported subset.
"""
from .launchpad import Cancelled, RecipeChanged
from .project_assistant import PackageSetupValidation
from .source_patches import (SourcePatchUnsupported, quilt_plan, quilt_targets,
                             apply_quilt_plan)
from .packaging_draft import _path_ok, _sha, _check, packaging_text

_PREFIX = "debian/patches/"


def _directory(pinned, path, entries):
    sha = pinned.root
    parts = path.split("/")
    for i, part in enumerate(parts):
        table = pinned._tree(sha)
        if any(name.casefold() == part.casefold() and name != part for name in table):
            raise SourcePatchUnsupported("Mehrdeutiger Verzeichnispfad: " + path)
        item = table.get(part)
        if not item or item.get("type") != "tree" or item.get("mode") != "040000":
            raise SourcePatchUnsupported("Verzeichnis nicht bestätigt: " + path)
        entries["/".join(parts[:i+1])] = ("directory", None)
        sha = _sha(item.get("sha"))
    return pinned._tree(sha)


def _entry(pinned, changes, path, entries, *, source=False):
    if not _path_ok(path, (path,) if source else ()):
        raise SourcePatchUnsupported("Nicht unterstützter Pfad: " + path)
    parent = path.rpartition("/")[0]
    if parent:
        if path in changes and changes[path].before is None and path.startswith("debian/"):
            parts = parent.split("/")
            for i in range(1, len(parts)+1):
                entries["/".join(parts[:i])] = ("directory", None)
        else:
            _directory(pinned, parent, entries)
    if path in changes:
        item = changes[path]
        if not packaging_text(item.after, item.mode):
            raise SourcePatchUnsupported("Binärdatei oder Link nicht als Quilt-Text prüfbar: " + path)
        text = item.after
    else:
        text, _ = pinned.read(path, extra_read_paths=(path,)) if source else pinned.read(path)
    if text is not None:
        entries[path] = ("file", text)


def _check_series(pinned, packaging, changes, name, cancelled):
    entries = {}
    path = _PREFIX + name
    _entry(packaging, changes, path, entries)
    if path not in entries:
        raise SourcePatchUnsupported("series-Datei nicht lesbar")
    text = entries[path][1]
    # Check each actual series independently rather than inferring a vendor.
    # quilt_plan remains the sole parser for options, duplicate entries and
    # patch format. This pass only identifies which files must be read.
    names = []
    for line in text.splitlines():
        _check(cancelled)
        fields = line.split("#", 1)[0].split()
        if fields and fields[0] not in names:
            names.append(fields[0])
    if len(names) > 24:
        raise SourcePatchUnsupported("Mehr als 24 Patchdateien; exakte Prüfung nicht vollständig")
    for patch in names:
        _check(cancelled)
        if patch in ("series", name) or patch.endswith(".series"):
            raise SourcePatchUnsupported("series-Datei als Patch referenziert")
        _entry(packaging, changes, _PREFIX + patch, entries)
    entries[_PREFIX + "series"] = ("file", text)
    plan = quilt_plan(entries, "ubuntu", cancelled)
    targets = quilt_targets(plan)
    if len(targets) > 32:
        raise SourcePatchUnsupported("Mehr als 32 Quelldateien; exakte Prüfung nicht vollständig")
    for target in sorted(targets):
        _check(cancelled)
        target_tree = packaging if target.startswith("debian/") else pinned
        _entry(target_tree, changes, target, entries, source=True)
    # Exact replay only; absence of fuzz/offset support is not a build failure.
    apply_quilt_plan(entries, plan, cancelled)
    result = name + ": " + str(len(plan)) + " aktive Patches exakt anwendbar (kein Buildnachweis)."
    unused = sorted(path[len(_PREFIX):] for path in changes
                    if path.startswith(_PREFIX) and path[len(_PREFIX):] not in names
                    and path != _PREFIX + "series" and not path.endswith(".series"))
    if unused:
        result += " Nicht aktive geänderte Dateien (nicht replay-geprüft): " + ", ".join(unused)
    return result


def review_quilt(pinned, changes, cancelled, *, packaging=None, full=False):
    """Review the projected Debian tree and source tree as one recipe input.

    For a split recipe, Debian paths come from the pinned packaging branch;
    all other paths come from the pinned upstream branch. Never report a
    successful combined replay when the base already contains debian/.
    """
    if not full and not any(path.startswith(_PREFIX) for path in changes):
        return ()
    try:
        _check(cancelled)
        if packaging is not None and any(name.casefold() == "debian"
                                         for name in pinned._tree(pinned.root)):
            return ("Quilt: Quell- und Packaging-Baum überlappen bei debian/; kombinierte Prüfung nicht bestätigt.",)
        packaging = pinned if packaging is None else packaging
        names = {path[len(_PREFIX):] for path in changes if path.startswith(_PREFIX)
                 and "/" not in path[len(_PREFIX):]
                 and (path == _PREFIX + "series" or path.endswith(".series"))}
        root = packaging._tree(packaging.root)
        if any(name.casefold() == "debian" for name in root):
            debian = _directory(packaging, "debian", {})
            if any(name.casefold() == "patches" for name in debian):
                table = _directory(packaging, "debian/patches", {})
                names.update(name for name in table if name == "series" or name.endswith(".series"))
        names = sorted(names)
        if not names:
            return ("Quilt: keine series-Datei im bestätigten Quellbaum; nicht geprüft.",)
        if len(names) > 4:
            return ("Quilt: mehr als vier series-Dateien; exakte Prüfung nicht vollständig.",)
        evidence = []
        for name in names:
            _check(cancelled)
            try:
                evidence.append(_check_series(pinned, packaging, changes, name, cancelled))
            except (Cancelled, RecipeChanged):
                raise
            except SourcePatchUnsupported as exc:
                detail = str(exc)
                conflict = ("Exact hunk context differs" in detail
                            or "Hunk outside exact source range" in detail
                            or "patch addition already exists" in detail)
                prefix = "Kontextkonflikt (exakte Anwendung nicht bestätigt)" if conflict else "exakte Anwendung nicht bestätigt"
                evidence.append(name + ": " + prefix + " – " + detail)
            except (PackageSetupValidation, UnicodeError, ValueError) as exc:
                evidence.append(name + ": nicht vollständig prüfbar – " + str(exc))
            except Exception as exc:
                evidence.append(name + ": Quellabruf nicht bestätigt (" + type(exc).__name__ + ").")
        return tuple(evidence)
    except (Cancelled, RecipeChanged):
        raise
    except Exception as exc:
        return ("Quilt: Quellbaum nicht vollständig prüfbar (" + type(exc).__name__ + ").",)
