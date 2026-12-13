"""Local chain execution intent; remote owners remain authoritative."""
from dataclasses import dataclass, asdict, replace
from datetime import datetime, timezone
from hashlib import sha256
import json
import re

from .preflight import _chain_steps, package_chain_page
from .package_refresh import (ACTIONABLE, _read_build_receipt, _read_receipt,
                              _repair_target_matches, advance_refresh, observe_requested_build)
from .launchpad import RecipeChanged, Cancelled


@dataclass(frozen=True)
class ChainStep:
    index: int
    state: str
    action: str = ""
    evidence: str = ""


@dataclass(frozen=True)
class ChainReadback:
    page: object
    steps: tuple[ChainStep, ...]


def execution_key(account):
    return "package_chain/execution/v1/" + account.casefold()


def load_execution(settings, account, raw):
    default = {"plan": sha256(raw.encode()).hexdigest(), "phase": "draft", "checked_at": "", "steps": []}
    try:
        value = json.loads(settings.value(execution_key(account), "", type=str))
        if (value.get("plan") != default["plan"] or value.get("phase") not in
                ("draft", "active", "paused", "complete") or not isinstance(value.get("steps"), list)
                or not isinstance(value.get("checked_at"), str)):
            return default
        if any(not isinstance(s, dict) or type(s.get("index")) is not int
               or not isinstance(s.get("state"), str) for s in value["steps"]):
            return default
        return value
    except (ValueError, TypeError, AttributeError):
        return default


def save_execution(settings, account, value):
    settings.setValue(execution_key(account), json.dumps(value, ensure_ascii=False))
    settings.sync()


def remember_readback(settings, account, raw, readback):
    value = load_execution(settings, account, raw)
    value["checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    # Stored observations never carry actionable authority.
    value["steps"] = [asdict(replace(step, action="")) for step in readback.steps]
    save_execution(settings, account, value)


def remember_dispatch(settings, account, raw, index, evidence):
    value = load_execution(settings, account, raw)
    value["steps"] = [step for step in value["steps"] if step["index"] != index]
    value["steps"].append(asdict(ChainStep(index, "unconfirmed", evidence=evidence)))
    save_execution(settings, account, value)


def _setup_evidence(account, cache, target):
    from .project_assistant import PackageSetupPlan
    if cache is None:
        return ""
    for job_id, record in cache.list_package_setups(account):
        setup = PackageSetupPlan.from_payload(record["plan"])
        recipe = record["steps"].get("recipe", {}).get("link") or setup.recipe_link
        if (setup.job_id != job_id or setup.account.casefold() != account.casefold()
                or setup.source.github.casefold() != target.github.casefold()
                or setup.source.branch != target.branch or setup.source.head != target.github_sha
                or recipe != target.recipe or setup.recipe.text != target.text
                or setup.recipe.target != target.archive or not setup.first_build):
            continue
        name = next((name for link, name in setup.series_names if link == target.series), "")
        if not name:
            continue
        receipt = record["steps"].get("build:" + name, {})
        if receipt.get("state") in ("accepted", "unconfirmed", "observed"):
            return "Einrichtungsauftrag · " + receipt["state"] + " · " + receipt.get("link", "")
        if not record.get("complete") and not record.get("cancelled"):
            return "Passender Einrichtungsauftrag ist noch aktiv."
    return ""


def _owner(recipe):
    match = re.fullmatch(r"https://api\.launchpad\.net/devel/~([a-z0-9][a-z0-9.+-]*)/\+recipe/[a-z0-9][a-z0-9.+-]*", recipe)
    return match.group(1) if match else ""


def inspect_chain(account, raw, cancelled, cache, repairs=()):
    """Fresh read and exact receipt correlation, without writing remotely."""
    observed = {}
    page = package_chain_page(raw, cancelled, observations_out=observed)
    if not observed:
        return ChainReadback(page, ()), {}
    _, steps = _chain_steps(raw)
    result = []
    for i, step in enumerate(steps):
        if cancelled.is_set():
            raise Cancelled()
        state, target = observed[i]
        action, evidence = "", ""
        if state == "published":
            evidence = "Geplanter Quellstand und Veröffentlichung bestätigt."
        elif target is not None:
            owner = _owner(target.recipe)
            build, bw = _read_build_receipt(cache, owner, target)
            imp, iw = _read_receipt(cache, owner, target)
            repair = next((phase for receipt, phase, _ in repairs
                           if phase in ("waiting", "paused", "failed", "stopped")
                           and _repair_target_matches(receipt, target)), "")
            try:
                setup = _setup_evidence(account, cache, target)
            except Exception:
                setup = ""
                bw = bw or "Einrichtungsbelege nicht lesbar."
            if bw or iw:
                state, evidence = "unknown", " ".join(filter(None, (bw, iw)))
            elif repair:
                state, evidence = "repair", "Passender Reparaturauftrag · " + repair
            elif build and build[0] in ("accepted", "unconfirmed"):
                current = observe_requested_build(replace(target, build_receipt=build), cancelled)
                from .build_management import FAILED_BUILD_STATES
                remote_state = current.requested_build_state or build[2]
                state = "failed" if remote_state in FAILED_BUILD_STATES else "build_receipt"
                evidence = " · ".join(filter(None, (build[0], build[1], remote_state, current.requested_build_note)))
            elif setup:
                state, evidence = "setup", setup
            elif imp and target.imported_sha != target.github_sha:
                state, evidence = "import_receipt", "Importbeleg · " + imp["outcome"]
            elif target.state in ACTIONABLE:
                waiting = [steps[p]["name"] for p in step["needs"] if observed[p][0] != "published"]
                if waiting:
                    state, evidence = "dependency_wait", "Warte auf Veröffentlichung: " + ", ".join(waiting)
                elif not step["layer"]:
                    state, evidence = "dependency_wait", "Reihenfolge ungeklärt."
                elif cache is None or not owner:
                    state, evidence = "unknown", "Lokaler Auftragsbeleg oder Rezeptidentität fehlt."
                else:
                    state, action = "ready", target.state
                    evidence = "Einzelschritt kann ausdrücklich bestätigt werden."
            else:
                state, evidence = ("failed" if target.state == "failed" or target.binary_build_state == "failed"
                                   else "checked"), target.state
        result.append(ChainStep(i, state, action, evidence))
    return ChainReadback(page, tuple(result)), observed


def execute_chain_step(account, raw, index, action, cancelled, cache, repairs=()):
    readback, observed = inspect_chain(account, raw, cancelled, cache, repairs)
    step = next((s for s in readback.steps if s.index == index), None)
    if step is None or step.state != "ready" or step.action != action or action not in ACTIONABLE:
        raise RecipeChanged("Paketkettenziel oder nächster Schritt geändert. Plan erneut prüfen.")
    target = observed[index][1]
    return advance_refresh(account, target, cancelled, cache=cache,
                           owner=_owner(target.recipe), repair_phase=action)


@dataclass(frozen=True)
class ChainTick:
    readback: ChainReadback
    phase: str
    message: str
    attempted: tuple = ()
    dispatched: int = -1


def automatic_chain_tick(account, raw, attempted, cancelled, cache, repairs=()):
    """A single confirmed session pass; at most one existing writer call.

    No action is selected from persisted observations. Direct dependencies
    must be freshly published; unresolved external dependencies are disclosed
    by the existing preflight and are not an APT-resolution guarantee.
    """
    readback, observed = inspect_chain(account, raw, cancelled, cache, repairs)
    rows = readback.steps
    if not rows or any(s.state in ("changed", "failed") for s in rows):
        return ChainTick(readback, "paused", "Paketkette angehalten: Ziel geändert oder Build fehlgeschlagen.", attempted)
    if all(s.state == "published" for s in rows):
        return ChainTick(readback, "complete", "Alle geplanten Paketstände sind veröffentlicht.", attempted)
    # Unknown observations cannot prove readiness, but unrelated confirmed
    # targets need not wait for them. The dependency check in inspect_chain
    # still requires exact publication of every direct predecessor.
    _, plan = _chain_steps(raw)
    ready = sorted((s for s in rows if s.state == "ready"),
                   key=lambda s: (plan[s.index]["layer"], s.index))
    if not ready:
        return ChainTick(readback, "waiting", "Paketkette wartet auf bestätigten Paketstand.", attempted)
    step = ready[0]
    key = (step.index, step.action)
    if key in attempted:
        return ChainTick(readback, "paused", "Einzelschritt bereits versucht; Status manuell prüfen.", attempted)
    # The existing writer persists the unconfirmed receipt before POST and
    # revalidates the target itself. Never loop or replay a POST in this pass.
    target = observed[step.index][1]
    result = advance_refresh(account, target, cancelled, cache=cache,
                             owner=_owner(target.recipe), repair_phase=step.action)
    updated = ChainReadback(readback.page, tuple(
        ChainStep(s.index, "unconfirmed", evidence=str(result)) if s.index == step.index else s
        for s in rows))
    return ChainTick(updated, "dispatched", str(result), (*attempted, key), step.index)


def chain_failure_choices(account, raw, index, cancelled, cache, repairs=()):
    """Resolve the selected failure from fresh exact target evidence."""
    readback, observed = inspect_chain(account, raw, cancelled, cache, repairs)
    step = next((s for s in readback.steps if s.index == index), None)
    if step is None or step.state != "failed":
        raise RecipeChanged("Kein aktueller Buildfehler für dieses Planziel bestätigt.")
    target = observed[index][1]
    if target is None:
        raise RecipeChanged("Planziel geändert.")
    from .build_management import FAILED_BUILD_STATES
    build, warning = _read_build_receipt(cache, _owner(target.recipe), target)
    if build and not warning and build[0] == "accepted" and build[1]:
        current = observe_requested_build(replace(target, build_receipt=build), cancelled)
        if current.requested_build_state in FAILED_BUILD_STATES:
            return ((build[1], "recipe", "", target.recipe, current.requested_build_state),)
    choices = tuple((f.link, f.kind, f.log_url, target.recipe, f.state)
                    for f in target.failed_builds if f.link and f.state in FAILED_BUILD_STATES
                    and ((f.kind == "recipe" and target.state == "failed")
                         or (f.kind == "binary" and target.binary_build_state == "failed")))
    if not choices:
        raise RecipeChanged("Kein exakter fehlgeschlagener Build belegt; Paketstatus erneut prüfen.")
    return choices


@dataclass(frozen=True)
class ChainRepairProposal:
    raw: str
    replacement: str
    changes: tuple[tuple[int, str, str, str, str], ...]


def _repair_replaces_step(receipt, step, target):
    """Match both the old plan and the new confirmed repair, not just names."""
    p = receipt.repair
    if p.component or not _repair_target_matches(receipt, target):
        return False
    if (step["github"].casefold(), step["repository"], step["recipe"], step["archive"], step["series"]) != (
            target.github.casefold(), target.repository, target.recipe, target.archive, target.series):
        return False
    if p.recipe_update:
        old_branch, old_sha = p.recipe_update.previous_branch, p.recipe_update.previous_head
        # The old recipe text is available for branch-switch provenance.
        old = replace(target, branch=old_branch, github_sha=old_sha,
                      text=p.recipe_update.previous_text)
    else:
        old_branch, old_sha = p.branch, p.base_sha
        old = replace(target, github_sha=old_sha)
    from .preflight import _chain_identity
    return (step["branch"] == old_branch and step["sha"] == old_sha
            and step["identity"] == _chain_identity(old))


def propose_chain_repair(raw, index, cancelled, repairs):
    """Rebase only proven published repairs, then refresh the bounded graph."""
    from .preflight import inspect_targets, project_dependency_graph, package_chain_draft
    plan, steps = _chain_steps(raw)
    if not 0 <= index < len(steps):
        raise RecipeChanged("Planziel fehlt.")
    observed, changed = {}, {}
    package_chain_page(raw, cancelled, observations_out=observed, changed_out=changed)
    targets, changes = [], []
    for i, step in enumerate(steps):
        if cancelled.is_set():
            raise Cancelled()
        state, target = observed[i]
        if state == "changed":
            target = changed.get(i)
            if (target is None or target.state != "package_current"
                    or target.published_sha != target.github_sha
                    or target.binary_publication_state != "observed"
                    or not any(phase == "published" and _repair_replaces_step(receipt, step, target)
                               for receipt, phase, _ in repairs)):
                raise RecipeChanged("Geänderter Planstand ohne passende bestätigte Reparaturveröffentlichung: " + step["name"])
            changes.append((i, step["branch"], step["sha"], target.branch, target.github_sha))
        if target is None:
            raise RecipeChanged("Planziel nicht bestätigt: " + step["name"])
        targets.append(target)
    if not any(i == index for i, *_ in changes):
        raise RecipeChanged("Für dieses Ziel liegt kein neuer bestätigter Reparaturstand vor.")
    reports, skipped = inspect_targets(targets, cancelled)
    if skipped or len(reports) != len(targets) or not all(r.control_verified for r in reports):
        raise RecipeChanged("Paketmetadaten nach Reparatur nicht vollständig bestätigt; Vorabprüfung öffnen.")
    if any(r.target.identity != t.identity for r, t in zip(reports, targets)):
        raise RecipeChanged("Quellstand während Vorabprüfung geändert.")
    graph = project_dependency_graph(reports)
    replacement = package_chain_draft(reports, graph, plan.get("skipped", 0), plan.get("scope", ""))
    return ChainRepairProposal(raw, replacement, tuple(changes))
