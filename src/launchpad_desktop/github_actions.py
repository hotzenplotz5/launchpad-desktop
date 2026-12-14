"""Read GitHub Actions through the existing account-scoped REST adapter."""
from contextlib import contextmanager
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .git_discovery import _github_get, _github_token, _repo_path, _check
from .launchpad import DetailPage, DetailRow, PAGE_SIZE, LogPreview, LOG_PREVIEW_BYTES, _text


def _id(value):
    if type(value) is not int or value <= 0:
        raise ValueError("Invalid Actions ID")
    return value


def _page(repository, account, suffix, key, offset, cancelled):
    _check(cancelled)
    if offset < 0 or offset % PAGE_SIZE:
        raise ValueError("Invalid page offset")
    token = _github_token(account) if account else None
    response, more = _github_get(_repo_path(repository) + suffix, cancelled,
                                 {"per_page": PAGE_SIZE, "page": offset // PAGE_SIZE + 1}, token)
    if not isinstance(response, dict) or not isinstance(response.get(key), list):
        raise ValueError("Invalid Actions collection")
    _check(cancelled)
    return response[key], more


def _step_lines(job):
    return tuple(f'{_text(s.get("number"))}. {_text(s.get("name"))} · '
                 f'{_text(s.get("status"))} · {_text(s.get("conclusion")) or "—"}'
                 for s in job.get("steps") or [])


def actions_page(kind, target, offset, cancelled):
    account, repository, *ids = target
    if kind == "comparison":
        return compare_attempts(target, cancelled)
    if kind == "workflows":
        suffix, key = "/actions/workflows", "workflows"
        headers = ("Workflow", "Datei", "Status", "Geändert")
        def row(v):
            return DetailRow(tuple(_text(v.get(k)) for k in ("name", "path", "state", "updated_at")),
                             action_id=_id(v["id"]))
    elif kind == "runs":
        workflow, = ids
        suffix, key = f"/actions/workflows/{_id(workflow)}/runs", "workflow_runs"
        headers = ("Run", "Branch", "Commit", "Ereignis", "Status", "Ergebnis", "Versuch", "Erstellt")
        def row(v):
            attempt = _id(v["run_attempt"])
            if v.get("workflow_id") != workflow:
                raise ValueError("Unexpected workflow identity")
            return DetailRow(tuple(_text(v.get(k)) for k in ("display_title", "head_branch", "head_sha",
                             "event", "status", "conclusion", "run_attempt", "created_at")),
                             action_id=_id(v["id"]), action_attempt=attempt)
    elif kind == "artifacts":
        from .packaging_draft import _sha
        workflow, run, head = ids
        head = _sha(head)
        token = _github_token(account) if account else None
        observed, _ = _github_get(_repo_path(repository) + f"/actions/runs/{_id(run)}",
                                  cancelled, token=token)
        if (observed.get("id"), observed.get("workflow_id"), observed.get("head_sha")) != (
                run, _id(workflow), head):
            raise ValueError("Unexpected artifact run identity")
        suffix, key = f"/actions/runs/{run}/artifacts", "artifacts"
        headers = ("Artefakt", "Bytes", "Status", "Erstellt", "Läuft ab", "SHA-256")
        def row(v):
            origin = v.get("workflow_run") or {}
            if origin and (origin.get("id") != run or origin.get("head_sha") != head):
                raise ValueError("Unexpected artifact origin")
            size = v.get("size_in_bytes")
            if type(size) is not int or size < 0:
                raise ValueError("Invalid artifact size")
            expired = v.get("expired")
            state = "expired" if expired is True else "available" if expired is False else "unknown"
            return DetailRow((_text(v.get("name")), str(size), state, _text(v.get("created_at")),
                              _text(v.get("expires_at")), _text(v.get("digest"))),
                             action_id=_id(v["id"]))
    elif kind == "jobs":
        workflow, run, attempt = ids
        suffix = f"/actions/runs/{_id(run)}/attempts/{_id(attempt)}/jobs"
        key = "jobs"
        headers = ("Job", "Status", "Ergebnis", "Runner", "Gestartet", "Beendet")
        def row(v):
            if v.get("run_id") != run:
                raise ValueError("Unexpected run identity")
            return DetailRow(tuple(_text(v.get(k)) for k in ("name", "status", "conclusion", "runner_name",
                             "started_at", "completed_at")), action_id=_id(v["id"]), action_steps=_step_lines(v))
    else:
        raise ValueError("Unknown Actions view")
    values, more = _page(repository, account, suffix, key, offset, cancelled)
    rows = []
    for value in values:
        _check(cancelled)
        rows.append(row(value))
    title = {"workflows": "Workflows", "runs": "Workflow-Runs", "jobs": "Jobs",
             "artifacts": "Run-Artefakte"}[kind]
    if kind == "jobs":
        title += f" · Versuch {attempt}"
    note = "GitHub Actions · " + ("angemeldeter Zugriff" if account else "öffentlicher Zugriff")
    if kind == "runs":
        note += " · HEAD-SHA des GitHub-Runs, kein Launchpad-Build-Nachweis"
    if kind == "artifacts":
        note += f" · Run {run} · {head} · Laufbezogen, nicht versuchsspezifisch; keine Installationsfreigabe"
    return DetailPage(repository + " · " + title, headers, tuple(rows), offset, more, note)


@contextmanager
def _open_job_log(target, cancelled):
    account, repository, job = target
    _check(cancelled)
    token = _github_token(account) if account else None
    request = Request("https://api.github.com" + _repo_path(repository) + f"/actions/jobs/{_id(job)}/logs",
                      headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                               "User-Agent": "Launchpad-Desktop"})
    if token:
        request.add_unredirected_header("Authorization", "Bearer " + token)
    with urlopen(request, timeout=30) as response:
        if urlsplit(response.geturl()).scheme != "https" or response.headers.get_content_type() == "text/html":
            raise ValueError("Expected HTTPS job log")
        yield response


def read_job_log(target, cancelled):
    with _open_job_log(target, cancelled) as response:
        data = response.read(LOG_PREVIEW_BYTES + 1)
    _check(cancelled)
    return LogPreview(data[:LOG_PREVIEW_BYTES].decode("utf-8", errors="replace"),
                      len(data) > LOG_PREVIEW_BYTES)


def export_job_log(target, destination, cancelled):
    """Stream the full job log without persisting an implicit private cache."""
    from pathlib import Path
    from tempfile import NamedTemporaryFile
    import os

    _check(cancelled)
    destination = Path(destination)
    temporary = None
    size = 0
    try:
        with _open_job_log(target, cancelled) as response:
            expected = response.headers.get("Content-Length")
            with NamedTemporaryFile(dir=destination.parent, prefix=".github-job-log-",
                                    delete=False) as output:
                temporary = Path(output.name)
                while True:
                    _check(cancelled)
                    chunk = response.read(64 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
                    size += len(chunk)
            if isinstance(expected, str) and expected.isdecimal() and size != int(expected):
                raise OSError("Incomplete job log response")
        _check(cancelled)
        os.replace(temporary, destination)
        return str(destination), size
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def export_artifact(target, artifact, destination, cancelled):
    """Save an explicitly selected run artifact; do not extract or execute it."""
    import os
    import re
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from zipfile import is_zipfile
    from .packaging_draft import _sha
    from .update_download import fetch_artifact
    account, repository, workflow, run, head = target
    identifier, name, size, observed_digest = artifact
    head = _sha(head)
    base = _repo_path(repository)
    _check(cancelled)
    token = _github_token(account) if account else None
    current, _ = _github_get(base + f"/actions/runs/{_id(run)}", cancelled, token=token)
    if (current.get("id"), current.get("workflow_id"), current.get("head_sha")) != (
            run, _id(workflow), head):
        raise ValueError("Artifact run identity changed")
    metadata, _ = _github_get(base + f"/actions/artifacts/{_id(identifier)}", cancelled, token=token)
    origin = metadata.get("workflow_run") or {}
    if (metadata.get("id") != identifier or metadata.get("name") != name
            or metadata.get("size_in_bytes") != size
            or origin.get("id") != run or origin.get("head_sha") != head):
        raise ValueError("Artifact identity changed; refresh the list")
    if metadata.get("expired") is True:
        raise ValueError("Artifact expired")
    expected = metadata.get("digest") or ""
    if observed_digest and expected != observed_digest:
        raise ValueError("Artifact digest changed; refresh the list")
    if expected and not re.fullmatch(r"sha256:[a-f0-9]{64}", expected):
        raise ValueError("Unsupported artifact digest")
    destination = Path(destination)
    with TemporaryDirectory(prefix=".github-artifact-", dir=destination.parent) as directory:
        partial = Path(directory) / "artifact.zip"
        actual = fetch_artifact(identifier, token, partial, None, cancelled, repository_path=base)
        if expected and expected != "sha256:" + actual:
            raise ValueError("Artifact SHA-256 mismatch")
        if not is_zipfile(partial):
            raise ValueError("Artifact response is not a ZIP archive")
        _check(cancelled)
        total = partial.stat().st_size
        os.replace(partial, destination)
    return str(destination), total, actual, bool(expected)


def _duration(job):
    from datetime import datetime
    if job is None or job.get("status") != "completed":
        return None
    try:
        start = datetime.fromisoformat(job["started_at"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(job["completed_at"].replace("Z", "+00:00"))
        seconds = int((end - start).total_seconds())
        return seconds if seconds >= 0 else None
    except (KeyError, AttributeError, ValueError, TypeError):
        return None


def compare_attempts(target, cancelled):
    """Compare two explicit observations, never infer a missing job succeeded."""
    from .packaging_draft import _sha
    account, repository, workflow, run_a, attempt_a, head_a, run_b, attempt_b, head_b = target
    _id(workflow)
    base = _repo_path(repository)
    token = _github_token(account) if account else None

    def read(run, attempt, head):
        endpoint = base + f"/actions/runs/{_id(run)}/attempts/{_id(attempt)}"
        head = _sha(head)
        observed, _ = _github_get(endpoint, cancelled, token=token)
        if (observed.get("id"), observed.get("workflow_id"), observed.get("run_attempt"),
                observed.get("head_sha")) != (run, workflow, attempt, head):
            raise ValueError("Unexpected workflow attempt identity")
        jobs = {}
        complete = False
        for offset in range(0, PAGE_SIZE * 10, PAGE_SIZE):
            _check(cancelled)
            values, more = _page(repository, account,
                                 f"/actions/runs/{run}/attempts/{attempt}/jobs",
                                 "jobs", offset, cancelled)
            for value in values:
                identifier = _id(value["id"])
                if (identifier in jobs or value.get("run_id") != run
                        or value.get("head_sha") != head):
                    raise ValueError("Unexpected job identity")
                jobs[identifier] = value
            if not more:
                complete = True
                break
        after, _ = _github_get(endpoint, cancelled, token=token)
        if (after.get("id"), after.get("workflow_id"), after.get("run_attempt"),
                after.get("head_sha")) != (run, workflow, attempt, head):
            raise ValueError("Workflow attempt changed during comparison")
        # A running attempt can change while its jobs are being read.
        stable = (observed.get("status") == after.get("status") == "completed"
                  and observed.get("conclusion") == after.get("conclusion")
                  and observed.get("updated_at") == after.get("updated_at"))
        return after, tuple(jobs.values()), complete, stable

    left, a, full_a, stable_a = read(run_a, attempt_a, head_a)
    right, b, full_b, stable_b = read(run_b, attempt_b, head_b)

    def group(jobs):
        result = {}
        for job in jobs:
            name = _text(job.get("name"))
            result.setdefault(name, []).append(job)
        return result

    def state(job):
        if job is None:
            return "—"
        return _text(job.get("status")) + " / " + (_text(job.get("conclusion")) or "—")

    def row(name, first, second, relation):
        x, y = _duration(first), _duration(second)
        def duration(value):
            return "—" if value is None else str(value)
        change = f"{y-x:+d}" if x is not None and y is not None else "—"
        steps = []
        for label, job in (("A", first), ("B", second)):
            if job is not None:
                steps.extend((label + f" · Job {job['id']} · " + state(job),
                              *(_step_lines(job) or ("—",)), ""))
        return DetailRow((name, state(first), state(second), duration(x), duration(y),
                          change, relation), action_id=(first or second)["id"],
                         action_steps=tuple(steps))

    aa, bb = group(a), group(b)
    rows = []
    for name in sorted(aa.keys() | bb.keys(), key=str.casefold):
        _check(cancelled)
        first, second = aa.get(name, []), bb.get(name, [])
        # A name is only a comparison key, not an immutable job identity.
        # Do not guess pairings of duplicate names or incomplete inventories.
        if full_a and full_b and name and len(first) == len(second) == 1:
            rows.append(row(name, first[0], second[0], "Name eindeutig"))
        else:
            relation = ("Teilansicht" if not (full_a and full_b) else
                        "Mehrdeutiger Name" if not name or len(first) > 1 or len(second) > 1
                        else "Nur in diesem Versuch beobachtet")
            for job in first:
                rows.append(row(name, job, None, relation))
            for job in second:
                rows.append(row(name, None, job, relation))

    def label(run, attempt, value):
        return (f"Run {run} / Versuch {attempt} · {value['head_sha']} · "
                + _text(value.get("status")) + " / " + (_text(value.get("conclusion")) or "—"))
    note = "A: " + label(run_a, attempt_a, left) + "\nB: " + label(run_b, attempt_b, right)
    note += "\nDelta = B − A in Sekunden; Zuordnung nur nach eindeutigem Jobnamen."
    if not (full_a and full_b):
        note += " Teilansicht: bis zu 500 Jobs je Versuch; keine Zuordnung."
    if not (stable_a and stable_b):
        note += " Laufender oder veränderter Versuch: Momentaufnahme, erneut aktualisierbar."
    return DetailPage(repository + " · Run-/Job-Vergleich",
                      ("Job", "A: Status / Ergebnis", "B: Status / Ergebnis",
                       "A: Sekunden", "B: Sekunden", "Delta s", "Zuordnung"),
                      tuple(rows), 0, False, note)
