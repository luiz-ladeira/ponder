"""
NF-04: the shared source and citation register, and 7F's ``source`` entity.

Every source Ponder cites gets one row in ``source_record``: a mined paper, an
AOP-Wiki snapshot, an ontology release, a pinned seed dataset, a test guideline
document. The 7F catalogue needs a ``source`` entity and NF-04 needs a citation
register; they are the same table, because two tables would let a paper's
licence be recorded in one and missing from the other.

The rule the register exists to enforce: **a licence is never inferred.** A row
carries either a licence statement with the place that statement came from, or
the literal value ``unknown``. ``unknown`` is an answer — "nobody has
established this" — and it is not the same as leaving the column empty, which
reads as "no licence applies".
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from backend.store.methods_db import ensure_methods_tables

#: The kinds a source may be. Closed, because an export decides how to cite a
#: source from this value.
SOURCE_KINDS: tuple[str, ...] = (
    "article", "snapshot", "ontology", "dataset", "guideline", "web",
)

#: The value written when no licence has been established. Spelled out so that
#: a query for "sources with no licence" is a comparison, not a NULL test.
UNKNOWN_LICENCE = "unknown"

_COLUMNS = (
    "id", "public_id", "kind", "title", "pmcid", "pmid", "doi", "url",
    "licence", "licence_source", "access_date", "checksum", "version",
    "attribution",
)


class UnknownSourceKind(ValueError):
    """A source was registered under a kind the register does not define."""


def _natural_key(row: dict) -> str:
    """The identity of a source, for the idempotence of registration.

    A source is the same source when it is the same document, whatever order
    the fields arrive in. PMCID first because that is what the corpus is keyed
    on; then PMID, DOI, URL, and finally the title with its version.
    """
    for field in ("pmcid", "pmid", "doi", "url"):
        value = (row.get(field) or "").strip()
        if value:
            return f"{field}:{value.lower()}"
    return "title:{}|{}".format(
        (row.get("title") or "").strip().lower(), (row.get("version") or "").strip())


def register_source(conn, row: dict) -> dict:
    """Register one source, or return the row already registered for it.

    Idempotent on the natural key, so a paper cited by three evaluations is one
    row with one licence. A later call may FILL a field that was empty, and may
    not silently change one that was not: a licence that disagrees with the one
    on record is a curation question, and it is returned in ``conflicts``
    instead of being overwritten.
    """
    ensure_methods_tables(conn)
    kind = (row.get("kind") or "").strip()
    if kind not in SOURCE_KINDS:
        raise UnknownSourceKind(
            f"{kind!r} is not a source kind; one of {', '.join(SOURCE_KINDS)}")
    key = _natural_key(row)
    existing = _find_by_key(conn, key)
    if existing is not None:
        return _fill(conn, existing, row)
    stored = {
        "id": row.get("id") or str(uuid.uuid4()),
        "public_id": row.get("public_id"),
        "kind": kind,
        "title": (row.get("title") or "").strip(),
        "pmcid": (row.get("pmcid") or "").strip() or None,
        "pmid": (row.get("pmid") or "").strip() or None,
        "doi": (row.get("doi") or "").strip() or None,
        "url": (row.get("url") or "").strip() or None,
        "licence": (row.get("licence") or "").strip() or UNKNOWN_LICENCE,
        "licence_source": (row.get("licence_source") or "").strip(),
        "access_date": (row.get("access_date") or "").strip(),
        "checksum": (row.get("checksum") or "").strip() or None,
        "version": (row.get("version") or "").strip(),
        "attribution": (row.get("attribution") or "").strip(),
    }
    conn.execute(
        "INSERT INTO source_record ({}) VALUES ({}, ?)".format(
            ", ".join(_COLUMNS) + ", registered_at",
            ", ".join("?" for _ in _COLUMNS)),
        [stored[c] for c in _COLUMNS] + [datetime.now(timezone.utc)])
    stored["conflicts"] = {}
    return stored


def _find_by_key(conn, key: str) -> dict | None:
    for row in all_sources(conn):
        if _natural_key(row) == key:
            return row
    return None


def _fill(conn, existing: dict, incoming: dict) -> dict:
    """Fill empty fields of a registered source; report disagreements."""
    conflicts: dict[str, tuple[str, str]] = {}
    updates: dict[str, str] = {}
    for field in ("title", "licence_source", "access_date", "version", "attribution",
                  "pmcid", "pmid", "doi", "url", "checksum"):
        new = (incoming.get(field) or "").strip()
        old = (existing.get(field) or "")
        if new and not old:
            updates[field] = new
        elif new and old and new != old:
            conflicts[field] = (old, new)
    new_licence = (incoming.get("licence") or "").strip()
    if new_licence and existing["licence"] == UNKNOWN_LICENCE:
        updates["licence"] = new_licence
    elif new_licence and new_licence != existing["licence"]:
        conflicts["licence"] = (existing["licence"], new_licence)
    for field, value in updates.items():
        conn.execute(f"UPDATE source_record SET {field}=? WHERE id=?",
                     [value, existing["id"]])
        existing[field] = value
    existing["conflicts"] = conflicts
    return existing


def get_source(conn, source_id: str) -> dict | None:
    ensure_methods_tables(conn)
    row = conn.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM source_record WHERE id=?",
        [source_id]).fetchone()
    return dict(zip(_COLUMNS, row)) if row else None


def all_sources(conn) -> list[dict]:
    ensure_methods_tables(conn)
    rows = conn.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM source_record ORDER BY kind, title").fetchall()
    return [dict(zip(_COLUMNS, r)) for r in rows]


def source_for_pmcid(conn, pmcid: str) -> dict | None:
    ensure_methods_tables(conn)
    row = conn.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM source_record WHERE pmcid=?",
        [pmcid]).fetchone()
    return dict(zip(_COLUMNS, row)) if row else None


def register_corpus_manifest(conn, rows: list[dict], *,
                             licence_lookup=None) -> dict:
    """Map an evaluation's ``corpus_manifest`` rows into the register (NF-04).

    ``corpus_manifest`` records which papers a run read and the digest of the
    body it chunked; it has no licence column, which is the gap this closes.
    ``licence_lookup`` is injected rather than called from here: the register is
    a store, the licence is a fact about a publisher's record, and a store that
    reaches the network cannot be tested offline. With no lookup every mapped
    row is registered as ``unknown``, which is the honest default.
    """
    registered, unknown = 0, 0
    for row in rows:
        pmcid = (row.get("pmcid") or "").strip()
        pmid = (row.get("pmid") or "").strip()
        doi = (row.get("doi") or "").strip()
        if not (pmcid or pmid or doi):
            continue
        licence, licence_source = UNKNOWN_LICENCE, ""
        if licence_lookup is not None:
            found = licence_lookup(row) or {}
            licence = (found.get("licence") or "").strip() or UNKNOWN_LICENCE
            licence_source = (found.get("licence_source") or "").strip()
        if licence == UNKNOWN_LICENCE:
            unknown += 1
        register_source(conn, {
            "kind": "article",
            "title": (row.get("title") or "").strip(),
            "pmcid": pmcid, "pmid": pmid, "doi": doi,
            "licence": licence, "licence_source": licence_source,
            "access_date": (row.get("fetched_at") or "")[:10],
            "checksum": (row.get("jats_sha256") or ""),
        })
        registered += 1
    return {"registered": registered, "unknown_licence": unknown}


def register_article_metadata(conn, meta, *, licence: str = "",
                              licence_source: str = "", access_date: str = "") -> dict:
    """Map one ``backend.retrieval.epmc.ArticleMetadata`` into the register."""
    return register_source(conn, {
        "kind": "article",
        "title": getattr(meta, "title", "") or "",
        "pmcid": getattr(meta, "pmcid", "") or "",
        "pmid": getattr(meta, "pmid", "") or "",
        "doi": getattr(meta, "doi", "") or "",
        "licence": licence, "licence_source": licence_source,
        "access_date": access_date,
    })


def licence_audit(conn, cited_pmcids: list[str] | None = None) -> dict:
    """NF-04's acceptance, as a report.

    Returns the cited PMCIDs that have no row at all (``unregistered``) and the
    ones registered with ``unknown`` (``unknown_licence``). The second list is
    not a failure: an explicit unknown is what the task asks for. The first is,
    because a citation with no register row has had no licence question asked
    about it.
    """
    ensure_methods_tables(conn)
    registered = {r["pmcid"]: r for r in all_sources(conn) if r["pmcid"]}
    cited = list(cited_pmcids) if cited_pmcids is not None else list(registered)
    unregistered = sorted(p for p in cited if p not in registered)
    unknown = sorted(p for p in cited
                     if p in registered and registered[p]["licence"] == UNKNOWN_LICENCE)
    stated = sorted(p for p in cited
                    if p in registered and registered[p]["licence"] != UNKNOWN_LICENCE)
    return {
        "cited": sorted(cited),
        "unregistered": unregistered,
        "unknown_licence": unknown,
        "licence_stated": stated,
        "passes": not unregistered,
    }
