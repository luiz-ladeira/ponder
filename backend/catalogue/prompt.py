"""
NM-11: the methods-extraction prompt, written for this job and no other.

The assessment prompts ask a model to weigh evidence for a causal relationship.
This one asks a different question — what was measured, how, and in what system
— and reusing an assessment prompt for it would produce rated claims where a
catalogue needs descriptions. So it is its own prompt, with its own identifier,
registered alongside the others.

Two constraints are in the wording rather than in the parser, because a parser
can only reject what the model produced and the wording is what stops it being
produced:

  1. Every row quotes the paper verbatim and names the paragraph it came from.
     A method with no span cannot enter the catalogue (``store.add_method``
     refuses it), so a reply without one is a wasted call.
  2. Nothing is rated. The catalogue describes methods; grading a method's
     quality is an assessment, is done elsewhere, and is qualitative when it is
     done at all.
"""

from __future__ import annotations

import hashlib

from backend import llm_types as types
from backend.catalogue import field_lists

PROMPT_ID = "methods_extract"
#: 2: the paper's text is part of the prompt, every quoted field carries its own
#: quote, and the reply has a closed schema (catalogue phase 3).
#: 3: units, the upper limit and the dynamic range are quoted fields of their own.
#: 4: performance basis, saturation, interference, applicability domain, intra- and inter-assay
#: precision, guideline number, demonstrated taxon; ``controls`` means the controls the method
#: requires; the precision rule replaces the ban on reporting a CV.
#: 5: window_of_sensitivity, the life stage or period in which the method works.
PROMPT_VERSION = 5

#: The method kinds the catalogue allocates identifiers for.
METHOD_KINDS = ("assay", "imaging", "sequencing", "other")

#: Fields that each carry their own quote in a reply (see ``methods.QUOTED_FIELDS``).
QUOTED_FIELDS = field_lists.QUOTED_FIELDS

CONFIDENCES = ("high", "medium", "low")
RELATIONS = ("measures", "perturbs", "reports")

#: Most characters of paper text one call reads.
MAX_PAPER_CHARS = 60_000

INSTRUCTION = """\
You are reading the methods of one open-access research paper for Ponder's
methods catalogue.

Your task is to list the measurement methods the paper describes, and to say
which key events each one measures.

For every method, return an object with these fields:

  title          a short name for the method, as the paper uses it
  method_kind    one of: assay, imaging, sequencing, other
  study_type     one of: in vitro, in vivo, ex vivo, in silico, in chemico, human observational, clinical, ecological, other/unclear, or "" when the paper does not say
  endpoint       what the method reads out, in the paper's own terms
  test_system    the species, tissue, cell line or preparation it was run in
  detection_technology  how the readout is detected, or ""
  description    one or two sentences, descriptive, no judgement of quality
  quote          a VERBATIM span from the paper that states the method
  paragraph_id   the identifier of the paragraph the quote came from, as written in the text, for example "§12"
  confidence     how clearly the paper states the method: high, medium or low
  fields         a list of objects, one per detail the paper STATES, each:
                   field      measurement_principle | analyte | sample_matrix |
                              limit_of_detection | limit_of_quantification |
                              controls | test_guideline | uloq | dynamic_range |
                              lod_unit | loq_unit | uloq_unit | dynamic_range_unit |
                              readout_unit | lod_basis | loq_basis | uloq_basis |
                              saturation_note | interference_note | applicability_domain |
                              precision_intra_assay | precision_inter_assay |
                              tg_number | demonstrated_taxon | window_of_sensitivity
                   value      the detail in a few words, copied from the paper
                   quote      a VERBATIM span that states it
                   paragraph_id  where that span came from
  key_events     a list of objects, each:
                   ke_id      the key event identifier you were given
                   relation   measures | perturbs | reports
                   quote      a VERBATIM span linking the method to that key event
                   paragraph_id  where that span came from

Rules:

- Every quote must appear in the paper exactly as you write it. A quote that
  cannot be found in the text is rejected server-side, and the row with it.
- A method you cannot quote is a method you do not return.
- A detail the paper does not state is left out of fields. Never estimate a
  limit, never convert a unit, never fill a detail from your own knowledge.
- A number and its unit are separate details. Put the number in limit_of_detection,
  limit_of_quantification, uloq (upper limit of quantification) or dynamic_range, and
  its unit in lod_unit, loq_unit, uloq_unit or dynamic_range_unit. readout_unit is the
  unit the method's readout is reported in. Copy each unit exactly as the paper writes
  it, for example "ng/mL" or "µM". Never convert a unit or a value, and never supply a
  unit the paper does not state; the server matches the written unit to a standard list.
- controls is what the METHOD requires (for example a positive and a negative control, a
  blank), as the method description or guideline states it. It is never the controls one
  experiment happened to use.
- A coefficient of variation goes in precision_intra_assay or precision_inter_assay, and
  only when the paper itself calls it intra-assay (within-run) or inter-assay (between-run)
  precision. Put in value the CV as written, with the n only when the paper says what that
  n counts. If the paper does not say which kind it is, leave it out. Never estimate a CV,
  never compute one from raw numbers, never convert a unit or a value.
- "Maximum LOD", or any similar phrase, is NOT the uloq. Fill uloq only when the paper
  defines the figure as the upper limit of quantification or the top of the linear range.
- lod_basis, loq_basis and uloq_basis say how that figure was obtained. The value must be
  exactly one of: determined_here (the paper measured it), cited_from_source (the paper
  quotes it from a reference), manufacturer_stated (it comes from a kit insert or a vendor).
  Fill one only when the quoted sentence shows it; otherwise leave it out.
- saturation_note is a statement about signal saturation or a hook effect of the method.
  interference_note is a statement about substances or conditions that interfere with the
  readout. applicability_domain is what the method says it applies to. demonstrated_taxon is
  the taxon the method was shown to work in. tg_number is the test guideline number as
  written, for example "442D". window_of_sensitivity is the life stage or period in which the
  method works, as the paper states it. Quote each; never infer it.
- Do not rate, score or rank a method. Do not say a method is good, robust,
  sensitive, gold-standard or validated. Describe what it measures.
- Do not infer a key event the paper does not support. If a method measures
  none of the key events you were given, return an empty key_events list and
  keep the method.
- Use only the paper. Do not add methods from your own knowledge.
- The key events are named by identifier and title only. Take nothing else
  about them from anywhere but the paper.

Return JSON only: {"methods": [ ... ]}.
"""


def response_schema() -> types.Schema:
    """The closed reply shape. Every property is required; empty text is allowed."""
    S, T = types.Schema, types.Type
    quoted = S(type=T.OBJECT, properties={
        "field": S(type=T.STRING, enum=list(QUOTED_FIELDS)),
        "value": S(type=T.STRING), "quote": S(type=T.STRING),
        "paragraph_id": S(type=T.STRING)},
        required=["field", "value", "quote", "paragraph_id"])
    link = S(type=T.OBJECT, properties={
        "ke_id": S(type=T.STRING), "relation": S(type=T.STRING, enum=list(RELATIONS)),
        "quote": S(type=T.STRING), "paragraph_id": S(type=T.STRING)},
        required=["ke_id", "relation", "quote", "paragraph_id"])
    names = ("title", "study_type", "endpoint", "test_system", "detection_technology",
             "description", "quote", "paragraph_id")
    props = {n: S(type=T.STRING) for n in names}
    props["method_kind"] = S(type=T.STRING, enum=list(METHOD_KINDS))
    props["confidence"] = S(type=T.STRING, enum=list(CONFIDENCES))
    props["fields"] = S(type=T.ARRAY, items=quoted)
    props["key_events"] = S(type=T.ARRAY, items=link)
    method = S(type=T.OBJECT, properties=props, required=list(props))
    return S(type=T.OBJECT, properties={"methods": S(type=T.ARRAY, items=method)},
             required=["methods"])


def render(key_events: list[dict] | None = None,
           paper_title: str = "", pmcid: str = "", paper_text: str = "") -> str:
    """The full prompt for one paper, with the key events in scope named."""
    parts = [INSTRUCTION]
    if paper_title or pmcid:
        parts.append(f"\nPaper: {paper_title or '(untitled)'}"
                     f"{f' (PMC{pmcid.lstrip('PMC')})' if pmcid else ''}")
    if key_events:
        lines = "\n".join(
            f"  {ke.get('id', '')}: {ke.get('title', '')}" for ke in key_events)
        parts.append(f"\nKey events in scope:\n{lines}")
    else:
        parts.append("\nKey events in scope: none were supplied; return methods "
                     "with an empty key_events list.")
    if paper_text:
        parts.append(f"\nTEXT\n{paper_text}")
    return "\n".join(parts)


def prompt_sha256(text: str | None = None) -> str:
    """The digest of the exact wording used, recorded on every row it produced."""
    return hashlib.sha256((text if text is not None else INSTRUCTION).encode(
        "utf-8")).hexdigest()


def register() -> None:
    """Register this prompt with the prompt registry, if the registry is loadable.

    Guarded: the catalogue is usable without the registry, and a catalogue that
    failed to import because a registry changed shape would take the store with
    it.
    """
    try:
        from backend.assessment.prompt_registry import PromptSpec, register_prompt
    except Exception:   # noqa: BLE001 — the registry is optional to this module
        return
    spec = PromptSpec(
        prompt_id=PROMPT_ID,
        title="Methods extraction",
        phase="catalogue",
        purpose=(
            "Reads one open-access full text and lists the measurement methods it "
            "describes, each with a verbatim span and the paragraph it came from, "
            "and matches each method to the key events in scope. Descriptive only: "
            "the catalogue records what a method measures and never rates it."
        ),
        builder="catalogue.prompt.render",
        version=PROMPT_VERSION,
        editable=True,
        notes="NM-11. A row without a quote and a paragraph is refused by the store.",
    )
    try:
        register_prompt(spec, lambda: INSTRUCTION)
    except Exception as exc:   # noqa: BLE001 — a duplicate registration is not fatal
        import logging
        logging.getLogger(__name__).debug("methods prompt not registered: %s", exc)
