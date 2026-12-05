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
    title = {"workflows": "Workflows", "runs": "Workflow-Runs", "jobs": "Jobs"}[kind]
    if kind == "jobs":
        title += f" · Versuch {attempt}"
    note = "GitHub Actions · " + ("angemeldeter Zugriff" if account else "öffentlicher Zugriff")
    if kind == "runs":
        note += " · HEAD-SHA des GitHub-Runs, kein Launchpad-Build-Nachweis"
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
