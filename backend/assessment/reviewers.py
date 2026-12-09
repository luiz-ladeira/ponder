"""Two reviewers, neither of which may change anything.

The non-mutating rule is load-bearing, not a safety flourish. A reviewer that can
delete evidence is a second extractor with no grounding contract; one that can
rewrite a narrative is a second assessor with no rubric. Either would put content
into the record with no provenance, which is the thing review exists to prevent.
So both reviewers here return FINDINGS, and the only state they write is a mark.

**Scope reviewer** — over admitted statements, in batches. A statement can be
verbatim-perfect and still not be about this relationship: it can describe the
opposite perturbation (an antagonist where the KER is agonism), a different node of
the pathway, the right biology under the wrong axis, or the two events without the
link between them. Grounding verification cannot catch any of those, because each
one is a true statement about the paper.

It ships as marking-and-reporting. Flagged statements are excluded from selection
only once a hand-check shows the precision is there; until then a flag is visible
and inert. Shipping the exclusion first would silently drop evidence on an
unmeasured classifier.

**Rubric reviewer** — over the three rated narratives. Three questions, all
answerable against text already on the record: is each specific claim traceable to
a cited statement, does the rating match the descriptor the narrative argues for,
and was any descriptor text paraphrased rather than reproduced.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

#: One flag per statement. Each names a way a verbatim-true statement can still
#: fail to be evidence about THIS relationship.
SCOPE_VERDICTS = (
    "on-mechanism",             # about this link, in the right direction
    "opposite-perturbation",    # e.g. antagonism where the KER is agonism
    "different-node",           # a different step of the pathway
    "wrong-axis",               # right biology, wrong consideration
    "not-about-the-link",       # both events mentioned, the link is not the claim
)

#: Verdicts that mean "this is not evidence for the axis it was admitted under".
#: Kept as a set rather than "anything but on-mechanism" so a new verdict has to be
#: classified deliberately instead of defaulting to exclusion.
OFF_SCOPE = frozenset(SCOPE_VERDICTS[1:])

SCOPE_BATCH_SIZE = 25


def apply_scope_findings(record, findings: list[dict], *, exclude: bool = False) -> dict:
    """Mark statements from scope findings. Never deletes.

    ``exclude`` wires the flag into selection and defaults to False: the classifier
    has no measured precision yet, and excluding evidence on an unmeasured
    classifier would lose grounded statements invisibly. With it False a flag is
    recorded and reported and changes nothing.

    Returns a tally for the funnel and the progress log.
    """
    by_id = {s.id: s for s in (record.statements or [])}
    tally = {v: 0 for v in SCOPE_VERDICTS}
    tally["unmatched"] = 0
    marked = 0
    for finding in findings or []:
        if not isinstance(finding, dict):
            continue
        sid = str(finding.get("statement_id") or "").strip()
        verdict = str(finding.get("verdict") or "").strip()
        stmt = by_id.get(sid)
        if stmt is None or verdict not in tally:
            tally["unmatched"] += 1
            continue
        tally[verdict] += 1
        # The mark lives in scope_review on the statement. It is additive: nothing
        # about the statement's grounding, status or text changes.
        stmt.scope_verdict = verdict
        stmt.scope_reason = str(finding.get("reason") or "").strip()[:300]
        if verdict in OFF_SCOPE:
            marked += 1
            if exclude:
                stmt.scope_excluded = True
    tally["off_scope_marked"] = marked
    tally["excluded_from_selection"] = marked if exclude else 0
    return tally


def scope_batches(record, batch_size: int = SCOPE_BATCH_SIZE) -> list[list]:
    """Admitted statements in review-sized batches.

    Batched because a reviewer handed 200 statements at once returns a verdict for
    the ones it remembers; the batch size is the unit the reviewer can actually
    attend to, not a token-budget artefact.
    """
    from backend.models import StatementStatus
    admitted = [s for s in (record.statements or [])
                if s.status != StatementStatus.REJECTED]
    return [admitted[i:i + batch_size] for i in range(0, len(admitted), batch_size)]


def funnel_scope_counts(record) -> dict:
    """What the scope review did, for the grounding funnel."""
    flagged, excluded = 0, 0
    for s in (record.statements or []):
        if getattr(s, "scope_verdict", None) in OFF_SCOPE:
            flagged += 1
        if getattr(s, "scope_excluded", False):
            excluded += 1
    return {"scope_flagged": flagged, "scope_excluded": excluded}


# ── running a review ─────────────────────────────────────────────────────────

_RATED_AXES = ("biological_plausibility", "empirical_support",
               "quantitative_understanding")


def run_review(record, client, *, scope: str = "all", model: str | None = None,
               progress_cb=None, exclude_off_scope: bool = False):
    """Run the reviewer contracts against a STORED record and return a ReviewResult.

    Nothing about the assessment changes. The only writes are the scope marks on
    statements, which are additive fields the rating does not read while
    ``exclude_off_scope`` is False. The returned result is stored beside the
    assessment, never merged into it.

    ``scope``: ``axis`` runs the rubric reviewer over the three rated narratives,
    ``topic`` runs the scope reviewer over the admitted statements, ``all`` runs
    both.
    """
    import uuid

    from backend.assessment import prompts
    from backend.llm_concurrency import gated_generate
    from backend.models.evaluation import ReviewFinding, ReviewResult
    from backend import llm_types as types

    from . import json_salvage as _salvage
    from .statement_selection import render_statement_line

    prof = None
    try:
        from backend.llm_profiles import reviewer as _reviewer_profile
        prof = _reviewer_profile()
    except Exception as exc:   # noqa: BLE001 — a missing profile must not block review
        log.warning("reviewer profile unavailable: %s", exc)

    use_model = model or (prof.model if prof else None)
    findings: list[ReviewFinding] = []

    def _ask(prompt: str, stage: str) -> dict:
        if client is None:
            return {}
        try:
            resp = gated_generate(
                client, model=use_model, contents=prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=(prof.max_output_tokens if prof else 16384),
                    response_mime_type="application/json",
                    system_instruction=(prof.system_instruction if prof else None),
                ),
                progress_cb=progress_cb, stage=stage,
            )
            return _salvage.parse_json_payload(
                resp.text, list_key="findings",
                finish_reason=_salvage.finish_reason_of(resp)).payload or {}
        except Exception as exc:   # noqa: BLE001 — a review failure is not a run failure
            log.warning("review call failed at %s: %s", stage, exc)
            return {}

    up = record.upstream_ke.title
    dn = record.downstream_ke.title

    # ── scope review, batched over admitted statements ──────────────────────
    if scope in ("topic", "all"):
        raw_findings: list[dict] = []
        for batch in scope_batches(record):
            block = "\n".join(
                f"[{s.id}] (axis: {s.consideration_key}) " + render_statement_line(
                    cite=s.span.pmcid if s.span else "?",
                    pmcid=s.span.pmcid if s.span else "?",
                    claim=s.claim, quote=s.span.verbatim_quote if s.span else "")
                for s in batch
            )
            out = _ask(prompts.build_scope_review_prompt(up, dn, block),
                       f"scope review ({len(batch)} statements)")
            raw_findings.extend(
                f for f in (out.get("findings") or []) if isinstance(f, dict))
        tally = apply_scope_findings(record, raw_findings, exclude=exclude_off_scope)
        for f in raw_findings:
            verdict = str(f.get("verdict") or "")
            if verdict and verdict != "on-mechanism":
                findings.append(ReviewFinding(
                    question="scope", subject=str(f.get("statement_id") or ""),
                    finding=f"{verdict}: {str(f.get('reason') or '').strip()}",
                    severity="advisory" if not exclude_off_scope else "blocking"))
        if progress_cb:
            progress_cb(
                f"  Scope review: {tally['off_scope_marked']} statement(s) flagged as "
                f"not about this relationship, "
                f"{tally['excluded_from_selection']} withheld from the rating."
            )
        if record.grounding_funnel is not None:
            counts = funnel_scope_counts(record)
            record.grounding_funnel.scope_flagged = counts["scope_flagged"]
            record.grounding_funnel.scope_excluded = counts["scope_excluded"]

    # ── rubric review, over each rated narrative ────────────────────────────
    if scope in ("axis", "all"):
        from .prompts import (
            BIOLOGICAL_PLAUSIBILITY_DESCRIPTORS, EMPIRICAL_SUPPORT_DESCRIPTORS,
            QUANTITATIVE_UNDERSTANDING_DESCRIPTORS, _descriptor_block,
        )
        descriptor_sets = {
            "biological_plausibility": BIOLOGICAL_PLAUSIBILITY_DESCRIPTORS,
            "empirical_support": EMPIRICAL_SUPPORT_DESCRIPTORS,
            "quantitative_understanding": QUANTITATIVE_UNDERSTANDING_DESCRIPTORS,
        }
        by_id = {s.id: s for s in (record.statements or [])}
        for axis in _RATED_AXES:
            tr = (record.topic_results or {}).get(axis)
            if tr is None or not (tr.narrative or "").strip():
                continue
            cited = "\n".join(
                render_statement_line(
                    cite=by_id[sid].span.pmcid if by_id[sid].span else "?",
                    pmcid=by_id[sid].span.pmcid if by_id[sid].span else "?",
                    claim=by_id[sid].claim,
                    quote=by_id[sid].span.verbatim_quote if by_id[sid].span else "")
                for sid in (tr.supporting_statement_ids or []) if sid in by_id
            ) or "(none were recorded for this axis)"
            out = _ask(prompts.build_rubric_review_prompt(
                up, dn, axis, tr.rating.value if tr.rating else "Not Specified",
                tr.narrative, _descriptor_block(descriptor_sets[axis]), cited,
            ), f"rubric review ({axis})")
            for f in (out.get("findings") or []):
                if not isinstance(f, dict):
                    continue
                findings.append(ReviewFinding(
                    question=str(f.get("question") or "")[:40], subject=axis,
                    finding=str(f.get("finding") or "").strip(),
                    quote=str(f.get("quote") or "").strip()[:500],
                    severity=("blocking" if str(f.get("severity")) == "blocking"
                              else "advisory")))

    prompt_hashes = {}
    try:
        from .prompt_registry import prompt_hashes as _ph
        all_hashes = _ph()
        prompt_hashes = {k: v for k, v in all_hashes.items() if "review" in k}
    except Exception as exc:   # noqa: BLE001
        log.debug("prompt hashes unavailable for the review: %s", exc)

    return ReviewResult(
        id=str(uuid.uuid4()), evaluation_id=record.id, scope=scope,
        findings=findings, no_findings=not findings,
        model=use_model or "", profile="reviewer", prompt_hashes=prompt_hashes,
        mutated_assessment=False,
    )
