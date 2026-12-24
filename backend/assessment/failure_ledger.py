"""Recording what a run could not do, in the vocabulary a reader can act on.

The 20-run reproducibility study found one defect wearing five faces: a rate
limit, a parse error or a truncated reply each became a missing paper, an
abstaining axis or a templated description, with nothing in the record to say so.
A reader of those records could not tell an absent finding from an unasked
question — so "this paper proposed no statements" was indistinguishable from
"this paper was never successfully read".

This module is the single place that classifies a failure and writes it down.
Classification is by cause, from a closed vocabulary (``FAILURE_KINDS``): a kind
that meant "something went wrong" would be no better than the bare exception it
replaces.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from backend.models.evaluation import CallFailure, RunCompleteness, UnreadPaper

log = logging.getLogger(__name__)

#: Europe PMC article page, for a hand check of an unread paper.
_EPMC_ARTICLE_URL = "https://europepmc.org/article/PMC/{pmcid}"

#: Papers refused on licence grounds, never downloaded.
LICENCE_KINDS = ("not_open_licence", "licence_unknown")
#: Kinds that mean "never attempted": a paper in one of them is not a retrieval
#: failure, and is not retried on every retry.
NOT_ATTEMPTED_KINDS = ("not_requested", *LICENCE_KINDS)


def _is_store_error(exc: BaseException) -> bool:
    """True when ``exc`` came from Ponder's own embedded store.

    By type, not by message: DuckDB's exception hierarchy all descends from
    ``duckdb.Error``, and matching on wording would miss a release that rewords
    "connection is busy with another call". The import is local and guarded so
    that classification never fails because duckdb is absent.
    """
    try:
        import duckdb
    except Exception:   # noqa: BLE001 — classification must not raise
        return False
    return isinstance(exc, duckdb.Error)


def classify(exc: BaseException | None, *, status: int | None = None) -> str:
    """Map an exception or HTTP status onto a FAILURE_KINDS value.

    Order matters: a 429 is checked before the generic upstream bucket because
    "the run asked too fast" is a statement about the run, while a 500 from
    Europe PMC is a statement about the record. Conflating them is what let 68 of
    70 paper-level failures in the study be read as absent literature.
    """
    if status is not None:
        if status == 429:
            return "rate_limited"
        if status == 404:
            return "no_fulltext"
        if status == 500:
            return "unrenderable"
        if status >= 500 or status in (408, 409):
            return "upstream_error"
    if exc is None:
        return "error"
    name = exc.__class__.__name__
    text = str(exc)
    # Ponder's own store, checked FIRST and by type. A DuckDB refusal
    # ("connection is busy with another call") reaching fulltext.py's
    # ``except Exception`` used to be stored as ("upstream_error", ...), count
    # toward consecutive_unavailable and tell the user "Europe PMC did not
    # respond" for a database lock. A defect in Ponder must never be recorded
    # as a property of the literature.
    if _is_store_error(exc):
        return "store_error"
    if "429" in text or "rate limit" in text.lower() or "rate_limit" in text.lower():
        return "rate_limited"
    if name == "LLMCallExhausted":
        inner = getattr(exc, "last_error", None)
        return classify(inner) if inner is not None else "upstream_error"
    if name == "LLMTransientError" or any(
        tok in text for tok in ("503", "UNAVAILABLE", "overloaded", "529", "502", "504")
    ):
        return "upstream_error"
    if name in ("JSONDecodeError", "ValidationError") or "Expecting value" in text:
        return "unparseable"
    if "MAX_TOKENS" in text or "truncat" in text.lower():
        return "truncated"
    if "FullTextUnrenderable" in name:
        return "unrenderable"
    return "error"


def record_failure(record, *, stage: str, target: str = "",
                   exc: BaseException | None = None, status: int | None = None,
                   kind: str | None = None, message: str | None = None,
                   attempts: int = 0) -> CallFailure:
    """Append one classified failure to the record and return it."""
    entry = CallFailure(
        stage=stage,
        target=target or "",
        kind=kind or classify(exc, status=status),
        exception_class=exc.__class__.__name__ if exc is not None else "",
        message=(message if message is not None else str(exc))[:500] if (exc or message) else "",
        attempts=int(getattr(exc, "attempts", attempts) or attempts),
        at=datetime.now(timezone.utc),
    )
    record.failures.append(entry)
    log.info("run failure recorded: stage=%s target=%s kind=%s", entry.stage, entry.target, entry.kind)
    return entry


def failure_counts(record) -> dict[str, int]:
    """How many failures of each kind, for the completeness line and the report."""
    out: dict[str, int] = {}
    for f in record.failures or []:
        out[f.kind] = out.get(f.kind, 0) + 1
    return out


def _metadata_for(record, pmcid: str) -> dict:
    for art in record.articles_metadata or []:
        if str(art.get("pmcid", "")).strip() == pmcid:
            return art
    return {}


def build_unread_papers(record, *, queued_pmcids: list[str] | None = None,
                        contributing_pmcids: set[str] | None = None) -> list[UnreadPaper]:
    """The papers this run did not get evidence from, with enough detail to judge.

    Three populations, kept distinct because they mean different things:

    * queued but never indexed — a retrieval failure (404 / 500 / never requested);
    * indexed but extraction failed — a read failure, the one that masqueraded as
      absent literature;
    * indexed, read, and genuinely proposed nothing — NOT listed here. That is a
      finding about the paper, and listing it as unread would be the same
      conflation in the opposite direction.
    """
    indexed = {str(p).strip() for p in (record.pmcids_retrieved or []) if str(p).strip()}
    queued = [str(p).strip() for p in (queued_pmcids or []) if str(p).strip()]
    by_target: dict[str, CallFailure] = {}
    for f in record.failures or []:
        if f.target and f.target not in by_target:
            by_target[f.target] = f

    out: list[UnreadPaper] = []
    seen: set[str] = set()

    def _add(pmcid: str, kind: str, detail: str, attempts: int) -> None:
        if pmcid in seen:
            return
        seen.add(pmcid)
        meta = _metadata_for(record, pmcid)
        out.append(UnreadPaper(
            pmcid=pmcid,
            title=str(meta.get("title", "") or ""),
            journal=str(meta.get("journal", "") or ""),
            year=str(meta.get("year", "") or ""),
            kind=kind, detail=detail[:300], attempts=attempts,
            url=_EPMC_ARTICLE_URL.format(pmcid=pmcid),
        ))

    # 1. Queued but never indexed.
    for pmcid in queued:
        if pmcid in indexed:
            continue
        f = by_target.get(pmcid)
        _add(pmcid, f.kind if f else "not_requested",
             f.message if f else "Never requested: the walk stopped once the full-text target was met.",
             f.attempts if f else 0)

    # 2. Indexed, but a read failed.
    for pmcid, f in by_target.items():
        if pmcid in indexed and f.stage in ("extraction", "study_records"):
            _add(pmcid, f.kind, f.message, f.attempts)

    out.sort(key=lambda u: (u.kind, u.pmcid))
    return out


def compute_completeness(record, *, queued: int | None = None,
                         threshold_fraction: float = 0.05) -> RunCompleteness:
    """Fill ``record.completeness`` from the counts the run already recorded.

    ``partial`` is set when the unread fraction exceeds the threshold, UNLESS an
    operator has already accepted the run as complete — an acceptance recorded
    earlier must not be silently revoked by a recount.
    """
    pc = record.prisma_counts or {}
    q = int(queued if queued is not None else (pc.get("fulltext_queued") or 0))
    indexed = len({str(p) for p in (record.pmcids_retrieved or []) if str(p).strip()})
    contributed = len({
        s.span.pmcid for s in (record.statements or [])
        if getattr(s, "span", None) and s.span.pmcid
    })
    # The cap the run was configured with. `queued` is how many candidates the
    # search produced; the cap is how many the operator asked for. Conflating
    # them made a run that read exactly its cap report as two-thirds abandoned.
    cap = None
    try:
        caps = ((record.run_fingerprint or {}).get("caps")
                if isinstance(record.run_fingerprint, dict)
                else getattr(record.run_fingerprint, "caps", None)) or {}
        if caps.get("MAX_FULL_TEXT"):
            cap = int(caps["MAX_FULL_TEXT"])
    except Exception:   # noqa: BLE001 \u2014 an unreadable fingerprint must not break the count
        cap = None
    target = min(q, cap) if cap else q

    # Queued and never requested: the walk stopped because the target was met.
    # That is where the operator drew the line, not a paper the run failed to get.
    beyond_cap = sum(1 for u in (record.unread_papers or [])
                     if getattr(u, "kind", "") == "not_requested")
    # Requested and not retrieved. These ARE gaps in what the run intended to read.
    retrieval_failed = sum(1 for u in (record.unread_papers or [])
                           if getattr(u, "kind", "") not in ("", *NOT_ATTEMPTED_KINDS))

    # Unread counts only what the run was ASKED to read and did not: the target
    # minus what it indexed, floored at zero, plus papers it read but could not
    # extract from.
    unread = max(0, target - indexed) + sum(
        1 for f in (record.failures or [])
        if f.stage in ("extraction", "study_records") and f.kind not in NOT_ATTEMPTED_KINDS
        and f.target in {str(p) for p in (record.pmcids_retrieved or [])}
    )
    prior = record.completeness
    accepted_by = getattr(prior, "accepted_as_complete_by", None) if prior else None
    comp = RunCompleteness(
        queued=q, indexed=indexed, contributed=contributed, unread=unread,
        full_text_cap=cap, beyond_cap=beyond_cap, retrieval_failed=retrieval_failed,
        threshold_fraction=threshold_fraction,
        accepted_as_complete_by=accepted_by,
        accepted_as_complete_at=getattr(prior, "accepted_as_complete_at", None) if prior else None,
        accepted_as_complete_note=getattr(prior, "accepted_as_complete_note", "") if prior else "",
    )
    comp.partial = bool(
        q and (comp.fraction_unread > threshold_fraction) and not accepted_by
    )
    record.completeness = comp
    return comp


def completeness_sentence(record) -> str:
    """One sentence stating what the run read, for the report and the UI banner."""
    c = record.completeness
    if c is None or not c.queued:
        return "Run completeness was not recorded."
    counts = failure_counts(record)
    causes = ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in sorted(counts.items())) or "no recorded failures"
    state = "partial" if c.partial else "complete"
    accepted = ""
    if c.accepted_as_complete_by:
        accepted = (
            f" Declared complete by an authorised reviewer with "
            f"{c.unread} paper(s) still unread"
            + (f": {c.accepted_as_complete_note}" if c.accepted_as_complete_note else "")
            + "."
        )
    # The cap first, because it is what the run was asked to do. "Read 60 of 151
    # queued" invites the reading that 91 papers were abandoned; "read 60 of the
    # 60 full texts the cap allowed" says what actually happened.
    if c.full_text_cap and c.queued > c.full_text_cap:
        head = (
            f"Read {c.indexed} of the {c.target} full text(s) the cap allowed "
            f"(full-text read limit {c.full_text_cap}) from {c.queued} queued candidate(s); "
            f"{c.contributed} contributed at least one statement"
        )
        tail = (
            f" {c.beyond_cap} candidate(s) were never requested because the cap was "
            f"met, and {c.retrieval_failed} could not be retrieved."
        )
    else:
        head = (
            f"Read {c.indexed} of {c.queued} queued paper(s) ({c.contributed} "
            f"contributed at least one statement)"
        )
        tail = ""
    refused = sum(1 for u in (record.unread_papers or []) if u.kind in LICENCE_KINDS)
    if refused:
        tail += (f" {refused} candidate(s) were not downloaded because their licence "
                 "is not on the full-text allow list or could not be read.")
    return (
        f"{head}; {c.unread} unread. Run state: {state} "
        f"(threshold {c.threshold_fraction:.0%} of what the run was asked to read)."
        f"{tail} Recorded failures: {causes}.{accepted}"
    )
