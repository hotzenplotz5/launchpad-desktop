"""Presentation-only state classification and layout preferences."""

BUILD_STATES = {
    "Successfully built": "success",
    "Failed to build": "error",
    "Failed to upload": "error",
    "Chroot problem": "error",
    "Dependency wait": "warning",
    "Needs building": "pending",
    "Currently building": "running",
    "Gathering build output": "running",
    "Uploading build": "running",
    "Cancelling build": "warning",
    "Cancelled build": "neutral",
    "Build for superseded Source": "neutral",
}
PUBLICATION_STATES = {
    "Published": "success", "Pending": "pending", "Superseded": "neutral",
    "Deleted": "neutral", "Obsolete": "neutral", "Entfernung vorgemerkt": "warning",
}
ACTION_STATES = {
    "queued": "pending", "requested": "pending", "waiting": "pending", "pending": "pending",
    "in_progress": "running", "completed": "neutral",
    "success": "success", "failure": "error", "timed_out": "error", "startup_failure": "error",
    "action_required": "warning", "stale": "warning", "cancelled": "neutral",
    "skipped": "neutral", "neutral": "neutral",
}
COPY_STATES = {
    "accepted": "pending", "unconfirmed": "warning", "published": "success",
    "source_published": "warning",
}


def status_category(mode, header, value):
    """Only classify documented status columns; never interpret names or descriptions."""
    if mode in ("dashboard", "dashboard_multi", "builds", "recipe_builds", "source_chain_builds") and header == "Build-Status":
        states = BUILD_STATES
    elif mode in ("sources", "binaries", "source_chain_binaries") and header in ("Status", "Publikationsstatus"):
        states = PUBLICATION_STATES
    elif mode.replace("github_private_", "github_") in ("github_runs", "github_jobs") and header in ("Status", "Ergebnis"):
        states = ACTION_STATES
    elif mode == "copies" and header == "Status":
        states = COPY_STATES
    else:
        return None
    return states.get(value)


def splitter_sizes(value, default):
    """Accept only two positive sizes; hidden panes and malformed settings are not persisted."""
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        return list(default)
    try:
        if any(isinstance(v, bool) or not isinstance(v, (int, str)) for v in value):
            return list(default)
        sizes = [int(v) for v in value]
    except (ValueError, TypeError):
        return list(default)
    return sizes if all(0 < v <= 100000 for v in sizes) else list(default)
