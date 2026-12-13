"""Bounded, explicit multi-PPA build overview using existing read adapters."""
from datetime import datetime, timezone
import re

from .project_profiles import LP

from .dashboard_metrics import COUNTERS, DashboardMetrics
from .launchpad import BUILD_HEADERS, PAGE_SIZE, Cancelled, DetailPage, binary_build_row, public_session
from .ppa_admin import _check, _lookup, _public

ARCHIVES_PER_PAGE = 5
BUILDS_PER_ARCHIVE = 10


def _reason(exc):
    status = getattr(getattr(exc, "response", None), "status", getattr(exc, "code", None))
    return "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__


def multi_dashboard(account, names, offset, cancelled, state="", *, current=False, qualified=False):
    names = tuple(dict.fromkeys(names))
    # Explicit project PPA identities may span owners. Preserve the full
    # identity in each row; never merge same-named archives across owners.
    if qualified and any(not re.fullmatch(LP + "/" + LP, name) for name in names):
        raise ValueError("Invalid qualified PPA selection")
    if not names or offset < 0 or offset % PAGE_SIZE:
        raise ValueError("Invalid PPA selection or offset")
    start = offset // PAGE_SIZE * ARCHIVES_PER_PAGE
    group = names[start:start + ARCHIVES_PER_PAGE]
    if not group:
        raise ValueError("Empty PPA page")
    _check(cancelled)
    lp = public_session()
    observed = datetime.now(timezone.utc).isoformat(timespec="seconds")
    metrics, rows, notes = [], [], []
    for name in group:
        _check(cancelled)
        counters = {}
        errors = []
        try:
            owner, archive_name = name.split("/", 1) if qualified else (account, name)
            archive = _public(_lookup(lp, owner, archive_name))
        except Cancelled:
            raise
        except Exception as exc:
            errors.append("Archiv: " + _reason(exc))
            archive = None
        _check(cancelled)
        if current:
            metric = DashboardMetrics(name, (None,) * 5, observed, current=True)
            if archive is not None:
                try:
                    from .build_management import current_build_snapshot
                    local_rows, metric, note = current_build_snapshot(archive, name, cancelled, observed)
                    rows.extend(row for row in local_rows if not state or row.cells[4] == state)
                    errors.append(note)
                except Cancelled:
                    raise
                except Exception as exc:
                    errors.append("Build-Liste: " + _reason(exc))
            metrics.append(metric)
            notes.append(name + ": " + "; ".join(errors))
            continue
        if archive is not None:
            try:
                counters = archive.getBuildCounters(include_needsbuild=True)
                if not isinstance(counters, dict):
                    raise ValueError("Invalid counters")
            except Cancelled:
                raise
            except Exception as exc:
                counters = {}
                errors.append("Zähler: " + _reason(exc))
            _check(cancelled)
            try:
                batch = archive.getBuildRecords(**({"build_state": state} if state else {}))[:BUILDS_PER_ARCHIVE + 1]
                local_rows = []
                for build in batch[:BUILDS_PER_ARCHIVE]:
                    _check(cancelled)
                    local_rows.append(binary_build_row(build, name))
                rows.extend(local_rows)
                errors.append(f"{len(local_rows)} Builds" + (" (weitere vorhanden)" if len(batch) > BUILDS_PER_ARCHIVE else ""))
            except Cancelled:
                raise
            except Exception as exc:
                errors.append("Build-Liste: " + _reason(exc))
        metric = DashboardMetrics.from_counters(name, counters, observed)
        metrics.append(metric)
        notes.append(name + ": " + " / ".join(metric.display_values()) + " · " + "; ".join(errors))
    _check(cancelled)
    totals = tuple(sum(column) if all(value is not None for value in column) else None
                   for column in zip(*(metric.values for metric in metrics)))
    aggregate = DashboardMetrics(f"PPAs {start + 1}–{start + len(group)} von {len(names)}", totals, observed, current=current)
    if current:
        return DetailPage("PPA-übergreifend · Aktuelle Builds", BUILD_HEADERS, tuple(rows), offset,
                          start + len(group) < len(names),
                          "Aktueller Buildstand dieser PPA-Gruppe · " + (state or "Alle") + "\n" +
                          "\n".join(notes), dashboard_metrics=aggregate)
    summary = ("Zähler dieser PPA-Gruppe (nicht des gesamten Kontos): " + " / ".join(label for _, label, _ in COUNTERS)
               + "\n" + "\n".join(notes) + "\nBuild-Vorschau pro PPA · Filter: " + (state or "Alle")
               + " · vollständige Historie in der einzelnen PPA-Ansicht.")
    return DetailPage("PPA-übergreifendes Build-Dashboard", BUILD_HEADERS, tuple(rows), offset,
                      start + len(group) < len(names), summary, dashboard_metrics=aggregate)
