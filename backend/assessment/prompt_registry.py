"""
The prompt registry: every model-facing instruction the pipeline runs, and the
phase of the assessment it belongs to.

Why this exists. A reader of a Ponder assessment can see the evidence and the
ratings, but not what the model was asked. Two prompts can produce the same
shape of output from entirely different instructions — one that forbids counting
and one that invites it, one that reproduces a published rubric verbatim and one
that paraphrases it. The registry names each prompt, its phase, and what it asks
for, and the methods section of every export prints it, so the instructions are
part of the record rather than part of the source tree only.

What it is NOT. It is not a copy of the prompt texts and not a place to edit
them: the texts live in ``prompts.py`` where several of them carry rubric blocks
reproduced verbatim from the OECD Handbook. A prompt whose rubric can be edited
from the interface is a prompt whose run can no longer be said to have applied
that rubric, so ``editable`` is False wherever a locked block is present. The
mapping from topic to prompt is not duplicated here either — it is read from
:mod:`backend.assessment.topics`, which is the single source of that truth.
"""

from __future__ import annotations

import hashlib
import importlib
import logging
from collections.abc import Callable
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

# Phases, in the order a run goes through them.
PHASES: tuple[str, ...] = (
    "retrieval", "grounding", "extraction", "rating", "synthesis", "structural",
)


@dataclass(frozen=True)
class PromptSpec:
    """One prompt: what it is, when it fires, and what it asks the model to do."""
    prompt_id: str
    title: str
    phase: str
    purpose: str
    builder: str              # the function that renders it, for anyone reading the source
    # Bumped by hand when a prompt's INTENT changes, not its wording. The content
    # hash (see prompt_hashes) detects any edit; this says whether the edit was
    # meant to change what the prompt asks for, which a hash cannot.
    version: int = 1
    editable: bool = False    # True only where no verbatim rubric block is present
    notes: str = ""
    # Topics are NOT listed here; they are resolved from the topic catalog.
    _topics: tuple[str, ...] = field(default=(), repr=False)


_SPECS: tuple[PromptSpec, ...] = (
    PromptSpec(
        prompt_id="search_query",
        title="Literature search strategy",
        phase="retrieval",
        purpose=(
            "Reads the titles of the two key events and returns "
            "a mechanism rationale together with one Europe PMC query. The rationale is kept "
            "for the record and is never sent to the search service. On a missing key or a "
            "malformed reply the run falls back to a deterministic query built from the two "
            "event titles, so retrieval never depends on the call succeeding."
        ),
        builder="assessor.build_search_query",
        editable=True,
    ),
    PromptSpec(
        prompt_id="evidence_gather",
        title="Grounded evidence gathering",
        phase="grounding",
        purpose=(
            "Drives the retrieval and grounding loop: the model searches the indexed full "
            "texts and proposes claims, each of which must name a paragraph and quote it "
            "verbatim. The quote is verified against the source text server-side, so a claim "
            "whose quote cannot be found is rejected rather than recorded. The instruction "
            "also fixes the causal direction of the relationship and forbids off-mechanism "
            "evidence."
        ),
        builder="assessor._SYSTEM_INSTRUCTION",
    ),
    PromptSpec(
        prompt_id="full_paper_extraction",
        title="Section-complete paper reading",
        phase="extraction",
        purpose=(
            "Reads one paper in full, once, and compiles a dossier on it: axis-tagged "
            "statements, the biological systems studied, per-study measurements, "
            "quantitative characteristics, modulating factors and feedback, the authors' "
            "own limitations, and a declaration of which sections were read. This exists "
            "because a retrieval-driven walk only ever sees the passages its own queries "
            "surface, so whole sections can stay invisible and the evidence set varies "
            "between runs. It replaces two separate full-corpus passes — statement "
            "extraction and study-record extraction — that read the same 60 papers twice "
            "and between them still left most of what the Handbook asks for uncollected. "
            "Every field is span-verified on the same path as a gathered statement."
        ),
        builder="prompts.build_paper_dossier_prompt",
    ),
    PromptSpec(
        prompt_id="stance_recheck",
        title="Stance recheck (blind second pass)",
        phase="extraction",
        purpose=(
            "Re-judges the stance of the statements that report a contradiction or a null "
            "result, one batched call per paper. It sees the verbatim quote and the "
            "hypothesis only, never the first stance. A disagreement does not change the "
            "stance; it marks the statement for a person to check."
        ),
        builder="prompts.build_stance_recheck_prompt",
    ),
    PromptSpec(
        prompt_id="entailment_check",
        title="Claim against its own quote (entailment)",
        phase="extraction",
        purpose=(
            "Checks each new claim against its own quote and nothing else, one batched "
            "call per paper: entails, partial, contradicts or unrelated. The verdict is "
            "recorded on the statement and logged; it blocks nothing until it has been "
            "compared with human labels."
        ),
        builder="prompts.build_entailment_prompt",
    ),
    PromptSpec(
        prompt_id="claim_match",
        title="Same finding in another paper (claim matching)",
        phase="extraction",
        purpose=(
            "Compares one new claim, with its quote, against the few stored claims whose "
            "wording is closest, one call per new claim. The answer is SAME, NARROWER, "
            "BROADER, DIFFERENT or CONFLICT, with a flag for matching conditions. A SAME "
            "goes to a review queue and joins nothing until a person confirms it."
        ),
        builder="prompts.build_claim_match_prompt",
    ),
    PromptSpec(
        prompt_id="statement_retry",
        title="Statement retry (length and fidelity caps)",
        phase="extraction",
        purpose=(
            "Runs only when the statement caps are enforced: one batched call per paper "
            "asks for a corrected version of each statement whose claim or quote broke a "
            "cap. A second failure rejects the statement with its reasons."
        ),
        builder="prompts.build_statement_retry_prompt",
    ),
    PromptSpec(
        prompt_id="evidence_appraisal",
        title="Evidence appraisal (advisory)",
        phase="rating",
        purpose=(
            "Characterises ONE axis's evidence base in the vocabulary Annex 1 uses — direct "
            "versus indirect, what would strengthen it, and whether the counts over- or "
            "understate the base. It does NOT grade the evidence: Annex 1 defines no second "
            "scale and one here would read as a competing verdict. Advisory only; it never "
            "sets a rating. Registered late: three of these calls are made per run and the "
            "registry listed none of them, which is exactly the gap this registry exists to "
            "close."
        ),
        builder="prompts.build_evidence_appraisal_prompt",
    ),
    PromptSpec(
        prompt_id="ke_content",
        title="Key event measurability and measurement methods",
        phase="extraction",
        purpose=(
            "Read-through for ONE key event of the KER, over the corpus the run already "
            "retrieved: the §2I measurability call per group (Key-Event descriptors) and "
            "the assay, endpoint and test system the papers name, each with a quote that is "
            "checked against the text. Not a rating of the event; never overridable."
        ),
        builder="prompts.build_ke_content_prompt",
    ),
    PromptSpec(
        prompt_id="biological_plausibility",
        title="Biological plausibility",
        phase="rating",
        purpose=(
            "Judges whether the mechanistic rationale for the relationship is consistent with "
            "established biological understanding, over the admissible grounded statements, "
            "and returns a rating with its rationale and residual uncertainties. The rating is "
            "never derived from how many statements or sources there are."
        ),
        builder="prompts.build_biological_plausibility_prompt",
    ),
    PromptSpec(
        prompt_id="empirical_support",
        title="Empirical support",
        phase="rating",
        purpose=(
            "Judges the observed concordance between the two key events — dose, temporal and "
            "incidence — over the per-study records and the admissible statements, and returns "
            "a rating with its rationale. Records falling outside the authored applicability "
            "domain inform the mechanism-wide picture but cannot establish or refute "
            "concordance within the domain."
        ),
        builder="prompts.build_empirical_support_prompt",
    ),
    PromptSpec(
        prompt_id="quantitative_understanding",
        title="Quantitative understanding",
        phase="rating",
        purpose=(
            "Judges how well the relationship is quantified — response-response form, "
            "time-scale, thresholds and known feedback — over the admissible statements, and "
            "returns a rating with its rationale."
        ),
        builder="prompts.build_quantitative_understanding_prompt",
    ),
    PromptSpec(
        prompt_id="overall_ker_woe",
        title="Confidence summary rationale",
        phase="synthesis",
        purpose=(
            "Writes the narrative that accompanies the confidence summary indicator, "
            "integrating the rated axes in words. The indicator itself is produced by a fixed "
            "matrix in code, not by this call, and no weighting formula is applied."
        ),
        builder="prompts.build_overall_woe_prompt",
    ),
    PromptSpec(
        prompt_id="applicability_taxonomic",
        title="Taxonomic applicability",
        phase="rating",
        purpose=(
            "Reads the retrieved literature and the per-group study records for the species in "
            "which the RELATIONSHIP (not either key event alone) has been shown, and makes the "
            "\u00a73D KER-level call per group: plausible only, some experimental evidence, or "
            "concordance observed between the two key events in that group."
        ),
        builder="prompts.build_applicability_prompt",
    ),
    PromptSpec(
        prompt_id="applicability_sex",
        title="Sex applicability",
        phase="rating",
        purpose=(
            "As for taxonomic applicability, for sex. Terms are mapped to the AOP-Wiki "
            "controlled vocabulary at source, so an unmappable term is logged and omitted "
            "rather than silently rewritten."
        ),
        builder="prompts.build_applicability_prompt",
    ),
    PromptSpec(
        prompt_id="applicability_life_stage",
        title="Life-stage applicability",
        phase="rating",
        purpose="As for taxonomic applicability, for life stage.",
        builder="prompts.build_applicability_prompt",
    ),
    PromptSpec(
        prompt_id="domain_of_applicability",
        title="Domain of applicability",
        phase="synthesis",
        purpose=(
            "Writes the domain statement over the three applicability axes already resolved, "
            "describing where the relationship has been shown to hold rather than re-rating it."
        ),
        builder="prompts.build_domain_of_applicability_prompt",
    ),
    PromptSpec(
        prompt_id="ker_description",
        title="Relationship description",
        phase="synthesis",
        purpose=(
            "Writes the opening description of the relationship as a summation of the whole "
            "assessment: it runs last, over the ratings, narratives and applicability results "
            "already produced, and states strength in words rather than repeating rating "
            "labels."
        ),
        builder="prompts.build_ker_description_prompt",
    ),
    PromptSpec(
        prompt_id="modulating_factors",
        title="Known modulating factors",
        phase="synthesis",
        purpose=(
            "Reports the factors the retrieved literature shows to modulate the relationship, "
            "with their grounded citations. Absence of reported modulators is stated as such "
            "and is not read as evidence that none exist."
        ),
        builder="prompts.build_modulating_factors_prompt",
    ),
    PromptSpec(
        prompt_id="uncertainties_inconsistencies",
        title="Uncertainties and inconsistencies",
        phase="synthesis",
        purpose=(
            "Rolls every topic's recorded uncertainties into one referenced summary, "
            "distinguishing a genuine unexplained inconsistency in the evidence from a gap in "
            "what was retrieved."
        ),
        builder="prompts.build_uncertainties_synthesis_prompt",
    ),
    PromptSpec(
        prompt_id="response_response_relationship",
        title="Response-response relationship",
        phase="synthesis",
        purpose=(
            "Describes the form of the relationship between the two key events as reported — "
            "shape, thresholds, saturation — from grounded statements only."
        ),
        builder="prompts.build_qu_subtopic_prompt",
    ),
    PromptSpec(
        prompt_id="time_scale",
        title="Time-scale",
        phase="synthesis",
        purpose="Describes the reported delay between the two key events, from grounded statements only.",
        builder="prompts.build_qu_subtopic_prompt",
    ),
    PromptSpec(
        prompt_id="feedback_loops",
        title="Known feedforward and feedback loops",
        phase="synthesis",
        purpose=(
            "Describes reported feedforward or feedback influencing the relationship, from "
            "grounded statements only."
        ),
        builder="prompts.build_qu_subtopic_prompt",
    ),
    PromptSpec(
        prompt_id="aops_referencing",
        title="AOPs referencing this relationship",
        phase="structural",
        purpose=(
            "No model call: the referencing AOPs, their adjacency and their status are read "
            "from the AOP-Wiki snapshot the run was pinned to."
        ),
        builder="topic_engine._aops_referencing_topic",
        notes="Deterministic — reads the snapshot, not the literature.",
    ),
    PromptSpec(
        prompt_id="evidence_strategy",
        title="Evidence collection strategy",
        phase="structural",
        purpose=(
            "No model call: the queries issued, the filters applied and the paper counts at "
            "each stage are reported from what the run actually did."
        ),
        builder="topic_engine._evidence_strategy_topic",
        notes="Deterministic — reports the run's own retrieval record.",
    ),
)

_BY_ID: dict[str, PromptSpec] = {s.prompt_id: s for s in _SPECS}

# ── prompts contributed by a layer outside the KER pipeline ─────────────────
#
# Today that is the AOP layer. They are REGISTERED rather than listed above so
# this module does not import the AOP code, while the AOP prompts are still
# covered by prompt_hashes() and prompt_bundle_sha(): a prompt outside the
# bundle hash is a prompt whose edit a stored run cannot reveal, which is the
# gap this registry exists to close. The extension modules are named here, not
# discovered, and are imported once on first read — so the bundle hash does not
# depend on which modules a caller happened to import first.
_EXTRA_SPECS: dict[str, PromptSpec] = {}
_EXTRA_RENDERERS: dict[str, Callable[[], str]] = {}
_EXTENSION_MODULES: tuple[str, ...] = ("backend.assessment.aop_prompts",)
_EXTENSIONS_LOADED = False


def register_prompt(spec: PromptSpec, render: Callable[[], str]) -> None:
    """Add a prompt from another layer. ``render`` returns its placeholder text."""
    _EXTRA_SPECS[spec.prompt_id] = spec
    _EXTRA_RENDERERS[spec.prompt_id] = render


def _load_extensions() -> None:
    global _EXTENSIONS_LOADED
    if _EXTENSIONS_LOADED:
        return
    _EXTENSIONS_LOADED = True
    for name in _EXTENSION_MODULES:
        try:
            importlib.import_module(name)
        except Exception as exc:   # noqa: BLE001 — a layer that will not import
            log.warning("prompt extension %s did not load: %s", name, exc)


def _registered() -> tuple[PromptSpec, ...]:
    _load_extensions()
    return _SPECS + tuple(_EXTRA_SPECS.values())


def all_specs() -> tuple[PromptSpec, ...]:
    """Every registered prompt, in run order by phase."""
    order = {p: i for i, p in enumerate(PHASES)}
    return tuple(sorted(_registered(), key=lambda s: (order.get(s.phase, 99), s.prompt_id)))


def get_spec(prompt_id: str) -> PromptSpec | None:
    _load_extensions()
    return _BY_ID.get(prompt_id) or _EXTRA_SPECS.get(prompt_id)


def topics_by_prompt() -> dict[str, list[str]]:
    """prompt_id → the topic labels that use it, read from the topic catalog."""
    from .topics import TOPIC_ORDER, TOPIC_REGISTRY

    out: dict[str, list[str]] = {}
    for key in TOPIC_ORDER:
        topic = TOPIC_REGISTRY[key]
        out.setdefault(topic.prompt_id, []).append(topic.label)
    return out


def missing_specs() -> list[str]:
    """Topic prompt ids with no registry entry. Empty is the invariant to hold."""
    return sorted(pid for pid in topics_by_prompt() if pid not in _BY_ID)


def as_dicts() -> list[dict]:
    """The registry as JSON for the API and the report methods section."""
    topics = topics_by_prompt()
    return [
        {
            "prompt_id": s.prompt_id,
            "title": s.title,
            "phase": s.phase,
            "purpose": s.purpose,
            "builder": s.builder,
            "editable": s.editable,
            "notes": s.notes,
            "topics": topics.get(s.prompt_id, []),
        }
        for s in all_specs()
    ]


def prompts_for_record(record) -> list[dict]:
    """
    The prompts that produced one evaluation: the phases every run goes through,
    plus the prompt of each topic that returned a result. Topics that were not
    evaluated are left out rather than listed as if they had run.
    """
    from .topics import TOPIC_REGISTRY

    produced = set((record.topic_results or {}).keys())
    topic_prompt = {k: t.prompt_id for k, t in TOPIC_REGISTRY.items()}
    wanted = {
        "search_query", "evidence_gather", "full_paper_extraction",
        "study_record_extraction",
    }
    wanted |= {topic_prompt[k] for k in produced if k in topic_prompt}
    return [d for d in as_dicts() if d["prompt_id"] in wanted]


# ── the texts themselves ──────────────────────────────────────────────────────
#
# A prompt's purpose is a summary; the text is the thing that actually governed
# the run. Each builder is called here with clearly marked placeholders in place
# of the run's own values, so what is shown is the real instruction — including
# the rubric blocks reproduced verbatim — and not a paraphrase of it. System
# instructions are module constants and are shown as they are.

_PLACEHOLDERS: dict[str, str] = {
    "up": "<upstream key event>",
    "dn": "<downstream key event>",
    "ker_id": "<KER id>",
    "evidence": "<the admissible grounded statements, each with its verbatim quote and citation>",
    "study_records": "<the per-study records: species, stressor, dose, time, incidence>",
    "passages": "<the retrieved passages for this axis>",
    "per_topic": "<each assessed topic's recorded uncertainties>",
    "assessment_digest": "<the ratings and findings of every topic assessed so far>",
    "paper_body": "<the full text of one paper, addressed by paragraph>",
    "pmcid": "<PMCID>",
    "tax_rows": "<the taxonomic applicability rows>",
    "sex_rows": "<the sex applicability rows>",
    "life_rows": "<the life-stage applicability rows>",
    "authored_domain": "<the authored applicability domain of this relationship>",
    "domain_counts": "<studies with a dependent change in both key events, by domain scope>",
    "qu_context": "<the quantitative-understanding rating and narrative, as context (Annex 1 fn b)>",
    "bp_rating": "<rating>", "emp_rating": "<rating>", "qu_rating": "<rating>",
    "bp_narrative": "<the biological-plausibility rationale>",
    "emp_narrative": "<the empirical-support rationale>",
    "qu_narrative": "<the quantitative-understanding rationale>",
    "qu_hint": "",
    "axis": "taxonomic",
    "sub_key": "response_response_relationship",
    "truncated": False,
}


def _call_with_placeholders(func) -> str:
    """Render a builder with placeholder arguments, by parameter name."""
    import inspect

    kwargs = {}
    for name, param in inspect.signature(func).parameters.items():
        if name in _PLACEHOLDERS:
            kwargs[name] = _PLACEHOLDERS[name]
        elif param.default is not inspect.Parameter.empty:
            continue
        else:
            kwargs[name] = f"<{name}>"
    return func(**kwargs)


def prompt_hashes() -> dict[str, str]:
    """sha256[:12] of every registered prompt's RENDERED text, by prompt_id.

    Rendered, not source: a prompt's text is assembled from the builder plus the
    rubric constants it interpolates, so hashing the builder's source alone would
    miss an edit to a descriptor block — the part of a prompt most likely to change
    a rating. ``prompt_text`` already renders each prompt with placeholder
    arguments for the Prompts panel, so this reuses it and the two can never
    disagree about what a prompt says.

    Deterministic topics (phase ``structural``) have no prompt and are omitted.
    """
    out: dict[str, str] = {}
    for spec in _registered():
        try:
            text, _note = prompt_text(spec.prompt_id)
        except Exception:   # noqa: BLE001 — a prompt that will not render is skipped
            continue
        if text:
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
            out[spec.prompt_id] = f"v{spec.version}:{digest}"
    return out


def prompt_bundle_sha() -> str | None:
    """One hash over every rendered prompt — the quick "did any prompt change?"
    test. ``prompt_hashes`` then says which one."""
    hashes = prompt_hashes()
    if not hashes:
        return None
    joined = "\n".join(f"{k}={v}" for k, v in sorted(hashes.items()))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:12]


def prompt_text(prompt_id: str) -> tuple[str | None, str]:
    """
    The prompt's text and a note on how it was obtained.

    Returns ``(text, note)``; ``text`` is None when the prompt has no text of its
    own (a deterministic topic that makes no model call).
    """
    spec = get_spec(prompt_id)
    if spec is None:
        return None, "No such prompt."
    render = _EXTRA_RENDERERS.get(prompt_id)
    if render is not None:
        try:
            return render(), _RENDER_NOTE
        except Exception as exc:   # noqa: BLE001 — a display failure must not 500
            return None, f"The prompt could not be rendered ({exc.__class__.__name__}: {exc})."
    if spec.phase == "structural":
        return None, (
            "This topic makes no model call: it is produced from the AOP-Wiki record or "
            "from the run's own retrieval counts, so there is no prompt text."
        )

    from . import prompts as _prompts

    # System instructions are constants and are shown verbatim.
    constants = {
        "evidence_gather": ("backend.assessment.assessor", "_SYSTEM_INSTRUCTION"),
    }
    if prompt_id == "search_query":
        try:
            from .assessor import build_search_query_prompt
            text = build_search_query_prompt(
                ker_id=_PLACEHOLDERS["ker_id"],
                upstream_title=_PLACEHOLDERS["up"],
                downstream_title=_PLACEHOLDERS["dn"],
            )
            return text, _RENDER_NOTE
        except Exception as exc:   # noqa: BLE001
            return None, f"The prompt could not be rendered ({exc.__class__.__name__})."
    if prompt_id in constants:
        module_name, attr = constants[prompt_id]
        import importlib

        try:
            value = getattr(importlib.import_module(module_name), attr)
            return str(value), (
                "The system instruction as it is sent, verbatim. It governs every call in "
                "this phase."
            )
        except Exception as exc:   # noqa: BLE001
            return None, f"The instruction could not be read ({exc.__class__.__name__})."

    builders = {
        "biological_plausibility": "build_biological_plausibility_prompt",
        "empirical_support": "build_empirical_support_prompt",
        "quantitative_understanding": "build_quantitative_understanding_prompt",
        "overall_ker_woe": "build_overall_woe_prompt",
        "applicability_taxonomic": "build_applicability_prompt",
        "applicability_sex": "build_applicability_prompt",
        "applicability_life_stage": "build_applicability_prompt",
        "domain_of_applicability": "build_domain_of_applicability_prompt",
        "ker_description": "build_ker_description_prompt",
        "modulating_factors": "build_modulating_factors_prompt",
        "uncertainties_inconsistencies": "build_uncertainties_synthesis_prompt",
        "response_response_relationship": "build_qu_subtopic_prompt",
        "time_scale": "build_qu_subtopic_prompt",
        "feedback_loops": "build_qu_subtopic_prompt",
        "full_paper_extraction": "build_paper_dossier_prompt",
        "stance_recheck": "build_stance_recheck_prompt",
        "entailment_check": "build_entailment_prompt",
        "claim_match": "build_claim_match_prompt",
        "statement_retry": "build_statement_retry_prompt",
        "evidence_appraisal": "build_evidence_appraisal_prompt",
        "ke_content": "build_ke_content_prompt",
    }
    name = builders.get(prompt_id)
    if name is None:
        return None, (
            "This prompt is assembled inside the retrieval step rather than by a prompt "
            "builder, so it has no single text to display."
        )

    # The applicability and quantitative-understanding subtopic builders take the
    # axis as an argument, so the text differs per axis — render the right one.
    overrides: dict[str, dict] = {
        "applicability_sex": {"axis": "sex"},
        "applicability_life_stage": {"axis": "life stage"},
        "time_scale": {"sub_key": "time_scale"},
        "feedback_loops": {"sub_key": "feedback_loops"},
    }
    try:
        func = getattr(_prompts, name)
        if prompt_id in overrides:
            saved = {k: _PLACEHOLDERS[k] for k in overrides[prompt_id]}
            _PLACEHOLDERS.update(overrides[prompt_id])
            try:
                text = _call_with_placeholders(func)
            finally:
                _PLACEHOLDERS.update(saved)
        else:
            text = _call_with_placeholders(func)
        return text, _RENDER_NOTE
    except Exception as exc:   # noqa: BLE001 — a display failure must not 500
        return None, f"The prompt could not be rendered ({exc.__class__.__name__}: {exc})."


_RENDER_NOTE = (
    "The prompt as the pipeline builds it, with placeholders in angle brackets where the "
    "run substitutes its own values (the key events, the grounded evidence, the study "
    "records). Everything outside those placeholders is sent exactly as shown, including "
    "any rating descriptors reproduced verbatim."
)


class _PlaceholderRecord:
    """Minimal stand-in for an EvaluationRecord, for rendering a prompt only."""

    class _KE:
        title = "<upstream key event>"

    def __init__(self) -> None:
        self.upstream_ke = self._KE()
        self.downstream_ke = type("KE", (), {"title": "<downstream key event>"})()
        self.ker_id = "<KER id>"
        self.ker_structure = type("K", (), {"aop_wiki_id": "<KER id>", "description": ""})()
        self.statements = []
