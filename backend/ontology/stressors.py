"""
NO-06: a stressor's chemical identity, resolved or recorded as unresolved.

The acceptance is two sentences: a fixture name resolves to ChEBI; an
unresolved name is stored as unmapped and never guessed. The second is the
hard half. A stressor name is the kind of value a model will happily complete
with a plausible CAS number, and a plausible CAS number is indistinguishable
from a real one once it is in the database.

So resolution here reads a PINNED LEXICON and nothing else: the ChEBI subset
loaded by NM-02 (matching on the term's own label and synonyms), plus a
cross-reference table that is loaded from a pinned source, which for NR-05 is
the AOPWikiRDF release. Nothing is accepted from a model, and nothing is
fetched at resolution time.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.ontology.curies import to_iri
from backend.store.annotations_db import ensure_annotation_tables
from backend.store.ontology_db import ensure_ontology_tables

#: The ontology a stressor resolves in. One value, because the plan names one:
#: "Stressor | ChEBI, with CAS and DTXSID as cross-references".
STRESSOR_ONTOLOGY = "CHEBI"


def _key(name: str) -> str:
    return " ".join((name or "").strip().lower().split())


def resolve_from_pinned(conn, name: str, *, release: str | None = None) -> dict | None:
    """Look a stressor name up in the pinned ChEBI subset. Label match only.

    Deliberately literal: a label match is a fact about the subset, and a fuzzy
    match is a guess wearing a fact's clothes. A name that does not match
    returns ``None``, and the caller stores it unmapped.
    """
    ensure_ontology_tables(conn)
    where = "LOWER(label)=? AND curie LIKE 'CHEBI:%'"
    params: list = [_key(name)]
    if release:
        where += " AND release_id=?"
        params.append(release)
    row = conn.execute(
        f"SELECT curie, label, iri, release_id FROM ontology_term WHERE {where} "
        "ORDER BY release_id DESC LIMIT 1", params).fetchone()
    if row is None:
        return None
    return {"curie": row[0], "label": row[1], "iri": row[2] or to_iri(row[0]),
            "release_id": row[3]}


def record_stressor(conn, name: str, *, release: str | None = None,
                    xrefs: dict | None = None, source: str = "") -> dict:
    """Resolve a stressor and store the outcome, mapped or not. Idempotent.

    ``xrefs`` carries CAS, DTXSID and PubChem **from a pinned source**, named in
    ``source``. Passing them with no source is refused: a cross-reference whose
    origin is unrecorded cannot be audited later, and NR-05's rule is that these
    never come from a model.
    """
    ensure_annotation_tables(conn)
    xrefs = xrefs or {}
    if xrefs and not (source or "").strip():
        raise ValueError(
            "cross-references must name the pinned source that asserted them; "
            "they are never taken from a model (NR-05)")
    term = resolve_from_pinned(conn, name, release=release)
    row = {
        "name": _key(name),
        "display_name": (name or "").strip(),
        "chebi_curie": term["curie"] if term else None,
        "chebi_iri": term["iri"] if term else None,
        "chebi_label": term["label"] if term else "",
        "cas": xrefs.get("cas"),
        "dtxsid": xrefs.get("dtxsid"),
        "pubchem_cid": xrefs.get("pubchem_cid"),
        "mapped": term is not None,
        "source": source or ("pinned ChEBI subset" if term else ""),
        "release_id": term["release_id"] if term else None,
    }
    conn.execute(
        "INSERT OR REPLACE INTO stressor_xref (name, display_name, chebi_curie, "
        "chebi_iri, chebi_label, cas, dtxsid, pubchem_cid, mapped, source, "
        "release_id, recorded_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [row["name"], row["display_name"], row["chebi_curie"], row["chebi_iri"],
         row["chebi_label"], row["cas"], row["dtxsid"], row["pubchem_cid"],
         row["mapped"], row["source"], row["release_id"],
         datetime.now(timezone.utc)])
    return row


def get_stressor(conn, name: str) -> dict | None:
    ensure_annotation_tables(conn)
    cols = ("name", "display_name", "chebi_curie", "chebi_iri", "chebi_label",
            "cas", "dtxsid", "pubchem_cid", "mapped", "source", "release_id")
    row = conn.execute(
        f"SELECT {', '.join(cols)} FROM stressor_xref WHERE name=?",
        [_key(name)]).fetchone()
    return dict(zip(cols, row)) if row else None


def unmapped_stressors(conn) -> list[dict]:
    """The names that did not resolve. The curation queue, not a failure list."""
    ensure_annotation_tables(conn)
    cols = ("name", "display_name", "source")
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM stressor_xref WHERE mapped = FALSE "
        "ORDER BY name").fetchall()
    return [dict(zip(cols, r)) for r in rows]
