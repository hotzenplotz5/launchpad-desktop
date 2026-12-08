"""Read-only, bounded presentation of proven package observations.

An entry is a repository or recipe, not necessarily a published package.
Stale observations remain visible, but do not count as confirmed current.
"""
from .package_refresh import package_list_category


def overview_entries(page, kind, limit=4):
    if page is None:
        return []
    statuses = {key: (state, checked, stale) for key, state, checked, stale in page.package_statuses}
    result = []
    for row in page.rows:
        key = row.github_name if kind == "github" else row.recipe_link
        if not key or not row.cells:
            continue
        state, checked, stale = statuses.get(key, ("unchecked", "", False))
        result.append(dict(key=key, name=row.cells[0], state=state,
                           category=package_list_category(state), checked=checked, stale=bool(stale),
                           ppa=row.cells[1] if kind != "github" and len(row.cells) > 1 else "",
                           private=kind == "github" and len(row.cells) > 4 and row.cells[4] == "Privat"))
        if limit is not None and len(result) >= limit:
            break
    return result


def overview_counts(entries):
    result = dict(total=0, package_current=0, available=0, building=0, failed=0, unknown=0)
    for entry in entries:
        result["total"] += 1
        key = entry["category"]
        result[key if not entry["stale"] and key in ("package_current", "available", "building", "failed") else "unknown"] += 1
    return result


def overview_page_counts(page, kind, stale=False):
    """Count all rows already fetched, without another provider request."""
    entries = overview_entries(page, kind, limit=None)
    if stale:
        entries = [dict(entry, stale=True) for entry in entries]
    return dict(overview_counts(entries), partial=bool(page and page.has_next))


def read_overview(account, github, team, cache, cancelled, authenticated=False):
    """No fan-out per repository/recipe: at most one page per selected group."""
    from .application import error_summary
    from .git_discovery import github_repositories, launchpad_teams
    from .launchpad import Cancelled, list_public_recipes
    from .package_refresh import with_cached_package_statuses, with_cached_team_statuses
    result = []
    requests = []
    if github:
        requests.append(("github", github, lambda: with_cached_package_statuses(
            cache, account, github_repositories(github, 0, cancelled, recent=True, authenticated=authenticated))))
    if account:
        requests.append(("recipes", account, lambda: with_cached_team_statuses(
            cache, account, list_public_recipes(account, 0, cancelled))))
        requests.append(("memberships", account, lambda: launchpad_teams(account, 0, cancelled)))
    if team:
        requests.append(("team", team, lambda: with_cached_team_statuses(
            cache, team, list_public_recipes(team, 0, cancelled))))
    for kind, owner, reader in requests:
        if cancelled.is_set():
            raise Cancelled()
        try:
            page = reader()
            entries = ([dict(key=row.project_name, name=row.project_name) for row in page.rows if row.project_name]
                       if kind == "memberships" else overview_entries(page, kind))
            more = page.has_next or len(page.rows) > len(entries)
            result.append(dict(kind=kind, owner=owner, entries=entries, more=more, error="",
                               authenticated=kind == "github" and authenticated,
                               counts=overview_page_counts(page, kind) if kind != "memberships" else {}))
        except Cancelled:
            raise
        except Exception as exc:
            result.append(dict(kind=kind, owner=owner, entries=[], more=False, error=error_summary(exc),
                               authenticated=kind == "github" and authenticated))
    return result
