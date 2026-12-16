"""
NM-11 to NM-14: the methods catalogue schema, as migrations 10 and 11.

Owner decision OD-12 answered B: federation is ruled out, and the methods
catalogue is Ponder's own. Four properties follow, and each is a column rather
than a convention:

    NM-11  a method row carries the provenance of the extraction that made it:
           which paper, which paragraph, which prompt, which model, which run.
    NM-12  a method reused across key events is RECORDED as reused, never
           copied: one ``catalogue_method`` row, many ``method_ke_link`` rows.
    NM-13  a method row carries a Ponder identifier minted by the Evidence-bank
           allocator, so a method is citable in the same way a statement is.
    NM-14  a row is shared only after a human curation step, so ``share_state``
           is a column with a default of 'draft' and a curator and a timestamp
           beside it.

This module holds migration 10, with the reuse links at 11.

Migration numbering after the merge: 1-3 ``db.py``, 4-5 the AOP layer,
6 the entities layer (NA-05), 7 ``entity_aliases`` (NA-04), 8-9 the
ontology layer, 10-11 the methods catalogue, 12 ``entity_xrefs``,
13 polymorphic statements, 14 authored entities, 15 key-event
evaluations, 16 Ponder snapshots, 17-23 the KE-to-methods catalogue,
24-26 term annotations. 27 is RESERVED for NRL-03's build-identity
columns (owner decision D-10); it held 6 until the owner gave 6 to the
entities layer.
"""

from __future__ import annotations

CATALOGUE_DDL = """
-- One measurement method, as extracted from one paper and curated once.
-- The METHOD is the row; the key events it measures are links (NM-12), because
-- the same assay measuring four key events is one method and four statements
-- about it, and copying it four times would make a correction four edits.
CREATE TABLE IF NOT EXISTS catalogue_method (
    id              VARCHAR PRIMARY KEY,     -- uuid4, internal
    public_id       VARCHAR,                 -- PM….., minted by the bank allocator (NM-13)
    title           VARCHAR NOT NULL,
    description     VARCHAR NOT NULL DEFAULT '',
    method_kind     VARCHAR NOT NULL DEFAULT '',  -- assay | imaging | sequencing | …
    endpoint        VARCHAR NOT NULL DEFAULT '',  -- what it reads out
    test_system     VARCHAR NOT NULL DEFAULT '',  -- species, tissue, cell line
    -- NM-11, provenance per row. Not nullable where it can be helped: a method
    -- with no paper and no span is an assertion, and Ponder does not store
    -- assertions.
    source_pmcid    VARCHAR,
    source_pmid     VARCHAR,
    source_doi      VARCHAR,
    quote           VARCHAR NOT NULL DEFAULT '',   -- the verbatim span it rests on
    paragraph_id    VARCHAR NOT NULL DEFAULT '',   -- where in the full text
    jats_sha256     VARCHAR NOT NULL DEFAULT '',   -- the body those bytes came from
    prompt_id       VARCHAR NOT NULL DEFAULT '',   -- which prompt asked
    prompt_sha256   VARCHAR NOT NULL DEFAULT '',   -- the exact wording used
    model           VARCHAR NOT NULL DEFAULT '',   -- which model answered
    run_id          VARCHAR NOT NULL DEFAULT '',   -- which extraction run
    extracted_at    TIMESTAMPTZ NOT NULL,
    -- NM-14, the human step. 'draft' until a curator acts; nothing leaves the
    -- instance in any other state.
    share_state     VARCHAR NOT NULL DEFAULT 'draft',  -- draft|approved|rejected
    curated_by      VARCHAR,                 -- the user id that decided
    curated_at      TIMESTAMPTZ,
    curation_note   VARCHAR NOT NULL DEFAULT ''
);
"""

METHOD_LINK_DDL = """
-- NM-12: one method, many key events, the reuse recorded. A link carries its
-- OWN provenance, because "this paper says the assay measures KE 1496" and
-- "this paper describes the assay" are two claims and only the second is about
-- the method itself.
CREATE TABLE IF NOT EXISTS method_ke_link (
    method_id       VARCHAR NOT NULL,
    ke_id           VARCHAR NOT NULL,        -- wiki id, or uke:<uuid> (NA-04)
    relation        VARCHAR NOT NULL DEFAULT 'measures',  -- measures|perturbs|reports
    quote           VARCHAR NOT NULL DEFAULT '',
    paragraph_id    VARCHAR NOT NULL DEFAULT '',
    source_pmcid    VARCHAR,
    confidence      VARCHAR NOT NULL DEFAULT '',   -- qualitative only, never a score
    linked_at       TIMESTAMPTZ NOT NULL,
    linked_by       VARCHAR,                 -- user id, or '' for an extraction run
    PRIMARY KEY (method_id, ke_id, relation)
);
"""


def ensure_catalogue_tables(conn) -> None:
    """Create the catalogue tables if absent. Idempotent."""
    conn.execute(CATALOGUE_DDL)
    conn.execute(METHOD_LINK_DDL)


def _apply_migration_10(conn) -> None:
    conn.execute(CATALOGUE_DDL)


def _apply_migration_11(conn) -> None:
    conn.execute(METHOD_LINK_DDL)


def register_store_migrations() -> None:
    from backend.store.db import register_migration

    register_migration(
        10, "catalogue_method: the methods catalogue (NM-11, NM-13, NM-14)",
        _apply_migration_10, dbs=("assessments",))
    register_migration(
        11, "method_ke_link: method reuse across key events (NM-12)",
        _apply_migration_11, dbs=("assessments",))


register_store_migrations()
