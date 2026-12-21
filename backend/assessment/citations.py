"""
One way to name a paper, used everywhere a citation is written or read.

Two copies of this logic existed — one in ``_evidence_pool``, one in
``_format_passages`` — and they disagreed: the first took the LAST token of a
Europe PMC author string, which is the INITIALS ("Bourner LA" → "LA"), so prose
topics cited "LA et al., 2022". The second had been fixed; the first had not.
A single helper removes the class of bug rather than the instance.

The surname rule is the Europe PMC convention: ``authorList`` entries render as
"Surname Initials", but a record occasionally carries a full name
("John Smith"), so a short all-caps trailing token is treated as initials and
anything else as the surname.
"""

from __future__ import annotations

import re

from . import apa
from .apa import EPMC_URL, PUBMED_URL, source_url  # noqa: F401  (re-exported)


def surname(name: str) -> str:
    """Family name from one author string, by the engine's rule.

    "Bourner LA" -> "Bourner"; "van der Berg AB" -> "van der Berg"; "John Smith"
    -> "Smith"; an organisation name is returned whole.
    """
    authors = apa.parse_authors({"authors": [name or ""]})
    return authors[0].family if authors else (name or "")


def no_record_label(pmcid: str) -> str:
    """The one wording for a paper whose bibliographic record is not held."""
    return f"{pmcid} (record not retrieved)"


def short_citation(meta: dict | None, pmcid: str = "", *, parenthetical: bool = False) -> str:
    """``Bourner et al., 2022``, or ``PMC123 (record not retrieved)`` without authors.

    ``parenthetical=True`` gives the narrative form ``Bourner et al. (2022)``.
    The fallback is deliberate and must stay visible: a paper whose
    bibliographic record was never retrieved is cited by the only identity the
    run actually has, never by a guess.
    """
    m = meta or {}
    if not apa.parse_authors(m):
        return no_record_label(pmcid or m.get("pmcid", ""))
    return apa.format_in_text(m, narrative=parenthetical, suffix=m.get("_suffix", ""))


def citation_index(record, children=None) -> dict[str, dict]:
    """``pmcid -> metadata dict`` for every article the run holds a record for.

    A used paper whose in-text citation would collide with another USED paper's
    gains a ``_suffix`` (a/b/c), the same letters the reference list prints: APA
    letters only separate works that are in the list. For an AOP pass the child
    records; the letters are then computed over the union of their used papers.
    Before anything is used (a run in progress) every paper is considered.
    """
    from .reference_lists import unique_metas
    from .reference_use import partition_references, _kind_of

    index = {m["pmcid"]: dict(m)
             for m in unique_metas(getattr(record, "articles_metadata", None),
                                   *[c.articles_metadata for c in children or []])}
    used = {u.pmcid for u in partition_references(_kind_of(record), record, children).used}
    scope = [m for p, m in index.items() if p in used] or list(index.values())
    return _apply_disambiguation(index, scope)


def _apply_disambiguation(index: dict[str, dict], scope=None) -> dict[str, dict]:
    """Add the engine's a/b/c year letter to each colliding entry as ``_suffix``.

    Letters are computed over ``scope`` (default: the whole index).
    """
    for pmcid, letter in apa.year_suffixes(index.values() if scope is None else scope).items():
        if pmcid in index:
            index[pmcid]["_suffix"] = letter
    return index


def cite(record, pmcid: str, *, parenthetical: bool = False) -> str:
    """The citation for one PMCID in the context of one evaluation."""
    return short_citation(citation_index(record).get(pmcid), pmcid, parenthetical=parenthetical)


def relabelled(refs, record, index: dict | None = None) -> list:
    """Table reference cells with the label rewritten as the APA in-text form.

    The label of a row's reference was typed by the model ("Xu et al. 2026"). It is
    replaced, on read, by the engine's own citation of the same paper
    (``Xu, 2026``; ``Xu & Wang, 2026``; ``Xu et al., 2026``), so every in-text form
    agrees. A reference the engine cannot cite keeps the label it has.
    """
    index = citation_index(record) if index is None else index
    out = []
    for r in refs or []:
        meta = index.get(r.get("pmcid")) if isinstance(r, dict) else None
        label = display_citation(meta, r["pmcid"]) if meta else ""
        out.append({**r, "label": label} if label else r)
    return out


# ── where a citation points, and what it may never say ───────────────────────

def citation_is_identifier(label: str) -> bool:
    """True when a label is a bare accession rather than an author-year citation.

    Used to assert, in tests and in the renderers, that no published citation
    reads 'PMC8944900, 2026'. An accession identifies a record; it does not tell a
    reader whose work is being cited, which is what a citation is for.
    """
    return bool(re.match(r"^\s*PMC\d+", str(label or ""), flags=re.I))


def display_citation(meta: dict | None, pmcid: str = "") -> str:
    """The citation as it must appear to a reader: ``Surname et al., 2026``.

    APA 7 in-text form with the year letter on the year. Where the bibliographic
    record genuinely was not retrieved the caller gets an empty string rather
    than a fabricated name: inventing an author to satisfy a format would be
    worse than showing none, and the metadata backfill
    (assessor._fill_missing_article_metadata) exists to stop that case arising.
    """
    m = meta or {}
    if not apa.parse_authors(m) or not str(m.get("year") or "").strip():
        return ""
    return apa.format_in_text(m, suffix=m.get("_suffix", ""))


def reference_entry(meta: dict | None, pmcid: str) -> tuple[str, bool]:
    """One reference-list line, and whether it is a real bibliographic entry.

    A reference list must never print a bare accession. "PMC12896029" names a
    database record; it does not tell a reader who wrote the paper, when, or
    where it appeared, and a list that mixes nineteen author-year citations
    with nine accessions reads as a formatting failure in the middle of the
    evidence. Nineteen such entries appear in the stored assessments.

    Where the bibliographic record genuinely was not retrieved, the entry says
    so in words and still links to the paper, so the gap is legible as a gap
    rather than disguised as a citation. Nothing is invented: an author or a
    year that was never fetched is never guessed.

    Returns ``(text, complete)``. ``complete`` is False for the fallback, which
    lets a caller count how many references are incomplete instead of having to
    detect it by pattern-matching the text.
    """
    m = meta or {}
    title = str(m.get("title") or "").strip()
    journal = str(m.get("journal") or "").strip()
    if apa.parse_authors(m) and str(m.get("year") or "").strip():
        return apa.format_reference(m).text, True
    if m.get("apa7"):          # a cached string is only a fallback for a row the engine cannot read
        return str(m["apa7"]).strip(), True
    # Nothing citable was retrieved. Say that, rather than printing the id.
    known = title or journal
    detail = f" \u2014 {known}" if known else ""
    return (f"Bibliographic record not retrieved for {pmcid}{detail}. "
            f"The full text was read and quoted; the author and year were not "
            f"returned by the source."), False


_NOT_SUPPLIED = re.compile(
    r"\((?:authors?|year)(?: and (?:year|authors?))? "
    r"(?:not (?:supplied|provided|given|stated|available|known)|unavailable|unknown)\)",
    re.I)
_UNATTRIBUTED = re.compile(
    r"\bUnattributed\s+(?:review|study|paper|article|record)(?:\s*\([^)]*\))?", re.I)


def scrub_missing_record_phrases(text: str, pmcid: str) -> str:
    """Rewrite "(author and year not supplied)" and "Unattributed review" in model output.

    The model is told the label to use; this catches the occasions it writes its
    own excuse instead. Both forms become the one fixed wording.
    """
    text = _UNATTRIBUTED.sub(no_record_label(pmcid), text)
    return _NOT_SUPPLIED.sub("(record not retrieved)", text)


def scrub_payload(node, pmcid: str):
    """``scrub_missing_record_phrases`` over every string in a parsed JSON payload."""
    if isinstance(node, str):
        return scrub_missing_record_phrases(node, pmcid)
    if isinstance(node, list):
        return [scrub_payload(v, pmcid) for v in node]
    if isinstance(node, dict):
        return {k: scrub_payload(v, pmcid) for k, v in node.items()}
    return node


def is_wellformed_reference(text: str) -> bool:
    """False when a reference line is a bare accession masquerading as one."""
    s = (text or "").strip()
    return bool(s) and not re.fullmatch(r"(?:PMC\d+|PMID[:\s]*\d+)\.?", s, re.I)
