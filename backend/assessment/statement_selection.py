"""Choosing which admitted statements a rating call reads.

Admission and selection answer different questions. A statement is **admitted**
when its quote verifies verbatim against the indexed paragraph — a property of the
statement. It is **selected** when it reaches a rating prompt — a budgeting
decision about how much evidence fits in one call.

The pipeline used to answer both with one number, applied at admission inside an
8-thread pool. The consequences, measured across the 20-run study:

* 1,971 of 4,620 proposed statements (42.7%) never reached any prompt, and only 9
  of those losses were span rejections. The rest were a cap that had already
  filled.
* 51 of 120 axis x polarity buckets sat at exactly 30 — the cap value — so the
  evidence set was defined by the cap rather than by the literature.
* Which statements filled those buckets depended on which HTTP call returned
  first. On KER 302 the empirical-support call read a sample whose source papers
  agreed only 53% between replicates of an identical query.

So: everything that grounds is admitted and stored. Selection runs once,
afterwards, over the whole admitted set, in an order that does not depend on
thread timing.

The order
---------
1. **Paper rank.** Papers earlier in ``record.pmcids_retrieved`` come first. That
   list is Europe PMC's relevance ranking for the run's query, which is the only
   ordering in the pipeline that encodes "more likely to be about this
   relationship" — and it is pinned in the run fingerprint's corpus hash, so the
   order is reproducible.
2. **Paragraph index**, then **span start**: reading order within a paper.
3. **Statement id**: a total order, so the result is deterministic even if two
   statements somehow tie.

Spreading across papers is deliberately NOT done. It was considered and rejected:
a round-robin over papers would privilege breadth over relevance, and the
Handbook's empirical-support rubric asks about concordance across studies, which
a reader can judge from the source list — whereas a rating built from the
13th-ranked statement of twelve papers is harder to defend than one built from the
top statements of the most relevant papers. The count of distinct sources behind
each axis is reported either way.
"""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)

#: How many ``context`` statements one axis shows a rating call. Context is
#: shown, not rated, and it never enters ``n_sources``; the cap is fixed, not
#: scaled with the supporting and contradicting budget, so background text
#: cannot crowd out observed results.
CONTEXT_CAP = 3

#: The bucket label suffix per stance (``<axis>+``, ``<axis>-``, ``<axis>~``).
_STANCE_MARK = {"supports": "+", "contradicts": "-", "context": "~"}


def _paper_rank_map(record: Any) -> dict[str, int]:
    """pmcid -> its position in the run's relevance-ranked corpus."""
    return {str(p).strip(): i for i, p in enumerate(record.pmcids_retrieved or [])}


def _sort_key(stmt: Any, ranks: dict[str, int]) -> tuple:
    span = stmt.span
    pmcid = str(getattr(span, "pmcid", "") or "")
    # A paper absent from the ranked list (a bank-reused statement, say) sorts
    # after every ranked paper rather than first — it was not retrieved for this
    # question, so it should not displace evidence that was.
    # ``char_start``, not ``start``. PassageSpan has no attribute called ``start``
    # (models/evaluation.py:32), so the previous spelling resolved to the default
    # on every statement and the third key was the constant 0: within a paragraph
    # the order fell through to the statement id, which is a uuid. Selection stayed
    # deterministic, because the id is a total order, but it was not the reading
    # order the docstring above describes — and in the 2026-10-23 study 51 of 120
    # buckets saturated at the cap, so which statements the cut KEPT was decided by
    # uuid rather than by position in the paper.
    return (
        ranks.get(pmcid, len(ranks)),
        int(getattr(span, "paragraph_index", 0) or 0),
        int(getattr(span, "char_start", 0) or 0),
        str(getattr(stmt, "id", "")),
    )


def select_for_rating(record: Any, cap: int,
                      normalize_key: Any = None) -> dict[str, Any]:
    """Mark which admitted statements reach a rating call.

    Sets ``selected_for_rating`` and ``selection_rank`` on every statement of the
    record, and returns a per-bucket report: how many were admitted, how many
    selected, and whether the bucket was cut.

    ``cap`` is the per-(axis, stance) budget for supporting and contradicting
    statements; context statements have the fixed ``CONTEXT_CAP`` instead — ``MAX_STMTS_PER_KEY``. A cap of 0
    or less selects everything, which is how a run is configured to put the whole
    admitted set in front of the ratings.
    """
    from backend.models.evaluation import StatementStatus

    admissible = [s for s in (record.statements or [])
                  if s.status != StatementStatus.REJECTED]
    ranks = _paper_rank_map(record)

    buckets: dict[tuple[str, str], list] = {}
    for s in admissible:
        key = (normalize_key(s.consideration_key) if normalize_key
               else str(s.consideration_key))
        buckets.setdefault((key, s.stance.value), []).append(s)

    report: dict[str, Any] = {"cap": cap, "buckets": {}, "admitted": len(admissible),
                              "selected": 0, "cut": 0}
    for (key, stance), group in buckets.items():
        group.sort(key=lambda s: _sort_key(s, ranks))
        everything = stance != "context" and (cap is None or cap <= 0)
        limit = CONTEXT_CAP if stance == "context" else (
            len(group) if everything else cap)
        # The budget counts PAPERS (owner decision 15 B): a statement costs the
        # papers behind it, so one claim backed by three papers is not three
        # times cheaper than three claims. Statements are taken in order while
        # they fit; a statement that does not fit is kept, not rated.
        used, n_sel = 0, 0
        for i, s in enumerate(group):
            cost = 1 if everything or stance == "context" else max(1, len(s.papers))
            fits = everything or (used + cost <= limit) or (used == 0 and limit > 0)
            s.selection_rank = i
            s.selected_for_rating = fits
            if fits:
                used += cost
                n_sel += 1
        limit = limit if not everything else len(group)
        label = f"{key}{_STANCE_MARK[stance]}"
        report["buckets"][label] = {
            "admitted": len(group),
            "selected": n_sel,
            "cut": max(0, len(group) - n_sel),
            "saturated": bool(limit and len(group) >= limit and (stance == "context" or (cap and cap > 0))),
        }
        report["selected"] += n_sel
        report["cut"] += max(0, len(group) - n_sel)

    # Statements rejected at verification are not part of either population.
    for s in (record.statements or []):
        if s.status == StatementStatus.REJECTED:
            s.selected_for_rating = False
            s.selection_rank = None

    log.info("statement selection: %d admitted, %d selected, %d cut (cap=%s)",
             report["admitted"], report["selected"], report["cut"], cap)
    return report


def selection_sentence(report: dict[str, Any]) -> str:
    """One sentence an operator can read, naming the cut rather than hiding it."""
    if not report or not report.get("buckets"):
        return "No statements were admitted, so none were selected for rating."
    cut = report.get("cut", 0)
    saturated = [k for k, v in report["buckets"].items() if v.get("saturated")]
    base = (f"{report['admitted']} statement(s) admitted; {report['selected']} selected "
            f"for the rating calls at a cap of {report['cap']} per axis and polarity")
    if not cut:
        return base + ". No bucket was cut: every admitted statement reached a rating call."
    return (
        base + f"; {cut} admitted statement(s) did not fit the prompt budget and were kept "
        f"but not rated. Buckets at the cap: {', '.join(sorted(saturated)) or 'none'}. "
        f"Raise MAX_STMTS_PER_KEY to put more of the admitted evidence in front of the "
        f"ratings."
    )

#: The ONE quote window used wherever a grounded statement is rendered into a
#: prompt: None, meaning the whole quote. The interface shows the whole stored
#: quote, and a prompt that cut it at 240 characters made the model rate text the
#: reader does not see (defect D9). New quotes are capped at 400 characters when
#: the caps are enforced (``statement_gate``), so the whole quote stays short. The
#: value is recorded in the run fingerprint, which is what makes a stored run's
#: prompts reconstructible. The 240-character cut of an exported quote is a
#: licence rule and lives in ``export.source_licence``.
QUOTE_WINDOW_CHARS: int | None = None


def render_statement_line(
    *, cite: str, pmcid: str, claim: str, quote: str, mark: str = "-",
    design: str | None = None, ref: str | None = None,
) -> str:
    """Render one grounded statement for a prompt. The only renderer.

    Every call that puts a statement in front of a model goes through this, so the
    citation format, the quote window and the design annotation are the same in
    all of them by construction rather than by three copies agreeing.

    ``ref`` is a short handle (``S7``) a model can name a statement by when it
    reports which evidence a claim rests on. It is deliberately NOT the accession:
    an accession is both long enough to mistype and short enough to look like a
    citation, and the prose showed it being copied into narratives as one \u2014 201
    bare ``PMC...`` tokens across the stored assessments. A handle that is
    obviously not a citation cannot be mistaken for one.
    """
    tag = f"[{ref}] " if ref else ""
    head = tag + f"{mark} ({cite}" + (f"; {design}" if design else "") + f") [{pmcid}] "
    body = claim.strip()
    window = (quote or "").strip()
    if QUOTE_WINDOW_CHARS is not None:
        window = window[:QUOTE_WINDOW_CHARS]
    return f'{head}{body}  "{window}"'

def evidence_for_topic(record, topic_key: str | None = None) -> list:
    """The admissible statements a given topic may cite. A pure function.

    The selection key is the one the rating uses (``normalise_topic_key``), so the
    slice a prose topic reads and the slice its ratings read are the same slice by
    construction. Previously every prose topic received one flattened pool of all
    admissible statements, so a topic could cite a paper never admitted for it,
    and the ``supporting_statement_ids`` it published did not describe the evidence
    it had read.

    A topic that is not itself an axis (a synthesis, a structural listing) gets the
    whole admissible pool: it is genuinely synthesising across axes, and narrowing
    it would hide evidence the section exists to integrate.
    """
    from backend.models import StatementStatus
    from backend.store.statement_ids import normalise_topic_key

    admissible = [s for s in record.statements if s.status != StatementStatus.REJECTED]
    if not topic_key:
        return admissible
    want = normalise_topic_key(topic_key)
    # An unknown or non-axis key must not silently yield an empty pool: that would
    # publish "no evidence" for a section that simply is not keyed by axis.
    scoped = [s for s in admissible if normalise_topic_key(s.consideration_key) == want]
    return scoped if scoped else admissible
