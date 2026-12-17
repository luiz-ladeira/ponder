"""Which database file every table lives in (database separation, rollout step 2).

Ponder keeps one DuckDB file today. The separation plan
(docs/roadmap/PLAN_database_separation.md) splits it by owner and lifecycle
into three files that one process opens as ONE connection with two ATTACHed
catalogues:

    assessments  the owning connection; DuckDB names the catalogue after the
                 file (``assessments.duckdb`` is ``causality``)
    statements   ATTACHed as ``stm``
    users        ATTACHed as ``usr``

This module is the single map from table to file, plus the configuration that
finds the three paths. It is pure data and helpers: it imports no database
driver, so it can be read by anything, including the tests that walk the whole
backend for a table nobody has assigned.

The flag ``PONDER_SPLIT_DB`` selects the layout. Unset (or any value other than
``0``, ``false``, ``no`` or ``off``) = the three-file layout, which is the default
from rollout step 6; ``0`` is the one-release escape hatch to the single file.
With the hatch, everything is created in the one file exactly as before and this module's
map is not consulted by the store.

Facts verified on duckdb 2.0.0 (tests/unit/test_split_attach.py re-checks the
ones the code depends on) and the reason for each rule below:

* ``SET search_path`` is per cursor and a fresh cursor has none, so the store
  sets it on every cursor it hands out. It also moves the cursor's DEFAULT
  catalogue to the first entry, and a bare ``main`` is resolved against that
  default, so the path is written with the real quoted catalogue names.
* ``CREATE TABLE IF NOT EXISTS`` looks only at the default catalogue. Run on
  the wrong cursor it silently creates a second table of the same name, which
  is why DDL runs on a TARGET-FIRST cursor and why no table name may exist in
  two files (``schema_meta`` is the one deliberate exception).
* A REFERENCES clause must stay inside one catalogue and be written
  unqualified; every foreign key in the code is inside the users file.
* One transaction may write only ONE attached database: "a single transaction
  can only write to a single attached database". A single autocommit statement
  may read one catalogue while writing another.
* A bare ``CHECKPOINT`` covers only the default catalogue; each is named.
* ``ATTACH`` of a missing file silently CREATES it, so the store checks for the
  file first and fails closed.
* ``information_schema`` lists every catalogue together; queries on it filter
  on ``table_catalog``.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

ASSESSMENTS = "assessments"
STATEMENTS = "statements"
USERS = "users"
ALL_DBS: tuple[str, ...] = (ASSESSMENTS, STATEMENTS, USERS)

#: ATTACH aliases of the two attached files. The owning file's catalogue name
#: comes from its file name and is read from the connection.
ALIAS: dict[str, str] = {STATEMENTS: "stm", USERS: "usr"}

DEFAULT_DB_PATH = "data/assessments.duckdb"

#: table -> the file it lives in once the layout is split (plan: Target layout).
TABLE_FILE: dict[str, str] = {
    **dict.fromkeys((
        "evaluations", "corpus_manifest",
        "aop_evaluations", "aop_ker_links", "ke_evaluations",
        "authored_entities", "authored_entity_versions", "authored_usage",
        "ontology_release", "ontology_term", "ontology_ancestor", "ke_component",
        "catalogue_method", "method_ke_link", "catalogue_test_system",
        "catalogue_method_ref", "catalogue_provenance", "source_record",
        "m2a_field",
        "entity_aliases", "entity_xrefs", "entity_term", "stressor_xref",
        "retired_id", "item_notes", "snapshot_releases", "ponder_snapshots",
        "public_id_seq", "split_state",
    ), ASSESSMENTS),
    **dict.fromkeys((
        "grounded_statements", "statement_bank", "user_validations",
        "statement_id_seq", "orphan_statements", "paper",
        "statement", "evidence_item", "statement_use",
        "claim_links", "claim_judgement", "statement_embedding",
    ), STATEMENTS),
    **dict.fromkeys((
        "users", "sessions", "stream_tickets", "projects", "project_members",
        "evaluation_projects", "project_items", "membership_requests",
        "rights_matrix_state", "rights_capabilities", "admin_audit",
        "project_id_seq",
    ), USERS),
}

#: Views stay with the tables they read.
VIEW_FILE: dict[str, str] = {
    "catalogue_assay": ASSESSMENTS,
    "catalogue_observation": ASSESSMENTS,
}

#: The one table that exists in every file, each with its own version history.
#: Always addressed with an explicit catalogue.
PER_FILE_TABLES: frozenset[str] = frozenset({"schema_meta"})

#: Temporary names a migration creates and renames or drops again (13).
TRANSIENT: frozenset[str] = frozenset({"grounded_statements_na09"})

#: Tables that no file holds any more. The split neither copies nor refuses
#: them (full-text plan 7b: article text lives in the session cache only).
DROPPED_TABLES: frozenset[str] = frozenset({"pmcid_cache", "pmcid_cache_migrated"})

#: Tables that exist only when the layout is split (one allocator per file).
SPLIT_ONLY_TABLES: frozenset[str] = frozenset({
    "public_id_seq", "project_id_seq", "split_state", "orphan_statements"})

#: ``table.column`` pairs that exist only in a split store (rollout step 4).
SPLIT_ONLY_COLUMNS: frozenset[str] = frozenset({"user_validations.legacy_session"})

_ALLOCATOR_DDL = (
    "CREATE TABLE IF NOT EXISTS {name} (\n"
    "    prefix          VARCHAR PRIMARY KEY,\n"
    "    next_value      INTEGER NOT NULL\n"
    ");\n")

#: DDL that only a split store runs, per file, so single-file mode creates no
#: new table.
SPLIT_ONLY_DDL: dict[str, str] = {
    ASSESSMENTS: _ALLOCATOR_DDL.format(name="public_id_seq") + (
        # Rollout step 4. The durable record that the one-time split finished,
        # written LAST by backend/store/split_db.py. A fresh split install
        # simply has the table empty. The table's existence is also what makes
        # a flag-off start on a split file refuse (db.CausalityStore).
        "CREATE TABLE IF NOT EXISTS split_state (\n"
        "    key             VARCHAR PRIMARY KEY,\n"
        "    value           VARCHAR NOT NULL,\n"
        "    written_at      TIMESTAMPTZ NOT NULL\n"
        ");\n"),
    STATEMENTS: (
        # Where reconcile(repair, move_orphans=True) parks a statement whose
        # parent assessment is gone, instead of deleting it. Same columns as
        # grounded_statements plus when and why it was moved.
        "CREATE TABLE IF NOT EXISTS orphan_statements (\n"
        "    id              VARCHAR PRIMARY KEY,\n"
        "    evaluation_id   VARCHAR,\n"
        "    subject_kind    VARCHAR,\n"
        "    subject_id      VARCHAR,\n"
        "    consideration   VARCHAR,\n"
        "    status          VARCHAR,\n"
        "    payload         JSON,\n"
        "    public_id       VARCHAR,\n"
        "    moved_at        TIMESTAMPTZ NOT NULL,\n"
        "    reason          VARCHAR NOT NULL\n"
        ");\n"),
    USERS: _ALLOCATOR_DDL.format(name="project_id_seq"),
}

#: Statements run after the DDL, in the file named, on a target-first cursor.
#: ``legacy_session`` (rollout step 4) holds the raw ``user_session`` value
#: when that value is not a ``users.id`` (the client labels 'ui-user' and
#: 'anonymous'). ``user_session`` itself is NOT changed or nulled: it stays
#: NOT NULL and keeps the raw value, so the vote tally and the latest-vote-per
#: -voter logic read exactly what they always read. ``legacy_session`` is a
#: marker, not a move. It is an ALTER and not a registered migration so that
#: single-file schemas stay byte for byte what they were.
SPLIT_ONLY_ALTER: dict[str, tuple[str, ...]] = {
    STATEMENTS: (
        "ALTER TABLE user_validations ADD COLUMN IF NOT EXISTS "
        "legacy_session VARCHAR",),
}


def split_enabled() -> bool:
    """True unless ``PONDER_SPLIT_DB`` is 0/false/no/off (three files by default).

    Read from the environment at call time. It must not change while a store is
    open: the allocators below follow it.
    """
    return os.getenv("PONDER_SPLIT_DB", "").strip().lower() not in (
        "0", "false", "no", "off")


def allocator_table(kind: str) -> str:
    """The public-id allocator table for ``kind``.

    ``statement`` codes, ``assessment``-side codes (key events, relationships,
    AOPs, methods, authored entities) and ``project`` codes (PJ). Single-file
    mode keeps the one shared ``statement_id_seq``. A split store gives each
    file its own, under a distinct name, so a code allocation never writes two
    catalogues and an unqualified miss cannot hit another file's counters.
    """
    if kind not in ("statement", "assessment", "project"):
        raise ValueError(f"unknown allocator kind {kind!r}")
    if not split_enabled():
        return "statement_id_seq"
    return {"statement": "statement_id_seq",
            "assessment": "public_id_seq",
            "project": "project_id_seq"}[kind]


@dataclass(frozen=True)
class DbPaths:
    assessments: str
    statements: str
    users: str

    def for_file(self, logical: str) -> str:
        return getattr(self, logical)


def primary_db_path() -> str:
    """The main (assessments) file: ``ASSESSMENTS_DB_PATH``, else the
    deprecated alias ``DB_PATH``, else ``data/assessments.duckdb``."""
    return (os.getenv("ASSESSMENTS_DB_PATH") or "").strip() or os.getenv(
        "DB_PATH", DEFAULT_DB_PATH)


def sibling_path(main: str, label: str) -> str:
    """``assessments.duckdb`` -> ``<label>.duckdb`` (the standard layout);
    any other ``t.duckdb`` -> ``t.<label>.duckdb``; ``:memory:`` stays
    ``:memory:``."""
    if main == ":memory:":
        return main
    p = Path(main)
    if p.stem == "assessments":
        return str(p.with_name(f"{label}{p.suffix}"))
    return str(p.with_name(f"{p.stem}.{label}{p.suffix}"))


def resolve_paths(db_path: str | None = None,
                  statements_path: str | None = None,
                  users_path: str | None = None) -> DbPaths:
    """The three file paths.

    The main file: constructor argument, then ``ASSESSMENTS_DB_PATH``, then
    ``DB_PATH``. The siblings are derived from the main file's stem unless the
    main path came from the environment and ``STATEMENTS_DB_PATH`` /
    ``USERS_DB_PATH`` say otherwise; a path given to the constructor always
    derives them, so a test that opens ``t.duckdb`` gets ``t.statements.duckdb``
    and ``t.users.duckdb`` whatever the environment holds.
    """
    main = db_path or primary_db_path()
    env_s = (os.getenv("STATEMENTS_DB_PATH") or "").strip()
    env_u = (os.getenv("USERS_DB_PATH") or "").strip()
    use_env = not db_path
    return DbPaths(
        assessments=main,
        statements=statements_path or (env_s if use_env and env_s else
                                       sibling_path(main, "statements")),
        users=users_path or (env_u if use_env and env_u else
                             sibling_path(main, "users")),
    )


_TABLE_BLOCK = re.compile(
    r"CREATE TABLE IF NOT EXISTS (\w+)\s*\(.*?\n\);\n?", re.S)


def split_base_ddl(ddl: str) -> dict[str, str]:
    """Cut ``db.DDL`` into one block per file, grouped through ``TABLE_FILE``.

    The original constant is not edited, so single-file mode stays byte for
    byte what it was. Comments between blocks are dropped; those inside a
    block travel with it.
    """
    out = {logical: "" for logical in ALL_DBS}
    for match in _TABLE_BLOCK.finditer(ddl):
        name = match.group(1)
        logical = TABLE_FILE.get(name)
        if logical is None:
            raise KeyError(f"table {name!r} is in the base DDL but not in "
                           "backend/store/catalogue_map.TABLE_FILE")
        out[logical] += match.group(0).rstrip("\n") + "\n"
    return out
