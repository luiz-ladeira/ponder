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

from datetime import datetime, timezone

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
    annotated_by  VARCHAR,              -- user id, for a person's annotation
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


ITEM_NOTES_DDL = """
-- Project console step 5. A free-text note on one item (aop | ker | ke, by its
-- Ponder id), written inside one project and visible to that project's members
-- only. ``deleted_at`` is a soft delete and ``version`` counts edits, so a note
-- that reassessment read can still be accounted for. Owning file: assessments.
CREATE TABLE IF NOT EXISTS item_notes (
    id          VARCHAR PRIMARY KEY,
    project_id  VARCHAR NOT NULL,
    item_kind   VARCHAR NOT NULL,
    item_id     VARCHAR NOT NULL,
    author_id   VARCHAR NOT NULL,       -- the authenticated caller, never the body
    text        VARCHAR NOT NULL,
    version     INTEGER NOT NULL DEFAULT 1,
    created_at  TIMESTAMPTZ NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL,
    deleted_at  TIMESTAMPTZ
);
"""

#: Longest note accepted; the reassessment prompt caps what it reads again.
NOTE_MAX_CHARS = 4000


def term_field(project_id: str) -> str:
    """``entity_term.field`` of a person's term annotation on a project item.

    The project is part of the field, so one project's annotation is another
    project's silence.
    """
    return f"annotation:{project_id}"


def ensure_annotation_tables(conn) -> None:
    conn.execute(ENTITY_TERM_DDL)
    conn.execute(STRESSOR_XREF_DDL)
    conn.execute(RETIRED_ID_DDL)
    conn.execute(ITEM_NOTES_DDL)


# ── notes ────────────────────────────────────────────────────────────────────

_NOTE_SQL = ("SELECT id, item_kind, item_id, author_id, text, version, "
             "CAST(created_at AS VARCHAR), CAST(updated_at AS VARCHAR) FROM item_notes "
             "WHERE project_id=? AND "
             "item_kind=? AND item_id=? AND deleted_at IS NULL")
_NOTE_COLS = ("id", "item_kind", "item_id", "author_id", "text", "version",
              "created_at", "updated_at")


def _note(row) -> dict:
    d = dict(zip(_NOTE_COLS, row))
    return d


def list_notes(conn, project_id: str, kind: str, item_id: str) -> list[dict]:
    ensure_annotation_tables(conn)
    rows = conn.execute(_NOTE_SQL + " ORDER BY created_at",
                        [project_id, kind, item_id]).fetchall()
    return [_note(r) for r in rows]


def get_note(conn, project_id: str, kind: str, item_id: str,
             note_id: str) -> dict | None:
    """One live note, looked up WITH its project so another project's id is a miss."""
    row = conn.execute(_NOTE_SQL + " AND id=?",
                       [project_id, kind, item_id, note_id]).fetchone()
    return _note(row) if row else None


def add_note(conn, project_id: str, kind: str, item_id: str, author_id: str,
             text: str) -> dict:
    import uuid
    ensure_annotation_tables(conn)
    now = datetime.now(timezone.utc)
    note_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO item_notes (id, project_id, item_kind, item_id, author_id, "
        "text, version, created_at, updated_at) VALUES (?,?,?,?,?,?,1,?,?)",
        [note_id, project_id, kind, item_id, author_id, text, now, now])
    return get_note(conn, project_id, kind, item_id, note_id)


def update_note(conn, project_id: str, kind: str, item_id: str, note_id: str,
                text: str) -> dict | None:
    if get_note(conn, project_id, kind, item_id, note_id) is None:
        return None
    conn.execute("UPDATE item_notes SET text=?, version=version+1, updated_at=? "
                 "WHERE id=? AND project_id=?",
                 [text, datetime.now(timezone.utc), note_id, project_id])
    return get_note(conn, project_id, kind, item_id, note_id)


def delete_note(conn, project_id: str, kind: str, item_id: str,
                note_id: str) -> bool:
    if get_note(conn, project_id, kind, item_id, note_id) is None:
        return False
    conn.execute("UPDATE item_notes SET text='', deleted_at=? "
                 "WHERE id=? AND project_id=?",
                 [datetime.now(timezone.utc), note_id, project_id])
    return True


# ── ontology-term annotations on a project item ──────────────────────────────
# Stored in ``entity_term`` (no second table): the project is in ``field``, the
# chosen term's CURIE is ``free_text`` (the key), ``source`` names the annotator
# and ``annotated_by`` the person.

_TERM_COLS = ("curie", "label", "ontology", "iri", "release_id", "source",
              "annotated_by", "recorded_at")


def _term(row) -> dict:
    d = dict(zip(_TERM_COLS, row))
    d["annotator"] = d.pop("source").removeprefix("annotator:")
    return d


def list_item_terms(conn, project_id: str, kind: str, item_id: str) -> list[dict]:
    ensure_annotation_tables(conn)
    rows = conn.execute(
        "SELECT curie, label, ontology, iri, release_id, source, annotated_by, "
        "CAST(recorded_at AS VARCHAR) FROM entity_term WHERE entity_kind=? AND entity_id=? AND "
        "field=? ORDER BY recorded_at", [kind, item_id, term_field(project_id)]
    ).fetchall()
    return [_term(r) for r in rows]


def add_item_term(conn, project_id: str, kind: str, item_id: str, term: dict,
                  annotator: str, user_id: str) -> dict:
    """Store one already-validated term (see ``validate_term``) with provenance."""
    ensure_annotation_tables(conn)
    conn.execute(
        "INSERT OR REPLACE INTO entity_term (entity_kind, entity_id, field, curie, "
        "iri, label, ontology, release_id, free_text, mapped, source, recorded_at, "
        "annotated_by) VALUES (?,?,?,?,?,?,?,?,?,TRUE,?,?,?)",
        [kind, item_id, term_field(project_id), term["curie"], term["iri"],
         term["label"], term["ontology"], term["release_id"], term["curie"],
         f"annotator:{annotator}", datetime.now(timezone.utc), user_id])
    return next(t for t in list_item_terms(conn, project_id, kind, item_id)
                if t["curie"] == term["curie"])


def remove_item_term(conn, project_id: str, kind: str, item_id: str,
                     curie: str) -> bool:
    ensure_annotation_tables(conn)
    # curie as well as free_text: after an obsolescence remap they differ.
    where = ("entity_kind=? AND entity_id=? AND field=? "
             "AND (free_text=? OR curie=?)")
    args = [kind, item_id, term_field(project_id), curie, curie]
    if not conn.execute(f"SELECT 1 FROM entity_term WHERE {where}", args).fetchone():
        return False
    conn.execute(f"DELETE FROM entity_term WHERE {where}", args)
    return True


def _apply_migration_21(conn) -> None:
    conn.execute(ENTITY_TERM_DDL)


def _apply_migration_22(conn) -> None:
    conn.execute(STRESSOR_XREF_DDL)


def _apply_migration_23(conn) -> None:
    conn.execute(RETIRED_ID_DDL)


def _apply_migration_35(conn) -> None:
    conn.execute(ITEM_NOTES_DDL)


def _apply_migration_36(conn) -> None:
    conn.execute("ALTER TABLE entity_term ADD COLUMN IF NOT EXISTS annotated_by VARCHAR")


def register_store_migrations() -> None:
    from backend.store.db import register_migration

    register_migration(24, "entity_term: controlled values with their free text (NO-05)",
                       _apply_migration_21, dbs=("assessments",))
    register_migration(25, "stressor_xref: chemical identity, never guessed (NO-06)",
                       _apply_migration_22, dbs=("assessments",))
    register_migration(26, "retired_id: identifiers are never reused (NF-05)",
                       _apply_migration_23, dbs=("assessments",))
    # 35 and 36: the console takes 33 to 36 (the split tree ends at 32).
    register_migration(35, "item_notes: project-private notes on items (console)",
                       _apply_migration_35, dbs=("assessments",))
    register_migration(36, "entity_term.annotated_by (console)", _apply_migration_36,
                       dbs=("assessments",))


register_store_migrations()
