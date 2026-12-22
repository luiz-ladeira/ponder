"""One claim, many papers: the link log, the judge cache and the claim vectors (P7).

Three tables in the statements file (migration 41):

* ``claim_links``        append-only log of every match decision between an
                         evidence item and a statement. A link is a row; its state
                         is read from three columns and nothing else:

                         ``decided_at`` empty, ``undone_at`` empty   pending (the review queue)
                         ``decided_at`` set,   ``undone_at`` empty   in force
                         ``undone_at`` set                          rejected or undone

                         Only a ``same`` link moves anything. ``narrower``,
                         ``broader`` and ``conflict`` are shown as related and
                         never counted.
* ``claim_judgement``    every verdict the judge gave, cached by (item, candidate,
                         prompt hash) so a rerun pays nothing, and read by the
                         evaluation script.
* ``statement_embedding`` the stored vector of each statement's claim.

A merge moves the new evidence item under the existing statement and marks the
standalone statement it came from as ``merged_into`` (so its code still resolves
and its uses read as the merged statement). An undo moves the item back. Nothing is
deleted, and a decision made by a person is never touched by a later batch.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import numpy as np

from backend.store import source_relations
from backend.store.statement_model import _ITEM_COLS, _select, visible_clause, visible_items

LINKS_DDL = """
-- Statement engine P7. Which evidence item was matched to which statement. Owning file: statements.
CREATE TABLE IF NOT EXISTS claim_links (
    id                VARCHAR PRIMARY KEY, -- primary key of one match decision
    item_id           VARCHAR NOT NULL,    -- the evidence item that was matched
    statement_id      VARCHAR NOT NULL,    -- the statement it was matched to
    from_statement_id VARCHAR,             -- the statement the item stood under before a merge; an undo moves it back
    kind              VARCHAR NOT NULL,    -- same, narrower, broader, conflict or exact_span
    method            VARCHAR NOT NULL,    -- exact_span, llm_judge or human
    score             DOUBLE,              -- cosine similarity of the two claims when the pair was found
    confidence        VARCHAR,             -- the judge's confidence: low, medium or high
    judge_model       VARCHAR,             -- the model that judged the pair
    prompt_hash       VARCHAR,             -- SHA-256 of the judge prompt that was used
    decided_by        VARCHAR,             -- the user id of the person who decided; empty for a decision by the system
    decided_at        TIMESTAMPTZ,         -- when the link took effect; empty while it waits in the review queue
    undone_at         TIMESTAMPTZ,         -- when it was rejected or undone; empty while it stands or waits
    created_at        TIMESTAMPTZ NOT NULL -- when the pair was first logged
);

-- Every verdict of the claim judge, one row per pair and prompt version.
CREATE TABLE IF NOT EXISTS claim_judgement (
    item_id           VARCHAR NOT NULL,    -- the evidence item that was judged
    statement_id      VARCHAR NOT NULL,    -- the candidate statement it was judged against
    prompt_hash       VARCHAR NOT NULL,    -- SHA-256 of the judge prompt that was used
    verdict           VARCHAR NOT NULL,    -- SAME, NARROWER, BROADER, DIFFERENT or CONFLICT
    conditions_match  BOOLEAN NOT NULL,    -- whether species, system, direction and magnitude all match
    confidence        VARCHAR,             -- low, medium or high
    judge_model       VARCHAR,             -- the model that judged the pair
    cosine            DOUBLE,              -- cosine similarity of the two claims
    judged_at         TIMESTAMPTZ NOT NULL, -- when the judgement was made
    PRIMARY KEY (item_id, statement_id, prompt_hash)
);

-- The stored vector of each statement's claim, for exact cosine search.
CREATE TABLE IF NOT EXISTS statement_embedding (
    statement_id      VARCHAR PRIMARY KEY, -- the statement the vector is for
    model             VARCHAR NOT NULL,    -- the embedding model that made it
    vector            BLOB NOT NULL,       -- the unit-length vector as float32 bytes
    created_at        TIMESTAMPTZ NOT NULL -- when it was stored
);
"""

_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_claim_links_item ON claim_links (item_id)",
    "CREATE INDEX IF NOT EXISTS idx_claim_links_statement ON claim_links (statement_id)",
    "CREATE INDEX IF NOT EXISTS idx_claim_judgement_statement ON claim_judgement (statement_id)",
)

KINDS = ("same", "narrower", "broader", "conflict", "exact_span")
METHODS = ("exact_span", "llm_judge", "human")

#: Paper record types that report on other papers, not on an experiment of their
#: own: systematic review, meta-analysis, narrative review, guideline. Shown as
#: secondary and never folded into a rating.
SECONDARY_RECORD_TYPES = frozenset({"SYS", "MAN", "NAR", "GDL"})

_FLIP = {"narrower": "broader", "broader": "narrower"}


def _now():
    return datetime.now(timezone.utc)


# ── vectors ──────────────────────────────────────────────────────────────────

def save_embedding(conn, statement_id: str, model: str, vector) -> None:
    conn.execute(
        "INSERT INTO statement_embedding (statement_id, model, vector, created_at) "
        "VALUES (?,?,?,?) ON CONFLICT (statement_id) DO UPDATE SET model = excluded.model, "
        "vector = excluded.vector, created_at = excluded.created_at",
        [statement_id, model, np.asarray(vector, dtype=np.float32).tobytes(), _now()])


def embeddings(conn, model: str, statement_ids=None) -> dict[str, np.ndarray]:
    sql, params = "SELECT statement_id, vector FROM statement_embedding WHERE model = ?", [model]
    if statement_ids is not None:
        ids = sorted(set(statement_ids))
        if not ids:
            return {}
        sql += f" AND statement_id IN ({', '.join('?' for _ in ids)})"
        params += ids
    return {sid: np.frombuffer(bytes(blob), dtype=np.float32)
            for sid, blob in conn.execute(sql, params).fetchall()}


def candidate_statements(conn, project_ids: list[str] | None,
                         own_evaluation_id: str | None = None) -> dict[str, dict]:
    """Live statements a viewer may see (at least one visible item): id -> claim,
    public id and the embedded text. A statement merged into another is not a candidate."""
    clause, params = visible_clause(project_ids, own_evaluation_id)
    rows = conn.execute(
        "SELECT DISTINCT s.id, s.public_id, s.claim FROM statement s "
        "JOIN evidence_item i ON i.statement_id = s.id "
        f"WHERE s.merged_into IS NULL AND {clause}", params).fetchall()
    return {sid: {"public_id": pid, "claim": claim} for sid, pid, claim in rows}


# ── judge cache ──────────────────────────────────────────────────────────────

def cached_judgement(conn, item_id: str, statement_id: str, prompt_hash: str) -> dict | None:
    row = conn.execute(
        "SELECT verdict, conditions_match, confidence, judge_model, cosine FROM "
        "claim_judgement WHERE item_id = ? AND statement_id = ? AND prompt_hash = ?",
        [item_id, statement_id, prompt_hash]).fetchone()
    if not row:
        return None
    return dict(zip(("verdict", "conditions_match", "confidence", "judge_model", "cosine"), row))


def save_judgement(conn, item_id: str, statement_id: str, prompt_hash: str, *,
                   verdict: str, conditions_match: bool, confidence: str | None,
                   judge_model: str | None, cosine: float | None) -> None:
    conn.execute(
        "INSERT INTO claim_judgement (item_id, statement_id, prompt_hash, verdict, "
        "conditions_match, confidence, judge_model, cosine, judged_at) VALUES (?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT (item_id, statement_id, prompt_hash) DO NOTHING",
        [item_id, statement_id, prompt_hash, verdict, bool(conditions_match), confidence,
         judge_model, cosine, _now()])


# ── the log ──────────────────────────────────────────────────────────────────

def add_link(conn, *, item_id: str, statement_id: str, from_statement_id: str | None,
             kind: str, method: str, score: float | None = None,
             confidence: str | None = None, judge_model: str | None = None,
             prompt_hash: str | None = None, in_force: bool = True) -> str:
    """Log one decision. ``in_force`` False leaves it waiting in the review queue."""
    if kind not in KINDS or method not in METHODS:
        raise ValueError(f"unknown link kind {kind!r} or method {method!r}")
    link_id = str(uuid.uuid4())
    now = _now()
    conn.execute(
        "INSERT INTO claim_links (id, item_id, statement_id, from_statement_id, kind, "
        "method, score, confidence, judge_model, prompt_hash, decided_by, decided_at, "
        "undone_at, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,NULL,?,NULL,?)",
        [link_id, item_id, statement_id, from_statement_id, kind, method, score,
         confidence, judge_model, prompt_hash, now if in_force else None, now])
    return link_id


def frozen(conn, item_id: str, statement_id: str) -> bool:
    """A person has already decided this pair: a later batch leaves it alone."""
    return conn.execute(
        "SELECT 1 FROM claim_links WHERE item_id = ? AND statement_id = ? "
        "AND decided_by IS NOT NULL", [item_id, statement_id]).fetchone() is not None


def link_exists(conn, item_id: str, statement_id: str) -> bool:
    """Any logged decision for this pair, in force, waiting or undone."""
    return conn.execute(
        "SELECT 1 FROM claim_links WHERE item_id = ? AND statement_id = ?",
        [item_id, statement_id]).fetchone() is not None


def _link(conn, link_id: str) -> dict:
    row = conn.execute(
        "SELECT id, item_id, statement_id, from_statement_id, kind, method, decided_by, "
        "CAST(decided_at AS VARCHAR), CAST(undone_at AS VARCHAR) FROM claim_links WHERE id = ?",
        [link_id]).fetchone()
    if not row:
        raise LookupError(link_id)
    return dict(zip(("id", "item_id", "statement_id", "from_statement_id", "kind", "method",
                     "decided_by", "decided_at", "undone_at"), row))


def origin_evaluation(conn, link_id: str) -> str | None:
    """The assessment that introduced the link's evidence item (it decides the project)."""
    row = conn.execute(
        "SELECT i.origin_evaluation_id FROM claim_links l JOIN evidence_item i "
        "ON i.id = l.item_id WHERE l.id = ?", [link_id]).fetchone()
    return row[0] if row else None


def merge_exact(conn, *, new_item_id: str, new_statement_id: str,
                into_item_id: str, into_statement_id: str) -> str:
    """The same passage of the same paper was extracted again: fold the new item
    into the existing one and count the extraction. The new statement is retired."""
    conn.execute("UPDATE evidence_item SET extraction_runs = extraction_runs + 1 "
                 "WHERE id = ?", [into_item_id])
    conn.execute("DELETE FROM evidence_item WHERE id = ?", [new_item_id])
    conn.execute("UPDATE statement SET merged_into = ? WHERE id = ?",
                 [into_statement_id, new_statement_id])
    return add_link(conn, item_id=into_item_id, statement_id=into_statement_id,
                    from_statement_id=new_statement_id, kind="exact_span",
                    method="exact_span")


def _resolve(conn, statement_id: str) -> str:
    row = conn.execute("SELECT merged_into FROM statement WHERE id = ?",
                       [statement_id]).fetchone()
    return (row[0] if row and row[0] else statement_id)


def _move_item(conn, link: dict, *, to_statement: str) -> None:
    """Merge: the item joins ``to_statement`` and its old statement, left with no
    item, reads as that statement from now on."""
    old = link["from_statement_id"]
    conn.execute("UPDATE evidence_item SET statement_id = ? WHERE id = ?",
                 [to_statement, link["item_id"]])
    left = conn.execute("SELECT count(*) FROM evidence_item WHERE statement_id = ?",
                        [old]).fetchone()[0]
    if left == 0:
        conn.execute("UPDATE statement SET merged_into = ? WHERE id = ?", [to_statement, old])


def confirm(conn, link_id: str, user_id: str | None) -> dict:
    """A person accepts a pending ``same`` link: the item joins the existing statement.
    ``user_id`` None is the system applying it (``AUTO_MERGE_SAME``)."""
    link = _link(conn, link_id)
    if link["kind"] != "same" or link["decided_at"] or link["undone_at"]:
        raise ValueError("That link is not waiting for a decision.")
    target = _resolve(conn, link["statement_id"])
    holder = conn.execute("SELECT statement_id FROM evidence_item WHERE id = ?",
                          [link["item_id"]]).fetchone()
    if holder is None or holder[0] != link["from_statement_id"] or target == holder[0]:
        raise ValueError("The evidence item has moved since this pair was queued.")
    _move_item(conn, link, to_statement=target)
    conn.execute("UPDATE claim_links SET statement_id = ?, decided_by = ?, decided_at = ?, "
                 "method = CASE WHEN ? THEN 'human' ELSE method END WHERE id = ?",
                 [target, user_id, _now(), user_id is not None, link_id])
    return _link(conn, link_id)


def reject(conn, link_id: str, user_id: str) -> dict:
    """A person declines a pending ``same`` link. The pair is never queued again."""
    link = _link(conn, link_id)
    if link["kind"] != "same" or link["decided_at"] or link["undone_at"]:
        raise ValueError("That link is not waiting for a decision.")
    now = _now()
    conn.execute("UPDATE claim_links SET method = 'human', decided_by = ?, decided_at = ?, "
                 "undone_at = ? WHERE id = ?", [user_id, now, now, link_id])
    return _link(conn, link_id)


def undo(conn, link_id: str, user_id: str) -> dict:
    """Take a merge back: the item returns to the statement it came from."""
    link = _link(conn, link_id)
    if link["kind"] != "same" or not link["decided_at"] or link["undone_at"]:
        raise ValueError("Only a merge that is in force can be undone.")
    conn.execute("UPDATE evidence_item SET statement_id = ? WHERE id = ?",
                 [link["from_statement_id"], link["item_id"]])
    conn.execute("UPDATE statement SET merged_into = NULL WHERE id = ?",
                 [link["from_statement_id"]])
    conn.execute("UPDATE claim_links SET method = 'human', decided_by = ?, undone_at = ? "
                 "WHERE id = ?", [user_id, _now(), link_id])
    return _link(conn, link_id)


# ── reading ──────────────────────────────────────────────────────────────────

def count_queue(conn) -> tuple[int, float | None]:
    """How many ``same`` pairs wait in the review queue, and when the oldest was
    logged (epoch seconds). The rows ``queue()`` starts from, for every project."""
    n, oldest = conn.execute(
        "SELECT count(*), min(epoch(l.created_at)) FROM claim_links l "
        "JOIN evidence_item i ON i.id = l.item_id "
        "WHERE l.kind = 'same' AND l.decided_at IS NULL AND l.undone_at IS NULL"
    ).fetchone()
    return int(n), oldest


def queue(conn, project_ids: list[str] | None) -> list[dict]:
    """Pending ``same`` pairs for the projects a viewer works in, oldest first. The
    new quote must come from one of those projects (it is their work list); the
    existing statement is shown only through the items the viewer may see."""
    own, own_params = "TRUE", []
    if project_ids is not None:
        own = ("i.origin_evaluation_id IN (SELECT evaluation_id FROM evaluation_projects "
               f"WHERE project_id IN ({', '.join('?' for _ in project_ids)}))"
               if project_ids else "FALSE")
        own_params = list(project_ids)
    rows = conn.execute(
        "SELECT l.id, l.item_id, l.statement_id, l.from_statement_id, l.score, "
        "l.confidence, CAST(l.created_at AS VARCHAR) FROM claim_links l "
        "JOIN evidence_item i ON i.id = l.item_id "
        f"WHERE l.kind = 'same' AND l.decided_at IS NULL AND l.undone_at IS NULL AND {own} "
        "ORDER BY l.created_at, l.id", own_params).fetchall()
    out = []
    for lid, item_id, target_id, from_id, score, confidence, created in rows:
        target_id = _resolve(conn, target_id)
        theirs = visible_items(conn, target_id, project_ids)
        item = conn.execute(f"SELECT {_select(_ITEM_COLS, 'i')} FROM evidence_item i "
                            "WHERE i.id = ?", [item_id]).fetchone()
        if not theirs or item is None:
            continue
        new = dict(zip(_ITEM_COLS, item))
        s_new = conn.execute("SELECT public_id, claim FROM statement WHERE id = ?",
                             [from_id]).fetchone()
        s_old = conn.execute("SELECT public_id, claim FROM statement WHERE id = ?",
                             [target_id]).fetchone()
        out.append({
            "id": lid, "score": score, "confidence": confidence, "created_at": created,
            "new": {"public_id": s_new[0], "claim": s_new[1], "pmcid": new["pmcid"],
                    "quote": new["quote"], "section_xpath": new["section_xpath"]},
            "target": {"public_id": s_old[0], "claim": s_old[1],
                       "papers": [{"pmcid": t["pmcid"], "quote": t["quote"],
                                   "section_xpath": t["section_xpath"]} for t in theirs]},
        })
    return out


def card_evidence(conn, evaluation_id: str, project_ids: list[str] | None) -> dict[str, dict]:
    """Per use of one assessment, what its card lists: one row per paper the viewer
    may see (a paper cited twice shows its first quote), whether each paper is a
    review or guideline, and the related statements. ``{use id: {...}}``."""
    uses = conn.execute(
        "SELECT u.id, COALESCE(s.merged_into, s.id) FROM statement_use u "
        "JOIN statement s ON s.id = u.statement_id WHERE u.evaluation_id = ?",
        [evaluation_id]).fetchall()
    statements = sorted({sid for _u, sid in uses})
    if not statements:
        return {}
    clause, params = visible_clause(project_ids, evaluation_id)
    cols = ("statement_id", "pmcid", "section_xpath", "paragraph_index", "quote",
            "key_start", "key_end", "extraction_runs")
    papers: dict[str, list[dict]] = {}
    for row in conn.execute(
            f"SELECT {', '.join('i.' + c for c in cols)} FROM evidence_item i "
            f"WHERE i.statement_id IN ({', '.join('?' for _ in statements)}) AND {clause} "
            "ORDER BY i.created_at, i.id", [*statements, *params]).fetchall():
        d = dict(zip(cols, row))
        bucket = papers.setdefault(d.pop("statement_id"), [])
        if all(p["pmcid"] != d["pmcid"] for p in bucket):
            bucket.append(d)
    pmcids = sorted({p["pmcid"] for b in papers.values() for p in b})
    types = dict(conn.execute(
        f"SELECT pmcid, record_type FROM paper WHERE pmcid IN ({', '.join('?' for _ in pmcids)})",
        pmcids).fetchall()) if pmcids else {}
    for bucket in papers.values():
        for p in bucket:
            p["secondary"] = types.get(p["pmcid"]) in SECONDARY_RECORD_TYPES
    links = related(conn, statements, project_ids)
    return {uid: {"papers": papers.get(sid, []), "related": links.get(sid, []),
                  "independence": source_relations.summary(
                      conn, [p["pmcid"] for p in papers.get(sid, [])])}
            for uid, sid in uses}


def papers_for_uses(conn, use_ids: list[str],
                    project_ids: list[str] | None) -> dict[str, list[dict]]:
    """The papers behind each use, for a list that holds uses from many
    assessments: one row per paper the viewer may see, oldest first. A viewer
    always sees what they may see of a statement, whichever assessment shows it.
    ``{use id: [paper rows]}``; ``source_licence`` rides along so the caller can
    cut quotes the way a release does."""
    if not use_ids:
        return {}
    marks = ", ".join("?" for _ in use_ids)
    owner = dict(conn.execute(
        "SELECT u.id, COALESCE(s.merged_into, s.id) FROM statement_use u "
        f"JOIN statement s ON s.id = u.statement_id WHERE u.id IN ({marks})",
        list(use_ids)).fetchall())
    statements = sorted(set(owner.values()))
    if not statements:
        return {}
    clause, params = visible_clause(project_ids)
    cols = ("statement_id", "pmcid", "section_xpath", "paragraph_index", "quote",
            "key_start", "key_end", "source_licence")
    papers: dict[str, list[dict]] = {}
    for row in conn.execute(
            f"SELECT {', '.join('i.' + c for c in cols)} FROM evidence_item i "
            f"WHERE i.statement_id IN ({', '.join('?' for _ in statements)}) AND {clause} "
            "ORDER BY i.created_at, i.id", [*statements, *params]).fetchall():
        d = dict(zip(cols, row))
        bucket = papers.setdefault(d.pop("statement_id"), [])
        if all(p["pmcid"] != d["pmcid"] for p in bucket):
            bucket.append(d)
    types = {}
    pmcids = sorted({p["pmcid"] for b in papers.values() for p in b})
    if pmcids:
        types = dict(conn.execute(
            f"SELECT pmcid, record_type FROM paper WHERE pmcid IN ({', '.join('?' for _ in pmcids)})",
            pmcids).fetchall())
    for bucket in papers.values():
        for p in bucket:
            p["secondary"] = types.get(p["pmcid"]) in SECONDARY_RECORD_TYPES
    return {uid: papers.get(sid, []) for uid, sid in owner.items()}


def related(conn, statement_ids, project_ids: list[str] | None) -> dict[str, list[dict]]:
    """Statements linked as narrower, broader or conflict, from each side's view.
    Never counted anywhere; shown as 'related'. Only sides a viewer may see."""
    ids = sorted({s for s in statement_ids if s})
    if not ids:
        return {}
    marks = ", ".join("?" for _ in ids)
    rows = conn.execute(
        "SELECT l.kind, l.statement_id, i.statement_id FROM claim_links l "
        "JOIN evidence_item i ON i.id = l.item_id "
        "WHERE l.kind IN ('narrower','broader','conflict') AND l.undone_at IS NULL "
        f"AND (l.statement_id IN ({marks}) OR i.statement_id IN ({marks}))",
        ids + ids).fetchall()
    out: dict[str, list[dict]] = {}
    for kind, cand, own in rows:
        for mine, other, k in ((own, cand, kind), (cand, own, _FLIP.get(kind, kind))):
            other = _resolve(conn, other)
            if mine in ids and other != mine and visible_items(conn, other, project_ids):
                s = conn.execute("SELECT public_id, claim FROM statement WHERE id = ?",
                                 [other]).fetchone()
                entry = {"public_id": s[0], "claim": s[1], "kind": k}
                if entry not in out.setdefault(mine, []):
                    out[mine].append(entry)
    return out


def register_store_migrations() -> None:
    from backend.store import catalogue_map as cmap
    from backend.store.db import register_migration

    def _apply(conn) -> None:
        conn.execute(LINKS_DDL)
        for stmt in _INDEXES:
            conn.execute(stmt)
        # A database that applied migration 40 before the column existed.
        conn.execute("ALTER TABLE statement ADD COLUMN IF NOT EXISTS merged_into VARCHAR")

    register_migration(
        41, "claim_links, claim_judgement, statement_embedding, statement.merged_into: "
            "one claim, many papers (statement engine P7)",
        _apply, dbs=(cmap.STATEMENTS,))


register_store_migrations()
