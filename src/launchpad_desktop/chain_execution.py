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
                ("draft", "active", "paused") or not isinstance(value.get("steps"), list)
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
                state, evidence = "build_receipt", " · ".join(filter(None, (build[0], build[1],
                    current.requested_build_state or build[2], current.requested_build_note)))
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
                state, evidence = "checked", target.state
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
