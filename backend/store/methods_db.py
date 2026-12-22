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
PERFORMANCE_COLUMNS: tuple[tuple[str, str], ...] = (
    # Migration 42: what a reader needs to judge a method. Free text as the
    # source states it; an empty string is "not stated".
    ("limit_of_detection", "VARCHAR NOT NULL DEFAULT ''"),
    ("limit_of_quantification", "VARCHAR NOT NULL DEFAULT ''"),
    ("controls", "VARCHAR NOT NULL DEFAULT ''"),
    ("validation_state", "VARCHAR NOT NULL DEFAULT ''"),
)

#: Migration 45: what a method extracted from a paper adds (catalogue phase 3).
#: Text as the source states it; an empty string is "not stated". The quote that
#: backs each of these sits in ``catalogue_method_field``, one row per field.
EXTRACTION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("measurement_principle", "VARCHAR NOT NULL DEFAULT ''"),
    ("analyte", "VARCHAR NOT NULL DEFAULT ''"),
    ("sample_matrix", "VARCHAR NOT NULL DEFAULT ''"),
    ("quote_sha256", "VARCHAR NOT NULL DEFAULT ''"),
    # Qualitative only (high, medium, low), never a number. Empty on a row nobody
    # extracted.
    ("extractor_confidence", "VARCHAR NOT NULL DEFAULT ''"),
    # The prompt generation the row was extracted under; 0 for a row that was not.
    ("extraction_version", "INTEGER NOT NULL DEFAULT 0"),
)

#: Migration 46: methods typed by hand (catalogue custom methods). ``origin`` says how
#: a row came to be; a row that is not ``user_entered`` keeps its current behaviour
#: (``visibility`` reads ``catalogue``, meaning the key-event scope rules govern it).
#: For a user entry ``visibility`` is private, projects or platform.
USER_COLUMNS: tuple[tuple[str, str], ...] = (
    ("origin", "VARCHAR NOT NULL DEFAULT 'extracted'"),     # extracted|seeded|user_entered
    ("visibility", "VARCHAR NOT NULL DEFAULT 'catalogue'"),  # catalogue|private|projects|platform
    ("created_by", "VARCHAR"),
    ("created_at", "TIMESTAMPTZ"),
    ("source_kind", "VARCHAR NOT NULL DEFAULT ''"),          # publication|in_house_sop|vendor|other|none
    ("source_url", "VARCHAR NOT NULL DEFAULT ''"),
    ("source_basis", "VARCHAR NOT NULL DEFAULT ''"),         # free-text basis of the method
    ("contribution_licence", "VARCHAR NOT NULL DEFAULT ''"),
    ("licence_consent", "BOOLEAN NOT NULL DEFAULT FALSE"),
)

METHOD_FIELD_DDL = """
-- The quote behind each field of an extracted method, one row per field. A row
-- whose figure cannot be quoted keeps the field empty; the quote lives here and
-- not in a column per field.
CREATE TABLE IF NOT EXISTS catalogue_method_field (
    method_id     VARCHAR NOT NULL,
    field         VARCHAR NOT NULL,        -- a quoted field of catalogue_method
    value         VARCHAR NOT NULL DEFAULT '',
    quote         VARCHAR NOT NULL DEFAULT '',
    paragraph_id  VARCHAR NOT NULL DEFAULT '',
    quote_sha256  VARCHAR NOT NULL DEFAULT '',
    recorded_at   TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (method_id, field)
);
"""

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

# A private user entry never reaches the EMOD view. Project and platform entries do,
# and the export route filters them again by who is asking.
ASSAY_VIEW_DDL_46 = ASSAY_VIEW_DDL.replace(
    "FROM catalogue_method;",
    "FROM catalogue_method\nWHERE NOT (origin = 'user_entered' AND visibility = 'private');")

#: Migration 47: units on the numbers a method carries. A unit column holds a UCUM code from
#: ``backend/catalogue/units.py``, or flagged free text (its ``_free`` column is true). Rows that
#: existed before keep their text value and read as "unit not recorded": nothing is guessed.
UNIT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("lod_unit", "VARCHAR NOT NULL DEFAULT ''"),
    ("lod_unit_free", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("loq_unit", "VARCHAR NOT NULL DEFAULT ''"),
    ("loq_unit_free", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("uloq", "VARCHAR NOT NULL DEFAULT ''"),
    ("uloq_unit", "VARCHAR NOT NULL DEFAULT ''"),
    ("uloq_unit_free", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("dynamic_range", "VARCHAR NOT NULL DEFAULT ''"),
    ("dynamic_range_unit", "VARCHAR NOT NULL DEFAULT ''"),
    ("dynamic_range_unit_free", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("readout_unit", "VARCHAR NOT NULL DEFAULT ''"),
    ("readout_unit_free", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("readout_scale", "VARCHAR NOT NULL DEFAULT ''"),        # ratio|interval|ordinal|count|binary|nominal|censored
    ("readout_basis", "VARCHAR NOT NULL DEFAULT ''"),        # absolute|relative_to_control|other
    ("readout_basis_note", "VARCHAR NOT NULL DEFAULT ''"),   # for example "fold of vehicle"
)


#: Migration 50: how each limit was obtained, and the method-level facts a paper may state. Every
#: column is text and defaults to empty (not recorded). The catalogue is study-agnostic: none of
#: these describes one run of a method. ``controls`` (migration 42) now means the controls the
#: method requires. Spelled out here because importing ``backend.catalogue`` from the store would
#: be circular; ``tests/unit/test_catalogue_units.py`` keeps it equal to ``catalogue.field_lists``.
PERFORMANCE_DETAIL_NAMES: tuple[str, ...] = (
    "lod_basis", "loq_basis", "uloq_basis", "saturation_note", "interference_note",
    "applicability_domain", "precision_intra_assay", "precision_inter_assay",
    "tg_number", "demonstrated_taxon", "tg_version", "gd_number", "domain_match")
PERFORMANCE_DETAIL_COLUMNS: tuple[tuple[str, str], ...] = tuple(
    (name, "VARCHAR NOT NULL DEFAULT ''") for name in PERFORMANCE_DETAIL_NAMES)


#: Migration 51: the Methods2AOP method type, complexity and window of sensitivity (the last is
#: extracted with a quote), and an assay term id from OBI or BAO as an OBO id string such as
#: OBI:0000070, with its label. Text, empty by default. Nothing here is fetched: a person fills the
#: term, or a later lookup does. ``tests/unit/test_catalogue_performance_detail.py`` keeps these
#: names equal to ``catalogue.field_lists``.
METHOD_DETAIL_NAMES: tuple[str, ...] = (
    "window_of_sensitivity", "method_type", "complexity_level", "assay_term_id",
    "assay_term_label")
METHOD_DETAIL_COLUMNS: tuple[tuple[str, str], ...] = tuple(
    (name, "VARCHAR NOT NULL DEFAULT ''") for name in METHOD_DETAIL_NAMES)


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


def _apply_migration_42(conn) -> None:
    _apply_migration_15(conn)
    _add_columns(conn, "catalogue_method", PERFORMANCE_COLUMNS)


def _apply_migration_45(conn) -> None:
    """Catalogue phase 3: extraction columns and the per-field quote table."""
    _apply_migration_42(conn)
    _add_columns(conn, "catalogue_method", EXTRACTION_COLUMNS)
    conn.execute(METHOD_FIELD_DDL)


def _migrate_45(conn) -> None:
    """The registered migration: the schema, then the hash of every stored quote.

    The backfill runs once, here, and not in ``ensure_methods_tables``, which
    every read calls. Idempotent: only rows still without a hash are touched.
    """
    _apply_migration_45(conn)
    conn.execute("UPDATE catalogue_method SET quote_sha256 = sha256(quote) "
                 "WHERE quote <> '' AND quote_sha256 = ''")


def _apply_migration_46(conn) -> None:
    """Custom methods: origin, owner, visibility, source kind and licence consent."""
    _add_columns(conn, "catalogue_method", USER_COLUMNS)
    conn.execute(ASSAY_VIEW_DDL_46)


def _migrate_46(conn) -> None:
    """The registered migration: the earlier schema (the view needs it), then this one."""
    _apply_migration_45(conn)
    _apply_migration_19(conn)
    _apply_migration_46(conn)
    conn.execute("UPDATE catalogue_method SET origin='seeded' "
                 "WHERE seed_key IS NOT NULL AND origin='extracted'")


def _apply_migration_47(conn) -> None:
    """Units on the limits, the range and the readout; readout scale and basis."""
    _add_columns(conn, "catalogue_method", UNIT_COLUMNS)


def _migrate_47(conn) -> None:
    """The registered migration: the earlier schema, then this one."""
    _migrate_46(conn)
    _apply_migration_47(conn)


def _apply_migration_50(conn) -> None:
    """Performance basis, saturation, interference, precision, guideline split, applicability."""
    _add_columns(conn, "catalogue_method", PERFORMANCE_DETAIL_COLUMNS)


def _migrate_50(conn) -> None:
    """The registered migration: the earlier schema, then this one."""
    _migrate_47(conn)
    _apply_migration_50(conn)


def _apply_migration_51(conn) -> None:
    """Method type, complexity, window of sensitivity, and the OBI or BAO assay term."""
    _add_columns(conn, "catalogue_method", METHOD_DETAIL_COLUMNS)


def _migrate_51(conn) -> None:
    """The registered migration: the earlier schema, then this one."""
    _migrate_50(conn)
    _apply_migration_51(conn)


#: Migration 52: whether the author has finished an entry. Every row that exists counts as
#: complete; a hand-entered method may be saved as a draft and marked complete later.
ENTRY_STATUSES: tuple[str, ...] = ("draft", "complete")


def _apply_migration_52(conn) -> None:
    """``entry_status``: draft or complete, complete for every existing row."""
    _add_columns(conn, "catalogue_method", (("entry_status", "VARCHAR NOT NULL DEFAULT 'complete'"),))


def _migrate_52(conn) -> None:
    """The registered migration: the earlier schema, then this one."""
    _migrate_51(conn)
    _apply_migration_52(conn)


#: Migration 54: the user's Handbook v2.8 judgement of a method for one key event. Blank until a
#: person writes it; the name and date are those of the last edit.
LINK_CONFIDENCE_COLUMNS: tuple[tuple[str, str], ...] = (
    ("fit_for_purpose", "VARCHAR NOT NULL DEFAULT ''"),
    ("direct_or_indirect", "VARCHAR NOT NULL DEFAULT ''"),
    ("reproducible", "VARCHAR NOT NULL DEFAULT ''"),
    ("accepted", "VARCHAR NOT NULL DEFAULT ''"),
    ("confidence_by", "VARCHAR NOT NULL DEFAULT ''"),
    ("confidence_at", "VARCHAR"),                # ISO date and time, UTC
)


def _apply_migration_54(conn) -> None:
    """Confidence fields on the method-to-KE link (uncertainty statements plan 4.6)."""
    from backend.store.catalogue_db import ensure_catalogue_tables
    ensure_catalogue_tables(conn)
    _add_columns(conn, "method_ke_link", LINK_CONFIDENCE_COLUMNS)


def _apply_migration_16(conn) -> None:
    from backend.store.catalogue_db import ensure_catalogue_tables
    ensure_catalogue_tables(conn)
    _add_columns(conn, "method_ke_link", OBSERVATION_COLUMNS)


def _apply_migration_17(conn) -> None:
    conn.execute(TEST_SYSTEM_DDL)
    conn.execute(METHOD_REF_DDL)


def _apply_migration_18(conn) -> None:
    conn.execute(PROVENANCE_DDL)


def _apply_migration_37(conn) -> None:
    """Owner rule: AOP-Wiki text is never catalogue content. Drop its span anchors."""
    conn.execute("DROP TABLE IF EXISTS wiki_span")


def _apply_migration_19(conn) -> None:
    conn.execute(M2A_FIELD_DDL)
    conn.execute(ASSAY_VIEW_DDL)
    conn.execute(OBSERVATION_VIEW_DDL)


def ensure_methods_tables(conn) -> None:
    """Create every 7F table, column and view. Idempotent, in any order."""
    for apply in (_apply_migration_14, _apply_migration_15, _apply_migration_16,
                  _apply_migration_17, _apply_migration_18, _apply_migration_19,
                  _apply_migration_42, _apply_migration_45, _apply_migration_46,
                  _apply_migration_47, _apply_migration_50, _apply_migration_51,
                  _apply_migration_52, _apply_migration_54):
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
    register_migration(42, "catalogue_method: limit of detection and quantification, controls, "
                       "validation state", _apply_migration_42, dbs=("assessments",))
    register_migration(45, "catalogue_method: extraction columns; catalogue_method_field: "
                       "the quote behind each field (catalogue phase 3)",
                       _migrate_45, dbs=("assessments",))
    register_migration(46, "catalogue_method: origin, owner, visibility, source kind and "
                       "licence consent (custom methods)", _migrate_46, dbs=("assessments",))
    register_migration(47, "catalogue_method: units on the limits, range and readout; "
                       "readout scale and basis", _migrate_47, dbs=("assessments",))
    register_migration(50, "catalogue_method: performance basis, saturation, interference, "
                       "precision, guideline number, applicability and demonstrated taxon",
                       _migrate_50, dbs=("assessments",))
    register_migration(51, "catalogue_method: method type, complexity, window of sensitivity, "
                       "OBI or BAO assay term", _migrate_51, dbs=("assessments",))
    register_migration(52, "catalogue_method: entry status, draft or complete",
                       _migrate_52, dbs=("assessments",))
    register_migration(54, "method_ke_link: Handbook confidence fields, user and date",
                       _apply_migration_54, dbs=("assessments",))
    register_migration(37, "drop the AOP-Wiki span table: AOP-Wiki text is structure only",
                       _apply_migration_37, dbs=("assessments",))


register_store_migrations()
