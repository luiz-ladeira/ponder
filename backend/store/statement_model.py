"""The statement model: ``statement``, ``evidence_item`` and ``statement_use`` (statement engine P6).

Three tables in the statements file, which split today's flat statement:

* ``statement``       one finding: a public code and a claim. No topic, no paper.
* ``evidence_item``   one verified quote from one paper, with its licence triple.
                      A statement owns a list of them; P6 writes one per statement
                      and P7 adds more.
* ``statement_use``   "this statement is used for this subject, on this axis, with
                      this stance". Its id IS the id of the ``GroundedStatement``
                      the rest of the code holds, so every stored ``statement_ids``
                      list keeps resolving.

``GroundedStatement`` stays as the in-memory *use view*: ``load_*`` builds it from
the three tables (the axis becomes ``consideration_key``, the stance gives
``supports`` and ``counter``, the paper row gives ``study_type``), so the verdict
engine, selection, anchors, exports and the cards see the same object as before.

Reuse imports a statement and does not copy it: ``write_use`` looks the statement up
by its public code and, when it exists, adds only a use row.

Visibility: an item belongs to the assessment that introduced it
(``origin_evaluation_id``). ``visible_items`` lists the items a viewer may see:
those of their own projects, and those of a shareable relationship (an AOP-Wiki
relationship whose assessment is not private), the same rule as the bank.

These three tables are the only store of statements (P9). ``statement_bank`` stays
as the reuse index: one row per originally-grounded use, with the relationship
context for the mechanism match, the cached verdict and the admin override, and no
statement text. ``grounded_statements`` and the statement list inside
``evaluations.payload`` are gone.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from backend.models import GroundedStatement, PassageSpan, Stance, StatementStatus

STATEMENT_DDL = """
-- Statement engine P6. One finding, topic-free and paper-free. Owning file: statements.
CREATE TABLE IF NOT EXISTS statement (
    id                VARCHAR PRIMARY KEY, -- primary key of one statement
    public_id         VARCHAR UNIQUE,      -- the citable PS code, issued once and never re-issued
    claim             VARCHAR NOT NULL,    -- the finding in one short sentence
    created_at        TIMESTAMPTZ NOT NULL, -- when the statement was first stored
    merged_into       VARCHAR              -- the statement it was merged into when its only paper joined another claim; NULL for a live statement
);

-- One verified quote from one paper. A statement owns a list of these.
CREATE TABLE IF NOT EXISTS evidence_item (
    id                  VARCHAR PRIMARY KEY, -- primary key of one evidence item
    statement_id        VARCHAR NOT NULL REFERENCES statement(id),  -- the statement this quote backs
    origin_evaluation_id VARCHAR,          -- the assessment that introduced the item: decides who may see it
    pmcid               VARCHAR NOT NULL,  -- the paper the quote is from
    paragraph_index     INTEGER,           -- paragraph of the paper that holds the quote
    sentence_start      INTEGER,           -- first sentence of the quote in that paragraph, inclusive
    sentence_end        INTEGER,           -- last sentence of the quote in that paragraph, inclusive
    section_xpath       VARCHAR,           -- where in the paper the paragraph sits, for example body/sec[2]/p[3]
    char_start          INTEGER,           -- start of the quote in the paragraph
    char_end            INTEGER,           -- end of the quote in the paragraph
    quote               VARCHAR NOT NULL, -- the verbatim quote, stored at write time and never regenerated
    key_start           INTEGER,           -- start of the key phrase in the quote, inclusive
    key_end             INTEGER,           -- end of the key phrase in the quote, exclusive
    table_ref_json      VARCHAR,           -- for table evidence: row label, column header and cell value, as JSON
    quote_sha256        VARCHAR,           -- SHA-256 of the normalised quote, for re-checking it against the paper
    context_sha256      VARCHAR,           -- SHA-256 of the normalised paragraph the quote sits in
    quote_offsets       VARCHAR,           -- the quote's character offsets in that paragraph, as start:end
    segmenter           VARCHAR,           -- name and version of the sentence segmenter that cut the offsets
    model_quote         VARCHAR,           -- what the model pointed at, before the span was widened to whole sentences
    span_vocabulary     VARCHAR NOT NULL DEFAULT 'char', -- sentence when the model named sentences, char when it gave text
    source_licence      VARCHAR NOT NULL DEFAULT 'UNKNOWN', -- licence of the source paper when the quote was grounded; UNKNOWN is the most restrictive
    source_licence_url  VARCHAR,           -- the licence URL the metadata gave, when there was one
    licence_checked_at  TIMESTAMPTZ,       -- when the licence was read
    extraction_runs     INTEGER NOT NULL DEFAULT 1, -- how many independent extractions of this passage were seen; advisory
    system_override     VARCHAR,           -- a paper_system code, only when the paper mixes systems and this passage is another one
    system_override_quote VARCHAR,         -- the exact sentence that shows that other system
    created_at          TIMESTAMPTZ NOT NULL -- when the item was stored
);

-- A statement used for one subject on one axis. The id is the GroundedStatement id.
CREATE TABLE IF NOT EXISTS statement_use (
    id                  VARCHAR PRIMARY KEY, -- the id of the GroundedStatement this row is the use view of
    statement_id        VARCHAR NOT NULL REFERENCES statement(id),  -- the statement that is used
    evaluation_id       VARCHAR,           -- the assessment the use belongs to, when there is one
    subject_kind        VARCHAR NOT NULL DEFAULT 'ker', -- what the use is for: ker, ke or aop
    subject_id          VARCHAR NOT NULL DEFAULT '',    -- the relationship, key event or AOP id
    axis                VARCHAR NOT NULL,  -- the question the statement speaks to here (the consideration key)
    position            INTEGER NOT NULL DEFAULT 0,     -- order of the statement inside its assessment
    stance              VARCHAR NOT NULL DEFAULT 'supports', -- supports, contradicts or context, toward this subject
    counter_reason      VARCHAR,           -- why it contradicts; empty unless the stance is contradicts
    stance_by           VARCHAR NOT NULL DEFAULT 'llm',  -- who set the stance: llm, rule or human
    stance_status       VARCHAR NOT NULL DEFAULT 'auto', -- auto, check (the blind second pass disagreed) or confirmed
    stance_basis        VARCHAR NOT NULL DEFAULT '',     -- about ten words naming the observed fact the stance rests on
    ke_end              VARCHAR,           -- which end the claim is about: upstream, downstream or link
    origin              VARCHAR NOT NULL DEFAULT 'epmc', -- epmc when grounded in this run, bank when imported from another
    reused_from_use_id  VARCHAR,           -- for an imported use: the use it was imported from
    reused_from_evaluation_id VARCHAR,     -- for an imported use: the assessment that first grounded it
    reused_from_ker_id  VARCHAR,           -- for an imported use: the relationship that first grounded it
    bank_validation_status VARCHAR,        -- the status the statement held in the bank when it was imported
    mechanism_similarity DOUBLE,           -- for an imported use: the 0 to 1 mechanism match score
    local_status        VARCHAR NOT NULL DEFAULT 'pending', -- pending, accepted or rejected for THIS use
    selected_for_rating BOOLEAN NOT NULL DEFAULT TRUE,      -- whether a rating call was shown this use
    selection_rank      INTEGER,           -- rank inside its axis and stance under the selection order
    scope_verdict       VARCHAR,           -- the scope reviewer's verdict on this use
    scope_reason        VARCHAR NOT NULL DEFAULT '',     -- the reviewer's reason
    scope_excluded      BOOLEAN NOT NULL DEFAULT FALSE,  -- whether the scope flag removed it from selection
    gate                VARCHAR NOT NULL DEFAULT '[]',   -- the statement gate checks this use failed, as a JSON list
    entailment          VARCHAR,           -- claim against its own quote: entails, partial, contradicts or unrelated
    corroborated_by_json VARCHAR NOT NULL DEFAULT '[]',  -- assessments whose banked statements were merged into this one, as JSON
    study_design_tier   INTEGER NOT NULL DEFAULT 3       -- legacy design tier, metadata only
);
"""

_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_evidence_item_statement ON evidence_item (statement_id)",
    "CREATE INDEX IF NOT EXISTS idx_evidence_item_pmcid ON evidence_item (pmcid)",
    "CREATE INDEX IF NOT EXISTS idx_statement_use_statement ON statement_use (statement_id)",
    "CREATE INDEX IF NOT EXISTS idx_statement_use_evaluation ON statement_use (evaluation_id)",
    "CREATE INDEX IF NOT EXISTS idx_statement_use_subject ON statement_use (subject_kind, subject_id)",
)

SUBJECT_KINDS = ("ker", "ke", "aop")

_USE_COLS = (
    "id", "statement_id", "evaluation_id", "subject_kind", "subject_id", "axis",
    "position", "stance", "counter_reason", "stance_by", "stance_status",
    "stance_basis", "ke_end", "origin", "reused_from_use_id",
    "reused_from_evaluation_id", "reused_from_ker_id", "bank_validation_status",
    "mechanism_similarity", "local_status", "selected_for_rating", "selection_rank",
    "scope_verdict", "scope_reason", "scope_excluded", "gate", "entailment",
    "corroborated_by_json", "study_design_tier")

_ITEM_COLS = (
    "id", "statement_id", "origin_evaluation_id", "pmcid", "paragraph_index",
    "sentence_start", "sentence_end", "section_xpath", "char_start", "char_end",
    "quote", "key_start", "key_end", "table_ref_json", "quote_sha256",
    "context_sha256", "quote_offsets", "segmenter", "model_quote",
    "span_vocabulary", "source_licence", "source_licence_url", "licence_checked_at",
    "extraction_runs", "system_override", "system_override_quote", "created_at")

#: Timestamps leave the database as text, as elsewhere in the store.
_TIMESTAMPS = frozenset({"licence_checked_at", "created_at"})


def _select(cols: tuple[str, ...], alias: str) -> str:
    return ", ".join(f"CAST({alias}.{c} AS VARCHAR)" if c in _TIMESTAMPS
                     else f"{alias}.{c}" for c in cols)


# ── writing ──────────────────────────────────────────────────────────────────

def statement_id_for(conn, public_id: str) -> str | None:
    """The statement a public code names; a statement merged into another
    (``merged_into``, migration 41) answers with the one it was merged into."""
    row = conn.execute("SELECT id, merged_into FROM statement WHERE public_id = ?",
                       [public_id]).fetchone()
    return (row[1] or row[0]) if row else None


def write_use(conn, stmt: GroundedStatement, *, subject_kind: str, subject_id: str,
              position: int = 0) -> None:
    """Store one ``GroundedStatement`` as statement, evidence item and use.

    Idempotent and resumable: a use that already exists is left alone (a vote made
    since must not be overwritten), a statement is found by its public code and
    never duplicated, and an item missing after an interrupted write is added.
    The use row is written LAST, so its presence means the other two are there.
    A statement imported from another assessment finds its statement by the code
    it carries and gets a use row only.
    """
    if subject_kind not in SUBJECT_KINDS:
        raise ValueError(f"subject_kind must be one of {SUBJECT_KINDS}, not {subject_kind!r}")
    if not stmt.public_id:
        raise ValueError("a statement needs its public code before it is stored")
    if conn.execute("SELECT 1 FROM statement_use WHERE id = ?", [stmt.id]).fetchone():
        return
    now = datetime.now(timezone.utc)
    sid = statement_id_for(conn, stmt.public_id)
    if sid is None:
        sid = str(uuid.uuid4())
        conn.execute("INSERT INTO statement (id, public_id, claim, created_at) "
                     "VALUES (?,?,?,?)", [sid, stmt.public_id, stmt.claim, now])
    if not conn.execute("SELECT 1 FROM evidence_item WHERE statement_id = ?",
                        [sid]).fetchone():
        _insert_item(conn, sid, stmt, now)
    values = {
        "id": stmt.id, "statement_id": sid, "evaluation_id": stmt.evaluation_id,
        "subject_kind": subject_kind, "subject_id": str(subject_id or ""),
        "axis": stmt.consideration_key, "position": position,
        "stance": stmt.stance.value, "counter_reason": stmt.counter_reason,
        "stance_by": stmt.stance_by, "stance_status": stmt.stance_status,
        "stance_basis": stmt.stance_basis, "ke_end": stmt.ke_end,
        "origin": stmt.origin, "reused_from_use_id": stmt.reused_from_statement_id,
        "reused_from_evaluation_id": stmt.reused_from_evaluation_id,
        "reused_from_ker_id": stmt.reused_from_ker_id,
        "bank_validation_status": stmt.bank_validation_status,
        "mechanism_similarity": stmt.mechanism_similarity,
        "local_status": stmt.status.value,
        "selected_for_rating": stmt.selected_for_rating,
        "selection_rank": stmt.selection_rank, "scope_verdict": stmt.scope_verdict,
        "scope_reason": stmt.scope_reason, "scope_excluded": stmt.scope_excluded,
        "gate": json.dumps(stmt.gate), "entailment": stmt.entailment,
        "corroborated_by_json": json.dumps(stmt.corroborated_by_evaluation_ids),
        "study_design_tier": stmt.study_design_tier,
    }
    conn.execute(
        f"INSERT INTO statement_use ({', '.join(_USE_COLS)}) "
        f"VALUES ({', '.join('?' for _ in _USE_COLS)})",
        [values[c] for c in _USE_COLS])


def _insert_item(conn, statement_id: str, stmt: GroundedStatement, now) -> None:
    span = stmt.span
    values = {
        "id": str(uuid.uuid4()), "statement_id": statement_id,
        "origin_evaluation_id": stmt.evaluation_id, "pmcid": span.pmcid,
        "paragraph_index": span.paragraph_index,
        "sentence_start": span.sentence_start, "sentence_end": span.sentence_end,
        "section_xpath": span.section_xpath, "char_start": span.char_start,
        "char_end": span.char_end, "quote": span.verbatim_quote,
        "key_start": stmt.key_start, "key_end": stmt.key_end,
        "table_ref_json": json.dumps(stmt.table_ref) if stmt.table_ref else None,
        "quote_sha256": stmt.quote_sha256, "context_sha256": stmt.context_sha256,
        "quote_offsets": stmt.quote_offsets, "segmenter": span.segmenter,
        "model_quote": span.model_quote, "span_vocabulary": span.span_vocabulary,
        "source_licence": stmt.source_licence,
        "source_licence_url": stmt.source_licence_url,
        "licence_checked_at": stmt.licence_checked_at,
        "extraction_runs": stmt.corroboration_count,
        "system_override": stmt.system_override,
        "system_override_quote": stmt.system_override_quote, "created_at": now,
    }
    conn.execute(
        f"INSERT INTO evidence_item ({', '.join(_ITEM_COLS)}) "
        f"VALUES ({', '.join('?' for _ in _ITEM_COLS)})",
        [values[c] for c in _ITEM_COLS])


def set_status(conn, use_id: str, status: str) -> None:
    """The one writer of ``statement_use.local_status`` after the row exists."""
    conn.execute("UPDATE statement_use SET local_status = ? WHERE id = ?",
                 [status, use_id])


def use_ids_of(conn, evaluation_id: str) -> set[str]:
    return {r[0] for r in conn.execute(
        "SELECT id FROM statement_use WHERE evaluation_id = ?",
        [evaluation_id]).fetchall()}


def reused_from(conn, use_id: str) -> str | None:
    """The use a reused use was imported from, or None."""
    row = conn.execute("SELECT reused_from_use_id FROM statement_use WHERE id = ?",
                       [use_id]).fetchone()
    return (row[0] or None) if row else None


# ── reading ──────────────────────────────────────────────────────────────────

def load_for_evaluation(conn, evaluation_id: str) -> list[GroundedStatement]:
    """The use view of one assessment. Its papers are the items its projects may see."""
    projects = [r[0] for r in conn.execute(
        "SELECT project_id FROM evaluation_projects WHERE evaluation_id = ?",
        [evaluation_id]).fetchall()]
    return _load(conn, "u.evaluation_id = ?", [evaluation_id],
                 project_ids=projects, own_evaluation_id=evaluation_id)


def load_for_subject(conn, subject_kind: str, subject_id: str,
                     *, axis: str | None = None) -> list[GroundedStatement]:
    """Every use of every statement for one subject, a relationship, a key event
    or an AOP, optionally on one axis."""
    where, params = "u.subject_kind = ? AND u.subject_id = ?", [subject_kind, str(subject_id)]
    if axis:
        where += " AND u.axis = ?"
        params.append(axis)
    return _load(conn, where, params)


def load_by_use_ids(conn, use_ids) -> dict[str, GroundedStatement]:
    ids = sorted({i for i in use_ids if i})
    if not ids:
        return {}
    stmts = _load(conn, f"u.id IN ({', '.join('?' for _ in ids)})", ids)
    return {s.id: s for s in stmts}


def _load(conn, where: str, params: list, *, project_ids: list[str] | None = None,
         own_evaluation_id: str | None = None) -> list[GroundedStatement]:
    """Build the use views. ``project_ids`` decide which items count as the
    statement's papers (``None``: all of them); a use shows the item its own
    assessment introduced, else the oldest it may see."""
    uses = conn.execute(
        f"SELECT {_select(_USE_COLS, 'u')}, s.public_id, s.claim, s.merged_into "
        "FROM statement_use u JOIN statement s ON s.id = u.statement_id "
        f"WHERE {where} ORDER BY u.position, u.id", params).fetchall()
    if not uses:
        return []
    # A statement merged into another reads as that other one (migration 41).
    shown: dict[str, tuple[str, str | None, str]] = {}
    for u in uses:
        shown[u[1]] = (u[1], u[len(_USE_COLS)], u[len(_USE_COLS) + 1])
    for u in uses:
        merged = u[len(_USE_COLS) + 2]
        if merged:
            row = conn.execute("SELECT public_id, claim FROM statement WHERE id = ?",
                               [merged]).fetchone()
            if row:
                shown[u[1]] = (merged, row[0], row[1])
    statement_ids = sorted({v[0] for v in shown.values()})
    marks = ", ".join("?" for _ in statement_ids)
    clause, vparams = visible_clause(project_ids, own_evaluation_id)
    items: dict[str, list[dict]] = {}
    every: dict[str, list[dict]] = {}
    for row in conn.execute(
            f"SELECT {_select(_ITEM_COLS, 'i')}, {clause} FROM evidence_item i "
            f"WHERE i.statement_id IN ({marks}) ORDER BY i.created_at, i.id",
            [*vparams, *statement_ids]).fetchall():
        d = dict(zip(_ITEM_COLS, row[:len(_ITEM_COLS)]))
        if d["licence_checked_at"]:
            d["licence_checked_at"] = datetime.fromisoformat(
                d["licence_checked_at"]).astimezone(timezone.utc)
        every.setdefault(d["statement_id"], []).append(d)
        if row[len(_ITEM_COLS)]:
            items.setdefault(d["statement_id"], []).append(d)
    out = []
    for raw in uses:
        use = dict(zip(_USE_COLS, raw[:len(_USE_COLS)]))
        sid, public_id, claim = shown[use["statement_id"]]
        seen = items.get(sid) or every[sid]
        stmt = _build(use, public_id, claim, _item_for(use, seen))
        stmt.paper_pmcids = list(dict.fromkeys(i["pmcid"] for i in seen))
        out.append(stmt)
    _overlay_paper_design(conn, out)
    return out


def _item_for(use: dict, items: list[dict]) -> dict:
    """The item a use shows: the one its own assessment introduced, else the oldest."""
    for item in items:
        if item["origin_evaluation_id"] == use["evaluation_id"]:
            return item
    return items[0]


def _build(use: dict, public_id: str | None, claim: str, item: dict) -> GroundedStatement:
    quote = item["quote"]
    key_text = None
    if item["key_start"] is not None and item["key_end"] is not None:
        key_text = quote[item["key_start"]:item["key_end"]]
    return GroundedStatement(
        id=use["id"], public_id=public_id, evaluation_id=use["evaluation_id"] or "",
        consideration_key=use["axis"], claim=claim, ke_end=use["ke_end"],
        span=PassageSpan(
            pmcid=item["pmcid"], section_xpath=item["section_xpath"] or "",
            paragraph_index=item["paragraph_index"], char_start=item["char_start"],
            char_end=item["char_end"], verbatim_quote=quote,
            model_quote=item["model_quote"], sentence_start=item["sentence_start"],
            sentence_end=item["sentence_end"],
            span_vocabulary=item["span_vocabulary"], segmenter=item["segmenter"]),
        study_design_tier=use["study_design_tier"],
        system_override=item["system_override"],
        system_override_quote=item["system_override_quote"],
        stance=Stance(use["stance"]), counter_reason=use["counter_reason"],
        stance_basis=use["stance_basis"], stance_by=use["stance_by"],
        stance_status=use["stance_status"], key_text=key_text,
        key_start=item["key_start"], key_end=item["key_end"],
        table_ref=json.loads(item["table_ref_json"]) if item["table_ref_json"] else None,
        gate=json.loads(use["gate"]), entailment=use["entailment"],
        status=StatementStatus(use["local_status"]),
        selected_for_rating=use["selected_for_rating"],
        selection_rank=use["selection_rank"], origin=use["origin"],
        reused_from_evaluation_id=use["reused_from_evaluation_id"],
        reused_from_ker_id=use["reused_from_ker_id"],
        reused_from_statement_id=use["reused_from_use_id"],
        bank_validation_status=use["bank_validation_status"],
        mechanism_similarity=use["mechanism_similarity"],
        corroboration_count=item["extraction_runs"],
        corroborated_by_evaluation_ids=json.loads(use["corroborated_by_json"]),
        scope_verdict=use["scope_verdict"], scope_reason=use["scope_reason"],
        scope_excluded=use["scope_excluded"],
        source_licence=item["source_licence"],
        source_licence_url=item["source_licence_url"],
        licence_checked_at=item["licence_checked_at"],
        quote_sha256=item["quote_sha256"], context_sha256=item["context_sha256"],
        quote_offsets=item["quote_offsets"])


def _overlay_paper_design(conn, stmts: list[GroundedStatement]) -> None:
    """Show each statement the CURRENT design of its paper: a person may have
    confirmed it since the statement was grounded. Derived display only."""
    from backend.assessment.paper_design import compact, display
    from backend.store import paper_db
    pmcids = sorted({s.span.pmcid for s in stmts if s.span and s.span.pmcid})
    if not pmcids:
        return
    rows = conn.execute(
        f"SELECT {paper_db._SELECT} FROM paper "
        f"WHERE pmcid IN ({', '.join('?' for _ in pmcids)})", pmcids).fetchall()
    papers = {r[0]: paper_db._row(r) for r in rows}
    for s in stmts:
        row = papers.get(s.span.pmcid)
        if row:
            s.paper_design = compact(row)
            s.study_type = display(s.paper_design)


# ── visibility ───────────────────────────────────────────────────────────────

#: An item may leave its project only if its relationship is AOP-Wiki's (a bare
#: number) and its assessment was not set private: the bank's rule.
_SHAREABLE = (
    "(regexp_full_match(COALESCE((SELECT e.ker_id FROM evaluations e "
    "WHERE e.id = i.origin_evaluation_id), ''), '[0-9]+') "
    "AND i.origin_evaluation_id NOT IN (SELECT id FROM evaluations "
    "WHERE visibility = 'private'))")


def visible_clause(project_ids: list[str] | None,
                   own_evaluation_id: str | None = None) -> tuple[str, list]:
    """The SQL condition (alias ``i``) for "this item may be seen", and its parameters.

    ``None`` project ids means everything (an administrator): no condition. An
    assessment always sees its own items, whatever its project links say."""
    if project_ids is None:
        return "TRUE", []
    own = ("i.origin_evaluation_id IN (SELECT evaluation_id FROM "
           f"evaluation_projects WHERE project_id IN ({', '.join('?' for _ in project_ids)}))"
           if project_ids else "FALSE")
    params = list(project_ids)
    clause = f"({_SHAREABLE} OR {own}"
    if own_evaluation_id:
        clause += " OR i.origin_evaluation_id = ?"
        params.append(own_evaluation_id)
    return clause + ")", params


def visible_items(conn, statement_id: str,
                  project_ids: list[str] | None) -> list[dict]:
    """The evidence items of one statement that a viewer may see, oldest first.

    ``project_ids`` are the viewer's projects; ``None`` means everything (an
    administrator). Items of a private or custom relationship are seen only from
    the project that holds their assessment. An item whose assessment is gone is
    seen by an administrator only."""
    clause, params = visible_clause(project_ids)
    rows = conn.execute(
        f"SELECT {_select(_ITEM_COLS, 'i')} FROM evidence_item i "
        f"WHERE i.statement_id = ? AND {clause} ORDER BY i.created_at, i.id",
        [statement_id, *params]).fetchall()
    return [dict(zip(_ITEM_COLS, r)) for r in rows]


def papers_of_statements(conn, statement_ids, project_ids: list[str] | None) -> dict[str, list[str]]:
    """statement id -> the distinct PMCIDs of its items a viewer may see, oldest first."""
    ids = sorted({s for s in statement_ids if s})
    if not ids:
        return {}
    clause, params = visible_clause(project_ids)
    out: dict[str, list[str]] = {}
    for sid, pmcid in conn.execute(
            "SELECT i.statement_id, i.pmcid FROM evidence_item i WHERE i.statement_id IN "
            f"({', '.join('?' for _ in ids)}) AND {clause} ORDER BY i.created_at, i.id",
            [*ids, *params]).fetchall():
        bucket = out.setdefault(sid, [])
        if pmcid not in bucket:
            bucket.append(pmcid)
    return out


# ── migration 40 ─────────────────────────────────────────────────────────────

def _apply_migration_40(conn) -> None:
    conn.execute(STATEMENT_DDL)
    for stmt in _INDEXES:
        conn.execute(stmt)


#: Statement text the bank held beside the statement tables until P9.
_BANK_TEXT_COLUMNS = (
    "consideration", "claim", "supports", "study_type", "pmcid", "payload",
    "public_id", "pmid", "source_licence", "source_licence_url",
    "licence_checked_at", "quote_sha256", "context_sha256", "quote_offsets")


def _apply_migration_44(conn) -> None:
    """Cut ``statement_bank`` down to the reuse index and drop the legacy copies.

    The old text is not carried over: the statement tables hold the statements, and
    a store that still has rows only in the legacy tables is re-filled with
    ``scripts/backfill_statements.py`` BEFORE this migration."""
    for col in _BANK_TEXT_COLUMNS:
        conn.execute(f"ALTER TABLE statement_bank DROP COLUMN IF EXISTS {col}")
    for table in ("grounded_statements", "grounded_statements_na09", "orphan_statements"):
        conn.execute(f"DROP TABLE IF EXISTS {table}")


def register_store_migrations() -> None:
    from backend.store import catalogue_map as cmap
    from backend.store.db import register_migration

    register_migration(
        40, "statement, evidence_item, statement_use: the statement model (statement engine P6)",
        _apply_migration_40, dbs=(cmap.STATEMENTS,))
    register_migration(
        44, "statement_bank cut to the reuse index; grounded_statements and "
            "orphan_statements dropped (statement engine P9)",
        _apply_migration_44, dbs=(cmap.STATEMENTS,))


register_store_migrations()
