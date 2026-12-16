"""Local read-only repair tracking; persisted observations never authorize writes."""
from dataclasses import asdict, replace
from hashlib import sha256
import json

from .package_refresh import (PackagingRepair, PackagingComponent, RecipeBranchUpdate,
                              RepairReceipt, repair_progress, PackagingRepairRow,
                              RepairExistingSourceRow, RepairSourceRow)


IDENTITY_FIELDS = ("repository", "branch", "base_sha", "head", "repo_id", "lp_repository",
                   "recipe", "recipe_owner", "recipe_text", "import_link", "archive", "series",
                   "attempt")
EVIDENCE_FIELDS = ("failure_signature", "failure_kind", "failure_architecture", "failure_build", "fix_digest")


def _digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def failure_signature(preview):
    """Exact recognized evidence, without raw log storage or line-number noise."""
    if preview is None:
        return ""
    findings = sorted({(f.code, " ".join(line.split()))
                       for f in preview.findings for _, line in f.evidence if line.strip()})
    missing = sorted({p.removeprefix("./") for p in preview.missing_install_files if p})
    if not findings and not missing:
        return ""
    return _digest(json.dumps([1, findings, missing], ensure_ascii=False, separators=(",", ":")))


def repair_fix_digest(repair):
    # A recorded digest is only provenance, never an editable patch.
    return _digest(repair.diff) if repair.diff else repair.fix_digest


def stamp_repair_evidence(rows, preview, kind, architecture, build_link):
    signature = failure_signature(preview)
    if not signature or kind not in ("recipe", "binary"):
        return tuple(rows)
    def stamp(repair):
        return replace(repair, failure_signature=signature, failure_kind=kind,
                       failure_architecture=str(architecture or ""), failure_build=build_link,
                       fix_digest=repair_fix_digest(repair))
    return tuple(replace(row, reviewed=stamp(row.reviewed))
                 if isinstance(row, (PackagingRepairRow, RepairExistingSourceRow)) and row.reviewed
                 else replace(row, target=stamp(row.target))
                 if isinstance(row, RepairSourceRow) and row.target else row for row in rows)


def known_repair_matches(rows, records):
    """Annotate only an independently reverified candidate with exact historical provenance.

    No historical patch is restored; only a published receipt, same failure and
    exact target/configuration, and the same fix content or existing commit match.
    """
    matches = []
    for row in rows:
        if not isinstance(row, (PackagingRepairRow, RepairExistingSourceRow)) or not row.reviewed:
            continue
        p = row.reviewed
        if not p.failure_signature or not p.repo_id or p.component:
            continue
        for receipt, phase, _ in reversed(records):
            old = receipt.repair
            if phase != "published" or old.component or not old.failure_signature:
                continue
            fields = ("repo_id", "lp_repository", "recipe", "recipe_owner", "recipe_text", "import_link",
                      "archive", "series", "branch", "failure_signature", "failure_kind", "failure_architecture")
            if p.repository.casefold() != old.repository.casefold() or any(
                    not getattr(p, f) and f != "failure_architecture" or getattr(p, f) != getattr(old, f)
                    for f in fields):
                continue
            if isinstance(row, RepairExistingSourceRow):
                if p.head != receipt.commit:
                    continue
            elif not repair_fix_digest(p) or repair_fix_digest(p) != repair_fix_digest(old):
                continue
            matches.append((row, receipt))
            break
    return tuple(matches)


def _observed_failures(signature):
    """Only structured, previously observed failure identities; old records remain readable."""
    try:
        data = json.loads(signature)
        if not isinstance(data, list) or len(data) != 3 or not isinstance(data[2], list):
            return ()
        return tuple((item[0], item[1]) for item in data[2]
                     if isinstance(item, list) and len(item) == 2
                     and item[0] in ("recipe", "binary") and isinstance(item[1], str) and item[1])
    except (ValueError, TypeError):
        return ()


def sync_job_repair(job, records, account):
    """Follow a unique observed repair lineage, never infer from timestamps."""
    from .package_refresh import MAX_REPAIR_ATTEMPTS
    if not (account and job.sync_build and job.sync_recipe and job.sync_series
            and job.sync_imports and job.sync_text):
        return None
    imports = tuple((lp, github.casefold(), branch, sha, link)
                    for lp, github, branch, sha, link in job.sync_imports)
    def candidates(refs, failures):
        matches = []
        for receipt, phase, signature in records:
            p = receipt.repair
            if ((p.failure_kind, p.failure_build) not in failures
                    or p.recipe != job.sync_recipe or p.archive != job.archive
                    or p.series != job.sync_series or p.recipe_owner.casefold() != account.casefold()
                    or p.recipe_text != job.sync_text or p.recipe_update):
                continue
            component = (p.lp_repository, p.repository.casefold(), p.branch, p.base_sha, p.import_link)
            if p.component:
                root = p.component
                if (len(refs) != 2 or component != refs[1]
                        or refs[0][:4] != (root.root_repository, root.root_github.casefold(),
                                            root.root_branch, root.root_sha)):
                    continue
            elif len(refs) != 1 or refs[0] != component:
                continue
            matches.append((receipt, phase, signature))
        return matches
    matches = candidates(imports, (("recipe", job.sync_build),))
    if len(matches) != 1:
        return None
    current = matches[0]
    seen = {tracking_key(current[0])}
    for _ in range(MAX_REPAIR_ATTEMPTS - 1):
        receipt, phase, signature = current
        if phase not in ("failed", "stopped"):
            break
        failures = _observed_failures(signature)
        if not failures:
            break
        lp, github, branch, _, link = imports[-1]
        imports = (*imports[:-1], (lp, github, branch, receipt.commit, link))
        matches = candidates(imports, failures)
        if len(matches) != 1:
            break
        successor = matches[0]
        if tracking_key(successor[0]) in seen or successor[0].commit == receipt.commit:
            break
        seen.add(tracking_key(successor[0]))
        current = successor
    return current


def tracking_scope(account, actor):
    return "repair_tracking/" + sha256(json.dumps([account, actor]).encode()).hexdigest()


def tracking_key(receipt):
    p = receipt.repair
    return (p.repository, p.recipe, p.archive, p.series, receipt.commit)


def encode_receipt(receipt):
    p = receipt.repair
    data = {field: getattr(p, field) for field in IDENTITY_FIELDS}
    data.update({field: getattr(p, field) for field in EVIDENCE_FIELDS})
    data["fix_digest"] = repair_fix_digest(p)
    if p.component:
        data["component"] = asdict(p.component)
    if p.recipe_update:
        data["recipe_update"] = asdict(p.recipe_update)
    return {"repair": data, "commit": receipt.commit}


def decode_receipt(data):
    raw = data["repair"]
    args = {field: raw[field] for field in IDENTITY_FIELDS}
    args.update({field: str(raw.get(field, "")) for field in EVIDENCE_FIELDS})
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
        # A later status-only read (or an old client) must not erase the
        # provenance collected for the same exact receipt.
        if old.repair.failure_signature and not receipt.repair.failure_signature:
            receipt = replace(receipt, repair=replace(receipt.repair, **{
                field: getattr(old.repair, field) for field in EVIDENCE_FIELDS}))
        next_phase = old_phase if phase is None else phase
        next_signature = old_signature if signature is None else signature
        # A later read can lose the old target after a corrective commit moves HEAD.
        # Preserve its already observed failed-build identities for lineage only.
        if signature is not None and not _observed_failures(signature) and _observed_failures(old_signature):
            try:
                current = json.loads(signature)
                if isinstance(current, list) and len(current) == 2:
                    next_signature = json.dumps([*current, _observed_failures(old_signature)], ensure_ascii=False)
            except (TypeError, ValueError):
                pass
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
    failures = [(f.kind, f.link) for f in getattr(page, "new_failures", ()) if f.link] if getattr(page, "phase", "") == "failed" else []
    return json.dumps([rows, summary, failures] if failures else [rows, summary], ensure_ascii=False)
