"""
NO-09: a model may answer with term ids, and a validator decides what is stored.

The rule the plan sets for every NL- task applies here in its strongest form:
"every LLM reply passes a deterministic gate before it is stored". For an
ontology field that gate is this module.

Three outcomes, and only three:

* the value is a CURIE, its prefix is pinned, and the term is in a loaded
  subset → it is stored MAPPED, with IRI, label, ontology and the release it
  resolved in;
* the value is a CURIE and the term is NOT in any loaded subset → it is
  **rejected** (:class:`UnknownTermId`). Storing it would put an identifier in
  the database that nothing can resolve, which is indistinguishable from an
  invented one;
* the value is not a CURIE at all → it is stored UNMAPPED, as free text, with
  ``mapped=False``. A label is a thing a curator can resolve later; a silently
  discarded label is not.

What the module does NOT do is look a term up over the network. OD-09 is pinned
local subsets with OLS as a helper only, and a validator that reached OLS would
make the same reply valid on one instance and invalid on another.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from backend.ontology.curies import UnknownPrefix, canonical_prefix, to_iri
from backend.ontology.loader import TermNotPinned, resolve_term
from backend.store.annotations_db import ensure_annotation_tables

#: A CURIE as the ontologies write them: ``GO:0008283``, ``NCBITaxon:10116``.
#: An underscore form (``GO_0008283``) is accepted and normalised, because the
#: OBO IRIs use it and a model that has read an IRI will echo it.
_CURIE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9.]*)[:_]([A-Za-z0-9_.\-]+)\s*$")

#: The plan's ontology-per-field table (7G), as a constraint. A field not named
#: here accepts any pinned prefix; a field named here accepts only its own.
FIELD_ONTOLOGIES: dict[str, tuple[str, ...]] = {
    "action": ("PATO",),
    "object": ("GO", "CL", "UBERON", "CHEBI", "PR"),
    "process": ("GO",),
    "organ": ("UBERON",),
    "cell": ("CL", "CLO"),
    "taxonomy": ("NCBITaxon",),
    "stressor": ("CHEBI",),
    "sex": ("PATO",),
    "life_stage": ("UBERON", "EFO", "PATO"),
    "study_type": ("OBI", "CLO"),
    "assay": ("OBI", "CLO"),
    "units": ("UO",),
}


class UnknownTermId(ValueError):
    """A CURIE that resolves to nothing in any pinned subset."""


class WrongOntology(ValueError):
    """A CURIE from an ontology this field does not take."""


def parse_curie(value: str) -> tuple[str, str] | None:
    """``('GO', '0008283')`` for a CURIE-shaped value, ``None`` otherwise."""
    match = _CURIE.match(value or "")
    if not match:
        return None
    prefix, local = match.group(1), match.group(2)
    if not local or prefix.lower() in ("http", "https"):
        return None
    return prefix, local


def allowed_prefixes(field: str) -> tuple[str, ...]:
    return FIELD_ONTOLOGIES.get(field, ())


def prompt_constraint(field: str) -> str:
    """The sentence a prompt uses to constrain this field (NO-09, NL rule 1).

    Rendered by the prompt layer, not by an adapter, and derived from the same
    table the validator enforces, so the instruction and the gate cannot drift.
    """
    prefixes = allowed_prefixes(field)
    if not prefixes:
        return (f"For {field}, answer with an ontology term id such as GO:0008283, "
                "or with the exact wording of the text if no term applies.")
    listed = ", ".join(f"{p}:…" for p in prefixes)
    return (f"For {field}, answer with one term id from {listed}. "
            "If no term applies, answer with the exact wording of the text and "
            "nothing else; do not invent an id.")


def validate_term(conn, field: str, value: str, *, release: str | None = None,
                  source: str = "llm") -> dict:
    """Decide what a model's answer for one ontology field means.

    Returns the record that would be stored. Raises :class:`UnknownTermId` for
    a CURIE nothing can resolve and :class:`WrongOntology` for a CURIE from the
    wrong ontology; returns an unmapped record for free text.
    """
    text = (value or "").strip()
    parsed = parse_curie(text)
    if parsed is None:
        return _unmapped(field, text, source)
    prefix, local = parsed
    try:
        canonical = canonical_prefix(prefix)
    except UnknownPrefix as exc:
        raise UnknownTermId(
            f"{text!r} uses a prefix that is not pinned: {exc}") from None
    permitted = allowed_prefixes(field)
    if permitted and canonical not in permitted:
        raise WrongOntology(
            f"{field} takes {', '.join(permitted)}; {text!r} is {canonical}")
    curie = f"{canonical}:{local}"
    try:
        term = resolve_term(conn, curie, release)
    except TermNotPinned:
        raise UnknownTermId(
            f"{curie!r} is in no loaded subset, so it cannot be stored; "
            "pin the subset that contains it, or answer with the wording") from None
    return {
        "field": field,
        "curie": term["curie"],
        "iri": term["iri"] or to_iri(term["curie"]),
        "label": term["label"],
        "ontology": canonical,
        "release_id": term["release_id"],
        "free_text": "",
        "mapped": True,
        "obsolete": term["obsolete"],
        "resolved_to": term["resolved_to"],
        "source": source,
    }


def _unmapped(field: str, text: str, source: str) -> dict:
    return {"field": field, "curie": None, "iri": None, "label": text,
            "ontology": "", "release_id": None, "free_text": text,
            "mapped": False, "obsolete": False, "resolved_to": None,
            "source": source}


def validate_reply(conn, reply: dict, fields: list[str] | None = None, *,
                   release: str | None = None, source: str = "llm") -> dict:
    """Run the gate over a whole model reply.

    Returns ``{"accepted": {field: record}, "rejected": {field: reason}}``.
    Nothing raises: a reply with one bad id still yields the fields that were
    good, and the caller decides whether a rejection is fatal. What a caller
    cannot do is store a rejected field, because it is not in ``accepted``.
    """
    accepted, rejected = {}, {}
    for field in (fields if fields is not None else list(reply)):
        if field not in reply:
            continue
        try:
            accepted[field] = validate_term(conn, field, reply[field],
                                            release=release, source=source)
        except (UnknownTermId, WrongOntology) as exc:
            rejected[field] = str(exc)
    return {"accepted": accepted, "rejected": rejected}


def store_annotation(conn, entity_kind: str, entity_id: str, record: dict) -> dict:
    """Write one validated record to ``entity_term``."""
    ensure_annotation_tables(conn)
    conn.execute(
        "INSERT OR REPLACE INTO entity_term (entity_kind, entity_id, field, curie, "
        "iri, label, ontology, release_id, free_text, mapped, source, recorded_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [entity_kind, str(entity_id), record["field"], record["curie"],
         record["iri"], record["label"], record["ontology"], record["release_id"],
         record["free_text"], bool(record["mapped"]), record["source"],
         datetime.now(timezone.utc)])
    return record


def annotations_of(conn, entity_kind: str, entity_id: str,
                   field: str | None = None) -> list[dict]:
    ensure_annotation_tables(conn)
    cols = ("entity_kind", "entity_id", "field", "curie", "iri", "label",
            "ontology", "release_id", "free_text", "mapped", "source")
    where, params = "entity_kind=? AND entity_id=?", [entity_kind, str(entity_id)]
    if field:
        where += " AND field=?"
        params.append(field)
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM entity_term WHERE {where} "
        "ORDER BY field, free_text", params).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def unmapped_values(conn, field: str | None = None) -> list[dict]:
    """Everything stored as free text, which is the curation queue."""
    ensure_annotation_tables(conn)
    cols = ("entity_kind", "entity_id", "field", "free_text", "source")
    where = "mapped = FALSE"
    params: list = []
    if field:
        where += " AND field=?"
        params.append(field)
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM entity_term WHERE {where} "
        "ORDER BY field, free_text", params).fetchall()
    return [dict(zip(cols, r)) for r in rows]
