"""
Prompts for the AOP layer.

Every prompt here is registered with :mod:`backend.assessment.prompt_registry` at
import, so the AOP prompts are listed beside the KER prompts in the Prompts panel
and are covered by ``prompt_hashes()`` / ``prompt_bundle_sha()``. A prompt outside
the bundle hash is a prompt whose edit a stored run cannot reveal, which is the
gap the registry exists to close.

Two rules are written into every builder below and are not negotiable per prompt:

* **The synthesis prompts read stored KER records. They never re-rate a KER and
  never retrieve.** The relationship-level judgements were made by the KER engine
  under the Handbook's §3 rubrics; repeating them at AOP level would produce a
  second verdict with no provenance.

* **Every claim names its source.** Each prompt's output contract is a list of
  claims, each carrying the KER evaluation ids and statement ids it rests on. A
  claim with nothing behind it is MARKED (``not_characterised``), never given an
  invented source — the same contract ``TopicResult.narrative_claims`` holds on
  the KER side.

The §4B essentiality rubric is NOT duplicated here: it is embedded from
:mod:`backend.assessment.essentiality`, which is where its verbatim text and its
provenance note live.
"""

from __future__ import annotations

from .essentiality import (
    ESSENTIALITY_RUBRIC_ATTRIBUTION,
    MANIPULATION_STUDY_TYPES,
    essentiality_rubric_block,
)

# ── shared fragments ──────────────────────────────────────────────────────────

AOP_SYNTHESIS_SYSTEM = (
    "You are writing one section of an Adverse Outcome Pathway page from "
    "assessments that have ALREADY been made. You are given the AOP's structure "
    "and the completed, stored assessment of each of its key event "
    "relationships. You do not retrieve anything, you do not re-read any paper, "
    "and you do not re-rate any relationship: a relationship's rating is the one "
    "its own assessment recorded, under the Handbook's §3 rubrics. "
    "Output JSON only."
)

TRACEABILITY_CONTRACT = (
    "Every claim you write must name where it came from. Return your narrative "
    "as a list of claims, each an object:\n"
    '  {"text": "<one claim>", "source_ker_ids": ["<ker id>", …], '
    '"statement_ids": ["<statement id>", …], "not_characterised": false}\n'
    "`source_ker_ids` are the relationships whose stored assessment the claim "
    "rests on. `statement_ids` are the grounded statements named in those "
    "assessments, where the claim rests on specific evidence rather than on the "
    "relationship's conclusion as a whole; leave the list empty when it does "
    "not. If something a reader would expect in this section cannot be said from "
    "the material you were given, write the claim anyway with "
    '"not_characterised": true and both id lists empty, saying what is missing. '
    "Never invent an id, and never cite a relationship that is not in the "
    "material below."
)

NO_ROLLUP_RULE = (
    "Do NOT produce an overall High/Moderate/Low for the AOP, and do not average, "
    "combine or otherwise reduce the relationship ratings to a single level. "
    "Handbook §4 states that its purpose is not to reproduce or reiterate the "
    "component assessments: the confidence calls stay separate and are integrated "
    "only through this narrative. Report the relationship ratings as the facts "
    "they are, and reason about what the pattern of them means for the pathway."
)


def _envelope(body: str, *, uncertainties: bool = True) -> str:
    shape = ('{"claims": [...]' +
             (', "uncertainties": "<what is unresolved in this section; empty if nothing is>"'
              if uncertainties else "") + "}")
    return f"{body}\n\n{TRACEABILITY_CONTRACT}\n\nReturn exactly: {shape}\n"


# ── 4 — overall description ───────────────────────────────────────────────────

def build_aop_overall_description_prompt(
    aop_title: str, topology: str, ker_digest: str,
) -> str:
    # No uncertainties: this section integrates sections that carry their own.
    return _envelope(
        f"{AOP_SYNTHESIS_SYSTEM}\n\n"
        "## Section: Overall Assessment of the AOP (Handbook §4, overall description)\n"
        "Describe the pathway as one causal account: what initiates it, how the "
        "key events follow one another, and what the assembled relationship "
        "assessments establish about that sequence as a whole. Say where the "
        "pathway is well supported and where it is held together by its weakest "
        "link. Do not restate each relationship in turn — §4's purpose is "
        "integration, not reiteration.\n\n"
        f"{NO_ROLLUP_RULE}\n\n"
        f"## AOP\n{aop_title}\n\n"
        f"## Topology, with each key event's biological level and where that "
        f"level came from\n{topology}\n\n"
        f"## The assessed relationships\n{ker_digest}\n",
        uncertainties=False,
    )


# ── 4A — domain of applicability ──────────────────────────────────────────────

def build_aop_domain_of_applicability_prompt(
    aop_title: str, topology: str, ker_domains: str, coverage: str,
) -> str:
    return _envelope(
        f"{AOP_SYNTHESIS_SYSTEM}\n\n"
        "## Section: Domain of Applicability (Handbook §4A)\n"
        "State the taxonomic, sex and life-stage domain the WHOLE pathway is "
        "supported in. A pathway is applicable only where every one of its "
        "relationships is: where the relationships disagree, the pathway's domain "
        "is the narrower one, and the disagreement itself is the finding. Name the "
        "relationship that narrows it, and say which groups are supported for part "
        "of the pathway only. Use the coverage counts as given, and say in the "
        "uncertainties which relationships lack taxonomic, sex or life-stage "
        "evidence.\n\n"
        f"## AOP\n{aop_title}\n\n## Topology\n{topology}\n\n"
        f"## Coverage, counted from the stored assessments\n{coverage}\n\n"
        f"## Each relationship's assessed applicability\n{ker_domains}\n"
    )


# ── 4B — essentiality ─────────────────────────────────────────────────────────

def build_aop_essentiality_extraction_prompt(
    ke_title: str, passages: str,
) -> str:
    """Per-key-event extraction: what was manipulated, and what followed.

    Collects EVIDENCE, never a rating: the single confidence call is made once,
    over every key event's evidence together (§4B).
    """
    kinds = "; ".join(MANIPULATION_STUDY_TYPES)
    return (
        "You are reading retrieved full-text passages for evidence on the "
        "ESSENTIALITY of one key event in an Adverse Outcome Pathway: what happens "
        "to the events downstream of it, and to the adverse outcome, when this key "
        "event is experimentally blocked, prevented, modified or exacerbated.\n\n"
        f"## Key event\n{ke_title}\n\n"
        "## What counts\n"
        f"A study that MANIPULATED this key event. Study kinds: {kinds}.\n"
        "A study that merely measured the key event alongside a downstream change "
        "does NOT count: association is not manipulation.\n\n"
        "## What to return\n"
        "For each manipulation study in the passages, one object:\n"
        '  {"study_type": "<one of the kinds above>", '
        '"what_was_manipulated": "<the intervention, in the paper\'s own terms>", '
        '"observed_impact": "<what happened to the downstream key events and/or '
        'the adverse outcome>", "discordant": <true when the manipulation did NOT '
        'affect the downstream events>, "pmcid": "<PMCID>", '
        '"paragraph_index": <int>, "verbatim_quote": "<the exact sentence(s) from '
        'that paragraph that support this row>"}\n\n'
        "The quote is verified against the indexed paragraph server-side; a row "
        "whose quote cannot be found verbatim is discarded. Do NOT assign any "
        "rating, confidence or level: this call collects evidence only.\n"
        "If the passages contain no manipulation study for this key event, return "
        'an empty list — that is a finding, not a failure.\n\n'
        f"## Passages\n{passages}\n\n"
        'Return exactly: {"rows": [...]}\n'
    )


def build_aop_essentiality_rating_prompt(evidence_table: str) -> str:
    """The ONE confidence call for the whole AOP (§4B, cross-referencing Annex 1)."""
    return (
        "You are making ONE judgement for an entire Adverse Outcome Pathway: the "
        "confidence in the supporting data on the essentiality of its key events.\n\n"
        f"{essentiality_rubric_block()}\n"
        "## How this call is scoped\n"
        "There is exactly ONE confidence level and ONE rationale for the whole AOP. "
        "Do not rate the key events individually and do not return a level per key "
        "event: Annex 1 footnote 5 states that the delineation of the degree of "
        "confidence is based on consideration of the evidence for all of the key "
        "events within the AOP, and that therefore only one rationale is required. "
        "Assign **Not Specified** only when no admissible manipulation evidence was "
        "collected for any key event.\n\n"
        "## The uncertainties narrative is its own answer\n"
        "§4B asks specifically about: studies in which blocking or modifying a key "
        "event did NOT affect the downstream events; whether such discordance is a "
        "finding about the pathway or about the adequacy of the study design and "
        "the sensitivity of the methods used to detect the downstream change; and "
        "key events for which there is no essentiality data at all. Address all "
        "three from the table. Where there is nothing to report, write 'none "
        "found' with the count (for example 'none found among 3 key events with "
        "manipulation studies'), and write nothing else about it.\n\n"
        "## The collected evidence, by key event\n"
        f"{evidence_table}\n\n"
        'Return exactly: {"confidence": "High|Moderate|Low|Not Specified", '
        '"rationale": "<one rationale for the whole AOP, naming the key events and '
        'the statement ids it rests on>", "uncertainties": "<the three questions '
        'above, answered>"}\n'
    )


# ── 4C — weight of evidence ───────────────────────────────────────────────────

def build_aop_weight_of_evidence_prompt(
    aop_title: str, topology: str, ker_digest: str, essentiality_digest: str,
    rating_counts: str,
) -> str:
    # The counts and the weakest relationship are computed from the stored
    # ratings and given as facts; the uncertainties are written by the engine.
    return _envelope(
        f"{AOP_SYNTHESIS_SYSTEM}\n\n"
        "## Section: Weight of Evidence Summary (Handbook §4C)\n"
        "Integrate what the separate confidence calls mean for the pathway: the "
        "biological plausibility and empirical support recorded for each "
        "relationship, and the one essentiality call for the AOP. Say which part "
        "of the pathway the evidence is strongest for, where it is thinnest, and "
        "what that pattern implies for using the pathway. Where a relationship is "
        "non-adjacent, say so and say what its support rests on. Name the weakest "
        "relationship given below.\n\n"
        f"{NO_ROLLUP_RULE}\n\n"
        f"## AOP\n{aop_title}\n\n## Topology\n{topology}\n\n"
        f"## Ratings counted from the stored assessments\n{rating_counts}\n\n"
        f"## Relationship assessments\n{ker_digest}\n\n"
        f"## Essentiality ({ESSENTIALITY_RUBRIC_ATTRIBUTION})\n{essentiality_digest}\n",
        uncertainties=False,
    )


# ── 4D — known modulating factors ─────────────────────────────────────────────

def build_aop_modulating_factors_prompt(aop_title: str, ker_modulators: str) -> str:
    return _envelope(
        f"{AOP_SYNTHESIS_SYSTEM}\n\n"
        "## Section: Known Modulating Factors (Handbook §4D)\n"
        "Report the factors recorded against this pathway's relationships that "
        "change the magnitude or the timing of the response, and say at which step "
        "each acts. A factor recorded against one relationship is a factor on the "
        "pathway, not on the whole of it: say where it bites. If no relationship "
        "recorded a modulating factor, say that, and say that it reflects what the "
        "assessed literature reported rather than an absence of modulation.\n\n"
        f"## AOP\n{aop_title}\n\n"
        f"## Modulating factors recorded per relationship\n{ker_modulators}\n"
    )


# ── 4E — quantitative considerations ──────────────────────────────────────────

def build_aop_quantitative_considerations_prompt(
    aop_title: str, topology: str, ker_quantitative: str, supply: str,
) -> str:
    return _envelope(
        f"{AOP_SYNTHESIS_SYSTEM}\n\n"
        "## Section: Quantitative Considerations (Handbook §4E)\n"
        "Say what can and cannot be predicted quantitatively ALONG this pathway. A "
        "quantitative prediction from the molecular initiating event to the adverse "
        "outcome requires every step in between to be quantified: one step with no "
        "response-response relationship breaks the chain, and naming that step is "
        "more useful than summarising the steps that are quantified. Report each "
        "relationship's recorded quantitative understanding, then say what the "
        "chain as a whole supports.\n\n"
        f"{NO_ROLLUP_RULE}\n\n"
        f"## AOP\n{aop_title}\n\n## Topology\n{topology}\n\n"
        f"## How many relationships supply numbers, counted\n{supply}\n\n"
        f"## Quantitative understanding recorded per relationship\n{ker_quantitative}\n"
    )


# ── 4F — potential applications ───────────────────────────────────────────────

def build_aop_potential_applications_prompt(
    aop_title: str, woe_digest: str,
) -> str:
    return _envelope(
        f"{AOP_SYNTHESIS_SYSTEM}\n\n"
        "## Section: Potential Applications (Handbook §4F)\n"
        "Say what this pathway, at its assessed level of support, could be used "
        "for, and what it could not. Tie each use to the evidence that would have "
        "to hold for it: a use that needs a quantitative prediction is not "
        "supported by a pathway whose steps are described qualitatively, and a use "
        "in a species the pathway's domain does not cover is not supported at all. "
        "This is not a recommendation for regulatory use: Handbook endorsement "
        "expresses confidence in the review process, not automatic regulatory "
        "applicability.\n\n"
        f"## AOP\n{aop_title}\n\n"
        f"## What the assessments support\n{woe_digest}\n",
        uncertainties=False,
    )


# ── development strategy (user-triggered draft) ───────────────────────────────

def build_aop_development_strategy_prompt(
    aop_title: str, topology: str, ker_digest: str,
) -> str:
    """The Context and Strategy text of the development strategy.

    Run only when the user presses the draft button and every relationship is
    assessed. The text is a draft for the user to edit; it is built from the
    stored relationship assessments alone.
    """
    return (
        f"{AOP_SYNTHESIS_SYSTEM}\n\n"
        "## Section: Development strategy of the AOP\n"
        "Draft two short parts for the author to edit.\n"
        "Context: why this pathway was assembled and what it is about, from the "
        "AOP title, the topology and the assessed relationships. Do not invent "
        "people, projects, programmes or regulatory purposes the material does "
        "not state.\n"
        "Strategy: how the pathway was developed and assessed as far as the "
        "material shows it: which relationships were assessed, where the "
        "evidence is strong and where it is thin, and what remains to be done. "
        "Say nothing about a step the material does not describe.\n\n"
        f"## AOP\n{aop_title}\n\n## Topology\n{topology}\n\n"
        f"## The assessed relationships\n{ker_digest}\n\n"
        'Return exactly: {"context": "<the Context text>", '
        '"strategy": "<the Strategy text>"}\n'
    )


# ── biological level inference ────────────────────────────────────────────────

def build_level_inference_prompt(ke_title: str, ladder: str) -> str:
    """Infer a key event's level when AOP-Wiki leaves it blank.

    The result is recorded as ``level_origin='inferred'`` and is never rendered
    as if it were an AOP-Wiki lookup.
    """
    return (
        "AOP-Wiki does not state the biological level of organisation for the key "
        "event below. Choose the one value from the AOP-Wiki controlled vocabulary "
        "that the event is measured at.\n\n"
        f"## Controlled vocabulary, in order\n{ladder}\n\n"
        f"## Key event\n{ke_title}\n\n"
        "Choose the level the event itself is OBSERVED at, not the level of its "
        "consequences: 'inhibition of an enzyme' is Molecular even when it causes "
        "organ damage. If the title does not let you choose between two "
        "adjacent levels, return the lower (more specific) one and say so in the "
        "basis.\n\n"
        'Return exactly: {"level": "<one value from the vocabulary>", '
        '"basis": "<one sentence naming the words in the title that '
        'decided it>"}\n'
    )


# ── registry ──────────────────────────────────────────────────────────────────

_PLACEHOLDER_ARGS: dict[str, str] = {
    "aop_title": "<the AOP title>",
    "topology": "<the ordered key events, with each one's biological level and "
                "whether that level was read from AOP-Wiki, inferred, or placed "
                "by a user>",
    "ker_digest": "<each assessed relationship: its id, adjacency, the three "
                  "recorded ratings and their rationales>",
    "ker_domains": "<each relationship's assessed taxonomic, sex and life-stage "
                   "applicability>",
    "coverage": "<which relationships lack taxonomic, sex or life-stage evidence>",
    "rating_counts": "<counts by rating for each consideration, the Not Specified "
                     "count and the weakest relationship>",
    "supply": "<how many relationships supply quantitative inputs>",
    "ker_modulators": "<the modulating factors recorded against each relationship>",
    "ker_quantitative": "<each relationship's recorded quantitative understanding>",
    "essentiality_digest": "<the one AOP-level essentiality call and the per-key-"
                           "event manipulation evidence behind it>",
    "woe_digest": "<the weight-of-evidence narrative written for §4C>",
    "evidence_table": "<the collected manipulation evidence, by key event>",
    "ke_title": "<the key event title>",
    "passages": "<the retrieved passages for this key event>",
    "ladder": "<the AOP-Wiki biological-organization-level enumeration, in order>",
}


def _register() -> None:
    from .prompt_registry import PromptSpec, register_prompt

    def renderer(func):
        def _render() -> str:
            import inspect
            kwargs = {
                name: _PLACEHOLDER_ARGS.get(name, f"<{name}>")
                for name, p in inspect.signature(func).parameters.items()
                if p.default is inspect.Parameter.empty
            }
            return func(**kwargs)
        return _render

    specs = (
        (PromptSpec(
            prompt_id="aop_overall_description",
            title="AOP overall description (§4)",
            phase="synthesis",
            purpose=("Integrates the stored relationship assessments into one causal "
                     "account of the pathway. Reads no paper and re-rates nothing; "
                     "every claim names the relationships it rests on."),
            builder="aop_prompts.build_aop_overall_description_prompt",
            editable=True,
         ), build_aop_overall_description_prompt),
        (PromptSpec(
            prompt_id="aop_domain_of_applicability",
            title="AOP domain of applicability (§4A)",
            phase="synthesis",
            purpose=("States the domain the WHOLE pathway is supported in, which is "
                     "the narrowest of its relationships' domains, and names the "
                     "relationship that narrows it."),
            builder="aop_prompts.build_aop_domain_of_applicability_prompt",
            editable=True,
         ), build_aop_domain_of_applicability_prompt),
        (PromptSpec(
            prompt_id="aop_essentiality_extraction",
            title="Key-event manipulation evidence (§4B)",
            phase="extraction",
            purpose=("Reads retrieved passages for studies that BLOCKED or MODIFIED "
                     "one key event, and records what happened downstream, with a "
                     "verbatim span behind each row. Assigns no rating: §4B's "
                     "confidence call is made once for the whole AOP."),
            builder="aop_prompts.build_aop_essentiality_extraction_prompt",
         ), build_aop_essentiality_extraction_prompt),
        (PromptSpec(
            prompt_id="aop_essentiality",
            title="Essentiality of the key events (§4B)",
            phase="rating",
            purpose=("The ONE confidence call for the whole AOP, under the §4B "
                     "descriptors reproduced verbatim, plus its single rationale "
                     "and the uncertainties narrative §4B requires. Carries a "
                     "locked rubric block, so it is not editable."),
            builder="aop_prompts.build_aop_essentiality_rating_prompt",
         ), build_aop_essentiality_rating_prompt),
        (PromptSpec(
            prompt_id="aop_weight_of_evidence",
            title="AOP weight-of-evidence summary (§4C)",
            phase="synthesis",
            purpose=("Integrates the separate confidence calls into a narrative. "
                     "Explicitly forbidden from producing an aggregate AOP-level "
                     "High/Moderate/Low — §4 integrates, it does not reiterate."),
            builder="aop_prompts.build_aop_weight_of_evidence_prompt",
            editable=True,
         ), build_aop_weight_of_evidence_prompt),
        (PromptSpec(
            prompt_id="aop_known_modulating_factors",
            title="AOP known modulating factors (§4D)",
            phase="synthesis",
            purpose=("Reports the modulating factors recorded against the pathway's "
                     "relationships and says at which step each acts."),
            builder="aop_prompts.build_aop_modulating_factors_prompt",
            editable=True,
         ), build_aop_modulating_factors_prompt),
        (PromptSpec(
            prompt_id="aop_quantitative_considerations",
            title="AOP quantitative considerations (§4E)",
            phase="synthesis",
            purpose=("Says what can be predicted quantitatively along the whole "
                     "chain, and names the step that breaks it when one does."),
            builder="aop_prompts.build_aop_quantitative_considerations_prompt",
            editable=True,
         ), build_aop_quantitative_considerations_prompt),
        (PromptSpec(
            prompt_id="aop_potential_applications",
            title="AOP potential applications (§4F)",
            phase="synthesis",
            purpose=("Ties each possible use of the pathway to the evidence it "
                     "would require, and states that endorsement expresses "
                     "confidence in the review process rather than regulatory "
                     "applicability."),
            builder="aop_prompts.build_aop_potential_applications_prompt",
            editable=True,
         ), build_aop_potential_applications_prompt),
        (PromptSpec(
            prompt_id="aop_development_strategy",
            title="AOP development strategy draft",
            phase="synthesis",
            purpose=("Drafts the Context and Strategy text of the development "
                     "strategy from the stored relationship assessments. Runs only "
                     "when the user asks for it and every relationship is assessed; "
                     "the text is labelled a model draft."),
            builder="aop_prompts.build_aop_development_strategy_prompt",
            editable=True,
         ), build_aop_development_strategy_prompt),
        (PromptSpec(
            prompt_id="aop_level_inference",
            title="Biological level inference",
            phase="extraction",
            purpose=("Chooses a key event's biological level from the AOP-Wiki "
                     "controlled vocabulary when the wiki leaves it blank. The "
                     "result is recorded as inferred and never displayed as a "
                     "lookup."),
            builder="aop_prompts.build_level_inference_prompt",
            editable=True,
         ), build_level_inference_prompt),
    )
    for spec, func in specs:
        register_prompt(spec, renderer(func))


_register()
