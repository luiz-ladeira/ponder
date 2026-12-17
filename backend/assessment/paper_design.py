"""Study design of a paper, assigned once and shared by every project (statement engine P4).

Three closed, coded fields per paper: ``record_type`` (what kind of record),
``system`` (what was studied) and ``design`` (how, for human and animal work only).
They are assigned in this order, once, when the paper's full text is first cached:

1. metadata: the Europe PMC publication types decide what they decide
   (``epmc.design_from_pubtypes``); "Journal Article" alone decides nothing;
2. cheap cues in the full text that confirm or contradict, never assign;
3. one model call with a closed enum schema that returns the codes plus the exact
   Methods or abstract sentence that shows the design. The sentence is checked by
   substring against the cached text. The model must answer UNC rather than guess.

The call is skipped when the metadata is specific (an RCT, a review, a guideline)
and the cues agree. Only the text Europe PMC served is read, never a PDF. Pure
functions here; the model call is injected, so a test needs no network.

Ponder computes no quality score and a design never changes a rating. The summary
states counts and absences and nothing else.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any, Callable

from backend import llm_types as types
from backend.retrieval.epmc import design_from_pubtypes
from backend.vocab import notations, scheme

RECORD_TYPES = notations("record_type")
SYSTEMS = notations("paper_system")
DESIGNS = notations("paper_design")
REVIEW_TYPES = frozenset({"SYS", "MAN", "NAR"})
#: Where a design applies at all.
DESIGN_SYSTEMS = frozenset({"HUM", "ANI"})
#: Most text the design call reads: the abstract and the Methods.
MAX_DESIGN_CHARS = 14_000

_LABELS = {
    "record_type": {c.notation: c.label for c in scheme("record_type").concepts},
    "system": {c.notation: c.label for c in scheme("paper_system").concepts},
    "design": {c.notation: c.label for c in scheme("paper_design").concepts},
}


# ── the three fields together ─────────────────────────────────────────────────

def normalise(fields: dict) -> dict:
    """Make the three codes consistent: only primary research has a system, and
    only human or animal work has a design (everything else is ``NA``)."""
    rec = fields.get("record_type") if fields.get("record_type") in RECORD_TYPES else "OTH"
    system = fields.get("system") if fields.get("system") in SYSTEMS else None
    design = fields.get("design") if fields.get("design") in DESIGNS else None
    if rec != "PRI":
        system = None
    elif system is None:
        system = "UNC"
    if rec == "PRI" and system in DESIGN_SYSTEMS:
        design = design or ("EXA" if system == "ANI" else "NA")
    else:
        design = "NA"
    return {"record_type": rec, "system": system, "design": design}


# ── step 2: cheap cues ────────────────────────────────────────────────────────

_CUES = {
    "randomised": re.compile(r"randomi[sz]ed.{0,200}allocat|allocat.{0,200}randomi[sz]|"
                             r"randomly (assigned|allocated)|\bCONSORT\b", re.I | re.S),
    "systematic": re.compile(r"\bPRISMA\b|search strateg|systematic(ally)? (search|review)|"
                             r"meta-analy", re.I),
    "animals": re.compile(r"\b(mice|mouse|rats?|rabbits?|zebrafish|hamsters?|guinea pigs?|"
                          r"IACUC|ARRIVE|animals? (were|was))\b", re.I),
    "primary_data": re.compile(r"ethics committee|informed consent|\bIACUC\b|were cultured|"
                               r"cell lines? (were|was)|(mice|rats) were", re.I),
}


def rule_flags(text: str) -> dict[str, bool]:
    """Which cues the full text shows."""
    return {name: bool(rx.search(text)) for name, rx in _CUES.items()}


def cues_agree(fields: dict, flags: dict[str, bool]) -> bool:
    """True when the cues positively support the metadata's specific answer."""
    if fields.get("design") == "RCT":
        return flags["randomised"]
    if fields.get("record_type") in ("SYS", "MAN"):
        return flags["systematic"]
    if fields.get("record_type") in ("NAR", "GDL"):
        return not flags["primary_data"]
    return False


def cues_contradict(fields: dict, flags: dict[str, bool]) -> bool:
    """True when a cue contradicts a final answer. Cues never assign a value."""
    if fields.get("design") == "RCT" and not flags["randomised"]:
        return True
    if fields.get("system") == "ANI" and not flags["animals"]:
        return True
    return fields.get("record_type") in ("SYS", "MAN") and not flags["systematic"]


# ── step 3: the model call ────────────────────────────────────────────────────

DESIGN_SYSTEM_PROMPT = (
    "You classify the design of ONE scientific paper from its abstract and Methods. "
    "Answer with the closed codes only, and quote the exact sentence that shows the "
    "design. Answer UNC for the system rather than guessing."
)

_RUBRIC = """\
record_type (what the record is)
  PRI primary research: it reports its own data.
  SYS systematic review: it states a search strategy and selection criteria.
  MAN meta-analysis: it pools effect estimates (a systematic review that pools is MAN).
  NAR narrative or other review: a review without a stated systematic method, scoping reviews included.
  GDL guideline or consensus statement.
  OTH anything else: editorial, comment, letter, erratum, or a protocol that reports no results.
system (what was studied; only for PRI, otherwise null)
  HUM people (clinical or epidemiological). ANI living non-human animals. EXV explants or isolated tissue.
  VIT cells, organoids or cell-free work in a dish. CHM a chemical system with no cells.
  SIL computational work. FLD a non-human population or ecosystem.
  UNC the Methods do not say, or you cannot tell. Choose UNC rather than guess.
design (only when system is HUM or ANI, otherwise NA)
  RCT randomised controlled trial. NRT controlled exposure without random allocation.
  COH cohort. CCS case-control. XSE cross-sectional.
  CAS an unplanned report of one or a few patients (case series or case report).
  EXA a controlled animal experiment (the usual answer for ANI). NA does not apply.
"""


def _enum(values) -> types.Schema:
    return types.Schema(type=types.Type.STRING, enum=list(values))


RESPONSE_SCHEMA = types.Schema(
    type=types.Type.OBJECT,
    properties={
        "record_type": _enum(RECORD_TYPES),
        "system": _enum(SYSTEMS),
        "design": _enum(DESIGNS),
        "design_sentence": types.Schema(
            type=types.Type.STRING,
            description="The exact sentence from the text below that shows the design."),
        "paragraph_index": types.Schema(
            type=types.Type.INTEGER,
            description="The [§n] index of the paragraph that holds the sentence."),
    },
    required=["record_type", "system", "design", "design_sentence", "paragraph_index"],
)


RETRY_NOTE = ("Your previous design_sentence was not found verbatim in the text. "
              "Copy one sentence exactly, character for character, from the paragraph "
              "you cite.")


def design_text(paragraphs: list) -> str:
    """The abstract and the Methods of one paper, addressed ``[§n]``, capped."""
    from backend.assessment.full_text import is_abstract

    chosen = [p for p in paragraphs
              if getattr(p, "unit_kind", "paragraph") == "paragraph"
              and (is_abstract(p) or getattr(p, "section_type", "") == "Methods")]
    chosen.sort(key=lambda p: (0 if is_abstract(p) else 1, p.paragraph_index))
    out, used = [], 0
    for p in chosen:
        piece = f"[§{p.paragraph_index}] {p.text}"
        if used + len(piece) > MAX_DESIGN_CHARS:
            break
        out.append(piece)
        used += len(piece)
    return "\n\n".join(out)


def build_prompt(pmcid: str, paragraphs: list) -> str:
    return (f"PAPER {pmcid}\n\n{_RUBRIC}\n"
            "Return JSON with record_type, system, design, design_sentence (copied "
            "exactly from the text) and paragraph_index.\n\n"
            f"TEXT\n{design_text(paragraphs)}\n")


def _norm(text: str) -> str:
    return " ".join((text or "").split())


def locate_quote(quote: str, paragraphs: list) -> int | None:
    """Paragraph index holding ``quote`` as an exact substring (whitespace
    normalised) of the cached text, or None. This is the whole check: a quote the
    text does not contain stores UNC/unverified."""
    needle = _norm(quote)
    if len(needle) < 12:
        return None
    for p in paragraphs:
        if needle in _norm(p.text):
            return p.paragraph_index
    return None


# ── step 4: assignment and status ─────────────────────────────────────────────

def assign_design(*, pmcid: str, pub_types, paragraphs: list,
                  call_model: Callable[[str], Any],
                  pmid: str | None = None, doi: str | None = None) -> dict:
    """Assign the three fields to one paper and return the ``paper`` row.

    ``call_model(prompt)`` returns the parsed JSON object (a dict) or raises; an
    exception propagates so the caller can retry later instead of storing a guess.
    """
    meta = design_from_pubtypes(pub_types) or {}
    text = " ".join(p.text for p in paragraphs)
    flags = rule_flags(text)
    row: dict = {"pmcid": pmcid, "pmid": pmid, "doi": doi, "design_by": None,
                 "design_quote": None, "design_paragraph": None}

    specific = meta.get("design") == "RCT" or meta.get("record_type") in (
        "SYS", "MAN", "NAR", "GDL")
    if specific and cues_agree(meta, flags):
        row.update(normalise(meta))
        row["design_status"] = "auto"
        return row

    prompt = build_prompt(pmcid, paragraphs)
    answer = call_model(prompt) or {}
    where = locate_quote(str(answer.get("design_sentence") or ""), paragraphs)
    if where is None:
        # One more try with a reminder; a second miss is stored as unverified.
        answer = call_model(prompt + "\n" + RETRY_NOTE) or {}
        where = locate_quote(str(answer.get("design_sentence") or ""), paragraphs)
    model = normalise(answer)
    if where is None or (model["record_type"] == "PRI" and model["system"] == "UNC"):
        # A failing quote or an honest UNC: nothing the model said is trusted.
        final = dict(model)
        if meta.get("record_type"):
            final["record_type"] = meta["record_type"]
        if where is None:
            final.update(system="UNC" if final["record_type"] == "PRI" else None,
                         design="NA")
        row.update(normalise(final))
        row["design_status"] = "unverified"
    else:
        final = dict(model)
        status = "auto"
        if meta.get("record_type"):
            final["record_type"] = meta["record_type"]
        if any(model.get(k) != v for k, v in meta.items()):
            status = "disputed"
        final = normalise(final)
        if status == "auto" and cues_contradict(final, flags):
            status = "disputed"
        row.update(final)
        row["design_status"] = status
    if where is not None:
        row["design_quote"] = _norm(answer["design_sentence"])
        row["design_paragraph"] = where
    return row


# ── showing it ────────────────────────────────────────────────────────────────

def labels(fields: dict | None) -> list[str]:
    """The labels of a paper's design, for a chip or a prompt line."""
    if not fields:
        return []
    out = [_LABELS["record_type"].get(fields.get("record_type") or "", "")]
    if fields.get("system"):
        out.append(_LABELS["system"][fields["system"]])
    if fields.get("design") and fields["design"] != "NA":
        out.append(_LABELS["design"][fields["design"]])
    return [x for x in out if x]


def display(fields: dict | None) -> str:
    """The one-line form kept on a statement: ``Primary research, Animal in vivo,
    Controlled experiment``, or ``design not classified``. A design a person has
    not confirmed and the checks could not settle carries the word it is waiting on."""
    parts = labels(fields)
    if not parts:
        return ""
    status = (fields or {}).get("design_status")
    mark = f" ({status})" if status in ("unverified", "disputed") else ""
    return ", ".join(parts) + mark


def compact(row: dict | None) -> dict | None:
    """The part of a ``paper`` row a statement carries."""
    if not row:
        return None
    return {k: row.get(k) for k in ("record_type", "system", "design", "design_status")}


def _category(fields: dict) -> str:
    rec, system, design = fields["record_type"], fields.get("system"), fields.get("design")
    if rec in REVIEW_TYPES:
        return "review"
    if rec == "GDL":
        return "guideline"
    if rec != "PRI":
        return "other record"
    if system == "HUM":
        return "human " + (_LABELS["design"][design].lower()
                           if design and design != "NA" else "study")
    if system == "ANI":
        return ("controlled animal experiment" if design in (None, "EXA", "NA")
                else "animal " + _LABELS["design"][design].lower())
    return {"EXV": "ex vivo", "VIT": "in vitro", "CHM": "in chemico", "SIL": "in silico",
            "FLD": "field study"}.get(system or "", "design unclear")


def code_key(fields: dict | None) -> str:
    """A paper's design as one stable key, e.g. ``PRI/VIT/NA`` (the histogram key)."""
    if not fields:
        return "none"
    return "/".join(str(fields.get(k) or "-") for k in ("record_type", "system", "design"))


def histogram(papers: list[dict | None]) -> dict[str, int]:
    """Papers per design key, in code form. Each paper is counted once."""
    return dict(sorted(Counter(code_key(p) for p in papers).items()))


def summarise(papers: list[dict | None]) -> str:
    """Counts by design with the absences stated, e.g. ``4 papers: 2 in vitro, 1
    controlled animal experiment, 1 human cohort; 1 review; no human evidence``.

    One entry per paper. No quality score, and nothing here changes a rating."""
    if not papers:
        return "no papers"
    known = [normalise(p) | {"design_status": p.get("design_status")}
             for p in papers if p]
    unknown = len(papers) - len(known)
    primary = Counter(_category(p) for p in known if p["record_type"] == "PRI")
    other = Counter(_category(p) for p in known if p["record_type"] != "PRI")
    parts: list[str] = []
    n = sum(primary.values())
    if n:
        body = ", ".join(f"{c} {cat}" for cat, c in
                         sorted(primary.items(), key=lambda kv: (-kv[1], kv[0])))
        parts.append(f"{n} paper{'s' if n != 1 else ''}: {body}")
    elif known:
        parts.append("no primary research")
    for cat, one, many in (("review", "review", "reviews"),
                           ("guideline", "guideline", "guidelines"),
                           ("other record", "other record", "other records")):
        if other.get(cat):
            parts.append(f"{other[cat]} {one if other[cat] == 1 else many}")
    if unknown:
        parts.append(f"{unknown} without a design record")
    if unknown:        # an absence is only stated when every paper has a record
        return "; ".join(parts)
    if not any(p["record_type"] == "PRI" and p.get("system") == "HUM" for p in known):
        parts.append("no human evidence")
    if not any(p["record_type"] == "PRI" and p.get("system") == "ANI" for p in known):
        parts.append("no animal in vivo evidence")
    return "; ".join(parts)
