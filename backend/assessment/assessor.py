"""
KER assessor: orchestrates an LLM tool-calling loop to gather grounded
statements (supporting AND counter-evidence) for the three tailored-BH
considerations, then hands off to verdict_engine.derive_ratings for the
qualitative verdict. No numeric scoring; no original Bradford Hill phase.
Builds requests with Ponder's own llm_types and runs them through llm_provider.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from typing import Any, Callable

from backend.llm_concurrency import gated_generate
from backend.assessment import failure_ledger as _ledger
from backend.assessment import json_salvage as _salvage
from backend.assessment import prompts
from backend.assessment import span_canonical as _canon
from backend.assessment import statement_gate as _gate_mod
from backend import llm_types as types

from backend.models import (
    COUNTER_REASONS,
    EvaluationRecord,
    GroundedStatement,
    PassageSpan,
    Stance,
    StatementStatus,
)
from backend.api.settings_mgr import get_cap
from backend.vocab import notations
from backend.retrieval.passage_store import PassageStore
from backend.assessment.grounding_diagnostics import GroundingDiagnosticsSession
from .verdict_engine import derive_ratings

log = logging.getLogger(__name__)

_TABLE_CELL_KEYS = ("row_label", "column_header", "cell_value")


def _ke_end(value) -> str | None:
    """The end a statement is about, or None when the model did not say clearly."""
    end = str(value or "").strip().lower()
    return end if end in ("upstream", "downstream", "link") else None

#: Progress-line sign per stance.
_STANCE_SIGN = {"supports": "+", "contradicts": "\u2212", "context": "~"}


def _read_stance(inp: dict) -> dict | str:
    """The stance fields of a proposed statement, or an error message for the model.

    No stance is no statement: guessing a default would write an unjudged claim
    into the evidence, so the model is told what is missing and may try again.
    """
    raw = str(inp.get("stance") or "").strip().lower()
    if raw not in {s.value for s in Stance}:
        return ("stance must be one of supports, contradicts, context "
                f"(got {inp.get('stance')!r}); statement rejected.")
    stance = Stance(raw)
    reason = None
    if stance is Stance.CONTRADICTS:
        reason = str(inp.get("counter_reason") or "").strip().lower()
        if reason not in COUNTER_REASONS:
            return ("a contradicting statement needs counter_reason, one of "
                    f"{', '.join(COUNTER_REASONS)}; statement rejected.")
    return {
        "stance": stance,
        "counter_reason": reason,
        "stance_basis": " ".join(str(inp.get("stance_basis") or "").split()[:20]),
        "stance_by": "llm",
        "stance_status": "auto",
    }


_MODEL_DEFAULT = "gemini-2.5-flash"
#: Runaway guard on ADMISSION, deliberately far above any plausible evidence set
#: for one axis and polarity. The per-axis prompt budget is MAX_STMTS_PER_KEY and
#: is applied at SELECTION, not here (see statement_selection). The richest bucket
#: observed across the 20-run study held 30 only because the cap stopped it there;
#: the largest proposal count for a single axis was 343 for the whole of KER 302.
_ADMISSION_CEILING = 500

#: The closed ``system`` codes a statement may carry as its own override.
_PAPER_SYSTEMS = notations("paper_system")

# Disconfirming-search obligation (audit finding A2). Before the gather may
# conclude, every rated axis must either hold an admitted counter statement or have
# spent its disconfirming-query budget. Without this the loop terminated the moment
# SUPPORT saturated, so counter-evidence was only ever found incidentally and the
# counter-query telemetry read ~0 by construction — a property of the loop, not of
# the literature. Annex 1's Moderate and Low cells both turn on inconsistency, so an
# instrument that can only saturate on confirmation cannot populate them.
#: Retained for reporting only: how many admitted counter statements an axis is
#: expected to carry. It does NOT discharge the disconfirming obligation — see
#: _counter_done. Keeping the two apart is the point: evidence found and search
#: performed are different facts, and the record states both.
_COUNTER_TARGET_PER_KEY = 1
#: Disconfirming queries spent PER AXIS, unconditionally. Six per run against the
#: 1-3 observed in total across the twenty-run study. This is the dedicated budget
#: that makes counter_queries_<axis> an effort measure rather than a side effect.
_COUNTER_QUERY_BUDGET = 2

#: Per-axis share of the gather target. Quantitative understanding is set lower
#: because its evidence is a quantitative OBJECT — an equation, a point estimate, a
#: measured lag — and a corpus holding one or two of those is not a thin corpus.
#: Holding it to the same target as plausibility is what made the axis permanently
#: "not done", and since the disconfirming obligation was ANDed with every axis
#: being done, it is why that obligation fired in 0 of 20 runs.
_AXIS_TARGET_SHARE = {
    "biological_plausibility": 1.0,
    "empirical_support": 1.0,
    "quantitative_understanding": 0.5,
}


def build_search_query_prompt(
    *, ker_id: str, upstream_title: str, downstream_title: str,
) -> str:
    """The literature-search prompt, as one function so the prompt manager can
    display the text that is actually sent rather than a paraphrase of it."""
    return (
            f"You are a biomedical literature search expert specialising in toxicology and "
            f"adverse outcome pathways (AOPs).\n\n"
            f"## Key Event Relationship being assessed\n"
            f"KER ID: {ker_id}\n"
            f"Upstream Key Event (cause): {upstream_title}\n"
            f"Downstream Key Event (effect): {downstream_title}\n"
            f"\n"
            f"## Your task\n\n"
            f"### A — mechanism extraction\n"
            f"Identify the DIRECT mechanistic link between the two KEs: the molecular/cellular "
            f"processes, mediators, receptors, signalling pathways, and intermediate steps that "
            f"connect cause to effect.\n"
            f"EXPLICITLY DISCARD AOP-specific scoping — organ, tissue, cell type, species, and "
            f"life stage — UNLESS that scoping is intrinsic to the mechanism itself. A KER is a "
            f"reusable mechanistic module: the same molecular link recurs across many AOPs, "
            f"organs, and species, so the search must capture the mechanism, not one AOP's "
            f"context.\n\n"
            f"### B — query generation\n"
            f"From the extracted mechanism, build a single Europe PMC boolean search query that "
            f"retrieves the most relevant mechanistic literature for the DIRECT causal link.\n"
            f"Requirements:\n"
            f"- Use AND / OR / parentheses / quoted phrases as needed\n"
            f"- Include synonyms, abbreviations, and pathway/mediator/receptor terms for the "
            f"  mechanism\n"
            f"- Include only those model/species/tissue terms that are intrinsic to the mechanism\n"
            f"- The query should be rich enough to retrieve 20-50 relevant papers\n"
            f"- Do NOT add open-access filter clauses (OPEN_ACCESS:Y, IN_EPMC:Y, HAS_FT:Y) — "
            f"  these are added automatically\n\n"
            f"Return EXACTLY this JSON shape (no other text):\n"
            f'{{"mechanism": "<KER-mechanism reasoning>", "query": "<one Europe PMC boolean query>"}}'
        
    )


def build_search_query(
    ker_id: str,
    upstream_title: str,
    downstream_title: str,
    api_key: str,
    model: str | None = None,
    progress_cb=None,
    filter_experimental_only: bool = False,
) -> tuple[str, str | None]:
    """
    Ask the model to generate an optimised Europe PMC search query for this KER.
    Returns (query, mechanism_rationale). Falls back to a simple
    title-concatenation query if the call fails or the response is malformed.

    Uses structured JSON output (response_mime_type='application/json') so the
    mechanism reasoning and the query string arrive in separate fields and the
    full reasoning blob is never passed to EPMC as the query.
    """
    import json as _json
    import re as _re

    from backend.llm_provider import default_model, make_client
    _model = model or default_model("extraction")
    fallback = f"{upstream_title} {downstream_title} key event relationship causality"
    if not api_key:
        return fallback, None
    try:
        client = make_client(api_key)
        if client is None:
            return fallback, None
        prompt = build_search_query_prompt(
            ker_id=ker_id,
            upstream_title=upstream_title,
            downstream_title=downstream_title,
        )
        # One attempt, as before: the caller falls back to a plain query. Going
        # through the gate is what counts the call against the run.
        response = gated_generate(
            client, model=_model, contents=prompt,
            config=types.GenerateContentConfig(
                max_output_tokens=4096,
                response_mime_type="application/json",
            ),
            max_attempts=1, stage="search_query",
        )
        # Detect truncation BEFORE trusting response.text. Gemini 2.5 thinking
        # tokens can exhaust the budget and cut the query off mid-string.
        cand = response.candidates[0] if response.candidates else None
        finish = getattr(cand, "finish_reason", None)
        if finish is not None and str(finish).endswith("MAX_TOKENS"):
            log.warning("Query generation hit MAX_TOKENS; using fallback query.")
            return fallback, None

        raw = (response.text or "").strip()
        try:
            parsed = _json.loads(raw)
            query = str(parsed.get("query") or "").strip().strip('"').strip("'")
            mechanism = str(parsed.get("mechanism") or "").strip() or None
        except (_json.JSONDecodeError, AttributeError, TypeError):
            log.warning("JSON parse failed for query response; using fallback. raw=%r", raw[:200])
            return fallback, None

        if not query:
            return fallback, mechanism

        # Guardrail: reject blobs that look like raw reasoning output rather than a
        # query string. Reasoning blobs are reliably identified by newlines and the
        # "### Step A/B" markdown headers — NOT by length. A rich mechanistic boolean
        # query with many synonyms is legitimately long (often 300-800 chars), so the
        # length backstop is generous and only catches runaway/prose output.
        if (
            "\n" in query
            or "###" in query
            or "Step A" in query
            or "Step B" in query
            or len(query) > 1500
        ):
            log.warning("Query failed guardrail checks; using fallback. query=%r", query[:300])
            return fallback, mechanism

        # Remove any OA filter clauses the LLM may have appended
        for pattern in (
            r'\bAND\s+OPEN_ACCESS:[^\s)]+', r'\bAND\s+IN_EPMC:[^\s)]+',
            r'\bAND\s+HAS_FT:[^\s)]+', r'\bAND\s+NOT\s+SRC:[^\s)]+',
            r'\bAND\s+"open access"', r'\bopen access\b',
        ):
            query = _re.sub(pattern, "", query, flags=_re.IGNORECASE).strip()
        # Balance parentheses: drop excess closers, then close any unclosed openers.
        while query.count("(") < query.count(")"):
            query = query[:query.rfind(")")].rstrip()
        open_n, close_n = query.count("("), query.count(")")
        if open_n > close_n:
            query = query + (")" * (open_n - close_n))
        # Remove trailing boolean operators
        query = _re.sub(r'\s+(AND|OR|NOT)\s*$', '', query, flags=_re.IGNORECASE).strip()
        if not query:
            return fallback, mechanism

        # Add experimental study type filter if enabled
        if filter_experimental_only:
            experimental_filter = '("in vitro" OR "in vivo" OR "in silico" OR "ex vivo")'
            query = f"({query}) AND {experimental_filter}"

        if progress_cb:
            progress_cb(f"LLM search query: {query[:120]}…" if len(query) > 120 else f"LLM search query: {query}")
        return query, mechanism
    except Exception as exc:
        log.warning("LLM query expansion failed (%s), using fallback.", exc)
        return fallback, None


def build_topic_queries(base_query: str, topics_selected: list[str] | None) -> dict[str, str]:
    """
    Build the per-axis Europe PMC corpus passes: the KER mechanism query ANDed with
    the axis's own clause. Returns {topic_key: query} for the selected axes that
    carry a clause, and nothing for the rest.

    Only the axes whose evidence the mechanism query cannot retrieve get a pass —
    the three applicability axes (the search prompt is instructed to discard the
    species / sex / life-stage scoping they need) and empirical support
    (concordance vocabulary). An axis with an empty clause is deliberately absent
    from the result rather than mapped to the base query: a run must not claim a
    pass it did not make (audit findings A5/A11).
    """
    from .topics import TOPIC_REGISTRY, TopicKind, expand_selection

    selected = expand_selection(topics_selected)
    out: dict[str, str] = {}
    for key in selected:
        topic = TOPIC_REGISTRY.get(key)
        if topic is None:
            continue
        # Keyed on `rated`, not on `kind`. Quantitative understanding is
        # kind=SYNTHESIS with rated=True, so a kind-based filter silently dropped
        # it — which is part of why that axis had no corpus pass of its own.
        if not (topic.rated or topic.kind == TopicKind.APPLICABILITY):
            continue
        hint = (topic.retrieval_query_hint or "").strip()
        if not hint:
            continue
        out[key] = f"({base_query}) AND {hint}"
    return out


class KERAssessor:
    """
    Drives an LLM tool-calling loop to:
    1. Retrieve supporting + counter passages per tailored-BH consideration.
    2. Ground every claim in a verified verbatim span.
    3. Hand off to verdict_engine.derive_ratings for the qualitative verdict.
    """

    def __init__(self, api_key: str, passage_store: PassageStore, model: str | None = None,
                 extraction_model: str | None = None, verdict_model: str | None = None,
                 client: Any | None = None, paper_store: Any | None = None) -> None:
        from backend.llm_provider import default_model, make_client
        self._api_key = api_key
        self._client = client or make_client(api_key)
        self._model = model or default_model("verdict")
        # Per-stage routing (latency): fast gather/extraction vs reasoning verdict.
        # Each falls back to the single configured model when not split.
        self._extraction_model = extraction_model or self._model
        self._verdict_model = verdict_model or self._model
        self._ps = passage_store
        #: Store holding the shared ``paper`` table (study design, assigned once per
        #: paper). None in tests and tools that run without a database: no design
        #: is then assigned and statements carry none.
        self._paper_store = paper_store
        self._designs: dict[str, dict | None] = {}
        self._designs_lock = threading.Lock()
        self._tools = self._build_tools()
        # Grounding instrumentation (PRISMA per-phase exclusions + funnel).
        self._reject_quote_not_found = 0
        self._reject_paragraph_not_found = 0
        #: pmcid -> proposed statements that failed verification, so a paper whose
        #: every quote failed can be told from one that proposed nothing.
        self._quote_failures: dict[str, int] = {}
        self._reanchored = 0       # near-miss quotes rescued by fuzzy re-anchoring
        self._candidate_count = 0  # add_grounded_statement calls (proposed statements)
        # Duplicate canonical spans: the same evidence proposed twice. Counted
        # because it was one of the two exits that left no trace, which is how the
        # acceptance rate came to read 100% on runs that discarded 42.7% of
        # proposals. Before span canonicalisation most duplicates escaped this check
        # entirely, since two trims of one sentence produced two different spans.
        self._duplicate_skipped = 0
        # Statement gate, enforcement only: spans already sent back once, and the
        # spans rejected after that one retry (one entry per span, not per axis).
        self._gate_tried: set[tuple] = set()
        self._gate_rejected: set[tuple] = set()
        # Of those duplicates, the ones the retrieve-driven gather proposed on a span
        # the dossier pass had already grounded. Kept apart from the total because it
        # is the quantity the keep-or-remove decision on the gather turns on (R-18).
        self._gather_dupes_of_dossier = 0
        # Statement ids admitted by the dossier pass, frozen when that pass ends.
        # Empty while it is still running, so a dossier-internal duplicate is not
        # miscounted as a gather duplicate.
        self._dossier_statement_ids: set[str] = set()
        # Every retrieval call made during this assessment, with the axis and the
        # intent the caller declared. This is what makes counter-search EFFORT
        # reportable: "no counter-evidence found" means nothing without it.
        self._retrieval_log: list[dict] = []
        # Axis the pipeline itself is working on, when it knows (focused sweeps).
        # A query issued inside a focused sweep belongs to that axis even if the
        # model omitted consideration_key.
        self._current_axis: str | None = None

    def assess(
        self,
        record: EvaluationRecord,
        progress_cb: Callable[[str], None] | None = None,
        cancel_check: Callable[[], bool] | None = None,
        diagnostics: GroundingDiagnosticsSession | None = None,
        seed_statements: list[GroundedStatement] | None = None,
    ) -> EvaluationRecord:
        if progress_cb:
            if self._extraction_model != self._verdict_model:
                progress_cb(
                    f"Starting assessment \u2014 gather/extraction on {self._extraction_model}, "
                    f"verdict/topics on {self._verdict_model}…"
                )
            else:
                progress_cb(f"Starting assessment with {self._model}…")

        # Extraction starts EMPTY and bank-blind (R-17). Reused statement-bank
        # evidence is merged in AFTER extraction, by _merge_bank_seeds below.
        #
        # It used to be prepended here and described to the extraction model, which
        # made each run's evidence pool a function of the previous run's own
        # statements three times over: the seeds counted toward the gather's
        # termination target, so a seeded axis stopped searching sooner; the
        # extraction context listed the seeded claims and asked the model not to
        # re-derive them; and the merged pool then went back into the bank. Apparent
        # run-to-run agreement was therefore partly recycling, and no reproducibility
        # figure measured over it could be read as independent agreement.
        statements: list[GroundedStatement] = []
        if seed_statements and progress_cb:
            progress_cb(
                f"  {len(seed_statements)} statement-bank match(es) held back until "
                f"after extraction (this run extracts bank-blind)."
            )

        from backend.api.settings_mgr import get_flag
        # Gather toward up to the per-key cap of SUPPORTING statements on each axis,
        # drawing from as many distinct papers as possible — NOT minimal 1-per-axis
        # coverage. Optionally shard the corpus into parallel gather agents (merged).
        # The GATHER target, which is not the rating ceiling. MAX_STMTS_PER_KEY caps
        # how many statements a rating READS; using it here ANDed the disconfirming
        # obligation to a quota one axis cannot fill.
        target_per_key = max(1, get_cap("GATHER_TARGET_PER_KEY"))
        # Section-complete pass FIRST: every paper read in full, one paper per call, so
        # evidence does not depend on which queries the gather agent happens to write.
        # The agentic gather then runs on top for cross-paper synthesis and for anything
        # the per-paper pass missed.
        if get_flag("ENABLE_FULL_PAPER_EXTRACTION"):
            self._full_paper_extraction(
                record, statements, progress_cb, cancel_check, diagnostics,
            )
        # The marginal contribution of the retrieve-driven gather, measured rather
        # than assumed (R-18). Both passes run — whether the second earns its cost is
        # the owner's decision — but until now a run reported one admitted set and no
        # way to attribute it, so the decision had no evidence under it. From here
        # on, a statement already in the pool came from the dossier pass; anything
        # the gather proposes that lands on one of those spans is counted as a
        # duplicate of it rather than disappearing into the shared dedup counter.
        self._dossier_statement_ids = {s.id for s in statements}
        _n_dossier = len(statements)
        _n_shards = get_cap("GATHER_SHARDS")
        if get_flag("ENABLE_SHARDED_GATHER") and _n_shards > 1 and len(record.pmcids_retrieved) > 1:
            self._sharded_gather(
                record, statements, progress_cb, cancel_check, diagnostics,
                target_per_key, _n_shards,
            )
        else:
            self._gather(record, statements, progress_cb, cancel_check, diagnostics, target_per_key)
        # F4: the gather above can conclude (no tool calls / stall) with all
        # evidence on biological_plausibility, leaving empirical_support and/or
        # quantitative_understanding at zero and forcing them to "Not Specified".
        # Run a dedicated focused retrieval pass for any floor axis still empty so
        # a Not-Specified outcome reflects a real search, not an early stop.
        self._ensure_floor_axes(record, statements, progress_cb, cancel_check, diagnostics)
        record.prisma_counts["dossier_statements"] = _n_dossier
        record.prisma_counts["gather_statements"] = len(statements) - _n_dossier
        record.prisma_counts["gather_duplicates_of_dossier"] = self._gather_dupes_of_dossier
        # Bank evidence joins the pool HERE, after every fresh pass has finished and
        # without ever having been shown to one of them (R-17).
        self._merge_bank_seeds(record, statements, seed_statements, progress_cb)
        # Record the grounding funnel for PRISMA accounting + diagnostics.
        # Counted over FRESHLY GROUNDED statements only: every other field of the
        # funnel counts an add_grounded_statement outcome, and a bank statement was
        # never proposed to this run, so including it made `admitted` the one field
        # that did not describe this run's own grounding.
        accepted = sum(1 for s in statements if getattr(s, "origin", "epmc") != "bank")
        record.retrieval_log = list(self._retrieval_log)
        record.prisma_counts["candidate_statements"] = self._candidate_count
        record.prisma_counts["retrieval_calls"] = len(self._retrieval_log)
        record.prisma_counts["counter_retrieval_calls"] = sum(
            1 for r in self._retrieval_log if r.get("intent") == "counter"
        )
        # Per-axis disconfirming-search effort (A2): reported so that "no
        # counter-evidence" can be read as either "searched and found none" or
        # "not searched", which are different findings.
        for _ax in ("biological_plausibility", "empirical_support",
                    "quantitative_understanding"):
            record.prisma_counts[f"counter_queries_{_ax}"] = sum(
                1 for r in self._retrieval_log
                if r.get("intent") == "counter" and r.get("consideration_key") == _ax
            )
        record.prisma_counts["statements_reanchored"] = self._reanchored
        record.prisma_counts["statements_duplicate_skipped"] = self._duplicate_skipped
        # The funnel as a typed object, so every exit is a named count rather than a
        # number a reader has to reconstruct. selected_for_rating is filled later, by
        # derive_ratings, because selection happens after all grounding is done.
        from backend.models.evaluation import GroundingFunnel
        record.grounding_funnel = GroundingFunnel(
            proposed=self._candidate_count,
            rejected_paragraph_not_found=self._reject_paragraph_not_found,
            rejected_quote_not_found=self._reject_quote_not_found,
            reanchored=self._reanchored,
            duplicate_skipped=self._duplicate_skipped,
            admitted=accepted,
        )
        # The rate now means ONE thing: of the spans checked, how many verified.
        # It used to be read as "proposed → evidence" and printed 100% while the cap
        # and duplicate exits silently discarded most of the pool.
        record.grounding_acceptance_rate = record.grounding_funnel.span_verification_rate
        from backend.assessment.reference_use import note_quote_failures
        note_quote_failures(record, self._quote_failures)
        if self._reject_quote_not_found or self._reject_paragraph_not_found:
            record.prisma_excluded["grounding_rejected"] = (
                self._reject_quote_not_found + self._reject_paragraph_not_found
            )
            record.prisma_exclusion_reasons["grounding_rejected"] = (
                f"{self._reject_quote_not_found} statement(s) rejected for quote "
                f"not found verbatim; {self._reject_paragraph_not_found} for "
                f"paragraph not found in index."
            )
        if progress_cb:
            progress_cb(record.grounding_funnel.sentence())

        # Citable identity for every paper that ended up in the evidence, not
        # only for the ones this run searched. A statement reused from the bank
        # carries a PMCID whose bibliographic record belongs to an earlier run,
        # and without this the prose can only cite it as a bare PMCID.
        self._fill_missing_article_metadata(record, progress_cb)

        # Empirical concordance: extract grounded per-species study records (design §3)
        # before the verdict so the §5.2 prompt can reason concordance over them.
        from backend.assessment.topics import expand_selection
        if "empirical_support" in expand_selection(record.topics_selected):
            # Study records now arrive from the paper dossier (register 3): the
            # dossier read already has the whole paper in front of it, so a second
            # pass over the same 60 papers asked the same questions of the same text
            # and cost another 60 calls to do it. The retrieval-based extractor
            # remains for the path where no dossier ran.
            if record.study_records:
                if progress_cb:
                    progress_cb(
                        f"Study records from the paper dossier: "
                        f"{len(record.study_records)} record(s)."
                    )
            else:
                if progress_cb:
                    progress_cb("Extracting per-species study records (concordance)…")
                from .study_extractor import extract_study_records
                record.study_records = extract_study_records(
                    record, self._ps, self._client, progress_cb=progress_cb,
                    model=self._extraction_model,
                )
            # Tag each record against the KER's AUTHORED applicability domain so
            # the concordance step can keep in-domain and out-of-domain evidence
            # apart (an out-of-domain record is not a test of this KER).
            from backend.sources.aopwiki.structure_only import structure_view
            from .domain_scope import authored_domain, tag_records
            _dom = authored_domain(structure_view(record.ker_structure).applicability)
            tag_records(record.study_records, _dom)
            if progress_cb and not _dom.is_empty:
                progress_cb(f"    authored applicability domain — {_dom.summary()}")

        from .topic_engine import run_topics

        # DESCRIPTIVE topics first: the applicability axes, modulating factors, the
        # domain of applicability and the three quantitative-understanding
        # subsections. Every one of them describes the evidence, and the Annex 2
        # descriptors for quantitative understanding are stated in terms of the
        # characteristics they carry. Running them AFTER the ratings — as the
        # pipeline did — meant the quantitative rating was formed without the four
        # characteristics it is defined by, while the topic catalog declared a
        # dependency that the execution order then violated.
        if progress_cb:
            progress_cb("Describing applicability, modulating factors and the "
                        "quantitative characteristics…")
        run_topics(
            record, client=self._client, api_key=self._api_key, progress_cb=progress_cb,
            passage_store=self._ps,  # applicability scans the full-text corpus
            model=self._verdict_model,
            cancel_check=cancel_check,
            phase="descriptive",
        )

        # Then the rated axes, which now READ those descriptions.
        if progress_cb:
            progress_cb("Deriving qualitative ratings…")
        record.tailored_bh = derive_ratings(
            record, api_key=self._api_key, progress_cb=progress_cb, client=self._client,
            model=self._verdict_model,
        )

        # Finally the syntheses, which summarise results that must already exist.
        if progress_cb:
            progress_cb("Synthesising uncertainties and the relationship description…")
        run_topics(
            record, client=self._client, api_key=self._api_key, progress_cb=progress_cb,
            passage_store=self._ps,
            model=self._verdict_model,
            cancel_check=cancel_check,
            phase="synthesis",
        )
        record.ratings_stale = False
        if progress_cb:
            progress_cb("Assessment complete.")
        return record

    def _gather(
        self, record: EvaluationRecord, statements: list[GroundedStatement],
        progress_cb, cancel_check, diagnostics: GroundingDiagnosticsSession | None,
        target_per_key: int,
    ) -> None:
        """Single-agent evidence gather loop over self._ps toward target_per_key
        supporting statements per rated axis. Appends accepted statements to
        ``statements`` (and record.statements) and updates the grounding counters
        on ``self``. Reference walk; sharded gather composes N of these."""
        history: list[types.Content] = []
        user_turn = types.Content(
            role="user",
            parts=[types.Part(text=self._build_context(record))],
        )
        history.append(user_turn)

        _TBH_KEYS = ["biological_plausibility", "empirical_support", "quantitative_understanding"]
        _EVIDENCE_TOOLS = ["retrieve_passages", "add_grounded_statement"]
        _STALL_LIMIT = 3  # consecutive no-progress iterations → conclude gathering

        # Read caps at assess() time so live settings changes take effect.
        _eff_max_iter = get_cap("MAX_ITER")
        stall = 0
        prev_total = 0
        _counter_calls_before = 0
        nudged = False
        iter_count = 0
        for _ in range(_eff_max_iter):
            iter_count += 1
            if cancel_check and cancel_check():
                if progress_cb:
                    progress_cb("⛔ Assessment cancelled by user.")
                break

            # Supporting-statement counts per axis drive the termination target.
            # FRESH statements only. A bank statement is evidence, but it is not
            # evidence THIS run found, and letting it discharge the target meant a
            # well-seeded axis searched less than an unseeded one — the reason the
            # seeds are now merged after extraction rather than before it (R-17).
            # The filter stays even though the pool no longer starts seeded: it is
            # what the invariant rests on, not the call order.
            supp = {k: 0 for k in _TBH_KEYS}
            ctr = {k: 0 for k in _TBH_KEYS}
            for s in statements:
                if getattr(s, "origin", "epmc") == "bank":
                    continue
                if s.consideration_key in supp:
                    if s.supports:
                        supp[s.consideration_key] += 1
                    elif s.counter:
                        ctr[s.consideration_key] += 1
            # Disconfirming queries already issued for each axis (A2).
            ctr_q = {k: 0 for k in _TBH_KEYS}
            for r in self._retrieval_log:
                if r.get("intent") == "counter" and r.get("consideration_key") in ctr_q:
                    ctr_q[r["consideration_key"]] += 1

            def _target_for(k: str) -> int:
                return max(1, round(target_per_key * _AXIS_TARGET_SHARE.get(k, 1.0)))

            def _support_done(k: str) -> bool:
                return supp[k] >= _target_for(k)

            def _counter_done(k: str) -> bool:
                """Discharged by SPENDING the disconfirming budget, not by finding.

                The budget is spent unconditionally. Finding counter-evidence does
                NOT discharge the obligation, because the two answer different
                questions: counter-statements say what the retrieved papers happen
                to contradict, while a disconfirming query is the act of looking.
                Only the second makes "no counter-evidence was found" mean
                "searched and found none".

                This was wrong on the first implementation: an `ctr[k] >= 1` arm let
                the dossier's counter-statements satisfy the obligation before a
                single query was issued, and the first live run recorded
                counter_queries == 0 on every axis with 181 counter-statements
                admitted. The guarantee was discharged without being exercised.
                """
                return ctr_q[k] >= _COUNTER_QUERY_BUDGET

            if all(_support_done(k) and _counter_done(k) for k in _TBH_KEYS):
                if progress_cb:
                    progress_cb(
                        f"  Reached the per-axis supporting-statement target, and the "
                        f"disconfirming-search obligation is discharged on all axes."
                    )
                break
            # The obligation is also complete on its own terms. Decoupled from the
            # support target deliberately: a run that has honestly searched for
            # disconfirming evidence on every axis has discharged the guarantee the
            # pipeline makes, whether or not every axis filled its support quota.
            if all(_counter_done(k) for k in _TBH_KEYS) and stall >= _STALL_LIMIT - 1:
                if progress_cb:
                    progress_cb(
                        "  Disconfirming-search obligation discharged on all axes and "
                        "the gather has stopped yielding; concluding."
                    )
                break
            # Per axis, as soon as THAT axis's support target is met — not once every
            # axis is done. The conjunction was the defect: quantitative understanding
            # could not reach the shared target, so the directive was never issued at
            # all and no run of the 20-run study ever searched for counter-evidence.
            _owing = [k for k in _TBH_KEYS if _support_done(k) and not _counter_done(k)]
            if _owing:
                history.append(types.Content(role="user", parts=[types.Part(
                    text=_COUNTER_SEARCH_DIRECTIVE.format(axes=", ".join(_owing)))]))
                if progress_cb:
                    progress_cb(
                        f"  Support target met on {', '.join(_owing)}; owed a "
                        f"disconfirming search there."
                    )

            tool_config = types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode="ANY",
                    allowed_function_names=_EVIDENCE_TOOLS,
                )
            )
            # Retry is the limiter's job now (llm_concurrency.gated_generate): one
            # ladder, applied at every call site, with each attempt separately
            # admitted and metered. The copy that used to live here matched on the
            # substring "503" and so retried some genuine bugs while the per-paper
            # extraction fan-out — the call that produces 94% of all statements —
            # retried nothing at all.
            response = gated_generate(
                self._client,
                model=self._extraction_model,
                contents=history,
                config=types.GenerateContentConfig(
                    tools=self._tools,
                    tool_config=tool_config,
                    system_instruction=_SYSTEM_INSTRUCTION,
                ),
                progress_cb=progress_cb,
                stage="evidence gather",
            )
            if not response.candidates:
                if progress_cb:
                    progress_cb(f"  ⚠ iter {iter_count}: no candidates returned — stopping.")
                break
            candidate = response.candidates[0]
            finish = getattr(candidate, "finish_reason", None)
            parts = candidate.content.parts if candidate.content and candidate.content.parts else []
            history.append(types.Content(role="model", parts=parts))
            fn_calls = [p for p in parts if p.function_call is not None]
            if progress_cb:
                progress_cb(
                    f"  iter {iter_count}: finish={finish}, tools={len(fn_calls)}, "
                    f"stmts={len(statements)} "
                    f"(bp={supp['biological_plausibility']}, es={supp['empirical_support']}, "
                    f"qu={supp['quantitative_understanding']})"
                )
            if not fn_calls:
                # Gemini's forced-tool mode (mode="ANY") guaranteed a tool call on every
                # turn. The Claude path has no portable equivalent (the current models
                # reject tool_choice any/tool), so it uses tool_choice=auto plus a
                # directive — which can still produce one prose-only turn. Re-prompt
                # once before concluding, so a single conversational reply cannot end
                # the gather with no evidence collected. Inert on the Gemini path.
                if not nudged:
                    nudged = True
                    history.append(types.Content(role="user", parts=[
                        types.Part(text=_TOOL_CALL_NUDGE)]))
                    if progress_cb:
                        progress_cb("  No tool calls this turn — re-prompting for tool use…")
                    continue
                if progress_cb:
                    progress_cb("  Model emitted no tool calls — concluding gathering.")
                break

            fn_responses = []
            for part in fn_calls:
                fc = part.function_call
                result = self._dispatch(
                    fc.name, dict(fc.args), record, statements, progress_cb, diagnostics,
                )
                fn_responses.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            name=fc.name,
                            response={"result": result},
                        )
                    )
                )
            history.append(types.Content(role="user", parts=fn_responses))

            # Stall guard: stop if no new statements landed for several iterations
            # (evidence exhausted or the model is looping on rejected quotes).
            # A turn that spent a disconfirming query is progress on the obligation
            # even when it adds no statement; counting it as a stall ended the gather
            # after 0-2 counter queries in the AOP 277 run, with the budget unspent.
            _counter_calls = sum(1 for r in self._retrieval_log if r.get("intent") == "counter")
            _spent_counter = _counter_calls > _counter_calls_before
            _counter_calls_before = _counter_calls
            if len(statements) == prev_total and not _spent_counter:
                stall += 1
                if stall >= _STALL_LIMIT:
                    if progress_cb:
                        progress_cb(f"  No new statements in {stall} iterations — concluding gathering.")
                    break
            else:
                stall = 0
            prev_total = len(statements)

    def _fill_missing_article_metadata(self, record, progress_cb=None, extra_pmcids=()) -> None:
        """Look up author/year for cited PMCIDs the run holds no usable record for.

        A record counts as held only when it carries an author and a year; a
        present-but-empty row is looked up again and replaced. Covers the papers
        of the statements, the study records and ``extra_pmcids`` (the papers a
        dossier is about to read).

        Best-effort and non-fatal: a citation label is presentation, and no
        assessment should end because a bibliographic lookup timed out. What it
        must never do is invent one — a PMCID that cannot be resolved keeps
        being cited as a PMCID.
        """
        known = {m["pmcid"] for m in (record.articles_metadata or [])
                 if m.get("pmcid") and m.get("authors") and m.get("year")}
        cited = {s.span.pmcid for s in record.statements if s.span and s.span.pmcid}
        cited |= {r.pmcid for r in record.study_records if r.pmcid}
        cited |= set(extra_pmcids)
        cited = {p for p in cited if p and p not in known}
        if not cited:
            return
        try:
            from backend.retrieval.epmc import article_row, fetch_metadata_for_pmcids
            found = fetch_metadata_for_pmcids(sorted(cited))
        except Exception as exc:  # noqa: BLE001 — never fatal
            log.warning("citation metadata lookup skipped: %s", exc)
            return
        for a in found:
            row = article_row(a)
            held = next((m for m in record.articles_metadata
                         if m.get("pmcid") == a.pmcid), None)
            if held is None:
                record.articles_metadata.append(row)
            elif a.authors and a.year:
                # Fill the empty row in place; its licence fields stay as they were.
                held.update({k: row[k] for k in ("authors", "authors_struct", "year", "apa7")})
                for k in ("pmid", "title", "journal", "doi", "volume", "issue", "pages",
                          "source", "pub_types"):
                    held[k] = held.get(k) or row[k]
        if progress_cb and found:
            progress_cb(
                f"  Resolved author/year for {len(found)} of {len(cited)} cited "
                f"paper(s) not retrieved by this run."
            )

    def _papers_in_index(self, record: EvaluationRecord) -> list[tuple[str, list]]:
        """Indexed paragraphs grouped per paper (see full_text.papers_in_index)."""
        from .full_text import papers_in_index
        return papers_in_index(self._ps._paragraphs, record.pmcids_retrieved)

    @staticmethod
    def _max_paper_chars() -> int:
        """The per-paper character budget this run reads long papers under.

        A named cap (``MAX_PAPER_CHARS``), so it is overridable, bounded and
        recorded in the run fingerprint. It was a module constant in
        ``full_text``, which made it the one budget a stored run could not report:
        a paper over the ceiling is truncated and its tail never reaches the
        extraction, so two runs under different ceilings saw different papers while
        recording identical caps. Falls back to the module constant if the settings
        layer is unavailable, which is the value the truncation used before.
        """
        from .full_text import MAX_PAPER_CHARS
        try:
            return int(get_cap("MAX_PAPER_CHARS"))
        except Exception:   # noqa: BLE001 — a settings failure must not stop a read
            return MAX_PAPER_CHARS

    def _render_paper(self, paragraphs: list) -> tuple[str, bool]:
        """Render one paper as an addressed, abstract-first full-text block,
        truncated at the configured per-paper character budget."""
        from .full_text import render_paper_block
        return render_paper_block(paragraphs, max_chars=self._max_paper_chars())

    _VALID_AXES = ("biological_plausibility", "empirical_support",
                   "quantitative_understanding")

    @classmethod
    def _axes_for(cls, item: dict) -> list[str]:
        """Which rated axes one dossier statement informs.

        Accepts the dossier's ``topic_tags`` list and, for anything still on the
        older contract, a single ``consideration_key``. Unknown tags are dropped
        rather than passed through: an axis name the rest of the pipeline does not
        recognise would create a bucket no rating ever reads, which is a silent
        loss of evidence.
        """
        tags = item.get("topic_tags")
        if isinstance(tags, str):
            tags = [tags]
        if not isinstance(tags, (list, tuple)) or not tags:
            single = str(item.get("consideration_key", "") or "").strip()
            tags = [single] if single else []
        out: list[str] = []
        for tag in tags:
            name = str(tag or "").strip()
            if name in cls._VALID_AXES and name not in out:
                out.append(name)
        return out

    def _ingest_dossier_registers(self, record: EvaluationRecord, pmcid: str,
                                  dossier: dict, lock) -> None:
        """Verify and store the five non-statement registers for one paper.

        Every value-bearing field goes through the same span verification a
        statement does, via ``study_extractor._verify_span``; a field that cannot be
        verified is dropped. Rows whose own span fails are kept ONLY when they carry
        no value to fabricate — a species name read from Methods is a fact about the
        study, and discarding it because a span check failed is how the previous
        design ended up with a null sex on most records.
        """
        from backend.models.evaluation import (
            ModulatorFinding, PaperLimitation, PaperSystem, QuantitativeFinding,
            SectionCoverage,
        )
        from backend.models.evaluation import PassageSpan
        from .span_canonical import segmenter_version as _segmenter_version
        from .study_extractor import _verify_span

        def _span(row: dict):
            """Resolve one register row's address to a verified span, or None.

            A register row carries no quote to check its value against — its value
            IS the field (a species, a factor name), and those are paraphrases of
            the text by design. So what is verified here is the ADDRESS: the
            paragraph and sentence must exist in the indexed text. The sentence it
            names becomes the span's quote, read from the server's own offsets, so
            the reader can always see the source of a register row even though the
            row itself was not transcribed from it.
            """
            para = _paragraph_at(row.get("paragraph_index"))
            if para is None:
                return None
            s_i = row.get("sentence_index")
            if s_i is None or str(s_i) == "":
                # No sentence addressed: fall back to the quote contract if the
                # model supplied one (tables and figures still use it).
                if row.get("verbatim_quote"):
                    _v, span = _verify_span(
                        {"value": row.get("verbatim_quote"), "pmcid": pmcid,
                         "paragraph_index": row.get("paragraph_index"),
                         "verbatim_quote": row.get("verbatim_quote")}, self._ps)
                    return span
                return None
            try:
                offsets = para.sentence_span(int(s_i))
            except (TypeError, ValueError):
                return None
            if offsets is None:
                return None
            sentence = para.text[offsets[0]:offsets[1]]
            return PassageSpan(
                pmcid=pmcid, section_xpath=para.section_xpath,
                paragraph_index=para.paragraph_index,
                char_start=offsets[0], char_end=offsets[1],
                verbatim_quote=sentence, sentence_start=int(s_i),
                sentence_end=int(s_i), span_vocabulary="sentence",
                segmenter=_segmenter_version(),
            )

        def _paragraph_at(raw_idx):
            try:
                idx = int(raw_idx)
            except (TypeError, ValueError):
                return None
            return next((q for q in self._ps._paragraphs
                         if q.pmcid == pmcid and q.paragraph_index == idx), None)

        rows_systems, rows_quant, rows_mod, rows_lim = [], [], [], []
        for row in (dossier.get("systems") or []):
            if not isinstance(row, dict) or not str(row.get("species", "")).strip():
                continue
            rows_systems.append(PaperSystem(
                pmcid=pmcid, species=str(row.get("species", "")).strip(),
                sex=(row.get("sex") or None), life_stage=(row.get("life_stage") or None),
                test_system=str(row.get("test_system", "") or ""), span=_span(row)))
        for row in (dossier.get("quantitative") or []):
            if not isinstance(row, dict) or not str(row.get("statement", "")).strip():
                continue
            rows_quant.append(QuantitativeFinding(
                pmcid=pmcid, kind=str(row.get("kind", "") or ""),
                statement=str(row.get("statement", "")).strip(),
                value=(row.get("value") or None), span=_span(row)))
        for row in (dossier.get("modulators_and_feedback") or []):
            if not isinstance(row, dict) or not str(row.get("factor", "")).strip():
                continue
            rows_mod.append(ModulatorFinding(
                pmcid=pmcid, kind=str(row.get("kind", "") or ""),
                factor=str(row.get("factor", "")).strip(),
                direction=str(row.get("direction", "") or ""),
                effect=str(row.get("effect", "") or ""), span=_span(row)))
        for row in (dossier.get("limitations") or []):
            if not isinstance(row, dict) or not str(row.get("limitation", "")).strip():
                continue
            rows_lim.append(PaperLimitation(
                pmcid=pmcid, limitation=str(row.get("limitation", "")).strip(),
                span=_span(row)))

        # Register 3: study records, built and verified on the extractor's own path.
        from .study_extractor import _build_grounded_record, _pin_pmcid
        rows_studies, n_dropped = [], 0
        for row in (dossier.get("study_records") or []):
            if not isinstance(row, dict):
                continue
            _pin_pmcid(row, pmcid)
            built, dropped = _build_grounded_record(row, record, self._ps)
            n_dropped += dropped
            if built is not None:
                rows_studies.append(built)

        cov = dossier.get("section_coverage") or {}
        coverage = SectionCoverage(
            pmcid=pmcid,
            sections_read=[str(s) for s in (cov.get("sections_read") or []) if s],
            sections_unusable=[s for s in (cov.get("sections_unusable") or [])
                               if isinstance(s, dict)],
            carries_no_evidence=bool(cov.get("paper_carries_no_evidence_for_this_ker")),
        )
        with lock:
            record.paper_systems.extend(rows_systems)
            record.quantitative_findings.extend(rows_quant)
            record.modulator_findings.extend(rows_mod)
            record.paper_limitations.extend(rows_lim)
            record.study_records.extend(rows_studies)
            record.section_coverage.append(coverage)
            if n_dropped:
                # The funnel is optional on the record, and the count must not be
                # lost just because nothing had created it yet.
                if record.grounding_funnel is None:
                    from backend.models.evaluation import GroundingFunnel
                    record.grounding_funnel = GroundingFunnel()
                record.grounding_funnel.study_fields_dropped += n_dropped

    def _full_paper_extraction(
        self, record: EvaluationRecord, statements: list[GroundedStatement],
        progress_cb, cancel_check, diagnostics: GroundingDiagnosticsSession | None,
    ) -> None:
        """Read every indexed paper IN FULL, once, and compile a DOSSIER on it.

        The retrieve-driven gather only ever sees the passages its own queries surface,
        so coverage depends on query formulation and whole sections can stay invisible
        (a Methods section nobody queried, a results table that never ranked top-8).
        This pass puts all paragraphs of ONE paper in front of the model at a time —
        feasible on current 1M-token context windows, where a paper is ~5-15K tokens —
        and iterates over papers rather than concatenating the corpus.

        Each call now returns six registers rather than statements alone, which is
        what lets this ONE pass replace the two that preceded it: statement
        extraction and study-record extraction each read all 60 papers separately,
        and between them still left most of what the Handbook asks for uncollected.
        The registers are statements (axis-tagged), systems, study_records,
        quantitative, modulators_and_feedback and limitations, plus a declaration of
        which sections were read.

        Statements go through the SAME ``add_grounded_statement`` verification as the
        gather loop (span check, dedup, PRISMA counters), so grounding integrity is
        identical by construction. The other registers are verified field by field on
        the same path, and an unverified field is dropped rather than guessed.
        """
        import concurrent.futures as _cf
        import json as _json
        import threading as _threading

        from . import prompts

        papers = self._papers_in_index(record)
        if not papers:
            return
        if progress_cb:
            progress_cb(
                f"Full-paper extraction: reading {len(papers)} paper(s) in full "
                f"on {self._extraction_model}…"
            )

        up, dn = record.upstream_ke.title, record.downstream_ke.title
        # Author/year per paper, so the extraction can label its references
        # instead of hunting for a name in the body text and reporting failure.
        # Looked up first: a dossier built on an empty record cites the paper
        # by its accession for the rest of the run.
        self._fill_missing_article_metadata(
            record, progress_cb, extra_pmcids=[pm for pm, _ in papers])
        from backend.assessment.citations import (
            citation_index, scrub_payload, short_citation)
        _meta_by_pmcid = citation_index(record)
        _citations = {
            pm: short_citation(_meta_by_pmcid.get(pm), pm, parenthetical=True)
            for pm, _ in papers
        }
        verify_lock = _threading.Lock()
        totals = {"accepted": 0, "proposed": 0, "papers_with_evidence": 0, "failed": 0}
        # Per-paper outcome, which is what selects the two second-read populations
        # below. A paper that failed is NOT silent — it was never read — so it is
        # tracked apart from one that was read and yielded nothing.
        outcomes: dict[str, str] = {}

        def _one_paper(pmcid: str, paragraphs: list) -> None:
            if cancel_check and cancel_check():
                return
            body, truncated = self._render_paper(paragraphs)
            self._paper_design_for(record, pmcid, paragraphs, progress_cb)
            prompt = prompts.build_paper_dossier_prompt(
                up=up, dn=dn, ker_id=record.ker_id,
                pmcid=pmcid, paper_body=body, truncated=truncated,
                citation=_citations.get(pmcid),
                budget_chars=self._max_paper_chars(),
            )
            try:
                response = gated_generate(
                    self._client,
                    model=self._extraction_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        # Raised from 8192. A whole paper's statements have to fit
                        # in one reply, and a truncation here costs the statements
                        # that did not fit — this call produces 94% of all accepted
                        # statements, median 3.27 per contributing paper but up to
                        # 12. The provider floors max_tokens at 16384 anyway, so
                        # 8192 never meant what it said.
                        max_output_tokens=32768,
                        response_mime_type="application/json",
                        system_instruction=prompts.PAPER_DOSSIER_SYSTEM,
                    ),
                    progress_cb=progress_cb,
                    stage=f"extraction {pmcid}",
                )
                _res = _salvage.parse_json_payload(
                    response.text, list_key="statements",
                    finish_reason=_salvage.finish_reason_of(response))
                _dossier = scrub_payload(_res.payload or {}, pmcid)
                items = _dossier.get("statements") or []
                if _res.kind != "clean":
                    # A salvaged reply is recorded, never silently accepted: a
                    # truncated extraction yields a FLOOR on this paper's
                    # statements, and a reader must not read it as the total.
                    _ledger.record_failure(
                        record, stage="extraction", target=pmcid,
                        kind=("truncated" if _res.kind == "truncated" else "unparseable"),
                        message=_res.note,
                    )
                    if progress_cb:
                        progress_cb(f"  \u26a0 {pmcid}: {_res.note}")
            except Exception as exc:  # noqa: BLE001 — one paper must not fail the run
                totals["failed"] += 1
                # Classified and written to the record, not only counted: a count
                # cannot distinguish "the run asked too fast" from "the paper had
                # nothing", and 68 of the 70 paper-level failures in the 20-run
                # study were rate limits read as absent literature.
                _ledger.record_failure(record, stage="extraction", target=pmcid, exc=exc)
                outcomes[pmcid] = "failed"
                log.warning("Full-paper extraction failed for %s: %s", pmcid, exc)
                if progress_cb:
                    # NOT "gather still covers it": the retrieve-driven gather
                    # contributed 0-16% of accepted statements across the 20-run
                    # study (median 6%), so a paper lost here is very largely a
                    # paper unread. The claim was measured and is false.
                    progress_cb(
                        f"  \u26a0 {pmcid}: extraction failed after retries ({exc}). "
                        f"This paper contributed no statements."
                    )
                return

            # The five non-statement registers, verified field by field. Done before
            # the statements so that a paper whose statements all fail verification
            # still contributes its systems and coverage — those are facts about the
            # study, and losing them to a statement-level failure is what left sex
            # null on up to 38 of 57 study records.
            self._ingest_dossier_registers(record, pmcid, _dossier, verify_lock)

            accepted_here = 0
            new_ids: list[str] = []

            def _admit(item: dict, final: bool) -> list[str] | None:
                """Ground one item on each of its axes. Returns the failed gate
                checks when enforcement sends it back for its one retry."""
                nonlocal accepted_here
                item["pmcid"] = pmcid  # the paper is fixed by the caller, not the model
                # One claim may inform more than one axis \u2014 a sentence giving a
                # measured time course is both mechanistic and quantitative \u2014 so the
                # dossier tags rather than assigns. Each tag becomes its own
                # statement, because each axis's rating reads only its own bucket and
                # a claim absent from that bucket is invisible to it. The same span
                # under two axes is not a duplicate: dedup is per (axis, span).
                for _axis in self._axes_for(item):
                    _per_axis = dict(item)
                    _per_axis["consideration_key"] = _axis
                    _per_axis["_gate_final" if final else "_gate_collect"] = True
                    with verify_lock:
                        totals["proposed"] += 1
                        result = self._dispatch(
                            "add_grounded_statement", _per_axis, record, statements,
                            None, diagnostics,
                        )
                    if isinstance(result, dict) and result.get("gate_retry"):
                        return result["gate_retry"]
                    if isinstance(result, dict) and result.get("ok"):
                        accepted_here += 1
                        new_ids.append(result["statement_id"])
                return None

            sent_back: list[tuple[dict, list[str]]] = []
            for item in items:
                if cancel_check and cancel_check():
                    return
                if not isinstance(item, dict):
                    continue
                failed = _admit(item, final=False)
                if failed:
                    sent_back.append((item, failed))
            if sent_back:
                for item in self._retry_gate_failures(
                        record, sent_back, paragraphs, up, dn, pmcid, progress_cb):
                    _admit(item, final=True)
            self._recheck_stances(record, statements, new_ids, up, dn, pmcid,
                                  verify_lock, progress_cb)
            self._check_entailment(record, statements, new_ids, up, dn, pmcid,
                                   verify_lock, progress_cb)
            totals["accepted"] += accepted_here
            outcomes[pmcid] = "contributed" if accepted_here else "silent"
            if accepted_here:
                totals["papers_with_evidence"] += 1
            if progress_cb:
                progress_cb(
                    f"  {pmcid}: {len(paragraphs)} paragraph(s) read → "
                    f"{accepted_here}/{len(items)} statement(s) grounded."
                )

        # The process-global LLM limiter (concurrency + TPM) is the real throttle; this
        # pool just hands it enough work to saturate.
        # The configured worker count, not a hard-coded 8. The fingerprint has been
        # reporting EXTRACTION_WORKERS all along while this line ignored it, so a
        # stored run asserted a concurrency it had no way to honour. One worker is
        # also what makes the reference run meaningful: a difference between two
        # runs is then an order dependence rather than a race.
        workers = max(1, min(int(get_cap("EXTRACTION_WORKERS")), len(papers)))
        def _one_paper_guarded(pair):
            """One paper's failure costs that paper, not the run.

            pool.map re-raises the first exception, which aborted the whole
            assessment: a live run died on a Pydantic validation error from a
            single dossier after forty minutes of retrieval, discarding the
            fifty-nine papers that had already been read. Extraction failures
            INSIDE _one_paper were already handled; this catches the ones
            after it — building the registers, writing the record — which were
            not.

            Recorded in the failure ledger, so the run reports what it lost
            instead of reporting a clean result over a gap.
            """
            pmcid = pair[0] if pair else "?"
            try:
                return _one_paper(*pair)
            except Exception as exc:   # noqa: BLE001 — classified, not swallowed
                _ledger.record_failure(record, stage="full_paper_extraction",
                                       target=str(pmcid), exc=exc)
                log.exception("paper %s failed during extraction", pmcid)
                if progress_cb:
                    progress_cb(
                        f"  \u26a0 {pmcid}: failed while recording its evidence "
                        f"({type(exc).__name__}). The run continues; this paper "
                        f"contributed nothing and is counted as a failure."
                    )
                return None

        report_units = getattr(progress_cb, "units", None)   # the job's progress meter
        read = iter(range(1, len(papers) + 1))      # next() is atomic across the workers

        def _counted(pair):
            try:
                return _one_paper_guarded(pair)
            finally:
                if report_units:
                    report_units(next(read), len(papers))

        with _cf.ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(_counted, papers))

        record.prisma_counts["full_paper_statements"] = totals["accepted"]
        if progress_cb:
            progress_cb(
                f"Full-paper extraction complete: {totals['accepted']} statement(s) "
                f"grounded from {totals['papers_with_evidence']}/{len(papers)} paper(s) "
                f"({totals['proposed']} proposed"
                + (f", {totals['failed']} paper(s) failed" if totals["failed"] else "")
                + ")."
            )

        # Two conditional second reads, each on a population the first read DEFINED
        # rather than a fixed slice of the corpus. Neither runs on a paper the first
        # read already answered, so the added cost is proportional to what is still
        # unresolved.
        paras_by_pmcid = dict(papers)
        self._concordance_reread(
            record, paras_by_pmcid, outcomes, up, dn, _citations,
            progress_cb, cancel_check,
        )
        self._missed_pass(
            record, statements, paras_by_pmcid, outcomes, up, dn,
            _citations, progress_cb, cancel_check, diagnostics, verify_lock,
        )

        # The accounting the Handbook's PRISMA flow actually requires: every paper
        # read is in exactly one bucket. "Unaccounted" was the bucket nobody could
        # see — a paper that was read, yielded nothing, and left no trace saying so.
        record.prisma_counts["papers_read"] = len(papers)
        record.prisma_counts["papers_contributing"] = sum(
            1 for v in outcomes.values() if v == "contributed")
        record.prisma_counts["papers_nothing_found_confirmed"] = sum(
            1 for v in outcomes.values() if v == "nothing_found_confirmed")
        record.prisma_counts["papers_failed_unread"] = sum(
            1 for v in outcomes.values() if v == "failed")
        record.prisma_counts["papers_unaccounted"] = sum(
            1 for v in outcomes.values() if v == "silent"
        ) + max(0, len(papers) - len(outcomes))

    def _recorded_summary(self, record: EvaluationRecord, pmcid: str) -> str:
        """What the first read already has for one paper, for the re-read prompt.

        The second read is told what is on file so it spends its effort on the
        pairing and the nulls rather than re-deriving what is already grounded.
        """
        from .study_extractor import format_study_records
        mine = [r for r in record.study_records if r.pmcid == pmcid]
        return format_study_records(mine) if mine else ""

    @staticmethod
    def _both_arms(rec) -> bool:
        """Did this study record MEASURE both key events?

        Concordance is a statement about one experiment that observed both sides, so
        a record with one arm cannot carry it and re-reading its paper for
        concordance asks a question the data cannot answer.

        Measured is not the same as affected, which is what ``up_effect`` and
        ``dn_effect`` record. A study that measured the downstream event and found
        no change is evidence about this relationship — a negative result is a
        result — so a side counts as measured when it was affected OR carries any
        measurement of its own. A bare ``False`` with nothing beside it is
        indistinguishable from an event nobody looked at, and is not counted.
        """
        def _side(prefix: str) -> bool:
            if getattr(rec, f"{prefix}_effect", None):
                return True
            return any(getattr(rec, f"{prefix}_{f}", None)
                       for f in ("dose", "time", "incidence", "arm"))
        return _side("up") and _side("dn")

    def _concordance_reread(self, record, paras_by_pmcid, outcomes, up, dn,
                            citations, progress_cb, cancel_check) -> None:
        """Handbook A.3.2: pair the two arms, on the papers that measured both."""
        import concurrent.futures as _cf
        import threading as _threading

        from . import prompts

        population = sorted({
            r.pmcid for r in record.study_records
            if self._both_arms(r) and r.pmcid in paras_by_pmcid
        })
        record.prisma_counts["concordance_reread_papers"] = len(population)
        if not population:
            return
        if progress_cb:
            progress_cb(
                f"Concordance re-read on {len(population)} paper(s) that measured "
                f"both key events…"
            )
        lock = _threading.Lock()
        filled = {"fields": 0, "records": 0, "separate_experiments": 0}

        def _one(pmcid: str) -> None:
            if cancel_check and cancel_check():
                return
            body, truncated = self._render_paper(paras_by_pmcid[pmcid])
            prompt = prompts.build_concordance_reread_prompt(
                up=up, dn=dn, ker_id=record.ker_id, pmcid=pmcid, paper_body=body,
                truncated=truncated, citation=citations.get(pmcid),
                recorded=self._recorded_summary(record, pmcid),
            )
            try:
                response = gated_generate(
                    self._client, model=self._extraction_model, contents=prompt,
                    config=types.GenerateContentConfig(
                        max_output_tokens=16384,
                        response_mime_type="application/json",
                        system_instruction=prompts.CONCORDANCE_REREAD_SYSTEM,
                    ),
                    progress_cb=progress_cb, stage=f"concordance {pmcid}",
                )
                res = _salvage.parse_json_payload(
                    response.text, list_key="records",
                    finish_reason=_salvage.finish_reason_of(response))
                if res.kind != "clean":
                    _ledger.record_failure(
                        record, stage="concordance_reread", target=pmcid,
                        kind=("truncated" if res.kind == "truncated" else "unparseable"),
                        message=res.note)
            except Exception as exc:  # noqa: BLE001 — one paper must not fail the run
                _ledger.record_failure(record, stage="concordance_reread",
                                       target=pmcid, exc=exc)
                return
            with lock:
                n = self._merge_concordance(record, pmcid, (res.payload or {}))
                filled["fields"] += n["fields"]
                filled["records"] += n["records"]
                filled["separate_experiments"] += n["separate_experiments"]

        with _cf.ThreadPoolExecutor(max_workers=max(1, min(8, len(population)))) as pool:
            list(pool.map(_one, population))
        record.prisma_counts["concordance_fields_added"] = filled["fields"]
        record.prisma_counts["concordance_separate_experiments"] = (
            filled["separate_experiments"])
        if progress_cb:
            progress_cb(
                f"  Concordance re-read: {filled['fields']} measurement field(s) "
                f"filled across {filled['records']} record(s); "
                f"{filled['separate_experiments']} paper(s) measured the two events "
                f"in separate experiments."
            )

    _PAIRED_FIELDS = ("up_dose", "dn_dose", "up_time", "dn_time",
                      "up_incidence", "dn_incidence")

    def _merge_concordance(self, record, pmcid: str, payload: dict) -> dict:
        """Fill NULL measurement fields of this paper's records from the re-read.

        A value the first read verified is never overwritten: two reads of the same
        text disagreeing is a signal to keep the first, not to take the latest. Only
        nulls are filled, and only with a span that verifies — so the re-read can
        add evidence but cannot silently revise it.
        """
        from .study_extractor import _pin_pmcid, _verify_span
        out = {"fields": 0, "records": 0, "separate_experiments": 0}
        mine = [r for r in record.study_records if r.pmcid == pmcid]
        if not mine:
            return out
        for row in (payload.get("records") or []):
            if not isinstance(row, dict):
                continue
            _pin_pmcid(row, pmcid)
            if row.get("same_experiment") is False:
                out["separate_experiments"] += 1
            species = str(row.get("species", "") or "").strip().lower()
            target = next(
                (r for r in mine if (r.species or "").strip().lower() == species),
                mine[0] if len(mine) == 1 else None)
            if target is None:
                continue
            touched = False
            for field in self._PAIRED_FIELDS:
                if getattr(target, field, None) is not None:
                    continue            # verified by the first read; keep it
                value, span = _verify_span(row.get(field), self._ps)
                if value is None:
                    continue
                setattr(target, field, value)
                setattr(target, f"{field}_span", span)
                out["fields"] += 1
                touched = True
            for field in ("dose_concordance", "temporal_concordance",
                          "incidence_concordance"):
                text = str(row.get(field, "") or "").strip()
                if text and hasattr(target, field) and not getattr(target, field):
                    setattr(target, field, text)
                    touched = True
            if touched:
                out["records"] += 1
        return out

    def _missed_pass(self, record, statements, paras_by_pmcid, outcomes, up, dn,
                     citations, progress_cb, cancel_check, diagnostics,
                     verify_lock) -> None:
        """Handbook C.3: re-read the papers the first pass proposed nothing from.

        The outcome that matters most here is the NEGATIVE one. A paper confirmed to
        carry nothing is a counted paper; a paper that merely yielded nothing is an
        absence indistinguishable from a paper nobody read properly, and the 20-run
        study could not tell the two apart for any of its silent papers.
        """
        import concurrent.futures as _cf

        from . import prompts

        population = sorted(p for p, v in outcomes.items() if v == "silent")
        record.prisma_counts["missed_pass_papers"] = len(population)
        if not population:
            return
        if progress_cb:
            progress_cb(
                f"Second read of {len(population)} paper(s) that yielded nothing…"
            )
        tally = {"recovered": 0, "confirmed": 0, "statements": 0}

        def _one(pmcid: str) -> None:
            if cancel_check and cancel_check():
                return
            body, truncated = self._render_paper(paras_by_pmcid[pmcid])
            prompt = prompts.build_missed_pass_prompt(
                up=up, dn=dn, ker_id=record.ker_id,
                pmcid=pmcid, paper_body=body, truncated=truncated,
                citation=citations.get(pmcid),
            )
            try:
                response = gated_generate(
                    self._client, model=self._extraction_model, contents=prompt,
                    config=types.GenerateContentConfig(
                        max_output_tokens=16384,
                        response_mime_type="application/json",
                        system_instruction=prompts.MISSED_PASS_SYSTEM,
                    ),
                    progress_cb=progress_cb, stage=f"missed-pass {pmcid}",
                )
                res = _salvage.parse_json_payload(
                    response.text, list_key="statements",
                    finish_reason=_salvage.finish_reason_of(response))
                if res.kind != "clean":
                    _ledger.record_failure(
                        record, stage="missed_pass", target=pmcid,
                        kind=("truncated" if res.kind == "truncated" else "unparseable"),
                        message=res.note)
            except Exception as exc:  # noqa: BLE001
                _ledger.record_failure(record, stage="missed_pass", target=pmcid,
                                       exc=exc)
                return
            payload = res.payload or {}
            items = [i for i in (payload.get("statements") or []) if isinstance(i, dict)]
            accepted = 0
            new_ids: list[str] = []
            for item in items:
                item["pmcid"] = pmcid
                for axis in self._axes_for(item):
                    per_axis = dict(item)
                    per_axis["consideration_key"] = axis
                    # The second read is itself the retry: a failure is final.
                    per_axis["_gate_final"] = True
                    with verify_lock:
                        result = self._dispatch("add_grounded_statement", per_axis,
                                                record, statements, None, diagnostics)
                    if isinstance(result, dict) and result.get("ok"):
                        accepted += 1
                        new_ids.append(result["statement_id"])
            self._recheck_stances(record, statements, new_ids, up, dn, pmcid,
                                  verify_lock, None)
            self._check_entailment(record, statements, new_ids, up, dn, pmcid,
                                   verify_lock, None)
            with verify_lock:
                if accepted:
                    outcomes[pmcid] = "contributed"
                    tally["recovered"] += 1
                    tally["statements"] += accepted
                elif payload.get("nothing_found_confirmed") and not items:
                    # The explicit negative, taken at face value ONLY when the model
                    # also proposed nothing — a reply claiming both is incoherent and
                    # is left unaccounted rather than resolved by preference.
                    outcomes[pmcid] = "nothing_found_confirmed"
                    tally["confirmed"] += 1
                    for cov in record.section_coverage:
                        if cov.pmcid == pmcid:
                            cov.carries_no_evidence = True
                            cov.nothing_found_confirmed = True
                            cov.nothing_found_reason = str(payload.get("why", "") or "")

        with _cf.ThreadPoolExecutor(max_workers=max(1, min(8, len(population)))) as pool:
            list(pool.map(_one, population))
        record.prisma_counts["missed_pass_recovered"] = tally["recovered"]
        record.prisma_counts["missed_pass_statements"] = tally["statements"]
        record.prisma_counts["missed_pass_confirmed_empty"] = tally["confirmed"]
        if progress_cb:
            progress_cb(
                f"  Second read: {tally['recovered']} paper(s) recovered "
                f"({tally['statements']} statement(s)); {tally['confirmed']} "
                f"confirmed to carry no evidence for this KER."
            )

    def _sharded_gather(
        self, record: EvaluationRecord, statements: list[GroundedStatement],
        progress_cb, cancel_check, diagnostics: GroundingDiagnosticsSession | None,
        target_per_key: int, n_shards: int,
    ) -> None:
        """Parallel evidence gather: split the full-text corpus into ``n_shards``
        by ranked pmcid (whole papers, round-robin), run an independent gather agent
        per shard concurrently (each gated by the global LLM limiter), then merge
        the accepted statements deterministically with dedup. Grounding counters are
        summed onto ``self`` for PRISMA. Reference semantics: the merged accepted set
        is a superset-or-equal of any single shard's; it approximates the single-agent
        walk because each paper is grounded in exactly one shard."""
        import concurrent.futures as _cf
        from math import ceil
        from backend.retrieval.passage_store import PassageStore

        paras = list(self._ps._paragraphs)
        ranked = list(record.pmcids_retrieved)
        seen = set(ranked)
        for p in paras:  # include any indexed pmcids missing from the ranked list
            if p.pmcid not in seen:
                seen.add(p.pmcid)
                ranked.append(p.pmcid)
        groups: list[list[str]] = [[] for _ in range(n_shards)]
        for idx, pm in enumerate(ranked):
            groups[idx % n_shards].append(pm)
        groups = [g for g in groups if g]
        if len(groups) <= 1:  # nothing to parallelise
            self._gather(record, statements, progress_cb, cancel_check, diagnostics, target_per_key)
            return
        per_target = max(1, ceil(target_per_key / len(groups)))
        if progress_cb:
            progress_cb(
                f"  Sharded gather: {len(ranked)} paper(s) across {len(groups)} parallel "
                f"agent(s); target {per_target} supporting/axis/shard."
            )

        def _run(shard_i: int, pmcids: list[str]):
            pmset = set(pmcids)
            shard_paras = [p for p in paras if p.pmcid in pmset]
            sub = KERAssessor(
                self._api_key, PassageStore(shard_paras),
                extraction_model=self._extraction_model, verdict_model=self._verdict_model,
                client=self._client, paper_store=self._paper_store,
            )
            shard_rec = record.model_copy(update={"statements": []})
            shard_stmts: list[GroundedStatement] = []
            def _pcb(msg: str) -> None:
                if progress_cb:
                    progress_cb(f"  [shard {shard_i + 1}] {str(msg).strip()}")
            sub._gather(shard_rec, shard_stmts, _pcb if progress_cb else None,
                        cancel_check, None, per_target)
            return sub, shard_stmts

        results: list = [None] * len(groups)
        with _cf.ThreadPoolExecutor(max_workers=len(groups)) as ex:
            futs = {ex.submit(_run, i, g): i for i, g in enumerate(groups)}
            for fut in _cf.as_completed(futs):
                results[futs[fut]] = fut.result()

        added = 0
        for sub, shard_stmts in results:  # deterministic: merge in shard order
            for st in shard_stmts:
                if not any(self._statements_duplicate(st, ex) for ex in statements):
                    statements.append(st)
                    record.statements.append(st)
                    added += 1
            self._candidate_count += sub._candidate_count
            self._duplicate_skipped += getattr(sub, "_duplicate_skipped", 0)
            self._reanchored += sub._reanchored
            self._reject_quote_not_found += sub._reject_quote_not_found
            self._reject_paragraph_not_found += sub._reject_paragraph_not_found
            for _p, _n in sub._quote_failures.items():
                self._quote_failures[_p] = self._quote_failures.get(_p, 0) + _n
            self._retrieval_log.extend(sub._retrieval_log)
        if progress_cb:
            progress_cb(f"  Merged {added} unique statement(s) from {len(groups)} shard(s).")

    @staticmethod
    def _statements_duplicate(a: GroundedStatement, b: GroundedStatement) -> bool:
        """Dedup rule (keep first): duplicates iff SAME pmcid AND
        (same consideration_key AND overlapping span in the same paragraph) OR
        (near-identical normalised claim). Statements from different papers are
        NEVER merged away."""
        pa = a.span.pmcid if a.span else None
        pb = b.span.pmcid if b.span else None
        if pa is None or pb is None or pa != pb:
            return False
        na = " ".join((a.claim or "").lower().split())
        nb = " ".join((b.claim or "").lower().split())
        if na and na == nb:
            return True
        if (a.consideration_key == b.consideration_key and a.span and b.span
                and a.span.paragraph_index == b.span.paragraph_index
                and a.span.char_start < b.span.char_end
                and b.span.char_start < a.span.char_end):
            return True
        return False

    # ── F4: floor-axis coverage guarantee ────────────────────────────────
    _FLOOR_AXES = ("empirical_support", "quantitative_understanding")

    def _ensure_floor_axes(self, record, statements, progress_cb, cancel_check,
                           diagnostics=None) -> None:
        """Run a dedicated focused retrieval pass for each floor axis the main
        gather left with NO statements (F4). Empirical support and quantitative
        understanding live mostly in Methods/Results text the biological-plausibility
        search may skip; without this, an early no-tool-call / stall termination
        silently leaves them unrated."""
        for axis in self._FLOOR_AXES:
            if cancel_check and cancel_check():
                return
            if any(s.consideration_key == axis for s in statements):
                continue
            if progress_cb:
                progress_cb(
                    f"  F4: no {axis} evidence gathered — running a dedicated "
                    f"{axis} retrieval pass before leaving the axis unrated…"
                )
            before = len(statements)
            self._focused_axis_gather(record, statements, axis, progress_cb,
                                      cancel_check, diagnostics)
            if progress_cb:
                added = len(statements) - before
                progress_cb(
                    f"  F4: {axis} pass added {added} statement(s)."
                    if added else
                    f"  F4: {axis} pass found no evidence in the indexed literature "
                    f"(Not Specified is evidence-based)."
                )

    def _gen(self, history, tool_config, progress_cb=None):
        """Single extraction-model call. Retry policy is the limiter's."""
        return gated_generate(
            self._client, model=self._extraction_model, contents=history,
            config=types.GenerateContentConfig(
                tools=self._tools, tool_config=tool_config,
                system_instruction=_SYSTEM_INSTRUCTION,
            ),
            progress_cb=progress_cb,
            stage="focused axis gather",
        )

    def _focused_axis_gather(self, record, statements, axis, progress_cb,
                             cancel_check, diagnostics=None) -> None:
        """Bounded, single-axis evidence gather used to guarantee a retrieval
        attempt on a floor axis (F4). Same tools / quote-verification as the main
        gather; concludes on no tool calls, a 2-iteration stall, or a small budget.

        Wrapper only: it pins ``_current_axis`` for the duration so every retrieval
        issued inside the sweep is attributed to this axis even when the model
        omits ``consideration_key``, and unpins it on every exit path.
        """
        self._current_axis = axis
        try:
            self._focused_axis_gather_body(
                record, statements, axis, progress_cb, cancel_check, diagnostics,
            )
        finally:
            self._current_axis = None

    def _focused_axis_gather_body(self, record, statements, axis, progress_cb,
                                  cancel_check, diagnostics=None) -> None:
        budget = max(2, min(get_cap("MAX_ITER"), 6))
        history = [types.Content(role="user", parts=[types.Part(
            text=self._build_focused_axis_context(record, axis))])]
        tool_config = types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(
                mode="ANY", allowed_function_names=["retrieve_passages", "add_grounded_statement"],
            )
        )
        stall = 0
        prev_total = len(statements)
        nudged = False
        for _ in range(budget):
            if cancel_check and cancel_check():
                return
            response = self._gen(history, tool_config, progress_cb=progress_cb)
            if not response.candidates:
                return
            candidate = response.candidates[0]
            parts = candidate.content.parts if candidate.content and candidate.content.parts else []
            history.append(types.Content(role="model", parts=parts))
            fn_calls = [p for p in parts if p.function_call is not None]
            if not fn_calls:
                # One re-prompt before abandoning the axis (see _gather).
                if not nudged:
                    nudged = True
                    history.append(types.Content(role="user", parts=[
                        types.Part(text=_TOOL_CALL_NUDGE)]))
                    continue
                return
            fn_responses = []
            for part in fn_calls:
                fc = part.function_call
                result = self._dispatch(fc.name, dict(fc.args), record, statements,
                                        progress_cb, diagnostics)
                fn_responses.append(types.Part(function_response=types.FunctionResponse(
                    name=fc.name, response={"result": result})))
            history.append(types.Content(role="user", parts=fn_responses))
            if len(statements) == prev_total:
                stall += 1
                if stall >= 2:
                    return
            else:
                stall = 0
            prev_total = len(statements)

    def _build_focused_axis_context(self, record, axis) -> str:
        up, dn = record.upstream_ke.title, record.downstream_ke.title
        hints = {
            "empirical_support": (
                "OBSERVED concordance between the two KEs in a study: dose-response "
                "(upstream KE affected at doses ≤ those affecting the downstream KE), "
                "temporal sequence (upstream change precedes downstream), incidence, and "
                "in-vivo / in-vitro measurements where modulating the upstream KE changed "
                "the downstream KE"),
            "quantitative_understanding": (
                "quantitative / predictive detail: response-response relationship form, "
                "thresholds, time-scale / kinetics, rate constants, and feedback-loop "
                "dynamics linking the upstream KE to the downstream KE"),
        }[axis]
        label = {
            "empirical_support": "Empirical Support",
            "quantitative_understanding": "Quantitative Understanding",
        }[axis]
        return (
            self._build_context(record)
            + "\n\n---\n"
            f"## FOCUSED RETRIEVAL PASS — {label} ONLY\n"
            f"The main evidence gather concluded with NO statements on the "
            f"'{axis}' axis for this KER ({up} → {dn}). Before this axis is left "
            f"unrated, make a genuine, thorough attempt NOW:\n"
            f"  1. Call retrieve_passages with several targeted queries for: {hints}.\n"
            f"  2. Call add_grounded_statement (with its stance) for EVERY "
            f"relevant passage found, each with consideration_key='{axis}'.\n"
            f"Stay strictly on-mechanism and within this KER's causal direction. If the "
            f"indexed literature genuinely contains no such evidence, emit no tool calls "
            f"to conclude — a Not-Specified outcome is then evidence-based, not an "
            f"artifact of stopping early.\n"
        )

    def _dispatch(
        self, name: str, inp: dict,
        record: EvaluationRecord,
        statements: list[GroundedStatement],
        progress_cb,
        diagnostics: GroundingDiagnosticsSession | None = None,
    ) -> Any:
        if name == "retrieve_passages":
            return self._tool_retrieve(inp)
        if name == "add_grounded_statement":
            return self._tool_add_statement(inp, record, statements, progress_cb, diagnostics)
        return {"error": f"Unknown tool: {name}"}

    def _tool_retrieve(self, inp: dict) -> dict:
        """Return ranked passages with their FULL paragraph text.

        This used to send ``text[:400]``, which routinely cut off the sentence holding
        the dose, incidence or time point — the model could rank a paragraph highly and
        still never see the number in it. Paragraphs are the retrieval unit and are
        short; only pathological units (large tables) hit ``_MAX_PASSAGE_CHARS``, and
        those are flagged ``truncated`` so the model knows the tail is missing.
        """
        query = str(inp.get("query", ""))
        intent = str(inp.get("intent", "") or "").strip().lower()
        if intent not in ("supporting", "counter", "either"):
            intent = "undeclared"
        axis = str(inp.get("consideration_key", "") or "").strip() or self._current_axis
        passages = self._ps.retrieve(query, top_k=int(inp.get("top_k", 8)))
        self._retrieval_log.append({
            "query": query[:300],
            "intent": intent,
            "consideration_key": axis,
            "n_results": len(passages),
        })
        out = []
        for p in passages:
            text = p.paragraph.text
            truncated = len(text) > _MAX_PASSAGE_CHARS
            entry = {
                "pmcid": p.span.pmcid,
                "section_xpath": p.span.section_xpath,
                "paragraph_index": p.span.paragraph_index,
                "score": round(p.hybrid_score, 3),
                "text": text[:_MAX_PASSAGE_CHARS],
                "quote": p.quote,
                "char_start": p.span.char_start,
                "char_end": p.span.char_end,
            }
            if truncated:
                entry["truncated"] = True
                entry["full_length_chars"] = len(text)
            out.append(entry)
        return {"passages": out}

    def _tool_add_statement(
        self, inp: dict, record: EvaluationRecord,
        statements: list[GroundedStatement], progress_cb,
        diagnostics: GroundingDiagnosticsSession | None = None,
    ) -> dict:
        self._candidate_count += 1
        key = str(inp.get("consideration_key", ""))
        stance_fields = _read_stance(inp)
        if isinstance(stance_fields, str):
            return {"error": stance_fields}
        stance = stance_fields["stance"]
        supporting = stance is Stance.SUPPORTS
        existing = [s for s in statements if s.consideration_key == key and s.stance is stance]
        cap = get_cap("MAX_STMTS_PER_KEY")
        # The cap is NOT applied here any more. It is a prompt budget, not a rule
        # about which claims are evidence, and applying it at admission inside an
        # 8-thread pool meant the surviving evidence was chosen by HTTP completion
        # order — 1,971 of 4,620 proposed statements (42.7%) across the 20-run study
        # never reached any prompt, only 9 of them for a failed span check. Anything
        # that verifies is admitted; backend.assessment.statement_selection decides
        # afterwards, deterministically, what the ratings read.
        #
        # A runaway guard remains, well above any plausible evidence set, because an
        # unbounded tool loop is a different failure from a cap.
        if len(existing) >= _ADMISSION_CEILING:
            return {"error": (
                f"Admission ceiling reached ({_ADMISSION_CEILING} {_STANCE_SIGN[stance.value]} "
                f"statements for {key}). This is a runaway guard, not the evidence cap."
            )}

        pmcid = str(inp["pmcid"])
        para_idx = int(inp["paragraph_index"])
        # Two span vocabularies are accepted. SENTENCE is the contract for new
        # extraction: the model names a sentence range and the server reconstructs
        # the quote from the offsets it computed at chunk time, so there is no
        # transcription step to disagree about. CHAR is retained for the gather
        # tool, for statement-bank reuse and for any caller supplying quote text.
        _sent_start = inp.get("sentence_start")
        _uses_sentences = _sent_start is not None and str(_sent_start) != ""
        quote = "" if _uses_sentences else str(inp.get("verbatim_quote") or "")

        candidates = [
            p for p in self._ps._paragraphs
            if p.pmcid == pmcid and p.paragraph_index == para_idx
        ]
        if not candidates:
            self._reject_paragraph_not_found += 1
            self._quote_failures[pmcid] = self._quote_failures.get(pmcid, 0) + 1
            reason = f"Paragraph {pmcid} paragraph {para_idx} not in index"
            if diagnostics:
                diagnostics.log_validation_step("paragraph_found", False, reason)
                diagnostics.log_final_decision(False, reason, inp)
            if progress_cb:
                progress_cb(f"  ✗ REJECT: {pmcid} paragraph {para_idx} not in index")
            return {"error": "Paragraph not found — statement rejected (no verified span)."}

        if diagnostics:
            diagnostics.log_validation_step("paragraph_found", True, f"Found {pmcid} paragraph {para_idx}")

        if _uses_sentences:
            # The server resolves the address; nothing the model typed is parsed as
            # text. An out-of-range index is the sentence-vocabulary equivalent of a
            # quote that could not be found, and is rejected the same way.
            try:
                _s0 = int(_sent_start)
                _s1 = int(inp.get("sentence_end", _s0))
            except (TypeError, ValueError):
                _s0, _s1 = -1, -1
            offsets = candidates[0].sentence_span(_s0, _s1)
            if offsets is None:
                self._reject_quote_not_found += 1
                self._quote_failures[pmcid] = self._quote_failures.get(pmcid, 0) + 1
                _n = len(getattr(candidates[0], "sentence_offsets", []) or [])
                reason = (f"Sentence range s{_s0}-s{_s1} out of range in {pmcid} "
                          f"paragraph {para_idx} (paragraph has {_n} sentence(s))")
                if diagnostics:
                    diagnostics.log_validation_step("sentence_in_range", False, reason)
                    diagnostics.log_final_decision(False, reason, inp)
                if progress_cb:
                    progress_cb(f"  ✗ REJECT: {reason}")
                return {"error": f"{reason} — statement rejected (no verified span)."}
            if diagnostics:
                diagnostics.log_validation_step(
                    "sentence_in_range", True, f"Resolved s{_s0}-s{_s1} to {offsets}")
        else:
            # Try to find the quote in the paragraph
            offsets = candidates[0].span_for_quote(quote)
        if offsets is None:
            self._reject_quote_not_found += 1
            self._quote_failures[pmcid] = self._quote_failures.get(pmcid, 0) + 1
            reason = f"Quote not found verbatim in {pmcid} paragraph {para_idx}: '{quote[:80]}'"
            if diagnostics:
                diagnostics.log_validation_step("quote_found", False, reason,
                    expected=f"verbatim substring of '{candidates[0].text[:80]}...'",
                    actual=f"'{quote}'")
                diagnostics.log_final_decision(False, reason, inp)
            if progress_cb:
                progress_cb(f"  ✗ REJECT: quote not found verbatim in {pmcid} paragraph {para_idx}")
            return {"error": f"Quote not found verbatim in {pmcid} paragraph {para_idx} — statement rejected."}

        if diagnostics:
            diagnostics.log_validation_step("quote_found", True, f"Span [{offsets[0]}:{offsets[1]}]")

        # Store the REAL source substring, never the model's wording. This keeps the
        # no-quote-without-span invariant exact across every grounding tier — including
        # the fuzzy re-anchoring tier, where the model's quote was only a near-miss.
        true_quote = candidates[0].text[offsets[0]:offsets[1]]
        if not _uses_sentences and true_quote != quote:
            self._reanchored += 1
            if progress_cb:
                progress_cb(f"  ↪ re-anchored quote to verbatim source in {pmcid} paragraph {para_idx}")

        # Widen the verified span to its sentence boundaries BEFORE the duplicate
        # check. Two extractions quoting overlapping parts of one sentence used to
        # produce two statements with different offsets and so escaped dedup
        # entirely; canonicalising first makes them the same span, which is what
        # makes the check mean "the same evidence" rather than "the same trim".
        _para_text = candidates[0].text
        _c_start, _c_end, _c_quote = _canon.canonicalise_quote(
            _para_text, offsets[0], offsets[1])

        # Dedup: don't re-add a statement already present (e.g. a reused bank seed)
        # for the same consideration + canonical span.
        for existing_s in statements:
            if (
                existing_s.consideration_key == key
                and existing_s.span
                and existing_s.span.pmcid == pmcid
                and existing_s.span.paragraph_index == para_idx
                and existing_s.span.char_start == _c_start
                and existing_s.span.char_end == _c_end
            ):
                self._duplicate_skipped += 1
                if existing_s.id in self._dossier_statement_ids:
                    # Proposed by a pass that ran AFTER the dossier, on a span the
                    # dossier had already grounded (R-18 measurement).
                    self._gather_dupes_of_dossier += 1
                if diagnostics:
                    diagnostics.log_final_decision(
                        False, "Duplicate canonical span already in the pool", inp)
                return {"ok": True, "statement_id": existing_s.id,
                        "note": "Already in the evidence pool (duplicate skipped)."}

        span = PassageSpan(
            pmcid=pmcid,
            section_xpath=str(inp["section_xpath"]),
            paragraph_index=para_idx,
            char_start=_c_start,
            char_end=_c_end,
            verbatim_quote=_c_quote,
            model_quote=(true_quote if (_c_quote != true_quote and not _uses_sentences)
                         else None),
            segmenter=_canon.segmenter_version(),
            sentence_start=(_s0 if _uses_sentences else None),
            sentence_end=(_s1 if _uses_sentences else None),
            span_vocabulary=("sentence" if _uses_sentences else "char"),
        )
        # The deterministic gate (statement_gate). Failures are recorded on the
        # statement and logged; they stop it only when enforcement is switched on.
        _key_text = str(inp.get("key_text") or "").strip() or None
        _is_table = getattr(candidates[0], "unit_kind", "paragraph") != "paragraph"
        _table_ref = inp.get("table_cell") if isinstance(inp.get("table_cell"), dict) else None
        _gate = _gate_mod.check_statement(
            str(inp["claim"]), _c_quote, key_text=_key_text,
            table_ref=_table_ref, is_table=_is_table, row_text=_c_quote,
            table_texts=([p.text for p in self._ps._paragraphs
                          if p.pmcid == pmcid and p.unit_kind == "table"
                          and p.section_xpath == candidates[0].section_xpath]
                         if _is_table else ()))
        if _gate:
            log.info("statement gate: %s %s s%s failed %s", pmcid, para_idx,
                     span.sentence_start, ",".join(_gate))
            if _gate_mod.blocks(_gate):
                _gk = (pmcid, para_idx, span.sentence_start, key)
                if inp.get("_gate_collect"):
                    return {"error": "gate", "gate_retry": _gate}
                if inp.get("_gate_final") or _gk in self._gate_tried:
                    self._gate_rejected.add(_gk[:3])
                    return {"error": "Statement rejected: " + ", ".join(_gate) + "."}
                self._gate_tried.add(_gk)
                return {"error": (
                    "Statement not admitted, one retry: " + ", ".join(_gate) + ". "
                    "Choose the single sentence that carries the value, keep the claim "
                    "to 25 words, and call add_grounded_statement again.")}
        from backend.assessment import paper_design as _pd
        from backend.assessment.source_stamp import stamp_statement
        _meta = next((m for m in (record.articles_metadata or []) if m.get("pmcid") == pmcid), None)
        # The design of the source paper is read from its shared record, assigned
        # once per paper; the extraction no longer classifies it per statement.
        _design = _pd.compact(self._paper_design_for(record, pmcid))
        _override = self._system_override(inp, pmcid, _design)
        stmt = GroundedStatement(
            id=str(uuid.uuid4()),
            evaluation_id=record.id,
            consideration_key=str(inp["consideration_key"]),
            claim=str(inp["claim"]),
            ke_end=_ke_end(inp.get("ke_end")),
            span=span,
            study_design_tier=int(inp.get("study_design_tier", 3)),
            study_type=_pd.display(_design),
            paper_design=_design,
            status=StatementStatus.PENDING,
            gate=_gate,
            table_ref=(({k: str(_table_ref[k]) for k in _TABLE_CELL_KEYS})
                       if _is_table and _table_ref
                       and all(_table_ref.get(k) for k in _TABLE_CELL_KEYS) else None),
            **_override,
            **stance_fields,
        )
        # Located server-side; display metadata, no part of span identity.
        _loc = _gate_mod.locate_key(stmt.span.verbatim_quote, _key_text)
        if _loc:
            stmt.key_text = stmt.span.verbatim_quote[_loc[0]:_loc[1]]
            stmt.key_start, stmt.key_end = _loc
        stamp_statement(stmt, licence=(_meta or {}).get("licence"),
                        licence_url=(_meta or {}).get("licence_url"),
                        paragraph_text=_para_text)
        statements.append(stmt)
        record.statements.append(stmt)
        if diagnostics:
            diagnostics.log_final_decision(True, "All validations passed", {
                "claim": stmt.claim,
                "pmcid": pmcid,
                "para_idx": para_idx,
            })
        if progress_cb:
            sign = _STANCE_SIGN[stmt.stance.value]
            progress_cb(f"  [{sign}] {stmt.consideration_key}")
        # The gather agent still needs to know when a bucket has enough to move on —
        # that is what the cap is for. It is advice now, delivered AFTER the
        # statement has been admitted, rather than a refusal that discarded it.
        if len(existing) + 1 >= cap:
            return {"statement_id": stmt.id, "ok": True, "note": (
                f"Admitted. This axis now holds {len(existing) + 1} "
                f"{stance.value} statement(s), at or above "
                f"the per-axis prompt budget of {cap} — move to another consideration. "
                f"Further statements here are still admitted and kept, but may not fit "
                f"the rating prompt."
            )}
        return {"statement_id": stmt.id, "ok": True}

    # ── study design of a paper (statement engine P4) ────────────────────────

    def _paper_design_for(self, record, pmcid: str, paragraphs: list | None = None,
                          progress_cb=None) -> dict | None:
        """The shared design record of one paper, assigned on first use.

        Read from the ``paper`` table; assigned (metadata, cues, at most one model
        call) and stored when the paper has none. Nothing is stored when the model
        call fails, so a later run tries again. ``None`` without a store.
        """
        if self._paper_store is None:
            return None
        with self._designs_lock:
            if pmcid in self._designs:
                return self._designs[pmcid]
        row = self._paper_store.get_paper(pmcid)
        if row is None:
            from backend.assessment import paper_design as pd
            paras = paragraphs or [p for p in self._ps._paragraphs if p.pmcid == pmcid]
            meta = next((m for m in (record.articles_metadata or [])
                         if m.get("pmcid") == pmcid), None) or {}

            def _call(prompt: str) -> dict:
                response = gated_generate(
                    self._client, model=self._extraction_model, contents=prompt,
                    config=types.GenerateContentConfig(
                        max_output_tokens=1024,
                        response_mime_type="application/json",
                        response_schema=pd.RESPONSE_SCHEMA,
                        system_instruction=pd.DESIGN_SYSTEM_PROMPT,
                    ),
                    progress_cb=progress_cb, stage=f"study design {pmcid}")
                return _salvage.parse_json_payload(response.text).payload or {}

            try:
                row = pd.assign_design(
                    pmcid=pmcid, pub_types=meta.get("pub_types"), paragraphs=paras,
                    call_model=_call, pmid=meta.get("pmid"), doi=meta.get("doi"))
                self._paper_store.save_paper(row)
                row = self._paper_store.get_paper(pmcid)
            except Exception as exc:  # noqa: BLE001 - a design failure must not stop a run
                _ledger.record_failure(record, stage="study_design", target=pmcid, exc=exc)
                log.warning("Study design not assigned for %s: %s", pmcid, exc)
                return None
        with self._designs_lock:
            self._designs[pmcid] = row
        return row

    def _system_override(self, inp: dict, pmcid: str, design: dict | None) -> dict:
        """A statement's own system, only when its quoted sentence is in the paper
        and the system differs from the paper's. Anything else is dropped."""
        from backend.assessment import paper_design as pd
        code = str(inp.get("system_override") or "").strip().upper()
        quote = str(inp.get("system_override_quote") or "")
        if code not in pd.SYSTEMS or code == (design or {}).get("system"):
            return {}
        paras = [p for p in self._ps._paragraphs if p.pmcid == pmcid]
        if pd.locate_quote(quote, paras) is None:
            return {}
        return {"system_override": code, "system_override_quote": " ".join(quote.split())}

    # ── helpers ───────────────────────────────────────────────────────────────

    def _build_context(self, record: EvaluationRecord) -> str:
        ker = record.ker_structure
        up, dn = record.upstream_ke, record.downstream_ke
        # No statement-bank block. The extraction model is not told what earlier
        # assessments concluded, and is not asked to avoid re-deriving it: a pass
        # that is shown last run's statements cannot be used to check this run
        # against them (R-17). Reuse happens after extraction, in _merge_bank_seeds.
        return (
            f"## KER BEING ASSESSED: {ker.id}\n\n"
            f"### Upstream Key Event (CAUSE)\n"
            f"ID: {up.id} | Title: {up.title}\n\n"
            f"### Downstream Key Event (EFFECT)\n"
            f"ID: {dn.id} | Title: {dn.title}\n\n"
            "---\n"
            "## SCOPE CONSTRAINT — READ CAREFULLY\n"
            "You are assessing ONLY the direct causal link between the upstream KE and the "
            "downstream KE listed above. Do NOT assess:\n"
            "  - What happens downstream of the downstream KE in any AOP\n"
            "  - Adverse outcomes beyond the downstream KE\n"
            "  - The full AOP pathway or any other KER\n"
            "A KER is a reusable module. Assess it in isolation.\n\n"
            "---\n"
            "## WORKFLOW — EVIDENCE GATHERING ONLY\n\n"
            "Your job is to gather grounded evidence for the THREE rated KER axes "
            "(OECD AOP Developers' Handbook §3G-i, §3G-ii, §3I). You do NOT assign "
            "ratings — a separate qualitative reasoning pass does that after you finish.\n\n"
            "  Axes: biological_plausibility, empirical_support, quantitative_understanding\n"
            "  (Essentiality is NOT a KER-page topic — Handbook §4B places it at the AOP level.)\n"
            "  biological_plausibility = mechanistic rationale the upstream KE CAN cause the downstream KE;\n"
            "  empirical_support = OBSERVED dose/temporal/incidence concordance between the two KEs in a study\n"
            "    (in-vivo/in-vitro measurements of the link go HERE, not in biological_plausibility);\n"
            "  quantitative_understanding = response-response form, time-scale, thresholds, feedback dynamics.\n\n"
            "ON-MECHANISM: ground a passage as SUPPORT when it concerns the upstream KE's OWN\n"
            "mechanism acting on the downstream KE. A blocker, antagonist or inhibitor of the upstream\n"
            "event that prevents the downstream change SUPPORTS the link (a rescue experiment); one that\n"
            "leaves the downstream change in place is read for what happened downstream. A passage\n"
            "acting through a DIFFERENT molecular node is context, or a modulating factor.\n\n"
            + prompts.STANCE_RULES + "\n"
            + prompts.CLAIM_RULES + "\n"
            "For EACH axis, call retrieve_passages with targeted queries about the "
            "DIRECT link between the two KEs, then call add_grounded_statement for every "
            "relevant passage, each with its stance (supports, contradicts or context).\n\n"
            "GATHER THOROUGHLY — do NOT stop at one statement per axis. Aim to add as "
            "many well-grounded statements as the evidence supports for each axis, drawn "
            "from as MANY DISTINCT papers as possible (vary your retrieve_passages queries "
            "to surface different papers). Broad coverage across the indexed literature is "
            "the goal; a single statement per axis is far too thin.\n\n"
            "COUNTER-EVIDENCE (sought and reported when available):\n"
            "  For EACH of the 3 rated axes, actively SEARCH for\n"
            "  counter-evidence (stance=contradicts) and add it when it exists. Try queries like:\n"
            "    '[downstream KE] NOT caused by [upstream KE]'\n"
            "    '[upstream KE] anti-inflammatory OR inhibit'\n"
            "    'criticism OR limitation OR conflicting [upstream KE] [downstream KE]'\n"
            "  Counter-evidence is surfaced in each consideration's uncertainties\n"
            "  (Phillips & Goodman 2004). The system does NOT withhold a rating solely\n"
            "  because no counter-evidence was found — absence of contradiction is noted,\n"
            "  not penalised. If genuine counter-evidence exists, you must report it.\n\n"
            "STUDY DESIGN: the design of each source paper is recorded once, separately, from\n"
            "  its Methods; you do not classify it. Add system_override (with the exact sentence in\n"
            "  system_override_quote) only when a paper mixes systems and THIS passage reports a\n"
            "  different one from the paper's own.\n"
            "  REVIEW PRECEDENCE: when reviews are INCLUDED in the pub-type filter, a\n"
            "  canonical, well-established mechanism may legitimately be grounded in a\n"
            "  review article for biological plausibility. When reviews are EXCLUDED they\n"
            "  are removed from the evidence pool, so biological plausibility must rest on\n"
            "  the primary literature (a canonical-review exception then requires reviews\n"
            "  to be explicitly selected in the filter).\n\n"
            "RULES:\n"
            "  - Quotes must be verbatim — the server rejects any quote it cannot verify\n"
            "  - Keep all evidence strictly within the scope of the two KEs above\n"
        )

    def _merge_bank_seeds(
        self, record: EvaluationRecord, statements: list[GroundedStatement],
        seeds: list[GroundedStatement] | None, progress_cb,
    ) -> None:
        """Merge statement-bank evidence into the pool AFTER extraction (R-17).

        A seed that matches a freshly-grounded statement is folded INTO it: the
        fresh statement keeps its own span and gains ``corroboration_count`` plus the
        source evaluation id, and the bank copy is dropped. A seed nothing matched is
        appended as it stands, with ``origin='bank'``.

        The corroboration figure is advisory provenance and nothing else. It is not
        read by any verdict code, it does not weight a rating, and it does not stand
        in for human validation \u2014 a merged seed enters ``status=PENDING`` exactly
        as an unmerged one does, because agreement between two extractions of the
        same passage is not a second observation of the biology.
        """
        if not seeds:
            return
        merged = 0
        appended = 0
        for seed in seeds:
            fresh = self._find_corroborating(seed, statements)
            if fresh is not None:
                fresh.corroboration_count += 1
                src = seed.reused_from_evaluation_id
                if src and src not in fresh.corroborated_by_evaluation_ids:
                    fresh.corroborated_by_evaluation_ids.append(src)
                merged += 1
                continue
            seed.origin = "bank"
            statements.append(seed)
            record.statements.append(seed)
            appended += 1
        record.prisma_counts["bank_merged_into_fresh"] = merged
        record.prisma_counts["bank_appended"] = appended
        if progress_cb:
            progress_cb(
                f"  Statement bank merged after extraction: {merged} seed(s) matched a "
                f"statement this run grounded independently, {appended} added as prior "
                f"evidence."
            )

    @staticmethod
    def _find_corroborating(
        seed: GroundedStatement, statements: list[GroundedStatement],
    ) -> GroundedStatement | None:
        """The freshly-grounded statement a bank seed corroborates, or None.

        Match = same consideration key, same stance, same paper and paragraph, and
        overlapping character spans. Stance is part of the identity on purpose: the
        same sentence read as support and as counter-evidence is a disagreement
        between two readings, not a corroboration of one. Spans need only overlap
        \u2014 a banked span was cut by whichever segmenter was installed when it was
        first grounded, so requiring identical offsets would make the match a
        property of the segmenter version. Bank statements already in the pool are
        never matched, so two seeds cannot corroborate each other.
        """
        if seed.span is None:
            return None
        for cand in statements:
            if getattr(cand, "origin", "epmc") == "bank" or cand.span is None:
                continue
            if (
                cand.consideration_key == seed.consideration_key
                and cand.stance is seed.stance
                and cand.span.pmcid == seed.span.pmcid
                and cand.span.paragraph_index == seed.span.paragraph_index
                and cand.span.char_start < seed.span.char_end
                and seed.span.char_start < cand.span.char_end
            ):
                return cand
        return None

    def _check_entailment(self, record, statements, new_ids, up, dn, pmcid,
                          lock, progress_cb) -> None:
        """Does each new claim follow from its own quote? One batched call per paper.

        Log-only (owner decision 12 A): the verdict is stored on the statement
        and counted in the log, and nothing is dropped. A failed call is recorded
        and leaves the statements unchecked.
        """
        from backend.assessment import entailment_check

        with lock:
            ids = set(new_ids)
            fresh = [s for s in statements if s.id in ids]
        if not fresh:
            return
        try:
            response = gated_generate(
                self._client,
                model=self._extraction_model,
                contents=prompts.build_entailment_prompt(entailment_check.render_pairs(fresh)),
                config=types.GenerateContentConfig(
                    max_output_tokens=4096,
                    response_mime_type="application/json",
                    system_instruction=prompts.ENTAILMENT_SYSTEM,
                ),
                progress_cb=progress_cb,
                stage=f"entailment {pmcid}",
            )
            res = _salvage.parse_json_payload(
                response.text, list_key="entailment",
                finish_reason=_salvage.finish_reason_of(response))
        except Exception as exc:  # noqa: BLE001 - one paper's check must not fail the run
            _ledger.record_failure(record, stage="entailment", target=pmcid, exc=exc)
            return
        with lock:
            counts = entailment_check.apply_entailment(fresh, res.payload or {})
        log.info("entailment %s: %s", pmcid, counts)
        if progress_cb and (counts["partial"] or counts["contradicts"] or counts["unrelated"]):
            progress_cb(
                f"  {pmcid}: entailment check (log only) {counts['entails']} entail, "
                f"{counts['partial']} partial, {counts['contradicts']} contradict, "
                f"{counts['unrelated']} unrelated.")

    def _retry_gate_failures(self, record, sent_back, paragraphs, up, dn, pmcid,
                             progress_cb) -> list[dict]:
        """The one retry (enforcement only): ask once, in one batched call, for a
        corrected version of each statement that broke a cap. Items the model
        leaves out, or the call failing, drop out; the caller grounds the rest
        with a final gate."""
        from backend.assessment.full_text import _sentence_marked

        by_idx = {p.paragraph_index: p for p in paragraphs}
        blocks = []
        for n, (item, failed) in enumerate(sent_back):
            para = by_idx.get(item.get("paragraph_index"))
            blocks.append(
                f"[{n}] failed: {', '.join(failed)}\n    earlier claim: {item.get('claim', '')}\n"
                f"    paragraph {item.get('paragraph_index')}: "
                f"{_sentence_marked(para) if para is not None else '(not found)'}")
        try:
            response = gated_generate(
                self._client, model=self._extraction_model,
                contents=prompts.build_statement_retry_prompt(up, dn, "\n".join(blocks)),
                config=types.GenerateContentConfig(
                    max_output_tokens=8192, response_mime_type="application/json",
                    system_instruction=prompts.STATEMENT_RETRY_SYSTEM),
                progress_cb=progress_cb, stage=f"statement retry {pmcid}")
            res = _salvage.parse_json_payload(
                response.text, list_key="statements",
                finish_reason=_salvage.finish_reason_of(response))
        except Exception as exc:  # noqa: BLE001 - the retry must not fail the paper
            _ledger.record_failure(record, stage="statement_retry", target=pmcid, exc=exc)
            return []
        out = []
        for new in (res.payload or {}).get("statements") or []:
            try:
                original = sent_back[int(new.get("ref"))][0]
            except (TypeError, ValueError, IndexError, AttributeError):
                continue
            out.append({**original, **{k: v for k, v in new.items() if k != "ref"}})
        return out

    def _recheck_stances(self, record, statements, new_ids, up, dn, pmcid,
                         lock, progress_cb) -> None:
        """Blind second pass on the contradictions and null results of one paper.

        One batched call, on the quotes alone (see ``stance_check``). A failed
        call leaves the statements as they were and is recorded; a mismatch sets
        ``stance_status = "check"`` and changes nothing else.
        """
        from backend.assessment import stance_check

        with lock:
            fresh = [s for s in statements if s.id in set(new_ids)]
            targets = stance_check.select_for_recheck(fresh)
        if not targets:
            return
        try:
            response = gated_generate(
                self._client,
                model=self._extraction_model,
                contents=prompts.build_stance_recheck_prompt(
                    up, dn, stance_check.render_evidence(targets)),
                config=types.GenerateContentConfig(
                    max_output_tokens=4096,
                    response_mime_type="application/json",
                    system_instruction=prompts.STANCE_RECHECK_SYSTEM,
                ),
                progress_cb=progress_cb,
                stage=f"stance recheck {pmcid}",
            )
            res = _salvage.parse_json_payload(
                response.text, list_key="stances",
                finish_reason=_salvage.finish_reason_of(response))
        except Exception as exc:  # noqa: BLE001 - one paper's recheck must not fail the run
            _ledger.record_failure(record, stage="stance_recheck", target=pmcid, exc=exc)
            return
        with lock:
            marked = stance_check.apply_recheck(targets, res.payload or {})
        if marked and progress_cb:
            progress_cb(f"  {pmcid}: {marked} stance(s) marked for a check.")

    def match_claims(self, store, evaluation_id: str, progress_cb=None) -> dict:
        """Match the statements of a STORED assessment to the claims already held
        (statement engine P7). Called after ``save_evaluation``: it needs the
        statements in the store, and it never fails the run. A failed judge call
        leaves that statement standalone."""
        from backend.assessment import claim_match

        def judge(prompt: str) -> dict:
            response = gated_generate(
                self._client, model=self._extraction_model, contents=prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=2048, response_mime_type="application/json",
                    system_instruction=prompts.CLAIM_MATCH_SYSTEM),
                progress_cb=progress_cb, stage="claim matching")
            return _salvage.parse_json_payload(
                response.text, list_key="pairs",
                finish_reason=_salvage.finish_reason_of(response)).payload or {}

        try:
            return claim_match.match_evaluation(
                store, evaluation_id, judge=judge, judge_model=self._extraction_model,
                progress_cb=progress_cb)
        except Exception as exc:  # noqa: BLE001 - matching is an extra; the run stands
            log.warning("claim matching skipped for %s: %s", evaluation_id, exc)
            return {}

    # ── tool schema ───────────────────────────────────────────────────────────

    def _build_tools(self) -> list[types.Tool]:
        return [types.Tool(function_declarations=[
            types.FunctionDeclaration(
                name="retrieve_passages",
                description=(
                    "Search the indexed literature with hybrid BM25+embedding retrieval. "
                    "State which consideration the query serves and whether you are looking "
                    "for supporting or for disconfirming evidence \u2014 the run reports how "
                    "hard it looked for counter-evidence, and an undeclared query cannot be "
                    "counted as that effort."
                ),
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "query": types.Schema(type=types.Type.STRING, description="Search query"),
                        "top_k": types.Schema(type=types.Type.INTEGER, description="Number of results (default 8)"),
                        "consideration_key": types.Schema(
                            type=types.Type.STRING,
                            description=("which consideration this query serves: "
                                         "'biological_plausibility', 'empirical_support' or "
                                         "'quantitative_understanding'")),
                        "intent": types.Schema(
                            type=types.Type.STRING,
                            description=("'supporting' when looking for evidence FOR the "
                                         "relationship, 'counter' when actively looking for "
                                         "evidence AGAINST it (contradiction, failure to "
                                         "replicate, absent association), 'either' when both")),
                    },
                    required=["query"],
                ),
            ),
            types.FunctionDeclaration(
                name="add_grounded_statement",
                description=(
                    "Add a claim grounded in a verbatim quote from a specific paragraph. "
                    "The server verifies the quote exists verbatim — if not, the statement is rejected."
                ),
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "consideration_key": types.Schema(type=types.Type.STRING,
                            description=("one of: 'biological_plausibility' (mechanistic rationale the "
                                "upstream KE CAN cause the downstream KE), 'empirical_support' (OBSERVED "
                                "dose/temporal/incidence concordance between the two KEs in a study), or "
                                "'quantitative_understanding' (response-response form, time-scale, thresholds, "
                                "feedback loops). Only for on-mechanism evidence in THIS KER's causal direction.")),
                        "claim": types.Schema(type=types.Type.STRING,
                            description=("ONE finding in at most 25 words and 200 characters, "
                                "subject first, never starting with this, it or these; inferred "
                                "context only in [square brackets]; every number in the quote")),
                        "ke_end": types.Schema(type=types.Type.STRING,
                            description=("optional: 'upstream' or 'downstream' when the claim is "
                                "about that key event on its own, 'link' when it is about the "
                                "relationship between them")),
                        "pmcid": types.Schema(type=types.Type.STRING),
                        "section_xpath": types.Schema(type=types.Type.STRING),
                        "paragraph_index": types.Schema(type=types.Type.INTEGER),
                        "verbatim_quote": types.Schema(type=types.Type.STRING,
                            description=("EXACT substring from the paragraph. No paraphrasing. "
                                "One sentence by default, never more than two or 400 characters.")),
                        "key_text": types.Schema(type=types.Type.STRING,
                            description=("the shortest exact phrase of the quote that carries "
                                "the value, at most 240 characters")),
                        "table_cell": types.Schema(type=types.Type.OBJECT,
                            description=("table evidence only: the one cell, as row_label, "
                                "column_header and cell_value, each copied exactly from the table"),
                            properties={
                                "row_label": types.Schema(type=types.Type.STRING),
                                "column_header": types.Schema(type=types.Type.STRING),
                                "cell_value": types.Schema(type=types.Type.STRING),
                            }),
                        "stance": types.Schema(type=types.Type.STRING,
                            enum=["supports", "contradicts", "context"],
                            description=("how the passage bears on the hypothesis that a change "
                                "in the upstream KE causes the corresponding change in the "
                                "downstream KE: supports (an observed consistent result, "
                                "including a blocker that prevents the downstream change), "
                                "contradicts (an observed conflicting result), context "
                                "(background, one end only, or inconclusive; the default)")),
                        "counter_reason": types.Schema(type=types.Type.STRING,
                            enum=list(COUNTER_REASONS),
                            description="required when stance is contradicts"),
                        "stance_basis": types.Schema(type=types.Type.STRING,
                            description="about ten words naming the observed fact the stance rests on"),
                        "system_override": types.Schema(type=types.Type.STRING,
                            enum=list(_PAPER_SYSTEMS),
                            description=("only when the paper mixes systems and THIS "
                                "passage reports a different one from the paper's own")),
                        "system_override_quote": types.Schema(type=types.Type.STRING,
                            description="the exact sentence that shows that system"),
                    },
                    required=["consideration_key", "claim", "pmcid", "section_xpath",
                               "paragraph_index", "verbatim_quote", "stance"],
                ),
            ),
        ])]


#: Per-passage ceiling for retrieve_passages payloads. Paragraphs are normally a few
#: hundred to ~2000 chars; this only bites on table/figure units, which are flagged.
_MAX_PASSAGE_CHARS = 8000
#: Sent once when a gather turn returns prose instead of a tool call (see _gather).
_TOOL_CALL_NUDGE = (
    "Do not answer in prose. Continue the evidence gather by CALLING A TOOL: "
    "retrieve_passages to search the indexed literature, or add_grounded_statement to "
    "record a claim with its verbatim quote. If and only if the indexed literature "
    "genuinely holds no further on-mechanism evidence for the axes still short of "
    "their target, reply with the single word DONE."
)

_COUNTER_SEARCH_DIRECTIVE = (
    "The supporting-evidence target is met for every axis, but no disconfirming "
    "search has been recorded for: {axes}.\n\n"
    "Spend this turn looking for evidence AGAINST the relationship on those axes. "
    "Call retrieve_passages with intent='counter' and queries aimed at what would "
    "contradict it: the upstream event occurring WITHOUT the downstream event, "
    "failure to replicate, no significant association, an alternative mechanism "
    "that explains the downstream event, a species or model in which the link does "
    "not hold, or a stated limitation of the evidence. Add any admissible finding "
    "with add_grounded_statement and stance=contradicts, giving the counter_reason.\n\n"
    "If the indexed literature genuinely holds no such evidence, issue the "
    "disconfirming queries anyway and then say DONE: 'searched for and found none' "
    "is a finding, and the run records how hard the search looked. An absence that "
    "was never searched for is not."
)

_SYSTEM_INSTRUCTION = (
    "You are a scientific causality assessor for Adverse Outcome Pathways (AOPs), "
    "following the OECD AOP framework (Becker et al. 2015).\n\n"
    "CRITICAL SCOPE RULE: You assess ONLY the direct causal relationship between the "
    "two Key Events (KEs) provided — the upstream KE (cause) and the downstream KE (effect). "
    "Do NOT assess the full AOP, downstream consequences beyond the downstream KE, or any "
    "adverse outcome that may follow. A KER is a reusable module evaluated in isolation.\n\n"
    "GROUNDING RULE — CRITICAL: Every statement MUST be grounded in a VERBATIM quote from a "
    "specific paragraph. The server verifies the quote against the passage CHARACTER-BY-CHARACTER. "
    "This means:\n"
    "  1. Quote EXACT substrings from the passage — NO paraphrasing, NO rewording.\n"
    "  2. Do NOT add punctuation, articles, or connecting words that aren't in the original.\n"
    "  3. Do NOT make up quotes. If you cannot find an exact phrase in the passage, say so.\n"
    "  4. Preserve whitespace and casing as they appear in the passage.\n\n"
    "EXAMPLE: If a passage says 'The study showed 95% mortality at 10 mg/kg dose',\n"
    "  CORRECT: claim='Higher dose increased mortality', quote='95% mortality at 10 mg/kg'\n"
    "  WRONG: claim='Higher dose increased mortality', quote='95% mortality at the 10 mg/kg dose' (added 'the')\n\n"
    "MECHANISM RELEVANCE — CRITICAL: Ground a passage as SUPPORT when it concerns THIS KER's "
    "causal direction — the upstream KE (or its direct molecular equivalent) causally "
    "influencing the downstream KE. Specifically:\n"
    "  - A blocker, antagonist or inhibitor of the upstream KE that PREVENTS the downstream "
    "change SUPPORTS the link: it is a rescue experiment, and it shows the downstream change "
    "depends on the upstream event. Judge such a passage by what happened downstream.\n"
    "  - A passage acting through a DIFFERENT molecular node than the upstream KE (e.g. a "
    "receptor/pathway other than the one named in the upstream KE) is context, or a "
    "modulating factor, unless the passage explicitly ties that effect to the upstream KE's "
    "own mechanism. Surface-level keyword overlap with the downstream KE is context.\n"
    "  - When unsure whether a passage is on-mechanism, give it the stance context.\n\n"
    "AXIS CLASSIFICATION — put each grounded statement on the RIGHT axis:\n"
    "  - biological_plausibility: structural/functional/mechanistic rationale that the upstream "
    "KE CAN cause the downstream KE (conserved pathway, receptor presence, known signalling).\n"
    "  - empirical_support: OBSERVED concordance between the two KEs in a study — dose-response, "
    "temporal sequence, or incidence; experimental measurements where changing the upstream KE "
    "changed the downstream KE. In-vivo/in-vitro measurements of the link belong HERE, not in "
    "biological_plausibility.\n"
    "  - quantitative_understanding: quantitative/predictive detail — response-response form, "
    "time-scale, thresholds, or feedback-loop dynamics.\n\n"
    "WORKFLOW: Gather evidence (retrieve_passages + add_grounded_statement) for the three "
    "rated KER axes (biological_plausibility, empirical_support, quantitative_understanding). "
    "A separate qualitative reasoning pass assigns the ratings afterwards — you only gather "
    "evidence.\n\n"
    "COUNTER-EVIDENCE: For each of the 3 rated axes, counter-evidence is "
    "sought and reported when available. Search explicitly for alternative mechanisms, model "
    "limitations, conflicting findings, or papers showing the upstream KE can occur without "
    "the downstream KE, and add any you find (stance=contradicts, with its counter_reason). Counter-evidence is surfaced "
    "in the uncertainties — but a rating is NOT withheld solely because none was found.\n\n"
    "STUDY DESIGN: each source paper's design is recorded separately; you do not classify it. "
    "A canonical, well-established mechanism may be grounded in reviews for biological plausibility ONLY "
    "when reviews are included in the pub-type filter; when reviews are excluded they are not "
    "in the evidence pool and biological plausibility rests on the primary literature."
)
