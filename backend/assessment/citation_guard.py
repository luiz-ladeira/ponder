"""Only a paper with a grounding statement may be cited in an assessment.

The assessment's one source of information is the set of full texts this run
retrieved and grounded. Three things violate that, and they are different
failures:

* **A nested citation.** The verbatim spans handed to a rating are passages from
  papers, and papers cite papers. A span reading "…as shown previously (Reinsberg
  et al., 2009)…" carries an attribution that belongs to ITS authors. Copying it
  into the assessment's prose asserts a source Ponder never read and cannot
  check. Measured across 21 archived runs, citations of this shape are the
  largest identifiable group of unmatched ones.
* **A methodology citation.** ``Becker et al. 2015``, ``Phillips & Goodman
  2004`` — named in Ponder's own guidance text, not in the corpus. Not
  fabrications, but not evidence either, and prose that cites them alongside
  retrieved papers invites a reader to treat them the same way.
* **An unsupported citation.** A paper named from the model's own memory. The
  rarest and the most serious.

The guard does not tell them apart by intent, which it cannot observe. It tells
them apart by membership in a closed set: the papers that have a grounding
statement in THIS topic's evidence. Anything else is reported, with the reason
the guard can actually justify.

Nothing here rewrites prose. A narrative that cites outside the set is sent back
once with the offending tokens named; if it comes back the same, the narrative is
kept and the violation is recorded. Silently editing an assessment's text would
replace a visible problem with an invisible one.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

#: The methodology literature Ponder's own prompts name. Citing these is a
#: category error rather than a fabrication, and the message should say so.
METHODOLOGY_SOURCES = {
    "becker": "Becker et al. 2015 (the WoE methodology paper named in Ponder's guidance)",
    "phillips": "Phillips & Goodman 2004 (the uncertainty-reporting paper named in Ponder's guidance)",
    "oecd": "the OECD Handbook itself",
    "collier": "Collier 2003 (named in Ponder's guidance)",
}


@dataclass(frozen=True)
class Violation:
    """One citation in a narrative that names no grounded paper."""
    token: str          #: as written in the prose
    surname: str
    year: str
    kind: str           #: 'methodology' | 'ungrounded'
    reason: str

    def as_instruction(self) -> str:
        """How the retry is told about it. Names the fix, not just the fault."""
        if self.kind == "methodology":
            return (
                f'"{self.token}" is {self.reason}. It is not evidence about this '
                f"relationship and must not be cited in the narrative. State the "
                f"methodological point without a citation."
            )
        return (
            f'"{self.token}" names no paper in the evidence you were given. If you '
            f"took it from inside a quoted passage, it is that paper's own "
            f"reference, not a source of this assessment: cite the paper the quote "
            f"came from instead, or drop the attribution."
        )


def allowed_citations(evidence_block: str) -> set[tuple[str, str]]:
    """``(surname, year)`` for every paper the prompt actually showed.

    Parsed from the rendered evidence block rather than taken from the record,
    so the allowed set is exactly what the model could see. A paper admitted to
    the run but absent from this axis's slice is correctly NOT citable here.
    """
    out: set[tuple[str, str]] = set()
    for m in re.finditer(r"\(([^();]{2,120}?)\s*;\s*[^()]*\)", evidence_block):
        out |= _parse_label(m.group(1))
    # The renderer's own shape: "- (Surname et al. 2026; design) [PMCnnn] ..."
    for m in re.finditer(r"\(([^()]{2,120}?)\)\s*\[PMC\d+\]", evidence_block):
        out |= _parse_label(m.group(1))
    return out


def _parse_label(label: str) -> set[tuple[str, str]]:
    m = re.search(r"(?P<author>[^;,]+?)\s*,?\s*(?P<year>(?:1[89]|20)\d{2})[a-z]?\b", label)
    if not m:
        return set()
    author = m.group("author").strip()
    author = re.sub(r"\b(?:et al\.?|and colleagues)\b", "", author, flags=re.I).strip(" ,.&")
    if not author:
        return set()
    names = {author.split()[-1].lower()}
    if re.search(r"\s(?:&|and)\s", author):          # "Smith & Jones": either surname names it
        names.add(re.split(r"\s(?:&|and)\s", author)[0].split()[-1].lower())
    return {(n, m.group("year")) for n in names}


#: The same shape the anchor resolver recognises, so the guard and the renderer
#: agree on what counts as a citation. One definition, two readers.
_CITATION = re.compile(r"\((?P<body>[^()]{3,200}?\b(?:1[89]|20)\d{2}[a-z]?[^()]{0,80})\)")
_ONE_PAPER = re.compile(r"(?P<author>[^;,]+?)\s*,?\s*(?P<year>(?:1[89]|20)\d{2}[a-z]?)\b")
_NOT_A_SURNAME = re.compile(r"^(?:see|e\.?g\.?|cf\.?|and|or|the|in|from|per)$", re.I)
_ACCESSION_FRAGMENT = re.compile(r"^pmc\d*$", re.I)


#: The narrative form, ``Smith (2020)``, ``Smith & Jones (2020)``, ``Smith et al. (2020)``.
_NARRATIVE = re.compile(
    r"(?P<author>[A-Z][\w'\u2019\-]+(?:\s+(?:and|&)\s+[A-Z][\w'\u2019\-]+|\s+et\s+al\.)?)"
    r"\s*\((?P<year>(?:1[89]|20)\d{2}[a-z]?)\)")


def _cited_papers(narrative: str):
    """Every ``(author, year, token)`` citation in the prose, either form."""
    for match in _CITATION.finditer(narrative or ""):
        for paper in _ONE_PAPER.finditer(match.group("body")):
            yield paper.group("author"), paper.group("year"), paper.group(0)
    for match in _NARRATIVE.finditer(narrative or ""):
        yield match.group("author"), match.group("year"), match.group(0)


def find_ungrounded(narrative: str, allowed: set[tuple[str, str]]) -> list[Violation]:
    """Every citation in ``narrative`` that names no paper in ``allowed``."""
    out: list[Violation] = []
    seen: set[tuple[str, str]] = set()
    for author, year_text, token in _cited_papers(narrative):
        raw = re.sub(r"\b(?:et al\.?|and colleagues)\b", "", author.strip(" ,.&"), flags=re.I).strip(" ,.&")
        if not raw:
            continue
        surname = raw.split()[-1]
        if _NOT_A_SURNAME.match(surname) or _ACCESSION_FRAGMENT.match(surname):
            continue
        year = year_text[:4]
        key = (surname.lower(), year)
        if key in allowed or key in seen:
            continue
        seen.add(key)
        meth = METHODOLOGY_SOURCES.get(surname.lower())
        out.append(Violation(
            token=token.strip(), surname=surname, year=year,
            kind="methodology" if meth else "ungrounded",
            reason=meth or ("no paper with a grounding statement in this topic's "
                            "evidence carries that author and year"),
        ))
    return out


def retry_instruction(violations: list[Violation]) -> str:
    """The correction sent back with the second attempt."""
    if not violations:
        return ""
    lines = [
        "CITATION ERROR \u2014 rewrite the narrative, changing nothing else.",
        "",
        "You cited sources that are not in the evidence you were given. The only "
        "citable papers are the ones listed in the evidence block above. A "
        "citation that appears INSIDE a quoted passage is that paper's own "
        "reference and must never be reproduced as a source of this assessment.",
        "",
    ]
    lines += [f"  \u2022 {v.as_instruction()}" for v in violations]
    lines += [
        "",
        "Return the same JSON with the narrative corrected. Do not add new claims, "
        "and do not substitute a different paper for a removed citation \u2014 if the "
        "point rested on that source, remove the point.",
    ]
    return "\n".join(lines)
