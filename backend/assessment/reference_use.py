"""Which papers an assessment actually uses, and why the others are not listed.

The reference list of an assessment (AOP, KE or KER) names only papers the
assessment rests on. Every other paper the run met is kept, in a separate
'References not used' list, each with one reason from a closed vocabulary.

A paper is USED when any of these holds:

* a live statement of it (not rejected, not scope-excluded) is cited by a topic,
  a rating, or, for a key event, a field sentence;
* it is named in a topic table row, a group row or a measurement;
* it is named in a live rating override or in a reviewer reference.

Everything here is pure: it reads a record and returns a partition.
"""

from __future__ import annotations

from pydantic import BaseModel

from backend.assessment.apa import plain_title

#: Reason -> reader-facing label. The keys are the closed vocabulary. The first
#: group reuses ``FAILURE_KINDS`` / ``UnreadPaper.kind`` values.
REASON_LABELS: dict[str, str] = {
    "not_open_licence": "Not read: the licence does not allow full-text use.",
    "licence_unknown": "Not read: the licence could not be determined.",
    "no_fulltext": "Not read: no open full text is available.",
    "unrenderable": "Not read: the source holds the record but would not serve its text.",
    "upstream_error": "Not read: the source did not respond.",
    "not_requested": "Not read: the full-text limit was reached first.",
    "extraction_failed": "Read, but statement extraction failed.",
    "review_excluded": "Excluded: a review or guideline, and reviews were not selected.",
    "no_statement_extracted": "Read, but no statement was proposed from it.",
    "quotes_not_verified": "Read, but no proposed quote could be verified in the text.",
    "statements_rejected_by_reviewer": "Its statements were all rejected by a reviewer.",
    "statements_scope_excluded": "Its statements fall outside the scope of this assessment.",
    "statements_not_selected": "Its statements were admitted but not selected for rating.",
    "statement_not_cited": "Its statements were admitted but nothing in the assessment cites them.",
    "metadata_only": "Only its metadata was held; the text was not read.",
}

#: Failure kinds that are not in the vocabulary above, mapped onto it.
_KIND_MAP = {
    "rate_limited": "upstream_error",
    "store_error": "upstream_error",
    "unparseable": "extraction_failed",
    "truncated": "extraction_failed",
    "error": "extraction_failed",
}

#: Strongest first; the 'via' of a paper cited in several ways.
_VIA_ORDER = ("statement_cited", "table_or_group_reference",
              "override_reference", "reviewer_reference_read")


class UsedRef(BaseModel):
    pmcid: str
    statement_ids: list[str] = []
    via: str


class UnusedRef(BaseModel):
    pmcid: str
    reason: str
    detail: str = ""
    title: str = ""


class RefPartition(BaseModel):
    used: list[UsedRef] = []
    unused: list[UnusedRef] = []


def note_exclusion(record, pmcid: str, reason: str, detail: str = "") -> None:
    """Record why a paper was dropped. The first reason given for a paper stands."""
    if pmcid:
        record.paper_exclusions.setdefault(pmcid, {"reason": reason, "detail": detail})


def note_quote_failures(record, failures: dict[str, int]) -> None:
    """Record papers every one of whose proposed statements failed verification."""
    held = {p for s in record.statements for p in s.papers}
    for pmcid, n in failures.items():
        if pmcid not in held:
            note_exclusion(record, pmcid, "quotes_not_verified",
                           f"{n} proposed statement(s) failed verbatim verification.")


def unused_lines(partition: RefPartition) -> list[str]:
    """Plain text for the 'References not used' block, one line per paper."""
    out = []
    for u in partition.unused:
        head = f"{u.pmcid}" + (f", {plain_title(u.title)}" if u.title else "")
        tail = REASON_LABELS.get(u.reason, u.reason)
        out.append(f"{head}: {tail}" + (f" ({u.detail})" if u.detail else ""))
    return out


# ── internals ────────────────────────────────────────────────────────────────

def _live(stmt) -> bool:
    status = getattr(stmt.status, "value", stmt.status)
    return status != "rejected" and not stmt.scope_excluded


def _cited_ids(record) -> set[str]:
    """Statement ids named by topics, ratings and key-event field sentences."""
    ids: set[str] = set()
    results = list((getattr(record, "topic_results", None) or {}).values())
    bh = getattr(record, "tailored_bh", None)
    for name in ("biological_plausibility", "empirical_support",
                 "quantitative_understanding", "essentiality"):
        if bh is not None and getattr(bh, name, None) is not None:
            results.append(getattr(bh, name))
    for r in results:
        ids.update(r.supporting_statement_ids or [])
        ids.update(r.counter_statement_ids or [])
        for claim in r.narrative_claims or []:
            ids.update(claim.get("statement_ids") or [])
    for f in (getattr(record, "fields", None) or {}).values():
        ids.update(f.statement_ids())
    return ids


def _pmcids_in_rows(rows) -> list[str]:
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if row.get("pmcid"):
            out.append(row["pmcid"])
        for ref in row.get("references") or []:
            if isinstance(ref, dict) and ref.get("pmcid"):
                out.append(ref["pmcid"])
    return out


def _table_pmcids(record) -> list[str]:
    out = []
    for tr in (getattr(record, "topic_results", None) or {}).values():
        out += _pmcids_in_rows(tr.table_rows)
    for end in (getattr(record, "ke_content", None) or {}).values():
        out += _pmcids_in_rows(end.groups) + _pmcids_in_rows(end.measurements)
    return out


def _override_pmcids(record) -> list[str]:
    out = []
    for o in getattr(record, "rating_overrides", None) or []:
        if o.released:
            continue
        for r in o.references or []:
            if (r.get("kind") or r.get("type")) == "pmcid" and r.get("value"):
                out.append(r["value"])
    return out


def _reviewer_pmcids(record) -> list[str]:
    return [r["pmcid"] for r in getattr(record, "reviewer_references", None) or []
            if r.get("pmcid")]


def _partition_own(record, statements, cited: set[str]) -> RefPartition:
    """Partition one record whose statements are ``statements``."""
    by_paper: dict[str, list] = {}
    for s in statements:
        for p in s.papers:
            by_paper.setdefault(p, []).append(s)

    used: dict[str, UsedRef] = {}

    def mark(pmcid: str, via: str, sids: list[str] | None = None) -> None:
        u = used.get(pmcid)
        if u is None:
            used[pmcid] = u = UsedRef(pmcid=pmcid, via=via)
        elif _VIA_ORDER.index(via) < _VIA_ORDER.index(u.via):
            u.via = via
        for sid in sids or []:
            if sid not in u.statement_ids:
                u.statement_ids.append(sid)

    for s in statements:
        if s.id in cited and _live(s):
            for p in s.papers:
                mark(p, "statement_cited", [s.id])
    for p in _table_pmcids(record):
        mark(p, "table_or_group_reference")
    for p in _override_pmcids(record):
        mark(p, "override_reference")
    for p in _reviewer_pmcids(record):
        mark(p, "reviewer_reference_read")

    meta = {m.get("pmcid"): m for m in getattr(record, "articles_metadata", None) or []}
    retrieved = set(getattr(record, "pmcids_retrieved", None) or []) | set(
        getattr(record, "corpus_digest", None) or {})
    excluded = getattr(record, "paper_exclusions", None) or {}
    unread = {u.pmcid: u for u in getattr(record, "unread_papers", None) or []}
    failed = {f.target: f for f in getattr(record, "failures", None) or []
              if f.stage in ("fulltext", "extraction", "study_records")}

    candidates = list(meta) + list(retrieved) + list(by_paper) + list(excluded) + list(unread)
    unused: dict[str, UnusedRef] = {}
    for pmcid in candidates:
        if not pmcid or pmcid in used or pmcid in unused:
            continue
        reason, detail = _unused_reason(
            pmcid, by_paper.get(pmcid, []), retrieved, excluded, unread, failed)
        unused[pmcid] = UnusedRef(pmcid=pmcid, reason=reason, detail=detail,
                                  title=plain_title((meta.get(pmcid) or {}).get("title")))
    return RefPartition(used=list(used.values()), unused=list(unused.values()))


def _unused_reason(pmcid, stmts, retrieved, excluded, unread, failed) -> tuple[str, str]:
    ex = excluded.get(pmcid)
    # A quote-failure note is void once the paper did yield a statement.
    if ex and not (stmts and ex.get("reason") in ("quotes_not_verified", "no_statement_extracted")):
        return ex.get("reason", ""), ex.get("detail", "")
    u = unread.get(pmcid)
    if u is not None:
        return _KIND_MAP.get(u.kind, u.kind), u.detail
    f = failed.get(pmcid)
    if f is not None and not stmts:
        return _KIND_MAP.get(f.kind, f.kind), f.message
    if not stmts:
        return ("no_statement_extracted", "") if pmcid in retrieved else ("metadata_only", "")
    n = len(stmts)
    live = [s for s in stmts if _live(s)]
    if not live:
        if all(getattr(s.status, "value", s.status) == "rejected" for s in stmts):
            return "statements_rejected_by_reviewer", f"{n} statement(s)"
        return "statements_scope_excluded", f"{n} statement(s)"
    if not any(s.selected_for_rating for s in live):
        return "statements_not_selected", f"{len(live)} statement(s)"
    return "statement_not_cited", f"{len(live)} statement(s)"


def _kind_of(record) -> str:
    if hasattr(record, "aop_id"):
        return "aop"
    return "ker" if hasattr(record, "ker_id") else "ke"


def partition_references(kind: str, record, children=None) -> RefPartition:
    """Split the papers an assessment met into used and not used.

    ``kind`` is 'ker', 'ke' or 'aop'. For an AOP, ``children`` are the child
    KER and KE records: the AOP's used list is the union of their used lists and
    of the papers its own essentiality evidence and topics cite.
    """
    if kind in ("ker", "ke"):
        return _partition_own(record, record.statements, _cited_ids(record))
    if kind != "aop":
        raise ValueError(f"kind must be 'ker', 'ke' or 'aop', not {kind!r}")

    from backend.agent.aop_completion import cited_statement_ids
    own = _partition_own(record, record.essentiality.statements or [],
                         cited_statement_ids(record))
    parts = [own] + [partition_references(_kind_of(c), c) for c in children or []]
    used: dict[str, UsedRef] = {}
    for part in parts:
        for u in part.used:
            cur = used.get(u.pmcid)
            if cur is None:
                used[u.pmcid] = u.model_copy(deep=True)
                continue
            if _VIA_ORDER.index(u.via) < _VIA_ORDER.index(cur.via):
                cur.via = u.via
            cur.statement_ids += [i for i in u.statement_ids if i not in cur.statement_ids]
    unused: dict[str, UnusedRef] = {}
    for part in parts:
        for u in part.unused:
            if u.pmcid not in used and u.pmcid not in unused:
                unused[u.pmcid] = u
    return RefPartition(used=list(used.values()), unused=list(unused.values()))
