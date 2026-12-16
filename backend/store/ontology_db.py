"""
NM-02 and NO-03: the ontology tables, as migrations 8 and 9.

Owner decision OD-09 is pinned local subsets, with OLS as a lookup helper only.
The consequence is in the schema: a term belongs to a RELEASE, a release carries
a checksum and the terms it loaded, and a term's identity is the pair. Without
the release column, the same CURIE could mean two things on two instances and
nobody could tell, which NL-32's deterministic query and NRL-03's build identity
both forbid.

Migration numbering: 27 is reserved for NRL-03's build-identity columns (owner
decision D-10) and 7 is ``entity_aliases`` (NA-04), so the ontology tables are 8
and the key-event components are 9.
"""

from __future__ import annotations

ONTOLOGY_DDL = """
-- One pinned subset, as loaded. The checksum is of the FILE, so two instances
-- can be compared by it; a release whose checksum differs is a different
-- release even when it carries the same version IRI.
CREATE TABLE IF NOT EXISTS ontology_release (
    id            VARCHAR PRIMARY KEY,   -- '<ontology>@<version_iri or sha12>'
    ontology      VARCHAR NOT NULL,      -- 'GO' | 'CHEBI' | …
    version_iri   VARCHAR,               -- the ontology's own data-version IRI
    sha256        VARCHAR NOT NULL,      -- digest of the loaded file
    licence       VARCHAR NOT NULL,      -- the ontology's own terms
    source_path   VARCHAR,               -- where the subset was loaded from
    term_count    INTEGER NOT NULL DEFAULT 0,
    loaded_at     TIMESTAMPTZ NOT NULL
);

-- One term of one release. ``obsolete`` and ``replaced_by`` are carried rather
-- than resolved at load: an annotation made against a term that was later
-- obsoleted is a fact about the annotation, and rewriting it would erase the
-- fact. Resolution happens at read time and says which release it used.
CREATE TABLE IF NOT EXISTS ontology_term (
    iri           VARCHAR NOT NULL,
    curie         VARCHAR NOT NULL,
    label         VARCHAR NOT NULL DEFAULT '',
    release_id    VARCHAR NOT NULL,
    obsolete      BOOLEAN NOT NULL DEFAULT FALSE,
    replaced_by   VARCHAR,               -- CURIE of the replacement, when given
    PRIMARY KEY (curie, release_id)
);

-- The ancestor closure WITHIN the pinned subset, materialised at load.
-- "Load only the subsets curators use, plus their ancestors" (NM-02) is what
-- makes this finite, and materialising it is what makes NO-03's parent-term
-- search a lookup rather than a recursive query over a columnar engine.
CREATE TABLE IF NOT EXISTS ontology_ancestor (
    curie         VARCHAR NOT NULL,
    ancestor      VARCHAR NOT NULL,      -- includes the term itself, distance 0
    distance      INTEGER NOT NULL,
    release_id    VARCHAR NOT NULL,
    PRIMARY KEY (curie, ancestor, release_id)
);
"""

KE_COMPONENT_DDL = """
-- NO-03: a key event's biological events, as <biological-events> gives them
-- (aop-wiki.xsd:308-320): an action, an object term and a process term, each
-- resolved to an ontology IRI. 978 of the 3,379 rows in the shipped component
-- table carry no object term, so object_curie is nullable and an absent object
-- is a recorded absence rather than an empty string that reads as one.
CREATE TABLE IF NOT EXISTS ke_component (
    ke_id          VARCHAR NOT NULL,
    ordinal        INTEGER NOT NULL,     -- position within the key event
    action         VARCHAR NOT NULL DEFAULT '',
    object_curie   VARCHAR,
    object_iri     VARCHAR,
    object_label   VARCHAR,
    process_curie  VARCHAR,
    process_iri    VARCHAR,
    process_label  VARCHAR,
    aop_id         VARCHAR,              -- the AOP the row was listed under
    release_id     VARCHAR,              -- the ontology release terms resolved in
    PRIMARY KEY (ke_id, ordinal)
);
"""


def ensure_ontology_tables(conn) -> None:
    """Create the ontology and component tables if absent. Idempotent."""
    conn.execute(ONTOLOGY_DDL)
    conn.execute(KE_COMPONENT_DDL)


def _apply_migration_8(conn) -> None:
    conn.execute(ONTOLOGY_DDL)


def _apply_migration_9(conn) -> None:
    conn.execute(KE_COMPONENT_DDL)


def register_store_migrations() -> None:
    from backend.store.db import register_migration

    register_migration(
        8, "ontology_release, ontology_term, ontology_ancestor (NM-02)",
        _apply_migration_8, dbs=("assessments",))
    register_migration(
        9, "ke_component: key-event components with ontology IRIs (NO-03)",
        _apply_migration_9, dbs=("assessments",))


register_store_migrations()
