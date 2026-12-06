"""Shared copy dispatch and bounded sequential batches; no new API owner."""
from dataclasses import dataclass

from .launchpad import Cancelled, PAGE_SIZE
from .operations import CopyRequest, check_copy, copy_package


OPEN_STATES = frozenset(("accepted", "unconfirmed", "source_published"))


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def batch_requests(source, publications, target, series, include_binaries):
    if not source or not target or source == target or not series:
        raise ValueError("Invalid copy destination")
    if not publications or len(publications) > PAGE_SIZE:
        raise ValueError("Invalid selection size")
    if any(p.status != "Published" for p in publications):
        raise ValueError("Expected published source packages")
    return tuple(dict.fromkeys(CopyRequest(source, target, p.name, p.version, p.series,
                                            series, p.pocket, include_binaries)
                               for p in publications))


def submit_copy(account, request, cancelled, cache, previous):
    """The same decision for a single copy and a batch item."""
    _check(cancelled)
    if previous is not None and previous.state in OPEN_STATES:
        return check_copy(account, previous, cancelled)
    return copy_package(account, request, cancelled,
                        record_intent=(lambda r: cache.save_copy(account, r)) if cache is not None else None)


@dataclass(frozen=True)
class BatchOutcome:
    request: CopyRequest
    state: str
    note: str = ""


def copy_batch(account, requests, cancelled, cache, publish, summarize):
    requests = tuple(dict.fromkeys(requests))
    if not requests or len(requests) > PAGE_SIZE:
        raise ValueError("Invalid batch size")
    _check(cancelled)
    previous = {r.request: r for r in cache.load_copies(account)} if cache is not None else {}
    outcomes = []
    for request in requests:
        _check(cancelled)
        try:
            result = submit_copy(account, request, cancelled, cache, previous.get(request))
        except Cancelled:
            raise
        except Exception as exc:
            outcomes.append(BatchOutcome(request, "error", summarize(exc)))
            continue
        note = ""
        if cache is not None:
            try:
                cache.save_copy(account, result)
            except Exception as exc:
                note = "Kopierstatus lokal nicht gespeichert: " + summarize(exc)
                publish("warning", note)
        previous[request] = result
        outcomes.append(BatchOutcome(request, result.state, note))
        publish("copy_result", result)
    return tuple(outcomes)
