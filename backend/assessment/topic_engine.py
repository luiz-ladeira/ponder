"""
Topic engine — produces TopicResults for the non-rated Handbook topics
(design §5.4–§5.8): applicability (taxonomic / sex / life-stage), domain of
applicability, KER description, known modulating factors, and the deterministic
evidence-collection-strategy record.

The rated axes (biological_plausibility, empirical_support,
quantitative_understanding) and the overall WoE are produced by
``verdict_engine.derive_ratings``; this module fills in everything else so the
report can render every selected topic.

``uncertainties`` is optional on every topic and the engine never writes a sentence
to fill it: the topic stores one of three states (``uncertainty_state``: not
drafted, none identified with counts, or text). LLM calls degrade gracefully: with
no client (or on failure) the topic reports ``no_evidence`` / a deterministic note
rather than raising.

Europe PMC reference links use the canonical article URL
``https://europepmc.org/article/PMC/<id>``.
"""

from __future__ import annotations

import json
import os
import logging
from backend.llm_concurrency import gated_generate
from backend.assessment import json_salvage as _salvage
from typing import Any, Callable

from backend.models import (
    EvaluationRecord,
    StatementStatus,
    TopicResult,
)
from backend.assessment.citations import short_citation
from . import prompts
from .statement_selection import (
    evidence_for_topic,
    render_statement_line as _render_statement_line,
)
from .topics import TopicKind, expand_selection
from .ker_page_order import TOPIC_LABELS
from .process_block import build_process_block
from .uncertainty_state import no_statement, uncertainty_fields

log = logging.getLogger(__name__)

# Model for this run — set by run_topics() from the configured model setting so
# every per-topic LLM call uses the model the user chose (not a hardcoded default).
#
# There used to be a module-level ``_MODEL_DEFAULT = "gemini-2.5-flash"`` here
# (NA-29). It had no reader anywhere in the tree — the real fallback is
# ``_fallback_model()`` below — but it stated, in the one place a reader looks for
# this module's default, that an uncallable provider was it. The Gemini adapter was
# removed in step 0.2; naming a Gemini model as a default is neither true nor
# graceful degradation, since a Gemini id sent to the Messages API is a 404 from
# Anthropic rather than a cheaper answer. Deleted rather than renamed: the model is
# resolved from settings, so this module should declare no default at all.
_ACTIVE_MODEL: str | None = None


def _concurrent_axes_enabled() -> bool:
    """Phase-2 latency: run the independent applicability axes concurrently.
    Default ON; set ENABLE_CONCURRENT_AXES=0 to force the serial walk.

    Read through get_flag so the value reaches the run fingerprint; it used to be
    read straight from os.environ here and in verdict_engine, which kept it out of
    the provenance record entirely.
    """
    try:
        from backend.api.settings_mgr import get_flag
        return bool(get_flag("ENABLE_CONCURRENT_AXES"))
    except Exception:   # noqa: BLE001 — settings not importable (tests) -> env
        return os.environ.get("ENABLE_CONCURRENT_AXES", "1").strip().lower() not in (
            "0", "false", "no", "")


def epmc_url(pmcid: str) -> str:
    """Canonical Europe PMC article URL for a PMCID (fallback link only)."""
    from backend.retrieval.links import europepmc_url
    return europepmc_url(pmcid) or ""


# ── public entry point ──────────────────────────────────────────────────────────

def run_topics(
    record: EvaluationRecord,
    *,
    client: Any | None = None,
    api_key: str = "",
    methods_meta: dict | None = None,
    progress_cb: Callable[[str], None] | None = None,
    passage_store: Any | None = None,
    model: str | None = None,
    cancel_check: Callable[[], bool] | None = None,
    phase: str = "all",
) -> None:
    """
    Produce TopicResults for the selected prose/applicability/synthesis topics and
    store them on ``record.topic_results`` (mutation). Rated topics and the
    structural ``aops_referencing`` topic are skipped (handled elsewhere).

    ``phase`` selects which half runs:

    * ``"descriptive"`` — the applicability axes, modulating factors, the domain of
      applicability, the three quantitative-understanding subsections and the
      structural topics. These DESCRIBE the evidence and are inputs to a rating.
    * ``"synthesis"`` — uncertainties and the KER description, which summarise
      results that must already exist.
    * ``"all"`` — both, in order. Retained for callers that re-run every topic over
      an unchanged evidence set (the re-assess job), where the ratings are being
      recomputed anyway.

    The split exists because ``quantitative_understanding`` declares
    ``depends_on=('response_response_relationship', 'time_scale', 'feedback_loops')``
    and the pipeline violated it: ``derive_ratings`` rated the axis, and only then
    did ``run_topics`` write the three subsections the Annex 2 descriptors are
    stated in terms of. The rating was formed without the characteristics it is
    defined by. Reordering costs nothing — the same calls in a different order.
    """
    global _ACTIVE_MODEL
    from backend.llm_provider import default_model
    _ACTIVE_MODEL = model or default_model("verdict")
    selected = expand_selection(record.topics_selected)
    evidence = _evidence_pool(record)
    up = record.upstream_ke.title
    dn = record.downstream_ke.title
    methods = _methods_line(record, methods_meta)

    def _log(msg: str) -> None:
        if progress_cb:
            progress_cb(msg)

    def _stop() -> bool:
        """Cooperative cancellation: no further topic call is started."""
        if cancel_check is not None and cancel_check():
            _p("⛔ Topic generation stopped at the user's request.")
            return True
        return False

    # Applicability axes first (DOA depends on them). These three LLM calls are
    # independent, so they run concurrently (Phase-2) — gated by the global LLM
    # limiter inside each generate_content. Results are assigned in a fixed order
    # so record.topic_results is identical to the serial walk.
    _do_descriptive = phase in ("all", "descriptive")
    _do_synthesis = phase in ("all", "synthesis")

    if _stop():
        return
    _app_axes = ([a for a in ("taxonomic_applicability", "sex_applicability",
                              "life_stage_applicability") if a in selected]
                 if _do_descriptive else [])
    if _app_axes and passage_store is not None and getattr(passage_store, "_embeddings", None) is None:
        # Warm the sentence embeddings ONCE single-threaded so concurrent retrieve()
        # calls do not race on the lazy build.
        try:
            passage_store.retrieve(f"{up} {dn}", top_k=1)
        except Exception:  # pragma: no cover - warm-up is best-effort
            pass
    if _app_axes and _concurrent_axes_enabled() and len(_app_axes) > 1 and client is not None:
        import concurrent.futures as _cf
        with _cf.ThreadPoolExecutor(max_workers=len(_app_axes)) as _ex:
            _futs = {
                ax: _ex.submit(_applicability_topic, ax, up, dn, passage_store, record, evidence, methods, client, _log)
                for ax in _app_axes
            }
            for ax in _app_axes:
                record.topic_results[ax] = _futs[ax].result()
    else:
        for axis in _app_axes:
            record.topic_results[axis] = _applicability_topic(
                axis, up, dn, passage_store, record, evidence, methods, client, _log,
            )

    if _stop():
        return
    if _app_axes:
        from .ke_content import run_ke_content
        run_ke_content(record, passage_store, client, _log)

    if _stop():
        return
    if _do_descriptive and "modulating_factors" in selected:
        record.topic_results["modulating_factors"] = _modulating_factors_topic(
            up, dn, evidence, methods, client, _log, record, passage_store,
        )

    if _stop():
        return
    if _do_descriptive and "domain_of_applicability" in selected:
        record.topic_results["domain_of_applicability"] = _domain_of_applicability_topic(
            record, up, dn, methods, client, _log,
        )

    if _stop():
        return
    if _do_descriptive and "evidence_strategy" in selected:
        record.topic_results["evidence_strategy"] = _evidence_strategy_topic(
            record, methods_meta,
        )

    if _stop():
        return
    if _do_descriptive and "aops_referencing" in selected:
        record.topic_results["aops_referencing"] = _aops_referencing_topic(record, _log)

    # Quantitative-understanding subtopics — each its OWN focused grounded pass,
    # rendered as separate AOP-Wiki sections. One LLM call per selected subtopic.
    #
    # These are now written BEFORE the quantitative-understanding rating and are
    # no longer seeded from it. The seeding was circular: the rating produced a
    # short hint, the subsection elaborated the hint, and the rating had already
    # been decided without the characteristics Annex 2 states its descriptors in
    # terms of. The subsections read the evidence directly; the rating consumes
    # them.
    _QU_SUBTOPICS = (
        ("response_response_relationship", "response_response"),
        ("time_scale", "time_scale"),
        ("feedback_loops", "feedback_loops"),
    )
    if _do_descriptive:
        for sub_key, extra_key in _QU_SUBTOPICS:
            if _stop():
                return
            if sub_key in selected:
                record.topic_results[sub_key] = _qu_subtopic(
                    sub_key, extra_key, {}, None, up, dn,
                    _evidence_pool(record, "quantitative_understanding"), client, _log,
                    registers=_render_registers(record, sub_key), record=record,
                )

    # Uncertainties & Inconsistencies — synthesis rolling up every topic's uncertainties
    # (must run LAST so prose/applicability/rated results are already populated).
    if _stop():
        return
    if _do_synthesis and "uncertainties_inconsistencies" in selected:
        record.topic_results["uncertainties_inconsistencies"] = _uncertainties_synthesis_topic(
            record, up, dn, methods, client, _log,
        )

    # KER Description — a COMPLETE-but-summary synthesis of the whole assessment. Runs LAST
    # so the digest can draw on every rated/applicability/prose/synthesis topic above.
    if _stop():
        return
    if _do_synthesis and "ker_description" in selected:
        record.topic_results["ker_description"] = _ker_description_topic(
            record, up, dn, evidence, methods, client, _log,
        )

    # The KER description points at the uncertainties topic, so a reader of the
    # description can reach what is not established. The data only; the page links.
    _kd = record.topic_results.get("ker_description")
    _ui = record.topic_results.get("uncertainties_inconsistencies")
    if _do_synthesis and _kd is not None and _ui is not None:
        _kd.extra["uncertainties_link"] = {
            "topic_key": "uncertainties_inconsistencies",
            "state": _ui.uncertainty_state,
        }

    # What limits the assessment as an instrument, collected from the run itself.
    if _do_synthesis:
        record.process_block = build_process_block(record)

    # Stamp all topic-table references with PubMed-preferred links (single pass).
    _stamp_reference_urls(record)


def _aops_referencing_topic(record: EvaluationRecord, log_cb) -> TopicResult:
    """Structural topic (design §6) — no LLM. Resolves which AOPs reference this KER
    via the native AOP-Wiki JSON feeds (SPARQL fallback), rendered as id + title +
    hyperlink. Degrades to a clear note when AOP-Wiki is unreachable."""
    log_cb("  topic: AOPs referencing relationship (AOP-Wiki)…")
    ker_id = record.ker_structure.aop_wiki_id or record.ker_id
    # P-03 part 4: a relationship with a user-defined endpoint is not in
    # AOP-Wiki, so there is nothing for this lookup to resolve. It says so,
    # rather than returning an empty list that reads as "no AOP uses this".
    _custom_ends = [side for side, ke in (("upstream", record.upstream_ke),
                                         ("downstream", record.downstream_ke))
                    if getattr(ke, "origin", "aop-wiki") == "custom"]
    from backend.store.entity_ids import is_custom_ker_id
    if _custom_ends or is_custom_ker_id(str(ker_id)):
        _which = " and ".join(_custom_ends) or "the relationship itself"
        return TopicResult(
            topic_key="aops_referencing", kind=TopicKind.STRUCTURAL.value, rating=None,
            narrative=(f"Not applicable — user-defined key event. The {_which} of this "
                       f"relationship is not an AOP-Wiki entity, so AOP-Wiki holds no "
                       f"record that could reference it. This is not an empty result: "
                       f"the question cannot be asked of a relationship the wiki does "
                       f"not hold."),
            table_rows=[],
            methods=("No AOP-Wiki lookup was made: the relationship has at least one "
                     "user-defined endpoint and therefore no AOP-Wiki identifier to "
                     "resolve referencing AOPs for."),
            no_evidence=True, extra={"user_defined_endpoint": True},
            **no_statement(),
        )
    rows: list[dict] = []
    method = "AOP-Wiki not consulted."
    # Prefer the authoritative in-memory snapshot: it holds the full AOP↔KER graph,
    # whereas the live per-entity JSON feeds expose NO reverse KER→AOP index. Fall
    # back to the live resolver only when no snapshot contains this KER.
    from backend.sources.aopwiki.snapshot import get_active_snapshot
    snap = get_active_snapshot()
    try:
        if snap is not None and snap.find_ker(ker_id) is not None:
            rows = snap.aops_referencing_ker(ker_id)
            try:
                from backend.api.settings_mgr import snapshot_release_label
                _snap_label = snapshot_release_label(snap.version)
            except Exception:  # noqa: BLE001 — provenance label is best-effort
                _snap_label = f"id {snap.version}"
            method = (
                f"The referencing adverse outcome pathways were read from the local "
                f"AOP-Wiki snapshot ({_snap_label}) rather than from the live site, so "
                f"the list reflects the state of the wiki at the time that snapshot was "
                f"taken. Only the structure of the record was read; the causality "
                f"ratings held in AOP-Wiki were not consulted at any point."
            )
        else:
            from backend.sources.aopwiki.native_json import resolve_referencing_aops
            rows, method = resolve_referencing_aops(ker_id)
            if snap is None:
                method = (
                    "No local AOP-Wiki snapshot loaded — " + method + " "
                    "Upload a snapshot via Settings → AOP-Wiki for reliable "
                    "AOPs-referencing results (the live per-entity feeds cannot "
                    "enumerate referencing AOPs)."
                )
    except Exception as exc:  # noqa: BLE001 — structural lookup degrades gracefully
        log.warning("aops_referencing resolution failed: %s", exc)
        method = f"AOP-Wiki lookup failed ({exc})."
    no_evidence = not rows
    narrative = (
        "No referencing AOPs could be resolved from AOP-Wiki for this KER."
        if no_evidence else
        f"{len(rows)} AOP(s) reference this KER."
    )
    return TopicResult(
        topic_key="aops_referencing", kind=TopicKind.STRUCTURAL.value, rating=None,
        narrative=narrative, table_rows=rows, methods=method,
        # No statement about the biology, and none about the list itself: that the
        # list is bounded by AOP-Wiki describes the wiki's coverage, so it is in
        # the process block (item 11).
        no_evidence=no_evidence, **no_statement(),
    )


# ── evidence helpers ────────────────────────────────────────────────────────────

def _evidence_pool(record: EvaluationRecord, topic_key: str | None = None) -> str:
    """Admissible grounded statements as a cited evidence block.

    ``topic_key`` restricts the pool to the statements admitted FOR that topic,
    using the same selection key the rating uses. The flattened pool handed every
    prose topic every statement, so a topic could cite a paper that was never
    admitted for it — and the supporting_statement_ids it published then did not
    match the evidence it had actually read. Passing None keeps the whole pool,
    for callers that genuinely synthesise across topics.
    """
    admissible = evidence_for_topic(record, topic_key)
    meta = {m["pmcid"]: m for m in (record.articles_metadata or [])}

    def _cite(pmcid: str) -> str:
        # Shared helper: this copy used to take the LAST token of "Bourner LA",
        # i.e. the initials, and cited papers as "LA et al., 2022".
        return short_citation(meta.get(pmcid), pmcid)

    if not admissible:
        return ("(no grounded evidence retrieved for this KER)"
                + record.annotation_context)
    lines = []
    for s in admissible:
        pmcid = s.span.pmcid
        lines.append(_render_statement_line(
            cite=_cite(pmcid), pmcid=pmcid, claim=s.claim,
            quote=s.span.verbatim_quote, mark="-"))
    return "\n".join(lines) + record.annotation_context


def _statement_counts(record: EvaluationRecord | None) -> dict[str, int]:
    """What a "none identified" was read over: statements and distinct sources."""
    stmts = [s for s in (getattr(record, "statements", None) or [])
             if s.status != StatementStatus.REJECTED]
    return {"statements": len(stmts),
            "sources": len({s.span.pmcid for s in stmts if s.span})}


def _methods_line(record: EvaluationRecord, methods_meta: dict | None) -> str:
    """
    The methods note printed under a topic, written as prose.

    It is read by someone deciding how much weight the topic's conclusion can
    carry, so it states what was searched, what was read, and the one constraint
    that bounds the whole assessment — that a claim is admissible only if it can
    be quoted verbatim from an Open Access full text.
    """
    pc = record.prisma_counts or {}
    terms = record.search_terms_used[:3]
    screened = pc.get("fulltext_retrieved", len(record.pmcids_retrieved))
    window = (methods_meta or {}).get("date_window", "")

    if terms:
        term_text = (
            f"The literature was searched in Europe PMC using {terms[0]}"
            if len(terms) == 1
            else "The literature was searched in Europe PMC using "
                 + "; ".join(terms[:-1]) + f"; and {terms[-1]}"
        )
    else:
        term_text = "The literature was searched in Europe PMC"
    window_text = f", restricted to {window}" if window else ""

    return (
        f"{term_text}{window_text}. {screened} Open Access full text"
        f"{'' if screened == 1 else 's'} {'was' if screened == 1 else 'were'} retrieved and "
        f"indexed at paragraph level, and the findings below rest on claims that could be "
        f"quoted verbatim from those texts; a claim whose quotation could not be located in "
        f"the source was discarded rather than recorded. Literature outside the Open Access "
        f"subset was not read, since a passage that cannot be quoted cannot be grounded."
    )


# ── LLM plumbing ────────────────────────────────────────────────────────────────

def _str(value: Any) -> str | None:
    """Coerce an LLM output value to str — handles list, None, and str uniformly."""
    if value is None:
        return None
    if isinstance(value, list):
        return " ".join(str(v) for v in value)
    return str(value)


def _fallback_model() -> str:
    """Provider-correct model id when run_topics() did not set _ACTIVE_MODEL.

    This is a live path, not a defensive one: ``_llm_json`` is called directly by
    ``aop_routes``, ``essentiality``, ``subject_extractor`` and the KE
    orchestrator, none of which go through ``run_topics``, so for those callers
    _ACTIVE_MODEL is still None and the model is resolved here.

    ``default_model`` reads the configured provider's settings, so the id it
    returns is the one the user chose. The guard below is for the one way that can
    still produce an uncallable id: when ``settings_mgr`` is not importable,
    ``default_model`` falls back to the raw ``ANTHROPIC_MODEL`` environment value
    without the Claude-id check ``settings_mgr.get_model`` applies. Rather than
    post a Gemini or GPT id to the Messages API and read the 404 as "the model had
    nothing to say", say which model was configured and that no adapter can call
    it. The caller degrades the topic, as it does for any failed call, but the
    reason is in the log instead of being disguised as an empty answer.
    """
    from backend.llm_provider import LLMProviderError, default_model, is_anthropic_model
    model = default_model("verdict")
    if not is_anthropic_model(model):
        raise LLMProviderError(
            f"Configured model {model!r} is not callable by any registered adapter "
            "(Anthropic Claude is the only provider Ponder can call). Set "
            "ANTHROPIC_MODEL, or VERDICT_MODEL, to a Claude model id."
        )
    return model


def _llm_json(client: Any | None, prompt: str) -> dict:
    """Every prose topic goes through here, which is why the citation guard does.

    The assessment may cite only papers with a grounding statement in the
    evidence it was shown. A citation lifted out of a quoted passage names a
    paper this run never read, and one written from the model's own knowledge
    names a paper nobody checked; both are blocked the same way, because the
    guard can only observe membership of the citable set, not intent.
    """
    if client is None:
        return {}
    payload = _llm_json_once(client, prompt)
    narrative = _join_paragraphs(payload.get("narrative")) if payload else ""
    if not narrative:
        return payload
    from . import citation_guard as _guard
    allowed = _guard.allowed_citations(prompt)
    if not allowed:
        return payload
    bad = _guard.find_ungrounded(narrative, allowed)
    if not bad:
        return payload
    # One retry, naming the offending tokens. Never a rewrite by the engine: a
    # narrative silently edited to pass a check is a worse artefact than one
    # carrying a recorded violation.
    second = _llm_json_once(client, prompt + "\n\n" + _guard.retry_instruction(bad))
    second_text = _join_paragraphs(second.get("narrative")) if second else ""
    if second_text:
        still = _guard.find_ungrounded(second_text, allowed)
        if len(still) < len(bad):
            if still:
                second["__citation_violations__"] = [v.token for v in still]
            return second
    payload["__citation_violations__"] = [v.token for v in bad]
    return payload


def _llm_json_once(client: Any | None, prompt: str) -> dict:
    if client is None:
        return {}
    try:
        from backend import llm_types as _types
        resp = gated_generate(
            client,
            model=_ACTIVE_MODEL or _fallback_model(),
            contents=prompt,
            config=_types.GenerateContentConfig(
                max_output_tokens=8192,
                response_mime_type="application/json",
                system_instruction=_TOPIC_SYSTEM_INSTRUCTION,
            ),
        )
        # Salvaged, not parsed strictly. These prompts ask for multi-paragraph
        # prose INSIDE a JSON string, and strict JSON forbids the literal newlines
        # that invites — which is why 10 of the 20 study runs carried a 23-33 word
        # templated KER description while the other 10 carried 377-556 words of
        # real prose. The reply was fine; the parser was wrong.
        res = _salvage.parse_json_payload(
            resp.text, finish_reason=_salvage.finish_reason_of(resp))
        if res.kind != "clean":
            log.warning("Topic reply needed salvage (%s): %s", res.kind, res.note)
        if isinstance(res.payload, dict):
            if res.kind != "clean":
                res.payload["_salvage"] = {"kind": res.kind, "note": res.note}
            return res.payload
        return {}
    except Exception as exc:  # noqa: BLE001 — topics degrade gracefully
        log.warning("Topic LLM call failed (non-fatal): %s", exc)
        return {}


def _attach_ref_urls(rows: list[dict]) -> list[dict]:
    """Placeholder hook kept for call-site stability. Authoritative, PubMed-preferred
    link stamping happens once over the whole record in ``_stamp_reference_urls``."""
    return rows


def _stamp_reference_urls(record: EvaluationRecord) -> None:
    """Stamp every topic-table reference with a PubMed-preferred link.

    PMID → PubMed, else DOI → doi.org, else Europe PMC (PMCID). PMID/DOI are
    resolved from the run's article metadata by PMCID. Overrides any pre-existing
    (e.g. Europe PMC) url so links are consistent app-wide.
    """
    from backend.retrieval.links import paper_url

    meta = {m["pmcid"]: m for m in (record.articles_metadata or [])}
    for tr in (record.topic_results or {}).values():
        for row in tr.table_rows or []:
            for ref in row.get("references", []) or []:
                if not isinstance(ref, dict):
                    continue
                pmcid = ref.get("pmcid")
                m = meta.get(pmcid, {}) if pmcid else {}
                pmid = ref.get("pmid") or m.get("pmid")
                doi = ref.get("doi") or m.get("doi")
                url = paper_url(pmcid=pmcid, pmid=pmid, doi=doi)
                if url:
                    ref["url"] = url
                    if pmid:
                        ref["pmid"] = pmid


# ── applicability (§5.4) ─────────────────────────────────────────────────────────

# Axis-specific vocabulary to retrieve MEASUREMENT evidence from the full-text corpus
# (not the causal-axis grounded statements) for the applicability confidence call.
_APPLICABILITY_AXIS_TERMS = {
    "taxonomic_applicability": "species taxon taxonomic group conservation ortholog homolog "
                               "model organism rat mouse zebrafish fish human cell line measured in vitro in vivo",
    "sex_applicability": "male female sex sex-specific sexual dimorphism gonad measured in vitro in vivo",
    "life_stage_applicability": "life stage developmental juvenile adult neonatal embryo larval "
                                "fetal prenatal postnatal aged measured in vitro in vivo",
}
# Systems whose evidence is indirect for a claim about organisms (paper_system codes).
_INDIRECT_SYSTEMS = {"EXV": "ex vivo", "VIT": "in vitro", "CHM": "in chemico", "SIL": "in silico"}


def _indirectness(record: EvaluationRecord, rows: list[dict]) -> str:
    """Which applicability terms rest only on indirect systems.

    Built from the systems of the statements the row's references point to; the model
    plays no part. A term is named only when EVERY cited paper has a known system and
    all are indirect: a paper with no statement or no system could be in vivo, so
    nothing is claimed then.
    """
    by_paper: dict[str, set] = {}
    for s in record.statements or []:
        if s.status == StatementStatus.REJECTED or not s.span:
            continue
        system = s.system_override or (s.paper_design or {}).get("system")
        if system:
            by_paper.setdefault(s.span.pmcid.strip().upper(), set()).add(system)
    parts = []
    for r in rows:
        term = _str(r.get("term"))
        pmcids = {str(ref.get("pmcid") or "").strip().upper()
                  for ref in (r.get("references") or []) if isinstance(ref, dict)}
        if not term or not pmcids or any(p not in by_paper for p in pmcids):
            continue
        systems = set().union(*(by_paper[p] for p in pmcids))
        if systems <= _INDIRECT_SYSTEMS.keys():
            how = ", ".join(sorted(_INDIRECT_SYSTEMS[c] for c in systems))
            parts.append(f"{term} rests only on {how} evidence.")
    return " ".join(parts)


def _passage_pmcid(p) -> str:
    # RetrievedPassage carries pmcid on its span/paragraph, not directly.
    for attr in ("span", "paragraph"):
        obj = getattr(p, attr, None)
        if obj is not None and getattr(obj, "pmcid", None):
            return obj.pmcid
    return getattr(p, "pmcid", "") or ""


def _format_passages(passages: list, record: EvaluationRecord) -> str:
    """Render retrieved full-text passages as a cited evidence block."""
    meta = {m["pmcid"]: m for m in (record.articles_metadata or [])}

    def _cite(pmcid: str) -> str:
        return short_citation(meta.get(pmcid), pmcid)

    _pmcid = _passage_pmcid

    if not passages:
        return "(no full-text passages retrieved for this axis)"
    lines = []
    for p in passages:
        pm = _pmcid(p)
        # Render the WHOLE paragraph, not the 400-character ranked quote: species, sex
        # and life-stage detail sits in the surrounding sentences of a Methods paragraph,
        # so a quote-only view hid exactly what these axes must read. Fall back to the
        # quote when a passage carries no paragraph (fakes in tests, bank-only hits).
        para = getattr(p, "paragraph", None)
        text = (getattr(para, "text", None) or getattr(p, "quote", "") or "").strip()
        if not text:
            continue
        section = getattr(para, "section_title", "") or getattr(para, "section_xpath", "")
        head = f"- ({_cite(pm)}) [{pm}" + (f" | {section}" if section else "") + "]"
        lines.append(f'{head} "{text}"')
    return "\n".join(lines)


def _declared_terms(record: EvaluationRecord) -> str:
    """The applicability terms AOP-Wiki records for BOTH key events.

    ``KeyEventStructure.applicability`` has existed on every key event all along and
    was read nowhere, so an assessment could not distinguish a group the authors
    placed inside the relationship's scope from one they never considered. Both key
    events are rendered because a relationship cannot apply where either of its
    events does not: the narrower of the two bounds the KER.

    Returns "" when neither event declares anything, which the prompt must read as
    UNSTATED rather than unrestricted.
    """
    from backend.sources.aopwiki.structure_only import structure_view
    from .domain_scope import authored_domain
    lines = []
    for label, ke in (("Upstream key event", record.upstream_ke),
                      ("Downstream key event", record.downstream_ke)):
        if ke is None:
            continue
        dom = authored_domain(structure_view(ke).applicability)
        if dom.is_empty:
            lines.append(f"- {label} ({ke.title}): no applicability terms recorded.")
        else:
            lines.append(f"- {label} ({ke.title}): {dom.summary()}")
    # The KER's own authored applicability, where it has one, bounds both.
    ker_dom = authored_domain(
        structure_view(record.ker_structure).applicability)
    if not ker_dom.is_empty:
        lines.append(f"- The relationship's own declared terms: {ker_dom.summary()}")
    if all("no applicability terms recorded" in ln for ln in lines) and lines:
        return ""
    return "\n".join(lines)


def _systems_block(record: EvaluationRecord) -> str:
    """The dossier's systems register: what the retrieved papers actually studied."""
    seen, lines = set(), []
    for s in record.paper_systems:
        key = (s.species, s.sex, s.life_stage, s.test_system)
        if key in seen:
            continue
        seen.add(key)
        bits = [s.species]
        if s.sex:
            bits.append(f"sex={s.sex}")
        if s.life_stage:
            bits.append(f"life-stage={s.life_stage}")
        if s.test_system:
            bits.append(s.test_system)
        lines.append(f"- [{s.pmcid}] " + ", ".join(b for b in bits if b))
    return "\n".join(lines)


def _applicability_topic(
    axis: str, up: str, dn: str, passage_store: Any | None, record: EvaluationRecord,
    evidence: str, methods: str, client: Any | None, log_cb,
) -> TopicResult:
    axis_label = prompts.APPLICABILITY_AXIS_LABEL.get(axis, axis)
    # Scan the FULL-TEXT corpus for measurement evidence, not just the causal-axis
    # grounded statements (which rarely carry species/life-stage/sex measurement detail).
    if passage_store is not None:
        log_cb(f"  topic: {axis_label} applicability (full-text scan)…")
        terms = _APPLICABILITY_AXIS_TERMS.get(axis, "")
        try:
            hits = passage_store.retrieve(f"{up} {dn} {terms}", top_k=20)
        except Exception as exc:  # noqa: BLE001 — degrade to the shared pool
            log.warning("applicability full-text retrieve failed for %s: %s", axis, exc)
            hits = []
        corpus = _format_passages(hits, record)
        source_note = (
            f"Full-text scan over the pooled corpus ({len(hits)} top passage(s) "
            f"retrieved for {axis_label} measurement evidence)."
        )
    else:
        log_cb(f"  topic: {axis_label} applicability…")
        corpus = evidence  # backward-compatible fallback (shared grounded-statement pool)
        source_note = "Reasoned over the shared grounded-statement pool (no passage store available)."
    # The KER-level §3D High descriptor turns on temporal / dose-response / incidence
    # concordance between the two KEs *for the group in question*, which lives in the
    # per-species study records, not in the retrieved passages (audit finding A1).
    from .study_extractor import format_study_records
    _recs = list(getattr(record, "study_records", None) or [])
    study_block = format_study_records(_recs) if _recs else ""
    if _recs:
        source_note += (
            f" {len(_recs)} per-group study record(s) supplied for the concordance "
            f"question."
        )
    out = _llm_json(client, prompts.build_applicability_prompt(
        axis_label, up, dn, corpus, study_records=study_block,
        declared_terms=_declared_terms(record),
        systems=_systems_block(record),
    ))
    rows = _attach_ref_urls(out.get("rows") or [])
    # Taxonomic rows: resolve the real NCBI Taxonomy ID + browser link deterministically
    # (the LLM routinely omits ncbi_id). Best-effort; sex/life-stage have no taxon id.
    if axis == "taxonomic_applicability" and rows:
        try:
            from backend.retrieval.taxonomy import fill_taxon_ids
            fill_taxon_ids(rows)
        except Exception as _texc:  # noqa: BLE001 — resolution must never fail a run
            log.warning("taxon-id resolution skipped (non-fatal): %s", _texc)
    # Sex applicability is a closed AOP-Wiki controlled vocabulary — canonicalise
    # each row term (Male/Female/Mixed/...) so the report table and the XSD <sex>
    # export agree and no valid row is dropped at export (audit finding F3).
    if axis == "sex_applicability" and rows:
        from backend.models import canonical_sex as _canon_sex
        for _r in rows:
            _c = _canon_sex(_r.get("term"))
            if _c:
                _r["term"] = _c
    # The topic carries no rating; absence of retrieved evidence is recorded as not characterised.
    no_evidence = bool(out.get("no_evidence", not rows)) or not rows
    narrative = _str(out.get("narrative")) or (
        f"No {axis_label} applicability evidence (KE measurement) was found in the retrieved "
        f"full-text literature." if no_evidence else
        f"{axis_label.capitalize()} applicability assessed for {len(rows)} group(s)."
    )
    return TopicResult(
        topic_key=axis, kind=TopicKind.APPLICABILITY.value, rating=None,
        narrative=narrative, table_rows=rows, methods=f"{methods} {source_note}".strip(),
        no_evidence=no_evidence,
        **uncertainty_fields(" ".join(filter(None, (_indirectness(record, rows),
                                                     _str(out.get("uncertainties"))))),
                             drafted=bool(out),
                             counts=_statement_counts(record)),
    )


# ── domain of applicability (§5.5) ───────────────────────────────────────────────

def _domain_of_applicability_topic(
    record: EvaluationRecord, up: str, dn: str, methods: str,
    client: Any | None, log_cb,
) -> TopicResult:
    log_cb("  topic: domain of applicability (synthesis)…")
    tax = record.topic_results.get("taxonomic_applicability")
    sex = record.topic_results.get("sex_applicability")
    life = record.topic_results.get("life_stage_applicability")

    def _rows(tr) -> str:
        return json.dumps(tr.table_rows) if tr and tr.table_rows else "(no rows)"

    # Rows the applicability axes flagged as outside the authors' declared terms.
    # Each one extends the relationship beyond what was authored, which the domain
    # statement has to say rather than absorb.
    out_of_scope = [
        f"- {r.get('term', '?')} ({tr.topic_key.replace('_applicability', '')}): "
        f"{r.get('basis') or r.get('note') or 'supported'}"
        for tr in (tax, sex, life) if tr
        for r in (tr.table_rows or [])
        if isinstance(r, dict) and r.get("out_of_declared_scope") is True
    ]
    prompt = prompts.build_domain_of_applicability_prompt(
        up, dn, _rows(tax), _rows(sex), _rows(life),
        declared_terms=_declared_terms(record),
        out_of_scope="\n".join(out_of_scope),
        evidence=_systems_block(record),
    )
    out = _llm_json(client, prompt)
    narrative = out.get("narrative") or (
        "The domain of applicability was synthesised from the taxonomic, sex and "
        "life-stage applicability findings. It can be no broader than the more "
        "restrictive of the two key events, and additionally requires that the "
        "relationship between them — its structure, function and regulation — is "
        "itself conserved in the groups claimed."
    )
    extra = {}
    if out.get("most_restrictive"):
        extra["most_restrictive"] = out["most_restrictive"]
    # The three domains, kept apart. A reader asking "where has this been shown"
    # and a reader asking "where might it hold" need different answers, and a
    # single merged domain statement answers neither.
    for key, fallback in (
        ("declared_domain", "not declared in AOP-Wiki"),
        ("demonstrated_domain", ""),
        ("plausible_domain", ""),
        ("extends_beyond_declared", "none"),
    ):
        value = _str(out.get(key))
        if value:
            extra[key] = value
        elif fallback:
            extra[key] = fallback
    if out_of_scope and not _str(out.get("extends_beyond_declared")):
        # The flagged rows are a fact of the record, not a matter of whether the
        # synthesis chose to mention them.
        extra["extends_beyond_declared"] = "; ".join(
            ln.lstrip("- ") for ln in out_of_scope)
    return TopicResult(
        topic_key="domain_of_applicability", kind=TopicKind.SYNTHESIS.value, rating=None,
        narrative=narrative, methods=methods, extra=extra,
        **uncertainty_fields(_str(out.get("uncertainties")), drafted=bool(out),
                             counts=_statement_counts(record)),
    )


# ── KER description (§5.6) ───────────────────────────────────────────────────────

def _assessment_digest(record: EvaluationRecord) -> str:
    """Compact per-topic digest (rating + trimmed finding) the KER-description synthesis
    integrates into a complete-but-summary opening paragraph. Reads whatever topic_results
    are already populated; order follows the KER page."""
    tr = record.topic_results or {}
    lines: list[str] = []

    def _rating(t) -> str:
        return t.rating.value if (t and t.rating) else "Not Specified"

    def _trim(s: str, n: int) -> str:
        s = " ".join((s or "").split())
        return s[:n] + ("…" if len(s) > n else "")

    for key in ("biological_plausibility", "empirical_support", "quantitative_understanding"):
        t = tr.get(key)
        if t:
            lines.append(f"- {TOPIC_LABELS.get(key, key)} [{_rating(t)}]: {_trim(t.narrative, 400)}")
    for key in ("taxonomic_applicability", "sex_applicability", "life_stage_applicability"):
        t = tr.get(key)
        if t and t.rating:
            lines.append(f"- {TOPIC_LABELS.get(key, key)} [{_rating(t)}]")
    for key in ("modulating_factors", "domain_of_applicability"):
        t = tr.get(key)
        if t and ((t.narrative or "").strip() or t.table_rows):
            lines.append(f"- {TOPIC_LABELS.get(key, key)}: {_trim(t.narrative, 300)}")
    for key in ("response_response_relationship", "time_scale", "feedback_loops"):
        t = tr.get(key)
        if t and (t.narrative or "").strip():
            lines.append(f"- {TOPIC_LABELS.get(key, key)}: {_trim(t.narrative, 200)}")
    u = tr.get("uncertainties_inconsistencies")
    if u and (u.narrative or "").strip():
        lines.append(f"- Uncertainties & Inconsistencies: {_trim(u.narrative, 400)}")
    return "\n".join(lines)


def _ker_description_topic(
    record: EvaluationRecord, up: str, dn: str, evidence: str, methods: str,
    client: Any | None, log_cb,
) -> TopicResult:
    log_cb("  topic: KER description (whole-assessment synthesis)…")
    digest = _assessment_digest(record)
    # What this assessment established about magnitude and timing, so the §3E
    # perturbation question is answered from the evidence rather than guessed.
    _rr = (record.topic_results or {}).get("response_response_relationship")
    _ts = (record.topic_results or {}).get("time_scale")
    quant_context = "\n".join(filter(None, [
        f"Response-response: {getattr(_rr, 'narrative', '')}" if _rr else "",
        f"Time-scale: {getattr(_ts, 'narrative', '')}" if _ts else "",
    ]))
    prompt = prompts.build_ker_description_prompt(
        up, dn, evidence, digest, quantitative_context=quant_context)
    out = _llm_json(client, prompt)
    # The narrative comes back as an ARRAY of paragraphs. Ten of the twenty study
    # runs lost this description to a parse error on a newline inside one long
    # string; the array removes the failure mode rather than escaping around it.
    narrative = _join_paragraphs(out.get("narrative")) or (
        f"Describes how a change in {up} leads to a change in {dn}, to the extent the "
        f"retrieved Open Access literature supports."
    )
    # The §3E perturbation specificity, kept as its own fields. "Not established"
    # is the expected answer for most relationships and is recorded as a finding
    # rather than left out.
    extra = {
        "perturbation_magnitude": _str(out.get("perturbation_magnitude")) or "not established",
        "perturbation_duration": _str(out.get("perturbation_duration")) or "not established",
    }
    return TopicResult(
        topic_key="ker_description", kind=TopicKind.PROSE.value, rating=None,
        narrative=narrative, methods=methods, extra=extra,
        **uncertainty_fields(_str(out.get("uncertainties")), drafted=bool(out),
                             counts=_statement_counts(record)),
        narrative_slots=build_narrative_slots("ker_description", out),
        ungrounded_citations=[str(x) for x in (out.get("__citation_violations__") or [])],
    )


# ── known modulating factors (§5.7) ──────────────────────────────────────────────

def _render_registers(record: EvaluationRecord, sub_key: str) -> str:
    """The dossier rows relevant to ONE subsection, as prompt text.

    Each subsection sees only its own register. The quantitative register is itself
    tagged by characteristic, so the response-response subsection is not handed the
    time-course rows and then asked to ignore them — a prompt that must filter its
    own input spends its attention there instead of on the question.
    """
    lines: list[str] = []
    if sub_key == "feedback_loops":
        for m in record.modulator_findings:
            if (m.kind or "").strip().lower() == "feedback":
                lines.append(
                    f"- [{m.pmcid}] {m.factor}: {m.direction or 'direction unstated'}"
                    + (f" \u2014 {m.effect}" if m.effect else "")
                )
    else:
        want = ("response_response" if sub_key == "response_response_relationship"
                else "time_scale")
        for q in record.quantitative_findings:
            kind = (q.kind or "").strip().lower()
            # A row whose characteristic the model did not state is shown to every
            # subsection rather than dropped: an unclassified quantitative finding is
            # still a quantitative finding, and silently discarding it would make the
            # register's emptiness an artefact of the tagging.
            if kind and want not in kind:
                continue
            lines.append(f"- [{q.pmcid}] {q.statement}"
                         + (f" (value: {q.value})" if q.value else ""))
    return "\n".join(lines)


def _verified_rows(rows: list, record: EvaluationRecord, passage_store) -> tuple[list, int]:
    """Keep only table rows whose quote verifies against the indexed text.

    Published rows carrying a quote nobody checked are the weakest link in a page
    that otherwise refuses an unverified claim. Verification runs through the same
    helper the statements use, so a row and a statement are grounded to the same
    standard. A row with no pmcid or no quote cannot be checked and is dropped: the
    alternative is publishing it on trust, which is the thing being fixed.
    """
    if passage_store is None or not getattr(passage_store, "_paragraphs", None):
        # Nothing to verify against. Rows are kept rather than silently deleted, and
        # the caller reports that they are unverified.
        return list(rows), 0
    from .study_extractor import _verify_span
    kept, dropped = [], 0
    for row in rows:
        if not isinstance(row, dict):
            dropped += 1
            continue
        pmcid = str(row.get("pmcid") or "").strip()
        quote = str(row.get("verbatim_quote") or "").strip()
        if not pmcid or not quote:
            dropped += 1
            continue
        para_idx = None
        for para in passage_store._paragraphs:
            if para.pmcid == pmcid and para.span_for_quote(quote) is not None:
                para_idx = para.paragraph_index
                break
        if para_idx is None:
            dropped += 1
            continue
        value, span = _verify_span(
            {"value": quote, "pmcid": pmcid, "paragraph_index": para_idx,
             "verbatim_quote": quote}, passage_store)
        if span is None:
            dropped += 1
            continue
        row["span_verified"] = True
        kept.append(row)
    return kept, dropped


def _modulating_factors_topic(
    up: str, dn: str, evidence: str, methods: str, client: Any | None, log_cb,
    record: EvaluationRecord | None = None, passage_store: Any | None = None,
) -> TopicResult:
    log_cb("  topic: known modulating factors…")
    registers = "" if record is None else "\n".join(
        f"- [{m.pmcid}] {m.factor}: {m.direction or 'direction unstated'}"
        + (f" \u2014 {m.effect}" if m.effect else "")
        for m in record.modulator_findings
        if (m.kind or "").strip().lower() != "feedback"
    )
    prompt = prompts.build_modulating_factors_prompt(up, dn, evidence, registers)
    out = _llm_json(client, prompt)
    rows, n_dropped = _verified_rows(out.get("rows") or [], record, passage_store)
    rows = _attach_ref_urls(rows)
    rejected = [r for r in (out.get("rejected") or []) if isinstance(r, dict)]
    no_evidence = bool(out.get("no_evidence", not rows)) or not rows
    narrative = (
        "No modulating factors with solid evidence were found in the retrieved Open "
        "Access literature." if no_evidence else
        f"{len(rows)} modulating factor(s) with supporting evidence."
    )
    if n_dropped:
        # Said in the section itself, not only in a log: a reader comparing this
        # table against an earlier version needs to know the rows went because they
        # could not be verified, not because the evidence changed.
        narrative += (
            f" {n_dropped} further candidate row(s) were proposed but dropped: their "
            f"supporting quote could not be verified against the indexed text."
        )
    if rejected:
        narrative += (
            " " + f"{len(rejected)} factor(s) were considered and excluded as outside "
            f"the definition of a modulating factor "
            f"({'; '.join(str(r.get('factor', '')) for r in rejected[:5])})."
        )
    return TopicResult(
        topic_key="modulating_factors", kind=TopicKind.PROSE.value, rating=None,
        narrative=narrative, table_rows=rows, methods=methods,
        no_evidence=no_evidence,
        **uncertainty_fields(_str(out.get("uncertainties")), drafted=bool(out),
                             counts=_statement_counts(record)),
        narrative_slots=build_narrative_slots("modulating_factors", out),
        ungrounded_citations=[str(x) for x in (out.get("__citation_violations__") or [])],
    )


# ── evidence-collection strategy (§5.8) — deterministic ──────────────────────────

def _evidence_strategy_topic(
    record: EvaluationRecord, methods_meta: dict | None,
) -> TopicResult:
    pc = record.prisma_counts or {}
    meta = methods_meta or {}
    # Statement counts are derived LIVE from the gathered statements (the PRISMA
    # statement counts are only populated after assess() returns, so reading them
    # from prisma_counts here would render zeros — see the retrieval counts, which
    # app.py seeds onto record.prisma_counts before assess()).
    _with_stmt = len({s.span.pmcid for s in record.statements if s.span})
    _total_stmt = len(record.statements)
    lines = [
        "Evidence was collected deterministically from this run:",
        f"- Search terms: {', '.join(record.search_terms_used) or '—'}",
        "- Source: Europe PMC Open Access subset (OA full text only, no preprints).",
        f"- Date window: {meta.get('date_window', 'last 15 years, relaxed entirely for biological plausibility')}.",
    ]
    _search_q = (record.topic_queries or {}).get("search")
    if _search_q:
        lines.append(
            "- Search strategy (one query, also run without a date limit for biological "
            "plausibility, where canonical mechanistic work is often older):"
        )
        lines.append(f"    · {_search_q[:300]}")
    # The query AS ISSUED, verbatim and untruncated, one line per search arm
    # (R-05). The mechanism query above is what was asked for; this is what
    # Europe PMC received, filters and absolute date window included, and it is
    # the only form of the search that can be re-executed.
    for _spec in (getattr(record, "retrieval_specs", None) or []):
        if not _spec.issued_query:
            continue
        lines.append(
            f"- Query as issued to Europe PMC [{_spec.source}]: {_spec.issued_query}"
        )
    lines += [
        f"- Records identified: {pc.get('identified', 0)}; "
        f"after OA + date filter: {pc.get('after_date_oa_filter', 0)}; "
        f"full texts retrieved: {pc.get('fulltext_retrieved', 0)}; "
        f"sources with ≥1 grounded statement: {pc.get('with_statement') or _with_stmt}; "
        f"total grounded statements: {pc.get('total_statements') or _total_stmt}.",
        # Reuse belongs on this page because it answers "where did the evidence
        # come from" — and a reused statement did NOT come from this run's
        # search. A reader comparing the retrieval counts above with the
        # statement count would otherwise find more statements than the
        # retrieval can account for, with nothing on the page explaining it.
        (lambda n, k: (
            f"- Reused from the statement bank: {n} of {_total_stmt} statements"
            + (f", carried in from {k} earlier assessment(s) of other "
               f"relationships" if k else "")
            + ". A reused statement was extracted and span-checked in an "
              "earlier run and matched to this relationship by mechanism "
              "similarity; it is not a product of the search described above."
            if n else
            "- Reused from the statement bank: none. Every statement below was "
            "extracted from a full text retrieved by this run."
        ))(
            sum(1 for s in (record.statements or []) if s.origin == "bank"),
            len({s.reused_from_evaluation_id for s in (record.statements or [])
                 if s.origin == "bank" and s.reused_from_evaluation_id}),
        ),
        "- Tools: Europe PMC REST search + fullTextXML, JATS chunker, hybrid "
        "BM25+embedding retrieval, LLM grounded-statement extraction (the provider "
        "and model that ran are recorded with the run).",
    ]
    # Declare the KER-as-module scoping decision explicitly. The query builder is
    # instructed to discard AOP-specific organ/tissue/species/life-stage scoping, so
    # the retrieved corpus may sit outside the applicability domain the KER authors
    # declared. Leaving that undeclared invites the report to be read as an
    # assessment of the authored KER when it is an assessment of the mechanism.
    from backend.sources.aopwiki.structure_only import structure_view
    from .domain_scope import authored_domain
    _dom = authored_domain(structure_view(record.ker_structure).applicability)
    lines.append(
        "- Scoping: the search targets the KER as a REUSABLE MECHANISTIC MODULE. "
        "AOP-specific organ/tissue/species/life-stage scoping is deliberately "
        "discarded unless intrinsic to the mechanism, so retrieved evidence may fall "
        "outside the applicability domain declared by the KER authors."
    )
    if not _dom.is_empty:
        lines.append(
            f"- Authored applicability domain (AOP-Wiki, NOT used to filter the "
            f"search): {_dom.summary()}. Study records are tagged in-domain / "
            "out-of-domain against it for the empirical concordance step."
        )
    else:
        lines.append(
            "- Authored applicability domain (AOP-Wiki): not declared by the KER "
            "authors, so study records cannot be scoped against it."
        )
    narrative = "\n".join(lines)
    # No statement on this topic (decision B): its limits are in the process block.
    return TopicResult(
        topic_key="evidence_strategy", kind=TopicKind.PROSE.value, rating=None,
        narrative=narrative, methods=_methods_line(record, methods_meta),
        **no_statement(),
    )


_TOPIC_SYSTEM_INSTRUCTION = (
    "You assess ONE Key Event Relationship in isolation for an Adverse Outcome Pathway, "
    "following the OECD AOP Developers' Handbook. Reason over the grounded Open Access "
    "evidence provided; never count it; never fabricate citations. Use the Handbook "
    "descriptors exactly as quoted; do not paraphrase them. Stay strictly within the "
    "upstream→downstream KER scope. Acknowledge uncertainty explicitly. Output JSON only."
)

# ── quantitative-understanding subtopics (§3I / Annex 2) ──────────────────────────

def _qu_subtopic(sub_key: str, extra_key: str, qu_extra: dict, qu_tr,
                 up: str, dn: str, evidence: str, client: Any | None, log_cb,
                 registers: str = "", record: EvaluationRecord | None = None,
                 ) -> TopicResult:
    """One QU subsection as its OWN focused, grounded narrative (dedicated LLM pass),
    seeded by the short field from the combined QU rating. Falls back to that field,
    then to a no-evidence note, when the LLM is unavailable or finds nothing."""
    label = TOPIC_LABELS.get(sub_key, sub_key)
    hint = _str(qu_extra.get(extra_key)) or ""
    log_cb(f"  topic: {label} (focused QU subsection)\u2026")
    out = _llm_json(client, prompts.build_qu_subtopic_prompt(
        sub_key, up, dn, evidence, hint, registers=registers))
    narrative = _str(out.get("narrative")) or hint
    no_evidence = not (narrative or "").strip()
    if no_evidence:
        narrative = (f"No {label.lower()} could be resolved from the retrieved Open Access "
                     f"literature for this KER.")
    slots = build_narrative_slots(
        sub_key, out,
        allowed_pmcids={s.span.pmcid for s in evidence_for_topic(
            record, "quantitative_understanding") if s.span} if record else None,
    )
    return TopicResult(
        topic_key=sub_key, kind=TopicKind.PROSE.value, rating=None,
        narrative=narrative, narrative_slots=slots,
        extra=_qu_structured(sub_key, out),
        methods=(
            "This subsection was written from the dossier's quantitative and feedback "
            "registers together with the grounded statements admitted for quantitative "
            "understanding; no further literature was retrieved for it. It is "
            "descriptive rather than graded, so no rating is assigned: it reports what "
            "the retrieved studies state about this aspect of the relationship, and "
            "silence here means the retrieved studies did not report it."
        ),
        # No statement on these three (decision A, item 4): the narrative says
        # "not characterised" where nothing was reported.
        **no_statement(),
        supporting_statement_ids=(list(qu_tr.supporting_statement_ids) if qu_tr else []),
        counter_statement_ids=(list(qu_tr.counter_statement_ids) if qu_tr else []),
        no_evidence=no_evidence,
    )


def _qu_structured(sub_key: str, out: dict) -> dict:
    """Normalise one subsection's structured fields.

    The Handbook requirements this step exists to meet are properties of the
    STRUCTURE, not of the paragraph: every reported lag says whether it was measured
    or inferred, every feedback loop carries a sign, and the response-response
    subsection either gives a precision figure or states that none was reported. A
    model will comply with most of that most of the time; normalising here makes it
    true every time, and makes the absent case explicit rather than empty.
    """
    if sub_key == "response_response_relationship":
        return {
            "form": _str(out.get("form")) or "not characterised",
            "range_studied": _str(out.get("range_studied")) or "not stated",
            "model": _str(out.get("model")) or "none reported",
            # Never blank: an empty precision field reads as an oversight, while
            # "not reported" is a finding about the relationship.
            "certainty": _str(out.get("certainty")) or "precision is not reported",
            "validated_out_of_sample": _str(out.get("validated_out_of_sample")) or "not stated",
        }
    if sub_key == "time_scale":
        lags = []
        for row in (out.get("lags") or []):
            if not isinstance(row, dict) or not _str(row.get("lag")):
                continue
            basis = (_str(row.get("basis")) or "").lower()
            lags.append({
                "from_to": _str(row.get("from_to")) or "not stated",
                "lag": _str(row.get("lag")),
                # A lag of unstated provenance is marked as such rather than
                # presented as measured: an inferred lag used as a measured one is
                # how temporal concordance gets over-claimed.
                "basis": basis if basis in ("measured", "inferred") else "not stated",
                "sampling_interval": _str(row.get("sampling_interval")) or "not stated",
            })
        return {
            "lags": lags,
            "temporal_concordance_resolvable":
                _str(out.get("temporal_concordance_resolvable")) or "not stated",
            "duration": _str(out.get("duration")) or "not reported",
        }
    if sub_key == "feedback_loops":
        loops = []
        for row in (out.get("loops") or []):
            if not isinstance(row, dict) or not _str(row.get("loop")):
                continue
            sign = (_str(row.get("sign")) or "").lower()
            loops.append({
                "loop": _str(row.get("loop")),
                "sign": sign if sign in ("negative", "positive") else "unresolved",
                "acts_on": _str(row.get("acts_on")) or "not stated",
                "time_course": _str(row.get("time_course")) or "not stated",
                "homeostatic_limit": _str(row.get("homeostatic_limit")) or "not reported",
            })
        return {"loops": loops}
    return {}


# ── uncertainties & inconsistencies (synthesis) ───────────────────────────

# Topics whose per-topic uncertainties feed the synthesis (exclude meta / self /
# the QU subtopics, whose uncertainty text is a shared boilerplate).
_UNC_EXCLUDE = {
    "uncertainties_inconsistencies", "evidence_strategy", "aops_referencing",
    "response_response_relationship", "time_scale", "feedback_loops",
}


#: The strands each prose topic must address, in order. A fixed skeleton forces a
#: sentence on a strand with no evidence UNLESS every slot can be flagged
#: not_characterised, which is why that flag is part of the contract rather than
#: an option.
NARRATIVE_SKELETONS: dict[str, tuple[str, ...]] = {
    "ker_description": ("perturbation", "mechanism", "empirical", "quantitative",
                        "applicability"),
    "response_response_relationship": ("form", "model", "certainty", "validation"),
    "time_scale": ("lag", "basis", "sampling", "duration"),
    "feedback_loops": ("loops", "sign", "time_course", "homeostatic_limit"),
    "modulating_factors": ("factors", "magnitude_or_timing", "exclusions"),
    "uncertainties_inconsistencies": ("empirical_contradiction", "biological_gap",
                                      "explains_deviation", "bounds_concordance"),
}


def build_narrative_slots(topic_key: str, out: dict, allowed_pmcids: set[str] | None = None,
                          ) -> list[dict]:
    """One slot per skeleton entry, each cited only from this topic's own slice.

    Two properties this buys. A strand the literature does not characterise is
    FLAGGED rather than written around, so a short section is legible as silence in
    the evidence rather than as a thin assessment. And a citation outside the
    topic's admitted slice is dropped: a topic that cites a paper never admitted
    for it published supporting_statement_ids that did not describe what it read.
    """
    skeleton = NARRATIVE_SKELETONS.get(topic_key)
    if not skeleton:
        return []
    supplied = {str(s.get("slot", "")).strip(): s
                for s in (out.get("narrative_slots") or []) if isinstance(s, dict)}
    slots: list[dict] = []
    for name in skeleton:
        row = supplied.get(name) or {}
        text = _str(row.get("text")) or _str(out.get(name)) or ""
        cites = [str(c).strip() for c in (row.get("citations") or []) if str(c).strip()]
        if allowed_pmcids is not None:
            cites = [c for c in cites if c in allowed_pmcids]
        slots.append({
            "slot": name,
            "text": text,
            "citations": cites,
            # Explicit, not inferred from emptiness: "nothing was found" and
            # "nothing was written" are different states and the renderer has to
            # be able to tell them apart.
            "not_characterised": bool(row.get("not_characterised", not text.strip())),
        })
    return slots


def render_narrative_slots(slots: list[dict]) -> str:
    """Join slots into the prose ``narrative`` legacy readers expect."""
    parts = [str(s.get("text", "")).strip() for s in slots
             if str(s.get("text", "")).strip() and not s.get("not_characterised")]
    return "\n\n".join(parts)


def _join_paragraphs(value) -> str:
    """Accept a paragraph array or a single string.

    The prompts now return ``narrative`` as an array because a long single string
    carrying embedded newlines is what lost ten of twenty KER descriptions to JSON
    parse errors. Strings are still accepted so stored records and any prompt not
    yet migrated keep working.
    """
    if isinstance(value, list):
        return "\n\n".join(str(x).strip() for x in value if str(x).strip())
    return _str(value) or ""


_UNCERTAINTY_CLASS_LABELS = {
    "empirical_contradiction": "Empirical contradiction",
    "biological_gap": "Gaps in biological understanding",
    "explains_deviation": "Experimental details explaining apparent deviations",
    "bounds_concordance": "Variables bounding how well concordance can be assessed",
}


def _append_uncertainty_classes(narrative: str, out: dict) -> str:
    """Render the four uncertainty classes and the excluded list beneath the synthesis.

    An empty class is printed as "none found" rather than omitted: an omitted class
    is indistinguishable from one nobody examined, which is the ambiguity this
    structure exists to remove.
    """
    rows = [r for r in (out.get("by_class") or []) if isinstance(r, dict)]
    lines = []
    if rows:
        lines.append("")
        lines.append("Uncertainties by class:")
        for row in rows:
            label = _UNCERTAINTY_CLASS_LABELS.get(
                str(row.get("class", "")).strip(), str(row.get("class", "")).strip())
            items = [str(i).strip() for i in (row.get("items") or []) if str(i).strip()]
            if items:
                lines.append(f"- {label}:")
                lines.extend(f"    · {i}" for i in items)
            else:
                lines.append(f"- {label}: none found in the literature read for this run.")
    excluded = [r for r in (out.get("excluded_as_low_impact") or []) if isinstance(r, dict)]
    if excluded:
        lines.append("")
        lines.append(
            "Considered and excluded as having little bearing on regulatory use "
            "(these need not be described; they are listed so the filter is "
            "visible rather than silent):"
        )
        lines.extend(
            f"- {str(r.get('uncertainty', '')).strip()} — "
            f"{str(r.get('reason', '')).strip()}" for r in excluded)
    return narrative + ("\n" + "\n".join(lines) if lines else "")


def _disconfirming_effort(record: EvaluationRecord) -> str:
    """What this run did to look for evidence AGAINST the relationship.

    "No contradicting evidence was found" is unfalsifiable on its own. Reported as
    counts from the retrieval log, and as "not recorded" where the run attributed
    no query to an axis — which is not the same as having searched and found
    nothing.
    """
    pc = record.prisma_counts or {}
    total = pc.get("counter_retrieval_calls")
    if total is None:
        return ""
    lines = [f"- Disconfirming queries issued across all axes: {total}"]
    for axis in ("biological_plausibility", "empirical_support",
                 "quantitative_understanding"):
        n = pc.get(f"counter_queries_{axis}")
        lines.append(
            f"- {axis.replace('_', ' ')}: "
            + ("not recorded" if n is None else f"{n} disconfirming quer(ies)")
        )
    return "\n".join(lines)


def _uncertainties_synthesis_topic(
    record: EvaluationRecord, up: str, dn: str, methods: str, client: Any | None, log_cb,
) -> TopicResult:
    """Roll up every assessed topic's ``uncertainties`` into one referenced summary,
    matching AOP-Wiki's <uncertainties-or-inconsistencies> KER field."""
    log_cb("  topic: uncertainties & inconsistencies (synthesis)…")
    parts: list[str] = []
    support: list[str] = []
    counter: list[str] = []
    for key, tr in record.topic_results.items():
        if key in _UNC_EXCLUDE:
            continue
        u = (tr.uncertainties or "").strip()
        if u:
            parts.append(f"- {TOPIC_LABELS.get(key, key)}: {u}")
        support.extend(tr.supporting_statement_ids or [])
        counter.extend(tr.counter_statement_ids or [])
    # De-duplicate reference ids, preserve order.
    support = list(dict.fromkeys(support))
    counter = list(dict.fromkeys(counter))
    limitations = "\n".join(
        f"- [{lim.pmcid}] {lim.limitation}" for lim in record.paper_limitations)
    if not (parts or limitations or counter):
        # Nothing to roll up. "None identified" is claimed only when every upstream
        # topic was drafted; a failed or skipped call leaves it "not drafted".
        all_drafted = all(
            tr.uncertainty_state != "not_drafted"
            for key, tr in record.topic_results.items() if key not in _UNC_EXCLUDE)
        return TopicResult(
            topic_key="uncertainties_inconsistencies", kind=TopicKind.SYNTHESIS.value,
            rating=None,
            narrative="No per-topic uncertainties were recorded to synthesise.",
            methods=methods, no_evidence=True,
            **uncertainty_fields("", drafted=all_drafted, counts=_statement_counts(record)),
        )
    per_topic = "\n".join(parts)
    # limitations (above): what each paper's own authors said limits their study,
    # first-hand and specific where per-topic caveats are second-hand and general.
    out = _llm_json(client, prompts.build_uncertainties_synthesis_prompt(
        up, dn, per_topic, limitations=limitations,
        disconfirming_effort=_disconfirming_effort(record),
    ))
    narrative = _str(out.get("narrative")) or (
        "Synthesis of per-topic uncertainties (LLM unavailable — concatenated):\n" + per_topic
    )
    # The four §3G-ii classes and the excluded-as-low-impact list are RENDERED,
    # not hidden: the regulatory-impact filter shortens this section by design, and
    # a reader has to be able to see that a filter was applied rather than that an
    # uncertainty was overlooked.
    narrative = _append_uncertainty_classes(narrative, out)
    return TopicResult(
        topic_key="uncertainties_inconsistencies", kind=TopicKind.SYNTHESIS.value,
        rating=None, narrative=narrative, methods=methods,
        **uncertainty_fields(_str(out.get("uncertainties")), drafted=bool(out),
                             counts=_statement_counts(record)),
        narrative_slots=build_narrative_slots(
            "uncertainties_inconsistencies",
            {"narrative_slots": [
                {"slot": str(r.get("class", "")).strip(),
                 "text": "; ".join(str(i) for i in (r.get("items") or [])),
                 "not_characterised": bool(r.get("none_found"))}
                for r in (out.get("by_class") or []) if isinstance(r, dict)]}),
        supporting_statement_ids=support, counter_statement_ids=counter,
        ungrounded_citations=[str(x) for x in (out.get("__citation_violations__") or [])],
        no_evidence=False,
    )
