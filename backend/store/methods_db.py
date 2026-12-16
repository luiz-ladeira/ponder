"""
NM-03: the KE-to-methods catalogue schema, as migrations 14 to 19.

Phase 5 built the first two tables of this catalogue (``catalogue_method`` and
``method_ke_link``, migrations 10 and 11) for NM-11 to NM-14: extraction,
reuse, public identifiers and the curation gate. This module is the EMOD-named
layer the plan asks for in 7F, and it EXTENDS those two tables rather than
replacing them. A second ``method`` table would make "which row is the method"
unanswerable, and the catalogue's whole value is that a method is one row.

The correspondence, stated here rather than discovered at export time. Names on
the EMOD side are checked against the published schema, pinned at
``tests/fixtures/emod/emod_names.json`` (AOP-Wiki EMOD LinkML schema, commit
ef5e26d, sha256 ae65d350…); ``tests/unit/test_methods_schema.py`` fails if a
name used here is absent from it.

    Plan entity (7F)   Ponder table                  EMOD class
    ────────────────── ───────────────────────────── ──────────────────
    source             source_record                 Citation
    method             catalogue_method              Assay
    assay              catalogue_assay (view)        Assay
    test_system        catalogue_test_system         ExperimentSetup
    observation        method_ke_link                Observation
    method_ref         catalogue_method_ref          Citation (link)
    provenance         catalogue_provenance          (PROV-O, not EMOD)

Two of the seven are views over a table rather than tables of their own:

* ``catalogue_assay`` is EMOD's Assay under EMOD's own attribute names. Ponder's
  method row IS that assay; the view is the rename, so an export can select
  EMOD names without a second copy of the data drifting from the first.
* ``catalogue_observation`` is the same for ``method_ke_link``. An observation
  in this catalogue is one claim that a method measures one key event, which is
  exactly what the link row records.

Whether the owner prefers two normalised tables instead is OD7F-01.

Migration numbering: Phase 5 ended at 13, so this module starts at 14 and runs
to 20. Each migration is idempotent: a table is created ``IF NOT EXISTS`` and a
column is added ``IF NOT EXISTS``, so the set applies unchanged to an empty
database and to one that already carries rows (NM-03's acceptance).
"""

from __future__ import annotations

# ── 14. the shared source and citation register (NF-04, EMOD Citation) ───────
#
# One register for every source Ponder cites: a mined paper, an AOP-Wiki
# snapshot, an ontology release, a seed dataset, a test guideline. 7F needs a
# ``source`` entity and NF-04 needs a shared citation register; they are the
# same thing, and building two would let a paper's licence be recorded in one
# and not the other.
SOURCE_RECORD_DDL = """
CREATE TABLE IF NOT EXISTS source_record (
    id             VARCHAR PRIMARY KEY,         -- uuid4, internal
    public_id      VARCHAR,                     -- PE… when the entity is Ponder-minted
    kind           VARCHAR NOT NULL,            -- article|snapshot|ontology|dataset|guideline|web
    title          VARCHAR NOT NULL DEFAULT '',
    pmcid          VARCHAR,
    pmid           VARCHAR,
    doi            VARCHAR,
    url            VARCHAR,
    -- NF-04: a licence is never guessed. 'unknown' is a recorded answer and is
    -- not the same as NULL, which would read as "nobody looked".
    licence        VARCHAR NOT NULL DEFAULT 'unknown',
    licence_source VARCHAR NOT NULL DEFAULT '',  -- where the licence statement came from
    access_date    VARCHAR NOT NULL DEFAULT '',  -- ISO date the bytes were read
    checksum       VARCHAR,                      -- sha256 of the pinned file, when pinned
    version        VARCHAR NOT NULL DEFAULT '',  -- release label of the source
    attribution    VARCHAR NOT NULL DEFAULT '',  -- the credit line the licence requires
    registered_at  TIMESTAMPTZ NOT NULL
);
"""

# ── 15. the EMOD Assay columns on the method row ─────────────────────────────
#
# Methods2AOP's required tier is: study type, method name, targeted endpoint
# (a term, or free text WITH a flag), detection technology, at least one KE
# link with its relevance, at least one source. ``title`` is the method name and
# already exists; the KE link and the source are rows elsewhere; the rest are
# columns here.
METHOD_COLUMNS: tuple[tuple[str, str], ...] = (
    # (column, DuckDB type with its default)
    ("study_type", "VARCHAR NOT NULL DEFAULT ''"),
    ("detection_technology", "VARCHAR NOT NULL DEFAULT ''"),
    ("instrument", "VARCHAR NOT NULL DEFAULT ''"),
    ("classification", "VARCHAR NOT NULL DEFAULT ''"),
    ("external_assay_id", "VARCHAR"),
    ("biological_action", "VARCHAR NOT NULL DEFAULT ''"),
    ("endpoint_curie", "VARCHAR"),
    ("endpoint_iri", "VARCHAR"),
    ("endpoint_label", "VARCHAR NOT NULL DEFAULT ''"),
    ("endpoint_free_text", "VARCHAR NOT NULL DEFAULT ''"),
    ("endpoint_is_free_text", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("test_guideline", "VARCHAR NOT NULL DEFAULT ''"),
    # NM-10. Who stands behind the row. Defaults to the weakest value that can
    # be true of a row nobody has looked at.
    ("authority", "VARCHAR NOT NULL DEFAULT 'ponder_proposed'"),
    ("seed_key", "VARCHAR"),                 # NM-05: natural key of a seeded row
)

# ── 16. observation semantics on the KE link (NM-04) ─────────────────────────
#
# Phase 5's link row says WHICH key event a method measures. NM-04 is what the
# measurement means: does the reading support the key event, leave it open, or
# weigh against it; which way the change goes; how relevant the method is to
# that key event; and whether the method measures the key event itself or
# something standing in for it.
OBSERVATION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("polarity", "VARCHAR NOT NULL DEFAULT 'supports'"),   # supports|null|contradicts
    ("direction", "VARCHAR NOT NULL DEFAULT ''"),          # EMOD BiologicalActionEnum
    ("relevance", "VARCHAR NOT NULL DEFAULT 'unrated'"),   # direct|indirect|unrated
    ("proxy_for_effect", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("status", "VARCHAR NOT NULL DEFAULT 'proposed'"),     # proposed|confirmed|rejected
    ("authority", "VARCHAR NOT NULL DEFAULT 'ponder_proposed'"),
    ("confirmed_by", "VARCHAR"),
    ("confirmed_at", "TIMESTAMPTZ"),
    ("source_id", "VARCHAR"),                              # → source_record.id
)

# ── 17. the test system and the method's references ──────────────────────────
TEST_SYSTEM_DDL = """
-- EMOD ExperimentSetup: the system a method is run in. One method may be run
-- in several (the same assay in rat and in human), so this is a table and not
-- columns on the method.
CREATE TABLE IF NOT EXISTS catalogue_test_system (
    id              VARCHAR PRIMARY KEY,
    method_id       VARCHAR NOT NULL,
    label           VARCHAR NOT NULL DEFAULT '',
    -- Controlled values are stored as CURIE + IRI + label beside the free text
    -- they were read from, which is 7G's "not cosmetic" rule.
    taxon_curie     VARCHAR,
    taxon_iri       VARCHAR,
    taxon_label     VARCHAR NOT NULL DEFAULT '',
    taxon_text      VARCHAR NOT NULL DEFAULT '',
    strain          VARCHAR NOT NULL DEFAULT '',
    sex_curie       VARCHAR,
    sex_iri         VARCHAR,
    sex_label       VARCHAR NOT NULL DEFAULT '',
    sex_text        VARCHAR NOT NULL DEFAULT '',
    life_stage_curie VARCHAR,
    life_stage_iri  VARCHAR,
    life_stage_label VARCHAR NOT NULL DEFAULT '',
    life_stage_text VARCHAR NOT NULL DEFAULT '',
    cell_curie      VARCHAR,
    cell_label      VARCHAR NOT NULL DEFAULT '',
    cell_line_curie VARCHAR,
    cell_line_label VARCHAR NOT NULL DEFAULT '',
    organ_curie     VARCHAR,
    organ_label     VARCHAR NOT NULL DEFAULT '',
    culture_mode    VARCHAR NOT NULL DEFAULT '',
    exposure_route  VARCHAR NOT NULL DEFAULT '',
    release_id      VARCHAR,                  -- ontology release the CURIEs resolved in
    recorded_at     TIMESTAMPTZ NOT NULL
);
"""

METHOD_REF_DDL = """
-- A method's references, each with the role it plays. "The SOP" and "the paper
-- that used it" are different claims about the same method, and a catalogue
-- that flattens them cannot answer "is this method standardised".
CREATE TABLE IF NOT EXISTS catalogue_method_ref (
    method_id   VARCHAR NOT NULL,
    source_id   VARCHAR NOT NULL,            -- → source_record.id
    role        VARCHAR NOT NULL,            -- sop|publication|test_guideline|data_source|seed
    locator     VARCHAR NOT NULL DEFAULT '', -- page, section, table
    added_at    TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (method_id, source_id, role)
);
"""

# ── 18. provenance, mapped onto PROV-O ───────────────────────────────────────
PROVENANCE_DDL = """
-- PROV-O, as three columns and two relations: an Entity was generated by an
-- Activity, which was associated with an Agent, and may have been derived from
-- another Entity. Stored once per catalogue row CHANGE, so the row's history is
-- the sequence of its provenance rows rather than a field that is overwritten.
CREATE TABLE IF NOT EXISTS catalogue_provenance (
    id               VARCHAR PRIMARY KEY,
    entity_table     VARCHAR NOT NULL,     -- prov:Entity, which table it lives in
    entity_id        VARCHAR NOT NULL,     -- prov:Entity, its key
    activity         VARCHAR NOT NULL,     -- prov:Activity: extraction|seed|curation|import|edit
    agent            VARCHAR NOT NULL,     -- prov:Agent: a user id, or a model name
    agent_kind       VARCHAR NOT NULL,     -- prov:SoftwareAgent | prov:Person | prov:Organization
    used             VARCHAR NOT NULL DEFAULT '',   -- prov:used, what the activity read
    derived_from     VARCHAR NOT NULL DEFAULT '',   -- prov:wasDerivedFrom
    generated_at     TIMESTAMPTZ NOT NULL,          -- prov:generatedAtTime
    note             VARCHAR NOT NULL DEFAULT ''
);
"""

# ── 20. the span anchor for wiki text (NM-06) ────────────────────────────────
WIKI_SPAN_DDL = """
-- NM-06: where in a source's text a structured field came from. Ponder's
-- existing anchors point into a paper's JATS body; this one points into the
-- AOP-Wiki snapshot, which is a different document with a different identity,
-- so it carries the SNAPSHOT's digest rather than a JATS digest.
--
-- A span is (source, snapshot, character range), and the quote is stored
-- beside it so a reader can see what was anchored without reopening a 52 MB
-- file. The quote is verified against the snapshot before the row is written;
-- storing it is a convenience, never the evidence.
CREATE TABLE IF NOT EXISTS wiki_span (
    id             VARCHAR PRIMARY KEY,
    source_id      VARCHAR NOT NULL,     -- → source_record.id, the snapshot
    snapshot_sha256 VARCHAR NOT NULL,    -- digest of the snapshot the offsets are in
    entity_kind    VARCHAR NOT NULL,     -- 'key_event' | 'relationship'
    entity_id      VARCHAR NOT NULL,
    field          VARCHAR NOT NULL,     -- 'measurement-methodology', …
    char_start     INTEGER NOT NULL,
    char_end       INTEGER NOT NULL,
    quote          VARCHAR NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL
);
"""


# ── 19. the Methods2AOP field catalogue, and the EMOD-named views ────────────
M2A_FIELD_DDL = """
-- NM-05: the field list the Methods2AOP collaboration publishes, loaded from
-- the pinned Zenodo record. It is reference data, not user data: a curation
-- screen reads it to know which fields to ask for, and which ontology each
-- field is drawn from.
CREATE TABLE IF NOT EXISTS m2a_field (
    field_group   VARCHAR NOT NULL,     -- 'Assay Measurement', 'Study Species', …
    field_name    VARCHAR NOT NULL,
    study_scope   VARCHAR NOT NULL DEFAULT '',  -- in vitro | in vivo | in vitro & in vivo | …
    ontology      VARCHAR NOT NULL DEFAULT '',
    ontology_iri  VARCHAR NOT NULL DEFAULT '',
    definition    VARCHAR NOT NULL DEFAULT '',
    example_input VARCHAR NOT NULL DEFAULT '',
    tier          VARCHAR NOT NULL DEFAULT 'optional',  -- required|optional
    source_id     VARCHAR,
    PRIMARY KEY (field_group, field_name, study_scope)
);
"""

# The EMOD-named views. ``CREATE OR REPLACE`` rather than ``IF NOT EXISTS``: a
# view carries no data, so replacing it is free, and a stale view after a column
# is added is the failure mode worth avoiding.
ASSAY_VIEW_DDL = """
CREATE OR REPLACE VIEW catalogue_assay AS
SELECT
    id                   AS assay_id,
    public_id            AS external_assay_id_ponder,
    title                AS title,
    description          AS description,
    detection_technology AS detection_technology,
    classification       AS classification,
    external_assay_id    AS external_assay_id,
    biological_action    AS biological_action,
    endpoint_curie       AS endpoint_term,
    endpoint_label       AS endpoint_label,
    test_guideline       AS test_guideline,
    authority            AS authority,
    share_state          AS share_state
FROM catalogue_method;
"""

OBSERVATION_VIEW_DDL = """
CREATE OR REPLACE VIEW catalogue_observation AS
SELECT
    method_id        AS assay_id,
    ke_id            AS event_id,
    relation         AS relation,
    polarity         AS polarity,
    direction        AS biological_action,
    relevance        AS relevance,
    proxy_for_effect AS proxy_for_effect,
    status           AS status,
    authority        AS authority,
    quote            AS quote,
    source_pmcid     AS source_pmcid,
    source_id        AS citation_id,
    linked_at        AS linked_at
FROM method_ke_link;
"""


def _columns(conn, table: str) -> set[str]:
    # Filtered on the catalogue: a split store lists every attached file here,
    # and the cursor's first catalogue is the file this module's tables are in.
    rows = conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = ? "
        "AND table_catalog = current_database()",
        [table]).fetchall()
    return {r[0] for r in rows}


def _add_columns(conn, table: str, columns) -> list[str]:
    """Add each missing column. Returns the names actually added.

    The existing set is read first and the clause is a plain ``ADD COLUMN``.
    ``ADD COLUMN IF NOT EXISTS`` cannot be used here: DuckDB 2.0 raises
    ``NotImplementedException: Adding a NOT NULL column with IF NOT EXISTS is
    not supported``, and every column added by migrations 15 and 16 carries
    ``NOT NULL DEFAULT`` so that an existing row reads as a recorded default
    rather than as a NULL nobody chose. Reading the catalogue first also lets
    the function report what it did: a migration that says nothing cannot be
    told from one that did nothing.
    """
    present = _columns(conn, table)
    added: list[str] = []
    for name, decl in columns:
        if name in present:
            continue
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")
        added.append(name)
    return added


def _apply_migration_14(conn) -> None:
    conn.execute(SOURCE_RECORD_DDL)


def _apply_migration_15(conn) -> None:
    from backend.store.catalogue_db import ensure_catalogue_tables
    ensure_catalogue_tables(conn)          # 10/11 may not have run on a fresh file
    _add_columns(conn, "catalogue_method", METHOD_COLUMNS)


def _apply_migration_16(conn) -> None:
    from backend.store.catalogue_db import ensure_catalogue_tables
    ensure_catalogue_tables(conn)
    _add_columns(conn, "method_ke_link", OBSERVATION_COLUMNS)


def _apply_migration_17(conn) -> None:
    conn.execute(TEST_SYSTEM_DDL)
    conn.execute(METHOD_REF_DDL)


def _apply_migration_18(conn) -> None:
    conn.execute(PROVENANCE_DDL)


def _apply_migration_20(conn) -> None:
    conn.execute(WIKI_SPAN_DDL)


def _apply_migration_19(conn) -> None:
    conn.execute(M2A_FIELD_DDL)
    conn.execute(ASSAY_VIEW_DDL)
    conn.execute(OBSERVATION_VIEW_DDL)


def ensure_methods_tables(conn) -> None:
    """Create every 7F table, column and view. Idempotent, in any order."""
    for apply in (_apply_migration_14, _apply_migration_15, _apply_migration_16,
                  _apply_migration_17, _apply_migration_18, _apply_migration_19,
                  _apply_migration_20):
        apply(conn)


def register_store_migrations() -> None:
    from backend.store.db import register_migration

    register_migration(17, "source_record: shared source and citation register (NF-04)",
                       _apply_migration_14, dbs=("assessments",))
    register_migration(18, "catalogue_method: EMOD Assay columns and authority (NM-03, NM-10)",
                       _apply_migration_15, dbs=("assessments",))
    register_migration(19, "method_ke_link: observation semantics (NM-04)",
                       _apply_migration_16, dbs=("assessments",))
    register_migration(20, "catalogue_test_system, catalogue_method_ref (NM-03)",
                       _apply_migration_17, dbs=("assessments",))
    register_migration(21, "catalogue_provenance: PROV-O mapping (NM-03)",
                       _apply_migration_18, dbs=("assessments",))
    register_migration(22, "m2a_field and the EMOD-named views (NM-03, NM-05)",
                       _apply_migration_19, dbs=("assessments",))
    register_migration(23, "wiki_span: span anchors into the AOP-Wiki snapshot (NM-06)",
                       _apply_migration_20, dbs=("assessments",))


register_store_migrations()
