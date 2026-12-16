"""
NO-05, NO-06 and NF-05: term annotations, stressor mappings and retired ids.

Three tables, as migrations 21 to 23.

``entity_term`` is the generic annotation: "this entity's taxonomy field is
NCBITaxon:10116, read from this release, and the free text it was resolved from
was 'Rattus Norvegicus'". It is one table rather than a column per field
because the plan's ontology-per-field list is open at the edges — adding "life
stage" must not be a migration on five tables — and because the "not cosmetic"
rule requires IRI, label, ontology, release AND the original free text to sit
together, which is five columns a field would otherwise repeat.

``stressor_xref`` (NO-06) is the chemical identity crosswalk: a stressor name,
the ChEBI term it resolved to, and the CAS / DTXSID / PubChem cross-references
that came WITH the resolution. A name that does not resolve is stored with
``mapped=FALSE`` and no CURIE: an unresolved stressor stays unmapped, and is
never guessed.

``retired_id`` (NF-05) is what makes an identifier permanent: a deleted entity
leaves its id behind as a tombstone, so the allocator can never hand it out
again and an old export that names it can still be explained.
"""

from __future__ import annotations

ENTITY_TERM_DDL = """
-- One controlled value on one field of one entity. The original free text sits
-- beside the term, never replaced by it (7G's "not cosmetic" rule).
CREATE TABLE IF NOT EXISTS entity_term (
    entity_kind   VARCHAR NOT NULL,     -- 'key_event' | 'method' | 'test_system' | …
    entity_id     VARCHAR NOT NULL,
    field         VARCHAR NOT NULL,     -- 'taxonomy' | 'sex' | 'life_stage' | …
    curie         VARCHAR,              -- NULL when the value is unmapped
    iri           VARCHAR,
    label         VARCHAR NOT NULL DEFAULT '',
    ontology      VARCHAR NOT NULL DEFAULT '',
    release_id    VARCHAR,              -- which pinned release it resolved in
    free_text     VARCHAR NOT NULL DEFAULT '',   -- what was written before
    mapped        BOOLEAN NOT NULL DEFAULT FALSE,
    source        VARCHAR NOT NULL DEFAULT '',   -- rule | ontology | llm | curator
    recorded_at   TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (entity_kind, entity_id, field, free_text)
);
"""

STRESSOR_XREF_DDL = """
-- NO-06. A stressor's identity, with the cross-references that came with it.
-- NEVER from a model: the plan says so for NR-05 and the same rule applies
-- here, because a hallucinated CAS number looks exactly like a real one.
CREATE TABLE IF NOT EXISTS stressor_xref (
    name          VARCHAR NOT NULL,     -- as written, lowercased for the key
    display_name  VARCHAR NOT NULL DEFAULT '',
    chebi_curie   VARCHAR,
    chebi_iri     VARCHAR,
    chebi_label   VARCHAR NOT NULL DEFAULT '',
    cas           VARCHAR,
    dtxsid        VARCHAR,
    pubchem_cid   VARCHAR,
    mapped        BOOLEAN NOT NULL DEFAULT FALSE,
    source        VARCHAR NOT NULL DEFAULT '',   -- which pinned source asserted it
    release_id    VARCHAR,
    recorded_at   TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (name)
);
"""

RETIRED_ID_DDL = """
-- NF-05. An identifier is permanent, which means a deleted entity's id is not
-- free. The tombstone records what the id named, when it went, and where it
-- went if it was merged into something else.
CREATE TABLE IF NOT EXISTS retired_id (
    local_id     VARCHAR PRIMARY KEY,
    entity_kind  VARCHAR NOT NULL,
    reason       VARCHAR NOT NULL DEFAULT '',   -- deleted | merged | superseded
    merged_into  VARCHAR,
    retired_at   TIMESTAMPTZ NOT NULL,
    retired_by   VARCHAR NOT NULL DEFAULT ''
);
"""


def ensure_annotation_tables(conn) -> None:
    conn.execute(ENTITY_TERM_DDL)
    conn.execute(STRESSOR_XREF_DDL)
    conn.execute(RETIRED_ID_DDL)


def _apply_migration_21(conn) -> None:
    conn.execute(ENTITY_TERM_DDL)


def _apply_migration_22(conn) -> None:
    conn.execute(STRESSOR_XREF_DDL)


def _apply_migration_23(conn) -> None:
    conn.execute(RETIRED_ID_DDL)


def register_store_migrations() -> None:
    from backend.store.db import register_migration

    register_migration(24, "entity_term: controlled values with their free text (NO-05)",
                       _apply_migration_21, dbs=("assessments",))
    register_migration(25, "stressor_xref: chemical identity, never guessed (NO-06)",
                       _apply_migration_22, dbs=("assessments",))
    register_migration(26, "retired_id: identifiers are never reused (NF-05)",
                       _apply_migration_23, dbs=("assessments",))


register_store_migrations()
