"""Presentation identities and column preferences, independent of Qt."""
from hashlib import sha256
import json


def detail_identity(mode, row):
    if row.action_id:
        return ("action", mode, row.action_id, row.action_attempt)
    for field in ("build_link", "recipe_link", "repository_link", "github_name", "project_name"):
        value = getattr(row, field, "")
        if value:
            return (field, value.casefold() if field == "github_name" else value)
    return None


def unique_index(keys, key):
    if key is None:
        return None
    matches = [index for index, value in enumerate(keys) if value == key]
    return matches[0] if len(matches) == 1 else None


def restored_index(previous, selected, current):
    if selected is None or not 0 <= selected < len(previous):
        return None
    key = previous[selected]
    if unique_index(previous, key) is None:
        return None
    return unique_index(current, key)


def column_key(mode, headers):
    data = json.dumps([mode, list(headers)], ensure_ascii=True).encode("ascii")
    return "layout/columns/v1/" + sha256(data).hexdigest()


def valid_widths(value, count):
    if not isinstance(value, (tuple, list)) or len(value) != count:
        return None
    if any(isinstance(v, bool) or not isinstance(v, (int, str)) for v in value):
        return None
    try:
        widths = [int(v) for v in value]
    except (ValueError, TypeError):
        return None
    return widths if all(60 <= v <= 2000 for v in widths) else None
