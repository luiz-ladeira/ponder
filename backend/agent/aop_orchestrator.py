"""
AOP orchestration: assemble a pathway, assess its relationships, derive §4.

Mirrors ``run_ker_assessment`` one layer up, and the mirroring is deliberate:

1. :func:`create_aop_evaluation` reads the AOP's structure and writes the record
   with every relationship pending;
2. :func:`run_ker_in_aop` assesses ONE relationship by calling the **existing,
   unmodified** KER engine, and stores the ordinary ``evaluations`` row it
   returns;
3. :func:`derive_aop_assessment` fills the §4 topics and the essentiality block
   from the child records. It is re-runnable at any time (the "Recompute AOP"
   control) and retrieves nothing: essentiality evidence is extracted only when
   the user triggers it (``KerEvidenceExtractor``).

The KER engine is called, never edited. A relationship assessed inside an AOP is
an ordinary standalone assessment and stays openable on its own KER page.
"""

from __future__ import annotations

import logging
import os
import uuid
from collections.abc import Callable

from backend.agent.aop_synthesis import AopSynthesisAgent, render_topology
from backend.agent.cancellation import JobCancelled, raise_if_cancelled
from backend.assessment.aop_topics import AOP_TOPIC_REGISTRY
from backend.assessment.bio_levels import LEVEL_LADDER, evidence_advice, level_span
from backend.assessment.essentiality import (
    ESSENTIALITY_RUBRIC_ATTRIBUTION,
    ESSENTIALITY_RUBRIC_PROVENANCE,
    StoredEssentialityCollector,
    assess_essentiality,
)
from backend.sources.aopwiki import AdjacencyMissing, fetch_aop, fetch_ke, is_stub
from backend.models.aop import (
    Adjacency,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    AopStructure,
    AuthoredOrigin,
    KeMatchCandidate,
    KeMatchOffer,
    KeyEventRole,
    LevelOrigin,
    LinkStatus,
)
from backend.models.evaluation import EvaluationRecord, TopicResult
from backend.models.xsd_types import KeyEventStructure
from backend.store.aop_db import AopStore
from backend.store.entity_ids import (
    LEGACY_AOP_PREFIX,
    equivalent_ids,
    is_authored_id,
    mint_aop_id,
    mint_canonical_id,
    new_ke_id,
    new_ker_id,
    resolve_entity_id,
)
from backend.sources.identifiers import is_ponder_minted

log = logging.getLogger(__name__)


# ── roadmap A-11: how a non-adjacent relationship is handled ──────────────────

#: Non-adjacency is a topology fact: one or more key events sit between the two
#: endpoints of the relationship in this AOP. It says where the relationship sits
#: in the pathway and nothing about how strong its evidence is, so the same KER
#: is rated identically whether it is adjacent in one AOP and non-adjacent in
#: another (Handbook p.25 ll.954-987, p.40 ll.1601-1609). The relationship is
#: assessed exactly as any other and MARKED, with the note carried into every
#: surface that renders it. The "skip" policy exists only so an operator can
#: leave the non-adjacent links of a pathway unassessed.
NON_ADJACENT_POLICIES: tuple[str, ...] = ("assess_with_caveat", "skip")
DEFAULT_NON_ADJACENT_POLICY = "assess_with_caveat"

NON_ADJACENT_CAVEAT = (
    "This relationship is non-adjacent in this AOP: one or more key events lie "
    "between its two endpoints. Non-adjacency is a fact about where the "
    "relationship sits in this pathway, not a statement about the strength of "
    "its evidence. It is assessed and rated under the same rubric as any other "
    "relationship, and its ratings are read the same way."
)


def non_adjacent_policy() -> str:
    """The configured policy, with the safe default."""
    value = (os.getenv("PONDER_NON_ADJACENT_POLICY") or "").strip()
    if value in NON_ADJACENT_POLICIES:
        return value
    if value:
        log.warning("PONDER_NON_ADJACENT_POLICY=%r is not one of %s — using %r.",
                    value, NON_ADJACENT_POLICIES, DEFAULT_NON_ADJACENT_POLICY)
    return DEFAULT_NON_ADJACENT_POLICY


# ── 1. assemble ───────────────────────────────────────────────────────────────

#: ``(ke_title) -> (level, basis)``. Injected, so a level is
#: inferred by a model in the application and by a stub in the tests, and so the
#: assembly never depends on a model call succeeding.
LevelInferrer = Callable[[str], tuple[str | None, str]]


def create_aop_evaluation(
    aop_id: str,
    *,
    store,
    snapshot=None,
    progress_cb: Callable[[str], None] | None = None,
    infer_level: LevelInferrer | None = None,
) -> AopEvaluationRecord:
    """Read the AOP's structure and persist it with every relationship pending."""
    def _log(msg: str) -> None:
        log.info(msg)
        if progress_cb:
            progress_cb(msg)

    _log(f"Reading AOP {aop_id} structure from AOP-Wiki…")
    structure = fetch_aop(str(aop_id), snapshot)
    record = build_record_from_structure(
        structure, snapshot=snapshot, progress_cb=progress_cb, infer_level=infer_level)
    aop_store = AopStore(store)
    record.version = aop_store.next_version(record.aop_id)
    aop_store.save(record)
    _log(f"AOP {record.aop_id} assembled: {len(record.key_events)} key events, "
         f"{len(record.ker_links)} relationships, all pending.")
    return record


def build_record_from_structure(
    structure: AopStructure,
    *,
    snapshot=None,
    progress_cb: Callable[[str], None] | None = None,
    infer_level: LevelInferrer | None = None,
) -> AopEvaluationRecord:
    """The in-memory record for one AOP structure. No store, no network beyond
    the key-event lookups the structure names."""
    def _log(msg: str) -> None:
        log.info(msg)
        if progress_cb:
            progress_cb(msg)

    key_events: list[AopKeyEvent] = []
    for i, (ke_id, role) in enumerate(structure.key_event_ids):
        ke_struct = fetch_ke(str(ke_id), snapshot)
        ke = AopKeyEvent(structure=ke_struct, role=role, order_index=i)
        if ke_struct.biological_organization_level is None and infer_level is not None:
            try:
                level, basis = infer_level(ke_struct.title)
            except Exception as exc:   # noqa: BLE001 — an un-levelled KE is not fatal
                log.warning("level inference failed for KE %s: %s", ke_id, exc)
                level, basis = None, ""
            if level:
                ke.set_level(level, origin=LevelOrigin.INFERRED, basis=basis)
                _log(f"  key event {ke_id}: AOP-Wiki states no biological level; "
                     f"inferred {level} — recorded as inferred, not as a lookup.")
        key_events.append(ke)

    by_id = {ke.id: ke for ke in key_events}
    links: list[AopKerLink] = []
    for i, (ker_id, adjacency) in enumerate(structure.relationships):
        link = AopKerLink(ker_id=str(ker_id), order_index=i, adjacency=adjacency)
        if adjacency is Adjacency.NON_ADJACENT:
            link.caveat = NON_ADJACENT_CAVEAT
        links.append(link)

    record = AopEvaluationRecord(
        id=str(uuid.uuid4()),
        aop_id=structure.aop_id,
        aop_guid=structure.guid,
        # The structure's provenance travels onto the record it becomes, so a
        # stored AOP answers where it came from without re-reading the snapshot
        # (NA-20). One line; everything else about the record is unchanged.
        source_ref=structure.source_ref,
        snapshot_version=structure.snapshot_version,
        title=structure.title,
        short_name=structure.short_name,
        status=dict(structure.status),
        oecd_project=structure.oecd_project,
        key_events=key_events,
        ker_links=links,
        stressors=list(structure.stressors),
    )
    _resolve_link_endpoints(record, snapshot=snapshot, by_id=by_id)
    record.aop_topic_results.update(structural_topics(record, structure))
    return record


def _resolve_link_endpoints(record: AopEvaluationRecord, *, snapshot=None,
                            by_id: dict | None = None) -> None:
    """Fill each link's endpoints, title and level span from the KER structures."""
    from backend.sources.aopwiki import fetch_ker, is_stub

    by_id = by_id or {ke.id: ke for ke in record.key_events}
    for link in record.ker_links:
        try:
            ker = fetch_ker(link.ker_id, snapshot)
        except Exception as exc:   # noqa: BLE001
            log.warning("KER %s structure unavailable: %s", link.ker_id, exc)
            continue
        if is_stub(ker):
            continue
        link.ker_guid = ker.id if _looks_like_guid(ker.id) else ""
        up_num = _ke_number(ker.upstream_ke_id, snapshot)
        dn_num = _ke_number(ker.downstream_ke_id, snapshot)
        link.upstream_ke_id, link.downstream_ke_id = up_num, dn_num
        up, dn = by_id.get(up_num), by_id.get(dn_num)
        if up and dn:
            link.title = f"{up.title} leads to {dn.title}"
            link.level_span = level_span(up.level, dn.level)
            link.crosses_levels = link.level_span > 0


def _looks_like_guid(value: str) -> bool:
    parts = str(value or "").split("-")
    return len(parts) == 5 and all(
        all(c in "0123456789abcdefABCDEF" for c in p) for p in parts)


def _ke_number(ke_id: str, snapshot) -> str:
    if snapshot is not None:
        return snapshot._ke_num_map.get(ke_id, ke_id)
    return ke_id


_DEV_STATUS_KEYS = frozenset({"oecd_status", "saaop_status", "wiki_development_status"})


def structural_topics(record: AopEvaluationRecord,
                      structure: AopStructure | None = None) -> dict[str, TopicResult]:
    """The two STRUCTURAL topics. Deterministic: no model call, nothing inferred."""
    overview = AOP_TOPIC_REGISTRY["aop_overview"]
    stress = AOP_TOPIC_REGISTRY["aop_stressors"]
    # Only the development-status keys. ``status`` also carries the licence and
    # the point-of-contact (kept for the licence notice, see export/licence.py);
    # neither is a development status and a person's contact is not narrative.
    status_bits = ", ".join(f"{k.replace('_', ' ')}: {v}"
                            for k, v in record.status.items()
                            if v and k in _DEV_STATUS_KEYS) or "not stated"
    return {
        "aop_overview": TopicResult(
            topic_key="aop_overview", kind=overview.kind.value,
            narrative=(f"AOP {record.aop_id}: {record.title}. "
                       f"The AOP-Wiki version of this AOP has the status {status_bits}; "
                       f"this Ponder assessment is a research draft and has no OECD status. "
                       f"{len(record.key_events)} key events and "
                       f"{len(record.ker_links)} relationships, of which "
                       f"{len(record.non_adjacent_links())} non-adjacent.\n\n"
                       + render_topology(record)),
            methods=("Read from the AOP-Wiki record. AOP-Wiki's own confidence "
                     "ratings are not read: only the structure, the adjacency of "
                     "each relationship and the declared biological levels."),
            extra={"provenance": "read from the AOP-Wiki record; no model call",
                   "non_adjacent_ker_ids": [link.ker_id
                                            for link in record.non_adjacent_links()]},
        ),
        "aop_stressors": TopicResult(
            topic_key="aop_stressors", kind=stress.kind.value,
            narrative=("; ".join(f"{s.name}" for s in record.stressors if s.name)
                       or "No stressor is recorded in Ponder for this AOP."),
            table_rows=[{"name": s.name} for s in record.stressors],
            no_evidence=not record.stressors,
            extra={"provenance": "read from the AOP-Wiki record; no model call"},
        ),
    }


# ── 2. assess one relationship, with the unmodified KER engine ────────────────

#: The KER engine's entry point, injected so tests can script it. The default is
#: ``backend.agent.orchestrator.run_ker_assessment`` — called, never edited.
KerRunner = Callable[..., EvaluationRecord]


def begin_ker_in_aop(
    aop_eval_id: str,
    ker_id: str,
    *,
    store,
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
):
    """Prepare one AOP-Wiki relationship for assessment: ``(aop_store, record, link)``.

    Applies the non-adjacent policy, honours a stop that arrived while the job was
    queued, and marks the link running. A link the policy skipped is returned
    still ``pending``; the caller runs the engine only when the link is
    ``running``. Shared by :func:`run_ker_in_aop` and the API route, so both
    start a relationship the same way whichever engine then assesses it.
    """
    def _log(msg: str) -> None:
        log.info(msg)
        if progress_cb:
            progress_cb(msg)

    aop_store = AopStore(store)
    record = aop_store.get(aop_eval_id)
    if record is None:
        raise LookupError(f"No AOP evaluation {aop_eval_id}")
    link = record.link(ker_id)
    if link is None:
        raise LookupError(f"AOP {record.aop_id} does not contain relationship {ker_id}")

    if (link.adjacency is Adjacency.NON_ADJACENT
            and non_adjacent_policy() == "skip"):
        link.status = LinkStatus.PENDING
        link.caveat = NON_ADJACENT_CAVEAT + (
            " The configured policy is 'skip', so it was not assessed.")
        record.progress_log.append(
            f"KER {ker_id} skipped: non-adjacent, and the configured policy is 'skip'.")
        aop_store.save(record)
        return aop_store, record, link

    # Before anything is marked running or spent: a stop requested while the job
    # was still queued must not start the engine at all.
    if cancel_check is not None and cancel_check():
        _record_cancellation(aop_store, record, link, _log)
        raise JobCancelled()

    link.status = LinkStatus.RUNNING
    aop_store.save(record)
    if link.adjacency is Adjacency.NON_ADJACENT:
        _log(f"KER {ker_id} is NON-ADJACENT in this AOP. {NON_ADJACENT_CAVEAT}")
    advice = _link_advice(record, link)
    if advice.get("crosses_levels"):
        _log(f"KER {ker_id}: {advice['note']}")
    return aop_store, record, link


def _record_cancellation(aop_store, record, link, _log) -> None:
    """Leave the link truthful, and distinguishable from a failure.

    Nothing partial is stored: the engine raises before it persists, so the
    link carries no evaluation id and does not count as assessed.
    """
    link.status = LinkStatus.CANCELLED
    link.evaluation_id = None
    link.error = ""
    record.progress_log.append(
        f"KER {link.ker_id} stopped at the user's request; no assessment was stored.")
    aop_store.save(record)
    _log(f"⛔ KER {link.ker_id} stopped at the user's request.")


def run_ker_in_aop(
    aop_eval_id: str,
    ker_id: str,
    *,
    store,
    runner: KerRunner | None = None,
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
    **runner_kwargs,
) -> AopEvaluationRecord:
    """Assess ONE relationship of an AOP with the standalone ``run_ker_assessment``.

    The API does not use this: it runs the ``/evaluate`` pipeline instead (see
    ``begin_ker_in_aop``), so an AOP relationship is assessed exactly like one
    started from the KER panel. This remains the engine-level entry point.

    ``cancel_check`` is handed straight to the KER engine, which polls it at
    every stage boundary and raises
    :class:`~backend.agent.cancellation.JobCancelled`. The link is then left in
    the ``cancelled`` state — not ``pending``, which would read as never
    started, and not ``failed``, which would blame the tool — and no evaluation
    is recorded for it.
    """
    def _log(msg: str) -> None:
        log.info(msg)
        if progress_cb:
            progress_cb(msg)

    link0 = AopStore(store).get(aop_eval_id)
    link0 = link0.link(ker_id) if link0 is not None else None
    if link0 is not None and link0.origin is AuthoredOrigin.USER:
        raise ValueError(
            f"Relationship {ker_id} was authored by a user and is not in the "
            f"AOP-Wiki snapshot, so run_ker_assessment cannot resolve it. It is "
            f"assessed through the custom-KER pipeline instead "
            f"(see custom_ker_spec and attach_ker_evaluation).")

    aop_store, record, link = begin_ker_in_aop(
        aop_eval_id, ker_id, store=store, progress_cb=progress_cb,
        cancel_check=cancel_check)
    if link.status is not LinkStatus.RUNNING:
        return record

    if runner is None:
        from backend.agent.orchestrator import run_ker_assessment as runner
        # Reuse the caller's store; a second one on the same files cannot
        # attach them when PONDER_SPLIT_DB is on.
        runner_kwargs.setdefault("store", store)

    try:
        child = runner(str(ker_id), progress_cb=progress_cb,
                       cancel_check=cancel_check, **runner_kwargs)
    except JobCancelled:
        _record_cancellation(aop_store, record, link, _log)
        raise
    except Exception as exc:
        log.exception("KER %s failed inside AOP %s", ker_id, record.aop_id)
        link.status = LinkStatus.FAILED
        link.error = f"{exc.__class__.__name__}: {exc}"
        record.progress_log.append(f"KER {ker_id} failed: {link.error}")
        aop_store.save(record)
        return record

    link.evaluation_id = child.id
    link.status = LinkStatus.DONE
    link.title = link.title or f"{child.upstream_ke.title} leads to {child.downstream_ke.title}"
    link.ratings = _ratings_of(child)
    record.progress_log.append(
        f"KER {ker_id} assessed as evaluation {child.id} (version {child.version}).")
    aop_store.save(record)
    _log(f"KER {ker_id} done ({record.n_done()}/{len(record.ker_links)} relationships).")
    return record


def _ratings_of(child: EvaluationRecord) -> dict[str, str]:
    tbh = child.tailored_bh
    if tbh is None:
        return {}
    out = {
        "biological_plausibility": tbh.biological_plausibility.rating.value,
        "empirical_support": tbh.empirical_support.rating.value,
        "ker_confidence_summary": tbh.overall_ker_woe.value,
    }
    if tbh.quantitative_understanding is not None:
        out["quantitative_understanding"] = tbh.quantitative_understanding.rating.value
    else:
        out["quantitative_understanding"] = "Not Specified"
    return out


def _link_advice(record: AopEvaluationRecord, link: AopKerLink) -> dict:
    up = record.ke(link.upstream_ke_id)
    dn = record.ke(link.downstream_ke_id)
    return evidence_advice(up.level if up else None, dn.level if dn else None)


def retrieval_hint_for_link(record: AopEvaluationRecord, link: AopKerLink) -> str:
    """The ADVISORY Europe PMC clause for a cross-level relationship, or "".

    Offered to the retrieval step as a hint. It widens what the search reaches
    and never constrains what the assessment may conclude.
    """
    from backend.assessment.bio_levels import retrieval_hint

    up = record.ke(link.upstream_ke_id)
    dn = record.ke(link.downstream_ke_id)
    return retrieval_hint(up.level if up else None, dn.level if dn else None)


# ── 3. derive the AOP-level assessment ────────────────────────────────────────

def derive_aop_assessment(
    record: AopEvaluationRecord,
    *,
    store,
    llm_json,
    essentiality_rater,
    essentiality_collector=None,
    progress_cb: Callable[[str], None] | None = None,
    persist: bool = True,
    cancel_check: Callable[[], bool] | None = None,
) -> AopEvaluationRecord:
    """Fill the §4 topics and the essentiality block from the child KER records.

    Re-runnable at any time. User-placed biological levels are never touched by
    it: a recompute rewrites the narratives, not the placements.

    The derivation retrieves nothing. ``essentiality_collector`` defaults to the
    evidence already stored on the record (written by the user-triggered
    extraction), so no Europe PMC query runs here. ``cancel_check`` is polled at
    each stage boundary and before anything is written; a cancelled derivation
    writes nothing, so the record keeps the §4 block it had.
    """
    def _log(msg: str) -> None:
        log.info(msg)
        if progress_cb:
            progress_cb(msg)

    aop_store = AopStore(store)
    children: dict[str, EvaluationRecord] = {}
    for link in record.ker_links:
        if not link.evaluation_id:
            continue
        child = store.get_evaluation(link.evaluation_id)
        if child is None:
            record.degradations.append(
                f"The evaluation {link.evaluation_id} recorded for KER {link.ker_id} "
                f"is not in the database; the relationship was treated as unassessed.")
            link.status = LinkStatus.PENDING
            link.evaluation_id = None
            continue
        children[child.id] = child
        link.ratings = _ratings_of(child) or link.ratings

    assessed = len(children)
    if assessed < len(record.ker_links):
        record.degradations.append(
            f"{len(record.ker_links) - assessed} of {len(record.ker_links)} "
            f"relationships are not assessed. The AOP-level sections were derived "
            f"from the {assessed} that are, and say so.")
    _log(f"Deriving the AOP assessment from {assessed} stored KER assessment(s)…")

    # §4B first: §4C reads it. The one confidence call is made over the evidence
    # already on the record; nothing is retrieved here.
    raise_if_cancelled(cancel_check)
    if essentiality_collector is None:
        essentiality_collector = StoredEssentialityCollector(record.essentiality)
    record.essentiality = assess_essentiality(
        record, collector=essentiality_collector, rater=essentiality_rater,
        progress_cb=progress_cb, cancel_check=cancel_check)
    record.aop_topic_results["key_event_essentiality"] = _essentiality_topic(record)

    raise_if_cancelled(cancel_check)
    agent = AopSynthesisAgent(llm_json, progress_cb=progress_cb)
    sections = agent.compose(record, children,
                             essentiality_digest=essentiality_digest(record))
    record.aop_topic_results.update(sections)
    record.aop_topic_results.update(structural_topics(record))

    # Nothing partial is persisted: a derivation stopped halfway leaves the
    # record with whatever §4 block it had before, not with half a new one.
    raise_if_cancelled(cancel_check)
    if persist:
        aop_store.save(record)
    _log("AOP assessment derived.")
    return record


def _essentiality_topic(record: AopEvaluationRecord) -> TopicResult:
    spec = AOP_TOPIC_REGISTRY["key_event_essentiality"]
    ess = record.essentiality
    ids = sorted({sid for row in ess.evidence for sid in row.statement_ids})
    # A sticky human override wins over the derived call, and survives every
    # re-derivation because the record keeps it apart from the topic result.
    ov = next((o for o in record.rating_overrides
               if o.consideration_key == "key_event_essentiality"
               and not o.released), None)
    narrative = ess.rationale
    if ov is not None:
        narrative += (f"\n[Human override: {ov.rating.value} by "
                      f"{ov.overridden_by} - {ov.rationale}]")
    return TopicResult(
        topic_key="key_event_essentiality",
        kind=spec.kind.value,
        rating=ov.rating if ov is not None else ess.confidence,
        narrative=narrative,
        uncertainties=ess.uncertainties,
        supporting_statement_ids=ids,
        table_rows=[row.model_dump() for row in ess.evidence],
        no_evidence=not any(not row.has_no_data for row in ess.evidence),
        methods=(f"One confidence call for the entire AOP, under the OECD AOP "
                 f"Developers' Handbook {ESSENTIALITY_RUBRIC_ATTRIBUTION} "
                 f"descriptors. {ESSENTIALITY_RUBRIC_PROVENANCE}"),
        extra={
            "provenance": (f"one call over the manipulation evidence collected for "
                           f"{len(ess.evidence)} key event(s); the per-key-event rows "
                           f"carry evidence only and no rating"),
            "kes_without_data": ess.kes_without_data(),
            "rubric_attribution": ESSENTIALITY_RUBRIC_ATTRIBUTION,
        },
    )


def essentiality_digest(record: AopEvaluationRecord) -> str:
    ess = record.essentiality
    lines = [f"Confidence (one call for the whole AOP): {ess.confidence.value}",
             f"Rationale: {ess.rationale}",
             f"Uncertainties: {ess.uncertainties}", "", "Per key event (evidence only — no rating):"]
    for row in ess.evidence:
        if row.has_no_data:
            lines.append(f"- {row.ke_title or row.ke_id}: no essentiality evidence retrieved.")
        else:
            lines.append(f"- {row.ke_title or row.ke_id}: {row.study_type}; "
                         f"manipulated: {row.what_was_manipulated}; "
                         f"observed: {row.observed_impact}"
                         + (" [DISCORDANT]" if row.discordant else "")
                         + (f" (statements: {', '.join(row.statement_ids)})"
                            if row.statement_ids else ""))
    return "\n".join(lines)


# ── 4. biological-level placement ─────────────────────────────────────────────

def apply_level_placements(
    record: AopEvaluationRecord,
    placements: list[dict],
    *,
    store=None,
    placed_by: str = "",
    persist: bool = True,
) -> AopEvaluationRecord:
    """Persist a user's drag-and-drop placements.

    A placement is recorded as ``level_origin='user'`` with who placed it and
    when, and it survives every later recompute: nothing in
    :func:`derive_aop_assessment` touches a level. An unknown level value is
    refused rather than stored, because a level outside the XSD enumeration
    cannot be exported.
    """
    known = set(LEVEL_LADDER)
    for item in placements:
        ke_id = str(item.get("ke_id") or "")
        level = item.get("level")
        ke = record.ke(ke_id)
        if ke is None:
            raise LookupError(f"AOP {record.aop_id} has no key event {ke_id}")
        if level is not None and str(level) not in known:
            raise ValueError(
                f"{level!r} is not a value of the AOP-Wiki "
                f"biological-organization-level enumeration.")
        ke.set_level(str(level) if level is not None else None,
                     origin=LevelOrigin.USER, by=placed_by or "an unidentified user")
        record.progress_log.append(
            f"Key event {ke_id} placed at {level} by {placed_by or 'an unidentified user'}.")

    _refresh_spans(record)
    if persist and store is not None:
        AopStore(store).save(record)
    return record


def _refresh_spans(record: AopEvaluationRecord) -> None:
    """The spans depend on the levels, so they are recomputed when a level moves
    rather than left stale until the next full derivation."""
    for link in record.ker_links:
        up, dn = record.ke(link.upstream_ke_id), record.ke(link.downstream_ke_id)
        link.level_span = level_span(up.level if up else None, dn.level if dn else None)
        link.crosses_levels = link.level_span > 0
    record.aop_topic_results.update(structural_topics(record))


def apply_layout(
    record: AopEvaluationRecord,
    positions: list[dict],
    *,
    store=None,
    persist: bool = True,
) -> AopEvaluationRecord:
    """Persist where the user put key event cards on the lane grid.

    Layout only. A card moved inside its lane keeps its level and its
    ``level_origin``: a position says nothing about biological organisation, so
    this never records a user placement (that is :func:`apply_level_placements`,
    called when a card is dropped in another lane). Every position is checked
    before any is applied, so a refused request changes nothing.
    """
    checked: list[tuple[AopKeyEvent, int, int]] = []
    for item in positions:
        ke_id = str(item.get("ke_id") or "")
        ke = record.ke(ke_id)
        if ke is None:
            raise LookupError(f"AOP {record.aop_id} has no key event {ke_id}")
        col, row = item.get("col"), item.get("row")
        for name, value in (("col", col), ("row", row)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(
                    f"{name} of key event {ke_id} must be a whole number of 0 or more.")
        checked.append((ke, col, row))
    for ke, col, row in checked:
        ke.grid_col, ke.grid_row = col, row
    if persist and store is not None:
        AopStore(store).save(record)
    return record


def apply_ke_annotations(
    record: AopEvaluationRecord,
    ke_id: str,
    changes: dict,
    *,
    store=None,
    placed_by: str = "",
    persist: bool = True,
) -> AopEvaluationRecord:
    """Edit one key event's annotations inside this AOP: level, organ and cell term.

    ``changes`` holds only the keys the user sent; an empty string clears a
    value. Textual content (title, description) is not reachable from here. A
    level the user sets is recorded as theirs, like a drag to another lane.
    """
    from backend.models.xsd_types import BiologicalTermRef

    ke = record.ke(ke_id)
    if ke is None:
        raise LookupError(f"AOP {record.aop_id} has no key event {ke_id}")
    if "level" in changes:
        level = (changes["level"] or "").strip() or None
        if level is not None and level not in set(LEVEL_LADDER):
            raise ValueError(
                f"{level!r} is not a value of the AOP-Wiki "
                f"biological-organization-level enumeration.")
        ke.set_level(level, origin=LevelOrigin.USER,
                     by=placed_by or "an unidentified user")
    for key in ("organ_term", "cell_term"):
        if key in changes:
            name = (changes[key] or "").strip()
            current = getattr(ke.structure, key)
            if not name:
                setattr(ke.structure, key, None)
            elif current is None or current.name != name:
                setattr(ke.structure, key, BiologicalTermRef(name=name))
    record.progress_log.append(
        f"Annotations of key event {ke.id} edited by {placed_by or 'an unidentified user'}.")
    _refresh_spans(record)
    if persist and store is not None:
        AopStore(store).save(record)
    return record


class NotAllAssessed(ValueError):
    """The development strategy can only be drafted once every relationship is assessed."""


def draft_development_strategy(
    record: AopEvaluationRecord,
    children: dict[str, EvaluationRecord],
    *,
    llm_json,
    authored_by: str = "",
    store=None,
    persist: bool = True,
) -> str:
    """One model call, built from the child KER results, written as a draft.

    Refused with :class:`NotAllAssessed` unless every relationship is assessed
    and its stored evaluation can be read: a draft over a partly assessed AOP
    would describe the pathway as if the missing relationships did not matter.
    The text lands in ``development_strategy`` labelled ``model_draft``; the user
    edits it from there.
    """
    from backend.agent import aop_completion as ac
    from backend.assessment import aop_prompts as P

    unassessed = [link.ker_id for link in record.ker_links
                  if not (link.is_assessed() and link.evaluation_id in children)]
    if not record.ker_links or unassessed:
        raise NotAllAssessed(
            "A development strategy can only be drafted once every relationship "
            "of this AOP is assessed."
            + (f" Still to assess: {', '.join(unassessed)}." if unassessed else ""))
    digest = AopSynthesisAgent(llm_json)._ker_digest(record, children)
    out = llm_json(P.build_aop_development_strategy_prompt(
        aop_title=record.title, topology=render_topology(record),
        ker_digest=digest)) or {}
    context = str(out.get("context") or "").strip()
    strategy = str(out.get("strategy") or "").strip()
    if not (context or strategy):
        raise RuntimeError("The model returned no development strategy text.")
    text = f"Context\n{context}\n\nStrategy\n{strategy}"
    ac.write_development_strategy(record, text, author_kind="llm",
                                  authored_by=authored_by or "model draft")
    if persist and store is not None:
        AopStore(store).save(record)
    return text


def level_ladder_payload() -> list[str]:
    """The ladder, for the workspace UI's lanes."""
    return list(LEVEL_LADDER)


# ── 5. author an AOP from scratch (roadmap P-09, over P-03) ───────────────────
#
# Two ways in, one record out. ``create_aop_evaluation`` reads an AOP-Wiki AOP;
# the functions below build one from nothing. The record says which it is
# (``origin``), and so does every element inside it, because the two differ in
# what they can do: an AOP-Wiki relationship is assessed by
# ``run_ker_assessment(ker_id)``, which resolves it from the snapshot, while a
# user-authored one has no snapshot entry and is assessed through the custom-KER
# pipeline. One AOP may hold both.

#: The legacy ``user:<short-uuid>`` form. New AOPs get a ``PA`` code from
#: ``allocate_checked`` and keep this form as an alias in ``entity_aliases``;
#: stored ``user:`` ids keep resolving. Deliberately not a number either way: an
#: AOP id that looks like an AOP-Wiki id would be read as one everywhere it is
#: printed.
USER_AOP_PREFIX = LEGACY_AOP_PREFIX


def author_aop(
    title: str,
    *,
    store,
    short_name: str = "",
    abstract: str = "",
    background: str = "",
    authored_by: str = "",
    progress_cb: Callable[[str], None] | None = None,
) -> AopEvaluationRecord:
    """Create an empty, user-authored AOP and persist it.

    It has no key events and no relationships yet; the structure arrives through
    :func:`apply_structure`, which is where the P-03 reconciliation rules are
    enforced.
    """
    clean = (title or "").strip()
    if not clean:
        raise ValueError("A new AOP needs a title.")
    record = AopEvaluationRecord(
        id=str(uuid.uuid4()),
        aop_id=mint_aop_id(store.conn),
        origin=AuthoredOrigin.USER,
        authored_by=authored_by or "an unidentified user",
        title=clean,
        short_name=(short_name or "").strip() or clean[:60],
        abstract=(abstract or "").strip(),
        background=(background or "").strip(),
        status={"wiki_development_status":
                "Authored in Ponder; not an AOP-Wiki record"},
    )
    record.aop_topic_results.update(structural_topics(record))
    aop_store = AopStore(store)
    record.version = aop_store.next_version(record.aop_id)
    aop_store.save(record)
    if progress_cb:
        progress_cb(f"AOP {record.aop_id} created: {record.title!r}, no key events yet.")
    return record


def ke_match_candidates(title: str, snapshot, *, limit: int = 5
                        ) -> list[KeMatchCandidate]:
    """Ranked AOP-Wiki key events that may be the event the user just typed.

    The offer side of P-03: the candidates are returned so the user can accept
    one (which swaps in the AOP-Wiki structure) or decline them all (which keeps
    their event and records that the offer was refused). Nothing here replaces
    anything.
    """
    if snapshot is None:
        return []
    try:
        rows = snapshot.search_kes(title or "", limit=max(1, limit))
    except Exception as exc:   # noqa: BLE001 — an unsearchable snapshot is not fatal
        log.warning("key-event reconciliation search failed for %r: %s", title, exc)
        return []
    # ``search_kes`` returns the snapshot's own row shape: the numeric id is
    # ``aop_wiki_id`` and the explanation is ``match_reason``.
    return [
        KeMatchCandidate(
            ke_id=str(row.get("aop_wiki_id") or row.get("ke_id")
                      or row.get("guid") or ""),
            title=str(row.get("title") or ""),
            score=float(row.get("score") or 0.0),
            reason=str(row.get("match_reason") or row.get("reason") or ""),
        )
        for row in rows
    ]


def _is_authored_ref(value: str) -> bool:
    """True for an id Ponder minted (PK/PR/PA, uke:/uker:), as opposed to a
    client-chosen placeholder such as ``user:ke-1-thyroid``."""
    return is_authored_id(value) or is_ponder_minted(value)


def _stored_forms(store, value: str) -> list[str]:
    """Every spelling of ``value`` that may already be stored for this entity."""
    if store is None:
        return [value] if value else []
    try:
        return equivalent_ids(store.conn, value)
    except Exception:                       # noqa: BLE001
        return [value] if value else []


def _mint(store, kind: str) -> str:
    """A fresh authored id. With no store to allocate against, an unallocated
    ``uke:``/``uker:`` uuid: still independent of any title."""
    if store is not None:
        return mint_canonical_id(store.conn, kind)
    return new_ke_id() if kind == "ke" else new_ker_id()


def _authored_key_event(item: dict, *, snapshot, existing: AopKeyEvent | None,
                        order_index: int, edited_by: str,
                        store=None) -> AopKeyEvent:
    """One submitted key event, reconciled.

    An event marked ``aopwiki`` must carry its AOP-Wiki id and is replaced by the
    wiki's own structure — that is what accepting a suggestion means. An event
    marked ``user`` keeps what the author typed, must say why no AOP-Wiki event
    was used, and carries the candidates that were offered and declined.
    """
    role = KeyEventRole(str(item.get("role") or "KE"))
    origin = AuthoredOrigin(str(item.get("origin") or "user"))
    wiki_id = str(item.get("aopwiki_ke_id") or "").strip()
    title = str(item.get("title") or "").strip()

    if origin is AuthoredOrigin.AOPWIKI:
        if not wiki_id:
            raise ValueError(
                f"Key event {title or item.get('id')!r} is marked as coming from "
                f"AOP-Wiki but carries no AOP-Wiki identifier. Accept a candidate "
                f"from the reconciliation step, or mark it as user-defined.")
        structure = fetch_ke(wiki_id, snapshot)
        if is_stub(structure):
            raise ValueError(
                f"Key event {wiki_id} could not be resolved from AOP-Wiki. Load a "
                f"snapshot in Settings, or enter it as a user-defined key event.")
        ke = AopKeyEvent(structure=structure, role=role, order_index=order_index,
                         origin=AuthoredOrigin.AOPWIKI)
    else:
        if not title:
            raise ValueError("A user-defined key event needs a title.")
        justification = str(item.get("custom_justification") or "").strip()
        if not justification:
            raise ValueError(
                f"The user-defined key event {title!r} needs a short statement of "
                f"why an existing AOP-Wiki key event was not used. Entering one "
                f"that already exists creates a second entity whose relationship "
                f"can never be compared with the authored page.")
        short = str(item.get("short_name") or "").strip() or title[:60]
        # An id is never a function of a title. A key event already in this AOP
        # keeps its id (stored legacy ids included); an id Ponder minted (an
        # authored key event the client created first) is kept as its canonical
        # form; anything else is a client placeholder and is replaced by a
        # freshly minted id. ``apply_structure`` remaps relationship endpoints.
        supplied = str(item.get("id") or "").strip()
        if existing is not None:
            local_id = existing.id
        elif supplied and store is not None and _is_authored_ref(
                resolve_entity_id(store.conn, supplied) or ""):
            local_id = resolve_entity_id(store.conn, supplied)
        elif supplied and _is_authored_ref(supplied):
            local_id = supplied
        else:
            local_id = _mint(store, "ke")
        structure = KeyEventStructure(
            id=local_id,
            aop_wiki_id=None,
            title=title,
            short_name=short,
            description=str(item.get("description") or "").strip(),
            origin="custom",
            custom_justification=justification,
        )
        ke = AopKeyEvent(structure=structure, role=role, order_index=order_index,
                         origin=AuthoredOrigin.USER,
                         custom_justification=justification)
        # P-03 part 2: declining is recorded, with the candidates, who declined
        # and when. Carried forward from the stored event so a later structure
        # edit does not erase the history of the refusal.
        if existing is not None:
            ke.match_offered = list(existing.match_offered)
        offered = item.get("match_offered") or []
        if offered:
            candidates = [
                KeMatchCandidate(
                    ke_id=str(c.get("ke_id") or ""),
                    title=str(c.get("title") or ""),
                    score=float(c.get("score") or 0.0),
                    reason=str(c.get("reason") or ""),
                )
                for c in offered
            ]
            already = {tuple(sorted(c.ke_id for c in off.candidates))
                       for off in ke.match_offered}
            if tuple(sorted(c.ke_id for c in candidates)) not in already:
                ke.match_offered.append(KeMatchOffer(
                    candidates=candidates,
                    declined_by=edited_by or "an unidentified user",
                    note=("Offered during manual entry and declined; the "
                          "user-defined key event was kept."),
                ))

    # A level the author placed is their judgement and is attributed as one. A
    # level the wiki already states is left alone unless the author moved it.
    level = item.get("level")
    if level is not None and str(level).strip():
        if str(level) not in set(LEVEL_LADDER):
            raise ValueError(
                f"{level!r} is not a value of the AOP-Wiki "
                f"biological-organization-level enumeration.")
        if ke.level != str(level):
            ke.set_level(str(level), origin=LevelOrigin.USER,
                         by=edited_by or "an unidentified user")
    elif (existing is not None and existing.level_origin is LevelOrigin.USER
            and ke.level is None):
        ke.structure.biological_organization_level = (
            existing.structure.biological_organization_level)
        ke.level_origin = LevelOrigin.USER
        ke.level_placed_by = existing.level_placed_by
        ke.level_placed_at = existing.level_placed_at
    return ke


def _authored_link(item: dict, *, record: AopEvaluationRecord,
                   by_id: dict[str, AopKeyEvent], order_index: int,
                   existing: dict[str, AopKerLink], store=None,
                   taken: set[str] | None = None) -> AopKerLink:
    """One submitted relationship, with its adjacency stated rather than assumed."""
    origin = AuthoredOrigin(str(item.get("origin") or "user"))
    up_id = str(item.get("upstream_ke_id") or "").strip()
    dn_id = str(item.get("downstream_ke_id") or "").strip()
    up, dn = by_id.get(up_id), by_id.get(dn_id)
    if up is None or dn is None:
        missing = up_id if up is None else dn_id
        raise ValueError(
            f"Relationship endpoint {missing!r} is not one of this AOP's key events. "
            f"Add the key event first, then the relationship.")
    if up_id == dn_id:
        raise ValueError(f"A relationship cannot have {up_id!r} at both ends.")

    raw_adjacency = item.get("adjacency")
    # A-09 holds for authored relationships too: the author states adjacency or
    # the relationship is refused. Defaulting to 'adjacent' would assert a
    # topology nobody authored.
    if raw_adjacency is None or not str(raw_adjacency).strip():
        raise AdjacencyMissing(
            record.aop_id, str(item.get("ker_id") or f"{up_id}->{dn_id}"))
    adjacency = Adjacency(str(raw_adjacency).strip())

    if origin is AuthoredOrigin.AOPWIKI:
        ker_id = str(item.get("ker_id") or "").strip()
        if not ker_id:
            raise ValueError(
                "A relationship marked as coming from AOP-Wiki must carry its "
                "AOP-Wiki relationship identifier.")
        justification = ""
    else:
        justification = str(item.get("custom_justification") or "").strip()
        if not justification:
            raise ValueError(
                f"The user-authored relationship {up.title!r} → {dn.title!r} needs a "
                f"short statement of why an existing AOP-Wiki relationship was not "
                f"used.")
        ker_id = _authored_ker_id(
            str(item.get("ker_id") or "").strip(), up, dn, existing=existing,
            store=store, taken=taken or set())

    link = AopKerLink(
        ker_id=ker_id, order_index=order_index, adjacency=adjacency,
        origin=origin, custom_justification=justification,
        upstream_ke_id=up_id, downstream_ke_id=dn_id,
        title=(str(item.get("title") or "").strip()
               or f"{up.title} leads to {dn.title}"),
    )
    # A relationship already assessed keeps its assessment across a structure
    # edit: re-authoring the pathway must not silently discard work.
    prior = existing.get(ker_id)
    if prior is not None:
        link.evaluation_id = prior.evaluation_id
        link.status = prior.status
        link.ratings = dict(prior.ratings)
        link.error = prior.error
        link.ker_guid = prior.ker_guid
    if adjacency is Adjacency.NON_ADJACENT:
        link.caveat = NON_ADJACENT_CAVEAT
    link.level_span = level_span(up.level, dn.level)
    link.crosses_levels = link.level_span > 0
    return link


def _authored_ker_id(supplied: str, up: AopKeyEvent, dn: AopKeyEvent, *,
                     existing: dict[str, AopKerLink], store,
                     taken: set[str]) -> str:
    """The id of a user-authored relationship. Never derived from titles.

    In order: the id of a relationship already in this AOP (a stored ``custom:``
    id keeps working, as does one named by an alias); an id Ponder minted, which
    is the authored relationship the client created first; the relationship
    already joining these two endpoints; otherwise a freshly minted ``PR`` code.
    """
    if supplied:
        for form in _stored_forms(store, supplied):
            if form in existing:
                return form
        canonical = (resolve_entity_id(store.conn, supplied)
                     if store is not None else supplied) or supplied
        if _is_authored_ref(canonical) and canonical not in taken:
            return canonical
    for prior in existing.values():
        if (prior.origin is AuthoredOrigin.USER
                and prior.upstream_ke_id == up.id
                and prior.downstream_ke_id == dn.id
                and prior.ker_id not in taken):
            return prior.ker_id
    return _mint(store, "ker")


def apply_structure(
    record: AopEvaluationRecord,
    key_events: list[dict],
    ker_links: list[dict],
    *,
    store=None,
    snapshot=None,
    edited_by: str = "",
    persist: bool = True,
) -> AopEvaluationRecord:
    """Replace this AOP's key events and relationships with the submitted ones.

    Enforces the P-03 rules on the way in — an AOP-Wiki event must carry its id,
    a user-defined event must say why, a declined suggestion is recorded, and a
    relationship without a stated adjacency is refused — and raises before
    anything is written when one of them is broken, so a rejected edit leaves the
    stored AOP exactly as it was.
    """
    prior_kes = {ke.id: ke for ke in record.key_events}
    prior_links = {link.ker_id: link for link in record.ker_links}

    def _prior_ke(supplied: str) -> AopKeyEvent | None:
        for form in _stored_forms(store, supplied):
            if form in prior_kes:
                return prior_kes[form]
        for prior in record.key_events:
            if supplied and prior.client_ref == supplied:
                return prior
        return None

    submitted: set[str] = set()
    for item in key_events or []:
        ref = str(item.get("id") or "").strip()
        if ref and ref in submitted:
            raise ValueError(f"Key event {ref!r} is listed twice in this AOP.")
        submitted.add(ref)

    new_kes: list[AopKeyEvent] = []
    id_map: dict[str, str] = {}      # a client placeholder -> the id it was given
    for i, item in enumerate(key_events or []):
        supplied = str(item.get("id") or "").strip()
        ke = _authored_key_event(
            item, snapshot=snapshot, existing=_prior_ke(supplied),
            order_index=i, edited_by=edited_by, store=store)
        if supplied and ke.origin is AuthoredOrigin.USER and supplied != ke.id:
            id_map[supplied] = ke.id
            ke.client_ref = supplied
        prior_ke = _prior_ke(supplied)
        if prior_ke is not None and prior_ke.client_ref and not ke.client_ref:
            ke.client_ref = prior_ke.client_ref
            id_map.setdefault(prior_ke.client_ref, ke.id)
        new_kes.append(ke)
    seen: set[str] = set()
    for ke in new_kes:
        if ke.id in seen:
            raise ValueError(f"Key event {ke.id!r} is listed twice in this AOP.")
        seen.add(ke.id)

    by_id = {ke.id: ke for ke in new_kes}
    new_links: list[AopKerLink] = []
    for i, item in enumerate(ker_links or []):
        item = dict(item)
        for end in ("upstream_ke_id", "downstream_ke_id"):
            ref = str(item.get(end) or "").strip()
            item[end] = id_map.get(ref, ref)
        new_links.append(_authored_link(
            item, record=record, by_id=by_id, order_index=i,
            existing=prior_links, store=store,
            taken={lk.ker_id for lk in new_links}))
    link_ids: set[str] = set()
    for link in new_links:
        if link.ker_id in link_ids:
            raise ValueError(
                f"Relationship {link.ker_id!r} is listed twice in this AOP.")
        link_ids.add(link.ker_id)

    record.key_events = new_kes
    record.ker_links = new_links
    record.aop_topic_results.update(structural_topics(record))
    record.progress_log.append(
        "Structure set by a reviewer: "
        f"{len(new_kes)} key event(s) "
        f"({len(record.authored_key_events())} user-defined), "
        f"{len(new_links)} relationship(s) "
        f"({len(record.authored_links())} user-authored).")
    if persist and store is not None:
        AopStore(store).save(record)
    return record


def remove_ker(record: AopEvaluationRecord, ker_id: str, *, store=None,
               persist: bool = True) -> AopEvaluationRecord:
    """Drop one relationship from this AOP."""
    link = record.link(str(ker_id))
    if link is None:
        raise LookupError(
            f"AOP {record.aop_id} does not contain relationship {ker_id}")
    record.ker_links = [other for other in record.ker_links
                        if other.ker_id != link.ker_id]
    for i, other in enumerate(record.ker_links):
        other.order_index = i
    record.progress_log.append(f"Relationship {link.ker_id} removed from the AOP.")
    record.aop_topic_results.update(structural_topics(record))
    if persist and store is not None:
        AopStore(store).save(record)
    return record


def remove_ke(record: AopEvaluationRecord, ke_id: str, *, store=None,
              persist: bool = True) -> AopEvaluationRecord:
    """Drop one key event, provided no relationship still uses it.

    Refused rather than cascaded: removing the relationships along with the event
    would delete assessments the user did not ask to delete, and leaving them
    would point them at an event that is gone.
    """
    ke = record.ke(str(ke_id))
    if ke is None:
        raise LookupError(f"AOP {record.aop_id} has no key event {ke_id}")
    used = record.links_using_ke(ke.id)
    if used:
        raise ValueError(
            f"Key event {ke.id} is still used by relationship(s) "
            f"{', '.join(link.ker_id for link in used)}. Remove those first.")
    record.key_events = [other for other in record.key_events if other.id != ke.id]
    for i, other in enumerate(record.key_events):
        other.order_index = i
    record.progress_log.append(f"Key event {ke.id} removed from the AOP.")
    record.aop_topic_results.update(structural_topics(record))
    if persist and store is not None:
        AopStore(store).save(record)
    return record


def custom_ker_spec(record: AopEvaluationRecord, link: AopKerLink) -> dict:
    """The ``CustomKerSpec`` payload for a user-authored relationship.

    Built from the AOP's own key events so the relationship is assessed through
    the existing custom-KER pipeline — the same path a standalone custom
    relationship takes, with the same reconciliation already applied — rather
    than through ``run_ker_assessment``, which can only resolve a relationship
    the AOP-Wiki snapshot holds.
    """
    if link.origin is not AuthoredOrigin.USER:
        raise ValueError(
            f"Relationship {link.ker_id} is an AOP-Wiki relationship; it is "
            f"assessed with run_ker_assessment, not through the custom-KER path.")
    up, dn = record.link_endpoints(link)
    if up is None or dn is None:
        raise LookupError(
            f"Relationship {link.ker_id} has an endpoint that is not in this AOP.")

    def endpoint(ke: AopKeyEvent) -> dict:
        if ke.origin is AuthoredOrigin.AOPWIKI and ke.aopwiki_ke_id:
            return {"aop_wiki_id": ke.aopwiki_ke_id, "title": ke.title,
                    "short_name": ke.short_name,
                    "origin": "aop-wiki", "custom_justification": None}
        return {"aop_wiki_id": None, "title": ke.title,
                "short_name": ke.short_name,
                "origin": "custom",
                "authored_id": ke.id,
                "custom_justification": (ke.custom_justification
                                         or ke.structure.custom_justification
                                         or "Entered as part of a user-authored AOP.")}

    return {
        "upstream": endpoint(up),
        "downstream": endpoint(dn),
        "relationship_title": link.title or f"{up.title} leads to {dn.title}",
        "description": link.custom_justification,
        # The id this relationship is stored under, so the assessment lands on
        # the AOP's own link instead of deriving a second id from the titles.
        "authored_ker_id": link.ker_id,
    }


def attach_ker_evaluation(
    aop_eval_id: str,
    ker_id: str,
    evaluation_id: str | None,
    *,
    store,
    cancelled: bool = False,
    error: str = "",
) -> AopEvaluationRecord:
    """Record the outcome of an externally-run assessment on this AOP's link.

    Used by the custom-KER path, where the assessment is run by the API's own
    pipeline and this layer learns only its result. ``evaluation_id`` of ``None``
    with ``cancelled=True`` leaves the link in the cancelled state; with
    ``cancelled=False`` and an error, in the failed state.
    """
    aop_store = AopStore(store)
    record = aop_store.get(aop_eval_id)
    if record is None:
        raise LookupError(f"No AOP evaluation {aop_eval_id}")
    link = record.link(str(ker_id))
    if link is None:
        raise LookupError(
            f"AOP {record.aop_id} does not contain relationship {ker_id}")

    if cancelled:
        link.status = LinkStatus.CANCELLED
        link.evaluation_id = None
        link.error = ""
        record.progress_log.append(
            f"KER {ker_id} stopped at the user's request; no assessment was stored.")
        aop_store.save(record)
        return record
    if not evaluation_id:
        link.status = LinkStatus.FAILED
        link.error = error or "the relationship could not be assessed"
        record.progress_log.append(f"KER {ker_id} failed: {link.error}")
        aop_store.save(record)
        return record

    child = store.get_evaluation(evaluation_id)
    if child is None:
        link.status = LinkStatus.FAILED
        link.error = (f"the assessment reported evaluation {evaluation_id}, which is "
                      f"not in the database")
        record.progress_log.append(f"KER {ker_id} failed: {link.error}")
        aop_store.save(record)
        return record

    link.evaluation_id = child.id
    link.status = LinkStatus.DONE
    link.error = ""
    link.title = link.title or (f"{child.upstream_ke.title} leads to "
                                f"{child.downstream_ke.title}")
    link.ratings = _ratings_of(child)
    record.progress_log.append(
        f"KER {ker_id} assessed as evaluation {child.id} (version {child.version}) "
        f"through the custom-relationship pipeline.")
    aop_store.save(record)
    return record
