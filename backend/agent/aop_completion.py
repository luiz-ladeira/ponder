"""
NA-11, NH-14 and NH-15: completing an AOP page from its child records.

Three rules, each written as a function that can refuse:

**NA-11 — who may write which AOP field.** The abstract, the Strategy half of
the development strategy, and the background are drafted from the child
records. Authors, points of contact, coaches and the **Context** half of the
development strategy are human-only, for the same reason a key event's
regulatory significance is: inventing a contact invents a person. The abstract
is 200 to 400 words, and any confidence call it states has to be the one the
record holds — an abstract that says "high confidence" over a Moderate
essentiality call contradicts the page it introduces. AOP-level essentiality
stays the only rated topic (Handbook §4B, Annex 1 fn 5).

**NH-14 — §4G references contain only what the AOP page itself cites.** The
list is built from the statements the page's own sections rest on, so a paper
retrieved but never cited cannot appear, and a citation with no admitted span
cannot either.

**NH-15 — a prototypical stressor qualifies only with grounded responses at two
or more non-MIE key events.** A chemical that produced one response is a
chemical with one response, not a prototypical stressor for the pathway. The
chemical identity comes from a deterministic lookup, never from the model.
"""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from dataclasses import dataclass

log = logging.getLogger(__name__)

#: NA-11 / NH-19. Same four policies as the key-event registry, by name, so the
#: two layers answer "who may write this" with one vocabulary.
AOP_FIELD_POLICY: dict[str, str] = {
    "title": "structured_lookup",
    "short_name": "structured_lookup",
    "abstract": "llm_draft_grounded",
    "background": "llm_draft_grounded",
    "development_strategy_strategy": "llm_draft_grounded",
    "development_strategy_context": "human_only",
    "authors": "human_only",
    "point_of_contact": "human_only",
    "coaches": "human_only",
    "oecd_status": "structured_lookup",
    "oecd_project": "structured_lookup",
    "essentiality_confidence": "human_only",
    "references": "system",
    "potential_applications": "llm_draft_grounded",
}

ABSTRACT_MIN_WORDS = 200
ABSTRACT_MAX_WORDS = 400

#: The confidence words an abstract may state, and what they map onto.
_CONFIDENCE_WORDS = {
    "high": "High", "moderate": "Moderate", "low": "Low",
}
_CONFIDENCE_RX = re.compile(
    r"\b(high|moderate|low)\b(?=[^.]{0,80}\b(confidence|essentialit\w+|weight of evidence)\b)"
    r"|\b(confidence|essentialit\w+|weight of evidence)\b[^.]{0,80}?\b(high|moderate|low)\b",
    re.IGNORECASE)


class AopFieldPolicyViolation(RuntimeError):
    """A write the AOP field policy forbids."""


class AbstractOutOfRange(AopFieldPolicyViolation):
    """The abstract is shorter or longer than §4A allows."""


class ConfidenceMismatch(AopFieldPolicyViolation):
    """The abstract states a confidence call the record does not hold."""


def policy_for(field: str) -> str:
    try:
        return AOP_FIELD_POLICY[field]
    except KeyError:
        raise AopFieldPolicyViolation(
            f"{field!r} has no entry in AOP_FIELD_POLICY. Add one before "
            "writing this field.") from None


def check_abstract(text: str, record) -> str:
    """NA-11's two abstract rules, as one refusal point.

    Returns the text when it passes. Raises otherwise, so a failing draft never
    reaches the record and the previous abstract stands.
    """
    words = len((text or "").split())
    if not (ABSTRACT_MIN_WORDS <= words <= ABSTRACT_MAX_WORDS):
        raise AbstractOutOfRange(
            f"the abstract is {words} words; §4A asks for "
            f"{ABSTRACT_MIN_WORDS}-{ABSTRACT_MAX_WORDS}.")
    held = getattr(record.essentiality.confidence, "value", "Not Specified")
    stated = stated_confidence_calls(text)
    wrong = sorted({c for c in stated if c != held})
    if wrong:
        raise ConfidenceMismatch(
            f"the abstract states {wrong} where the record holds {held!r}. An "
            "abstract that contradicts the assessment it introduces is the one "
            "part of the page a reader will quote.")
    return text


def stated_confidence_calls(text: str) -> set[str]:
    """Every confidence word the text states about this AOP's evidence.

    Deliberately narrow: only a confidence word within a sentence that also
    names confidence, essentiality or weight of evidence counts. "A low dose"
    is not a confidence call, and treating it as one would make the check
    refuse correct abstracts.
    """
    found: set[str] = set()
    for m in _CONFIDENCE_RX.finditer(text or ""):
        word = (m.group(1) or m.group(4) or "").lower()
        if word in _CONFIDENCE_WORDS:
            found.add(_CONFIDENCE_WORDS[word])
    return found


def write_aop_field(record, field: str, text: str, *, author_kind: str,
                    authored_by: str = "") -> str:
    """Set one AOP-level field, or refuse.

    Mirrors ``backend.models.ke.write_field``. The AOP record's fields are
    plain attributes rather than a policy-carrying map, so the attribution is
    recorded on ``record.progress_log`` and the refusal happens here.
    """
    policy = policy_for(field)
    if policy == "human_only" and author_kind != "user":
        raise AopFieldPolicyViolation(
            f"{field!r} is human_only: authors, contacts, coaches and the "
            "Context of the development strategy are written by a person, and "
            f"this write came from {author_kind!r}. Ponder never invents them.")
    if policy == "human_only" and not authored_by:
        raise AopFieldPolicyViolation(
            f"{field!r} is human_only and names no author.")
    if policy == "structured_lookup" and author_kind == "llm":
        raise AopFieldPolicyViolation(
            f"{field!r} is read from the source; a model may not write it.")
    if field == "abstract":
        check_abstract(text, record)
    target = {"development_strategy_strategy": "background"}.get(field, field)
    if hasattr(record, target):
        setattr(record, target, text)
    record.progress_log.append(
        f"{field} written by {authored_by or author_kind} ({policy}).")
    return text


# ── NH-14: §4G references ─────────────────────────────────────────────────────

def cited_statement_ids(record) -> set[str]:
    """Every statement id the AOP page's own sections cite.

    Three sources, and no fourth: the essentiality evidence rows, the claims
    inside the AOP topic narratives, and nothing else. A child KER's own
    statements are cited on the KER page, not here, unless an AOP topic claim
    names them.
    """
    ids: set[str] = set()
    for row in record.essentiality.evidence:
        ids.update(row.statement_ids or [])
    for tr in (record.aop_topic_results or {}).values():
        for claim in (getattr(tr, "narrative_claims", None) or []):
            ids.update(claim.get("statement_ids") or [])
    return ids


def aop_references(record) -> list[dict]:
    """§4G: one entry per paper the page cites, in first-citation order.

    NH-14's clause, as construction rather than as a filter: the list is built
    FROM the cited statements, so a retrieved-but-uncited paper has no path
    into it.
    """
    from backend.assessment.citations import reference_entry
    from backend.export.source_licence import SourcePaperLicence, as_licence

    wanted = cited_statement_ids(record)
    by_id = {s.id: s for s in (record.essentiality.statements or [])}
    meta = {m.get("pmcid"): m for m in (getattr(record, "articles_metadata", None) or [])}
    out: list[dict] = []
    seen: set[str] = set()
    for sid in _ordered(record, wanted):
        stmt = by_id.get(sid)
        if stmt is None or not stmt.span or not stmt.span.pmcid:
            continue
        pmcid = stmt.span.pmcid
        if pmcid in seen:
            continue
        seen.add(pmcid)
        entry, complete = reference_entry(meta.get(pmcid), pmcid)
        # The AOP record holds no article metadata; the statement carries the
        # licence the gate read for its paper.
        entry += " [" + SourcePaperLicence(
            as_licence(stmt.source_licence), stmt.source_licence_url).label + "]"
        out.append({"pmcid": pmcid, "entry": entry, "complete": complete,
                    "statement_ids": [sid]})
    for row in out:
        row["statement_ids"] = sorted(
            sid for sid in wanted
            if (s := by_id.get(sid)) is not None and s.span
            and s.span.pmcid == row["pmcid"])
    return out


def uncited_retrieved_papers(record, retrieved: list[str] | None = None) -> list[str]:
    """Papers the run retrieved that the page does not cite.

    Reported, not hidden: how much retrieved material the page did not use is
    a property of the assessment, and §4G is the wrong place to show it.
    ``AopEvaluationRecord`` carries no article metadata of its own — the
    retrieved list belongs to the child evaluations — so the caller passes it.
    """
    cited = {r["pmcid"] for r in aop_references(record)}
    if retrieved is None:
        retrieved = [m.get("pmcid") for m in
                     (getattr(record, "articles_metadata", None) or [])
                     if m.get("pmcid")]
    return sorted(set(retrieved) - cited)


def _ordered(record, wanted: set[str]) -> list[str]:
    order: list[str] = []
    for row in record.essentiality.evidence:
        order.extend(i for i in (row.statement_ids or []) if i in wanted)
    for tr in (record.aop_topic_results or {}).values():
        for claim in (getattr(tr, "narrative_claims", None) or []):
            order.extend(i for i in (claim.get("statement_ids") or []) if i in wanted)
    seen: set[str] = set()
    return [i for i in order if not (i in seen or seen.add(i))]


# ── NH-15: prototypical stressors ────────────────────────────────────────────

MIN_NON_MIE_KES = 2


@dataclass(frozen=True)
class StressorQualification:
    """One candidate stressor and whether it qualifies as prototypical."""

    name: str
    ke_ids: tuple[str, ...]
    statement_ids: tuple[str, ...]
    qualifies: bool
    reason: str
    chemical_id: str = ""
    chemical_source: str = ""


def qualify_stressors(record, *, resolve_chemical=None) -> list[StressorQualification]:
    """NH-15: a stressor qualifies with grounded responses at >= 2 non-MIE KEs.

    ``resolve_chemical(name)`` is the deterministic lookup (NO-06 / NR-05). It
    is a parameter because that lookup is not merged into this working copy;
    when it is absent the name is recorded as unmapped and nothing is guessed.
    A model is never asked.
    """
    non_mie = {ke.id for ke in record.key_events if ke.role.value != "MIE"}
    non_mie |= {ke.structure.id for ke in record.key_events if ke.role.value != "MIE"}

    by_name: dict[str, set[str]] = defaultdict(set)
    stmts: dict[str, set[str]] = defaultdict(set)
    for row in record.essentiality.evidence:
        if row.has_no_data or row.ke_id not in non_mie:
            continue
        name = _stressor_name(row)
        if not name:
            continue
        by_name[name].add(row.ke_id)
        stmts[name].update(row.statement_ids or [])

    out: list[StressorQualification] = []
    for name in sorted(by_name):
        kes = sorted(by_name[name])
        grounded = sorted(i for i in stmts[name] if i)
        qualifies = len(kes) >= MIN_NON_MIE_KES and bool(grounded)
        if not grounded:
            reason = (f"{name} has no admitted span at any non-MIE key event; a "
                      "response with no verified quote is not a response.")
        elif len(kes) < MIN_NON_MIE_KES:
            reason = (f"{name} has a grounded response at {len(kes)} non-MIE key "
                      f"event(s); {MIN_NON_MIE_KES} are required.")
        else:
            reason = (f"{name} has grounded responses at {len(kes)} non-MIE key "
                      f"events: {', '.join(kes)}.")
        chem_id, chem_source = "", ""
        if resolve_chemical is not None:
            try:
                resolved = resolve_chemical(name) or {}
                chem_id = str(resolved.get("id") or "")
                chem_source = str(resolved.get("source") or "")
            except Exception as exc:  # noqa: BLE001
                log.warning("chemical lookup failed for %r: %s", name, exc)
        if not chem_id:
            chem_source = chem_source or "unmapped"
        out.append(StressorQualification(
            name=name, ke_ids=tuple(kes), statement_ids=tuple(grounded),
            qualifies=qualifies, reason=reason,
            chemical_id=chem_id, chemical_source=chem_source))
    return out


def prototypical_stressors(record, *, resolve_chemical=None) -> list[StressorQualification]:
    return [q for q in qualify_stressors(record, resolve_chemical=resolve_chemical)
            if q.qualifies]


def _stressor_name(row) -> str:
    """The chemical a manipulation row names, read from the row's own fields.

    Only the explicit field is read. Mining a name out of the free text would
    be a model's guess wearing a deterministic lookup's clothes.
    """
    for attr in ("stressor", "chemical", "what_was_manipulated"):
        value = (getattr(row, attr, "") or "").strip()
        if attr == "what_was_manipulated":
            # Only a row that names a chemical in a recognised form counts.
            m = re.match(r"^(?:exposure to|treatment with|administration of)\s+(.+)$",
                         value, re.IGNORECASE)
            value = m.group(1).strip() if m else ""
        if value:
            return value.rstrip(".")
    return ""


__all__ = [
    "ABSTRACT_MAX_WORDS", "ABSTRACT_MIN_WORDS", "AOP_FIELD_POLICY",
    "AbstractOutOfRange", "AopFieldPolicyViolation", "ConfidenceMismatch",
    "MIN_NON_MIE_KES", "StressorQualification", "aop_references",
    "check_abstract", "cited_statement_ids", "policy_for",
    "prototypical_stressors", "qualify_stressors", "stated_confidence_calls",
    "uncited_retrieved_papers", "write_aop_field",
]
