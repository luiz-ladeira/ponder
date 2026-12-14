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

PROMPT_ID = "methods_extract"
PROMPT_VERSION = 1

#: The method kinds the catalogue allocates identifiers for.
METHOD_KINDS = ("assay", "imaging", "sequencing", "other")

INSTRUCTION = """\
You are reading the methods of one open-access research paper for Ponder's
methods catalogue.

Your task is to list the measurement methods the paper describes, and to say
which key events each one measures.

For every method, return an object with these fields:

  title          a short name for the method, as the paper uses it
  method_kind    one of: assay, imaging, sequencing, other
  endpoint       what the method reads out, in the paper's own terms
  test_system    the species, tissue, cell line or preparation it was run in
  description    one or two sentences, descriptive, no judgement of quality
  quote          a VERBATIM span from the paper that states the method
  paragraph_id   the identifier of the paragraph the quote came from
  key_events     a list of objects, each:
                   ke_id      the key event identifier you were given
                   relation   measures | perturbs | reports
                   quote      a VERBATIM span linking the method to that key event
                   paragraph_id  where that span came from

Rules:

- Every quote must appear in the paper exactly as you write it. A quote that
  cannot be found in the text is rejected server-side, and the row with it.
- A method you cannot quote is a method you do not return.
- Do not rate, score or rank a method. Do not say a method is good, robust,
  sensitive, gold-standard or validated. Describe what it measures.
- Do not infer a key event the paper does not support. If a method measures
  none of the key events you were given, return an empty key_events list and
  keep the method.
- Use only the paper. Do not add methods from your own knowledge.

Return JSON only: {"methods": [ ... ]}.
"""


def render(key_events: list[dict] | None = None,
           paper_title: str = "", pmcid: str = "") -> str:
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
