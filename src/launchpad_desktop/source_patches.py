"""Bounded, exact text replay of ordinary Quilt unified diffs.

This is not dpkg-source or GNU patch emulation. Unsupported paths, formats,
offsets, binary/mode changes and ambiguous preimages produce partial evidence,
never a claimed successful reconstruction. No filesystem or subprocess.
"""
import re

from .launchpad import Cancelled


class SourcePatchUnsupported(ValueError):
    """The exact text replay cannot establish the patched source."""


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _literal_path(path):
    return bool(re.fullmatch(r"[A-Za-z0-9._+/-]{1,240}", path)
                and all(part not in ("", ".", "..") for part in path.split("/")))


def _patch_path(header, *, packaging_metadata=False):
    raw = header[4:].rstrip("\n").split("\t", 1)[0]
    if raw == "/dev/null":
        return None
    if not _literal_path(raw) or "/" not in raw:
        raise SourcePatchUnsupported("Unsupported patch header path")
    path = raw.split("/", 1)[1]  # dpkg-source always expects -p1
    if path == ".pc" or path.startswith(".pc/") or (not packaging_metadata and path.startswith("debian/patches/")):
        raise SourcePatchUnsupported("Patch modifies patch-management metadata")
    return path


def parse_unified_patch(text, cancelled, *, packaging_metadata=False):
    """Return exact file/hunk operations, rejecting non-text changes."""
    if not isinstance(text, str) or "\x00" in text or "\r" in text or len(text.encode("utf-8")) > 65536:
        raise SourcePatchUnsupported("Patch text outside supported format or size")
    lines = text.splitlines(keepends=True)
    changes = []
    i = 0
    pending_header = False
    git_paths = None
    unsupported = ("GIT binary patch", "Binary files ", "rename from ", "rename to ",
                   "copy from ", "copy to ", "old mode ", "new mode ", "*** ", "@@@")
    while i < len(lines):
        _check(cancelled)
        line = lines[i]
        if line.startswith(unsupported):
            raise SourcePatchUnsupported("Non-unified or non-text patch operation")
        if line.startswith(("diff --git ", "Index: ")):
            if pending_header:
                raise SourcePatchUnsupported("File metadata block without text hunks")
            pending_header = True
            if line.startswith("diff --git "):
                match = re.fullmatch(r"diff --git ([^\s]+) ([^\s]+)\n?", line)
                if not match:
                    raise SourcePatchUnsupported("Unsupported Git diff header paths")
                git_paths = tuple(_patch_path("--- " + name, packaging_metadata=packaging_metadata) for name in match.groups())
        if line.startswith("index "):
            pending_header = True
        if line.startswith(("new file mode ", "deleted file mode ")):
            pending_header = True
            if not re.fullmatch(r"(?:new|deleted) file mode 100[0-7]{3}\n?", line):
                raise SourcePatchUnsupported("Non-regular file mode in patch")
        if not line.startswith("--- "):
            if line.startswith(("+++ ", "@@ ")):
                raise SourcePatchUnsupported("Unexpected patch header")
            if changes and line.strip() and not line.startswith(
                    ("diff --git ", "Index: ", "index ", "===", "new file mode ", "deleted file mode ")):
                # git format-patch may finish with its version footer.
                if line == "-- \n" and i + 2 == len(lines) and re.fullmatch(r"[0-9][0-9A-Za-z.+~-]*\n?", lines[i+1]):
                    break
                raise SourcePatchUnsupported("Unrecognized data after patch hunk")
            i += 1
            continue
        if i + 1 >= len(lines) or not lines[i+1].startswith("+++ "):
            raise SourcePatchUnsupported("Incomplete unified patch header")
        old, new = (_patch_path(line, packaging_metadata=packaging_metadata),
                    _patch_path(lines[i+1], packaging_metadata=packaging_metadata))
        if (old is None and new is None) or (old is not None and new is not None and old != new):
            raise SourcePatchUnsupported("Unsupported patch rename or empty path")
        if git_paths is not None and git_paths != (old or new, new or old):
            raise SourcePatchUnsupported("Git diff and unified header paths disagree")
        i += 2
        hunks = []
        while i < len(lines) and lines[i].startswith("@@ "):
            _check(cancelled)
            header = re.fullmatch(r"@@ -([0-9]{1,8})(?:,([0-9]{1,8}))? \+([0-9]{1,8})(?:,([0-9]{1,8}))? @@[^\n]*\n?", lines[i])
            if not header:
                raise SourcePatchUnsupported("Malformed unified hunk header")
            a, ac, b, bc = (int(header[1]), int(header[2] or 1),
                            int(header[3]), int(header[4] or 1))
            if (ac and not a) or (bc and not b) or ac + bc > 65536 or not (ac or bc):
                raise SourcePatchUnsupported("Invalid unified hunk range")
            old_lines, new_lines = [], []
            i += 1
            previous = ""
            while i < len(lines):
                body = lines[i]
                if body == "\\ No newline at end of file\n" or body == "\\ No newline at end of file":
                    if previous not in (" ", "-", "+"):
                        raise SourcePatchUnsupported("Unexpected no-newline marker")
                    if previous in (" ", "-"):
                        if not old_lines[-1].endswith("\n"):
                            raise SourcePatchUnsupported("Invalid no-newline marker")
                        old_lines[-1] = old_lines[-1][:-1]
                    if previous in (" ", "+"):
                        if not new_lines[-1].endswith("\n"):
                            raise SourcePatchUnsupported("Invalid no-newline marker")
                        new_lines[-1] = new_lines[-1][:-1]
                    previous = ""
                    i += 1
                    continue
                if len(old_lines) == ac and len(new_lines) == bc:
                    break
                if not body or body[0] not in (" ", "-", "+") or not body.endswith("\n"):
                    raise SourcePatchUnsupported("Incomplete unified hunk body")
                previous = body[0]
                if previous in (" ", "-"):
                    old_lines.append(body[1:])
                if previous in (" ", "+"):
                    new_lines.append(body[1:])
                if len(old_lines) > ac or len(new_lines) > bc:
                    raise SourcePatchUnsupported("Hunk line counts disagree")
                i += 1
            if len(old_lines) != ac or len(new_lines) != bc:
                raise SourcePatchUnsupported("Incomplete unified hunk")
            hunks.append((a-1 if ac else a, b-1 if bc else b, tuple(old_lines), tuple(new_lines)))
        if not hunks:
            raise SourcePatchUnsupported("File header without unified text hunks")
        changes.append((old, new, tuple(hunks)))
        pending_header = False
        git_paths = None
        if len(changes) > 128:
            raise SourcePatchUnsupported("Patch file-operation limit")
    if pending_header:
        raise SourcePatchUnsupported("File metadata block without text hunks")
    if not changes:
        raise SourcePatchUnsupported("No unified text changes found")
    return tuple(changes)


def quilt_plan(entries, vendor, cancelled):
    """Read the archive's actual series; never infer order from filenames."""
    prefix = "debian/patches/"
    for path in ("debian", "debian/patches"):
        if entries.get(path, ("directory", None))[0] != "directory":
            raise SourcePatchUnsupported("Unresolved series directory")
    generic = prefix + "series"
    if vendor not in ("ubuntu", "debian"):
        if any(path.startswith(prefix) and path.endswith(".series") for path in entries):
            raise SourcePatchUnsupported("Target vendor series not confirmed")
        selected = generic
    else:
        candidate = prefix + vendor + ".series"
        selected = candidate if candidate in entries else generic
    if selected not in entries:
        return ()
    kind, text = entries[selected]
    if kind != "file" or text is None:
        raise SourcePatchUnsupported("Series is not readable regular text")
    plan = []
    targets = set()
    for line in text.splitlines():
        _check(cancelled)
        fields = line.split("#", 1)[0].split()
        if not fields:
            continue
        name = fields[0]
        if not _literal_path(name) or fields[1:] not in ([], ["-p1"]):
            raise SourcePatchUnsupported("Unsupported series path or patch options")
        if any(previous == name for previous, _ in plan):
            raise SourcePatchUnsupported("Duplicate patch in series")
        parts = (prefix + name).split("/")
        if any(entries.get("/".join(parts[:i]), ("directory", None))[0] != "directory"
               for i in range(1, len(parts))):
            raise SourcePatchUnsupported("Unresolved series patch ancestor: " + name)
        kind, payload = entries.get(prefix + name, ("missing", None))
        if kind != "file" or payload is None:
            raise SourcePatchUnsupported("Series patch unavailable: " + name)
        try:
            changes = parse_unified_patch(payload, cancelled)
        except SourcePatchUnsupported as exc:
            raise SourcePatchUnsupported(name + ": " + str(exc)) from exc
        plan.append((name, changes))
        targets.update(old or new for old, new, _ in changes)
        if len(plan) > 64 or len(targets) > 128:
            raise SourcePatchUnsupported("Quilt replay scope limit")
    return tuple(plan)


def quilt_targets(plan):
    return {old or new for _, changes in plan for old, new, _ in changes}


def _apply_hunks(text, hunks):
    if "\r" in text:
        raise SourcePatchUnsupported("Non-LF source text")
    original = text.splitlines(keepends=True)
    output = []
    cursor = 0
    for old_at, new_at, old_lines, new_lines in hunks:
        if old_at < cursor or old_at + len(old_lines) > len(original):
            raise SourcePatchUnsupported("Hunk outside exact source range")
        output.extend(original[cursor:old_at])
        if new_at != len(output) or tuple(original[old_at:old_at+len(old_lines)]) != old_lines:
            raise SourcePatchUnsupported("Exact hunk context differs (no offset or fuzz replay)")
        output.extend(new_lines)
        cursor = old_at + len(old_lines)
    output.extend(original[cursor:])
    if any(not line.endswith("\n") for line in output[:-1]):
        raise SourcePatchUnsupported("Inconsistent source line endings after hunk")
    result = "".join(output)
    if len(result.encode("utf-8")) > 65536:
        raise SourcePatchUnsupported("Patched text exceeds read limit")
    return result


def apply_quilt_plan(entries, plan, cancelled):
    """Return an independent logical tree only if every patch replays exactly."""
    tree = dict(entries)
    for name, changes in plan:
        _check(cancelled)
        for old, new, hunks in changes:
            _check(cancelled)
            path = old or new
            parts = path.split("/")
            if any(tree.get("/".join(parts[:i]), ("directory", None))[0] != "directory"
                   for i in range(1, len(parts))):
                raise SourcePatchUnsupported(name + ": unresolved patch path ancestor")
            if old is None:
                if path in tree or any(p.startswith(path + "/") for p in tree):
                    raise SourcePatchUnsupported(name + ": patch addition already exists")
                text = ""
            else:
                kind, text = tree.get(path, ("missing", None))
                if kind != "file" or text is None:
                    raise SourcePatchUnsupported(name + ": patch preimage is not readable regular text: " + path)
            try:
                result = _apply_hunks(text, hunks)
            except SourcePatchUnsupported as exc:
                raise SourcePatchUnsupported(name + ": " + path + ": " + str(exc)) from exc
            if new is None:
                if result:
                    raise SourcePatchUnsupported(name + ": deletion leaves file content")
                del tree[path]
            else:
                tree[path] = ("file", result)
    return tree
