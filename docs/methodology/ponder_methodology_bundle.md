# Ponder — backend methodology source bundle (for AOP-Wiki/Handbook fidelity audit)

> **Superseded. Do not read this as current code.** This bundle is a verbatim snapshot
> taken for one read-only audit, and the files it quotes have moved on. The
> `backend/assessment/prompts.py` section below is a 422-line file; the current file is
> 1,635 lines and its heading reads "Prompt library", not "Gemini prompt library". The
> bundle was written when Ponder ran on Google Gemini only; see the revised plan for the
> current provider set. Regenerating it from the current code is task NF-02.

Generated for a read-only audit. Each section is a repo file verbatim.


==========================================================================================
## FILE: backend/assessment/prompts.py  (422 lines)
==========================================================================================
```python
"""
Gemini prompt library — Handbook guidance reproduced VERBATIM (design §5).

Every Handbook guiding question and every L/M/H descriptor below is quoted
exactly from the OECD AOP Developers' Handbook (Annex 1, Annex 2, §3D). Prompts
must NOT paraphrase these — they are the rubric. The builder functions inject the
validated grounded evidence; the descriptors themselves are immutable constants.

Shared contract for rated prompts: reason to a verdict; **Not Specified** only
when there is no admissible supporting evidence; output JSON; cite inline; stay
strictly within the upstream→downstream KER. Placeholders: {up}, {dn}, {ker_id},
{evidence}, {study_records}.
"""

from __future__ import annotations

# ── shared system instruction fragments ────────────────────────────────────────

RATED_SYSTEM = (
    "You assess ONE KER ({up} → {dn}) in isolation. Reason over the grounded "
    "evidence; never count it. Stay strictly within the upstream→downstream KER. "
    "Output JSON only. Assign **Not Specified** only when there is no admissible "
    "supporting evidence."
)


# ── 5.1 biological_plausibility (§3G-i, Annex 1 #1) ─────────────────────────────

BIOLOGICAL_PLAUSIBILITY_DEFINING_QUESTION = (
    'Is there a mechanistic (i.e., structural or functional) relationship between '
    'KEupstream and KEdownstream consistent with established biological knowledge?'
)

# Handbook descriptors — reproduced VERBATIM (do not paraphrase).
BIOLOGICAL_PLAUSIBILITY_DESCRIPTORS = {
    "High": (
        "Extensive understanding based on extensive previous documentation and "
        "broad acceptance — an established mechanistic basis (canonical knowledge)."
    ),
    "Moderate": (
        "The KER is plausible based on analogy to accepted biological relationships "
        "but scientific understanding is not completely established."
    ),
    "Low": (
        "There is empirical support for a statistical association between the KEs, "
        "but the structural or functional relationship between them is not understood."
    ),
}


# ── 5.2 empirical_support (§3G-ii, Figure 9, Annex 1 #3) — by species ────────────

EMPIRICAL_SUPPORT_DEFINING_QUESTIONS = (
    'Does KEupstream occur at lower doses and earlier time points than KEdownstream; '
    'and at the same dose of stressor, is the incidence of KEupstream greater than '
    'that for KEdownstream? Are there inconsistencies in empirical support across '
    "taxa, species and stressors that don't align with the expected pattern?"
)

EMPIRICAL_SUPPORT_CONCORDANCE_PATTERNS = (
    "- Dose concordance: KEupstream impacted at doses ≤ those impacting KEdownstream.\n"
    "- Temporal concordance: KEupstream observed earlier than KEdownstream.\n"
    "- Incidence concordance: KEupstream affected in an equal or greater proportion\n"
    "  of the population than KEdownstream at the same dose/time."
)

# Handbook descriptors — reproduced VERBATIM.
EMPIRICAL_SUPPORT_DESCRIPTORS = {
    "High": (
        "Multiple studies showing dependent change in BOTH events following exposure "
        "to a wide range of specific stressors (extensive evidence for temporal, "
        "dose-response and incidence concordance) with no or few critical data gaps "
        "or conflicting data."
    ),
    "Moderate": (
        "Demonstrated dependent change in both events following exposure to a small "
        "number of specific stressors, with some evidence inconsistent with the "
        "expected pattern that can be explained by experimental design, technical "
        "considerations, differences among laboratories, etc."
    ),
    "Low": (
        "Limited or no studies reporting dependent change in both events following "
        "exposure to a specific stressor (endpoints never measured in the same study "
        "or not at all), and/or significant inconsistencies across taxa and species "
        "that don't align with the expected pattern."
    ),
}


# ── 5.3 quantitative_understanding (§3I, Annex 2) ───────────────────────────────

QUANTITATIVE_UNDERSTANDING_SUBELEMENTS = (
    "- Response-response relationship: form (linear/sigmoidal/threshold/etc.), any\n"
    "  equation or computational model, and the range of certainty of prediction.\n"
    "- Time-scale: lag between changes in {up} and {dn} (seconds/minutes/hours/days).\n"
    "- Known feedforward/feedback loops influencing this KER."
)

# Handbook (Annex 2) descriptors — reproduced VERBATIM.
QUANTITATIVE_UNDERSTANDING_DESCRIPTORS = {
    "High": (
        "Change in KEdownstream can be precisely predicted from a relevant measure of "
        "KEupstream; uncertainty can be precisely estimated from variability in "
        "KEupstream; known modulating factors and feedback/feedforward mechanisms are "
        "accounted for; the relationship generalises across the applicability domain."
    ),
    "Moderate": (
        "Change in KEdownstream can be precisely predicted from KEupstream, but "
        "uncertainty is influenced by factors other than variability in KEupstream; "
        "the description does not account for all known modulating factors and/or "
        "feedback/feedforward mechanisms; demonstrated for only a subset of the domain "
        "(e.g. a single species)."
    ),
    "Low": (
        "Only a qualitative or semi-quantitative prediction is possible; known "
        "modulating factors and/or feedback/feedforward mechanisms are not accounted "
        "for; demonstrated for only a narrow subset of the domain."
    ),
}


# ── 5.4 applicability (shared) — taxonomic / sex / life_stage (§2I, 3D) ──────────

# Handbook descriptors (§3D, KER-level) — reproduced VERBATIM.
APPLICABILITY_DESCRIPTORS = {
    "Low": (
        "By definition the Key Event must be measurable in the species/taxonomic group/"
        "life-stage/sex defined. No such measurement has been reported or shown "
        "experimentally (in vitro or in vivo) to date; however, one or more "
        "scientifically-based lines of evidence suggest the measurement could plausibly be "
        "made (e.g. in silico or bioinformatic evidence of protein or pathway conservation)."
    ),
    "Moderate": (
        "The measurement associated with the Key Event can plausibly be made for the "
        "species/taxonomic group/life-stage/sex, and there is at least some supporting "
        "in vitro or in vivo experimental evidence, although it may not involve direct "
        "measurement of the Key Event."
    ),
    "High": (
        "The measurement associated with the Key Event has been made repeatedly in vitro "
        "or in vivo and/or with multiple orthogonal methods for the species/taxonomic "
        "group/life-stage/sex."
    ),
}

APPLICABILITY_AXIS_LABEL = {
    "taxonomic_applicability": "taxonomic",
    "sex_applicability": "sex",
    "life_stage_applicability": "life-stage",
}


# ── 5.5 domain_of_applicability (synthesis, §3D / 4A) ───────────────────────────

DOMAIN_OF_APPLICABILITY_RULE = (
    "Apply the Handbook rule (§3D): the KER domain can never be broader than the more "
    "restrictive of its two KEs, and additionally requires conservation of the "
    "biological RELATIONSHIP, judged on three considerations:\n"
    "1. Structure — are the biological objects in both KEs present/conserved in the group?\n"
    "2. Function — are their functions and the measured processes conserved and relevant?\n"
    "3. Regulation — is the regulation of KEdownstream by KEupstream conserved in the group?"
)


# ── 5.10 overall_ker_woe (synthesis, retained) ──────────────────────────────────

OVERALL_WOE_GUIDANCE = (
    "Explain the integrated confidence call combining biological plausibility and "
    "empirical support: biological plausibility is the most influential consideration "
    "(Handbook §4C-i; Becker 2015), but a lack of empirical support or a genuine, "
    "unexplained inconsistency diminishes overall confidence (§4C-ii; Becker KER7). "
    "If a genuine inconsistency has been flagged, state that it downgrades the call. "
    "This combined value is a Ponder convenience, not a Handbook element."
)


# ── builders ───────────────────────────────────────────────────────────────────

def _descriptor_block(descriptors: dict[str, str]) -> str:
    # Render in High → Moderate → Low order regardless of dict order.
    order = ["High", "Moderate", "Low"]
    return "\n".join(f"- {k}: {descriptors[k]}" for k in order if k in descriptors)


def build_biological_plausibility_prompt(
    up: str, dn: str, ker_id: str, evidence: str,
) -> str:
    return (
        f"SYSTEM: You assess ONE KER ({up} → {dn}) in isolation. Reason over the grounded\n"
        f"evidence; never count it. Output JSON only.\n\n"
        f"DEFINING QUESTION (Handbook Annex 1):\n"
        f'"{BIOLOGICAL_PLAUSIBILITY_DEFINING_QUESTION}"\n'
        f"Also weigh: is the directionality supported, and are the KEs at appropriate\n"
        f"levels of biological organisation?\n\n"
        f"RATE using these Handbook descriptors VERBATIM:\n"
        f"{_descriptor_block(BIOLOGICAL_PLAUSIBILITY_DESCRIPTORS)}\n\n"
        f"EVIDENCE:\n{evidence}\n\n"
        f"Reason explicitly about the mechanism (mediators, receptors, pathways), then\n"
        f"return:\n"
        f'{{"rating":"High|Moderate|Low|Not Specified",\n'
        f' "narrative":"<mechanistic rationale, inline (Author, Year) citations>",\n'
        f' "uncertainties":"<gaps in the structural/functional account; note any\n'
        f"   unexplained inconsistency and whether it is explicable by assay/species>\"}}"
    )


def build_quantitative_understanding_prompt(
    up: str, dn: str, ker_id: str, evidence: str,
) -> str:
    sub = QUANTITATIVE_UNDERSTANDING_SUBELEMENTS.replace("{up}", up).replace("{dn}", dn)
    return (
        f"SYSTEM: Assess the quantitative understanding of ONE KER ({up} → {dn}): how\n"
        f"precisely the state of {dn} can be predicted from the measured state of {up}.\n"
        f"Output JSON only.\n\n"
        f"Address these sub-elements (Handbook §3I) within the narrative:\n{sub}\n\n"
        f"RATE using these Handbook (Annex 2) descriptors VERBATIM:\n"
        f"{_descriptor_block(QUANTITATIVE_UNDERSTANDING_DESCRIPTORS)}\n\n"
        f"EVIDENCE:\n{evidence}\n\n"
        f"Return:\n"
        f'{{"rating":"High|Moderate|Low|Not Specified",\n'
        f' "response_response":"<form + model/equation + prediction certainty, grounded>",\n'
        f' "time_scale":"<grounded>",\n'
        f' "feedback_loops":"<grounded, or \'none reported\'>",\n'
        f' "narrative":"<synthesis, inline citations>",\n'
        f' "uncertainties":"<grounded>"}}'
    )


def build_empirical_support_prompt(
    up: str, dn: str, ker_id: str, study_records: str, evidence: str = "",
) -> str:
    """Full §5.2 by-species concordance prompt. ``study_records`` carries the
    per-species StudyEvidenceRecords; ``evidence`` is optional supporting context."""
    return (
        f"SYSTEM: You assess empirical support for ONE KER ({up} → {dn}). Empirical support\n"
        f"is about CONCORDANCE between the two KEs, not about either KE alone. Reason\n"
        f"species-by-species. Output JSON only.\n\n"
        f"DEFINING QUESTIONS (Handbook Annex 1):\n"
        f'"{EMPIRICAL_SUPPORT_DEFINING_QUESTIONS}"\n\n'
        f"The three concordance patterns to test (Handbook §3G-ii):\n"
        f"{EMPIRICAL_SUPPORT_CONCORDANCE_PATTERNS}\n\n"
        f"RATE using these Handbook descriptors VERBATIM:\n"
        f"{_descriptor_block(EMPIRICAL_SUPPORT_DESCRIPTORS)}\n\n"
        f"PER-SPECIES STUDY RECORDS (each field is verbatim-grounded):\n{study_records}\n\n"
        + (f"ADDITIONAL GROUNDED EVIDENCE:\n{evidence}\n\n" if evidence else "")
        + "For each species, state whether dose/temporal/incidence concordance holds, is\n"
        "violated, or is untestable (endpoints not co-measured). When a pattern is\n"
        "violated, judge whether it is a genuine contradiction or explicable by design /\n"
        "assay sensitivity (Handbook §3G-iii). Then return:\n"
        "Set genuine_unexplained_inconsistency=true ONLY when a violated dose/temporal/\n"
        "incidence pattern is a GENUINE contradiction of the KER \u2014 not explicable by\n"
        "species / assay sensitivity / dose range / lab differences (Handbook \u00a73G-iii);\n"
        "otherwise false. Then return:\n"
        '{"rating":"High|Moderate|Low|Not Specified",\n'
        ' "by_species":[{"species":"...","dose":"holds|violated|untestable",\n'
        '   "temporal":"...","incidence":"...","note":"<grounded>"}],\n'
        ' "genuine_unexplained_inconsistency": false,\n'
        ' "narrative":"<overall concordance reasoning, inline citations>",\n'
        ' "uncertainties":"<data gaps, untestable patterns, unexplained inconsistencies>"}'
    )


def build_applicability_prompt(axis: str, up: str, dn: str, passages: str) -> str:
    return (
        f"SYSTEM: Assess the {axis} APPLICABILITY of ONE KER ({up} \u2192 {dn}) — i.e. for which\n"
        f"{axis} groups the Key Events can be MEASURED, and with what confidence. Scan the\n"
        f"FULL-TEXT passages below for whether the KE measurement has been MADE (in vitro / in\n"
        f"vivo, and by which methods) in each group, versus only PLAUSIBLE from conservation /\n"
        f"in-silico evidence. Reason; do not count. Output JSON only.\n\n"
        f"Assign the confidence call using these Handbook \u00a73D applicability descriptors VERBATIM:\n"
        f"{_descriptor_block(APPLICABILITY_DESCRIPTORS)}\n\n"
        f"IMPORTANT: applicability is about whether the KE is MEASURABLE / has been measured in the\n"
        f"group — NOT about causal dose-response / temporal / incidence concordance between the two\n"
        f"KEs (that is the separate Empirical Support topic). Do not conflate them.\n\n"
        f"FULL-TEXT PASSAGES:\n{passages}\n\n"
        f"Give an OVERALL {axis} applicability call for this KER plus one row per supported group.\n"
        f"Emit a row ONLY for a group that is actually named in the retrieved passages above; do\n"
        f"NOT invent groups or add one inferred solely from general conservation with no passage\n"
        f"mentioning it. Each row MUST carry at least one reference drawn from those passages.\n"
        f"If nothing is found, set no_evidence=true and overall_rating=\"Low\".\n"
        f'{{"overall_rating":"High|Moderate|Low",\n'
        f' "narrative":"<overall reasoned call, grounded, with (Author Year) citations>",\n'
        f' "uncertainties":"<gaps limiting the applicability call>",\n'
        f' "no_evidence": false,\n'
        f' "rows":[{{"term":"<species/sex/life-stage>","ncbi_id":"<if taxon, else null>",\n'
        f'   "species":"<for SEX or LIFE-STAGE rows: the organism the measurement was made in '
        f'(scientific or common name, e.g. \'Mus musculus\' or \'rat\'); for taxonomic rows leave null>",\n'
        f'   "evidence":"High|Moderate|Low",\n'
        f'   "references":[{{"label":"Author Year","pmcid":"PMC..."}}],\n'
        f'   "note":"<what was measured/shown in this group, or conservation-only>"}}]}}'
    )


def build_domain_of_applicability_prompt(
    up: str, dn: str, tax_rows: str, sex_rows: str, life_rows: str
) -> str:
    return (
        f"SYSTEM: Synthesise the overall biological domain of applicability of ONE KER\n"
        f"({up} → {dn}) from the taxonomic, sex, and life-stage applicability tables below.\n"
        f"Output JSON only.\n\n"
        f"{DOMAIN_OF_APPLICABILITY_RULE}\n\n"
        f"INPUT TABLES:\nTaxonomic: {tax_rows}\nSex: {sex_rows}\nLife-stage: {life_rows}\n\n"
        f"Return:\n"
        f'{{"narrative":"<applicable domain + structure/function/regulation reasoning>",\n'
        f' "most_restrictive":"<the bounding group and why>",\n'
        f' "uncertainties":"<groups where regulation conservation is unknown>"}}'
    )


def build_ker_description_prompt(up: str, dn: str, evidence: str, assessment_digest: str = "") -> str:
    digest_block = (
        f"ASSESSMENT SO FAR — per-topic ratings and findings to INTEGRATE (summarise the whole\n"
        f"assessment; do not merely restate each line):\n{assessment_digest}\n\n"
        if assessment_digest.strip() else ""
    )
    return (
        f"SYSTEM: Write the descriptive summation of ONE KER ({up} → {dn}) that opens an AOP-Wiki\n"
        f"KER page. It must be a COMPLETE but CONCISE summary of the WHOLE assessment — flowing\n"
        f"prose of 2–4 short paragraphs, NOT a list. State what change in {up} leads to what change\n"
        f"in {dn}; the mechanistic basis (biological plausibility); the degree of empirical and\n"
        f"quantitative support; and where the linkage is known to apply (taxonomic/sex/life-stage).\n"
        f"Convey the strength of each strand in words (e.g. \"well supported\", \"limited evidence\",\n"
        f"\"not yet quantified\") WITHOUT printing the High/Moderate/Low labels. Do NOT re-describe\n"
        f"the KEs themselves; do NOT reference other KERs or AOPs. Ground every specific claim with\n"
        f"inline (Author, Year) citations drawn from the evidence. Output JSON.\n\n"
        f"{digest_block}"
        f"GROUNDED EVIDENCE (for citations):\n{evidence}\n\n"
        f'{{"narrative":"<complete-but-summary description integrating the assessment>",\n'
        f' "uncertainties":"<the most consequential uncertainties and limitations ACROSS the whole\n'
        f'   assessment that bound this description — not a generic disclaimer>"}}'
    )


def build_modulating_factors_prompt(up: str, dn: str, evidence: str) -> str:
    return (
        f"SYSTEM: Extract ONLY modulating factors with solid evidence that they alter the\n"
        f"quantitative response-response relationship of ONE KER ({up} → {dn}). Do NOT list\n"
        f"plausible-but-unevidenced factors. Output JSON:\n"
        f"EVIDENCE:\n{evidence}\n\n"
        f'{{"rows":[{{"factor":"<e.g. Age>","details":"<class/subset>",\n'
        f'  "effect_on_ker":"<e.g. increases sensitivity 4-fold / delays onset 5-10 d>",\n'
        f'  "references":[{{"label":"Author Year","pmcid":"PMC..."}}]}}],\n'
        f' "no_evidence": false}}'
    )


def build_uncertainties_synthesis_prompt(up: str, dn: str, per_topic: str) -> str:
    return (
        f"SYSTEM: Synthesise the 'Uncertainties and Inconsistencies' section for ONE KER\n"
        f"({up} \u2192 {dn}), per the AOP-Wiki KER-page structure and OECD Handbook \u00a73G-ii.\n"
        f"Below are the uncertainties each assessed topic recorded. Produce a SINGLE coherent\n"
        f"summary that (a) groups related uncertainties, (b) foregrounds genuine INCONSISTENCIES\n"
        f"(conflicting findings; non-concordant dose/temporal/incidence evidence), and (c) names\n"
        f"the data gaps that most limit confidence. Do NOT invent new uncertainties \u2014 synthesise\n"
        f"ONLY what is given, attributing each point to its source topic in parentheses. Output JSON:\n"
        f"PER-TOPIC UNCERTAINTIES:\n{per_topic}\n\n"
        f'{{"narrative":"<grouped synthesis; attribute each point to its topic>",\n'
        f'  "uncertainties":"<the single dominant residual uncertainty for this KER>"}}'
    )


def build_overall_woe_prompt(
    up: str, dn: str, bp_rating: str, bp_narrative: str,
    emp_rating: str, emp_narrative: str, qu_rating: str, qu_narrative: str,
) -> str:
    return (
        f"SYSTEM: Provide the overall Weight of Evidence narrative for ONE KER, given the\n"
        f"three rated axes below. Output JSON (narrative only — the RATING is fixed by the\n"
        f"deterministic rule, not by you):\n"
        f"Biological Plausibility: {bp_rating} — {bp_narrative}\n"
        f"Empirical Support:       {emp_rating} — {emp_narrative}\n"
        f"Quantitative Understanding: {qu_rating} — {qu_narrative}\n"
        f"{OVERALL_WOE_GUIDANCE} Return:\n"
        f'{{"narrative":"...", "uncertainties":"<the dominant residual uncertainty>"}}'
    )


# Per-subtopic focused QU passes (Handbook 3I / Annex 2): each writes a fuller,
# self-contained grounded paragraph for ONE dimension, rather than reusing the one
# short field from the combined QU rating pass.
_QU_SUBTOPIC_FOCUS = {
    "response_response_relationship": (
        "the FORM of the response-response relationship between a change in {up} and the "
        "resulting change in {dn} (e.g. linear, threshold, sigmoidal, saturating), any "
        "dose/concentration-response model or equation reported, the quantitative range "
        "studied, and how precisely {dn} can be predicted from a measured {up}"),
    "time_scale": (
        "the TEMPORAL relationship: how rapidly a change in {up} is followed by a change in "
        "{dn} (lag / latency), the duration or persistence of the effect, and whether the "
        "timing was directly measured or only inferred"),
    "feedback_loops": (
        "any FEEDFORWARD or FEEDBACK loops that modulate this KER (e.g. homeostatic "
        "compensation, receptor down-regulation, hormonal feedback); state 'None reported' "
        "plainly if the retrieved literature describes none"),
}
_QU_SUBTOPIC_LABEL = {
    "response_response_relationship": "Response-response relationship",
    "time_scale": "Time-scale",
    "feedback_loops": "Known feedforward/feedback loops influencing this KER",
}


def build_qu_subtopic_prompt(sub_key: str, up: str, dn: str, evidence: str, qu_hint: str = "") -> str:
    """Focused grounded narrative for ONE Quantitative-Understanding dimension."""
    focus = _QU_SUBTOPIC_FOCUS.get(sub_key, "").replace("{up}", up).replace("{dn}", dn)
    label = _QU_SUBTOPIC_LABEL.get(sub_key, sub_key)
    hint = ("PRIOR QU NOTE (verify and EXPAND; do not merely repeat):\n" + qu_hint + "\n\n"
            if (qu_hint or "").strip() else "")
    header = (
        "SYSTEM: Write the '" + label + "' subsection of the Quantitative Understanding of ONE KER\n"
        "(" + up + " \u2192 " + dn + ") for an AOP-Wiki KER page (Handbook \u00a73I / Annex 2). Focus ONLY on\n"
        + focus + ".\n"
        "Write ONE concise, self-contained paragraph grounded ONLY in the evidence below, with\n"
        "inline (Author, Year) citations. Do NOT invent dose values, time constants, equations or\n"
        "feedback not present in the evidence. If the retrieved literature does not characterise\n"
        "this dimension, say so plainly in one sentence. Output JSON only.\n\n"
    )
    schema = (
        '{"narrative":"<focused grounded paragraph, or an explicit not-characterised statement>",\n'
        ' "uncertainties":"<what remains unquantified for this specific dimension>"}'
    )
    return header + hint + "EVIDENCE:\n" + evidence + "\n\n" + schema

```


==========================================================================================
## FILE: backend/assessment/verdict_engine.py  (776 lines)
==========================================================================================
```python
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
    - ``ordinal_cross_check`` advisory anchor (independent-source count), logged
      never enforced; used as the fallback when the LLM call fails
    - the BP-anchored ``priority_rollup`` for the overall WoE
    - sticky human overrides

  LLM-REASONED (temperature 0, one call per rated topic + one for the overall
  narrative): the H/M/L rating, narrative + uncertainties, and topic-specific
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
import os
from typing import Any, Callable

from backend.models import (
    ConfidenceLevel,
    ConsiderationResult,
    EvaluationRecord,
    EvidenceConfidence,
    GroundedStatement,
    StatementStatus,
    TailoredBHAssessment,
    TopicResult,
)
from . import prompts

log = logging.getLogger(__name__)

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


# Qualitative rubric for the orthogonal evidence_confidence axis (Collier 2003).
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
    ctx = build_evidence_context(record)
    # Per-species study records feed the empirical_support concordance prompt (§5.2).
    from .study_extractor import format_study_records
    ctx["study_records"] = format_study_records(record.study_records)
    cross_check = ordinal_cross_check(ctx)
    _model = model or os.environ.get("GEMINI_MODEL", _MODEL_DEFAULT)

    # Construct an LLM client lazily (tests inject a fake).
    client = _ensure_client(client, api_key)

    axis_results: dict[str, ConsiderationResult] = {}
    topic_results: dict[str, TopicResult] = {}
    # The three rated axes are independent LLM passes; run them concurrently
    # (Phase-2 latency) — each generate_content is gated by the global Gemini
    # limiter. The overall WoE is computed only after all three return. Results
    # are collected in RATED_AXES order, so the output is identical to the serial
    # walk. Set ENABLE_CONCURRENT_AXES=0 to force serial.
    _concurrent = (
        os.environ.get("ENABLE_CONCURRENT_AXES", "1").strip().lower()
        not in ("0", "false", "no", "")
    )
    if _concurrent and len(RATED_AXES) > 1:
        import concurrent.futures as _cf
        with _cf.ThreadPoolExecutor(max_workers=len(RATED_AXES)) as _ex:
            _futs = {
                axis: _ex.submit(
                    _resolve_rated_topic, axis, ctx, record, client, cross_check, progress_cb, _model,
                )
                for axis in RATED_AXES
            }
            for axis in RATED_AXES:
                cr, tr = _futs[axis].result()
                axis_results[axis] = cr
                topic_results[axis] = tr
    else:
        for axis in RATED_AXES:
            cr, tr = _resolve_rated_topic(
                axis, ctx, record, client, cross_check, progress_cb, _model,
            )
            axis_results[axis] = cr
            topic_results[axis] = tr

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
    topic_results["overall_ker_woe"] = TopicResult(
        topic_key="overall_ker_woe", kind="synthesis", rating=overall_rating,
        narrative=overall_note,
        uncertainties=_overall_uncertainties(bp, emp, qu),
    )

    rationale = _build_rollup_rationale(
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
        m = meta_by_pmcid.get(pmcid, {})
        authors = m.get("authors", [])
        year = m.get("year", "n.d.")
        if authors:
            last = authors[0].split()[-1] if authors[0].split() else authors[0]
            return f"{last} et al., {year}" if len(authors) > 1 else f"{last}, {year}"
        return f"{pmcid}, {year}"

    cite_map: dict[str, str] = {s.span.pmcid: _cite(s.span.pmcid) for s in admissible}

    def _summ(s: GroundedStatement) -> dict:
        return {
            "id": s.id,
            "claim": s.claim,
            "pmcid": s.span.pmcid,
            "quote": s.span.verbatim_quote,
            "cite": cite_map.get(s.span.pmcid, s.span.pmcid),
        }

    considerations: dict[str, dict] = {}
    for axis in RATED_AXES:
        relevant = [s for s in admissible if normalize_key(s.consideration_key) == axis]
        supporting = [s for s in relevant if s.supports]
        counter = [s for s in relevant if not s.supports]
        considerations[axis] = {
            "supporting": [_summ(s) for s in supporting],
            "counter": [_summ(s) for s in counter],
            "n_sources": len({s.span.pmcid for s in supporting}),
            "has_counter": len(counter) > 0,
            "supporting_ids": [s.id for s in supporting],
            "counter_ids": [s.id for s in counter],
        }

    return {
        "considerations": considerations,
        "cite_map": cite_map,
        "ker_id": record.ker_structure.aop_wiki_id or record.ker_id,
        "upstream": record.upstream_ke.title,
        "downstream": record.downstream_ke.title,
    }


def ordinal_cross_check(ctx: dict) -> dict[str, ConfidenceLevel]:
    """
    Deterministic, advisory ordinal anchor — NO numbers exposed in the output.
    Counter-independent: 0 srcs → Not Specified, 1 → Low, 2 → Moderate, ≥3 → High.
    """
    out: dict[str, ConfidenceLevel] = {}
    for axis, c in ctx["considerations"].items():
        n = c["n_sources"]
        if n == 0:
            out[axis] = ConfidenceLevel.NOT_SPECIFIED
        elif n >= 3:
            out[axis] = ConfidenceLevel.HIGH
        elif n == 2:
            out[axis] = ConfidenceLevel.MODERATE
        else:
            out[axis] = ConfidenceLevel.LOW
    return out


# Integrated BP\u00d7empirical confidence matrix (rows = biological plausibility,
# columns = empirical support). Empirical "Low" and "Not Specified" share the Low
# column (Becker et al. 2015 KER7: strong plausibility + no empirical data → Moderate).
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
    _L: {"High": _M, "Moderate": _L, "Low": _L},
}


def _emp_column(emp: ConfidenceLevel) -> str:
    """Empirical rating → matrix column. Not Specified shares the Low column."""
    if emp == ConfidenceLevel.HIGH:
        return "High"
    if emp == ConfidenceLevel.MODERATE:
        return "Moderate"
    return "Low"  # Low OR Not Specified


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

    # Guardrail 1: BP unassessable → overall unassessable.
    if bp == ConfidenceLevel.NOT_SPECIFIED:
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
        cr = ConsiderationResult(
            rating=ConfidenceLevel.NOT_SPECIFIED,
            evidence_confidence=EvidenceConfidence.INSUFFICIENT,
            narrative=_no_ev,
            uncertainties=_counter_uncertainties(c),
            supporting_statement_ids=[],
            counter_statement_ids=counter_ids,
        )
        tr = TopicResult(
            topic_key=axis, kind="rated", rating=ConfidenceLevel.NOT_SPECIFIED,
            narrative=cr.narrative, uncertainties=cr.uncertainties,
            supporting_statement_ids=[], counter_statement_ids=counter_ids,
            no_evidence=True, extra={"evidence_confidence": cr.evidence_confidence.value},
        )
        return cr, tr

    llm = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
    rating = _parse_rating(llm.get("rating"), cross_check.get(axis))
    conf = _parse_confidence(None, c["n_sources"])
    narrative = _as_text(llm.get("narrative")) or (
        f"Rated {rating.value} over {len(supporting_ids)} supporting and "
        f"{len(counter_ids)} counter statement(s)."
    )
    if c["has_counter"]:
        uncertainties = _as_text(llm.get("uncertainties")) or _counter_uncertainties(c)
    else:
        uncertainties = _as_text(llm.get("uncertainties")) or (
            "No admissible counter-evidence was identified; absence of "
            "contradiction is noted but does not by itself raise the rating."
        )

    cr = ConsiderationResult(
        rating=rating,
        evidence_confidence=conf,
        narrative=narrative,
        uncertainties=uncertainties,
        supporting_statement_ids=supporting_ids,
        counter_statement_ids=counter_ids,
    )

    # Topic-specific structured payload.
    extra: dict = {"evidence_confidence": conf.value}
    for k in ("response_response", "time_scale", "feedback_loops"):
        if k in llm:
            extra[k] = _as_text(llm[k])          # free-text → coerce list/obj to str
    # Empirical-support axis: a genuine, §3G-iii-reasoned inconsistency that the
    # integrated roll-up uses to downgrade the overall call (absent → False).
    if "genuine_unexplained_inconsistency" in llm:
        extra["genuine_inconsistency"] = bool(llm.get("genuine_unexplained_inconsistency"))
    if "by_species" in llm:
        extra["by_species"] = llm["by_species"]  # structured list of dicts, keep as-is

    tr = TopicResult(
        topic_key=axis, kind="rated", rating=rating, narrative=narrative,
        methods="", uncertainties=uncertainties,
        supporting_statement_ids=supporting_ids, counter_statement_ids=counter_ids,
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
    if has_genuine_inconsistency:
        note += (
            " A genuine, unexplained empirical inconsistency was flagged (§3G-iii), "
            "downgrading the indicator by one level."
        )
    note += (
        f" Axis ratings: BP={bp.rating.value}, empirical={emp.rating.value}, "
        f"QU={qu.rating.value} → confidence summary indicator={authoritative.value}."
    )
    return authoritative, note


# ── LLM calls ───────────────────────────────────────────────────────────────────

def _ensure_client(client: Any | None, api_key: str) -> Any | None:
    if client is not None:
        return client
    if not api_key:
        return None
    try:
        from google import genai as _genai
        return _genai.Client(api_key=api_key)
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not construct genai client: %s", exc)
        return None


def _format_evidence(c: dict) -> str:
    lines: list[str] = []
    lines.append("Supporting evidence:")
    for x in c["supporting"]:
        lines.append(f"  + ({x['cite']}) {x['claim']}  \"{x['quote'][:160]}\"")
    lines.append("Counter-evidence:")
    if c["counter"]:
        for x in c["counter"]:
            lines.append(f"  − ({x['cite']}) {x['claim']}  \"{x['quote'][:160]}\"")
    else:
        lines.append("  (none admissible)")
    return "\n".join(lines)


def _build_topic_prompt(axis: str, ctx: dict) -> str:
    up, dn, ker_id = ctx["upstream"], ctx["downstream"], ctx["ker_id"]
    c = ctx["considerations"][axis]
    evidence = _format_evidence(c)
    if axis == "biological_plausibility":
        return prompts.build_biological_plausibility_prompt(
            up, dn, ker_id, evidence)
    if axis == "quantitative_understanding":
        return prompts.build_quantitative_understanding_prompt(
            up, dn, ker_id, evidence)
    if axis == "empirical_support":
        # Real per-species StudyEvidenceRecords drive the concordance reasoning;
        # grounded statements are passed as supplementary context.
        study_records = ctx.get("study_records") or (
            "(no per-species study records could be grounded; reason over the "
            "grounded evidence below)"
        )
        return prompts.build_empirical_support_prompt(
            up, dn, ker_id, study_records=study_records, evidence=evidence,
        )
    raise ValueError(f"No prompt builder for rated axis {axis!r}")


def _llm_topic_verdict(
    axis: str, ctx: dict, client: Any | None,
    progress_cb: Callable[[str], None] | None, model: str | None = None,
) -> dict:
    """One temperature-0 reasoning pass for a single rated topic. Returns {} on
    any failure (deterministic gates + ordinal anchor still produce a result)."""
    if client is None:
        return {}
    prompt = _build_topic_prompt(axis, ctx)
    try:
        from google.genai import types as _types
        resp = gated_generate(
            client,
            model=model or os.environ.get("GEMINI_MODEL", _MODEL_DEFAULT),
            contents=prompt,
            config=_types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=8192,
                response_mime_type="application/json",
                system_instruction=_VERDICT_SYSTEM_INSTRUCTION,
            ),
        )
        text = (resp.text or "").strip()
        return json.loads(text) if text else {}
    except Exception as exc:  # noqa: BLE001 — verdict must degrade gracefully
        log.warning("LLM verdict for %s failed (non-fatal): %s", axis, exc)
        if progress_cb:
            progress_cb(f"  ⚠ verdict reasoning failed for {axis} ({exc}); using ordinal anchor.")
        return {}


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
    )
    try:
        from google.genai import types as _types
        resp = gated_generate(
            client,
            model=model or os.environ.get("GEMINI_MODEL", _MODEL_DEFAULT),
            contents=prompt,
            config=_types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=4096,
                response_mime_type="application/json",
                system_instruction=_VERDICT_SYSTEM_INSTRUCTION,
            ),
        )
        text = (resp.text or "").strip()
        return json.loads(text) if text else {}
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
        return "No dominant residual uncertainty recorded."
    return "Dominant residual uncertainties across the rated axes: " + " | ".join(parts)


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
    disagreements = []
    for axis, cr in (
        ("biological_plausibility", bp),
        ("empirical_support", emp),
        ("quantitative_understanding", qu),
    ):
        anchor = cross_check.get(axis)
        if anchor is not None and anchor != cr.rating:
            disagreements.append(f"{axis}: LLM={cr.rating.value}, ordinal-anchor={anchor.value}")
    if disagreements:
        lines.append(
            "  Advisory ordinal cross-check disagreements (LLM verdict retained): "
            + "; ".join(disagreements)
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
        f"by {ov.overridden_by} ({ov.timestamp:%Y-%m-%d}): {ov.rationale}"
    )
    return cr.model_copy(update={
        "rating": ov.rating,
        "uncertainties": (
            cr.uncertainties
            + f"\n[Human override: rated {ov.rating.value} by {ov.overridden_by} — {ov.rationale}]"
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
        f"overall: {rating.value} → {ov.rating.value} by {ov.overridden_by} "
        f"({ov.timestamp:%Y-%m-%d}): {ov.rationale}"
    )
    return ov.rating, note + f" [Human override: {ov.rating.value} by {ov.overridden_by}.]"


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
    """Coerce an LLM field that should be prose into a string. Gemini sometimes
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


def _counter_uncertainties(c: dict) -> str:
    if not c["counter"]:
        return "No counter-evidence statements identified."
    parts = [f"[{i+1}] ({x['cite']}) {x['claim'][:200]}" for i, x in enumerate(c["counter"])]
    return (
        f"{len(c['counter'])} counter-evidence statement(s) identified "
        "(Handbook §3G-iii: assess whether the inconsistency is explicable by "
        "species/assay/dose differences or a genuine contradiction):\n"
        + "\n".join(parts)
    )


def _parse_rating(value: Any, fallback: ConfidenceLevel | None) -> ConfidenceLevel:
    if isinstance(value, str):
        try:
            return ConfidenceLevel(value.strip())
        except ValueError:
            pass
    return fallback or ConfidenceLevel.NOT_SPECIFIED


def _parse_confidence(value: Any, n_sources: int | None = None) -> EvidenceConfidence:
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

```


==========================================================================================
## FILE: backend/assessment/topic_engine.py  (692 lines)
==========================================================================================
```python
"""
Topic engine — produces TopicResults for the non-rated Handbook topics
(design §5.4–§5.8): applicability (taxonomic / sex / life-stage), domain of
applicability, KER description, known modulating factors, and the deterministic
evidence-collection-strategy record.

The rated axes (biological_plausibility, empirical_support,
quantitative_understanding) and the overall WoE are produced by
``verdict_engine.derive_ratings``; this module fills in everything else so the
report can render every selected topic.

Every prose/applicability topic emits a mandatory ``uncertainties`` field (an
empty uncertainties field is a defect). LLM calls degrade gracefully: with no
client (or on failure) the topic reports ``no_evidence`` / a deterministic note
rather than raising.

Europe PMC reference links use the canonical article URL
``https://europepmc.org/article/PMC/<id>``.
"""

from __future__ import annotations

import json
import os
import logging
from backend.llm_concurrency import gated_generate
from typing import Any, Callable

from backend.models import (
    ConfidenceLevel,
    EvaluationRecord,
    StatementStatus,
    TopicResult,
)
from . import prompts
from .topics import TopicKind, expand_selection
from .ker_page_order import TOPIC_LABELS

log = logging.getLogger(__name__)

_MODEL_DEFAULT = "gemini-2.5-flash"
# Model for this run — set by run_topics() from the configured GEMINI_MODEL so
# every per-topic LLM call uses the model the user chose (not a hardcoded default).
_ACTIVE_MODEL: str | None = None


def _concurrent_axes_enabled() -> bool:
    """Phase-2 latency: run the independent applicability axes concurrently.
    Default ON; set ENABLE_CONCURRENT_AXES=0 to force the serial walk."""
    return os.environ.get("ENABLE_CONCURRENT_AXES", "1").strip().lower() not in ("0", "false", "no", "")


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
) -> None:
    """
    Produce TopicResults for the selected prose/applicability/synthesis topics and
    store them on ``record.topic_results`` (mutation). Rated topics and the
    structural ``aops_referencing`` topic are skipped (handled elsewhere).
    """
    global _ACTIVE_MODEL
    _ACTIVE_MODEL = model or os.environ.get("GEMINI_MODEL", _MODEL_DEFAULT)
    selected = expand_selection(record.topics_selected)
    evidence = _evidence_pool(record)
    up = record.upstream_ke.title
    dn = record.downstream_ke.title
    methods = _methods_line(record, methods_meta)

    def _log(msg: str) -> None:
        if progress_cb:
            progress_cb(msg)

    # Applicability axes first (DOA depends on them). These three LLM calls are
    # independent, so they run concurrently (Phase-2) — gated by the global Gemini
    # limiter inside each generate_content. Results are assigned in canonical order
    # so record.topic_results is identical to the serial walk.
    _app_axes = [a for a in ("taxonomic_applicability", "sex_applicability", "life_stage_applicability") if a in selected]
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

    if "modulating_factors" in selected:
        record.topic_results["modulating_factors"] = _modulating_factors_topic(
            up, dn, evidence, methods, client, _log,
        )

    if "domain_of_applicability" in selected:
        record.topic_results["domain_of_applicability"] = _domain_of_applicability_topic(
            record, up, dn, methods, client, _log,
        )

    if "evidence_strategy" in selected:
        record.topic_results["evidence_strategy"] = _evidence_strategy_topic(
            record, methods_meta,
        )

    if "aops_referencing" in selected:
        record.topic_results["aops_referencing"] = _aops_referencing_topic(record, _log)

    # Quantitative-understanding subtopics — each its OWN focused grounded pass
    # (seeded by the short field from the combined QU rating), rendered as separate
    # AOP-Wiki sections. One LLM call per selected subtopic.
    qu_tr = record.topic_results.get("quantitative_understanding")
    qu_extra = (qu_tr.extra if qu_tr else {}) or {}
    _QU_SUBTOPICS = (
        ("response_response_relationship", "response_response"),
        ("time_scale", "time_scale"),
        ("feedback_loops", "feedback_loops"),
    )
    for sub_key, extra_key in _QU_SUBTOPICS:
        if sub_key in selected:
            record.topic_results[sub_key] = _qu_subtopic(
                sub_key, extra_key, qu_extra, qu_tr, up, dn, evidence, client, _log,
            )

    # Uncertainties & Inconsistencies — synthesis rolling up every topic's uncertainties
    # (must run LAST so prose/applicability/rated results are already populated).
    if "uncertainties_inconsistencies" in selected:
        record.topic_results["uncertainties_inconsistencies"] = _uncertainties_synthesis_topic(
            record, up, dn, methods, client, _log,
        )

    # KER Description — a COMPLETE-but-summary synthesis of the whole assessment. Runs LAST
    # so the digest can draw on every rated/applicability/prose/synthesis topic above.
    if "ker_description" in selected:
        record.topic_results["ker_description"] = _ker_description_topic(
            record, up, dn, evidence, methods, client, _log,
        )

    # Stamp all topic-table references with PubMed-preferred links (single pass).
    _stamp_reference_urls(record)


def _aops_referencing_topic(record: EvaluationRecord, log_cb) -> TopicResult:
    """Structural topic (design §6) — no LLM. Resolves which AOPs reference this KER
    via the native AOP-Wiki JSON feeds (SPARQL fallback), rendered as id + title +
    hyperlink. Degrades to a clear note when AOP-Wiki is unreachable."""
    log_cb("  topic: AOPs referencing relationship (AOP-Wiki)…")
    ker_id = record.ker_structure.aop_wiki_id or record.ker_id
    rows: list[dict] = []
    method = "AOP-Wiki not consulted."
    # Prefer the authoritative in-memory snapshot: it holds the full AOP↔KER graph,
    # whereas the live per-entity JSON feeds expose NO reverse KER→AOP index. Fall
    # back to the live resolver only when no snapshot contains this KER.
    from backend.ingestion.aopwiki import get_active_snapshot
    snap = get_active_snapshot()
    try:
        if snap is not None and snap.find_ker(ker_id) is not None:
            rows = snap.aops_referencing_ker(ker_id)
            try:
                from backend.api.settings_mgr import snapshot_release_label
                _snap_label = snapshot_release_label(snap.version)
            except Exception:  # noqa: BLE001 — provenance label is best-effort
                _snap_label = f"id {snap.version}"
            method = f"Resolved from the local AOP-Wiki snapshot ({_snap_label})."
        else:
            from backend.ingestion.aopwiki_native import resolve_referencing_aops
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
        uncertainties=(
            "AOP-Wiki is a structure source only (its causality ratings are never "
            "read). Referencing AOPs reflect the AOP-Wiki state at lookup time."
        ),
        no_evidence=no_evidence,
    )


# ── evidence helpers ────────────────────────────────────────────────────────────

def _evidence_pool(record: EvaluationRecord) -> str:
    """Flatten all admissible grounded statements into a cited evidence block."""
    admissible = [s for s in record.statements if s.status != StatementStatus.REJECTED]
    meta = {m["pmcid"]: m for m in (record.articles_metadata or [])}

    def _cite(pmcid: str) -> str:
        m = meta.get(pmcid, {})
        authors = m.get("authors", [])
        year = m.get("year", "n.d.")
        if authors:
            last = authors[0].split()[-1] if authors[0].split() else authors[0]
            return f"{last} et al., {year}" if len(authors) > 1 else f"{last}, {year}"
        return f"{pmcid}, {year}"

    if not admissible:
        return "(no grounded evidence retrieved for this KER)"
    lines = []
    for s in admissible:
        pmcid = s.span.pmcid
        lines.append(f"- ({_cite(pmcid)}) [{pmcid}] {s.claim}  \"{s.span.verbatim_quote[:160]}\"")
    return "\n".join(lines)


def _methods_line(record: EvaluationRecord, methods_meta: dict | None) -> str:
    pc = record.prisma_counts or {}
    terms = "; ".join(record.search_terms_used[:3]) if record.search_terms_used else "—"
    screened = pc.get("fulltext_retrieved", len(record.pmcids_retrieved))
    window = (methods_meta or {}).get("date_window", "Open Access, retrieved literature")
    return (
        f"Query terms: {terms}. Window: {window}. "
        f"Sources screened (full text): {screened}. Open Access only."
    )


# ── LLM plumbing ────────────────────────────────────────────────────────────────

def _str(value: Any) -> str | None:
    """Coerce an LLM output value to str — handles list, None, and str uniformly."""
    if value is None:
        return None
    if isinstance(value, list):
        return " ".join(str(v) for v in value)
    return str(value)


def _llm_json(client: Any | None, prompt: str) -> dict:
    if client is None:
        return {}
    try:
        from google.genai import types as _types
        resp = gated_generate(
            client,
            model=_ACTIVE_MODEL or os.environ.get("GEMINI_MODEL", _MODEL_DEFAULT),
            contents=prompt,
            config=_types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=8192,
                response_mime_type="application/json",
                system_instruction=_TOPIC_SYSTEM_INSTRUCTION,
            ),
        )
        text = (resp.text or "").strip()
        return json.loads(text) if text else {}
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
_APPLICABILITY_RATINGS = {
    "high": ConfidenceLevel.HIGH, "moderate": ConfidenceLevel.MODERATE, "low": ConfidenceLevel.LOW,
}


def _format_passages(passages: list, record: EvaluationRecord) -> str:
    """Render retrieved full-text passages as a cited evidence block."""
    meta = {m["pmcid"]: m for m in (record.articles_metadata or [])}

    def _cite(pmcid: str) -> str:
        m = meta.get(pmcid, {})
        authors = m.get("authors", []); year = m.get("year", "n.d.")
        if authors:
            last = authors[0].split()[-1] if authors[0].split() else authors[0]
            return f"{last} et al., {year}" if len(authors) > 1 else f"{last}, {year}"
        return f"{pmcid}, {year}"

    def _pmcid(p) -> str:
        # RetrievedPassage carries pmcid on its span/paragraph, not directly.
        for attr in ("span", "paragraph"):
            obj = getattr(p, attr, None)
            if obj is not None and getattr(obj, "pmcid", None):
                return obj.pmcid
        return getattr(p, "pmcid", "") or ""

    if not passages:
        return "(no full-text passages retrieved for this axis)"
    lines = []
    for p in passages:
        pm = _pmcid(p)
        quote = (getattr(p, "quote", "") or "")[:400]
        lines.append(f'- ({_cite(pm)}) [{pm}] "{quote}"')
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
    out = _llm_json(client, prompts.build_applicability_prompt(axis_label, up, dn, corpus))
    rows = _attach_ref_urls(out.get("rows") or [])
    # Resolve the real NCBI Taxonomy ID + browser link deterministically (the LLM
    # routinely omits it). Taxonomic rows resolve from the term (the term IS the
    # species); sex rows resolve from the per-row ``species`` the measurement was
    # made in, and the term is composed as "Sex — Species" so each row carries a
    # real, linkable taxon. Best-effort; never fails a run.
    if axis in ("taxonomic_applicability", "sex_applicability") and rows:
        try:
            from backend.retrieval.taxonomy import fill_taxon_ids
            if axis == "taxonomic_applicability":
                fill_taxon_ids(rows)
            else:  # sex: resolve from the named species, then compose the display term
                fill_taxon_ids(rows, name_key="species")
                for r in rows:
                    sp = str(r.get("species") or "").strip()
                    sex = str(r.get("term") or "").strip()
                    if sp and sex and sp.lower() not in sex.lower():
                        r["term"] = f"{sex} \u2014 {sp}"
        except Exception as _texc:  # noqa: BLE001 — resolution must never fail a run
            log.warning("taxon-id resolution skipped (non-fatal): %s", _texc)
    no_evidence = bool(out.get("no_evidence", not rows)) or not rows
    rating = None if no_evidence else _APPLICABILITY_RATINGS.get(
        str(out.get("overall_rating", "")).strip().lower()
    )
    narrative = _str(out.get("narrative")) or (
        f"No {axis_label} applicability evidence (KE measurement) was found in the retrieved "
        f"full-text literature." if no_evidence else
        f"{axis_label.capitalize()} applicability assessed for {len(rows)} group(s)."
    )
    uncertainties = _str(out.get("uncertainties")) or (
        "Applicability is bounded by the retrieved Open Access literature; absence of "
        "a group here reflects absence of retrieved evidence, not biological exclusion."
    )
    return TopicResult(
        topic_key=axis, kind=TopicKind.APPLICABILITY.value, rating=rating,
        narrative=narrative, table_rows=rows, methods=f"{methods} {source_note}".strip(),
        uncertainties=uncertainties, no_evidence=no_evidence,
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

    prompt = prompts.build_domain_of_applicability_prompt(
        up, dn, _rows(tax), _rows(sex), _rows(life),
    )
    out = _llm_json(client, prompt)
    narrative = out.get("narrative") or (
        "Domain of applicability synthesised from the taxonomic, sex, and life-stage "
        "applicability tables (Handbook §3D): the KER domain can be no broader than the "
        "more restrictive of its two KEs and additionally requires conservation of the "
        "relationship (structure, function, regulation)."
    )
    extra = {}
    if out.get("most_restrictive"):
        extra["most_restrictive"] = out["most_restrictive"]
    uncertainties = _str(out.get("uncertainties")) or (
        "Groups where conservation of the regulation of the downstream KE by the upstream "
        "KE is unknown remain outside the demonstrated domain."
    )
    return TopicResult(
        topic_key="domain_of_applicability", kind=TopicKind.SYNTHESIS.value, rating=None,
        narrative=narrative, methods=methods, uncertainties=uncertainties, extra=extra,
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
    prompt = prompts.build_ker_description_prompt(up, dn, evidence, digest)
    out = _llm_json(client, prompt)
    narrative = out.get("narrative") or (
        f"Describes how a change in {up} leads to a change in {dn}, to the extent the "
        f"retrieved Open Access literature supports."
    )
    uncertainties = _str(out.get("uncertainties")) or (
        "The retrieved literature may not yet specify the magnitude/persistence of the "
        "change with precision."
    )
    return TopicResult(
        topic_key="ker_description", kind=TopicKind.PROSE.value, rating=None,
        narrative=narrative, methods=methods, uncertainties=uncertainties,
    )


# ── known modulating factors (§5.7) ──────────────────────────────────────────────

def _modulating_factors_topic(
    up: str, dn: str, evidence: str, methods: str, client: Any | None, log_cb,
) -> TopicResult:
    log_cb("  topic: known modulating factors…")
    prompt = prompts.build_modulating_factors_prompt(up, dn, evidence)
    out = _llm_json(client, prompt)
    rows = _attach_ref_urls(out.get("rows") or [])
    no_evidence = bool(out.get("no_evidence", not rows)) or not rows
    narrative = (
        "No modulating factors with solid evidence were found in the retrieved Open "
        "Access literature." if no_evidence else
        f"{len(rows)} modulating factor(s) with supporting evidence."
    )
    uncertainties = _str(out.get("uncertainties")) or (
        "Only factors with solid evidence of altering the response-response relationship "
        "are listed; plausible-but-unevidenced modifiers are deliberately excluded."
    )
    return TopicResult(
        topic_key="modulating_factors", kind=TopicKind.PROSE.value, rating=None,
        narrative=narrative, table_rows=rows, methods=methods,
        uncertainties=uncertainties, no_evidence=no_evidence,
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
        f"- Date window: {meta.get('date_window', 'last 15 years; biological plausibility relaxed (§3G-i)')}.",
    ]
    _search_q = (record.topic_queries or {}).get("search")
    if _search_q:
        lines.append("- Search strategy (one query; also run date-unrestricted for biological plausibility, §3G-i):")
        lines.append(f"    · {_search_q[:300]}")
    lines += [
        f"- MeSH synonym expansion: {'applied' if meta.get('mesh_expand', True) else 'not applied'}.",
        f"- Records identified: {pc.get('identified', 0)}; "
        f"after OA + date filter: {pc.get('after_date_oa_filter', 0)}; "
        f"full texts retrieved: {pc.get('fulltext_retrieved', 0)}; "
        f"sources with ≥1 grounded statement: {pc.get('with_statement') or _with_stmt}; "
        f"total grounded statements: {pc.get('total_statements') or _total_stmt}.",
        "- Tools: Europe PMC REST search + fullTextXML, JATS chunker, hybrid "
        "BM25+embedding retrieval, Gemini grounded-statement extraction.",
    ]
    narrative = "\n".join(lines)
    uncertainties = (
        "This is the realised collection record, not a pre-registered protocol; coverage "
        "is bounded by the Open Access subset and the retrieval caps in effect."
    )
    return TopicResult(
        topic_key="evidence_strategy", kind=TopicKind.PROSE.value, rating=None,
        narrative=narrative, methods=_methods_line(record, methods_meta),
        uncertainties=uncertainties,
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
                 up: str, dn: str, evidence: str, client: Any | None, log_cb) -> TopicResult:
    """One QU subsection as its OWN focused, grounded narrative (dedicated LLM pass),
    seeded by the short field from the combined QU rating. Falls back to that field,
    then to a no-evidence note, when the LLM is unavailable or finds nothing."""
    label = TOPIC_LABELS.get(sub_key, sub_key)
    hint = _str(qu_extra.get(extra_key)) or ""
    log_cb(f"  topic: {label} (focused QU subsection)\u2026")
    out = _llm_json(client, prompts.build_qu_subtopic_prompt(sub_key, up, dn, evidence, hint))
    narrative = _str(out.get("narrative")) or hint
    uncertainties = _str(out.get("uncertainties")) or (
        "Quantitative detail is bounded by what the retrieved literature reports; many KERs "
        "lack a formal quantitative model, characterised time-course, or documented feedback."
    )
    no_evidence = not (narrative or "").strip()
    if no_evidence:
        narrative = (f"No {label.lower()} could be resolved from the retrieved Open Access "
                     f"literature for this KER.")
    return TopicResult(
        topic_key=sub_key, kind=TopicKind.PROSE.value, rating=None,
        narrative=narrative,
        methods="Focused grounded assessment of this dimension (Handbook \u00a73I / Annex 2).",
        uncertainties=uncertainties,
        supporting_statement_ids=(list(qu_tr.supporting_statement_ids) if qu_tr else []),
        counter_statement_ids=(list(qu_tr.counter_statement_ids) if qu_tr else []),
        no_evidence=no_evidence,
    )


# ── uncertainties & inconsistencies (synthesis, §3G-ii) ───────────────────────────

# Topics whose per-topic uncertainties feed the synthesis (exclude meta / self /
# the QU subtopics, whose uncertainty text is a shared boilerplate).
_UNC_EXCLUDE = {
    "uncertainties_inconsistencies", "evidence_strategy", "aops_referencing",
    "response_response_relationship", "time_scale", "feedback_loops",
}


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
    no_evidence = not parts
    if no_evidence:
        return TopicResult(
            topic_key="uncertainties_inconsistencies", kind=TopicKind.SYNTHESIS.value,
            rating=None,
            narrative="No per-topic uncertainties were recorded to synthesise.",
            methods=methods,
            uncertainties="Synthesis is empty because no upstream topic reported uncertainties.",
            no_evidence=True,
        )
    per_topic = "\n".join(parts)
    out = _llm_json(client, prompts.build_uncertainties_synthesis_prompt(up, dn, per_topic))
    narrative = _str(out.get("narrative")) or (
        "Synthesis of per-topic uncertainties (LLM unavailable — concatenated):\n" + per_topic
    )
    residual = _str(out.get("uncertainties")) or (
        "Coverage is bounded by the Open Access subset and the retrieval caps in effect."
    )
    return TopicResult(
        topic_key="uncertainties_inconsistencies", kind=TopicKind.SYNTHESIS.value,
        rating=None, narrative=narrative, methods=methods, uncertainties=residual,
        supporting_statement_ids=support, counter_statement_ids=counter,
        no_evidence=False,
    )

```


==========================================================================================
## FILE: backend/assessment/assessor.py  (910 lines)
==========================================================================================
```python
"""
KER assessor: orchestrates a Gemini function-calling loop to gather grounded
statements (supporting AND counter-evidence) for the three tailored-BH
considerations, then hands off to verdict_engine.derive_ratings for the
qualitative verdict. No numeric scoring; no original Bradford Hill phase.
Uses the current google-genai SDK (google.genai).
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from typing import Any, Callable

from google import genai
from backend.llm_concurrency import gated_generate
from google.genai import types

from backend.models import (
    EvaluationRecord,
    GroundedStatement,
    PassageSpan,
    StatementStatus,
)
from backend.api.settings_mgr import get_cap
from backend.llm_config import thinking_config_for
from backend.retrieval.passage_store import PassageStore
from backend.assessment.grounding_diagnostics import GroundingDiagnosticsSession
from .verdict_engine import derive_ratings

log = logging.getLogger(__name__)

_MODEL_DEFAULT = "gemini-2.5-flash"
_MAX_ITER = 40  # 3 tailored-BH considerations × ~2-3 retrieve+add cycles each
_MAX_STMTS_PER_KEY = 15  # cap supporting statements per consideration to avoid runaway


def build_search_query(
    ker_id: str,
    upstream_title: str,
    downstream_title: str,
    ker_description: str | None,
    api_key: str,
    model: str | None = None,
    progress_cb=None,
    evidence_collection_strategy: str | None = None,
    filter_experimental_only: bool = False,
) -> tuple[str, str | None]:
    """
    Ask Gemini to generate an optimised Europe PMC search query for this KER.
    Returns (query, mechanism_rationale). Falls back to a simple
    title-concatenation query if the call fails or the response is malformed.

    Uses structured JSON output (response_mime_type='application/json') so the
    mechanism reasoning and the query string arrive in separate fields and the
    full reasoning blob is never passed to EPMC as the query.
    """
    import json as _json
    import re as _re

    _model = model or os.environ.get("GEMINI_MODEL", _MODEL_DEFAULT)
    fallback = f"{upstream_title} {downstream_title} key event relationship causality"
    if not api_key:
        return fallback, None
    try:
        client = genai.Client(api_key=api_key)
        if evidence_collection_strategy and evidence_collection_strategy.strip():
            ecs_block = (
                f"\n## Evidence Collection Strategy (from AOP-Wiki KER author) — CONTEXT ONLY\n"
                f"{evidence_collection_strategy.strip()[:1200]}\n"
                f"Use this only as CONTEXT to inform the mechanism extraction. Do NOT copy "
                f"it verbatim and do NOT inherit AOP-specific scoping from it unless that scoping "
                f"is intrinsic to the mechanism itself.\n"
            )
        else:
            ecs_block = (
                f"\n## Evidence Collection Strategy\n"
                f"No strategy was provided by the KER author. Reason from first principles about "
                f"the direct mechanistic link.\n"
            )
        prompt = (
            f"You are a biomedical literature search expert specialising in toxicology and "
            f"adverse outcome pathways (AOPs).\n\n"
            f"## Key Event Relationship being assessed\n"
            f"KER ID: {ker_id}\n"
            f"Upstream Key Event (cause): {upstream_title}\n"
            f"Downstream Key Event (effect): {downstream_title}\n"
            f"KER Description: {(ker_description or 'Not provided.')[:800]}\n"
            f"{ecs_block}\n"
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
        response = client.models.generate_content(
            model=_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                max_output_tokens=4096,
                temperature=0.0,
                thinking_config=thinking_config_for(_model),
                response_mime_type="application/json",
            ),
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
    Build a Europe PMC query per rated/applicability topic (design §2): the KER
    mechanism query plus the topic's retrieval hint. Returns {topic_key: query}.
    Only rated + applicability topics get their own query (prose/synthesis/structural
    topics reason over the shared corpus or are deterministic).
    """
    from .topics import TOPIC_REGISTRY, TopicKind, expand_selection

    selected = expand_selection(topics_selected)
    out: dict[str, str] = {}
    for key in selected:
        topic = TOPIC_REGISTRY.get(key)
        if topic is None:
            continue
        if topic.kind not in (TopicKind.RATED, TopicKind.APPLICABILITY):
            continue
        hint = (topic.retrieval_query_hint or "").strip()
        out[key] = f"({base_query}) AND ({hint})" if hint else base_query
    return out


def topic_date_window(topic_key: str, default_years: int | None = 15) -> int | None:
    """Biological plausibility relaxes the publication-date window (Handbook §3G-i)."""
    return None if topic_key == "biological_plausibility" else default_years


class KERAssessor:
    """
    Drives a Gemini function-calling loop to:
    1. Retrieve supporting + counter passages per tailored-BH consideration.
    2. Ground every claim in a verified verbatim span.
    3. Hand off to verdict_engine.derive_ratings for the qualitative verdict.
    """

    def __init__(self, api_key: str, passage_store: PassageStore, model: str | None = None,
                 extraction_model: str | None = None, verdict_model: str | None = None,
                 client: Any | None = None) -> None:
        self._api_key = api_key
        self._client = client or genai.Client(api_key=api_key)
        self._model = model or os.environ.get("GEMINI_MODEL", _MODEL_DEFAULT)
        # Per-stage routing (latency): fast gather/extraction vs reasoning verdict.
        # Each falls back to the single configured model when not split.
        self._extraction_model = extraction_model or self._model
        self._verdict_model = verdict_model or self._model
        self._ps = passage_store
        self._tools = self._build_tools()
        # Grounding instrumentation (PRISMA per-phase exclusions + funnel).
        self._reject_quote_not_found = 0
        self._reject_paragraph_not_found = 0
        self._reanchored = 0       # near-miss quotes rescued by fuzzy re-anchoring
        self._candidate_count = 0  # add_grounded_statement calls (proposed statements)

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

        # Seed with reused statement-bank evidence (origin='bank') so the gather loop
        # is aware of them, they count toward per-axis coverage, and they land in the
        # verdict pool alongside fresh Europe PMC evidence.
        statements: list[GroundedStatement] = list(seed_statements or [])
        for s in statements:
            record.statements.append(s)
        if statements and progress_cb:
            progress_cb(f"  Seeded {len(statements)} reused statement(s) from the statement bank.")

        from backend.api.settings_mgr import get_flag
        # Gather toward up to the per-key cap of SUPPORTING statements on each axis,
        # drawing from as many distinct papers as possible — NOT minimal 1-per-axis
        # coverage. Optionally shard the corpus into parallel gather agents (merged).
        target_per_key = max(1, get_cap("MAX_STMTS_PER_KEY"))
        _n_shards = get_cap("GATHER_SHARDS")
        if get_flag("ENABLE_SHARDED_GATHER") and _n_shards > 1 and len(record.pmcids_retrieved) > 1:
            self._sharded_gather(
                record, statements, progress_cb, cancel_check, diagnostics,
                target_per_key, _n_shards,
            )
        else:
            self._gather(record, statements, progress_cb, cancel_check, diagnostics, target_per_key)
        # Record the grounding funnel for PRISMA accounting + diagnostics.
        accepted = len(statements)
        record.prisma_counts["candidate_statements"] = self._candidate_count
        record.prisma_counts["statements_reanchored"] = self._reanchored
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
            progress_cb(
                f"Grounding funnel: {self._candidate_count} proposed → {accepted} accepted "
                f"({self._reanchored} re-anchored, "
                f"{self._reject_quote_not_found + self._reject_paragraph_not_found} rejected)."
            )

        # Empirical concordance: extract grounded per-species study records (design §3)
        # before the verdict so the §5.2 prompt can reason concordance over them.
        from backend.assessment.topics import expand_selection
        if "empirical_support" in expand_selection(record.topics_selected):
            if progress_cb:
                progress_cb("Extracting per-species study records (concordance)…")
            from .study_extractor import extract_study_records
            record.study_records = extract_study_records(
                record, self._ps, self._client, progress_cb=progress_cb,
                model=self._extraction_model,
            )

        # Single-pass qualitative verdict over the gathered evidence (rated axes).
        if progress_cb:
            progress_cb("Deriving qualitative ratings (Handbook §3G/§3I descriptors)…")
        record.tailored_bh = derive_ratings(
            record, api_key=self._api_key, progress_cb=progress_cb, client=self._client,
            model=self._verdict_model,
        )
        # Prose / applicability / synthesis topics (design §5.4–§5.8).
        if progress_cb:
            progress_cb("Assessing applicability + prose topics…")
        from .topic_engine import run_topics
        run_topics(
            record, client=self._client, api_key=self._api_key, progress_cb=progress_cb,
            passage_store=self._ps,  # applicability scans the full-text corpus
            model=self._verdict_model,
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
        iter_count = 0
        for _ in range(_eff_max_iter):
            iter_count += 1
            if cancel_check and cancel_check():
                if progress_cb:
                    progress_cb("⛔ Assessment cancelled by user.")
                break

            # Supporting-statement counts per axis drive the termination target.
            supp = {k: 0 for k in _TBH_KEYS}
            for s in statements:
                if s.supports and s.consideration_key in supp:
                    supp[s.consideration_key] += 1
            if all(supp[k] >= target_per_key for k in _TBH_KEYS):
                if progress_cb:
                    progress_cb(f"  Reached target of {target_per_key} supporting statements per axis.")
                break

            tool_config = types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode="ANY",
                    allowed_function_names=_EVIDENCE_TOOLS,
                )
            )
            _retry_delays = [5, 15, 30]
            for _attempt, _delay in enumerate([0] + _retry_delays):
                if _delay:
                    if progress_cb:
                        progress_cb(f"  ⚠ Gemini 503 — retrying in {_delay}s (attempt {_attempt + 1}/{len(_retry_delays) + 1})…")
                    time.sleep(_delay)
                try:
                    response = gated_generate(
                        self._client,
                        model=self._extraction_model,
                        contents=history,
                        config=types.GenerateContentConfig(
                            tools=self._tools,
                            tool_config=tool_config,
                            system_instruction=_SYSTEM_INSTRUCTION,
                        ),
                    )
                    break
                except Exception as _exc:
                    _is_transient = "UNAVAILABLE" in str(_exc) or "503" in str(_exc)
                    if _attempt < len(_retry_delays) and _is_transient:
                        continue
                    raise
            else:
                raise RuntimeError("Gemini API unavailable after retries — please try again shortly.")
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
            if len(statements) == prev_total:
                stall += 1
                if stall >= _STALL_LIMIT:
                    if progress_cb:
                        progress_cb(f"  No new statements in {stall} iterations — concluding gathering.")
                    break
            else:
                stall = 0
            prev_total = len(statements)

    def _sharded_gather(
        self, record: EvaluationRecord, statements: list[GroundedStatement],
        progress_cb, cancel_check, diagnostics: GroundingDiagnosticsSession | None,
        target_per_key: int, n_shards: int,
    ) -> None:
        """Parallel evidence gather: split the full-text corpus into ``n_shards``
        by ranked pmcid (whole papers, round-robin), run an independent gather agent
        per shard concurrently (each gated by the global Gemini limiter), then merge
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
                client=self._client,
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
            self._reanchored += sub._reanchored
            self._reject_quote_not_found += sub._reject_quote_not_found
            self._reject_paragraph_not_found += sub._reject_paragraph_not_found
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
        passages = self._ps.retrieve(inp["query"], top_k=int(inp.get("top_k", 8)))
        return {
            "passages": [
                {
                    "pmcid": p.span.pmcid,
                    "section_xpath": p.span.section_xpath,
                    "paragraph_index": p.span.paragraph_index,
                    "score": round(p.hybrid_score, 3),
                    "text_preview": p.paragraph.text[:400],
                    "quote": p.quote,
                    "char_start": p.span.char_start,
                    "char_end": p.span.char_end,
                }
                for p in passages
            ]
        }

    def _tool_add_statement(
        self, inp: dict, record: EvaluationRecord,
        statements: list[GroundedStatement], progress_cb,
        diagnostics: GroundingDiagnosticsSession | None = None,
    ) -> dict:
        self._candidate_count += 1
        key = str(inp.get("consideration_key", ""))
        supporting = bool(inp.get("supports", True))
        existing = [s for s in statements if s.consideration_key == key and s.supports == supporting]
        cap = get_cap("MAX_STMTS_PER_KEY")
        if len(existing) >= cap:
            return {"error": f"Cap reached ({cap} {'+' if supporting else '−'} statements for {key}). Move to next consideration."}

        pmcid = str(inp["pmcid"])
        quote = str(inp["verbatim_quote"])
        para_idx = int(inp["paragraph_index"])

        candidates = [
            p for p in self._ps._paragraphs
            if p.pmcid == pmcid and p.paragraph_index == para_idx
        ]
        if not candidates:
            self._reject_paragraph_not_found += 1
            reason = f"Paragraph {pmcid} §{para_idx} not in index"
            if diagnostics:
                diagnostics.log_validation_step("paragraph_found", False, reason)
                diagnostics.log_final_decision(False, reason, inp)
            if progress_cb:
                progress_cb(f"  ✗ REJECT: {pmcid} §{para_idx} not in index")
            return {"error": "Paragraph not found — statement rejected (no verified span)."}

        if diagnostics:
            diagnostics.log_validation_step("paragraph_found", True, f"Found {pmcid} §{para_idx}")

        # Try to find the quote in the paragraph
        offsets = candidates[0].span_for_quote(quote)
        if offsets is None:
            self._reject_quote_not_found += 1
            reason = f"Quote not found verbatim in {pmcid} §{para_idx}: '{quote[:80]}'"
            if diagnostics:
                diagnostics.log_validation_step("quote_found", False, reason,
                    expected=f"verbatim substring of '{candidates[0].text[:80]}...'",
                    actual=f"'{quote}'")
                diagnostics.log_final_decision(False, reason, inp)
            if progress_cb:
                progress_cb(f"  ✗ REJECT: quote not found verbatim in {pmcid} §{para_idx}: {quote[:80]!r}")
            return {"error": f"Quote not found verbatim in {pmcid} §{para_idx} — statement rejected."}

        if diagnostics:
            diagnostics.log_validation_step("quote_found", True, f"Span [{offsets[0]}:{offsets[1]}]")

        # Store the REAL source substring, never the model's wording. This keeps the
        # no-quote-without-span invariant exact across every grounding tier — including
        # the fuzzy re-anchoring tier, where the model's quote was only a near-miss.
        true_quote = candidates[0].text[offsets[0]:offsets[1]]
        if true_quote != quote:
            self._reanchored += 1
            if progress_cb:
                progress_cb(f"  ↪ re-anchored quote to verbatim source in {pmcid} §{para_idx}")

        # Dedup: don't re-add a statement already present (e.g. a reused bank seed)
        # for the same consideration + exact span.
        for existing_s in statements:
            if (
                existing_s.consideration_key == key
                and existing_s.span
                and existing_s.span.pmcid == pmcid
                and existing_s.span.paragraph_index == para_idx
                and existing_s.span.char_start == offsets[0]
                and existing_s.span.char_end == offsets[1]
            ):
                return {"ok": True, "statement_id": existing_s.id,
                        "note": "Already in the evidence pool (duplicate skipped)."}

        span = PassageSpan(
            pmcid=pmcid,
            section_xpath=str(inp["section_xpath"]),
            paragraph_index=para_idx,
            char_start=offsets[0],
            char_end=offsets[1],
            verbatim_quote=true_quote,
        )
        # Europe PMC's publication type is authoritative for the source paper's
        # design (RCT / clinical trial / guideline / review / meta-analysis) — the
        # LLM vocabulary lacks these and defaults them to "Observational". Prefer
        # EPMC when it is specific; keep the LLM's guess (in vitro/vivo/silico) when
        # EPMC gives only a generic tag (e.g. "Journal Article").
        from backend.retrieval.epmc import study_type_from_pubtypes
        _llm_study_type = str(inp.get("study_type", "")).strip()
        _meta = next((m for m in (record.articles_metadata or []) if m.get("pmcid") == pmcid), None)
        _study_type = study_type_from_pubtypes((_meta or {}).get("pub_types")) or _llm_study_type
        stmt = GroundedStatement(
            id=str(uuid.uuid4()),
            evaluation_id=record.id,
            consideration_key=str(inp["consideration_key"]),
            claim=str(inp["claim"]),
            span=span,
            study_design_tier=int(inp.get("study_design_tier", 3)),
            study_type=_study_type,
            supports=bool(inp["supports"]),
            status=StatementStatus.PENDING,
        )
        statements.append(stmt)
        record.statements.append(stmt)
        if diagnostics:
            diagnostics.log_final_decision(True, "All validations passed", {
                "claim": stmt.claim,
                "pmcid": pmcid,
                "para_idx": para_idx,
            })
        if progress_cb:
            sign = "+" if stmt.supports else "−"
            progress_cb(f"  [{sign}] {stmt.consideration_key}")
        return {"statement_id": stmt.id, "ok": True}

    # ── helpers ───────────────────────────────────────────────────────────────

    def _build_context(self, record: EvaluationRecord) -> str:
        ker = record.ker_structure
        up, dn = record.upstream_ke, record.downstream_ke
        return (
            self._bank_seed_block(record) +
            f"## KER BEING ASSESSED: {ker.id}\n\n"
            f"### Upstream Key Event (CAUSE)\n"
            f"ID: {up.id} | Title: {up.title}\n{up.description[:600]}\n\n"
            f"### Downstream Key Event (EFFECT)\n"
            f"ID: {dn.id} | Title: {dn.title}\n{dn.description[:600]}\n\n"
            f"### AOP-Wiki KER Description\n{ker.description or 'Not provided.'}\n\n"
            + (
                f"### AOP-Wiki Evidence Collection Strategy\n"
                f"{ker.evidence_collection_strategy.strip()[:1000]}\n"
                f"(This describes the search approach recommended by the KER author. "
                f"Use it to prioritise relevant study types and terminology.)\n\n"
                if ker.evidence_collection_strategy and ker.evidence_collection_strategy.strip()
                else ""
            )
            + "---\n"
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
            "ON-MECHANISM ONLY: ground a passage as SUPPORT only when it concerns the upstream KE's OWN\n"
            "mechanism acting on the downstream KE in the SAME direction. Evidence from the OPPOSITE\n"
            "perturbation (antagonist/inhibitor of an agonism/activation upstream KE) or from a DIFFERENT\n"
            "molecular node is NOT support — treat it as counter-evidence or a modulating factor.\n\n"
            "For EACH axis, call retrieve_passages with targeted queries about the "
            "DIRECT link between the two KEs, then call add_grounded_statement for every "
            "relevant passage — both supporting (supports=true) and counter-evidence "
            "(supports=false).\n\n"
            "GATHER THOROUGHLY — do NOT stop at one statement per axis. Aim to add as "
            "many well-grounded statements as the evidence supports for each axis, drawn "
            "from as MANY DISTINCT papers as possible (vary your retrieve_passages queries "
            "to surface different papers). Broad coverage across the indexed literature is "
            "the goal; a single statement per axis is far too thin.\n\n"
            "COUNTER-EVIDENCE (sought and reported when available):\n"
            "  For EACH of the 3 rated axes, actively SEARCH for\n"
            "  counter-evidence (supports=false) and add it when it exists. Try queries like:\n"
            "    '[downstream KE] NOT caused by [upstream KE]'\n"
            "    '[upstream KE] anti-inflammatory OR inhibit'\n"
            "    'criticism OR limitation OR conflicting [upstream KE] [downstream KE]'\n"
            "  Counter-evidence is surfaced in each consideration's uncertainties\n"
            "  (Phillips & Goodman 2004). The system does NOT withhold a rating solely\n"
            "  because no counter-evidence was found — absence of contradiction is noted,\n"
            "  not penalised. If genuine counter-evidence exists, you must report it.\n\n"
            "STUDY TYPE — classify the SOURCE paper (from the full text you are reading):\n"
            "  Tag each statement with study_type, choosing the single best fit:\n"
            "    'Systematic review', 'Meta-analysis', 'Narrative review', 'Practice guideline',\n"
            "    'Experimental — randomized controlled trial', 'Experimental — clinical trial',\n"
            "    'Experimental — in vivo', 'Experimental — in vitro', 'Experimental — ex vivo',\n"
            "    'In silico', 'Observational', 'Case report', or 'Other'.\n"
            "  (Europe PMC's publication type is used as the authoritative label when it is\n"
            "  specific; your choice is the fallback for papers tagged only 'Journal Article'.)\n"
            "  Judge from the paper's Methods/design, not just its title. A canonical,\n"
            "  well-established mechanism may legitimately be grounded in review articles\n"
            "  for biological plausibility.\n\n"
            "RULES:\n"
            "  - Quotes must be verbatim — the server rejects any quote it cannot verify\n"
            "  - Keep all evidence strictly within the scope of the two KEs above\n"
        )

    def _bank_seed_block(self, record: EvaluationRecord) -> str:
        """Summarise reused statement-bank evidence already in the pool so the model
        supplements rather than re-derives it. Empty when nothing was reused."""
        seeds = [s for s in record.statements if getattr(s, "origin", "epmc") == "bank"]
        if not seeds:
            return ""
        lines = [
            "## PRIOR EVIDENCE REUSED FROM THE STATEMENT BANK",
            "The following statements were grounded in earlier assessments of "
            "mechanistically-similar KERs and have ALREADY been added to the evidence "
            "pool for you (each keeps its original verified verbatim span). Treat them "
            "as existing evidence: do NOT re-add these same claims; instead gather "
            "ADDITIONAL, complementary evidence from the retrieved literature. "
            "Human-validated items carry more weight; unvalidated items are provisional.",
        ]
        for s in seeds:
            tag = "human-validated" if s.bank_validation_status == "accepted" else "unvalidated"
            sign = "+" if s.supports else "−"
            lines.append(
                f"  [{sign}] ({s.consideration_key}, {tag}) {s.claim[:180]} "
                f"[{s.span.pmcid if s.span else '?'}]"
            )
        return "\n".join(lines) + "\n\n---\n"

    # ── tool schema ───────────────────────────────────────────────────────────

    def _build_tools(self) -> list[types.Tool]:
        return [types.Tool(function_declarations=[
            types.FunctionDeclaration(
                name="retrieve_passages",
                description="Search the indexed literature with hybrid BM25+embedding retrieval.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "query": types.Schema(type=types.Type.STRING, description="Search query"),
                        "top_k": types.Schema(type=types.Type.INTEGER, description="Number of results (default 8)"),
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
                        "claim": types.Schema(type=types.Type.STRING),
                        "pmcid": types.Schema(type=types.Type.STRING),
                        "section_xpath": types.Schema(type=types.Type.STRING),
                        "paragraph_index": types.Schema(type=types.Type.INTEGER),
                        "verbatim_quote": types.Schema(type=types.Type.STRING,
                            description="EXACT substring from the paragraph. No paraphrasing."),
                        "supports": types.Schema(type=types.Type.BOOLEAN,
                            description="true=supporting evidence, false=counter-evidence"),
                        "study_type": types.Schema(type=types.Type.STRING,
                            description=(
                                "Classify the SOURCE paper from the full text you read. Choose the "
                                "single best fit: 'Systematic review', 'Meta-analysis', "
                                "'Narrative review', 'Practice guideline', "
                                "'Experimental — randomized controlled trial', "
                                "'Experimental — clinical trial', 'Experimental — in vivo', "
                                "'Experimental — in vitro', 'Experimental — ex vivo', "
                                "'In silico', 'Observational', 'Case report', or 'Other'."
                            )),
                    },
                    required=["consideration_key", "claim", "pmcid", "section_xpath",
                               "paragraph_index", "verbatim_quote", "supports", "study_type"],
                ),
            ),
        ])]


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
    "MECHANISM RELEVANCE — CRITICAL: Only ground a passage as SUPPORT when it concerns the "
    "SAME causal direction as THIS KER — the upstream KE (or its direct molecular equivalent) "
    "causally influencing the downstream KE. Specifically:\n"
    "  - A passage about the OPPOSITE perturbation of the upstream KE (e.g. an ANTAGONIST / "
    "inhibitor / blocker when the upstream KE is an AGONISM/activation event) is NOT support; "
    "it is at most counter-evidence (supports=false) or a modulating factor.\n"
    "  - A passage acting through a DIFFERENT molecular node than the upstream KE (e.g. a "
    "receptor/pathway other than the one named in the upstream KE) is NOT support UNLESS the "
    "passage explicitly ties that effect to the upstream KE's own mechanism. Surface-level "
    "keyword overlap with the downstream KE is NOT sufficient.\n"
    "  - When unsure whether a passage is on-mechanism, do NOT ground it as support.\n\n"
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
    "the downstream KE, and add any you find (supports=false). Counter-evidence is surfaced "
    "in the uncertainties — but a rating is NOT withheld solely because none was found.\n\n"
    "STUDY TYPE: Classify each source paper (study_type) from the full text — e.g. "
    "'Systematic review', 'Narrative review', 'Experimental — in vivo', "
    "'Experimental — in vitro', 'In silico', 'Observational', 'Case report'. A canonical, "
    "well-established mechanism may be grounded in reviews for biological plausibility."
)

```


==========================================================================================
## FILE: backend/assessment/topics.py  (258 lines)
==========================================================================================
```python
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
    retrieval_query_hint: str      # axis-specific search focus (NOT one shared query)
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
        retrieval_query_hint="AOP-Wiki lookup only",
        prompt_id="aops_referencing",
    ),
    Topic(
        key="taxonomic_applicability",
        label="Taxonomic Applicability",
        handbook_section="2I / 3D",
        kind=TopicKind.APPLICABILITY,
        rated=False,
        retrieval_query_hint="species / taxa conservation",
        prompt_id="applicability_taxonomic",
    ),
    Topic(
        key="sex_applicability",
        label="Sex Applicability",
        handbook_section="2I / 3D",
        kind=TopicKind.APPLICABILITY,
        rated=False,
        retrieval_query_hint="sex-specific evidence",
        prompt_id="applicability_sex",
    ),
    Topic(
        key="life_stage_applicability",
        label="Life Stage Applicability",
        handbook_section="2I / 3D",
        kind=TopicKind.APPLICABILITY,
        rated=False,
        retrieval_query_hint="life-stage-specific evidence",
        prompt_id="applicability_life_stage",
    ),
    Topic(
        key="ker_description",
        label="KER Description",
        handbook_section="3E",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="mechanism + link",
        prompt_id="ker_description",
    ),
    Topic(
        key="evidence_strategy",
        label="Evidence Collection Strategy",
        handbook_section="3F",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="(meta: records the query/methods)",
        prompt_id="evidence_strategy",
    ),
    Topic(
        key="biological_plausibility",
        label="Biological Plausibility",
        handbook_section="3G-i / Annex 1 #1",
        kind=TopicKind.RATED,
        rated=True,
        retrieval_query_hint="mechanism, reviews, canonical knowledge",
        prompt_id="biological_plausibility",
    ),
    Topic(
        key="empirical_support",
        label="Empirical Evidence (by species)",
        handbook_section="3G-ii / Annex 1 #3",
        kind=TopicKind.RATED,
        rated=True,
        retrieval_query_hint="dose-response, temporal, incidence concordance; specific stressors",
        prompt_id="empirical_support",
    ),
    Topic(
        key="uncertainties_inconsistencies",
        label="Uncertainties and Inconsistencies",
        handbook_section="3G-ii / Annex 1 #3",
        kind=TopicKind.SYNTHESIS,
        rated=False,
        retrieval_query_hint="conflicting findings, data gaps, inconsistencies across the evidence base",
        prompt_id="uncertainties_inconsistencies",
        depends_on=('biological_plausibility', 'empirical_support', 'quantitative_understanding'),
    ),
    Topic(
        key="modulating_factors",
        label="Known Modulating Factors",
        handbook_section="3H",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="modifiers of the response-response function",
        prompt_id="modulating_factors",
    ),
    Topic(
        key="quantitative_understanding",
        label="Quantitative Understanding",
        handbook_section="3I / Annex 2",
        kind=TopicKind.SYNTHESIS,
        rated=True,
        retrieval_query_hint="response-response relationship, time-scale, feedback loops",
        prompt_id="quantitative_understanding",
        depends_on=('response_response_relationship', 'time_scale', 'feedback_loops'),
    ),
    Topic(
        key="response_response_relationship",
        label="Response-response Relationship",
        handbook_section="3I / Annex 2",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="quantitative dose/response-response function linking upstream to downstream",
        prompt_id="response_response_relationship",
    ),
    Topic(
        key="time_scale",
        label="Time-scale",
        handbook_section="3I / Annex 2",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="temporal lag / time-scale between upstream and downstream events",
        prompt_id="time_scale",
    ),
    Topic(
        key="feedback_loops",
        label="Known Feedforward/Feedback Loops",
        handbook_section="3I / Annex 2",
        kind=TopicKind.PROSE,
        rated=False,
        retrieval_query_hint="feedforward/feedback loops influencing this KER",
        prompt_id="feedback_loops",
    ),
    Topic(
        key="domain_of_applicability",
        label="Domain of Applicability",
        handbook_section="3D / 4A",
        kind=TopicKind.SYNTHESIS,
        rated=False,
        retrieval_query_hint="rolls up the 3 applicability tables",
        prompt_id="domain_of_applicability",
        depends_on=('taxonomic_applicability', 'sex_applicability', 'life_stage_applicability'),
    ),
    Topic(
        key="overall_ker_woe",
        label="Overall KER WoE",
        handbook_section="Annex 1",
        kind=TopicKind.SYNTHESIS,
        rated=True,
        retrieval_query_hint="rolls up the 3 rated axes",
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

```


==========================================================================================
## FILE: backend/assessment/ker_page_order.py  (57 lines)
==========================================================================================
```python
"""
Canonical KER-page topic order aligned to AOP-Wiki layout (OECD Handbook §3).
This is the single source of truth; all renderers import from here.
"""

# Canonical order: matches AOP-Wiki KER page layout
# Items 1-3 are rendered as special header sections (KER title + upstream/downstream events)
# Items 4-14 are the standard topic results in KER-page order
KER_PAGE_ORDER = [
    "aops_referencing",
    "taxonomic_applicability",
    "sex_applicability",
    "life_stage_applicability",
    "ker_description",
    "evidence_strategy",
    "biological_plausibility",
    "empirical_support",
    "uncertainties_inconsistencies",
    "modulating_factors",
    "quantitative_understanding",
    "response_response_relationship",
    "time_scale",
    "feedback_loops",
    "domain_of_applicability",
]

# Friendly labels for each topic
TOPIC_LABELS = {
    "aops_referencing": "AOPs Referencing Relationship",
    "ker_description": "KER Description",
    "evidence_strategy": "Evidence Collection Strategy",
    "biological_plausibility": "Biological Plausibility",
    "empirical_support": "Empirical Evidence (by species)",
    "modulating_factors": "Known Modulating Factors",
    "uncertainties_inconsistencies": "Uncertainties and Inconsistencies",
    "quantitative_understanding": "Quantitative Understanding",
    "response_response_relationship": "Response-response Relationship",
    "time_scale": "Time-scale",
    "feedback_loops": "Known Feedforward/Feedback Loops",
    "taxonomic_applicability": "Taxonomic Applicability",
    "sex_applicability": "Sex Applicability",
    "life_stage_applicability": "Life Stage Applicability",
    "domain_of_applicability": "Domain of Applicability",
}


def event_url(aop_wiki_id: str | None, fallback_id: str = "") -> str:
    """Build https://aopwiki.org/events/{id} URL from AOP-Wiki event ID."""
    id_val = aop_wiki_id or fallback_id
    if not id_val:
        return ""
    return f"https://aopwiki.org/events/{id_val}"


def aop_url(aop_id: str) -> str:
    """Build https://aopwiki.org/aops/{id} URL from AOP ID."""
    return f"https://aopwiki.org/aops/{aop_id}"

```


==========================================================================================
## FILE: backend/assessment/study_extractor.py  (266 lines)
==========================================================================================
```python
"""
Per-species StudyEvidenceRecord extraction for empirical_support (design §3, §5.2).

Empirical support is about CONCORDANCE between the two KEs, which is relational and
cannot be expressed by a single GroundedStatement. Gemini extracts per-species
study records in which the upstream and downstream measurements (dose / time /
incidence) sit side by side. Each numeric field is grounded by its OWN verbatim
span verified against the passage store — a field whose span cannot be verified is
dropped (the same no-quote-without-span invariant). Table/figure-caption units
(emitted by the JATS chunker) carry most of the BMD/dose/incidence numbers.

This module performs extraction + grounding only; the concordance reasoning is the
Gemini verdict step (prompts.build_empirical_support_prompt, §5.2).
"""

from __future__ import annotations

import json
import logging
from backend.llm_concurrency import gated_generate
import os
import uuid
from typing import Any

from backend.models import PassageSpan, StudyEvidenceRecord

log = logging.getLogger(__name__)

_MODEL_DEFAULT = "gemini-2.5-flash"

# Concordance-focused retrieval queries to surface the dose/time/incidence material.
_RETRIEVAL_QUERIES = [
    "dose response BMD benchmark dose incidence percent affected",
    "time point days hours onset earlier later temporal",
    "species rat mouse fish exposure concentration effect",
]

# (value_field, span_field) pairs that must be verbatim-grounded.
_GROUNDED_FIELDS = [
    ("up_dose", "up_dose_span"),
    ("up_time", "up_time_span"),
    ("up_incidence", "up_incidence_span"),
    ("dn_dose", "dn_dose_span"),
    ("dn_time", "dn_time_span"),
    ("dn_incidence", "dn_incidence_span"),
]


def extract_study_records(
    record,
    passage_store,
    client: Any | None,
    progress_cb=None,
    model: str | None = None,
) -> list[StudyEvidenceRecord]:
    """Extract grounded per-species study records. Returns [] when no client or on
    failure (empirical support then degrades to grounded-statement reasoning)."""
    if client is None or passage_store is None or not getattr(passage_store, "_paragraphs", None):
        return []

    passages = _gather_passages(passage_store)
    if not passages:
        return []

    prompt = _build_extraction_prompt(record, passages)
    raw = _call_llm(client, prompt, model)
    if not raw:
        return []

    records: list[StudyEvidenceRecord] = []
    n_dropped = 0
    for item in raw.get("records", []) or []:
        rec, dropped = _build_grounded_record(item, record, passage_store)
        n_dropped += dropped
        if rec is not None:
            records.append(rec)
    if progress_cb:
        progress_cb(
            f"  Extracted {len(records)} study record(s); "
            f"dropped {n_dropped} ungrounded numeric field(s)."
        )
    return records


# ── internals ────────────────────────────────────────────────────────────────────

def _gather_passages(passage_store) -> list[dict]:
    """Retrieve concordance-relevant passages + always include table/figure units."""
    seen: set[tuple[str, int]] = set()
    out: list[dict] = []

    def _add(p) -> None:
        key = (p.pmcid, p.paragraph_index)
        if key in seen:
            return
        seen.add(key)
        out.append({
            "pmcid": p.pmcid,
            "paragraph_index": p.paragraph_index,
            "section_xpath": p.section_xpath,
            "unit_kind": getattr(p, "unit_kind", "paragraph"),
            "text": p.text,
        })

    # Table/figure units carry the dose/incidence numbers — always include them.
    for p in passage_store._paragraphs:
        if getattr(p, "unit_kind", "paragraph") in ("table", "figure"):
            _add(p)
    # Plus top retrieval hits for the concordance axes.
    for q in _RETRIEVAL_QUERIES:
        for rp in passage_store.retrieve(q, top_k=6):
            _add(rp.paragraph)
    return out[:60]  # bound the context


def _build_extraction_prompt(record, passages: list[dict]) -> str:
    up = record.upstream_ke.title
    dn = record.downstream_ke.title
    lines = [
        "Extract per-species STUDY RECORDS for the empirical support of ONE KER:",
        f"  upstream KE (cause): {up}",
        f"  downstream KE (effect): {dn}",
        "",
        "A study record captures, for one species/sex/life-stage/stressor, the "
        "measured dose, time, and incidence of BOTH the upstream and downstream KE so "
        "concordance can be judged. ONLY extract a numeric value when you can quote it "
        "VERBATIM from a passage below; for each numeric value give the pmcid, the "
        "paragraph_index, and the EXACT verbatim_quote substring. If a value is not "
        "present, leave it null. Never invent numbers. Table and figure-caption units "
        "(unit_kind=table/figure) carry most dose/BMD/incidence values.",
        "",
        "PASSAGES:",
    ]
    for p in passages:
        lines.append(
            f"[pmcid={p['pmcid']} para={p['paragraph_index']} kind={p['unit_kind']}] "
            f"{p['text'][:400]}"
        )
    lines += [
        "",
        "Return JSON only, this shape:",
        '{"records":[{"species":"...","sex":null,"life_stage":null,"stressor":null,',
        ' "pmcid":"PMC...",',
        ' "up_effect":true,"up_dose":{"value":"0.5 mg/kg","pmcid":"PMC..","paragraph_index":3,"verbatim_quote":"BMD 0.5 mg/kg"},',
        ' "up_time":null,"up_incidence":null,',
        ' "dn_effect":true,"dn_dose":null,"dn_time":null,"dn_incidence":null}]}',
        "Each of up_dose/up_time/up_incidence/dn_dose/dn_time/dn_incidence is EITHER null "
        "OR an object with value+pmcid+paragraph_index+verbatim_quote.",
    ]
    return "\n".join(lines)


def _call_llm(client: Any | None, prompt: str, model: str | None = None) -> dict:
    try:
        from google.genai import types as _types
        resp = gated_generate(
            client,
            model=model or os.environ.get("GEMINI_MODEL", _MODEL_DEFAULT),
            contents=prompt,
            config=_types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=8192,
                response_mime_type="application/json",
                system_instruction=(
                    "You extract grounded quantitative study records for an Adverse "
                    "Outcome Pathway KER. Never fabricate a number or a quote — only "
                    "report a value you can quote verbatim from the provided passages. "
                    "Output JSON only."
                ),
            ),
        )
        text = (resp.text or "").strip()
        return json.loads(text) if text else {}
    except Exception as exc:  # noqa: BLE001
        log.warning("Study-record extraction failed (non-fatal): %s", exc)
        return {}


def _verify_span(field_obj: Any, passage_store) -> tuple[str | None, PassageSpan | None]:
    """Verify a {value,pmcid,paragraph_index,verbatim_quote} object against the store.
    Returns (value, span) only when the quote is found verbatim; else (None, None)."""
    if not isinstance(field_obj, dict):
        return None, None
    value = field_obj.get("value")
    pmcid = field_obj.get("pmcid")
    quote = field_obj.get("verbatim_quote")
    para_idx = field_obj.get("paragraph_index")
    if not (value and pmcid and quote and para_idx is not None):
        return None, None
    try:
        para_idx = int(para_idx)
    except (TypeError, ValueError):
        return None, None
    candidates = [
        p for p in passage_store._paragraphs
        if p.pmcid == pmcid and p.paragraph_index == para_idx
    ]
    if not candidates:
        return None, None
    offsets = candidates[0].span_for_quote(str(quote))
    if offsets is None:
        return None, None
    span = PassageSpan(
        pmcid=pmcid, section_xpath=candidates[0].section_xpath,
        paragraph_index=para_idx, char_start=offsets[0], char_end=offsets[1],
        verbatim_quote=str(quote),
    )
    return str(value), span


def _build_grounded_record(item: dict, record, passage_store) -> tuple[StudyEvidenceRecord | None, int]:
    species = (item.get("species") or "").strip()
    if not species:
        return None, 0
    pmcid = item.get("pmcid") or ""
    fields: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "evaluation_id": record.id,
        "species": species,
        "sex": item.get("sex"),
        "life_stage": item.get("life_stage"),
        "stressor": item.get("stressor"),
        "up_effect": bool(item.get("up_effect", False)),
        "dn_effect": bool(item.get("dn_effect", False)),
        "pmcid": pmcid,
    }
    dropped = 0
    for value_field, span_field in _GROUNDED_FIELDS:
        value, span = _verify_span(item.get(value_field), passage_store)
        if value is None and item.get(value_field):
            dropped += 1  # a value was proposed but its span did not verify
        fields[value_field] = value
        fields[span_field] = span
        # backfill pmcid from a verified span if the record lacked one
        if not fields["pmcid"] and span is not None:
            fields["pmcid"] = span.pmcid
    return StudyEvidenceRecord(**fields), dropped


def format_study_records(records: list[StudyEvidenceRecord]) -> str:
    """Render verified study records for the §5.2 verdict prompt's {study_records}."""
    if not records:
        return "(no per-species study records could be grounded)"
    lines = []
    for r in records:
        up = _fmt_side("KEup", r.up_effect, r.up_dose, r.up_time, r.up_incidence)
        dn = _fmt_side("KEdown", r.dn_effect, r.dn_dose, r.dn_time, r.dn_incidence)
        scope = ", ".join(filter(None, [
            r.species,
            f"sex={r.sex}" if r.sex else None,
            f"life-stage={r.life_stage}" if r.life_stage else None,
            f"stressor={r.stressor}" if r.stressor else None,
        ]))
        lines.append(f"- [{r.pmcid}] {scope}: {up}; {dn}")
    return "\n".join(lines)


def _fmt_side(label: str, effect: bool, dose, time, incidence) -> str:
    bits = [f"affected={effect}"]
    if dose:
        bits.append(f"dose={dose}")
    if time:
        bits.append(f"time={time}")
    if incidence:
        bits.append(f"incidence={incidence}")
    return f"{label}({', '.join(bits)})"

```


==========================================================================================
## FILE: backend/synthesis/report.py  (421 lines)
==========================================================================================
```python
"""
Markdown report renderer — produces human-readable AOP-Wiki-style report.
All citations are APA 7th edition, deterministic from Europe PMC metadata.
"""

from __future__ import annotations


from backend.models import EvaluationRecord
from backend.app_info import APP_NAME, APP_VERSIONED, GITHUB_URL
from backend.assessment.ker_page_order import KER_PAGE_ORDER, TOPIC_LABELS, event_url, aop_url

# Use canonical order from ker_page_order module
_KER_PAGE_ORDER = KER_PAGE_ORDER
_TOPIC_LABELS = TOPIC_LABELS
_NO_EVIDENCE_NOTE = "*No evidence found in the retrieved Open Access literature.*"


def _snapshot_label(version: str) -> str:
    """Human-readable snapshot provenance (quarterly date, id fallback)."""
    try:
        from backend.api.settings_mgr import snapshot_release_label
        return snapshot_release_label(version)
    except Exception:  # noqa: BLE001
        return version or "unknown"


def _refs_cell(refs: list) -> str:
    from backend.retrieval.links import paper_url
    parts = []
    for r in refs or []:
        if not isinstance(r, dict):
            continue
        label = r.get("label") or r.get("pmcid") or "ref"
        url = r.get("url") or paper_url(pmcid=r.get("pmcid"), pmid=r.get("pmid"), doi=r.get("doi"))
        parts.append(f"[{label}]({url})" if url else label)
    return "; ".join(parts) or "—"


def _render_topics_md(record: EvaluationRecord) -> list[str]:
    """Render every selected topic in KER-page order (design §7): heading → rating
    pill (rated) → narrative → table → Methods → Uncertainties."""
    tr = record.topic_results or {}
    if not tr:
        return []
    lines: list[str] = ["---", "", "## KER-Page Topics", ""]
    emitted = False
    for key in _KER_PAGE_ORDER:
        t = tr.get(key)
        if t is None:
            continue
        emitted = True
        _sub = key in ("response_response_relationship", "time_scale", "feedback_loops")
        heading = f"{'####' if _sub else '###'} {_TOPIC_LABELS.get(key, key)}"
        if t.rating is not None:
            heading += f" — **{t.rating.value}**"
        lines += [heading, ""]
        if t.narrative:
            lines += [t.narrative, ""]
        # empirical by-species concordance summary, if present
        by_species = (t.extra or {}).get("by_species") if t.extra else None
        if by_species:
            lines += ["| Species | Dose | Temporal | Incidence | Note |",
                      "|---|---|---|---|---|"]
            for s in by_species:
                lines.append(
                    f"| {s.get('species','')} | {s.get('dose','')} | {s.get('temporal','')} | "
                    f"{s.get('incidence','')} | {s.get('note','')} |"
                )
            lines.append("")
        # Structural AOPs-referencing table (id + title + structural metadata)
        # NOTE: AOP-Wiki causality ratings (Weight-of-Evidence, Quantitative Understanding)
        # are deliberately excluded — we only render structural/metadata fields.
        if key == "aops_referencing":
            if t.no_evidence or not t.table_rows:
                lines += [_NO_EVIDENCE_NOTE, ""]
            else:
                lines += ["| AOP | Title | Adjacency | Author Status | OECD Status |", "|---|---|---|---|---|"]
                for row in t.table_rows:
                    aid = row.get("aop_id", "")
                    url = row.get("url") or f"https://aopwiki.org/aops/{aid}"
                    adjacency = row.get("adjacency", "—") or "—"
                    author_status = row.get("author_status", "—") or "—"
                    oecd_status = row.get("oecd_status", "—") or "—"
                    lines.append(
                        f"| [AOP {aid}]({url}) | {row.get('title','') or '—'} | "
                        f"{adjacency} | {author_status} | {oecd_status} |"
                    )
                lines.append("")
        # Applicability / modulating-factor tables with reference column.
        elif key in ("taxonomic_applicability", "sex_applicability", "life_stage_applicability"):
            if t.no_evidence or not t.table_rows:
                lines += [_NO_EVIDENCE_NOTE, ""]
            else:
                # Only taxonomic applicability carries an NCBI Taxonomy ID; sex and
                # life-stage rows have no taxon id, so they use the plain table.
                if key in ("taxonomic_applicability", "sex_applicability"):
                    lines += ["| Term | NCBI ID | Evidence | References |", "|---|---|---|---|"]
                    for row in t.table_rows:
                        _tid = str(row.get("ncbi_id") or "").strip()
                        _turl = row.get("ncbi_url")
                        _idcell = (f"[{_tid}]({_turl})" if _tid and _turl else (_tid or "—"))
                        lines.append(
                            f"| {row.get('term','')} | {_idcell} | "
                            f"{row.get('evidence','')} | {_refs_cell(row.get('references'))} |"
                        )
                else:
                    lines += ["| Term | Evidence | References |", "|---|---|---|"]
                    for row in t.table_rows:
                        lines.append(
                            f"| {row.get('term','')} | "
                            f"{row.get('evidence','')} | {_refs_cell(row.get('references'))} |"
                        )
                lines.append("")
        elif key == "modulating_factors":
            if t.no_evidence or not t.table_rows:
                lines += [_NO_EVIDENCE_NOTE, ""]
            else:
                lines += ["| Factor | Details | Effect on KER | References |", "|---|---|---|---|"]
                for row in t.table_rows:
                    lines.append(
                        f"| {row.get('factor','')} | {row.get('details','')} | "
                        f"{row.get('effect_on_ker','')} | {_refs_cell(row.get('references'))} |"
                    )
                lines.append("")
        if t.methods:
            lines += [f"**Methods:** {t.methods}", ""]
        if t.uncertainties and key not in (
            "uncertainties_inconsistencies", "response_response_relationship",
            "time_scale", "feedback_loops",
        ):
            lines += [f"**Uncertainties:** {t.uncertainties}", ""]
    return lines if emitted else []


def _after_filter_label(record: EvaluationRecord) -> str:
    """PRISMA 'after filter' row label, reflecting the actual date window used."""
    dw = getattr(record, "date_window_years", 15)
    if dw:
        return f"After OA + {dw}-year date filter"
    return "After OA filter (no date limit)"


def _filters_applied_line(record: EvaluationRecord) -> str:
    """One-line summary of the literature filters applied (for transparency)."""
    dw = getattr(record, "date_window_years", 15)
    date_desc = f"last {dw} years" if dw else "no date limit"
    atypes = getattr(record, "article_types", None)
    type_desc = (", ".join(atypes) + " (reviews excluded unless selected)") if atypes else "all types"
    return (
        f"Filters applied: source = Europe PMC Open Access (OA full text only); "
        f"publication date = {date_desc} (Biological Plausibility always unrestricted, "
        f"Handbook §3G-i); publication type = {type_desc} (EPMC PUB_TYPE)."
    )


def _retrieval_limits_line(record: EvaluationRecord) -> str:
    """One-line retrieval-limits summary for the methodology section."""
    from backend.api.settings_mgr import get_cap
    pc = record.prisma_counts or {}
    searched = pc.get("identified", get_cap("MAX_ARTICLES"))
    full_text = pc.get("fulltext_retrieved", get_cap("MAX_FULL_TEXT"))
    stmts = get_cap("MAX_STMTS_PER_KEY")
    iters = get_cap("MAX_ITER")
    return (
        f"Retrieval limits: {searched} searched / {full_text} full-text / "
        f"{stmts} statements per consideration / {iters} iterations."
    )


def render_report(
    record: EvaluationRecord,
    article_metadata: dict | None = None,  # pmcid → ArticleMetadata
) -> str:
    """Return a full Markdown report string."""
    lines: list[str] = []
    ker = record.ker_structure

    ker_label = ker.aop_wiki_id or ker.id
    up_label  = record.upstream_ke.aop_wiki_id or record.upstream_ke.id
    dn_label  = record.downstream_ke.aop_wiki_id or record.downstream_ke.id

    lines += [
        f"# Causality Assessment: KER {ker_label}",
        "",
        f"**Upstream KE [KE {up_label}]:** {record.upstream_ke.title}  ",
        f"**Downstream KE [KE {dn_label}]:** {record.downstream_ke.title}  ",
        f"**AOP-Wiki Snapshot:** {_snapshot_label(record.aop_wiki_snapshot_version)}  ",
        f"**Evaluation ID:** {record.id}  ",
        f"**Version:** {record.version}  ",
        f"**Generated:** {record.created_at.strftime('%Y-%m-%d %H:%M UTC')}  ",
        "",
        "---",
        "",
        "> **Disclaimer.** This assessment was generated automatically by an AI-assisted helper tool",
        "> designed to support — not replace — expert scientific judgment. The content is derived from",
        "> publicly available literature retrieved and interpreted by large language models and may",
        "> contain errors, omissions, or misinterpretations. This document must not be submitted to",
        "> the AOP-Wiki or any regulatory body as a validated KER assessment, and must not be treated",
        "> as authoritative scientific evidence, without thorough critical review and endorsement by a",
        "> qualified expert in the relevant field. **This tool is a research aid only.**",
        "",
        "---",
        "",
    ]

    # Rated KER axes summary table (qualitative — no numbers)
    if record.tailored_bh:
        tbh = record.tailored_bh
        qu_axis = tbh.quantitative_understanding or tbh.essentiality  # legacy fallback
        stale_note = "  ⚠ *Ratings may not reflect recent evidence changes — re-assess.*" if record.ratings_stale else ""
        lines += [
            "## OECD Handbook KER Weight of Evidence",
            "",
            f"> **KER confidence summary indicator: {tbh.overall_ker_woe.value}**{stale_note}",
            ">",
            "> _A Ponder convenience integrating biological plausibility and empirical "
            "support (BP×empirical matrix) — **not** a Handbook element. The Handbook "
            "reports the three axis calls below separately; those are the headline result._",
            "",
            "| Axis | Rating | Evidence Confidence |",
            "|---|---|---|",
            f"| Biological Plausibility | **{tbh.biological_plausibility.rating.value}** | "
            f"{tbh.biological_plausibility.evidence_confidence.value} |",
            f"| Empirical Support | **{tbh.empirical_support.rating.value}** | "
            f"{tbh.empirical_support.evidence_confidence.value} |",
        ]
        if qu_axis is not None:
            qu_label = "Quantitative Understanding" if tbh.quantitative_understanding else "Essentiality (legacy)"
            lines += [
                f"| {qu_label} | **{qu_axis.rating.value}** | "
                f"{qu_axis.evidence_confidence.value} |",
            ]
        lines += [
            "",
            "### Roll-up Rationale",
            "",
            f"{tbh.rollup_rationale}",
            "",
        ]

        # Per-axis narratives: only on the legacy path. When topic_results are
        # present the rated axes are rendered inline, in KER-page order, below.
        if not record.topic_results:
            axes = [
                ("biological_plausibility", "Biological Plausibility", tbh.biological_plausibility),
                ("empirical_support", "Empirical Support", tbh.empirical_support),
            ]
            if qu_axis is not None:
                axes.append((
                    "quantitative_understanding" if tbh.quantitative_understanding else "essentiality",
                    "Quantitative Understanding" if tbh.quantitative_understanding else "Essentiality (legacy)",
                    qu_axis,
                ))
            for key, label, cr in axes:
                lines += [
                    f"### {label}",
                    "",
                    f"**Rating:** {cr.rating.value}  "
                    f"**Evidence Confidence:** {cr.evidence_confidence.value}",
                    "",
                    cr.narrative,
                    "",
                    f"**Uncertainties and inconsistencies:** {cr.uncertainties}",
                    "",
                ]

    # KER structure section (Upstream/Downstream events per AOP-Wiki order)
    lines += [
        "---",
        "",
        "## KER Relationship Structure",
        "",
        f"**Upstream Event:** [{record.upstream_ke.title}]({event_url(record.upstream_ke.aop_wiki_id, record.upstream_ke.id)})",
        f"**Downstream Event:** [{record.downstream_ke.title}]({event_url(record.downstream_ke.aop_wiki_id, record.downstream_ke.id)})",
        "",
    ]

    # Every selected topic in KER-page order (rated inline + prose/applicability).
    lines += _render_topics_md(record)

    # Reference list — only sources cited in grounded statements
    lines += ["---", "", "## References", ""]
    meta_by_pmcid: dict[str, dict] = {m["pmcid"]: m for m in (record.articles_metadata or [])}
    if article_metadata:
        for pmcid, m in article_metadata.items():
            if pmcid not in meta_by_pmcid:
                meta_by_pmcid[pmcid] = {"apa7": m.apa7_citation()}
    # Only list PMCIDs that back at least one grounded statement
    cited_pmcids = list(dict.fromkeys(s.span.pmcid for s in record.statements if s.span))
    if not cited_pmcids:
        lines.append("*No statements were grounded; no sources to cite.*")
    import re as _re
    from backend.retrieval.links import paper_url as _paper_url

    def _pubmed_suffix(m: dict | None, pmcid: str) -> str:
        """Append a PubMed (preferred) link to a reference entry."""
        url = _paper_url(
            pmcid=pmcid,
            pmid=(m or {}).get("pmid"),
            doi=(m or {}).get("doi"),
        )
        return f" [[link]]({url})" if url else ""

    for pmcid in cited_pmcids:
        m = meta_by_pmcid.get(pmcid)
        if m and m.get("apa7"):
            apa = _re.sub(r'(https://doi\.org/\S+)', r'[\1](\1)', m["apa7"])
            lines.append(f"- {apa}{_pubmed_suffix(m, pmcid)}")
        elif m:
            authors = "; ".join(m.get("authors", [])[:3])
            year = m.get("year", "n.d.")
            title = m.get("title", "")
            journal = m.get("journal", "")
            lines.append(f"- {authors} ({year}). {title}. *{journal}*.{_pubmed_suffix(m, pmcid)}")
        else:
            lines.append(f"- {pmcid}")

    # PRISMA review flow (read from record.prisma_counts — single source of truth)
    pc = record.prisma_counts or {}
    if pc:
        lines += [
            "",
            "---",
            "",
            "## Systematic Review (PRISMA) Flow",
            "",
            "| Phase | Count |",
            "|---|---|",
            f"| Records identified (Europe PMC) | {pc.get('identified', 0)} |",
            f"| {_after_filter_label(record)} | {pc.get('after_date_oa_filter', 0)} |",
            f"| Screened (full-text attempts, incl. backfill) | {pc.get('screened', 0)} |",
            f"| Full texts retrieved | {pc.get('fulltext_retrieved', 0)} |",
            f"| Candidate statements proposed | {pc.get('candidate_statements', 0)} |",
            f"| Of which re-anchored to verbatim source | {pc.get('statements_reanchored', 0)} |",
            f"| Sources with ≥1 grounded statement | {pc.get('with_statement', 0)} |",
            f"| Total grounded statements | {pc.get('total_statements', 0)} |",
            "",
        ]
        if record.prisma_excluded:
            lines.append("**Per-phase exclusions:**")
            lines.append("")
            for k, v in record.prisma_excluded.items():
                reason = (record.prisma_exclusion_reasons or {}).get(k, "")
                lines.append(f"- {k}: {v}" + (f" — {reason}" if reason else ""))
            lines.append("")
        for k, reason in (record.prisma_exclusion_reasons or {}).items():
            if k not in (record.prisma_excluded or {}):
                lines.append(f"- {k}: {reason}")

    # Expert actions: active overrides + rejected statements
    from backend.models import StatementStatus as _SS
    active_overrides = [o for o in record.rating_overrides if not o.released]
    rejected_stmts = [s for s in record.statements if s.status == _SS.REJECTED]
    if active_overrides or rejected_stmts:
        lines += ["", "---", "", "## Expert Actions", ""]
        for o in active_overrides:
            ref = ""
            if o.apa7:
                ref = f" Ref: {o.apa7}"
            elif o.doi:
                ref = f" DOI: {o.doi}"
            elif o.pmid:
                ref = f" PMID: {o.pmid}"
            lines.append(
                f"- **Override** — {o.consideration_key}: → {o.rating.value} "
                f"by {o.overridden_by} ({o.timestamp:%Y-%m-%d}). Rationale: {o.rationale}.{ref}"
            )
        for s in rejected_stmts:
            pmcid = s.span.pmcid if s.span else "?"
            lines.append(f"- **Rejected statement** — {s.claim[:240]} [{pmcid}]")

    # Methodology note
    lines += [
        "",
        "---",
        "",
        "## Methodology Note",
        "",
        "This assessment was produced by the OECD Bradford Hill helper, an automated agentic "
        "system using the OECD Adverse Outcome Pathway framework (Becker et al. 2015). All "
        "claims are grounded in verbatim passages from Open Access literature (Europe PMC). "
        "AOP-Wiki was used as a structure source only; its causality ratings were not consulted.",
        "",
        "**Scope of Evidence:** This assessment covers the Open Access full-text literature "
        "available via Europe PMC, bounded by the configured retrieval caps (MAX_FULL_TEXT articles, "
        "MAX_ARTICLES total search hits) and the 15-year publication window. The resulting evidence "
        "base is **representative of the OA literature within these constraints, NOT an exhaustive "
        "search** of all published evidence. Large, paywalled, or non-indexed studies are not included.",
        "",
        "Ratings are qualitative (High / Moderate / Low / Not Specified) and are assigned "
        "by LLM reasoning over the grounded supporting and counter-evidence, using the "
        "Becker et al. (2015) Table 1 descriptors verbatim as the rubric — there is no "
        "numeric score, no weighting formula, and no aggregation rule (Becker defers MCDA "
        "to future work; Collier 2003 warns against quantitative aggregation of the ordinal "
        "scale). Counter-evidence is actively searched and surfaced in the uncertainties "
        "field (Phillips & Goodman 2004), but a rating is NOT withheld solely because no "
        "counter-evidence was found. The overall WoE is BP-anchored (biological "
        "plausibility is the most influential consideration — Handbook §4C-i; Becker 2015) "
        "with quantitative understanding as the third KER axis; essentiality is reported at "
        "the AOP level, not on the KER page (Handbook §4B).",
        "",
        "Ratings are stable-in-practice but not bit-reproducible: LLM reasoning is run at "
        "temperature 0, yet production endpoints are not strictly deterministic. Run-to-run "
        "variation over a fixed evidence set is expected.",
        "",
        f"Search terms used: {', '.join(record.search_terms_used)}",
        "",
        _filters_applied_line(record),
        "",
        _retrieval_limits_line(record),
        "",
        "Human validation of individual evidence statements is required before use in "
        "regulatory or scientific decision-making.",
        "",
        "---",
        "",
        f"*Generated by {APP_VERSIONED} · {GITHUB_URL}*",
    ]

    return "\n".join(lines)

```


==========================================================================================
## FILE: backend/synthesis/aopwiki_page.py  (406 lines)
==========================================================================================
```python
"""
AOP-Wiki KER *page* export.

Reproduces a real AOP-Wiki Key Event Relationship page (e.g.
https://aopwiki.org/relationships/31) populated with a Ponder assessment: the
full page frame — dark navbar with the AOP-Wiki logo, the sticky left
Table-of-Contents sidebar, and the article column — rendered with AOP-Wiki's OWN
stylesheets (bootstrap + their application.css, vendored under aopwiki_assets/)
and their exact markup/ids (section ids rel_title, rel_overview, aops_referencing,
taxon_terms, …, references; section > .section-h2 > .section-title > h2 +
.section-content; h1.title; table.table.table-bordered.thead-light). Presentation
only — reads record.topic_results, computes nothing.

Outputs:
  * build_aopwiki_page_html(record)   — one standalone HTML (CSS + logo inlined).
  * build_aopwiki_page_bundle(record) — {path: str|bytes} for a ZIP: AOP-Wiki.htm +
    AOP-Wiki_files/{bootstrap.min.css, application.css, logo.png}.
  * build_aopwiki_page_zip(record)    — the ZIP as bytes.
"""

from __future__ import annotations

import base64
import html as _html
import io
import re as _re
import zipfile
from pathlib import Path
from typing import Any

from backend.assessment.ker_page_order import event_url, aop_url

_ASSETS = Path(__file__).parent / "aopwiki_assets"

_BADGE_CLASS = {
    "High": "badge-success", "Moderate": "badge-warning",
    "Low": "badge-danger", "Not Specified": "badge-secondary",
}

# Standard KER-page Table of Contents (identical on every AOP-Wiki KER page).
_TOC = [
    (1, "rel_title", "KE Relationship Title"),
    (1, "rel_overview", "KE Relationship Overview"),
    (2, "aops_referencing", "AOPs Referencing Relationship"),
    (2, "taxon_terms", "Taxonomic Applicability"),
    (2, "sex_terms", "Sex Applicability"),
    (2, "life_stages", "Life Stage Applicability"),
    (1, "how_does_rel_work", "Key Event Relationship Description"),
    (1, "evidence_collection_strategy", "Evidence Collection Strategy"),
    (1, "evidence", "Evidence Supporting this KER"),
    (2, "bio_plausibility", "Biological Plausibility"),
    (2, "link_support", "Empirical Evidence"),
    (2, "uncertainties", "Uncertainties and Inconsistencies"),
    (1, "modulating_factors", "Known modulating factors"),
    (1, "understand_link", "Quantitative Understanding of the Linkage"),
    (2, "response_relationship", "Response-response relationship"),
    (2, "time_scale", "Time-scale"),
    (2, "known_loops", "Known Feedforward/Feedback loops influencing this KER"),
    (1, "tax_evidence", "Domain of Applicability"),
    (1, "references", "References"),
]

_NAV_LINKS = [
    ("https://aopwiki.org/aops", "AOPs"),
    ("https://aopwiki.org/events", "Key Events"),
    ("https://aopwiki.org/relationships", "KE Relationships"),
    ("https://aopwiki.org/stressors", "Prototypical Stressors"),
    ("https://aopwiki.org/sub_events", "Event Components"),
    ("https://aopwiki.org/handbooks/6", "Developers' Handbook"),
]

# Overrides layered on AOP-Wiki's CSS: always show the TOC sidebar (no JS toggler),
# keep long tokens from overflowing, style the Ponder draft note, print page box.
_EXTRA_CSS = """
.page-nav{display:block !important}
.doc-nav{display:none !important}
td,th{overflow-wrap:anywhere;word-break:break-word}
.ponder-note{min-height:3rem;margin-bottom:1.25rem;padding:.6rem .75rem;background-color:#fffbe6;
  border:1px solid #e6d9a8;border-radius:.25rem;font-size:.875rem;color:#6b5900}
.badge{font-size:85%;font-weight:600}
@media print{
  @page{size:A4;margin:14mm}
  .navbar,.page-nav{display:none !important}
  .doc-wrapper{display:block}
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
  table,tr,.badge{break-inside:avoid}
}
"""


def esc(s: Any) -> str:
    return _html.escape("" if s is None else str(s))


def _badge(rating: str | None) -> str:
    if not rating:
        return ""
    cls = _BADGE_CLASS.get(rating, "badge-secondary")
    return f' <span class="badge {cls}">{esc(rating)}</span>'


def _paras(text: str) -> str:
    if not text:
        return ""
    out = []
    for block in _re.split(r"\n{2,}", str(text).strip()):
        block = esc(block).replace("\n", "<br>")
        block = _re.sub(r"(https?://[^\s<]+)",
                        r'<a href="\1" target="_blank" rel="noopener">\1</a>', block)
        out.append(f"<p>{block}</p>")
    return "\n".join(out)


def _event_link(title: str, url: str) -> str:
    if url:
        return '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(title) + '</a>'
    return esc(title)


def _refs_cell(refs) -> str:
    from backend.retrieval.links import paper_url
    parts = []
    for r in refs or []:
        if not isinstance(r, dict):
            continue
        label = esc(r.get("label") or r.get("pmcid") or "ref")
        url = r.get("url") or paper_url(pmcid=r.get("pmcid"), pmid=r.get("pmid"), doi=r.get("doi"))
        parts.append(f'<a href="{esc(url)}" target="_blank" rel="noopener">{label}</a>' if url else label)
    return "; ".join(parts) or "—"


def _table(headers: list[str], rows_html: str) -> str:
    th = "".join(f"<th>{esc(h)}</th>" for h in headers)
    return ('<div class="table-responsive"><table class="table table-bordered table-fullwidth">'
            f'<thead class="thead-light"><tr>{th}</tr></thead><tbody>{rows_html}</tbody></table></div>')


def _uncert(t) -> str:
    u = (getattr(t, "uncertainties", "") or "").strip()
    return f'<p><strong>Uncertainties:</strong> {esc(u)}</p>' if u else ""


def _snapshot_label(version: str) -> str:
    try:
        from backend.api.settings_mgr import snapshot_release_label
        return snapshot_release_label(version)
    except Exception:  # noqa: BLE001
        return version or "unknown"


def _section(title: str, inner: str, *, level: int = 2, hid: str | None = None,
             badge: str | None = None) -> str:
    aid = f' id="{hid}"' if hid else ""
    return (
        f'<section{aid}><div class="section-h{level}"><div class="section-title">'
        f'<h{level}>{esc(title)}{_badge(badge)}</h{level}></div></div>'
        f'<div class="section-content">{inner}</div></section>'
    )


def _prose(record, key) -> str:
    t = (record.topic_results or {}).get(key)
    if t is None:
        return ""
    body = _paras(t.narrative)
    if getattr(t, "methods", "") and key == "evidence_strategy":
        body += f'<p class="text-muted"><small><strong>Methods:</strong> {esc(t.methods)}</small></p>'
    body += _uncert(t)
    return body


def _overview_inner(record) -> str:
    tr = record.topic_results or {}
    parts = []

    aops = tr.get("aops_referencing")
    sub = ""
    if aops is not None and not aops.no_evidence and aops.table_rows:
        rows = "".join(
            f'<tr><td><a href="{esc(r.get("url") or aop_url(r.get("aop_id","")))}" target="_blank" '
            f'rel="noopener">{esc(r.get("title") or ("AOP " + str(r.get("aop_id",""))))}</a></td>'
            f'<td>{esc(r.get("adjacency","—") or "—")}</td>'
            f'<td>{esc(r.get("author_status","—") or "—")}</td>'
            f'<td>{esc(r.get("oecd_status","—") or "—")}</td></tr>'
            for r in aops.table_rows
        )
        sub = _table(["AOP Name", "Adjacency", "Author Status", "OECD Status"], rows)
    if aops is not None and getattr(aops, "methods", ""):
        sub += f'<p class="text-muted"><small><strong>Methods:</strong> {esc(aops.methods)}</small></p>'
    parts.append(_section("AOPs Referencing Relationship", sub, level=4, hid="aops_referencing"))

    appl = [("taxon_terms", "Taxonomic Applicability", "taxonomic_applicability"),
            ("sex_terms", "Sex Applicability", "sex_applicability"),
            ("life_stages", "Life Stage Applicability", "life_stage_applicability")]
    for hid, label, key in appl:
        t = tr.get(key)
        inner = ""
        badge = t.rating.value if (t and t.rating) else None
        if t is not None and not t.no_evidence and t.table_rows:
            if key in ("taxonomic_applicability", "sex_applicability"):
                def _ncbi_td(r):
                    tid = str(r.get("ncbi_id") or "").strip()
                    url = r.get("ncbi_url")
                    if tid and url:
                        return f'<a href="{esc(url)}" target="_blank" rel="noreferrer">{esc(tid)}</a>'
                    return esc(tid or "—")
                rows = "".join(
                    f'<tr><td>{esc(r.get("term",""))}</td><td>{_ncbi_td(r)}</td>'
                    f'<td>{_badge(r.get("evidence","Not Specified")).strip()}</td>'
                    f'<td>{_refs_cell(r.get("references"))}</td></tr>' for r in t.table_rows)
                inner = _table(["Term", "NCBI Taxonomy ID", "Evidence", "References"], rows)
            else:
                rows = "".join(
                    f'<tr><td>{esc(r.get("term",""))}</td>'
                    f'<td>{_badge(r.get("evidence","Not Specified")).strip()}</td>'
                    f'<td>{_refs_cell(r.get("references"))}</td></tr>' for r in t.table_rows)
                inner = _table(["Term", "Evidence", "References"], rows)
        if t is not None and (t.narrative or "").strip():
            inner = _paras(t.narrative) + inner
        parts.append(_section(label, inner, level=4, hid=hid, badge=badge))
    return "".join(parts)


def _empirical_inner(record) -> str:
    t = (record.topic_results or {}).get("empirical_support")
    if t is None:
        return ""
    body = _paras(t.narrative)
    by_species = (t.extra or {}).get("by_species") if t.extra else None
    if by_species:
        rows = "".join(
            f'<tr><td>{esc(s.get("species",""))}</td><td>{esc(s.get("dose",""))}</td>'
            f'<td>{esc(s.get("temporal",""))}</td><td>{esc(s.get("incidence",""))}</td>'
            f'<td>{esc(s.get("note",""))}</td></tr>' for s in by_species)
        body += _table(["Species", "Dose concordance", "Temporal concordance",
                        "Incidence concordance", "Note"], rows)
    body += _uncert(t)
    return body


def _modulating_inner(record) -> str:
    t = (record.topic_results or {}).get("modulating_factors")
    if t is None or t.no_evidence or not t.table_rows:
        return ""
    rows = "".join(
        f'<tr><td>{esc(r.get("factor",""))}</td><td>{esc(r.get("details",""))}</td>'
        f'<td>{esc(r.get("effect_on_ker",""))}</td><td>{_refs_cell(r.get("references"))}</td></tr>'
        for r in t.table_rows)
    return _table(["Factor", "Details", "Effect on KER", "References"], rows)


def _references_inner(record) -> str:
    from backend.retrieval.links import paper_url
    meta_by_pmcid = {m["pmcid"]: m for m in (record.articles_metadata or [])}
    ordered = list(dict.fromkeys(s.span.pmcid for s in record.statements if s.span))
    if not ordered:
        return ""
    items = []
    for pmcid in ordered:
        m = meta_by_pmcid.get(pmcid)
        url = paper_url(pmcid=pmcid, pmid=(m or {}).get("pmid"), doi=(m or {}).get("doi"))
        link = f' <a href="{esc(url)}" target="_blank" rel="noopener">[link]</a>' if url else ""
        if m and m.get("apa7"):
            txt = _re.sub(r'(https://doi\.org/[^\s]+)',
                          r'<a href="\1" target="_blank" rel="noopener">\1</a>', esc(m["apa7"]))
        elif m:
            auth = "; ".join((m.get("authors") or [])[:3])
            txt = f'{esc(auth)} ({esc(m.get("year","n.d."))}). {esc(m.get("title",""))}. <em>{esc(m.get("journal",""))}</em>.'
        else:
            txt = esc(pmcid)
        items.append(f"<li>{txt}{link}</li>")
    return f'<ol>{"".join(items)}</ol>'


def _toc_html() -> str:
    lis = "".join(
        f'<li class="lvl{lvl}{" active" if hid == "rel_title" else ""}">'
        f'<a href="#{hid}">{esc(label)}</a></li>'
        for lvl, hid, label in _TOC
    )
    return ('<nav class="page-nav"><div class="page-nav-title">Table of Contents</div>'
            f'<ul class="toc-headings">{lis}</ul></nav>')


def _navbar(logo_src: str) -> str:
    links = "".join(f'<li class="nav-item"><a class="nav-link" href="{esc(u)}" '
                    f'target="_blank" rel="noopener">{esc(t)}</a></li>' for u, t in _NAV_LINKS)
    return (
        '<nav class="navbar fixed-top navbar-expand-md navbar-dark bg-dark">'
        '<div class="container-fluid">'
        f'<a class="navbar-brand" href="https://aopwiki.org/"><img class="aop-wiki-logo" src="{logo_src}"></a>'
        '<div class="collapse navbar-collapse show">'
        f'<ul class="navbar-nav mr-auto">{links}</ul></div></div></nav>'
    )


def _article_html(record) -> str:
    up = record.upstream_ke.title
    dn = record.downstream_ke.title
    ker_id = record.ker_structure.aop_wiki_id or record.ker_id
    up_url = event_url(record.upstream_ke.aop_wiki_id, record.upstream_ke.id)
    dn_url = event_url(record.downstream_ke.aop_wiki_id, record.downstream_ke.id)
    tr = record.topic_results or {}

    def rb(key):
        t = tr.get(key)
        return t.rating.value if (t and t.rating) else None

    gen = record.created_at.strftime("%Y-%m-%d %H:%M UTC") if getattr(record, "created_at", None) else ""
    note = (
        '<div class="ponder-note"><strong>Ponder draft — for expert adjudication.</strong> '
        'Provisional Weight-of-Evidence draft assembled over an Open-Access literature subset; '
        'the human author is the accountable rater. Ratings are qualitative (High / Moderate / Low) '
        'and follow OECD AOP Developers\u2019 Handbook descriptors. '
        f'AOP-Wiki snapshot: {esc(_snapshot_label(record.aop_wiki_snapshot_version))}. '
        f'Evaluation {esc(record.id)} (v{esc(record.version)}), generated {esc(gen)}.</div>'
    )

    evidence_inner = (
        _section("Biological Plausibility", _prose(record, "biological_plausibility"),
                 level=5, hid="bio_plausibility", badge=rb("biological_plausibility"))
        + _section("Empirical Evidence", _empirical_inner(record), level=5, hid="link_support",
                   badge=rb("empirical_support"))
        + _section("Uncertainties and Inconsistencies", _prose(record, "uncertainties_inconsistencies"),
                   level=5, hid="uncertainties")
    )
    qu_inner = (
        _paras((tr.get("quantitative_understanding").narrative if tr.get("quantitative_understanding") else "") or "")
        + _section("Response-response Relationship", _prose(record, "response_response_relationship"), level=5, hid="response_relationship")
        + _section("Time-scale", _prose(record, "time_scale"), level=5, hid="time_scale")
        + _section("Known Feedforward/Feedback loops influencing this KER",
                   _prose(record, "feedback_loops"), level=5, hid="known_loops")
        + (_uncert(tr.get("quantitative_understanding")) if tr.get("quantitative_understanding") else "")
    )

    body = (
        note
        + f"<h6>Relationship: {esc(ker_id)}</h6>"
        + _section("Title", f'<h1 class="title">{esc(up)} leads to {esc(dn)}</h1>', hid="rel_title")
        + _section("Upstream event", _event_link(up, up_url), level=5, hid="rel_upstream")
        + _section("Downstream event", _event_link(dn, dn_url), level=5, hid="rel_downstream")
        + _section("Key Event Relationship Overview", _overview_inner(record), hid="rel_overview")
        + _section("Key Event Relationship Description", _prose(record, "ker_description"), hid="how_does_rel_work")
        + _section("Evidence Collection Strategy", _prose(record, "evidence_strategy"), hid="evidence_collection_strategy")
        + _section("Evidence Supporting this KER", evidence_inner, hid="evidence")
        + _section("Known modulating factors", _modulating_inner(record), hid="modulating_factors")
        + _section("Quantitative Understanding of the Linkage", qu_inner, hid="understand_link",
                   badge=rb("quantitative_understanding"))
        + _section("Domain of Applicability", _prose(record, "domain_of_applicability"), hid="tax_evidence")
        + _section("References", _references_inner(record), hid="references")
    )
    return f'<div class="doc-container"><article>{body}</article></div>'


def _read_asset(name: str) -> str:
    return (_ASSETS / name).read_text(encoding="utf-8", errors="replace")


def _logo_data_uri() -> str:
    data = (_ASSETS / "logo.png").read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def _doc(record, head: str, logo_src: str) -> str:
    up = esc(record.upstream_ke.title)
    dn = esc(record.downstream_ke.title)
    ker_id = esc(record.ker_structure.aop_wiki_id or record.ker_id)
    page = (
        f'{_navbar(logo_src)}'
        '<main><div class="wrapper"><div class="doc-wrapper">'
        f'{_toc_html()}{_article_html(record)}'
        '</div></div></main>'
    )
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>Relationship {ker_id}: {up} \u2192 {dn}</title>'
        f'{head}</head><body class="body-nav">{page}</body></html>'
    )


def build_aopwiki_page_html(record) -> str:
    css = _read_asset("bootstrap.min.css") + "\n" + _read_asset("application.css") + "\n" + _EXTRA_CSS
    return _doc(record, f"<style>{css}</style>", _logo_data_uri())


def build_aopwiki_page_bundle(record) -> dict[str, Any]:
    head = (
        '<link rel="stylesheet" href="./AOP-Wiki_files/bootstrap.min.css">'
        '<link rel="stylesheet" href="./AOP-Wiki_files/application.css">'
        f'<style>{_EXTRA_CSS}</style>'
    )
    return {
        "AOP-Wiki.htm": _doc(record, head, "./AOP-Wiki_files/logo.png"),
        "AOP-Wiki_files/bootstrap.min.css": _read_asset("bootstrap.min.css"),
        "AOP-Wiki_files/application.css": _read_asset("application.css"),
        "AOP-Wiki_files/logo.png": (_ASSETS / "logo.png").read_bytes(),
    }


def build_aopwiki_page_zip(record) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path, content in build_aopwiki_page_bundle(record).items():
            z.writestr(path, content)
    return buf.getvalue()

```


==========================================================================================
## FILE: backend/synthesis/xml_builder.py  (333 lines)
==========================================================================================
```python
"""
AOP-Wiki XSD-compliant XML builder.
Export mapping:
  weight-of-evidence/value                    ← overall_ker_woe
  weight-of-evidence/biological-plausibility  ← biological_plausibility.narrative
  weight-of-evidence/emperical-support-linkage← empirical_support.narrative  (typo kept)
  weight-of-evidence/uncertainties-or-inconsistencies ← joined uncertainties
  evidence-collection-strategy                ← KER's own evidence_collection_strategy (if present)
  vendor-specific[@name="aop-causality-assessor"] ← full TailoredBHAssessment + metadata
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import xmlschema
from lxml import etree

from backend.models import EvaluationRecord

log = logging.getLogger(__name__)

_NS = "http://www.aopkb.org/aop-xml"
_SCHEMA_PATH = Path(__file__).parent.parent.parent / "schema" / "aop-wiki.xsd"


def _el(parent: etree._Element, tag: str, text: str | None = None, **attrs) -> etree._Element:
    child = etree.SubElement(parent, f"{{{_NS}}}{tag}", **attrs)
    if text is not None:
        child.text = text
    return child


def build_ker_xml(record: EvaluationRecord) -> etree._Element:
    """Build a <data> element containing the evaluated KER, XSD-compliant."""
    root = etree.Element(f"{{{_NS}}}data", nsmap={None: _NS})
    ker_el = etree.SubElement(root, f"{{{_NS}}}key-event-relationship", id=record.ker_structure.id)

    # title block
    title_el = _el(ker_el, "title")
    _el(title_el, "upstream-id", record.ker_structure.upstream_ke_id)
    _el(title_el, "downstream-id", record.ker_structure.downstream_ke_id)
    _el(title_el, "detail-level", record.ker_structure.detail_level.value)

    if record.ker_structure.description:
        _el(ker_el, "description", record.ker_structure.description)

    # evidence-collection-strategy = the KER's own strategy text (minOccurs=0;
    # omit the element entirely when absent — stays XSD-valid)
    ecs = record.ker_structure.evidence_collection_strategy
    if ecs and ecs.strip():
        _el(ker_el, "evidence-collection-strategy", ecs.strip())

    # weight-of-evidence = the three rated KER axes mapped to XSD fields
    if record.tailored_bh:
        tbh = record.tailored_bh
        woe_el = _el(ker_el, "weight-of-evidence")
        # NOTE: the XSD element name stays "value" (AOP-Wiki schema-bound); this carries
        # the Ponder "KER confidence summary indicator" (a convenience, not a Handbook element).
        _el(woe_el, "value", tbh.overall_ker_woe.value)
        _el(woe_el, "biological-plausibility", tbh.biological_plausibility.narrative)
        _el(woe_el, "emperical-support-linkage",  # keep schema's spelling
            tbh.empirical_support.narrative)
        qu_axis = tbh.quantitative_understanding or tbh.essentiality  # legacy fallback
        # Prefer the dedicated Uncertainties & Inconsistencies synthesis topic's
        # narrative; fall back to joining the three rated axes' uncertainties.
        unc_tr = record.topic_results.get("uncertainties_inconsistencies")
        uncertainties = (unc_tr.narrative.strip() if unc_tr and unc_tr.narrative else "") or " | ".join(
            filter(None, [
                tbh.biological_plausibility.uncertainties,
                tbh.empirical_support.uncertainties,
                qu_axis.uncertainties if qu_axis else None,
            ])
        )
        if uncertainties:
            _el(woe_el, "uncertainties-or-inconsistencies", uncertainties)

    # known-modulating-factors (XSD: after weight-of-evidence, before quantitative-
    # understanding). Populated from the modulating_factors topic as a text summary.
    _build_known_modulating_factors(ker_el, record)

    # quantitative-understanding (design Step 2). Order: after known-modulating-factors,
    # before applicability.
    _build_quantitative_understanding(ker_el, record)

    # applicability — prefer the topic-derived tables (design Step 3); fall back to
    # the AOP-Wiki structural applicability when no topics were produced.
    _build_applicability(ker_el, record)

    # references
    if record.ker_structure.references:
        _el(ker_el, "references", record.ker_structure.references)

    # source
    if record.ker_structure.source:
        _el(ker_el, "source", record.ker_structure.source)

    # uri
    if record.ker_structure.uri:
        _el(ker_el, "uri", record.ker_structure.uri)

    # timestamps
    if record.ker_structure.creation_timestamp:
        _el(ker_el, "creation-timestamp", record.ker_structure.creation_timestamp.isoformat())
    if record.ker_structure.last_modification_timestamp:
        _el(ker_el, "last-modification-timestamp",
            record.ker_structure.last_modification_timestamp.isoformat())

    # vendor-specific: full machine-readable superset. Per the AOP-Wiki XSD this is
    # a sibling of <key-event-relationship> under <data> (NOT a child of the KER),
    # so attach it to the root — otherwise the export fails XSD validation.
    vendor_el = etree.SubElement(
        root, f"{{{_NS}}}vendor-specific",
        attrib={
            "id": record.id,
            "name": "aop-causality-assessor",
            "version": "1",
        }
    )
    _build_vendor_specific(vendor_el, record)

    return root


# XSD-allowed enumerations for sex applicability (free-text terms are skipped to
# stay valid; taxonomy takes an arbitrary id so it always serialises).
_XSD_SEX_VALUES = {
    "Male", "Female", "Mixed", "Asexual", "Third Gender", "Hermaphrodite", "Unspecific",
}


def _build_known_modulating_factors(ker_el: etree._Element, record: EvaluationRecord) -> None:
    """Populate <known-modulating-factors> (xs:string) from the modulating_factors topic."""
    tr = record.topic_results.get("modulating_factors")
    if tr is None:
        return
    if tr.no_evidence or not tr.table_rows:
        text = "No modulating factors with solid evidence in the retrieved Open Access literature."
    else:
        parts = []
        for row in tr.table_rows:
            factor = row.get("factor", "")
            details = row.get("details", "")
            effect = row.get("effect_on_ker", "")
            parts.append(f"{factor} ({details}): {effect}".strip())
        text = "; ".join(p for p in parts if p)
    if text:
        _el(ker_el, "known-modulating-factors", text)


def _build_applicability(ker_el: etree._Element, record: EvaluationRecord) -> None:
    """Populate <applicability> with XSD-valid entries only.

    The XSD ``taxonomy-id`` attribute is a GUID (an AOP-Wiki internal id), so the
    LLM-derived NCBI taxonomy IDs cannot be placed there; the full taxonomic table
    (NCBI ids + Europe PMC references) is preserved in the report tables and the
    vendor-specific superset instead. Here we emit:
      - sex entries whose term matches the XSD enumeration (from the topic), and
      - taxonomy entries from the AOP-Wiki structural snapshot (genuine GUIDs).
    """
    from backend.models import ConfidenceLevel as _CL

    sex_topic = record.topic_results.get("sex_applicability")

    def _ev(value: str) -> str:
        try:
            return _CL(value).value
        except Exception:  # noqa: BLE001
            return _CL.NOT_SPECIFIED.value

    rows_sex = [
        r for r in (sex_topic.table_rows if sex_topic else [])
        if (r.get("term") in _XSD_SEX_VALUES)
    ]
    struct = record.ker_structure.applicability
    struct_tax = struct.taxonomy if struct else []

    if not rows_sex and not struct_tax:
        return

    app_el = _el(ker_el, "applicability")
    for r in rows_sex:
        sx_el = etree.SubElement(app_el, f"{{{_NS}}}sex")
        _el(sx_el, "evidence", _ev(r.get("evidence", "Not Specified")))
        _el(sx_el, "sex", r["term"])
    for tx in struct_tax:
        tx_el = etree.SubElement(
            app_el, f"{{{_NS}}}taxonomy", attrib={"taxonomy-id": tx.taxonomy_id}
        )
        _el(tx_el, "evidence", tx.evidence.value)


def _build_quantitative_understanding(ker_el: etree._Element, record: EvaluationRecord) -> None:
    """Populate the XSD quantitative-understanding element from the QU rated topic.

    Pulls structured sub-elements (response-response / time-scale / feedback) from
    the QU TopicResult.extra when present; falls back to the narrative for the
    required <description>. Omitted entirely when there is no QU axis (stays XSD-valid).
    """
    tbh = record.tailored_bh
    qu_axis = tbh.quantitative_understanding if tbh else None
    if qu_axis is None and tbh is not None:
        qu_axis = tbh.essentiality  # legacy rows have no QU; nothing meaningful to map
        if tbh.quantitative_understanding is None and "quantitative_understanding" not in record.topic_results:
            return
    if qu_axis is None:
        return

    tr = record.topic_results.get("quantitative_understanding")
    extra = (tr.extra if tr else {}) or {}
    description = (qu_axis.narrative or "").strip() or (tr.narrative if tr else "") or "Not specified."

    qu_el = _el(ker_el, "quantitative-understanding")
    _el(qu_el, "description", description)
    rr = (extra.get("response_response") or "").strip()
    if rr:
        _el(qu_el, "response-response-relationship", rr)
    ts = (extra.get("time_scale") or "").strip()
    if ts:
        _el(qu_el, "time-scale", ts)
    fb = (extra.get("feedback_loops") or "").strip()
    if fb:
        _el(qu_el, "feedforward-feedback-loops", fb)


def _build_vendor_specific(parent: etree._Element, record: EvaluationRecord) -> None:
    meta = etree.SubElement(parent, "evaluation-metadata")
    meta.set("evaluation-id", record.id)
    meta.set("ker-id", record.ker_id)
    meta.set("version", str(record.version))
    meta.set("snapshot", record.aop_wiki_snapshot_version)
    meta.set("created-at", record.created_at.isoformat())

    if record.tailored_bh:
        tbh_el = etree.SubElement(parent, "tailored-bh-assessment")
        tbh_el.set("overall-woe", record.tailored_bh.overall_ker_woe.value)
        rollup_el = etree.SubElement(tbh_el, "rollup-rationale")
        rollup_el.text = record.tailored_bh.rollup_rationale
        _tbh = record.tailored_bh
        _qu = _tbh.quantitative_understanding or _tbh.essentiality  # legacy fallback
        _axes = [
            ("biological_plausibility", _tbh.biological_plausibility),
            ("empirical_support", _tbh.empirical_support),
        ]
        if _qu is not None:
            _axes.append(
                ("quantitative_understanding" if _tbh.quantitative_understanding else "essentiality", _qu)
            )
        for key, cr in _axes:
            c_el = etree.SubElement(tbh_el, "criterion")
            c_el.set("id", key)
            c_el.set("rating", cr.rating.value)
            c_el.set("evidence-confidence", cr.evidence_confidence.value)
            narr = etree.SubElement(c_el, "narrative")
            narr.text = cr.narrative
            unc = etree.SubElement(c_el, "uncertainties")
            unc.text = cr.uncertainties
            sup_ids = etree.SubElement(c_el, "supporting-statement-ids")
            sup_ids.text = " ".join(cr.supporting_statement_ids)
            ctr_ids = etree.SubElement(c_el, "counter-statement-ids")
            ctr_ids.text = " ".join(cr.counter_statement_ids)

    # Full per-topic results (design §4) as a machine-readable superset — preserves
    # the topic narratives, tables (NCBI ids + Europe PMC refs), methods, and
    # uncertainties that cannot all be expressed in the constrained XSD elements.
    if record.topic_results:
        topics_el = etree.SubElement(parent, "topic-results")
        for key, tr in record.topic_results.items():
            t_el = etree.SubElement(topics_el, "topic")
            t_el.set("key", key)
            t_el.set("kind", tr.kind)
            if tr.rating is not None:
                t_el.set("rating", tr.rating.value)
            if tr.no_evidence:
                t_el.set("no-evidence", "true")
            narr = etree.SubElement(t_el, "narrative")
            narr.text = tr.narrative
            if tr.methods:
                m_el = etree.SubElement(t_el, "methods")
                m_el.text = tr.methods
            if tr.uncertainties:
                u_el = etree.SubElement(t_el, "uncertainties")
                u_el.text = tr.uncertainties
            if tr.table_rows:
                rows_el = etree.SubElement(t_el, "table-rows")
                rows_el.text = json.dumps(tr.table_rows)

    stmts_el = etree.SubElement(parent, "grounded-statements")
    for s in record.statements:
        s_el = etree.SubElement(stmts_el, "statement")
        s_el.set("id", s.id)
        s_el.set("consideration", s.consideration_key)
        s_el.set("status", s.status.value)
        s_el.set("supports", str(s.supports).lower())
        s_el.set("tier", str(s.study_design_tier))
        claim_el = etree.SubElement(s_el, "claim")
        claim_el.text = s.claim
        span_el = etree.SubElement(s_el, "span")
        span_el.set("pmcid", s.span.pmcid)
        span_el.set("section-xpath", s.span.section_xpath)
        span_el.set("para-idx", str(s.span.paragraph_index))
        span_el.set("char-start", str(s.span.char_start))
        span_el.set("char-end", str(s.span.char_end))
        quote_el = etree.SubElement(s_el, "verbatim-quote")
        quote_el.text = s.span.verbatim_quote


def validate_xml(root: etree._Element, schema_path: Path | None = None) -> list[str]:
    """Validate against the AOP-Wiki XSD. Returns list of error strings (empty = valid)."""
    path = schema_path or _SCHEMA_PATH
    try:
        schema = xmlschema.XMLSchema11(str(path))
        xml_str = etree.tostring(root, encoding="unicode")
        errors = list(schema.iter_errors(xml_str))
        return [str(e) for e in errors]
    except Exception as exc:
        return [f"Schema validation error: {exc}"]


def export_to_file(record: EvaluationRecord, output_path: Path) -> list[str]:
    """Build XML, validate, write to file. Returns validation errors (empty = success)."""
    root = build_ker_xml(record)
    errors = validate_xml(root)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tree = etree.ElementTree(root)
    tree.write(str(output_path), encoding="UTF-8", xml_declaration=True, pretty_print=True)
    if errors:
        log.warning("XML validation warnings for %s: %s", record.id, errors)
    else:
        log.info("Valid AOP-Wiki XML written to %s", output_path)
    return errors

```


==========================================================================================
## FILE: backend/synthesis/prisma.py  (57 lines)
==========================================================================================
```python
"""PRISMA-style review accounting — single source of truth for the flow counts.

All renderers (HTML report, Markdown report, frontend ReviewPanel) read from
EvaluationRecord.prisma_counts rather than re-deriving the numbers.
"""

from __future__ import annotations


def populate_prisma_counts(
    record,
    *,
    identified: int,
    articles,
    screened: int,
    fulltext_retrieved: int,
) -> None:
    """Populate record.prisma_counts / prisma_excluded / prisma_exclusion_reasons."""
    after_filter = len(articles)
    with_statement = len({s.span.pmcid for s in record.statements if s.span})
    total_statements = len(record.statements)

    record.prisma_counts.update({
        "identified": int(identified),
        "after_date_oa_filter": after_filter,
        "screened": int(screened),
        "fulltext_retrieved": int(fulltext_retrieved),
        "with_statement": with_statement,
        "total_statements": total_statements,
    })

    def _d(a: int, b: int) -> int:
        return max(0, a - b)

    record.prisma_excluded.update({
        "by_date_oa_filter": _d(int(identified), after_filter),
        "not_screened_for_fulltext": _d(after_filter, int(screened)),
        "fulltext_unavailable": _d(int(screened), int(fulltext_retrieved)),
        "no_grounded_statement": _d(int(fulltext_retrieved), with_statement),
    })

    record.prisma_exclusion_reasons.setdefault(
        "by_date_oa_filter",
        "Excluded by Europe PMC OA + 15-year date filter (not OA full text, preprint, or out of window).",
    )
    record.prisma_exclusion_reasons.setdefault(
        "not_screened_for_fulltext",
        "Beyond the full-text retrieval cap (lower search rank).",
    )
    record.prisma_exclusion_reasons.setdefault(
        "fulltext_unavailable",
        "Full-text JATS XML could not be fetched (404 or parse failure).",
    )
    record.prisma_exclusion_reasons.setdefault(
        "no_grounded_statement",
        "Indexed but yielded no verifiable grounded statement.",
    )

```


==========================================================================================
## FILE: backend/api/settings_mgr.py  (563 lines)
==========================================================================================
```python
"""
Settings management: API keys + AOP-Wiki snapshot download.
Keys are stored in data/settings.json (never committed).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
import re
import shutil
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

log = logging.getLogger(__name__)

_SETTINGS_PATH = Path(os.getenv("SETTINGS_PATH", "data/settings.json"))

# One source of truth for recommended cap defaults.
# Raised in v0.2.0: the evidence loop now gathers toward these per-key targets
# (not minimal 1-per-axis coverage) and full-text retrieval backfills past 404s,
# so higher caps translate into broader paper coverage and more grounded statements.
RECOMMENDED_CAPS: dict[str, int] = {
    "MAX_ARTICLES": 150,
    "MAX_FULL_TEXT": 60,
    "MAX_STMTS_PER_KEY": 30,
    "MAX_ITER": 60,
    # Statement-bank reuse: max prior grounded statements re-injected into a new
    # assessment as evidence (validated preferred). 0 disables reuse.
    "MAX_BANK_REUSE": 12,
    # Max concurrent Gemini calls admitted by the process-global token-aware
    # limiter (backend/llm_concurrency.py). TPM budgets are per-model (Tier-1).
    "LLM_MAX_CONCURRENT": 8,
    # Number of parallel gather shards when ENABLE_SHARDED_GATHER is on. Papers are
    # split round-robin by rank (whole papers per shard); each shard gathers toward
    # ceil(MAX_STMTS_PER_KEY / N) and the accepted statements are merged + deduped.
    "GATHER_SHARDS": 3,
}

# Boolean feature flags.
# FILTER_EXPERIMENTAL_ONLY is now a per-evaluation setting (KerRequest), not global.
# BANK_REUSE_ENABLED gates whether the statement bank feeds new assessments as a
# source alongside Europe PMC (default on; MAX_BANK_REUSE=0 also disables it).
RECOMMENDED_FLAGS: dict[str, bool] = {
    "BANK_REUSE_ENABLED": True,
    # Parallel sharded evidence gathering (experimental, latency). Splits the
    # full-text corpus into GATHER_SHARDS parallel gather agents and merges the
    # accepted statements. Off by default — the single-agent walk is the reference.
    "ENABLE_SHARDED_GATHER": False,
}

_CAP_BOUNDS: dict[str, tuple[int, int]] = {
    "MAX_ARTICLES": (1, 500),
    "MAX_FULL_TEXT": (1, 500),
    "MAX_STMTS_PER_KEY": (1, 100),
    "MAX_ITER": (1, 100),
    "MAX_BANK_REUSE": (0, 60),
    "LLM_MAX_CONCURRENT": (1, 64),
    "GATHER_SHARDS": (1, 8),
}

# Speed presets: cap bundles trading breadth for latency (individually
# overridable). Columns: MAX_FULL_TEXT, MAX_ITER, MAX_STMTS_PER_KEY, GATHER_SHARDS.
PRESETS: dict[str, dict[str, int]] = {
    "fast":     {"MAX_FULL_TEXT": 25, "MAX_ITER": 20, "MAX_STMTS_PER_KEY": 10, "GATHER_SHARDS": 4},
    "balanced": {"MAX_FULL_TEXT": 40, "MAX_ITER": 30, "MAX_STMTS_PER_KEY": 12, "GATHER_SHARDS": 4},
    "thorough": {"MAX_FULL_TEXT": 60, "MAX_ITER": 40, "MAX_STMTS_PER_KEY": 15, "GATHER_SHARDS": 6},
}

# Known AOP-Wiki XML download URLs (tried in order)
_AOPWIKI_DOWNLOAD_URLS = [
    "https://aopwiki.org/downloads/aop-wiki-xml.gz",   # current nightly export
    "https://aopwiki.org/aop-wiki-xml.gz",
    "https://aopwiki.org/aop-wiki-xml.zip",
    "https://aopwiki.org/downloads/aop-wiki-xml.zip",
    "https://aopwiki.org/aops.xml",
]
_AOPWIKI_SNAPSHOT_PATH = Path(os.getenv("AOPWIKI_DUMP_PATH", "data/aop-wiki-snapshot.xml"))
_AOPWIKI_META_PATH = Path(str(_AOPWIKI_SNAPSHOT_PATH) + ".meta.json")
_AOPWIKI_DOWNLOADS_PAGE = "https://aopwiki.org/downloads"
_AOPWIKI_QUARTERLY_TMPL = "https://aopwiki.org/downloads/aop-wiki-xml-{d}.gz"
_AOPWIKI_NIGHTLY_URL = "https://aopwiki.org/downloads/aop-wiki-xml.gz"
_QUARTERLY_RE = re.compile(r"aop-wiki-xml-(\d{4}-\d{2}-\d{2})\.gz")

# In-process TTL cache so the status page does not hit the downloads page on every poll.
_latest_cache: dict[str, Any] = {"ts": 0.0, "value": None}
_LATEST_TTL_S = 3600.0


def _default_fetch_html(url: str) -> str:
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        r = client.get(url, headers={"Accept": "text/html"})
        r.raise_for_status()
        return r.text


def discover_latest_quarterly(force: bool = False, fetch_html=None) -> dict[str, Any]:
    """Scrape the AOP-Wiki downloads page for the newest quarterly XML release.

    Returns {"date": "YYYY-MM-DD" | None, "url": str | None, "error": str | None}.
    ISO date strings sort chronologically, so the max string is the newest release.
    HTTP access is injectable via ``fetch_html`` (for tests); the default client
    result is cached for _LATEST_TTL_S seconds. An injected fetcher bypasses the cache.
    """
    now = time.time()
    use_cache = fetch_html is None
    cached = _latest_cache["value"]
    if not force and use_cache and cached is not None and (now - _latest_cache["ts"]) < _LATEST_TTL_S:
        return cached
    fetch_html = fetch_html or _default_fetch_html
    try:
        html = fetch_html(_AOPWIKI_DOWNLOADS_PAGE)
        dates = sorted(set(_QUARTERLY_RE.findall(html)))
        if dates:
            latest = dates[-1]
            value = {"date": latest, "url": _AOPWIKI_QUARTERLY_TMPL.format(d=latest), "error": None}
        else:
            value = {"date": None, "url": None, "error": "No quarterly releases found on downloads page"}
    except Exception as exc:  # network/parse failure — report, do not raise
        value = {"date": None, "url": None, "error": str(exc)}
    if use_cache:
        _latest_cache["ts"] = now
        _latest_cache["value"] = value
    return value


def _read_snapshot_meta() -> dict[str, Any] | None:
    if not _AOPWIKI_META_PATH.exists():
        return None
    try:
        return json.loads(_AOPWIKI_META_PATH.read_text())
    except Exception:
        return None


def _write_snapshot_meta(release: str | None, source_url: str | None, sha256: str | None) -> None:
    meta = {
        "release": release,            # quarterly date 'YYYY-MM-DD', or 'nightly'
        "source_url": source_url,
        "sha256": sha256,
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        _AOPWIKI_META_PATH.write_text(json.dumps(meta, indent=2))
    except Exception as exc:
        log.warning("Could not write snapshot meta %s: %s", _AOPWIKI_META_PATH, exc)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_currency() -> dict[str, Any]:
    """Compare the local snapshot's recorded release against the newest quarterly.

    Network call (cached). A local snapshot of unknown provenance or sourced from
    the rolling nightly export is reported as outdated, so the UI recommends pinning
    to the newest citable quarterly release.
    """
    exists = _AOPWIKI_SNAPSHOT_PATH.exists()
    meta = _read_snapshot_meta()
    local_release = meta.get("release") if meta else None
    latest = discover_latest_quarterly()
    latest_date = latest["date"]
    known = bool(meta and local_release not in (None, "nightly"))
    if not exists or latest_date is None:
        outdated = False  # nothing to compare, or could not check → do not nag
    elif not known:
        outdated = True   # unknown provenance or nightly → recommend a pinned quarterly
    else:
        outdated = local_release < latest_date
    return {
        "exists": exists,
        "local_release": local_release,
        "local_release_known": known,
        "latest_quarterly": latest_date,
        "latest_url": latest["url"],
        "outdated": outdated,
        "error": latest["error"],
    }


def snapshot_release_label(version: str | None = None) -> str:
    """Human-readable provenance for the local AOP-Wiki snapshot.

    Leads with the quarterly RELEASE DATE recorded in the ``.meta.json`` sidecar
    (the citable, human-meaningful identifier for a quarterly export) rather than
    the opaque content hash. ``version`` is the snapshot's content id (sha256[:12]);
    the sidecar date is used only when it describes that same file. Falls back to
    the technical id when provenance was not recorded (e.g. a hand-placed file).
    """
    meta = _read_snapshot_meta() or {}
    release = meta.get("release")
    meta_id = (meta.get("sha256") or "")[:12]
    matches = version is None or (bool(meta_id) and meta_id == (version or "")[:12])
    if matches and release and release != "nightly":
        return f"{release} quarterly release"
    if matches and release == "nightly":
        return "rolling nightly export (not a pinned quarterly)"
    if version:
        return f"id {version[:12]}"
    return "release date not recorded"


def load_settings() -> dict[str, Any]:
    if _SETTINGS_PATH.exists():
        try:
            return json.loads(_SETTINGS_PATH.read_text())
        except Exception:
            pass
    return {}


def save_settings(settings: dict[str, Any]) -> None:
    _SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Merge with existing (don't wipe keys the user didn't submit)
    existing = load_settings()
    existing.update({k: v for k, v in settings.items() if v not in (None, "")})
    _SETTINGS_PATH.write_text(json.dumps(existing, indent=2))
    # Apply to environment immediately so downstream code picks them up
    for key in ("GEMINI_API_KEY", "GEMINI_MODEL", "NCBI_API_KEY"):
        if key in existing and existing[key]:
            os.environ[key] = existing[key]
    for key in RECOMMENDED_CAPS:
        if key in existing and existing[key] not in (None, ""):
            os.environ[key] = str(existing[key])
    for key in RECOMMENDED_FLAGS:
        if key in existing and existing[key] is not None:
            os.environ[key] = str(existing[key]).lower()
    log.info("Settings saved.")


def get_cap(key: str) -> int:
    """Return the effective cap for *key*, clamped to valid bounds.

    Priority: env var > saved settings.json > RECOMMENDED_CAPS default.
    Blank / missing → RECOMMENDED_CAPS[key].
    """
    if key not in RECOMMENDED_CAPS:
        raise KeyError(f"Unknown cap key: {key!r}")
    lo, hi = _CAP_BOUNDS[key]
    recommended = RECOMMENDED_CAPS[key]
    # Check environment first
    env_val = os.environ.get(key)
    if env_val:
        try:
            return max(lo, min(hi, int(env_val)))
        except ValueError:
            pass
    # Then saved settings
    saved = load_settings().get(key)
    if saved not in (None, ""):
        try:
            return max(lo, min(hi, int(saved)))
        except ValueError:
            pass
    return recommended


def get_flag(key: str) -> bool:
    """Return the effective boolean flag for *key*.

    Priority: env var > saved settings.json > RECOMMENDED_FLAGS default.
    """
    if key not in RECOMMENDED_FLAGS:
        raise KeyError(f"Unknown flag key: {key!r}")
    recommended = RECOMMENDED_FLAGS[key]
    # Check environment first
    env_val = os.environ.get(key)
    if env_val is not None:
        return env_val.lower() in ("true", "1", "yes")
    # Then saved settings
    saved = load_settings().get(key)
    if saved is not None:
        if isinstance(saved, bool):
            return saved
        return str(saved).lower() in ("true", "1", "yes")
    return recommended


def get_setting(key: str, default: str | None = None) -> str | None:
    val = os.environ.get(key)
    if val:
        return val
    return load_settings().get(key, default)


# ── per-stage model routing (latency) ────────────────────────────────────────
# Fast/cheap work (evidence gather loop + per-species study extraction) can run on
# a smaller model than the reasoning work (rated verdict + prose/applicability
# topics). Each role resolves: explicit role setting > GEMINI_MODEL (the single
# UI picker) > role default. Mechanical extraction is NEVER routed to a Pro model
# (slow + costly for little benefit); a Pro verdict is allowed but warned.
_MODEL_ROLE_DEFAULTS: dict[str, str] = {
    "extraction": "gemini-2.5-flash-lite",
    "verdict": "gemini-2.5-flash",
}
_ROLE_SETTING_KEY: dict[str, str] = {
    "extraction": "EXTRACTION_MODEL",
    "verdict": "VERDICT_MODEL",
}


def _is_pro_model(model: str | None) -> bool:
    return "pro" in (model or "").lower()


def _active_preset_name() -> str | None:
    """Return the preset whose full cap bundle matches the current effective caps, else None."""
    for name, bundle in PRESETS.items():
        if all(get_cap(k) == v for k, v in bundle.items()):
            return name
    return None


def get_model(role: str) -> str:
    """Resolve the Gemini model id for a pipeline stage role.

    role in {"extraction", "verdict"}. Priority: role setting (EXTRACTION_MODEL /
    VERDICT_MODEL) > GEMINI_MODEL > role default. Extraction is downgraded off any
    Pro model to gemini-2.5-flash; a Pro verdict is permitted with a warning.
    """
    role_default = _MODEL_ROLE_DEFAULTS.get(role, "gemini-2.5-flash")
    explicit = get_setting(_ROLE_SETTING_KEY[role]) if role in _ROLE_SETTING_KEY else None
    base = (explicit or get_setting("GEMINI_MODEL") or role_default).strip()
    if role == "extraction" and _is_pro_model(base):
        log.warning(
            "Extraction stage resolved to a Pro model (%s); downgrading to gemini-2.5-flash "
            "\u2014 the gather loop and study extraction do not benefit from Pro.", base,
        )
        return "gemini-2.5-flash"
    if role == "verdict" and _is_pro_model(base):
        log.warning(
            "Verdict stage is set to a Pro model (%s) \u2014 ratings and prose topics will be "
            "slower and costlier than gemini-2.5-flash.", base,
        )
    return base


def is_configured() -> bool:
    """Returns True only when the minimum required keys are present."""
    return bool(get_setting("GEMINI_API_KEY"))


def settings_status() -> dict[str, Any]:
    s = load_settings()
    snap = _AOPWIKI_SNAPSHOT_PATH
    return {
        "gemini_api_key_set": bool(s.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")),
        "gemini_model": s.get("GEMINI_MODEL") or os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash",
        "extraction_model": s.get("EXTRACTION_MODEL") or os.environ.get("EXTRACTION_MODEL") or "",
        "verdict_model": s.get("VERDICT_MODEL") or os.environ.get("VERDICT_MODEL") or "",
        "extraction_model_effective": get_model("extraction"),
        "verdict_model_effective": get_model("verdict"),
        "ncbi_api_key_set": bool(s.get("NCBI_API_KEY") or os.environ.get("NCBI_API_KEY")),
        "aopwiki_snapshot_exists": snap.exists(),
        "aopwiki_snapshot_path": str(snap),
        "aopwiki_snapshot_size_mb": round(snap.stat().st_size / 1_048_576, 1) if snap.exists() else None,
        "aopwiki_snapshot_mtime": datetime.fromtimestamp(snap.stat().st_mtime, tz=timezone.utc).isoformat() if snap.exists() else None,
        "aopwiki_snapshot_release": (_read_snapshot_meta() or {}).get("release"),
        "is_configured": is_configured(),
        # Effective cap values (user-saved or recommended defaults)
        "cap_max_articles": get_cap("MAX_ARTICLES"),
        "cap_max_full_text": get_cap("MAX_FULL_TEXT"),
        "cap_max_stmts_per_key": get_cap("MAX_STMTS_PER_KEY"),
        "cap_max_iter": get_cap("MAX_ITER"),
        "cap_gather_shards": get_cap("GATHER_SHARDS"),
        "presets": PRESETS,
        "active_preset": _active_preset_name(),
        # Recommended defaults (for UI placeholder hints)
        "recommended_caps": RECOMMENDED_CAPS,
    }


def apply_saved_settings() -> None:
    """Call on startup to push saved keys into os.environ."""
    s = load_settings()
    for key in ("GEMINI_API_KEY", "GEMINI_MODEL", "NCBI_API_KEY", "EXTRACTION_MODEL", "VERDICT_MODEL"):
        if key in s and s[key] and not os.environ.get(key):
            os.environ[key] = s[key]


def reset_caps_to_recommended() -> None:
    """Clear any persisted retrieval caps so every new session starts from
    RECOMMENDED_CAPS. Called at startup; API keys and other settings are preserved.
    An explicit env-var cap (e.g. MAX_ARTICLES) still overrides, by design.
    """
    s = load_settings()
    removed = [k for k in RECOMMENDED_CAPS if k in s]
    if not removed:
        return
    for k in removed:
        s.pop(k, None)
    try:
        _SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        _SETTINGS_PATH.write_text(json.dumps(s, indent=2))
        log.info("Reset retrieval caps to recommended (cleared: %s).", ", ".join(removed))
    except Exception as exc:
        log.warning("Could not reset caps to recommended: %s", exc)


# ── AOP-Wiki download ─────────────────────────────────────────────────────────

def download_aopwiki_snapshot(progress_cb=None, release: str | None = None) -> dict[str, Any]:
    """
    Download the AOP-Wiki XML snapshot (structure-only source).

    By default fetches the newest *quarterly* release (reproducible / citable).
    Pass release="YYYY-MM-DD" to pin a specific quarterly, or release="nightly"
    for the rolling nightly export. Falls back to the legacy URL list if the
    downloads page cannot be read. Writes a sidecar <snapshot>.meta.json that
    records which release was stored (used by snapshot_currency()).
    Returns {"ok", "path", "size_mb", "release", "error"}.
    """
    _AOPWIKI_SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = _AOPWIKI_SNAPSHOT_PATH.with_suffix(".tmp")

    # Build an ordered (url, release-tag) candidate list: preferred release first,
    # then legacy fallbacks (nightly + alternate archive shapes).
    candidates: list[tuple[str, str | None]] = []
    if release == "nightly":
        candidates.append((_AOPWIKI_NIGHTLY_URL, "nightly"))
    else:
        if release:
            q = {"date": release, "url": _AOPWIKI_QUARTERLY_TMPL.format(d=release), "error": None}
        else:
            q = discover_latest_quarterly()
        if q["url"]:
            candidates.append((q["url"], q["date"]))
            if progress_cb:
                progress_cb(f"Newest quarterly release: {q['date']}")
        elif progress_cb and q["error"]:
            progress_cb(f"Could not read downloads page ({q['error']}); trying fallbacks …")
    for u in _AOPWIKI_DOWNLOAD_URLS:
        tag = "nightly" if u == _AOPWIKI_NIGHTLY_URL else None
        if (u, tag) not in candidates:
            candidates.append((u, tag))

    last_error: str | None = None
    for url, tag in candidates:
        if progress_cb:
            progress_cb(f"Trying {url} …")
        result = _try_download(url, tmp_path, progress_cb)
        if result["ok"]:
            try:
                sha = _sha256_file(_AOPWIKI_SNAPSHOT_PATH)
            except Exception:
                sha = None
            _write_snapshot_meta(tag, url, sha)
            result["release"] = tag
            if progress_cb:
                label = tag if tag else "snapshot"
                progress_cb(f"Recorded local release: {label}")
            return result
        last_error = result.get("error") or last_error

    return {
        "ok": False,
        "path": None,
        "size_mb": None,
        "release": None,
        "error": (
            (f"{last_error}. " if last_error else "")
            + "Could not download AOP-Wiki snapshot from any known URL. "
            "Please download it manually from https://aopwiki.org/downloads "
            f"and place the XML file at {_AOPWIKI_SNAPSHOT_PATH}"
        ),
    }


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=8))
def _try_download(url: str, tmp_path: Path, progress_cb=None) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=120, follow_redirects=True) as client:
            with client.stream("GET", url) as r:
                if r.status_code in (403, 404):
                    return {"ok": False, "error": f"HTTP {r.status_code} from {url}"}
                r.raise_for_status()
                total = int(r.headers.get("content-length", 0))
                downloaded = 0
                with open(tmp_path, "wb") as f:
                    for chunk in r.iter_bytes(chunk_size=65536):
                        f.write(chunk)
                        downloaded += len(chunk)
                        if progress_cb and total:
                            pct = int(downloaded / total * 100)
                            progress_cb(f"Downloading… {pct}% ({downloaded // 1024} KB)")

        # Handle gz / zip / plain xml
        if url.endswith(".gz") or _is_gzip(tmp_path):
            xml_path = _extract_xml_from_gz(tmp_path)
        elif url.endswith(".zip") or _is_zip(tmp_path):
            xml_path = _extract_xml_from_zip(tmp_path)
        else:
            xml_path = _AOPWIKI_SNAPSHOT_PATH
            shutil.move(str(tmp_path), str(xml_path))

        if progress_cb:
            size_mb = xml_path.stat().st_size / 1_048_576
            progress_cb(f"AOP-Wiki snapshot saved ({size_mb:.1f} MB) → {xml_path}")

        return {
            "ok": True,
            "path": str(xml_path),
            "size_mb": round(xml_path.stat().st_size / 1_048_576, 1),
            "error": None,
        }

    except httpx.HTTPStatusError as exc:
        return {"ok": False, "error": str(exc)}
    except Exception as exc:
        log.warning("Download attempt failed for %s: %s", url, exc)
        return {"ok": False, "error": str(exc)}


def _is_gzip(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(2) == b"\x1f\x8b"
    except Exception:
        return False


def _is_zip(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(4) == b"PK\x03\x04"
    except Exception:
        return False


def _extract_xml_from_gz(gz_path: Path) -> Path:
    with gzip.open(gz_path, "rb") as f_in:
        with open(_AOPWIKI_SNAPSHOT_PATH, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
    gz_path.unlink(missing_ok=True)
    return _AOPWIKI_SNAPSHOT_PATH


def _extract_xml_from_zip(zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path) as zf:
        xml_names = [n for n in zf.namelist() if n.endswith(".xml")]
        if not xml_names:
            raise ValueError("No XML file found inside the downloaded zip archive.")
        xml_name = xml_names[0]
        extracted = _AOPWIKI_SNAPSHOT_PATH.parent / xml_name
        zf.extract(xml_name, _AOPWIKI_SNAPSHOT_PATH.parent)
        extracted.rename(_AOPWIKI_SNAPSHOT_PATH)
    zip_path.unlink(missing_ok=True)
    return _AOPWIKI_SNAPSHOT_PATH

```


==========================================================================================
## FILE: backend/retrieval/epmc.py  (516 lines)
==========================================================================================
```python
"""
Europe PMC client.
OA filter: OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y AND NOT SRC:PPR
Full text via fullTextXML endpoint.
Respects rate limits; caches aggressively.
"""

from __future__ import annotations

import logging
import os
import random
import time
from datetime import datetime, timezone
from typing import Any

import httpx
from tenacity import (
    RetryError,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential,
)

log = logging.getLogger(__name__)


class EpmcUnavailable(RuntimeError):
    """Europe PMC is persistently unreachable (503/timeout) — a user-facing job state,
    raised after the retry ceiling is exhausted so the orchestrator can surface a
    'source temporarily unavailable' message instead of an uncaught RetryError."""

_EPMC_BASE = os.getenv("EPMC_API_BASE", "https://www.ebi.ac.uk/europepmc/webservices/rest")
_SEARCH_URL = f"{_EPMC_BASE}/search"
_FT_URL = f"{_EPMC_BASE}/{{pmcid}}/fullTextXML"
import re as _re
from datetime import datetime as _dt

_OA_FILTER = "OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y AND NOT SRC:PPR"
# Open-access/full-text base WITHOUT the preprint exclusion (added back conditionally;
# preprints are SRC:PPR, so a hardcoded "NOT SRC:PPR" would make the Preprint filter
# return nothing). Verified against the live Europe PMC API.
_OA_BASE = "OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y"
_NO_PREPRINT = "NOT SRC:PPR"

# Map the four UI publication-type options (lower-cased) to correct Europe PMC
# query clauses. "research-article" is a positive primary-research tag (reviews are
# "Review"/"review-article"), which excludes reviews by construction — far more
# reliable than including "Journal Article" (which ALSO tags reviews) and subtracting.
_TYPE_CLAUSES: dict[str, str] = {
    "journal article": 'PUB_TYPE:"research-article"',
    "research article": 'PUB_TYPE:"research-article"',
    "review": 'PUB_TYPE:"Review" OR PUB_TYPE:"review-article" OR PUB_TYPE:"Systematic Review" OR PUB_TYPE:"Meta-Analysis"',
    "preprint": "SRC:PPR",
    "book chapter": 'SRC:CBA OR PUB_TYPE:"Book"',
    "book": 'SRC:CBA OR PUB_TYPE:"Book"',
    "books & documents": 'SRC:CBA OR PUB_TYPE:"Book"',
}
_PREPRINT_OPTIONS = {"preprint"}
_RESEARCH_OPTIONS = {"journal article", "research article"}
_DATE_WINDOW_YEARS = 15  # cover established biology; most key mechanistic papers are 5-15 years old

# Europe PMC PUB_TYPE values that denote a review (not primary/experimental research).
# Used to EXCLUDE reviews when the user asks only for research articles — a review is
# also tagged PUB_TYPE:"Journal Article", so inclusion alone cannot separate them.
_REVIEW_PUB_TYPES = ("Review", "review-article", "Systematic Review", "Meta-Analysis")

# Europe PMC / MEDLINE publication types → canonical Ponder study_type. EPMC's
# pubTypeList is AUTHORITATIVE for the source paper's design; the LLM vocabulary
# lacks RCT / clinical-trial / guideline / meta-analysis and would otherwise
# mislabel them "Observational". Ordered most-specific-first.
_PUBTYPE_TO_STUDY_TYPE: list[tuple[frozenset[str], str]] = [
    (frozenset({"randomized controlled trial", "randomised controlled trial"}),
     "Experimental \u2014 randomized controlled trial"),
    (frozenset({"clinical trial", "controlled clinical trial", "pragmatic clinical trial",
                "clinical trial, phase i", "clinical trial, phase ii",
                "clinical trial, phase iii", "clinical trial, phase iv",
                "clinical trial protocol", "clinical trial, veterinary"}),
     "Experimental \u2014 clinical trial"),
    (frozenset({"practice guideline", "guideline", "consensus development conference",
                "consensus development conference, nih"}), "Practice guideline"),
    (frozenset({"meta-analysis"}), "Meta-analysis"),
    (frozenset({"systematic review"}), "Systematic review"),
    (frozenset({"case reports", "case report"}), "Case report"),
    (frozenset({"observational study", "observational study, veterinary"}), "Observational"),
    (frozenset({"review", "review-article", "scoping review"}), "Narrative review"),
    (frozenset({"editorial", "letter", "comment", "news", "published erratum",
                "retraction of publication"}), "Other"),
]


def study_type_from_pubtypes(pub_types) -> str | None:
    """Map a Europe PMC pubType list to a canonical study_type, or None when EPMC
    gives only generic tags (e.g. "Journal Article") — then the LLM's full-text
    classification (in vitro / in vivo / in silico) is kept instead."""
    norm = {str(t).strip().lower() for t in (pub_types or [])}
    for keys, label in _PUBTYPE_TO_STUDY_TYPE:
        if norm & keys:
            return label
    return None


def _is_review_type(t: str) -> bool:
    """True if the requested article type is a review/meta-analysis kind."""
    tl = t.strip().lower()
    return "review" in tl or "meta-analysis" in tl


# Study-type labels that count as a review/guideline for exclusion purposes.
REVIEW_STUDY_TYPES: frozenset[str] = frozenset({
    "Practice guideline", "Meta-analysis", "Systematic review", "Narrative review",
})


def reviews_selected(selected_types) -> bool:
    """True if the user's pub-type selection explicitly includes a review kind."""
    return bool(selected_types) and any(_is_review_type(t) for t in selected_types)


def is_review_source(pub_types) -> bool:
    """True if a paper's authoritative pubtype resolves to a review/guideline kind."""
    return study_type_from_pubtypes(pub_types) in REVIEW_STUDY_TYPES
_PAGE_SIZE = 25
_MIN_DELAY = 1.2        # minimum seconds between any two requests
_JITTER     = 0.4       # random extra delay (uniform 0–_JITTER) to avoid burst
_RATE_LIMIT_BACKOFF = 10  # seconds to back off on 429


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.ReadTimeout, httpx.ConnectTimeout, httpx.PoolTimeout)):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (429, 503, 502, 504)


class ArticleMetadata:
    __slots__ = ("pmcid", "pmid", "title", "authors", "journal", "year", "doi", "abstract", "pub_types")

    def __init__(self, pmcid: str, pmid: str, title: str, authors: list[str],
                 journal: str, year: str | None, doi: str | None,
                 abstract: str | None = None, pub_types: list[str] | None = None) -> None:
        self.pmcid = pmcid
        self.pmid = pmid
        self.title = title
        self.authors = authors
        self.pub_types = pub_types or []
        self.journal = journal
        self.year = year
        self.doi = doi
        self.abstract = abstract or ""

    def apa7_citation(self) -> str:
        """Generate APA 7th edition citation string deterministically."""
        author_str = _format_authors_apa(self.authors)
        year_str = f"({self.year})" if self.year else "(n.d.)"
        doi_str = f" https://doi.org/{self.doi}" if self.doi else ""
        return f"{author_str} {year_str}. {self.title}. {self.journal}.{doi_str}"


def _format_authors_apa(authors: list[str]) -> str:
    if not authors:
        return "Unknown"
    if len(authors) > 20:
        first_19 = "; ".join(_invert_name(a) for a in authors[:19])
        return f"{first_19}; ... {_invert_name(authors[-1])}"
    return "; ".join(_invert_name(a) for a in authors)


def _invert_name(name: str) -> str:
    """Convert 'First Last' or 'Last, F.' to APA 'Last, F.' format."""
    name = name.strip()
    if not name:
        return name
    # Already inverted: "Last, F. M." — keep as-is
    if "," in name:
        return name
    parts = name.split()
    if len(parts) == 1:
        return name
    # "First [Middle] Last" → "Last, F. [M.]"
    last = parts[-1]
    initials = " ".join(p[0].upper() + "." for p in parts[:-1] if p)
    return f"{last}, {initials}"


class EpmcClient:
    def __init__(self, store=None) -> None:
        self._store = store
        self._last_request = 0.0
        # Raw EPMC totalHitCount from the most recent search() call (PRISMA "identified").
        self.last_total_hit_count: int = 0

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request
        delay = _MIN_DELAY + random.uniform(0, _JITTER)
        if elapsed < delay:
            time.sleep(delay - elapsed)
        self._last_request = time.monotonic()

    def search(
        self, query: str, max_results: int = 50,
        date_window_years: int | None = _DATE_WINDOW_YEARS,
        article_types: list[str] | None = None,
    ) -> list[ArticleMetadata]:
        """Search Europe PMC with the OA filter applied. Raises ``EpmcUnavailable``
        when the source is persistently down (after the retry ceiling).

        ``article_types`` accepts Europe PMC ARTICLE_TYPE values, e.g.
        ``["research-article"]`` or ``["research-article", "review-article"]``.
        Pass ``None`` (default) to apply no article-type filter (all types).
        """
        try:
            return self._search(query, max_results, date_window_years, article_types)
        except RetryError as exc:
            raise EpmcUnavailable(
                "Europe PMC search is temporarily unavailable (repeated 503/timeout). "
                "Please retry in a few minutes."
            ) from exc

    @retry(stop=stop_after_attempt(8), wait=wait_random_exponential(min=3, max=90),
           retry=retry_if_exception(_is_retryable))
    def _search(
        self, query: str, max_results: int = 50,
        date_window_years: int | None = _DATE_WINDOW_YEARS,
        article_types: list[str] | None = None,
    ) -> list[ArticleMetadata]:
        """Search Europe PMC with the OA filter applied.

        ``date_window_years`` bounds publication date (default 15 years); pass
        ``None`` to relax it entirely — biological plausibility endorses canonical
        reviews/textbooks that are often older (Handbook §3G-i, design §2).
        """
        if date_window_years is not None:
            year_from = _dt.now().year - date_window_years
            date_filter = f" AND FIRST_PDATE:[{year_from} TO {_dt.now().year}]"
        else:
            date_filter = ""
        if article_types:
            # Map each UI option to its correct Europe PMC clause (verified live).
            norm = [t.strip().lower() for t in article_types]
            wants_preprints = any(t in _PREPRINT_OPTIONS for t in norm)
            wants_reviews = any(_is_review_type(t) for t in norm)
            # Preprints are SRC:PPR — only keep the "NOT SRC:PPR" guard when preprints
            # were NOT requested (otherwise the filter would exclude the very records asked for).
            oa = _OA_BASE if wants_preprints else f"{_OA_BASE} AND {_NO_PREPRINT}"
            clauses = [f"({_TYPE_CLAUSES[t]})" for t in norm if t in _TYPE_CLAUSES]
            if not clauses:
                # Unknown option value(s) → apply no type filter (all OA full-text types).
                full_query = f"({query}) AND {oa}{date_filter}"
            else:
                type_clause = " OR ".join(clauses)
                full_query = f"({query}) AND {oa}{date_filter} AND ({type_clause})"
                # Belt-and-suspenders: when ONLY research articles are requested, drop the
                # minority of records dual-tagged research-article AND review.
                research_only = (
                    any(t in _RESEARCH_OPTIONS for t in norm)
                    and not wants_reviews and not wants_preprints
                    and not any(t in ("book", "book chapter", "books & documents") for t in norm)
                )
                if research_only:
                    excl = " OR ".join(f'PUB_TYPE:"{t}"' for t in _REVIEW_PUB_TYPES)
                    full_query = f"{full_query} NOT ({excl})"
        else:
            full_query = f"({query}) AND {_OA_FILTER}{date_filter}"
        results: list[ArticleMetadata] = []
        cursor = "*"
        log.debug("EPMC full_query: %r", full_query)
        log.info("EPMC search: %s", full_query)
        while len(results) < max_results:
            self._throttle()
            with httpx.Client(timeout=60) as client:
                r = client.get(_SEARCH_URL, params={
                    "query": full_query,
                    "format": "json",
                    "pageSize": min(_PAGE_SIZE, max_results - len(results)),
                    "cursorMark": cursor,
                    "resultType": "core",
                })
                r.raise_for_status()
                data = r.json()
            # Surface the raw total hit count (PRISMA "identified") from the
            # first page; EPMC reports it on every page.
            try:
                self.last_total_hit_count = int(data.get("hitCount", 0)) or self.last_total_hit_count
            except (TypeError, ValueError):
                pass
            hits = data.get("resultList", {}).get("result", [])
            for h in hits:
                meta = _parse_metadata(h)
                if meta:
                    results.append(meta)
            next_cursor = data.get("nextCursorMark")
            if not next_cursor or next_cursor == cursor or not hits:
                break
            cursor = next_cursor
        log.info("EPMC search returned %d articles", len(results))
        return results[:max_results]

    def fetch_fulltext_xml(self, pmcid: str) -> str | None:
        """Fetch full-text JATS XML. Returns raw XML string or None (404). Raises
        ``EpmcUnavailable`` when the source is persistently down."""
        try:
            return self._fetch_fulltext_xml(pmcid)
        except RetryError as exc:
            raise EpmcUnavailable(
                f"Europe PMC full-text fetch for {pmcid} is temporarily unavailable "
                "(repeated 503/timeout)."
            ) from exc

    @retry(stop=stop_after_attempt(8), wait=wait_random_exponential(min=_RATE_LIMIT_BACKOFF, max=90),
           retry=retry_if_exception(_is_retryable))
    def _fetch_fulltext_xml(self, pmcid: str) -> str | None:
        """Fetch full-text JATS XML. Returns raw XML string or None."""
        if self._store:
            cached = self._store.get_cached_jats(pmcid)
            if cached:
                log.debug("JATS cache hit: %s", pmcid)
                return cached
        url = _FT_URL.format(pmcid=pmcid)
        self._throttle()
        log.info("Fetching full text: %s", url)
        with httpx.Client(timeout=90) as client:
            r = client.get(url)
        if r.status_code == 429:
            log.warning("EPMC rate limit hit for %s — backing off", pmcid)
            r.raise_for_status()   # triggers tenacity retry
        if r.status_code == 404:
            log.warning("Full text not found for %s", pmcid)
            return None
        r.raise_for_status()
        xml_text = r.text
        if self._store:
            self._store.cache_jats(pmcid, xml_text, datetime.now(timezone.utc))
        return xml_text


def search_articles(
    query: str,
    store=None,
    max_results: int = 50,
    mesh_expand: bool = True,
    date_window_years: int | None = _DATE_WINDOW_YEARS,
    article_types: list[str] | None = None,
) -> tuple[list[ArticleMetadata], list[str], int]:
    """High-level search with optional MeSH synonym expansion.

    ``date_window_years=None`` relaxes the publication-date window (used by the
    biological-plausibility query — Handbook §3G-i).

    ``article_types`` filters by Europe PMC ARTICLE_TYPE, e.g.
    ``["research-article"]``. Pass ``None`` to apply no filter (all types).

    Returns (articles, expanded_terms, total_hit_count) where total_hit_count is
    the raw EPMC hitCount (PRISMA "identified").
    """
    client = EpmcClient(store=store)
    expanded_terms = [query]
    if mesh_expand:
        synonyms = _mesh_expand(query)
        if synonyms:
            expanded_terms.extend(synonyms)
            query = " OR ".join(f'"{t}"' for t in expanded_terms)
            log.info("MeSH-expanded query: %s", query)
    articles = client.search(query, max_results=max_results, date_window_years=date_window_years,
                             article_types=article_types)
    return articles, expanded_terms, client.last_total_hit_count


def _mesh_expand(term: str) -> list[str]:
    """Simple synonym expansion via NCBI E-utilities (best-effort, no failure on error)."""
    try:
        with httpx.Client(timeout=10) as client:
            r = client.get(
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                params={"db": "mesh", "term": term, "retmode": "json", "retmax": "5"},
            )
            r.raise_for_status()
            data = r.json()
        ids = data.get("esearchresult", {}).get("idlist", [])
        synonyms = []
        for mid in ids[:3]:
            sr = client.get(
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                params={"db": "mesh", "id": mid, "retmode": "xml"},
            )
            from lxml import etree as _et
            root = _et.fromstring(sr.content)
            for entry in root.findall(".//Entry"):
                if entry.text:
                    synonyms.append(entry.text.strip())
        return synonyms[:5]
    except Exception as exc:
        log.debug("MeSH expansion failed (non-fatal): %s", exc)
        return []


def _parse_metadata(h: dict[str, Any]) -> ArticleMetadata | None:
    pmcid = h.get("pmcid") or h.get("id", "")
    if not pmcid:
        return None
    authors = []
    for a in h.get("authorList", {}).get("author", []):
        first = a.get("firstName", "").strip()
        last = a.get("lastName", "").strip()
        if first and last:
            name = f"{first} {last}"
        else:
            name = a.get("fullName", "").strip() or f"{last} {a.get('initials', '')}".strip()
        if name:
            authors.append(name)
    journal_info = h.get("journalInfo", {})
    journal = journal_info.get("journal", {}).get("title", "") or h.get("source", "")
    year = journal_info.get("yearOfPublication") or h.get("pubYear")
    abstract = h.get("abstractText") or h.get("abstract") or ""
    pub_types = [str(p) for p in (h.get("pubTypeList", {}) or {}).get("pubType", []) if p]
    # Strip HTML-like tags from abstract
    abstract = _re.sub(r"<[^>]+>", " ", abstract).strip()
    return ArticleMetadata(
        pmcid=pmcid,
        pmid=str(h.get("pmid", "")),
        title=h.get("title", ""),
        authors=authors,
        journal=journal,
        year=str(year) if year else None,
        doi=h.get("doi"),
        abstract=abstract,
        pub_types=pub_types,
    )


def screen_articles_for_relevance(
    articles: list[ArticleMetadata],
    upstream_ke: str,
    downstream_ke: str,
    ker_description: str,
    model_client,
    max_selected: int = 25,
    progress_cb=None,
) -> list[ArticleMetadata]:
    """PRISMA-style abstract screening: LLM selects most relevant articles for this KER.

    Sends all titles + abstracts to Gemini in one call; returns up to max_selected PMCIDs
    that directly support evidence for the upstream → downstream KER.
    Falls back to returning all articles if the LLM call fails.
    """
    import json as _json

    if not articles:
        return []
    if len(articles) <= max_selected:
        return articles

    if progress_cb:
        progress_cb(f"PRISMA screening: reviewing {len(articles)} abstracts for relevance…")

    candidates = []
    for i, a in enumerate(articles):
        snippet = a.abstract[:400] if a.abstract else "(no abstract)"
        candidates.append(
            f"[{i}] PMCID={a.pmcid}\nTitle: {a.title}\nAbstract: {snippet}"
        )

    prompt = (
        f"You are screening abstracts for a systematic evidence review.\n"
        f"Key Event Relationship (KER): {upstream_ke} → {downstream_ke}\n"
        f"KER context: {ker_description}\n\n"
        f"Select the {max_selected} articles MOST LIKELY to contain direct evidence "
        f"(mechanistic, experimental, or computational) about this specific causal link.\n"
        f"Exclude articles that only tangentially mention either KE without addressing the link.\n\n"
        f"Articles:\n{'---'.join(candidates)}\n\n"
        f"Respond with a JSON array of selected indices (integers 0-{len(articles)-1}), "
        f"e.g. [0, 3, 7, ...]. Output ONLY the JSON array, nothing else."
    )

    try:
        from google.genai import types as _types
        from backend.llm_config import thinking_config_for
        from backend.llm_concurrency import gated_generate
        _screen_model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        response = gated_generate(
            model_client,
            model=_screen_model,
            contents=prompt,
            config=_types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=4096,
                thinking_config=thinking_config_for(_screen_model),
            ),
        )
        text = response.text.strip()
        log.debug("PRISMA screening raw response: %s", text[:300])
        # Strip markdown fences if present
        text = _re.sub(r"```[a-z]*\n?", "", text).strip()
        # Find the first JSON array (may contain multi-digit numbers)
        m = _re.search(r"\[[\d,\s]+\]", text)
        if not m:
            # Try to extract all numbers mentioned and build an array
            nums = _re.findall(r"\b(\d+)\b", text)
            if nums:
                indices = [int(n) for n in nums]
                log.info("PRISMA screening: extracted %d indices from free text", len(indices))
            else:
                log.warning("PRISMA screening: could not parse LLM response, using top %d", max_selected)
                return articles[:max_selected]
        else:
            indices = _json.loads(m.group())
        valid = [articles[i] for i in indices if 0 <= i < len(articles)]
        log.info("PRISMA screening: selected %d / %d articles", len(valid), len(articles))
        if progress_cb:
            progress_cb(f"PRISMA screening: {len(valid)} articles selected for full-text retrieval.")
        return valid[:max_selected]
    except Exception as exc:
        log.warning("PRISMA screening failed (non-fatal): %s — using top %d", exc, max_selected)
        return articles[:max_selected]



```


==========================================================================================
## FILE: backend/retrieval/taxonomy.py  (77 lines)
==========================================================================================
```python
"""Deterministic NCBI Taxonomy resolution for taxonomic-applicability rows.

The applicability LLM is asked for an ``ncbi_id`` but routinely omits it, so the
column rendered empty. This module resolves the real NCBI Taxonomy ID from the
row's term (scientific binomial OR common name) via NCBI E-utilities and builds
the taxonomy-browser link AOP-Wiki uses. Best-effort: any failure leaves the row
untouched and never fails a run. Results are cached per (name, api_key).
"""

from __future__ import annotations

import logging
import os
from functools import lru_cache

import httpx

log = logging.getLogger(__name__)

_ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"


def taxon_browser_url(taxon_id: str) -> str:
    """NCBI Taxonomy Browser URL for a taxon id (same target AOP-Wiki links to)."""
    return f"https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?mode=Info&id={taxon_id}"


@lru_cache(maxsize=2048)
def _esearch_taxonomy(term: str, api_key: str) -> str | None:
    params = {"db": "taxonomy", "term": term, "retmode": "json", "retmax": "1"}
    if api_key:
        params["api_key"] = api_key
    with httpx.Client(timeout=10) as client:
        r = client.get(_ESEARCH, params=params)
        r.raise_for_status()
        ids = r.json().get("esearchresult", {}).get("idlist", [])
    return ids[0] if ids else None


def resolve_taxon_id(name: str, api_key: str = "") -> str | None:
    """Resolve a species name to its NCBI Taxonomy ID, or None.

    Tries a scientific-name match first (precise), then a general taxonomy search
    (catches common names like 'rat', 'zebrafish'). Best-effort — returns None on
    any network/parse error or no hit.
    """
    name = (name or "").strip()
    if not name:
        return None
    for term in (f"{name}[Scientific Name]", name):
        try:
            tid = _esearch_taxonomy(term, api_key)
        except Exception as exc:  # noqa: BLE001 — resolution must never fail a run
            log.debug("taxon resolve failed for %r (%s): %s", name, term, exc)
            return None
        if tid:
            return tid
    return None


def fill_taxon_ids(rows: list[dict], api_key: str | None = None, name_key: str = "term") -> list[dict]:
    """Populate ``ncbi_id`` + ``ncbi_url`` on applicability rows in place, resolving
    the taxon from ``row[name_key]`` (``"term"`` for taxonomic rows where the term IS
    the species; ``"species"`` for sex/life-stage rows that name the organism the
    measurement was made in). Only fills rows whose ``ncbi_id`` is missing/blank, so
    a model-supplied id is preserved. Mutates and returns ``rows``.
    """
    if api_key is None:
        api_key = os.environ.get("NCBI_API_KEY", "")
    for row in rows or []:
        existing = str(row.get("ncbi_id") or "").strip()
        name = str(row.get(name_key) or "").strip()
        tid = existing or (resolve_taxon_id(name, api_key) or "")
        if tid:
            row["ncbi_id"] = tid
            row["ncbi_url"] = taxon_browser_url(tid)
    return rows

```
