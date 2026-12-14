"""
NM-12 to NM-14: writing, reusing and curating method rows.

One rule governs every function here: a method is a row, and everything else
about it is a link or a state change on that row. A method reused in a second
key event gains a link; a method approved for sharing gains a curator and a
timestamp. Nothing is copied, so a correction is one edit and a shared row says
who decided it could be shared.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from backend.catalogue.method_ids import allocate_method_id, new_method_id
from backend.store.catalogue_db import ensure_catalogue_tables

log = logging.getLogger(__name__)

#: NM-14. A row leaves the instance in exactly one of these states.
SHARE_STATES: tuple[str, ...] = ("draft", "approved", "rejected")

#: The one state in which a row is shared through the bank.
SHARED_STATE = "approved"

_METHOD_COLUMNS = (
    "id", "public_id", "title", "description", "method_kind", "endpoint",
    "test_system", "source_pmcid", "source_pmid", "source_doi", "quote",
    "paragraph_id", "jats_sha256", "prompt_id", "prompt_sha256", "model",
    "run_id", "share_state", "curated_by", "curation_note",
)

_LINK_COLUMNS = (
    "method_id", "ke_id", "relation", "quote", "paragraph_id", "source_pmcid",
    "confidence", "linked_by",
)


class UncuratedShare(PermissionError):
    """A row was asked to be shared before a human curated it (NM-14)."""


class MissingProvenance(ValueError):
    """A method row without the provenance NM-11 requires."""


def _require_provenance(row: dict) -> None:
    """A method with no paper and no span is an assertion, and is refused.

    This is the catalogue's half of Ponder's standing constraint that no quote
    exists without a span. A method row IS a quote about a paper's methods
    section, so the same rule applies to it.
    """
    missing = [field for field in ("quote", "paragraph_id") if not (row.get(field) or "").strip()]
    # 7F addition (NM-06): a method may also rest on a source that is not a
    # paper. A structuring proposed from the AOP-Wiki's own
    # measurement-methodology text has a snapshot and a character range, not a
    # PMCID, and refusing it would mean the wiki's own text is the one source
    # the catalogue cannot cite. ``source_id`` names a row in
    # ``source_record`` (NF-04), which carries the licence and the checksum.
    if not any((row.get(f) or "").strip()
               for f in ("source_pmcid", "source_pmid", "source_doi", "source_id")):
        missing.append("source_pmcid/source_pmid/source_doi/source_id")
    if missing:
        raise MissingProvenance(
            f"method {row.get('title', '')!r} is missing {', '.join(missing)}; "
            "a method row carries the paper and the span it was read from")


def add_method(conn, row: dict) -> dict:
    """Insert one extracted method and mint its identifier (NM-11, NM-13).

    Returns the stored row, including the ``id`` and ``public_id`` assigned.
    Enters in ``draft``: NM-14 requires a human before it is shared, and a
    default of ``approved`` would make the curation step optional in practice.
    """
    ensure_catalogue_tables(conn)
    _require_provenance(row)
    method_id = row.get("id") or new_method_id()
    kind = row.get("method_kind") or "other"
    public_id = row.get("public_id") or allocate_method_id(conn, kind)
    stored = {
        "id": method_id,
        "public_id": public_id,
        "title": (row.get("title") or "").strip(),
        "description": (row.get("description") or "").strip(),
        "method_kind": kind,
        "endpoint": (row.get("endpoint") or "").strip(),
        "test_system": (row.get("test_system") or "").strip(),
        "source_pmcid": row.get("source_pmcid") or None,
        "source_pmid": row.get("source_pmid") or None,
        "source_doi": row.get("source_doi") or None,
        "quote": (row.get("quote") or "").strip(),
        "paragraph_id": (row.get("paragraph_id") or "").strip(),
        "jats_sha256": (row.get("jats_sha256") or "").strip(),
        "prompt_id": (row.get("prompt_id") or "").strip(),
        "prompt_sha256": (row.get("prompt_sha256") or "").strip(),
        "model": (row.get("model") or "").strip(),
        "run_id": (row.get("run_id") or "").strip(),
        "share_state": "draft",
        "curated_by": None,
        "curation_note": "",
    }
    conn.execute(
        "INSERT INTO catalogue_method "
        "(id, public_id, title, description, method_kind, endpoint, test_system, "
        " source_pmcid, source_pmid, source_doi, quote, paragraph_id, jats_sha256, "
        " prompt_id, prompt_sha256, model, run_id, extracted_at, share_state, "
        " curated_by, curated_at, curation_note) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [stored[c] for c in _METHOD_COLUMNS[:17]]
        + [datetime.now(timezone.utc), "draft", None, None, ""],
    )
    return stored


def link_method_to_ke(conn, method_id: str, ke_id: str, *,
                      relation: str = "measures", quote: str = "",
                      paragraph_id: str = "", source_pmcid: str | None = None,
                      confidence: str = "", linked_by: str = "") -> None:
    """Record that a method applies to a key event (NM-12). Idempotent.

    The method is NOT copied. A second key event measured by the same assay adds
    a row here, so a later correction to the method reaches both, and "which key
    events does this assay measure" is a query rather than a comparison of
    near-duplicate rows.
    """
    ensure_catalogue_tables(conn)
    conn.execute(
        "INSERT OR REPLACE INTO method_ke_link "
        "(method_id, ke_id, relation, quote, paragraph_id, source_pmcid, "
        " confidence, linked_at, linked_by) VALUES (?,?,?,?,?,?,?,?,?)",
        [method_id, str(ke_id), relation, quote, paragraph_id, source_pmcid,
         confidence, datetime.now(timezone.utc), linked_by],
    )


def curate(conn, method_id: str, *, decision: str, curator_id: str,
           note: str = "") -> dict:
    """The human step before a row is shared (NM-14).

    ``decision`` is ``'approved'`` or ``'rejected'``. The curator and the moment
    are recorded, so a shared row always names the person who decided it could
    be shared. A decision with no curator is refused: an unattributed approval
    is indistinguishable from none.
    """
    ensure_catalogue_tables(conn)
    if decision not in ("approved", "rejected"):
        raise ValueError(
            f"curation decision must be 'approved' or 'rejected', not {decision!r}")
    if not (curator_id or "").strip():
        raise ValueError("a curation decision must name the curator who made it")
    conn.execute(
        "UPDATE catalogue_method SET share_state=?, curated_by=?, curated_at=?, "
        "curation_note=? WHERE id=?",
        [decision, curator_id, datetime.now(timezone.utc), note, method_id])
    return get_method(conn, method_id)


def assert_shareable(conn, method_id: str) -> dict:
    """The row, if a human approved it. Raises ``UncuratedShare`` otherwise.

    Called at the point of sharing rather than at the point of writing: a draft
    is a perfectly good row to hold, and the constraint is on what leaves.
    """
    row = get_method(conn, method_id)
    if row is None:
        raise UncuratedShare(f"no method {method_id!r} to share")
    if row["share_state"] != SHARED_STATE:
        raise UncuratedShare(
            f"method {row['public_id']} is {row['share_state']}, not {SHARED_STATE}; "
            "a human curation step comes before a row is shared (NM-14)")
    return row


def get_method(conn, method_id: str) -> dict | None:
    """One method row, or ``None``.

    Columns are named explicitly: ``SELECT *`` on a table with a ``TIMESTAMPTZ``
    column fails on DuckDB 2.0 without ``pytz``, which this project does not
    declare, and a columnar engine reads only the columns asked for.
    """
    ensure_catalogue_tables(conn)
    cols = list(_METHOD_COLUMNS) + ["CAST(extracted_at AS VARCHAR)",
                                    "CAST(curated_at AS VARCHAR)"]
    row = conn.execute(
        f"SELECT {', '.join(cols)} FROM catalogue_method WHERE id=?",
        [method_id]).fetchone()
    if row is None:
        return None
    keys = list(_METHOD_COLUMNS) + ["extracted_at", "curated_at"]
    return dict(zip(keys, row))


def methods_for_ke(conn, ke_id: str, *, shared_only: bool = False) -> list[dict]:
    """Every method linked to one key event, newest first."""
    ensure_catalogue_tables(conn)
    cols = ", ".join(f"m.{c}" for c in _METHOD_COLUMNS)
    where = "l.ke_id=?"
    params: list = [str(ke_id)]
    if shared_only:
        where += " AND m.share_state=?"
        params.append(SHARED_STATE)
    rows = conn.execute(
        f"SELECT {cols}, l.relation, l.confidence FROM catalogue_method m "
        f"JOIN method_ke_link l ON l.method_id = m.id WHERE {where} "
        "ORDER BY m.public_id", params).fetchall()
    keys = list(_METHOD_COLUMNS) + ["relation", "confidence"]
    return [dict(zip(keys, r)) for r in rows]


def key_events_for_method(conn, method_id: str) -> list[str]:
    """Every key event one method is linked to. The reuse, read back (NM-12)."""
    ensure_catalogue_tables(conn)
    rows = conn.execute(
        "SELECT DISTINCT ke_id FROM method_ke_link WHERE method_id=? ORDER BY ke_id",
        [method_id]).fetchall()
    return [r[0] for r in rows]


def reuse_census(conn) -> dict:
    """How much the catalogue reuses: methods, links, and methods used more than once."""
    ensure_catalogue_tables(conn)
    methods = conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0]
    links = conn.execute("SELECT COUNT(*) FROM method_ke_link").fetchone()[0]
    reused = conn.execute(
        "SELECT COUNT(*) FROM (SELECT method_id FROM method_ke_link "
        "GROUP BY method_id HAVING COUNT(DISTINCT ke_id) > 1)").fetchone()[0]
    return {"methods": methods, "links": links, "reused_methods": reused}
