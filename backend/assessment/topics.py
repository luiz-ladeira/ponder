"""
Topic registry — the core of the Handbook-aligned redesign (design §1).

Each AOP-Wiki KER-page topic is a self-contained module. The registry replaces
the old hard-coded three-consideration pipeline: the orchestrator iterates only
the *selected* topics, synthesis topics auto-include their ``depends_on``, and
the report renders topics in registry (KER-page) order.

Nothing here counts evidence or assigns a number. ``rated`` topics produce a
qualitative ``ConfidenceLevel`` by Gemini reasoning; ``prose``/``applicability``
topics produce narrative/table output; ``structural`` topics are fetched from
AOP-Wiki; ``synthesis`` topics roll up other topics.

Essentiality is deliberately absent (Handbook §4B places it at the AOP level,
not on the KER page).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class TopicKind(str, Enum):
    STRUCTURAL = "structural"      # fetched from AOP-Wiki, no LLM rating (e.g. AOPs referencing)
    PROSE = "prose"               # reasoned narrative + refs, no L/M/H rating
    APPLICABILITY = "applicability"  # AOP-Wiki-style table + evidence call + refs
    RATED = "rated"               # L/M/H verdict + narrative + uncertainties
    SYNTHESIS = "synthesis"        # rolls up other topics (DOA, overall WoE)


@dataclass(frozen=True)
class Topic:
    key: str                       # "biological_plausibility"
    label: str                     # "Biological Plausibility"
    handbook_section: str          # "3G-i / Annex 1 #1"
    kind: TopicKind
    rated: bool                    # produces a ConfidenceLevel
    # A Europe PMC boolean clause ANDed with the KER mechanism query to build this
    # axis's OWN corpus pass. Non-empty ONLY for the axes that need a corpus the
    # mechanism query cannot produce: the three applicability axes (which need
    # taxon / sex / life-stage and conservation vocabulary the search prompt is
    # instructed to discard) and empirical support (concordance vocabulary).
    # Empty everywhere else — a hint no pass consumes is dead configuration, which
    # is what audit findings A5/A11 were about. Biological plausibility uses the
    # base query plus the date-relaxed pass (§3G-i); prose and synthesis topics
    # reason over the pooled corpus.
    retrieval_query_hint: str
    prompt_id: str                 # key into the prompt library (design §5)
    depends_on: tuple[str, ...] = ()   # synthesis topics name their inputs


# ── the 12-topic catalog (design §1), in KER-page render order ─────────────────

_TOPICS: tuple[Topic, ...] = (
    Topic(
        key="aops_referencing",
        label="AOPs Referencing Relationship",
        handbook_section="3C",
        kind=TopicKind.STRUCTURAL,
        rated=False,
        retrieval_query_hint="",
        prompt_id="aops_referencing",
    ),
    Topic(
        key="taxonomic_applicability",
        label="Taxonomic Applicability",
        handbook_section="3D",
        kind=TopicKind.APPLICABILITY,
        rated=False,
        retrieval_query_hint="(species OR taxon OR taxonomic OR \"model organism\" OR conservation OR ortholog* OR homolog* OR \"cross-species\")",
        prompt_id="applicability_taxonomic",
    ),
    Topic(
        key="sex_applicability",
        label="Sex Applicability",
        handbook_section="3D",
        kind=TopicKind.APPLICABILITY,
        rated=False,
        retrieval_query_hint="(male OR female OR sex OR \"sex-specific\" OR \"sexual dimorphism\" OR \"sex difference*\")",
        prompt_id="applicability_sex",
    ),
    Topic(
        key="life_stage_applicability",
        label="Life Stage Applicability",
        handbook_section="3D",
        kind=TopicKind.APPLICABILITY,
        rated=False,
        retrieval_query_hint="(\"life stage\" OR developmental OR juvenile OR adult OR neonatal OR embryo* OR larval OR prenatal OR postnatal OR aged)",
        prompt_id="applicability_life_stage",
    ),
    Topic(
        key="ker_description",
        label="KER Description",
        handbook_section="3E",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="",
        prompt_id="ker_description",
    ),
    Topic(
        key="evidence_strategy",
        label="Evidence Collection Strategy",
        handbook_section="3F",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="",
        prompt_id="evidence_strategy",
    ),
    Topic(
        key="biological_plausibility",
        label="Biological Plausibility",
        handbook_section="3G-i / Annex 1 #1",
        kind=TopicKind.RATED,
        rated=True,
        retrieval_query_hint="",
        prompt_id="biological_plausibility",
    ),
    Topic(
        key="empirical_support",
        label="Empirical Evidence",
        handbook_section="3G-ii / Annex 1 #3",
        kind=TopicKind.RATED,
        rated=True,
        retrieval_query_hint="(\"dose-response\" OR \"dose response\" OR \"benchmark dose\" OR temporal OR \"time course\" OR incidence OR concordance OR \"time point*\")",
        prompt_id="empirical_support",
    ),
    Topic(
        key="uncertainties_inconsistencies",
        label="Uncertainties and Inconsistencies",
        handbook_section="3G-ii / Annex 1 #3",
        kind=TopicKind.SYNTHESIS,
        rated=False,
        retrieval_query_hint="",
        prompt_id="uncertainties_inconsistencies",
        depends_on=('biological_plausibility', 'empirical_support', 'quantitative_understanding'),
    ),
    Topic(
        key="modulating_factors",
        label="Known Modulating Factors",
        # Reclassified from 3H. The Handbook treats known modulating factors as part
        # of the quantitative-understanding consideration (§3I): a factor that
        # changes the magnitude or timing of the downstream response is exactly what
        # makes a quantitative prediction conditional, which is what the Annex 2
        # descriptors are about. Filed under 3H it read as free-standing prose and —
        # worse — was produced after the rating that depends on it.
        handbook_section="3I",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="",
        prompt_id="modulating_factors",
    ),
    Topic(
        key="quantitative_understanding",
        label="Quantitative Understanding",
        handbook_section="3I / Annex 2",
        kind=TopicKind.SYNTHESIS,
        rated=True,
        # The axis finally gets a corpus pass of its own. It had an empty hint, so
        # every paper it reasoned over had been retrieved for the mechanism or the
        # concordance queries — and a paper carrying a BMD or a fitted model is not
        # the same paper as one describing a mechanism. The terms are the objects
        # the Annex 2 descriptors are defined in terms of, not synonyms for
        # "quantitative". Capped separately by MAX_QUANT_FULL_TEXT so this pass
        # cannot consume the main corpus budget.
        retrieval_query_hint=(
            '("benchmark dose" OR BMD OR BMDL OR EC50 OR IC50 OR ED50 OR "effective '
            'concentration" OR "dose-response model" OR "concentration-response '
            'model" OR "Hill equation" OR "slope factor" OR NOAEL OR LOAEL OR '
            'threshold OR "time course" OR "time-course" OR latency OR "quantitative '
            'relationship" OR "predictive model")'
        ),
        prompt_id="quantitative_understanding",
        # All four Annex 2 characteristics. modulating_factors joins the three
        # subsections because a documented modulator is a condition on any
        # quantitative prediction; expand_selection already pulls depends_on in, and
        # the descriptive phase of run_topics now guarantees they exist first.
        depends_on=('response_response_relationship', 'time_scale', 'feedback_loops',
                    'modulating_factors'),
    ),
    Topic(
        key="response_response_relationship",
        label="Response-response Relationship",
        handbook_section="3I / Annex 2",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="",
        prompt_id="response_response_relationship",
    ),
    Topic(
        key="time_scale",
        label="Time-scale",
        handbook_section="3I / Annex 2",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="",
        prompt_id="time_scale",
    ),
    Topic(
        key="feedback_loops",
        label="Known Feedforward/Feedback Loops",
        handbook_section="3I / Annex 2",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="",
        prompt_id="feedback_loops",
    ),
    Topic(
        key="domain_of_applicability",
        label="Domain of Applicability",
        handbook_section="3D / 4A",
        kind=TopicKind.SYNTHESIS,
        rated=False,
        retrieval_query_hint="",
        prompt_id="domain_of_applicability",
        depends_on=('taxonomic_applicability', 'sex_applicability', 'life_stage_applicability'),
    ),
    Topic(
        key="overall_ker_woe",
        label="Overall KER WoE",
        handbook_section="Annex 1",
        kind=TopicKind.SYNTHESIS,
        rated=True,
        retrieval_query_hint="",
        prompt_id="overall_ker_woe",
        depends_on=('biological_plausibility', 'empirical_support', 'quantitative_understanding'),
    ),
)


# Public registry, keyed and ordered.
TOPIC_REGISTRY: dict[str, Topic] = {t.key: t for t in _TOPICS}
TOPIC_ORDER: tuple[str, ...] = tuple(t.key for t in _TOPICS)

ALL_TOPIC_KEYS: list[str] = list(TOPIC_ORDER)


# ── helpers ────────────────────────────────────────────────────────────────────

def get_topic(key: str) -> Topic | None:
    return TOPIC_REGISTRY.get(key)


def rated_topic_keys() -> list[str]:
    return [t.key for t in _TOPICS if t.rated]


def expand_selection(selected: list[str] | None) -> list[str]:
    """
    Return the effective set of topics to run, in registry order.

    - ``None``/empty ⇒ all topics (default = evaluate everything).
    - synthesis topics auto-include their ``depends_on`` (selecting
      ``domain_of_applicability`` forces the three applicability modules;
      selecting ``overall_ker_woe`` forces the three rated axes).
    - unknown keys are dropped.
    """
    if not selected:
        return list(TOPIC_ORDER)

    chosen: set[str] = set()

    def _add(key: str) -> None:
        topic = TOPIC_REGISTRY.get(key)
        if topic is None or key in chosen:
            return
        chosen.add(key)
        for dep in topic.depends_on:
            _add(dep)

    for key in selected:
        _add(key)

    # Preserve registry order.
    return [k for k in TOPIC_ORDER if k in chosen]


def registry_payload() -> list[dict]:
    """JSON-serializable registry for the GET /topics endpoint and the setup UI."""
    return [
        {
            "key": t.key,
            "label": t.label,
            "handbook_section": t.handbook_section,
            "kind": t.kind.value,
            "rated": t.rated,
            "retrieval_query_hint": t.retrieval_query_hint,
            "depends_on": list(t.depends_on),
        }
        for t in _TOPICS
    ]
