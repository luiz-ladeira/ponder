"""The ``paper`` table: study design, assigned once per paper (statement engine P4).

One row per paper, shared by every project, held in the statements file. The
design is three closed coded fields (``record_type``, ``system``, ``design``), the
exact Methods or abstract sentence that justifies them, and a status that says how
far to trust them:

* ``auto``       the metadata and the model agree;
* ``disputed``   metadata is specific and the model differs;
* ``unverified`` the quote failed or the model said it could not tell;
* ``confirmed``  a person checked it (``design_by`` holds their user id).

``design_by`` is a user id or NULL. An automatic assignment leaves it NULL so that
the cross-file user-id check never meets a label. Nothing here reads a PDF and
nothing computes a quality score.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.vocab import notations

PAPER_DDL = """
-- Statement engine P4. Study design of one paper, assigned once and shared by every
-- project. Owning file: statements.
CREATE TABLE IF NOT EXISTS paper (
    pmcid             VARCHAR PRIMARY KEY,
    pmid              VARCHAR,
    doi               VARCHAR,
    record_type       VARCHAR NOT NULL DEFAULT 'OTH',
    system            VARCHAR,
    design            VARCHAR,
    design_status     VARCHAR NOT NULL DEFAULT 'unverified',
    design_by         VARCHAR,          -- a user id, or NULL when assigned automatically
    design_quote      VARCHAR,
    design_paragraph  INTEGER,
    checked_at        TIMESTAMPTZ
);
"""

STATUSES = ("auto", "confirmed", "disputed", "unverified")
REVIEW_STATUSES = ("disputed", "unverified")
FIELDS = ("record_type", "system", "design")
_VOCAB = {"record_type": "record_type", "system": "paper_system",
          "design": "paper_design"}

_COLUMNS = ("pmcid", "pmid", "doi", "record_type", "system", "design",
            "design_status", "design_by", "design_quote", "design_paragraph",
            "checked_at")


#: The SELECT list. The timestamp is read as text, as elsewhere in the store.
_SELECT = ", ".join("CAST(checked_at AS VARCHAR)" if c == "checked_at" else c
                    for c in _COLUMNS)


def field_problem(field: str, value: str | None) -> str | None:
    """Why ``value`` is not allowed in ``field``, or None. NULL is allowed for
    ``system`` and ``design`` (not applicable); ``record_type`` is always set."""
    if value is None:
        return None if field != "record_type" else "record_type is required"
    if value not in notations(_VOCAB[field]):
        return f"{value!r} is not a {field} code"
    return None


def _row(raw: tuple) -> dict:
    out = dict(zip(_COLUMNS, raw))
    return out


def get_paper(conn, pmcid: str) -> dict | None:
    row = conn.execute(
        f"SELECT {_SELECT} FROM paper WHERE pmcid = ?", [pmcid]).fetchone()
    return _row(row) if row else None


def save_paper(conn, paper: dict) -> None:
    """Insert or replace one paper. A closed field refuses a code outside its
    vocabulary, and a confirmed row is never overwritten by an automatic one."""
    for f in FIELDS:
        problem = field_problem(f, paper.get(f))
        if problem:
            raise ValueError(problem)
    if paper.get("design_status") not in STATUSES:
        raise ValueError(f"design_status must be one of {STATUSES}")
    old = get_paper(conn, paper["pmcid"])
    if old and old["design_status"] == "confirmed" and paper["design_status"] != "confirmed":
        return
    values = [paper.get(c) for c in _COLUMNS]
    values[_COLUMNS.index("checked_at")] = paper.get("checked_at") or datetime.now(timezone.utc)
    conn.execute(
        f"INSERT OR REPLACE INTO paper ({', '.join(_COLUMNS)}) "
        f"VALUES ({', '.join('?' for _ in _COLUMNS)})", values)


def list_for_review(conn) -> list[dict]:
    """Disputed and unverified papers, disputed first."""
    rows = conn.execute(
        f"SELECT {_SELECT} FROM paper WHERE design_status IN (?, ?) "
        "ORDER BY design_status, pmcid", list(REVIEW_STATUSES)).fetchall()
    return [_row(r) for r in rows]


def confirm_paper(conn, pmcid: str, user_id: str, *, record_type: str | None = None,
                  system: str | None = None, design: str | None = None,
                  change: frozenset[str] = frozenset()) -> dict:
    """One click: mark the paper ``confirmed`` by ``user_id``, optionally with
    corrected fields. ``change`` names the fields the caller supplied (so a
    correction to NULL is possible). Raises LookupError when the paper is unknown
    and ValueError for a code outside the vocabulary."""
    paper = get_paper(conn, pmcid)
    if paper is None:
        raise LookupError(pmcid)
    supplied = {"record_type": record_type, "system": system, "design": design}
    for f in change:
        paper[f] = supplied[f]
    paper["design_status"] = "confirmed"
    paper["design_by"] = user_id
    paper["checked_at"] = None
    save_paper(conn, paper)
    return get_paper(conn, pmcid)


def _apply_migration_39(conn) -> None:
    conn.execute(PAPER_DDL)


def register_store_migrations() -> None:
    from backend.store import catalogue_map as cmap
    from backend.store.db import register_migration

    register_migration(39, "paper: study design, assigned once per paper (statement engine P4)",
                       _apply_migration_39, dbs=(cmap.STATEMENTS,))


register_store_migrations()
