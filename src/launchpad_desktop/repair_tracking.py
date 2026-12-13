"""Local read-only repair tracking; persisted observations never authorize writes."""
from dataclasses import asdict
from hashlib import sha256
import json

from .package_refresh import (PackagingRepair, PackagingComponent, RecipeBranchUpdate,
                              RepairReceipt, repair_progress)


IDENTITY_FIELDS = ("repository", "branch", "base_sha", "head", "repo_id", "lp_repository",
                   "recipe", "recipe_owner", "recipe_text", "import_link", "archive", "series",
                   "attempt")


def tracking_scope(account, actor):
    return "repair_tracking/" + sha256(json.dumps([account, actor]).encode()).hexdigest()


def tracking_key(receipt):
    p = receipt.repair
    return (p.repository, p.recipe, p.archive, p.series, receipt.commit)


def encode_receipt(receipt):
    p = receipt.repair
    data = {field: getattr(p, field) for field in IDENTITY_FIELDS}
    if p.component:
        data["component"] = asdict(p.component)
    if p.recipe_update:
        data["recipe_update"] = asdict(p.recipe_update)
    return {"repair": data, "commit": receipt.commit}


def decode_receipt(data):
    raw = data["repair"]
    args = {field: raw[field] for field in IDENTITY_FIELDS}
    if raw.get("component"):
        args["component"] = PackagingComponent(**raw["component"])
    if raw.get("recipe_update"):
        update = dict(raw["recipe_update"])
        update["series"] = tuple(update["series"])
        args["recipe_update"] = RecipeBranchUpdate(**update)
    # Never restore a patch, source contents or permission to write.
    return RepairReceipt(PackagingRepair(before="", after="", diff="",
                                         auto_followup=False, **args), data["commit"])


def load_tracking(settings, scope):
    try:
        values = json.loads(settings.value(scope, "[]", type=str))
        if not isinstance(values, list):
            return []
    except (ValueError, TypeError):
        return []
    records = []
    for row in values:
        try:
            receipt = decode_receipt(row["receipt"])
            if row["phase"] not in ("waiting", "paused", "published", "failed", "stopped"):
                continue
            records.append((receipt, row["phase"], str(row.get("signature", ""))))
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    return records


def save_tracking(settings, scope, records):
    settings.setValue(scope, json.dumps([
        {"receipt": encode_receipt(receipt), "phase": phase, "signature": signature}
        for receipt, phase, signature in records], ensure_ascii=False))
    settings.sync()


def record_tracking(settings, scope, receipt, phase=None, signature=None, *, create=False):
    """Update an exact target; return (changed, old phase) for UI and notifications."""
    records = load_tracking(settings, scope)
    key = tracking_key(receipt)
    for index, (old, old_phase, old_signature) in enumerate(records):
        if tracking_key(old) != key:
            continue
        next_phase = old_phase if phase is None else phase
        next_signature = old_signature if signature is None else signature
        if ((next_phase, next_signature) == (old_phase, old_signature)
                and encode_receipt(old) == encode_receipt(receipt)):
            return False, old_phase
        records[index] = (receipt, next_phase, next_signature)
        save_tracking(settings, scope, records)
        return True, old_phase
    if create:
        records.append((receipt, phase or "waiting", signature or ""))
        save_tracking(settings, scope, records)
        return True, ""
    return False, ""


def observation_signature(receipt, page, cycle=None):
    rows, summary = repair_progress(receipt, page, cycle, german=False)
    return json.dumps([rows, summary], ensure_ascii=False)
