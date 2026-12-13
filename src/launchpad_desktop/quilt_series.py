"""Lossless editing of ordinary flat Quilt series entries.

Only the explicit application marker identifies disabled entries. Other
comments are not interpreted as patches. Unrecognized options are preserved
verbatim; the existing exact Quilt replay determines support.
"""
import re

_DISABLED = "# launchpad-app-disabled: "
_NAME = re.compile(r"[A-Za-z0-9._+-]{1,200}")


def valid_patch_name(name):
    return bool(_NAME.fullmatch(name) and name not in (".", "..", "series")
                and not name.startswith(".") and not name.endswith(".series"))


def series_rows(text):
    """Return (line index, name, enabled) without rewriting any text."""
    rows = []
    for index, line in enumerate(text.splitlines(keepends=True)):
        value = line.lstrip()
        enabled = not value.startswith(_DISABLED)
        if not enabled:
            value = value[len(_DISABLED):]
        fields = value.split("#", 1)[0].split()
        if fields and valid_patch_name(fields[0]):
            rows.append((index, fields[0], enabled))
    return tuple(rows)


def change_series(text, index, action):
    lines = text.splitlines(keepends=True)
    rows = series_rows(text)
    positions = [row[0] for row in rows]
    if index not in positions:
        raise ValueError("Selected series entry no longer exists")
    pos = positions.index(index)
    if action == "toggle":
        line = lines[index]
        stripped = line.lstrip()
        indent = line[:len(line) - len(stripped)]
        lines[index] = indent + (stripped[len(_DISABLED):]
                                 if stripped.startswith(_DISABLED) else _DISABLED + stripped)
    elif action in ("up", "down"):
        other = pos + (-1 if action == "up" else 1)
        if not 0 <= other < len(positions):
            return text, index
        dest = positions[other]
        # Preserve the newline at each physical line position, including EOF.
        left, right = lines[index], lines[dest]
        lines[index] = right.rstrip("\n") + ("\n" if left.endswith("\n") else "")
        lines[dest] = left.rstrip("\n") + ("\n" if right.endswith("\n") else "")
        index = dest
    else:
        raise ValueError("Unknown series action")
    return "".join(lines), index


def append_patch(text, name):
    if not valid_patch_name(name):
        raise ValueError("Unsupported patch filename")
    if any(row[1] == name for row in series_rows(text)):
        raise ValueError("Patch already listed")
    return text + ("\n" if text and not text.endswith("\n") else "") + name + "\n"
