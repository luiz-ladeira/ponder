"""
Verdict engine — per-topic qualitative rating derivation (Handbook-aligned).

Replaces the old hard-coded three-consideration scorer with a per-topic loop
driven by the topic registry (design §1, §5). There are NO numbers: ratings are
ordinal (High / Moderate / Low / Not Specified) and are assigned by LLM REASONING
over the grounded evidence for each rated topic, using the Handbook descriptors
reproduced VERBATIM in ``prompts.py`` — never by a formula or a count.

Rated KER axes (Handbook §3G-i, §3G-ii, §3I):
  - biological_plausibility   (§5.1 prompt)
  - empirical_support         (§5.2 prompt — full by-species concordance in Step 5)
  - quantitative_understanding(§5.3 prompt)

Essentiality has been removed from KER scope (Handbook §4B). The overall KER WoE
roll-up (§5.10) is BP-anchored with quantitative understanding as the third axis,
explicitly labelled a non-Handbook convenience.

Architecture (single code path for initial assessment and re-assessment):

  DETERMINISTIC (pure Python):
    - admissibility (PENDING + ACCEPTED; REJECTED excluded)
    - the supporting-evidence gate (a topic with no admissible supporting
      evidence → Not Specified); counter-evidence is surfaced in uncertainties
      but never withholds a rating (Phillips & Goodman 2004)
    - ``ordinal_cross_check`` advisory anchor for empirical support only, counting
      studies with a dependent change in both key events under a distinct stressor; logged
      as a disagreement signal in the summary indicator, NEVER enforced and NEVER
      used to set a rating. The rating is the LLM's reasoned H/M/L and abstains to
      Not Specified if the verdict call returns no parseable rating (F8: the
      'never count' guarantee holds for the rating; only the orthogonal
      distinct-source count and this advisory anchor are count-based)
    - the BP-anchored ``priority_rollup`` for the overall WoE
    - sticky human overrides

  LLM-REASONED (one call per rated topic + one for the overall narrative; note
  that temperature is NOT set — it is rejected by the models in use, so these
  calls are not deterministic): the H/M/L rating, narrative + uncertainties, and topic-specific
  structured payload (response/time-scale/feedback for QU; by_species for
  empirical support).

Reproducibility: ratings are STABLE-IN-PRACTICE but NOT bit-reproducible.
References: OECD AOP Developers' Handbook; Becker et al. 2015; Collier 2003;
Phillips & Goodman 2004; Svingen et al. 2021.
"""

from __future__ import annotations

import json
import logging
from backend.llm_concurrency import gated_generate
from backend.assessment import failure_ledger as _ledger
from backend.assessment import json_salvage as _salvage
import os
from typing import Any, Callable

from backend.models import (
    ConfidenceLevel,
    ConsiderationResult,
    EvaluationRecord,
    EvidenceConfidence,
    EvidenceAppraisal,
    GroundedStatement,
    RollupAxis,
    RollupParts,
    Stance,
    StatementStatus,
    TailoredBHAssessment,
    TopicResult,
)
from . import prompts
from .uncertainty_state import uncertainty_fields
from .citations import short_citation

log = logging.getLogger(__name__)


def _concurrent_axes_enabled() -> bool:
    """Whether the rated axes may run concurrently.

    Read through get_flag so the value reaches the run fingerprint; it used to be
    read straight from os.environ here and in topic_engine, which kept it out of
    the provenance record even though it changes the order calls are issued in.
    """
    try:
        from backend.api.settings_mgr import get_flag
        return bool(get_flag("ENABLE_CONCURRENT_AXES"))
    except Exception:   # noqa: BLE001 — settings not importable (tests) -> env
        return os.environ.get("ENABLE_CONCURRENT_AXES", "1").strip().lower() not in (
            "0", "false", "no", "")

_MODEL_DEFAULT = "gemini-2.5-flash"

# The three rated KER axes (the per-topic loop runs over these).
RATED_AXES: list[str] = [
    "biological_plausibility",
    "empirical_support",
    "quantitative_understanding",
]

# Legacy statement/override keys → topic-axis keys. Essentiality is dropped from
# KER scope, so legacy essentiality statements are ignored (read tolerantly).
_LEGACY_KEY_MAP: dict[str, str | None] = {
    "tbh_biological_plausibility": "biological_plausibility",
    "tbh_empirical_support": "empirical_support",
    "tbh_essentiality": None,
}


def normalize_key(key: str) -> str | None:
    """Map a statement/override consideration_key to its rated-axis key (or None)."""
    if key in _LEGACY_KEY_MAP:
        return _LEGACY_KEY_MAP[key]
    return key


# Retained for rows written before the band was withdrawn (decision D-06); the
# band is no longer displayed or exported, only the count it was derived from.
EVIDENCE_CONFIDENCE_RUBRIC: dict[str, str] = {
    "High": "Multiple independent Open Access sources, consistent with each other, "
            "low risk of bias.",
    "Moderate": "Some sources, with only partial consistency or a moderate risk of bias.",
    "Low": "A single source, or notable inconsistency / high risk of bias.",
    "Insufficient": "Fewer admissible sources than the independence threshold; the "
                    "rating, if any, rests on thin evidence.",
}


# ── public API ────────────────────────────────────────────────────────────────

def derive_ratings(
    record: EvaluationRecord,
    api_key: str,
    progress_cb: Callable[[str], None] | None = None,
    client: Any | None = None,
    model: str | None = None,
) -> TailoredBHAssessment:
    """
    Derive the per-topic qualitative verdict over the admissible statements, store
    the rated ``TopicResult``s on ``record.topic_results``, and return a
    ``TailoredBHAssessment`` compatibility view (BP / empirical / quantitative
    understanding + BP-anchored overall WoE).
    """
    # Decide what the rating calls will read, BEFORE building their context.
    # Admission (does the quote verify?) and selection (does it fit the prompt
    # budget?) are different questions; this is where the second one is answered,
    # once, deterministically, over the whole admitted set. It runs here rather
    # than in the job so that every path — a fresh run, a re-assess, the
    # orchestrator, a test — gets the same selection.
    from backend.api.settings_mgr import get_cap as _get_cap
    from backend.assessment import statement_selection as _selection
    try:
        _sel_report = _selection.select_for_rating(
            record, int(_get_cap("MAX_STMTS_PER_KEY")), normalize_key=normalize_key)
        record.prisma_counts["statements_admitted"] = _sel_report["admitted"]
        record.prisma_counts["statements_selected_for_rating"] = _sel_report["selected"]
        record.prisma_counts["statements_admitted_not_rated"] = _sel_report["cut"]
        # Close the funnel: grounding filled everything up to `admitted`, selection
        # fills the last two boxes. Without this the funnel would stop one step
        # short of the question a reader actually asks — what did the rating read?
        if record.grounding_funnel is not None:
            record.grounding_funnel.selected_for_rating = _sel_report["selected"]
            record.grounding_funnel.admitted_not_selected = _sel_report["cut"]
        if progress_cb:
            progress_cb(_selection.selection_sentence(_sel_report))
    except Exception as exc:   # noqa: BLE001 — selection must not fail a run
        log.warning("statement selection failed, rating over all admitted: %s", exc)

    ctx = build_evidence_context(record)
    # Per-species study records feed the empirical_support concordance prompt (§5.2).
    from .study_extractor import format_study_records
    ctx["study_records"] = format_study_records(record.study_records)
    # Authored applicability domain + the Handbook's own counting unit, so the
    # empirical prompt can separate in-domain from mechanism-wide evidence.
    from backend.sources.aopwiki.structure_only import structure_view
    from .domain_scope import authored_domain, handbook_empirical_counts
    _dom = authored_domain(structure_view(record.ker_structure).applicability)
    ctx["authored_domain"] = "" if _dom.is_empty else _dom.summary()
    _c = handbook_empirical_counts(record.study_records)
    ctx["domain_counts"] = (
        f"{_c['records_in_domain']} in-domain / {_c['records_out_of_domain']} "
        f"out-of-domain / {_c['records_undetermined']} undetermined records; "
        f"distinct stressors with dependent change in BOTH KEs measured in the SAME "
        f"experimental arm: "
        f"{_c['stressors_dependent_change_both_in_domain']} in-domain, "
        f"{_c['stressors_dependent_change_both_any_scope']} any scope; "
        f"{_c.get('records_arm_undetermined', 0)} record(s) where both KEs changed but "
        f"the arms could not be matched (not counted either way)"
    ) if record.study_records else ""
    ctx["domain_counts_raw"] = _c
    # The four Annex 2 characteristics, read off the descriptive topics that now run
    # first. Absent keys are left empty and the prompt names the absence explicitly —
    # an absent characteristic is a finding about the evidence, and substituting
    # silence for it is what let the axis read Low in 20 of 20 runs without ever
    # saying which characteristic was missing.
    for _ctx_key, _topic_key in (
        ("qu_response_response", "response_response_relationship"),
        ("qu_time_scale", "time_scale"),
        ("qu_feedback_loops", "feedback_loops"),
        ("qu_modulating_factors", "modulating_factors"),
    ):
        _tr = (record.topic_results or {}).get(_topic_key)
        ctx[_ctx_key] = (getattr(_tr, "narrative", "") or "") if _tr else ""
    # Documentation extent for the plausibility rating, from the SAME function that
    # supplies the appraisal. The High descriptor turns on extent and standing, and
    # a rating and its appraisal reasoning from two different counts of one evidence
    # base is a contradiction a reviewer will find before we do.
    try:
        _bp_c = (ctx.get("considerations") or {}).get("biological_plausibility") or {}
        ctx["documentation_extent"] = _counts_block(
            "biological_plausibility", ctx, record, _bp_c)[0]
    except Exception as exc:   # noqa: BLE001 — the counts are supporting detail
        log.warning("documentation-extent counts unavailable: %s", exc)
        ctx["documentation_extent"] = ""
    # What the quantitative axis may state imprecision about: numbers that were
    # actually extracted. Detected once, before the call, and reused after it.
    from .quantitative_object import detect as _detect_numbers
    _qobj = _detect_numbers(record)
    ctx["qobj"] = _qobj
    ctx["qu_numbers"] = "\n".join(
        [_qobj.summary()] + [f"- [{pm}] ({kind}) {txt}" for kind, pm, txt in _qobj.evidence]
    ) if _qobj.found else ""
    cross_check = ordinal_cross_check(ctx, record)
    from backend.llm_provider import default_model as _default_model
    _model = model or _default_model("verdict")

    # Construct an LLM client lazily (tests inject a fake).
    client = _ensure_client(client, api_key)

    axis_results: dict[str, ConsiderationResult] = {}
    topic_results: dict[str, TopicResult] = {}
    # Annex 1, footnote b: information from the Quantitative Understanding section
    # "should be considered as part of the overall weight of evidence evaluation of
    # the concordance of empirical observations". A call that has not seen the
    # quantitative findings cannot do that, so empirical support runs AFTER
    # quantitative understanding and receives its rating and narrative as context
    # (audit finding A4). Biological plausibility is independent of both and runs in
    # the first wave. Set ENABLE_CONCURRENT_AXES=0 to force a serial walk; the axis
    # ORDER is not optional either way.
    _concurrent = _concurrent_axes_enabled()
    _first_wave = [a for a in RATED_AXES if a != "empirical_support"]
    if _concurrent and len(_first_wave) > 1:
        import concurrent.futures as _cf
        with _cf.ThreadPoolExecutor(max_workers=len(_first_wave)) as _ex:
            _futs = {
                axis: _ex.submit(
                    _resolve_rated_topic, axis, ctx, record, client, cross_check, progress_cb, _model,
                )
                for axis in _first_wave
            }
            for axis in _first_wave:
                cr, tr = _futs[axis].result()
                axis_results[axis] = cr
                topic_results[axis] = tr
    else:
        for axis in _first_wave:
            cr, tr = _resolve_rated_topic(
                axis, ctx, record, client, cross_check, progress_cb, _model,
            )
            axis_results[axis] = cr
            topic_results[axis] = tr

    # Second wave: empirical support, with the quantitative findings in hand.
    ctx["qu_context"] = _qu_context(axis_results.get("quantitative_understanding"))
    cr, tr = _resolve_rated_topic(
        "empirical_support", ctx, record, client, cross_check, progress_cb, _model,
    )
    axis_results["empirical_support"] = cr
    topic_results["empirical_support"] = tr

    bp = axis_results["biological_plausibility"]
    emp = axis_results["empirical_support"]
    qu = axis_results["quantitative_understanding"]

    # Apply per-axis overrides FIRST so the overall is computed post-override.
    override_notes: list[str] = []
    bp = _apply_override(record, "biological_plausibility", bp, override_notes)
    emp = _apply_override(record, "empirical_support", emp, override_notes)
    qu = _apply_override(record, "quantitative_understanding", qu, override_notes)
    # keep topic_results in sync with applied overrides
    topic_results["biological_plausibility"] = _sync_topic(topic_results["biological_plausibility"], bp)
    topic_results["empirical_support"] = _sync_topic(topic_results["empirical_support"], emp)
    topic_results["quantitative_understanding"] = _sync_topic(topic_results["quantitative_understanding"], qu)

    # Overall WoE: BP-anchored deterministic rating + LLM narrative (§5.10).
    # The grounded genuine-inconsistency signal (empirical axis) can downgrade the
    # integrated confidence indicator one level (§3G-iii).
    _emp_tr = topic_results.get("empirical_support")
    _genuine = bool((getattr(_emp_tr, "extra", None) or {}).get("genuine_inconsistency", False))
    overall_rating, overall_note = _resolve_overall(
        bp, emp, qu, record, client, _model, has_genuine_inconsistency=_genuine)
    overall_rating, overall_note = _apply_overall_override(
        record, overall_rating, overall_note, override_notes,
    )
    # The low-agreement qualifier. The indicator consumes the MODAL plausibility
    # level, so when a third of the rating calls disagreed with that level the
    # indicator is resting on a level the instrument did not reproduce — and a
    # reader comparing two KERs needs to see which of them that applies to.
    _overall_extra: dict = {}
    _bp_vote = ((topic_results.get("biological_plausibility").extra or {})
                .get("vote") if topic_results.get("biological_plausibility") else None)
    if _bp_vote and _bp_vote.get("low_agreement"):
        overall_note = (
            overall_note.rstrip()
            + " Low agreement on the anchoring axis: "
            + str(_bp_vote.get("summary", "")).strip()
            + " The indicator consumes the modal level, so it rests on a call the "
              "rating was not able to reproduce across attempts."
        )
        _overall_extra["low_agreement"] = True
        _overall_extra["anchor_vote"] = _bp_vote

    topic_results["overall_ker_woe"] = TopicResult(
        topic_key="overall_ker_woe", kind="synthesis", rating=overall_rating,
        narrative=overall_note,
        **uncertainty_fields(
            _overall_uncertainties(bp, emp, qu),
            drafted=any(topic_results[a].uncertainty_state in ("text", "none_identified")
                        for a in RATED_AXES if a in topic_results)),
        extra=_overall_extra,
    )

    rationale = _build_rollup_rationale(
        bp, emp, qu, overall_rating, overall_note, cross_check, override_notes,
    )
    rollup_parts = _build_rollup_parts(
        bp, emp, qu, overall_rating, overall_note, cross_check, override_notes,
    )

    # Persist topic results onto the record (mutation; callers save afterwards).
    record.topic_results.update(topic_results)

    return TailoredBHAssessment(
        biological_plausibility=bp,
        empirical_support=emp,
        quantitative_understanding=qu,
        overall_ker_woe=overall_rating,
        rollup_rationale=rationale,
        rollup_parts=rollup_parts,
    )


def build_evidence_context(record: EvaluationRecord) -> dict:
    """
    Deterministic: collapse the admissible statements into a per-axis evidence
    summary plus a PMCID → citation map. PENDING + ACCEPTED are admissible;
    REJECTED are excluded. Legacy ``tbh_*`` keys are normalised; essentiality
    statements are ignored (dropped from KER scope).
    """
    admissible = [s for s in record.statements if s.status != StatementStatus.REJECTED]
    meta_by_pmcid = {m["pmcid"]: m for m in (record.articles_metadata or [])}

    def _cite(pmcid: str) -> str:
        return short_citation(meta_by_pmcid.get(pmcid), pmcid)

    cite_map: dict[str, str] = {s.span.pmcid: _cite(s.span.pmcid) for s in admissible}

    def _summ(s: GroundedStatement) -> dict:
        return {
            "id": s.id,
            "claim": s.claim,
            "pmcid": s.span.pmcid,
            "quote": s.span.verbatim_quote,
            "cite": cite_map.get(s.span.pmcid, s.span.pmcid),
            # The rating and appraisal prompts are both instructed that study design
            # matters (a review can document a mechanism while contributing nothing to
            # observed concordance). It has to travel WITH each statement for that
            # instruction to be executable — an aggregate histogram cannot tell the
            # model which citation is the in vivo one (audit finding A3).
            "study_type": (s.study_type or "design not classified"),
            "stance": s.stance.value,
            "counter_reason": s.counter_reason,
        }

    considerations: dict[str, dict] = {}
    for axis in RATED_AXES:
        relevant = [s for s in admissible if normalize_key(s.consideration_key) == axis]
        # What the rating READS is the selected subset; what the axis HAS is the
        # admitted set. The two were the same number before the split and the
        # difference has to stay visible, because a rating formed over 30 of 97
        # admitted statements is a different object from one formed over all 30
        # that existed. Records written before the split carry
        # selected_for_rating=True by default, so they read exactly as before.
        selected = [s for s in relevant if getattr(s, "selected_for_rating", True)]
        supporting = [s for s in selected if s.supports]
        counter = [s for s in selected if s.counter]
        # Context is shown, not rated: it never enters n_sources, has_counter or
        # the supporting and counter counts.
        context = [s for s in selected if s.stance is Stance.CONTEXT]
        admitted_supporting = [s for s in relevant if s.supports]
        admitted_counter = [s for s in relevant if s.counter]
        counter_by_reason: dict[str, int] = {}
        for s in counter:
            counter_by_reason[s.counter_reason or "other"] = (
                counter_by_reason.get(s.counter_reason or "other", 0) + 1)
        considerations[axis] = {
            "supporting": [_summ(s) for s in supporting],
            "counter": [_summ(s) for s in counter],
            "context": [_summ(s) for s in context],
            "counter_by_reason": counter_by_reason,
            "n_admitted_context": sum(1 for s in relevant if s.stance is Stance.CONTEXT),
            # Distinct PAPERS across the evidence items of the supporting uses: a
            # statement backed by three papers counts three, two statements from
            # one paper count one (statement engine P7).
            "n_sources": len({p for s in supporting for p in s.papers}),
            "has_counter": len(counter) > 0,
            # Admitted-but-unselected, so a narrative can say so and the UI can show it.
            "n_admitted_supporting": len(admitted_supporting),
            "n_admitted_counter": len(admitted_counter),
            "n_unselected": (len(admitted_supporting) - len(supporting)
                             + len(admitted_counter) - len(counter)),
            "n_admitted_sources": len({p for s in admitted_supporting for p in s.papers}),
            "supporting_ids": [s.id for s in supporting],
            "counter_ids": [s.id for s in counter],
        }

    return {
        "considerations": considerations,
        "cite_map": cite_map,
        "ker_id": record.ker_structure.aop_wiki_id or record.ker_id,
        "annotation_context": record.annotation_context,
        "upstream": record.upstream_ke.title,
        "downstream": record.downstream_ke.title,
    }


def ordinal_cross_check(ctx: dict, record: EvaluationRecord | None = None) -> dict[str, ConfidenceLevel]:
    """
    Advisory count anchor for EMPIRICAL SUPPORT ONLY.

    Only the empirical-support descriptors contain a quantity: "multiple studies"
    against "a small number of specific stressors" against "limited or no
    studies". The unit they count is studies showing a dependent change in BOTH
    key events under a specific stressor — which is exactly what the study
    records hold — so that is the unit counted here.

    Biological plausibility and quantitative understanding get no anchor. Their
    descriptors are about extent of documentation and acceptance, and about
    predictive precision and domain coverage; nothing in them is counted, so a
    count cannot anchor them. Anchoring them on distinct source counts was a
    category error that made the anchor read High on any run with three papers.

    What is returned is the COUNT alone, under ``__n_stressors__``. No grade is
    derived from it and no rating is ever set or contradicted: the Handbook's
    empirical descriptors turn on this quantity but give no thresholds for it,
    and each descriptor is a conjunction whose other limbs a count cannot read.
    """
    if record is None:
        return {}
    try:
        from .domain_scope import handbook_empirical_counts
        counts = handbook_empirical_counts(record.study_records)
    except Exception as exc:   # noqa: BLE001 — the anchor is advisory, never fatal
        log.debug("empirical anchor unavailable: %s", exc)
        return {}
    # In-domain studies are the ones that can establish concordance within the
    # authored applicability domain; out-of-domain studies inform the
    # mechanism-wide picture but cannot, so they are not counted here.
    n = int(counts.get("stressors_dependent_change_both_in_domain", 0) or 0)
    # The COUNT, not a grade. The thresholds that used to turn it into
    # High/Moderate/Low (2 -> Moderate, >=3 -> High) appear nowhere in the
    # Handbook: it says "a wide range" and "a small number" of stressors and
    # never numbers them, and each descriptor is a CONJUNCTION whose other limbs
    # (concordance evidence, data gaps, unexplained inconsistencies) a count
    # cannot see. Publishing a derived grade beside the model's call presented an
    # invented scale as a rival Handbook rating.
    return {"__n_stressors__": n}


# Integrated BP×empirical confidence matrix (rows = biological plausibility,
# columns = empirical support). There are three columns, not four: an empirical
# rating of Not Specified never reaches the matrix at all, because guardrail 1b
# abstains the indicator first. That is a deliberate departure from Becker et al.
# 2015 KER7 (strong plausibility + no empirical data → Moderate), and the reason is
# that Becker's experts knew the literature carried no empirical data, whereas an
# automated Open-Access run cannot distinguish "the literature reports none" from
# "this run retrieved none". Reporting Moderate over that difference would assert a
# confidence the run never established; the axis's empty_reason records which case
# it actually was.
# This REPLACES the former "overall = BP verbatim" rule, which overextended the
# Handbook's "BP is the most influential consideration" (§4C-i) into "overall = BP"
# and could never let missing empirical support or inconsistencies lower the call
# (§4C-ii; Becker KER7). The combined value is a Ponder convenience, not a Handbook
# element (the Handbook keeps the three calls separate and integrates only at the
# AOP level).
_H = ConfidenceLevel.HIGH
_M = ConfidenceLevel.MODERATE
_L = ConfidenceLevel.LOW
_NS = ConfidenceLevel.NOT_SPECIFIED
_WOE_MATRIX: dict[ConfidenceLevel, dict[str, ConfidenceLevel]] = {
    _H: {"High": _H, "Moderate": _M, "Low": _M},
    _M: {"High": _M, "Moderate": _M, "Low": _L},
    # BP Low caps the indicator at Low whatever the empirical column says: the
    # indicator is anchored on plausibility, and a value above its own anchor
    # cannot be defended against the Low plausibility descriptor. Strong empirical
    # concordance under a Low plausibility call is not discarded — it is reported
    # unmodified as the empirical axis, which is where it belongs.
    # BP Low caps the indicator at Low whatever the empirical column says, and the
    # Handbook's own descriptor is why: Low biological plausibility is defined as
    # "there is empirical support for a statistical association between KEs but
    # structural or functional relationship between them is not understood"
    # (ENV/JM/MONO(2016)12 p.53). Strong empirical support is therefore already
    # PART of the Low descriptor, not a reason to promote past it — a rule that
    # raised Low+High to Moderate could never report the descriptor's own archetype.
    # The empirical evidence is not discarded: it is published unmodified as the
    # empirical axis, which is where a reader looking for it will be.
    _L: {"High": _L, "Moderate": _L, "Low": _L},
}


def _emp_column(emp: ConfidenceLevel) -> str:
    """
    Empirical rating → matrix column.

    Not Specified has no column: an abstaining empirical axis makes the indicator
    abstain too (guardrail 1b), so it never reaches the matrix. Only High,
    Moderate and Low do.
    """
    if emp == ConfidenceLevel.HIGH:
        return "High"
    if emp == ConfidenceLevel.MODERATE:
        return "Moderate"
    return "Low"


def _downgrade_one(level: ConfidenceLevel) -> ConfidenceLevel:
    """Knock a rating down one ordinal level (High→Moderate→Low; Low/NS unchanged)."""
    return {ConfidenceLevel.HIGH: ConfidenceLevel.MODERATE,
            ConfidenceLevel.MODERATE: ConfidenceLevel.LOW}.get(level, level)


def priority_rollup(
    ratings: dict[str, ConfidenceLevel], *, has_genuine_inconsistency: bool = False,
) -> ConfidenceLevel:
    """
    Integrated KER confidence roll-up (NOT a Handbook element — a Ponder convenience).
    Applies the BP\u00d7empirical matrix above, then three guardrails in order:
      1. BP = Not Specified → overall Not Specified (mechanism unassessable).
      1b. Empirical support = Not Specified → overall Not Specified. "No empirical
         data was found" is not the same claim as "the empirical data is weak",
         and an indicator that reports Moderate over an abstaining axis asserts a
         confidence the evidence never supported.
      2. No overall High unless BP = High AND empirical ≥ Moderate (matrix invariant).
      3. A genuine, unexplained empirical inconsistency knocks the result down one
         ordinal level (§3G-iii).
    Quantitative understanding is NOT an input to the number — narrative qualifier only.
    Accepts either the rated-axis keys or the legacy ``tbh_*`` keys.
    """
    bp = ratings.get("biological_plausibility")
    if bp is None:
        bp = ratings.get("tbh_biological_plausibility", ConfidenceLevel.NOT_SPECIFIED)
    emp = ratings.get("empirical_support")
    if emp is None:
        emp = ratings.get("tbh_empirical_support", ConfidenceLevel.NOT_SPECIFIED)

    # Guardrail 1: BP unassessable → overall unassessable. Which of the three
    # abstention paths fired — an evidence gate, a model abstention, or a reply
    # that did not parse — is recorded on the axis as ``abstention_kind`` and is
    # reported beside this result (NL-61). The guardrail treats them alike
    # because an unassessable mechanism is unassessable either way; a READER
    # must not, because "no evidence was found" and "the call returned nothing
    # readable" are different claims about the same output.
    if bp == ConfidenceLevel.NOT_SPECIFIED:
        return ConfidenceLevel.NOT_SPECIFIED

    # Guardrail 1b: an abstaining empirical axis makes the indicator abstain. The
    # axis abstains when no admissible empirical evidence was grounded at all, or
    # when the verdict returned no parseable rating — in both cases there is
    # nothing to integrate, and the empty_reason on the axis says which it was.
    if emp == ConfidenceLevel.NOT_SPECIFIED:
        return ConfidenceLevel.NOT_SPECIFIED

    result = _WOE_MATRIX[bp][_emp_column(emp)]
    # Guardrail 2: a High overall requires High BP and at least Moderate empirical.
    if result == ConfidenceLevel.HIGH:
        assert bp == ConfidenceLevel.HIGH and emp in (
            ConfidenceLevel.HIGH, ConfidenceLevel.MODERATE), (bp, emp)
    # Guardrail 3: genuine unexplained inconsistency downgrades one level.
    if has_genuine_inconsistency:
        result = _downgrade_one(result)
    return result


# ── internals: per-topic resolution ─────────────────────────────────────────────
def _axis_effort(axis: str, ctx: dict, record: EvaluationRecord, c: dict) -> dict:
    """
    Effort and yield for one axis, as recorded — never as assumed.

    ``counter_queries_issued`` answers "how hard did this run look for evidence
    AGAINST the relationship", which is what makes "no counter-evidence found"
    interpretable. It is None when the run recorded no retrieval attributable to
    this axis: that is "not recorded", and reporting it as 0 would claim a
    disconfirming search was attempted and came back empty.
    """
    from backend.store.statement_ids import normalise_topic_key

    log = list(record.retrieval_log or [])
    attributed = [
        r for r in log
        if normalise_topic_key(str(r.get("consideration_key") or "")) == axis
    ]
    queries_issued: int | None = len(attributed) if attributed else None
    counter_queries: int | None = (
        sum(1 for r in attributed if str(r.get("intent")) == "counter")
        if attributed else None
    )

    admissible = [
        st for st in record.statements
        if normalise_topic_key(st.consideration_key) == axis
        and st.status != StatementStatus.REJECTED
    ]
    n_accepted = sum(1 for st in admissible if st.status == StatementStatus.ACCEPTED)

    return {
        "n_distinct_sources": c.get("n_sources"),
        "queries_issued": queries_issued,
        "counter_queries_issued": counter_queries,
        "n_admissible": len(admissible),
        "n_accepted": n_accepted,
    }


def _empty_reason(axis: str, record: EvaluationRecord, effort: dict) -> str:
    """Why this axis carries no evidence — the specific reason, from the run."""
    n_indexed = len(record.pmcids_retrieved or [])
    if n_indexed == 0:
        return (
            "No Open Access full text was indexed for this relationship, so there was "
            "no passage from which a verbatim-grounded statement could be cut. The "
            "absence of evidence here is an absence of retrievable literature, not a "
            "finding about the relationship."
        )
    q = effort.get("queries_issued")
    if q is None:
        return (
            f"{n_indexed} full text(s) were indexed, but this run attributed no retrieval "
            f"query to this consideration, so the literature was not interrogated for it. "
            f"Nothing follows about the relationship."
        )
    cq = effort.get("counter_queries_issued") or 0
    return (
        f"{q} retrieval quer{'y' if q == 1 else 'ies'} ({cq} of them seeking disconfirming "
        f"evidence) were issued against {n_indexed} indexed full text(s), and no passage met "
        f"the verbatim-grounding requirement for this consideration."
    )


def _resolve_rated_topic(
    axis: str,
    ctx: dict,
    record: EvaluationRecord,
    client: Any | None,
    cross_check: dict[str, ConfidenceLevel],
    progress_cb: Callable[[str], None] | None,
    model: str | None = None,
) -> tuple[ConsiderationResult, TopicResult]:
    c = ctx["considerations"][axis]
    supporting_ids = c["supporting_ids"]
    counter_ids = c["counter_ids"]

    if not supporting_ids:
        _no_ev = "No admissible supporting evidence."
        if axis == "quantitative_understanding":
            # The three QU subsections (response-response, time-scale, feedback loops)
            # are descriptive mechanistic prose, NOT graded concordance statements —
            # make the Not-Specified rating consistent with their presence below.
            _no_ev = (
                "No admissible graded quantitative statements were grounded on this axis, "
                "so it is Not Specified. The response-response, time-scale, and "
                "feedback-loop subsections below summarise the available descriptive "
                "mechanistic detail but are not graded evidence."
            )
        _effort = _axis_effort(axis, ctx, record, c)
        _appraisal = _appraise_axis(axis, ctx, record, c, client, progress_cb, model)
        cr = ConsiderationResult(
            rating=ConfidenceLevel.NOT_SPECIFIED,
            evidence_confidence=EvidenceConfidence.INSUFFICIENT,
            narrative=_no_ev,
            uncertainties="",
            supporting_statement_ids=[],
            counter_statement_ids=counter_ids,
            abstention_kind="no_evidence",
            empty_reason=_empty_reason(axis, record, _effort),
            evidence_appraisal=_appraisal,
            **_effort,
        )
        tr = TopicResult(
            topic_key=axis, kind="rated", rating=ConfidenceLevel.NOT_SPECIFIED,
            narrative=cr.narrative, **uncertainty_fields("", drafted=False),
            supporting_statement_ids=[], counter_statement_ids=counter_ids,
            no_evidence=True, extra={"n_distinct_sources": cr.n_distinct_sources,
                                     "evidence_counts": _axis_counts(c)},
        )
        return cr, tr

    # EVERY rated axis runs k over the SAME selected evidence (NL-60). Biological
    # plausibility was voted first because it anchors the integrated indicator, but
    # the measurement argument does not stop at that axis: the twenty-run study
    # found empirical support reproducing its modal level in 18 of 20 runs and
    # biological plausibility in 17 of 20, so both carry variance a single call
    # hides, and quantitative understanding read one level in 20 of 20 runs, which
    # is a claim about discrimination that only a vote can start to test. The vote
    # does not remove the instability — it measures it, and publishes the
    # measurement beside the level.
    #
    # Vote members read an IDENTICAL evidence set by construction, which is what
    # makes the within-run spread the only estimate of rating-stage variance with
    # the evidence held fixed. That is the quantity the 2026-10-23 records cannot
    # produce, because no two of their replicates share an evidence set.
    _vote = None
    if client is not None and _RATING_VOTE_K > 1:
        llm, _vote = _vote_topic_verdict(axis, ctx, client, progress_cb, model, record)
    else:
        llm = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
    # F8: the rating is the LLM's reasoned H/M/L. When the verdict call returns no
    # parseable rating it ABSTAINS to Not Specified — it is NEVER backfilled from the
    # source count, so the 'never count' guarantee holds for the rating. cross_check
    # (count-based) stays advisory: it is logged as a disagreement in the summary
    # indicator, never used to set a rating.
    _call_failed = llm.get("__call_failed__")
    if _call_failed:
        _ledger.record_failure(record, stage="rating", target=axis,
                               kind="error", message=str(_call_failed))
    rating = _parse_rating(llm.get("rating"))
    conf = _parse_confidence(None, c["n_sources"])
    _parsed_ok = (isinstance(llm.get("rating"), str)
                  and llm["rating"].strip() in {cl.value for cl in ConfidenceLevel})
    # NL-61. An unparseable reply is retried once, exactly as a vote member is
    # (`_vote_topic_verdict`), before it is recorded as an instrument failure. A
    # reply that still does not parse enters the failure ledger under its own
    # kind, so the parse-failure rate is a quantity the run summary can report
    # rather than something a reader reconstructs from narrative text.
    #
    # When a vote ran, the retry already happened INSIDE it, per member, and its
    # outcome is the answer. A further single call here used to run after a vote
    # that had abstained or been unreadable and could overturn it with a fourth
    # reading, so the published level was not the level the k=3 vote reached.
    if not _parsed_ok and not _call_failed and client is not None and _vote is None:
        llm = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
        _call_failed = llm.get("__call_failed__")
        rating = _parse_rating(llm.get("rating"))
        _parsed_ok = (isinstance(llm.get("rating"), str)
                      and llm["rating"].strip() in {cl.value for cl in ConfidenceLevel})
        if not _parsed_ok and not _call_failed:
            _ledger.record_failure(
                record, stage="rating", target=axis, kind="unparseable_rating",
                message=("the verdict reply carried no parseable rating after one "
                         "retry; recorded as an instrument failure, not as a level"))
            record.prisma_counts["rating_parse_failures"] = int(
                record.prisma_counts.get("rating_parse_failures", 0)) + 1
        record.prisma_counts["rating_parse_retries"] = int(
            record.prisma_counts.get("rating_parse_retries", 0)) + 1
    if _as_text(llm.get("narrative")):
        narrative = _as_text(llm.get("narrative"))
    elif _parsed_ok:
        narrative = (
            f"Rated {rating.value} over {len(supporting_ids)} supporting and "
            f"{len(counter_ids)} counter statement(s)."
        )
    elif _call_failed:
        narrative = (
            f"The verdict call for this axis did not complete ({_call_failed}), so the "
            f"axis was NOT assessed. This is not a judgement that the evidence is weak: "
            f"{len(supporting_ids)} supporting statement(s) were admitted and never read "
            f"by a rating call. Re-assess to produce a rating."
        )
    else:
        narrative = (
            f"The qualitative verdict call returned no parseable rating over "
            f"{len(supporting_ids)} supporting statement(s); the axis abstains to Not "
            f"Specified rather than inferring a rating from the source count."
        )
    # Optional, and never filled in by the engine. The model's own statement, plus
    # the two things the engine knows better than the model: the plausibility
    # strands left unfilled, and that quantitative imprecision exists only where
    # numbers were extracted.
    uncertainties = (_as_text(llm.get("uncertainties")) or "").strip()
    _drafted = _parsed_ok and not _call_failed
    _unfilled: list[str] = []
    if axis == "biological_plausibility" and _drafted:
        _unfilled = _unfilled_strands(llm)
        if _unfilled:
            uncertainties = (uncertainties + " " if uncertainties else "") + (
                "Not characterised in the retrieved evidence: "
                + "; ".join(_BP_STRANDS[k] for k in _unfilled) + ".")
    if axis == "quantitative_understanding" and _drafted:
        from .quantitative_object import detect as _detect_qobj
        uncertainties = (
            uncertainties if (ctx.get("qobj") or _detect_qobj(record)).found else
            "Imprecision is not characterised: no equation, point estimate or "
            "measured lag was extracted from the evidence read.")

    cr = ConsiderationResult(
        rating=rating,
        evidence_confidence=conf,
        narrative=narrative,
        uncertainties=uncertainties,
        # NL-61. Four outcomes, not three. ``model_abstained`` means the model
        # answered Not Specified, which is a judgement the Handbook allows and
        # which the evidence may well support. ``unparseable`` means the reply
        # carried no rating this code could read, which is an INSTRUMENT FAILURE
        # and is not a finding about the evidence. Counting the second as the
        # first mixes a parse failure into an agreement statistic and, through
        # rollup guardrails 1 and 1b, abstains the whole indicator on a run where
        # nothing was actually assessed.
        abstention_kind=(
            None if (_parsed_ok and rating != ConfidenceLevel.NOT_SPECIFIED)
            else ("call_failed" if _call_failed
                  else ("model_abstained" if _parsed_ok else "unparseable"))
        ),
        supporting_statement_ids=supporting_ids,
        counter_statement_ids=counter_ids,
        # Only claims whose ids survived the handle map, so a narrative_claims
        # list on a record always names statements that exist. Empty when the
        # model did not return the field, which is what keeps the resolver's
        # citation-level path in use for every record written before this.
        # Only when the narrative is the model's own. The abstention branches
        # above substitute an engine-written sentence, and claims resolved
        # against a narrative that was then replaced would point into text no
        # reader will see.
        narrative_claims=(
            [cl for cl in (llm.get("narrative_claims") or []) if isinstance(cl, dict)]
            if _as_text(llm.get("narrative")) else []
        ),
        ungrounded_citations=[str(x) for x in (llm.get("__citation_violations__") or [])],
        evidence_appraisal=_appraise_axis(axis, ctx, record, c, client, progress_cb, model),
        **_axis_effort(axis, ctx, record, c),
    )

    # Topic-specific structured payload.
    extra: dict = {"n_distinct_sources": c.get("n_sources"),
                   "evidence_counts": _axis_counts(c)}
    if _unfilled:
        extra["unfilled_strands"] = _unfilled
    if _vote is not None:
        # The measurement travels with the rating. A reader seeing High needs to
        # know whether all three calls said High or two of three did.
        extra["vote"] = {
            "k": _vote.k, "counted": _vote.counted, "levels": _vote.levels,
            "agreement": _vote.agreement, "spread": _vote.spread,
            "model_abstentions": _vote.model_abstentions,
            "failures": _vote.failures, "parse_failures": _vote.parse_failures,
            "low_agreement": _vote.low_agreement,
            "summary": _vote.summary(),
        }
        # The full per-axis vote block already travels on the TopicResult, under
        # ``extra["vote"]``, which is where a reader and a renderer find it. PRISMA
        # accounting is a ledger of INTEGER counts (``prisma_counts`` is typed
        # ``dict[str, int]``), so only scalars go here, one key per axis, and the
        # existing ``bp_*`` keys are kept so stored records keep resolving.
        record.prisma_counts[f"vote_agreement_pct_{axis}"] = (
            int(round((_vote.agreement or 0) * 100)))
        record.prisma_counts[f"vote_spread_levels_{axis}"] = int(_vote.spread or 0)
        record.prisma_counts[f"vote_counted_{axis}"] = int(_vote.counted)
        if axis == "biological_plausibility":
            record.prisma_counts["bp_vote_agreement_pct"] = (
                int(round((_vote.agreement or 0) * 100)))
            record.prisma_counts["bp_vote_spread_levels"] = int(_vote.spread or 0)
    for k in ("response_response", "time_scale", "feedback_loops"):
        if k in llm:
            extra[k] = _as_text(llm[k])          # free-text → coerce list/obj to str
    # Empirical-support axis: a genuine, §3G-iii-reasoned inconsistency that the
    # integrated roll-up uses to downgrade the overall call (absent → False).
    if "genuine_unexplained_inconsistency" in llm:
        extra["genuine_inconsistency"] = bool(llm.get("genuine_unexplained_inconsistency"))
    # Concordance rows. The contract is now by_group — species + sex + life stage —
    # because a pattern that holds in adult males and fails in juveniles is two
    # findings, and the species-only key lost the one a reader needs. Rows are also
    # published under by_species so stored records and the existing renderers keep
    # resolving; the renderers read whichever is present.
    if "by_group" in llm:
        extra["by_group"] = llm["by_group"]
        extra.setdefault("by_species", llm["by_group"])
    elif "by_species" in llm:
        extra["by_species"] = llm["by_species"]  # structured list of dicts, keep as-is
    for key in ("other_evidence", "by_characteristic", "limits_the_rating",
                "link_evidence", "object_evidence", "documentation_standing"):
        if key in llm and llm[key]:
            extra[key] = llm[key] if isinstance(llm[key], (list, dict)) else _as_text(llm[key])
    # Measurability constraints are reported SEPARATELY from biological uncertainty:
    # "the observation cannot currently be made" is a different class of limitation
    # from "the science is unsettled", and on some KERs it is the decisive one.
    measurability = _as_text(llm.get("measurability_constraints", "")).strip()

    methods = ""
    if axis == "quantitative_understanding":
        # Why a Low here may be a statement about the CITABLE evidence rather than
        # about the relationship. Quantitative understanding read Low in 20 of 20
        # runs of the study, and nothing in the record distinguished "the rubric is
        # unreachable from quotable prose" from "the corpus held no quantitative
        # object". The detector answers the second; this note states the first.
        from .quantitative_object import REACHABILITY_NOTE, detect
        qobj = detect(record)
        methods = REACHABILITY_NOTE
        extra["quantitative_object_found"] = qobj.found
        extra["quantitative_object_summary"] = qobj.summary()
        extra["quantitative_object_evidence"] = [
            {"kind": k, "pmcid": pm, "text": txt} for k, pm, txt in qobj.evidence]
        extra["quantitative_object_direction_only"] = qobj.direction_only_count
        record.prisma_counts["quantitative_object_found"] = int(qobj.found)
        record.prisma_counts["quantitative_object_spans"] = len(qobj.evidence)

    tr = TopicResult(
        topic_key=axis, kind="rated", rating=rating, narrative=narrative,
        methods=methods,
        **uncertainty_fields(uncertainties, drafted=_drafted,
                             counts=_axis_counts(c)),
        measurability_constraints=measurability,
        supporting_statement_ids=supporting_ids, counter_statement_ids=counter_ids,
        # The same claims the consideration carries. The KER page renders from
        # TopicResult and the WoE page from ConsiderationResult, and a marker
        # that appeared on one page and not the other would be a difference in
        # the interface standing in for no difference in the evidence.
        narrative_claims=cr.narrative_claims,
        ungrounded_citations=cr.ungrounded_citations,
        extra=extra,
    )
    return cr, tr


def _resolve_overall(
    bp: ConsiderationResult,
    emp: ConsiderationResult,
    qu: ConsiderationResult,
    record: EvaluationRecord,
    client: Any | None,
    model: str | None = None,
    has_genuine_inconsistency: bool = False,
) -> tuple[ConfidenceLevel, str]:
    ratings = {
        "biological_plausibility": bp.rating,
        "empirical_support": emp.rating,
        "quantitative_understanding": qu.rating,
    }
    authoritative = priority_rollup(
        ratings, has_genuine_inconsistency=has_genuine_inconsistency)
    # Did guardrail 3 actually move the value? _downgrade_one floors at Low, so when
    # the BP×empirical matrix already returns Low the guardrail is a no-op and the
    # report must NOT claim a downgrade that did not happen.
    _pre_guardrail = priority_rollup(ratings, has_genuine_inconsistency=False)
    _downgrade_applied = has_genuine_inconsistency and authoritative != _pre_guardrail

    if bp.rating == ConfidenceLevel.NOT_SPECIFIED:
        return (
            ConfidenceLevel.NOT_SPECIFIED,
            "Biological plausibility is Not Specified; overall KER WoE cannot be "
            "determined (biological plausibility is the most influential "
            "consideration — Handbook §4C-i; Becker et al. 2015).",
        )

    # LLM supplies the narrative only; the rating is fixed by the deterministic matrix.
    llm = _llm_overall_narrative(bp, emp, qu, record, client, model)
    note = llm.get("narrative") or (
        "KER confidence summary indicator — an integrated call over biological "
        "plausibility and empirical support (biological plausibility is the most "
        "influential consideration — Handbook §4C-i; Becker 2015, but a lack of "
        "empirical support diminishes overall confidence — §4C-ii, Becker KER7). "
        "This combined value is a Ponder convenience, not a Handbook element — the "
        "Handbook reports the three axes separately (§3) and integrates only at the "
        "AOP level (§4). Quantitative understanding qualifies the narrative but is "
        "not an input to the indicator."
    )
    if _downgrade_applied:
        note += (
            " A genuine, unexplained empirical inconsistency was flagged (§3G-iii), "
            f"downgrading the indicator from {_pre_guardrail.value} to "
            f"{authoritative.value}."
        )
    elif has_genuine_inconsistency:
        note += (
            " A genuine, unexplained empirical inconsistency was flagged (§3G-iii); "
            f"the indicator was already at {authoritative.value}, the floor of the "
            "scale, so no further downgrade was applied."
        )
    note += (
        f" Axis ratings: BP={bp.rating.value}, empirical={emp.rating.value}, "
        f"QU={qu.rating.value} → confidence summary indicator={authoritative.value}."
    )
    return authoritative, note


# ── LLM calls ───────────────────────────────────────────────────────────────────

def _default_model_for_calls(role: str = "verdict") -> str:
    """Provider-correct model id for a direct LLM call (Gemini or Claude)."""
    from backend.llm_provider import default_model
    return default_model(role)


def _ensure_client(client: Any | None, api_key: str) -> Any | None:
    if client is not None:
        return client
    if not api_key:
        return None
    try:
        from backend.llm_provider import make_client
        return make_client(api_key)
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not construct LLM client: %s", exc)
        return None


def _format_evidence(c: dict) -> tuple[str, dict[str, str]]:
    """Render one axis's admissible statements, each carrying its source design (A3).

    Returns the block and the handle map ``S7 -> statement id``. The handles let
    a rating say which statements each of its claims rests on; the map is what
    turns that answer back into real ids, and a handle the model invents simply
    does not appear in it.
    """
    from .statement_selection import render_statement_line

    refs: dict[str, str] = {}

    def _line(mark: str, x: dict) -> str:
        design = x.get("study_type") or "design not classified"
        ref = f"S{len(refs) + 1}"
        if x.get("id"):
            refs[ref] = x["id"]
        return "  " + render_statement_line(
            cite=x["cite"], pmcid=x.get("pmcid", "?"), claim=x["claim"],
            quote=x["quote"], mark=mark, design=design, ref=ref)

    lines: list[str] = []
    lines.append("Supporting evidence (citation; source study design):")
    for x in c["supporting"]:
        lines.append(_line("+", x))
    lines.append("Counter-evidence:")
    if c["counter"]:
        for x in c["counter"]:
            lines.append(_line("\u2212", x))
    else:
        lines.append("  (none admissible)")
    if c.get("context"):
        lines.append("Context (background that is neither support nor contradiction; "
                     "not evidence for or against the link):")
        for x in c["context"]:
            lines.append(_line("~", x))
    return "\n".join(lines), refs


def _qu_context(qu: ConsiderationResult | None) -> str:
    """
    Render the quantitative-understanding finding for the empirical-support prompt
    (Annex 1 footnote b, audit finding A4). Empty when the axis was not resolved —
    an absent context is reported as absent, never fabricated.
    """
    if qu is None:
        return ""
    rating = getattr(getattr(qu, "rating", None), "value", "") or "Not Specified"
    narrative = (getattr(qu, "narrative", "") or "").strip()
    if not narrative:
        return f"Quantitative understanding: {rating}."
    return f"Quantitative understanding: {rating}. {narrative[:1200]}"


def resolve_claim_refs(payload: dict, refs: dict[str, str],
                       narrative: str = "") -> list[dict]:
    """Turn the model's ``narrative_claims`` into claims carrying REAL ids.

    Three things are enforced here rather than trusted. A handle the model
    invented is dropped, because an id that names no statement would put a marker
    in the interface pointing at nothing. A claim whose text is not in the
    narrative is kept but marked, since the renderer locates a claim by finding
    its text and cannot place one that is not there. And a claim left with no ids
    is passed through as ``not_characterised`` rather than discarded: an
    unsupported claim is a finding the rubric reviewer asks about, and deleting it
    here would hide exactly what the contract exists to surface.
    """
    raw = payload.get("narrative_claims")
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        text = str(row.get("text") or "").strip()
        if not text:
            continue
        ids, unknown = [], []
        for h in (row.get("statement_ids") or []):
            key = str(h).strip()
            if key in refs:
                ids.append(refs[key])
            elif refs.get(key.upper()):
                ids.append(refs[key.upper()])
            else:
                unknown.append(key)
        out.append({
            "text": text,
            "statement_ids": list(dict.fromkeys(ids)),
            "not_characterised": bool(row.get("not_characterised")) or not ids,
            # Kept, not swallowed: a model naming handles that do not exist is a
            # prompt-compliance signal the next review should be able to see.
            "unknown_handles": unknown,
            "found_in_narrative": (text in narrative) if narrative else None,
        })
    return out


def _with_refs(refs: dict[str, str], prompt: str) -> tuple[str, dict[str, str]]:
    """Pair a built prompt with the handle map its evidence block printed."""
    return prompt, refs


def _build_topic_prompt(axis: str, ctx: dict) -> tuple[str, dict[str, str]]:
    up, dn, ker_id = ctx["upstream"], ctx["downstream"], ctx["ker_id"]
    c = ctx["considerations"][axis]
    evidence, refs = _format_evidence(c)
    evidence += ctx.get("annotation_context") or ""
    if axis == "biological_plausibility":
        # The documentation-extent counts, from the same function that supplies the
        # appraisal. One source of truth: a rating and an appraisal reasoning from
        # two different counts of the same evidence is a defect waiting to surface
        # in a review, and the High descriptor turns on extent.
        return _with_refs(refs, prompts.build_biological_plausibility_prompt(
            up, dn, ker_id, evidence,
            documentation_extent=ctx.get("documentation_extent", "")))
    if axis == "quantitative_understanding":
        # The four Annex 2 characteristics, written by the descriptive phase that
        # now runs BEFORE this call. ctx carries them so the rating reads what the
        # assessment established rather than re-deriving it from the pool.
        return _with_refs(refs, prompts.build_quantitative_understanding_prompt(
            up, dn, ker_id, evidence,
            response_response=ctx.get("qu_response_response", ""),
            time_scale=ctx.get("qu_time_scale", ""),
            feedback_loops=ctx.get("qu_feedback_loops", ""),
            modulating_factors=ctx.get("qu_modulating_factors", ""),
            domain_coverage=ctx.get("domain_counts", ""),
            numbers=ctx.get("qu_numbers", ""),
        ))
    if axis == "empirical_support":
        # Real per-species StudyEvidenceRecords drive the concordance reasoning;
        # grounded statements are passed as supplementary context.
        study_records = ctx.get("study_records") or (
            "(no per-species study records could be grounded; reason over the "
            "grounded evidence below)"
        )
        return _with_refs(refs, prompts.build_empirical_support_prompt(
            up, dn, ker_id, study_records=study_records, evidence=evidence,
            authored_domain=ctx.get("authored_domain", ""),
            domain_counts=ctx.get("domain_counts", ""),
            qu_context=ctx.get("qu_context", ""),
            # The established time-scale, which is what separates a temporal
            # VIOLATION from a design that could not resolve the order of the two
            # events. Without it the two are indistinguishable, and the second was
            # being scored as the first.
            time_scale=ctx.get("qu_time_scale", ""),
            evidence_counts=_evidence_counts_text(c),
        ))
    raise ValueError(f"No prompt builder for rated axis {axis!r}")


def _axis_counts(c: dict) -> dict[str, int]:
    return {"supporting": len(c["supporting_ids"]), "contradicting": len(c["counter_ids"])}


def _evidence_counts_text(c: dict) -> str:
    n = _axis_counts(c)
    return f"{n['supporting']} supporting and {n['contradicting']} contradicting"


#: The strands the plausibility reply must fill, with what an empty one means.
_BP_STRANDS = {
    "link_evidence": "evidence on the relationship between the two events",
    "documentation_standing": "the documented standing of the mechanism",
}


def _unfilled_strands(llm: dict) -> list[str]:
    """Strands the reply left empty or marked absent, listed by the engine itself."""
    empty = {"", "none", "not characterised", "not characterized"}
    return [k for k in _BP_STRANDS
            if (_as_text(llm.get(k)) or "").strip().strip(".").lower() in empty]


def _counts_block(axis: str, ctx: dict, record: EvaluationRecord, c: dict) -> tuple[str, dict]:
    """The factual counts handed to the appraisal, and the same facts as a dict."""
    supporting = c.get("supporting") or []
    counter = c.get("counter") or []
    from backend.store.statement_ids import normalise_topic_key

    # One entry per PAPER, keyed by design code. A design is counted, never scored:
    # it does not move a rating, and an absence is stated ("no human evidence").
    from .paper_design import histogram, summarise
    papers: dict[str, dict | None] = {}
    for stmt in record.statements:
        if stmt.status == StatementStatus.REJECTED:
            continue
        if normalise_topic_key(stmt.consideration_key) != axis:
            continue
        papers.setdefault(stmt.span.pmcid, stmt.paper_design)
    by_design = histogram(list(papers.values()))
    design_summary = summarise(list(papers.values()))

    counts: dict = {
        "distinct_sources": c.get("n_sources", 0),
        "supporting_statements": len(supporting),
        "counter_statements": len(counter),
        "source_designs": by_design,
        "design_summary": design_summary,
    }
    lines = [
        f"- Distinct open-access articles behind the supporting statements: {counts['distinct_sources']}",
        f"- Supporting statements: {counts['supporting_statements']}; counter statements: {counts['counter_statements']}",
        f"- Source designs: {design_summary}",
    ]
    if axis == "empirical_support":
        try:
            from .domain_scope import handbook_empirical_counts
            hb = handbook_empirical_counts(record.study_records)
            counts["study_records"] = hb
            lines += [
                f"- Study records captured: {hb.get('records_total', 0)} "
                f"({hb.get('records_in_domain', 0)} inside the authored applicability domain, "
                f"{hb.get('records_out_of_domain', 0)} outside it, "
                f"{hb.get('records_undetermined', 0)} undetermined)",
                f"- Distinct stressors with a dependent change measured in BOTH key events "
                f"IN THE SAME EXPERIMENTAL ARM, inside the authored domain: "
                f"{hb.get('stressors_dependent_change_both_in_domain', 0)}",
                f"- Records where both key events changed but the two measurements could "
                f"not be placed in the same arm (counted as neither): "
                f"{hb.get('records_arm_undetermined', 0)}",
            ]
        except Exception as exc:   # noqa: BLE001 — counts are best-effort
            log.debug("empirical counts unavailable for the appraisal: %s", exc)
    return "\n".join(lines), counts


def _appraise_axis(
    axis: str, ctx: dict, record: EvaluationRecord, c: dict,
    client: Any | None, progress_cb: Callable[[str], None] | None,
    model: str | None = None,
) -> EvidenceAppraisal | None:
    """
    Characterise one axis's evidence base in its own call.

    Deliberately not folded into the rating call: a characterisation written by
    the call that chose the rating is a justification of that rating, not an
    independent reading of the evidence. It returns no grade — the Handbook
    defines no second scale, and one here would be read as a competing verdict.
    Returns None when there is no client or the call fails; an absent appraisal is
    reported as absent, never substituted with the count.
    """
    if client is None:
        return None
    counts_text, counts = _counts_block(axis, ctx, record, c)

    from .statement_selection import render_statement_line

    def _fmt(items: list[dict]) -> str:
        cite = ctx.get("cite_map", {})
        return "\n".join(
            render_statement_line(
                cite=cite.get(s.get("pmcid"), s.get("pmcid", "?")),
                pmcid=s.get("pmcid", "?"), claim=s.get("claim", ""),
                quote=s.get("quote") or "", mark="-",
                design=s.get("study_type") or "design not classified")
            for s in items
        ) or "none"

    prompt = prompts.build_evidence_appraisal_prompt(
        axis,
        record.upstream_ke.title,
        record.downstream_ke.title,
        counts_text,
        _fmt(c.get("supporting") or []),
        _fmt(c.get("counter") or []),
    )
    used_model = model or _default_model_for_calls("verdict")
    try:
        from backend import llm_types as _types
        resp = gated_generate(
            client,
            model=used_model,
            contents=prompt,
            config=_types.GenerateContentConfig(
                max_output_tokens=4096,
                response_mime_type="application/json",
                system_instruction=_VERDICT_SYSTEM_INSTRUCTION,
            ),
        )
        # The appraisal returns prose in three string fields, so it meets the same
        # control-character trap as every other prose-bearing reply here.
        _res = _salvage.parse_json_payload(
            resp.text, finish_reason=_salvage.finish_reason_of(resp))
        if _res.kind != "clean":
            log.warning("Evidence appraisal for %s needed salvage (%s): %s",
                        axis, _res.kind, _res.note)
        data = _res.payload if isinstance(_res.payload, dict) else {}
    except Exception as exc:   # noqa: BLE001 — advisory, must never fail a run
        log.warning("evidence appraisal for %s failed (non-fatal): %s", axis, exc)
        if progress_cb:
            progress_cb(f"  ⚠ evidence appraisal unavailable for {axis} ({exc}).")
        return None
    character = str(data.get("evidence_character", "")).strip().lower()
    if character not in ("direct", "indirect", "mixed", "none"):
        character = ""
    # ``_as_text`` returns None for an absent key, but these three fields are typed
    # ``str`` on EvidenceAppraisal, so passing None raises ValidationError — and this
    # construction sits OUTSIDE the try/except above, so the error escapes and fails the
    # whole assessment instead of being reported as an absent appraisal. Coerce to the
    # field default: an appraisal that omits a prose field is still an appraisal, and
    # the empty string is how "not stated" is represented everywhere else in this model.
    return EvidenceAppraisal(
        evidence_character=character,
        reasoning=_as_text(data.get("reasoning")) or "",
        what_would_strengthen_it=_as_text(data.get("what_would_strengthen_it")) or "",
        counts_caveat=_as_text(data.get("counts_caveat")) or "",
        counts=counts,
        model=used_model,
    )


def _enforce_citations(payload: dict, prompt: str, allowed: set,
                       axis: str, client: Any, model: str | None,
                       progress_cb: Callable[[str], None] | None) -> dict:
    """One retry when a narrative cites a paper with no grounding statement.

    The assessment's source base is the set of full texts this run retrieved and
    grounded. A narrative citing outside it asserts something Ponder cannot
    check \u2014 most often a reference lifted out of a quoted passage, which belongs
    to that passage's authors and was never read here.

    One retry, not a loop: the correction names the offending tokens, and a model
    that reproduces them after being told is giving information, not noise. The
    prose is never rewritten by the engine. A violation that survives the retry
    is recorded on the payload, surfaces as an unbound citation in the interface,
    and stays visible in the record.
    """
    from . import citation_guard as _guard

    narrative = str(payload.get("narrative") or "")
    if not narrative or not allowed:
        return payload
    bad = _guard.find_ungrounded(narrative, allowed)
    if not bad:
        return payload

    if progress_cb:
        progress_cb(
            f"  \u26a0 {axis}: {len(bad)} citation(s) name no grounded paper "
            f"({', '.join(v.token for v in bad[:4])}"
            + (", \u2026" if len(bad) > 4 else "") + "). Asking for a correction."
        )
    try:
        from backend import llm_types as _types
        resp = gated_generate(
            client,
            model=model or _default_model_for_calls("verdict"),
            contents=prompt + "\n\n" + _guard.retry_instruction(bad),
            config=_types.GenerateContentConfig(
                max_output_tokens=8192,
                response_mime_type="application/json",
                system_instruction=_VERDICT_SYSTEM_INSTRUCTION,
            ),
        )
        res = _salvage.parse_json_payload(
            resp.text, finish_reason=_salvage.finish_reason_of(resp))
        second = res.payload if isinstance(res.payload, dict) else {}
    except Exception as exc:   # noqa: BLE001 \u2014 a failed correction keeps the first answer
        log.warning("citation correction for %s failed: %s", axis, exc)
        second = {}

    if second.get("narrative"):
        still = _guard.find_ungrounded(str(second["narrative"]), allowed)
        if len(still) < len(bad):
            second.setdefault("__citation_violations__",
                              [v.token for v in still])
            if progress_cb and not still:
                progress_cb(f"  \u2713 {axis}: corrected; every citation is grounded.")
            elif progress_cb:
                progress_cb(
                    f"  \u26a0 {axis}: {len(still)} ungrounded citation(s) remain after "
                    f"the correction and are recorded as such."
                )
            return second

    # The retry did not improve it. Keep the original and record the violation:
    # a narrative quietly replaced by a worse one would be the wrong trade.
    payload["__citation_violations__"] = [v.token for v in bad]
    if progress_cb:
        progress_cb(
            f"  \u26a0 {axis}: the correction did not remove them; "
            f"{len(bad)} citation(s) are recorded as ungrounded."
        )
    return payload


def _llm_topic_verdict(
    axis: str, ctx: dict, client: Any | None,
    progress_cb: Callable[[str], None] | None, model: str | None = None,
) -> dict:
    """One reasoning pass for a single rated topic.

    Returns the parsed payload, ``{}`` when the call ran but produced nothing
    usable, or ``{"__call_failed__": "<ExcClass>: message"}`` when the call itself
    did not complete. The caller must be able to tell those apart: an axis that
    abstained because the model would not commit is a finding, and an axis that is
    Not Specified because its call died is not.
    """
    if client is None:
        return {}
    prompt, refs = _build_topic_prompt(axis, ctx)
    # The closed set of citable papers, parsed from the prompt the model will
    # actually see rather than from the record — so "citable" means "shown to
    # this call", which is the only definition the model could comply with.
    from . import citation_guard as _guard
    allowed = _guard.allowed_citations(prompt)
    try:
        from backend import llm_types as _types
        resp = gated_generate(
            client,
            model=model or _default_model_for_calls("verdict"),
            contents=prompt,
            config=_types.GenerateContentConfig(
                max_output_tokens=8192,
                response_mime_type="application/json",
                system_instruction=_VERDICT_SYSTEM_INSTRUCTION,
            ),
        )
        res = _salvage.parse_json_payload(
            resp.text, finish_reason=_salvage.finish_reason_of(resp))
        if res.kind != "clean":
            log.warning("Verdict reply for %s needed salvage (%s): %s",
                        axis, res.kind, res.note)
        payload = res.payload if isinstance(res.payload, dict) else {}
        payload = _enforce_citations(
            payload, prompt, allowed, axis, client, model, progress_cb)
        # Resolved here, where the handle map lives, so nothing downstream ever
        # sees a handle and no second copy of the map has to be kept in step.
        claims = resolve_claim_refs(
            payload, refs, str(payload.get("narrative") or ""))
        if claims:
            payload["narrative_claims"] = claims
        else:
            payload.pop("narrative_claims", None)
        return payload
    except Exception as exc:  # noqa: BLE001 — verdict must degrade gracefully
        log.warning("LLM verdict for %s failed: %s", axis, exc)
        if progress_cb:
            # NOT "using ordinal anchor": ordinal_cross_check is advisory and never
            # sets a rating (see this module's docstring), so the old message told
            # the operator a fallback had taken over when in fact the axis was
            # simply left unassessed.
            progress_cb(
                f"  \u26a0 verdict reasoning failed for {axis} ({exc}). The axis is "
                f"recorded as unassessed \u2014 no rating was inferred from the "
                f"statement count."
            )
        return {"__call_failed__": f"{exc.__class__.__name__}: {exc}"}


def _axis_status_block(*axes: tuple[str, ConsiderationResult]) -> str:
    """Which axes were RATED and which abstained, with the reason.

    Without this the narrative call cannot tell "the evidence is weak" from "there
    was no evidence to read", and writes confident prose over a missing input. On
    KER302 replicate 5 an abstaining axis was characterised as if it had been
    rated; the empty_reason is on the record and was simply never passed in.
    """
    lines = []
    for label, axis in axes:
        if axis is None:
            continue
        if axis.rating == ConfidenceLevel.NOT_SPECIFIED:
            reason = (getattr(axis, "empty_reason", "") or "").strip()
            lines.append(
                f"- {label}: NOT ASSESSED"
                + (f" \u2014 {reason}" if reason else
                   " \u2014 no reason was recorded, so treat the status as unknown.")
            )
        else:
            lines.append(f"- {label}: rated {axis.rating.value}")
    return "\n".join(lines)


#: How many times EVERY rated axis is rated. 1 disables voting; 3 is the
#: configured default and the k the combination rules are written for.
#: Cost: three rating calls per axis instead of one, so 9 rating calls per KER
#: against the previous 5. Against a default-caps run of about 117 calls that is
#: roughly a 3 per cent increase, and it is the only mechanism in the code that
#: measures rating variance with the evidence set fixed.
_RATING_VOTE_K = 3

#: Retained so a caller or test written against the biological-plausibility-only
#: vote keeps resolving. The vote is no longer specific to that axis.
_BP_VOTE_K = _RATING_VOTE_K


def _vote_topic_verdict(axis: str, ctx: dict, client, progress_cb, model, record):
    """Rate one axis k times over the same evidence and combine by ordinal median.

    Each member is a separate call with identical input, so the spread measures the
    instrument rather than a difference in what was read. A member that FAILS is
    retried once and then dropped from the vote entirely — counting it would make
    the agreement fraction a function of the error rate.
    """
    from .rating_vote import UNPARSEABLE, combine
    import time as _time

    _valid = {cl.value for cl in ConfidenceLevel}

    levels: list[str | None] = []
    failures = 0
    payloads: list[dict] = []
    _calls = 0
    _t0 = _time.monotonic()
    for i in range(_RATING_VOTE_K):
        if progress_cb:
            progress_cb(f"  Rating {axis.replace('_', ' ')} ({i + 1} of {_RATING_VOTE_K})\u2026")
        out = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
        _calls += 1
        if out.get("__call_failed__"):
            # One retry, then it is not a member. A failed call voted for nothing.
            out = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
            _calls += 1
            if out.get("__call_failed__"):
                failures += 1
                _ledger.record_failure(
                    record, stage="rating_vote", target=axis, kind="error",
                    message=str(out.get("__call_failed__")))
                continue
        raw = out.get("rating")
        if not (isinstance(raw, str) and raw.strip() in _valid):
            # NL-61. A reply with no readable rating is retried once, as a failed
            # call is, and if it is still unreadable it is recorded as an
            # instrument failure under its own sentinel. It used to be filed as
            # None, which is a model abstention, so an unreadable reply was
            # counted as a judgement about the evidence and no ledger entry
            # said it had happened.
            record.prisma_counts["rating_parse_retries"] = int(
                record.prisma_counts.get("rating_parse_retries", 0)) + 1
            out = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
            _calls += 1
            if out.get("__call_failed__"):
                failures += 1
                _ledger.record_failure(
                    record, stage="rating_vote", target=axis, kind="error",
                    message=str(out.get("__call_failed__")))
                continue
            raw = out.get("rating")
        payloads.append(out)
        if isinstance(raw, str) and raw.strip() in _valid:
            levels.append(raw.strip())
        else:
            levels.append(UNPARSEABLE)
            _ledger.record_failure(
                record, stage="rating", target=axis, kind="unparseable_rating",
                message=("a vote member's reply carried no parseable rating after "
                         "one retry; recorded as an instrument failure and "
                         "excluded from the vote, not counted as an abstention"))
            record.prisma_counts["rating_parse_failures"] = int(
                record.prisma_counts.get("rating_parse_failures", 0)) + 1

    outcome = combine(levels, failures=failures, k=_RATING_VOTE_K)
    # NL-60: what the vote COST, recorded per axis. Extending the vote from one
    # axis to three is a spend the owner authorises, and a spend nobody records
    # is a spend nobody can revisit.
    record.prisma_counts[f"rating_vote_calls_{axis}"] = int(_calls)
    record.prisma_counts[f"rating_vote_ms_{axis}"] = int(
        round((_time.monotonic() - _t0) * 1000))
    record.prisma_counts["rating_vote_calls_total"] = int(
        record.prisma_counts.get("rating_vote_calls_total", 0)) + _calls
    if progress_cb:
        progress_cb(f"  {outcome.summary()}")

    # The narrative published is the one from a member that voted for the level the
    # median landed on, so prose and rating argue for the same thing. Falling back
    # to the first payload would publish a High narrative under a Moderate rating.
    chosen = next(
        (p for p, lv in zip(payloads, levels) if lv == outcome.rating),
        payloads[0] if payloads else {"__call_failed__": "all vote members failed"},
    )
    chosen = dict(chosen)
    if outcome.rating is not None:
        chosen["rating"] = outcome.rating
    elif payloads:
        # No level was published, so nothing of a member's own verdict may leak
        # through on the chosen payload — and the rating key is not the only
        # place a verdict lives. `next()` above found no member matching a null
        # rating, so `chosen` is payloads[0], which can be the member that said
        # High; rewriting only `rating` left its PROSE in place, and the axis
        # then published an instrument failure above a narrative that read
        # "Strong mechanistic support throughout; rated High." The reader was
        # shown a verdict the vote had rejected, and _resolve_rated_topic's own
        # abstention sentence was suppressed because this narrative was truthy.
        if outcome.abstention_kind == "model_abstained":
            # An explicit Not Specified is a FINDING, and a member who answered
            # it has written the prose that explains why. Prefer that member's
            # reply over one that argued for a level the vote threw out.
            chosen = next(
                (dict(p) for p, lv in zip(payloads, levels)
                 if lv == ConfidenceLevel.NOT_SPECIFIED.value),
                chosen)
            chosen["rating"] = ConfidenceLevel.NOT_SPECIFIED.value
        else:
            # Unreadable replies are an instrument failure: there is no member
            # whose prose describes it, so the rating AND the prose go, and the
            # caller records `unparseable` and writes its own sentence.
            chosen.pop("rating", None)
            chosen.pop("narrative", None)
            chosen.pop("narrative_claims", None)
    return chosen, outcome


def _llm_overall_narrative(
    bp: ConsiderationResult, emp: ConsiderationResult, qu: ConsiderationResult,
    record: EvaluationRecord, client: Any | None, model: str | None = None,
) -> dict:
    if client is None:
        return {}
    prompt = prompts.build_overall_woe_prompt(
        record.upstream_ke.title, record.downstream_ke.title,
        bp.rating.value, bp.narrative,
        emp.rating.value, emp.narrative,
        qu.rating.value, qu.narrative,
        axis_status=_axis_status_block(
            ("Biological plausibility", bp), ("Empirical support", emp),
            ("Quantitative understanding", qu)),
    )
    try:
        from backend import llm_types as _types
        resp = gated_generate(
            client,
            model=model or _default_model_for_calls("verdict"),
            contents=prompt,
            config=_types.GenerateContentConfig(
                max_output_tokens=4096,
                response_mime_type="application/json",
                system_instruction=_VERDICT_SYSTEM_INSTRUCTION,
            ),
        )
        res = _salvage.parse_json_payload(
            resp.text, finish_reason=_salvage.finish_reason_of(resp))
        if res.kind != "clean":
            log.warning("Overall WoE narrative needed salvage (%s): %s", res.kind, res.note)
        return res.payload if isinstance(res.payload, dict) else {}
    except Exception as exc:  # noqa: BLE001
        log.warning("LLM overall narrative failed (non-fatal): %s", exc)
        return {}


# ── overrides + rationale ───────────────────────────────────────────────────────

def _sync_topic(tr: TopicResult, cr: ConsiderationResult) -> TopicResult:
    """Mirror an override-applied ConsiderationResult onto its TopicResult."""
    return tr.model_copy(update={
        "rating": cr.rating,
        "uncertainties": cr.uncertainties,
    })


def _resolve_overall_uncertainty_text(*crs: ConsiderationResult) -> str:
    return _overall_uncertainties(*crs)


def _overall_uncertainties(*crs: ConsiderationResult) -> str:
    parts = [c.uncertainties for c in crs if c and c.uncertainties]
    if not parts:
        return ""
    return "Uncertainties across the rated axes: " + " | ".join(parts)


def _build_rollup_parts(
    bp: ConsiderationResult,
    emp: ConsiderationResult,
    qu: ConsiderationResult,
    overall: ConfidenceLevel,
    overall_note: str,
    cross_check: dict[str, ConfidenceLevel],
    override_notes: list[str],
) -> RollupParts:
    """
    The same content as :func:`_build_rollup_rationale`, as fields rather than
    one blob, so the interface and the report can lay it out. The flat text stays
    the canonical form for plain-text exports; this is the typed mirror of it.
    """
    disagreements = [
        f"{label}: model call {cr.rating.value}, source-count anchor {cross_check[axis].value}"
        for axis, label, cr in (
            ("biological_plausibility", "Biological plausibility", bp),
            ("empirical_support", "Empirical support", emp),
            ("quantitative_understanding", "Quantitative understanding", qu),
        )
        if cross_check.get(axis) is not None and cross_check[axis] != cr.rating
    ]
    return RollupParts(
        method_note=(
            "A Ponder convenience, not a Handbook element. The indicator integrates "
            "biological plausibility and empirical support through a fixed matrix in "
            "which biological plausibility is the anchoring consideration and a lack of "
            "empirical support or a genuine unexplained inconsistency diminishes it. No "
            "weighting formula and no arithmetic are applied, and the three axes are "
            "also reported separately and unmodified. Quantitative understanding "
            "qualifies the reading in words and is not an input to the indicator."
        ),
        axes=[
            RollupAxis(label="Biological plausibility", rating=bp.rating.value),
            RollupAxis(label="Empirical support", rating=emp.rating.value),
            RollupAxis(
                label="Quantitative understanding", rating=qu.rating.value,
                qualifier="narrative qualifier, not an input",
            ),
        ],
        indicator=RollupAxis(label="KER confidence summary indicator", rating=overall.value),
        integration_note=overall_note,
        cross_check=disagreements,
        override_notes=list(override_notes),
    )


def _build_rollup_rationale(
    bp: ConsiderationResult,
    emp: ConsiderationResult,
    qu: ConsiderationResult,
    overall: ConfidenceLevel,
    overall_note: str,
    cross_check: dict[str, ConfidenceLevel],
    override_notes: list[str],
) -> str:
    lines = [
        "KER confidence summary indicator — a Ponder convenience, NOT a Handbook "
        "element. It integrates biological plausibility and empirical support via a "
        "transparent BP×empirical matrix (biological plausibility is the most "
        "influential consideration — Handbook §4C-i; a lack of empirical support or a "
        "genuine inconsistency diminishes it — §4C-ii, Becker KER7). The Handbook "
        "reports the three axes separately (§3) and integrates only at the AOP level "
        "(§4). Quantitative understanding is an Annex-2 narrative qualifier, not an "
        "input to the indicator.",
        f"  Biological plausibility:    {bp.rating.value}",
        f"  Empirical support:          {emp.rating.value}",
        f"  Quantitative understanding: {qu.rating.value}  (narrative qualifier only)",
        f"  KER confidence summary indicator: {overall.value}",
        f"  {overall_note}",
    ]
    n_stressors = cross_check.get("__n_stressors__")
    if n_stressors is not None:
        lines.append(
            f"  Counted for context (not a rating): {n_stressors} in-domain "
            f"stressor(s) showed a dependent change in BOTH key events. The "
            f"empirical descriptors turn on this quantity, but the Handbook "
            f"gives no count thresholds, so no grade is derived from it."
        )
    if override_notes:
        lines.append("  HUMAN OVERRIDES APPLIED:")
        lines.extend(f"    {n}" for n in override_notes)
    return "\n".join(lines)


def _apply_override(
    record: EvaluationRecord,
    axis_key: str,
    cr: ConsiderationResult,
    notes: list[str],
) -> ConsiderationResult:
    ov = _active_override(record, axis_key)
    if ov is None:
        return cr
    notes.append(
        f"{axis_key}: {cr.rating.value} → {ov.rating.value} "
        f"by a reviewer ({ov.timestamp:%Y-%m-%d}): {ov.rationale}"
    )
    return cr.model_copy(update={
        "rating": ov.rating,
        # The model's own rating is kept beside the override rather than lost to
        # it. This replaced a silent overwrite: the stored object used to hold
        # only the human's level, so the claim that an override is "preserved
        # alongside and never overwritten" was false about the very rating the
        # owner is deciding on. If an override is somehow applied twice the
        # first, genuine model rating is the one that stays.
        "model_rating": cr.model_rating if cr.model_rating is not None else cr.rating,
        "uncertainties": (
            cr.uncertainties
            + f"\n[Human override: rated {ov.rating.value} by a reviewer — {ov.rationale}]"
        ),
    })


def _apply_overall_override(
    record: EvaluationRecord,
    rating: ConfidenceLevel,
    note: str,
    notes: list[str],
) -> tuple[ConfidenceLevel, str]:
    ov = _active_override(record, "overall")
    if ov is None:
        return rating, note
    notes.append(
        f"overall: {rating.value} → {ov.rating.value} by a reviewer "
        f"({ov.timestamp:%Y-%m-%d}): {ov.rationale}"
    )
    return ov.rating, note + f" [Human override: {ov.rating.value} by a reviewer.]"


def _active_override(record: EvaluationRecord, axis_key: str):
    """Find an active (non-released) override for an axis, matching both the new
    axis keys and legacy ``tbh_*`` keys."""
    for ov in record.rating_overrides:
        if ov.released:
            continue
        k = ov.consideration_key
        if k == axis_key or normalize_key(k) == axis_key:
            return ov
    return None


def _as_text(value: Any) -> str | None:
    """Coerce an LLM field that should be prose into a string. A model sometimes
    returns a JSON array or object for a free-text field; join those into one
    string rather than letting a list reach a ``str``-typed pydantic field.
    """
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        parts = [_as_text(v) for v in value]
        return "; ".join(p for p in parts if p) or None
    if isinstance(value, dict):
        parts = [_as_text(v) for v in value.values()]
        return "; ".join(p for p in parts if p) or None
    return str(value)


def _parse_rating(value: Any) -> ConfidenceLevel:
    """Parse the LLM's reasoned H/M/L rating. Missing / unparseable → Not Specified
    (abstain). NEVER backfilled from a source count, so the 'never count' guarantee
    holds for the rating (F8); the count-based ordinal_cross_check is advisory only."""
    if isinstance(value, str):
        try:
            return ConfidenceLevel(value.strip())
        except ValueError:
            pass
    return ConfidenceLevel.NOT_SPECIFIED


def _parse_confidence(value: Any, n_sources: int | None = None) -> EvidenceConfidence:
    """Evidence-confidence is the ORTHOGONAL data-sufficiency axis (Collier 2003),
    distinct from the reasoned WoE rating. Counting independent sources is the
    accepted operationalisation of data quantity here, so this axis IS explicitly
    count-based (1→Low, 2→Moderate, ≥3→High, 0→Insufficient) — that does not breach
    the 'never count' rule, which governs the rating (F8)."""
    if isinstance(value, str):
        try:
            return EvidenceConfidence(value.strip())
        except ValueError:
            pass
    if n_sources is not None:
        if n_sources <= 0:
            return EvidenceConfidence.INSUFFICIENT
        if n_sources == 1:
            return EvidenceConfidence.LOW
        if n_sources == 2:
            return EvidenceConfidence.MODERATE
        return EvidenceConfidence.HIGH
    return EvidenceConfidence.MODERATE


_VERDICT_SYSTEM_INSTRUCTION = (
    "You are a scientific causality assessor for Adverse Outcome Pathways, applying "
    "the OECD AOP Developers' Handbook guidance for ONE Key Event Relationship. You "
    "assign ORDINAL ratings only (High / Moderate / Low / Not Specified) by reasoning "
    "over the grounded evidence provided — never a number, never a formula. Use the "
    "Handbook descriptors exactly as quoted; do not paraphrase them. Counter-evidence "
    "lowers a rating qualitatively only when the inconsistency is a genuine, unexplained "
    "contradiction; it barely moves the rating when explicable by species, assay, dose, "
    "or laboratory differences (Handbook §3G-iii). Acknowledge all uncertainty explicitly "
    "(Phillips & Goodman 2004). Stay strictly within the upstream→downstream KER scope. "
    "Output JSON only."
)
