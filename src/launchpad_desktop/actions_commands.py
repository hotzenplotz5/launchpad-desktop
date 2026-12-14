"""Explicit GitHub Actions commands; acceptance is not execution completion."""
from urllib.error import HTTPError

from .git_discovery import _check, _github_get, _repo_path, _verified_token
from .launchpad import RecipeChanged, WriteUnconfirmed


def _id(value):
    if type(value) is not int or value <= 0:
        raise ValueError("Invalid Actions ID")
    return value


def _post(path, token, body, statuses, cancelled):
    _check(cancelled)
    try:
        return _github_get(path, cancelled, token=token, method="POST", body=body,
                           accepted_statuses=statuses)[0]
    except HTTPError as exc:
        if exc.code in (400, 401, 403, 404, 409, 422, 429):
            raise
        raise WriteUnconfirmed() from exc
    except Exception as exc:
        raise WriteUnconfirmed() from exc


def dispatch_workflow(target, cancelled):
    account, repository, workflow, ref, inputs = target
    if not ref.strip() or not isinstance(inputs, dict) or any(
            not isinstance(k, str) or type(v) not in (str, bool, int, float)
            for k, v in inputs.items()):
        raise ValueError("Invalid workflow ref or inputs")
    path = _repo_path(repository) + f"/actions/workflows/{_id(workflow)}"
    token = _verified_token(account, cancelled)
    current, _ = _github_get(path, cancelled, token=token)
    if current.get("id") != workflow:
        raise RecipeChanged()
    body = {"ref": ref.strip()}
    if inputs:
        body["inputs"] = inputs
    status = _post(path + "/dispatches", token, body, (200, 204), cancelled)
    return f"Workflow-Start angenommen (HTTP {status}). Run-Liste aktualisieren; Ausführung noch nicht bestätigt."


def change_run(target, cancelled):
    account, repository, workflow, run, attempt, status, conclusion, command = target
    _id(workflow)
    _id(attempt)
    path = _repo_path(repository) + f"/actions/runs/{_id(run)}"
    if command not in ("rerun-failed-jobs", "cancel"):
        raise ValueError("Unknown Actions command")
    token = _verified_token(account, cancelled)
    current, _ = _github_get(path, cancelled, token=token)
    actual = (current.get("id"), current.get("workflow_id"), current.get("run_attempt"),
              current.get("status"), current.get("conclusion") or "")
    if actual != (run, workflow, attempt, status, conclusion):
        raise RecipeChanged()
    if command == "cancel" and status == "completed":
        raise RecipeChanged()
    if command == "rerun-failed-jobs" and status != "completed":
        raise RecipeChanged()
    try:
        accepted = _post(path + "/" + command, token, None,
                         (202,) if command == "cancel" else (201,), cancelled)
    except WriteUnconfirmed:
        # Never infer ownership of a concurrent state transition or resend.
        try:
            _github_get(path, cancelled, token=token)
        except Exception:
            pass
        raise
    message = f"GitHub hat den Auftrag angenommen (HTTP {accepted})."
    try:
        after, _ = _github_get(path, cancelled, token=token)
        if after.get("id") == run and after.get("workflow_id") == workflow:
            return (message + f' Beobachtet: Versuch {after.get("run_attempt")}, '
                    f'Status {after.get("status")}, Ergebnis {after.get("conclusion") or "offen"}. '
                    'Run-Liste aktualisieren.')
    except Exception:
        pass
    return message + " Neuer Run-Zustand noch nicht bestätigt. Run-Liste aktualisieren."


def rerun_job(target, cancelled):
    """Repeat an explicitly selected job from the current observed attempt."""
    from .launchpad import PAGE_SIZE
    account, repository, workflow, run, attempt, job, offset, name, status, conclusion = target
    _id(workflow)
    _id(attempt)
    _id(job)
    if type(offset) is not int or offset < 0 or offset % PAGE_SIZE:
        raise ValueError("Invalid job page")
    base = _repo_path(repository)
    path = base + f"/actions/runs/{_id(run)}"
    token = _verified_token(account, cancelled)
    listing, _ = _github_get(path + f"/attempts/{attempt}/jobs", cancelled,
                             {"per_page": PAGE_SIZE, "page": offset // PAGE_SIZE + 1}, token)
    matches = [item for item in listing.get("jobs", ()) if item.get("id") == job]
    if len(matches) != 1:
        raise RecipeChanged("Job no longer present on selected attempt page")
    current = matches[0]
    if (current.get("run_id"), current.get("name"), current.get("status"),
            current.get("conclusion") or "") != (run, name, status, conclusion):
        raise RecipeChanged("Job identity or status changed")
    observed, _ = _github_get(path, cancelled, token=token)
    if (observed.get("id"), observed.get("workflow_id"), observed.get("run_attempt"),
            observed.get("status")) != (run, workflow, attempt, "completed") or status != "completed":
        raise RecipeChanged("Run attempt or status changed")
    try:
        accepted = _post(base + f"/actions/jobs/{job}/rerun", token, None, (201,), cancelled)
    except WriteUnconfirmed:
        try:
            _github_get(path, cancelled, token=token)
        except Exception:
            pass
        raise
    message = f"GitHub hat den Job-Neustart angenommen (HTTP {accepted})."
    try:
        after, _ = _github_get(path, cancelled, token=token)
        if after.get("id") == run and after.get("workflow_id") == workflow:
            return (message + f' Beobachtet: Versuch {after.get("run_attempt")}, '
                    f'Status {after.get("status")}. Ausführung noch nicht bestätigt.')
    except Exception:
        pass
    return message + " Neuer Run-Zustand noch nicht bestätigt. Run-Liste aktualisieren."
