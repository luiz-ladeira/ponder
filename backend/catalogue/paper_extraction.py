"""
Catalogue phase 3: propose methods from the papers an assessment cited.

The text is whatever Europe PMC served and the assessment already read (the
caller's session cache); no PDF is read and nothing is fetched here. A paper
whose licence is not on the full-text allow list (for example CC BY-ND) is
skipped, as the retrieval gate already does. AOP-Wiki text is never in the
prompt: the key events are named by id and title only.

Every method enters as a draft (``ponder_llm_proposed``, ``share_state='draft'``)
with its verbatim quote and the quote behind each detail. A person accepts,
edits or rejects it in the project (``routes: /catalogue/projects/{id}/...``).
The model call is injected, so a test needs no network.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from typing import Callable

from backend import llm_types as types
from backend.catalogue import prompt as methods_prompt
from backend.catalogue.extractor import MethodsExtractor, persist, register_paper
from backend.retrieval.licence import ALLOWED_FOR_FULLTEXT, Licence

log = logging.getLogger(__name__)


def model_caller(client, model: str, *, stage: str = "methods extraction",
                 progress_cb: Callable[[str], None] | None = None) -> Callable[[str], str]:
    """``call(prompt) -> reply text`` through the one gated, retried LLM path."""
    from backend.llm_concurrency import gated_generate

    def call(prompt: str) -> str:
        response = gated_generate(
            client, model=model, contents=prompt,
            config=types.GenerateContentConfig(
                max_output_tokens=16384,
                response_mime_type="application/json",
                response_schema=methods_prompt.response_schema()),
            progress_cb=progress_cb, stage=stage)
        return response.text

    return call


def ordered_paragraphs(paragraphs: list) -> dict[str, str]:
    """``{"§n": text}`` with the Methods section first, which is where methods are.

    Figure captions are kept with the tables: units and ranges are often only there."""
    keep = [p for p in paragraphs
            if getattr(p, "unit_kind", "paragraph") in ("paragraph", "table", "figure")]
    keep.sort(key=lambda p: (0 if getattr(p, "section_type", "") == "Methods" else 1,
                             p.paragraph_index))
    return {f"§{p.paragraph_index}": p.text for p in keep}


def extract_paper(conn, *, paper: dict, key_events: list[dict], call_model: Callable[[str], str],
                  model_name: str = "", run_id: str | None = None) -> dict:
    """One paper in, draft rows written. ``paper`` holds ``pmcid``, ``paragraphs`` and,
    when known, ``pmid``, ``doi``, ``title``, ``licence`` and ``xml`` (for the digest)."""
    pmcid = paper["pmcid"]
    try:
        licence = Licence(paper.get("licence") or Licence.UNKNOWN)
    except ValueError:
        licence = Licence.UNKNOWN
    if licence not in ALLOWED_FOR_FULLTEXT:
        return {"pmcid": pmcid, "skipped": f"licence {licence.value} is not on the full-text allow list"}
    paragraphs = ordered_paragraphs(paper["paragraphs"])
    if not paragraphs:
        return {"pmcid": pmcid, "skipped": "the text has no paragraphs"}
    xml = paper.get("xml") or ""
    result = MethodsExtractor(call_model, model_name=model_name).extract(
        paragraphs=paragraphs, key_events=key_events, pmcid=pmcid,
        pmid=paper.get("pmid") or "", doi=paper.get("doi") or "",
        paper_title=paper.get("title") or "",
        jats_sha256=hashlib.sha256(xml.encode("utf-8")).hexdigest() if xml else "",
        run_id=run_id)
    source = register_paper(conn, pmcid=pmcid, pmid=paper.get("pmid") or "",
                            doi=paper.get("doi") or "", title=paper.get("title") or "",
                            licence=licence.value)
    stored = persist(conn, result, source=source)
    return dict(result.as_dict(), stored=stored, licence=licence.value)


def extract_papers(conn, *, papers: list[dict], key_events: list[dict],
                   call_model: Callable[[str], str], model_name: str = "") -> dict:
    """Run :func:`extract_paper` over each paper. A paper that fails is reported, not fatal."""
    run_id = str(uuid.uuid4())
    out: list[dict] = []
    for paper in papers:
        try:
            out.append(extract_paper(conn, paper=paper, key_events=key_events,
                                     call_model=call_model, model_name=model_name,
                                     run_id=run_id))
        except Exception as exc:   # noqa: BLE001 - one paper must not stop the others
            log.warning("methods extraction failed for %s: %s", paper.get("pmcid"), exc)
            out.append({"pmcid": paper.get("pmcid"), "error": f"{exc.__class__.__name__}: {exc}"})
    return {"run_id": run_id, "papers": out,
            "proposed": sum(len(p.get("stored", [])) for p in out)}
