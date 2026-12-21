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


def surname(name: str) -> str:
    """Surname from a Europe PMC author string.

    "Bourner LA" → "Bourner"; "van der Berg AB" → "van der Berg"; "John Smith"
    → "Smith". Dropping the trailing initials keeps a multi-part surname whole,
    where taking the first token alone would cite "van der Berg AB" as "van".
    """
    parts = (name or "").split()
    if not parts:
        return name or ""
    tail = parts[-1].replace(".", "")
    if len(parts) > 1 and len(tail) <= 3 and tail.isupper():
        return " ".join(parts[:-1])
    return parts[-1]


def no_record_label(pmcid: str) -> str:
    """The one wording for a paper whose bibliographic record is not held."""
    return f"{pmcid} (record not retrieved)"


def short_citation(meta: dict | None, pmcid: str = "", *, parenthetical: bool = False) -> str:
    """``Bourner et al., 2022``, or ``PMC123 (record not retrieved)`` without metadata.

    The fallback is deliberate and must stay visible: a paper whose
    bibliographic record was never retrieved is cited by the only identity the
    run actually has, never by a guess.
    """
    m = meta or {}
    authors = m.get("authors") or []
    year = m.get("year") or "n.d."
    if not authors:
        return no_record_label(pmcid or m.get("pmcid", ""))
    first = surname(authors[0])
    label = f"{first} et al., {year}" if len(authors) > 1 else f"{first}, {year}"
    if parenthetical:
        return f"{first} et al. ({year})" if len(authors) > 1 else f"{first} ({year})"
    return label


def citation_index(record) -> dict[str, dict]:
    """``pmcid \u2192 metadata dict`` for every article the run holds a record for.

    Each entry gains a ``_suffix`` where two or more DIFFERENT papers would
    otherwise render as the same citation, so the reader can tell them apart.
    """
    index = {m["pmcid"]: dict(m)
             for m in (getattr(record, "articles_metadata", None) or [])
             if m.get("pmcid")}
    return _apply_disambiguation(index)


def _apply_disambiguation(index: dict[str, dict]) -> dict[str, dict]:
    """Give colliding author-year citations stable a/b/c suffixes.

    Two different papers by the same first author in the same year render
    identically \u2014 "Zhang et al. 2026" twice \u2014 and a reader cannot tell which
    one a sentence rests on, nor that they are two sources rather than one
    cited twice. They become 2026a and 2026b.

    Ordered by PMCID, not by appearance: the suffix has to be the same in the
    narrative, the evidence panel, the reference list and the export, and the
    order a paper happens to be mentioned in differs between them. A paper
    whose citation is unique gets no suffix, so nothing changes for the
    overwhelming majority.
    """
    groups: dict[tuple[str, str], list[str]] = {}
    for pmcid, m in index.items():
        authors = m.get("authors") or []
        year = str(m.get("year") or "").strip()
        if not authors or not year:
            continue
        key = (surname(authors[0]).strip().lower(), year)
        if key[0]:
            groups.setdefault(key, []).append(pmcid)
    for (_a, _y), pmcids in groups.items():
        if len(pmcids) < 2:
            continue
        for i, pmcid in enumerate(sorted(pmcids)):
            # a, b, ... z, then aa, ab — a run with 27 same-author-year papers
            # is implausible, but silently reusing "a" would not be.
            n, label = i, ""
            while True:
                label = chr(ord("a") + n % 26) + label
                n = n // 26 - 1
                if n < 0:
                    break
            index[pmcid]["_suffix"] = label
    return index


def cite(record, pmcid: str, *, parenthetical: bool = False) -> str:
    """The citation for one PMCID in the context of one evaluation."""
    return short_citation(citation_index(record).get(pmcid), pmcid, parenthetical=parenthetical)


# ── where a citation points, and what it may never say ───────────────────────

PUBMED_URL = "https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
EPMC_URL = "https://europepmc.org/article/PMC/{digits}"


def source_url(meta: dict | None, pmcid: str = "") -> str:
    """The canonical link for one source: PubMed where a PMID is held.

    PubMed is preferred because it is the record a reader expects behind an
    author-year citation. Europe PMC is the fallback for an Open-Access paper whose
    PMID was not returned, and it is a real article page rather than a guess \u2014
    never a constructed PubMed URL from a PMCID, which would resolve to the wrong
    record or to nothing.
    """
    m = meta or {}
    pmid = str(m.get("pmid") or "").strip()
    if pmid.isdigit():
        return PUBMED_URL.format(pmid=pmid)
    digits = str(pmcid or m.get("pmcid") or "").replace("PMC", "").strip()
    return EPMC_URL.format(digits=digits) if digits.isdigit() else ""


def citation_is_identifier(label: str) -> bool:
    """True when a label is a bare accession rather than an author-year citation.

    Used to assert, in tests and in the renderers, that no published citation
    reads 'PMC8944900, 2026'. An accession identifies a record; it does not tell a
    reader whose work is being cited, which is what a citation is for.
    """
    return bool(re.match(r"^\s*PMC\d+", str(label or ""), flags=re.I))


def display_citation(meta: dict | None, pmcid: str = "") -> str:
    """The citation as it must appear to a reader: ``Surname et al. 2026``.

    No comma before the year and no accession: this is the form Luiz specified for
    narrative prose. Where the bibliographic record genuinely was not retrieved the
    caller gets an empty string rather than a fabricated name \u2014 inventing an
    author to satisfy a format would be worse than showing none, and the metadata
    backfill (assessor._fill_missing_article_metadata) exists to stop that case
    arising.
    """
    m = meta or {}
    authors = m.get("authors") or []
    year = str(m.get("year") or "").strip()
    if not authors or not year:
        return ""
    first = surname(authors[0]).strip()
    if not first:
        return ""
    # The suffix sits on the YEAR, as a reference list does it: "Zhang et al.
    # 2026a", never "Zhang et al. a 2026".
    year = f"{year}{m.get('_suffix', '')}"
    return f"{first} et al. {year}" if len(authors) > 1 else f"{first} {year}"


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
    if m.get("apa7"):
        return str(m["apa7"]).strip(), True
    authors = [a for a in (m.get("authors") or []) if str(a).strip()]
    year = str(m.get("year") or "").strip()
    title = str(m.get("title") or "").strip()
    journal = str(m.get("journal") or "").strip()
    if authors and year:
        shown = "; ".join(authors[:3]) + (" et al." if len(authors) > 3 else "")
        parts = [f"{shown} ({year})."]
        if title:
            parts.append(f"{title}.")
        if journal:
            parts.append(journal + ".")
        return " ".join(parts), True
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
