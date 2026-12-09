"""Shared helpers for reading indexed papers IN FULL, one paper at a time.

Two stages now read whole papers rather than retrieved snippets — the evidence
gather (``assessor._full_paper_extraction``) and per-species study-record extraction
(``study_extractor``) — so the grouping and rendering live here rather than being
duplicated with drifting ordering rules.

A "paper" is exactly what ``JatsChunker.chunk()` put in the index: abstract
paragraphs, every ``<body>`` section paragraph, each table caption and row, and each
figure caption. Rendering puts the abstract first and then follows ``paragraph_index``
(the chunker appends abstract units last so that adding them never renumbers existing
body paragraphs, which stored spans and reused statement-bank entries point at).
"""

from __future__ import annotations

from typing import Any, Iterable

#: Per-paper character ceiling (~100K tokens). Generous: a long paper is ~80K chars.
MAX_PAPER_CHARS = 400_000

#: section_xpath prefix the chunker gives abstract units.
ABSTRACT_XPATH = "front/article-meta/abstract"


def is_abstract(paragraph: Any) -> bool:
    return str(getattr(paragraph, "section_xpath", "")).startswith(ABSTRACT_XPATH)


def _order_key(paragraph: Any) -> tuple[int, int]:
    return (0 if is_abstract(paragraph) else 1, int(getattr(paragraph, "paragraph_index", 0)))


def papers_in_index(
    paragraphs: Iterable[Any], ranked_pmcids: Iterable[str] | None = None,
) -> list[tuple[str, list[Any]]]:
    """Group indexed paragraphs per paper, in retrieval-rank order.

    Papers ranked by Europe PMC come first (``record.pmcids_retrieved``); any pmcid in
    the index but missing from that list is appended, so nothing indexed is skipped.
    Within a paper, units are ordered abstract-first then by paragraph_index.
    """
    by_pmcid: dict[str, list[Any]] = {}
    for para in paragraphs:
        by_pmcid.setdefault(para.pmcid, []).append(para)
    for units in by_pmcid.values():
        units.sort(key=_order_key)
    ordered = [pm for pm in (ranked_pmcids or []) if pm in by_pmcid]
    seen = set(ordered)
    ordered += [pm for pm in by_pmcid if pm not in seen]
    return [(pm, by_pmcid[pm]) for pm in ordered]



def _sentence_marked(p: Any) -> str:
    """The paragraph with each sentence prefixed ``(sN)``.

    The markers are generated from the SAME ``sentence_offsets`` the server
    resolves a span against, so the index the model reads and the span the server
    stores cannot disagree. Falls back to the plain text when a paragraph carries
    no offsets (a unit built before sentence splitting, or a non-prose unit).
    """
    offsets = getattr(p, "sentence_offsets", None)
    if not offsets or len(offsets) <= 1:
        return p.text
    parts = []
    for i, (start, end) in enumerate(offsets):
        sent = p.text[start:end].strip()
        if sent:
            parts.append(f"(s{i}) {sent}")
    return " ".join(parts) if parts else p.text


def render_paper_block(
    paragraphs: list[Any], max_chars: int | None = None,
    mark_sentences: bool = True,
) -> tuple[str, bool]:
    """Render one paper as an addressed, full-text block.

    Every unit is prefixed ``[§<paragraph_index> | <section_xpath> | <section title>]``
    so the model can cite the exact unit a claim came from — the address is what the
    server resolves a span against, so it must survive into the prompt.

    Within a prose paragraph each sentence is additionally prefixed ``(s<N>)``.
    That is the span vocabulary the extraction contract speaks in: the model names a
    sentence range and the server reconstructs the quote from its own stored
    offsets, instead of the model transcribing a quote the server must then find
    again. Transcription was the single largest source of run-to-run span
    disagreement — only 30% of recurring statements carried a byte-identical quote
    — and it is removed rather than tolerated, because a sentence index cannot be
    mis-transcribed by a character.

    Tables and figures are NOT sentence-marked: their evidence is a cell or a
    caption clause, finer than a sentence, so they keep the character vocabulary.

    ``mark_sentences=False`` renders the plain body. Callers whose contract still
    asks the model to COPY a quote must use it: a model reading marked text can
    transcribe the ``(sN)`` marker into its quote, and the quote would then fail
    verification against the unmarked source. Marking and the quote vocabulary are
    mutually exclusive by construction, not by convention.
    """
    limit = MAX_PAPER_CHARS if max_chars is None else max_chars
    chunks: list[str] = []
    used = 0
    truncated = False
    # Sort here too, not only in papers_in_index: the chunker appends abstract units
    # last (to keep body indices stable), so a caller passing index-ordered paragraphs
    # would otherwise put the abstract at the end of the paper.
    for p in sorted(paragraphs, key=_order_key):
        title = getattr(p, "section_title", "") or ("Abstract" if is_abstract(p) else "")
        kind = getattr(p, "unit_kind", "paragraph")
        kind_tag = f" | {kind}" if kind and kind != "paragraph" else ""
        body = (_sentence_marked(p) if (mark_sentences and kind == "paragraph")
                else p.text)
        block = f"[§{p.paragraph_index} | {p.section_xpath} | {title}{kind_tag}]\n{body}\n"
        if used + len(block) > limit:
            truncated = True
            break
        chunks.append(block)
        used += len(block)
    return "\n".join(chunks), truncated
