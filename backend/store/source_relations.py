"""Why two papers behind one statement may not be independent (statement engine P8).

One table in the statements file (migration 43), ``source_relations``: one row per
pair of papers and kind of relation, written once and kept (a pair is fetched once).

Kinds, all read from Europe PMC only (see ``backend.retrieval.relations``):

* ``cites``         paper A lists paper B in its reference list.
* ``preprint_of``   A is the preprint of B (or the other way round; stored A to B).
* ``same_dataset``  A and B name the same accession in the same database.
* ``same_group``    the last author and the affiliation of that author match.
* ``none``          the pair was looked at and nothing was found. It is a cache
                    marker so that a pair without a relation is not fetched again;
                    it is never an edge.

The relations are shown, never folded into a rating. ``summary`` joins the papers of
one statement into independent groups by union-find over the edges.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

log = logging.getLogger(__name__)

DDL = """
-- Statement engine P8. Why two papers behind one statement may not be independent. Owning file: statements.
CREATE TABLE IF NOT EXISTS source_relations (
    pmcid_a     VARCHAR NOT NULL,    -- the first paper (the citing or preprint paper for those kinds)
    pmcid_b     VARCHAR NOT NULL,    -- the second paper
    kind        VARCHAR NOT NULL,    -- cites, preprint_of, same_dataset, same_group, or none (looked at, nothing found)
    evidence    VARCHAR,             -- a short plain reason, for example the shared accession
    source      VARCHAR NOT NULL,    -- where the fact came from: europepmc
    fetched_at  TIMESTAMPTZ NOT NULL, -- when the pair was fetched
    PRIMARY KEY (pmcid_a, pmcid_b, kind)
);
"""

KINDS = ("cites", "preprint_of", "same_dataset", "same_group")
#: Cache marker for a pair that was looked at and has no relation.
NONE = "none"
SOURCE = "europepmc"


def _now():
    return datetime.now(timezone.utc)


def _order(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a <= b else (b, a)


def checked(conn, a: str, b: str) -> bool:
    """Whether the pair has been fetched already, in either order."""
    return conn.execute(
        "SELECT 1 FROM source_relations WHERE (pmcid_a = ? AND pmcid_b = ?) "
        "OR (pmcid_a = ? AND pmcid_b = ?) LIMIT 1", [a, b, b, a]).fetchone() is not None


def save_pair(conn, a: str, b: str, edges: list[dict]) -> None:
    """Store what a fetch found for one pair; no edge stores the ``none`` marker.

    An edge is ``{"a", "b", "kind", "evidence"}`` with ``a``/``b`` in the direction
    the kind needs (citing to cited, preprint to published). Symmetric kinds are
    stored in sorted order so one pair has one row per kind.
    """
    rows = []
    for e in edges:
        a2, b2 = (e["a"], e["b"]) if e["kind"] in ("cites", "preprint_of") \
            else _order(e["a"], e["b"])
        rows.append((a2, b2, e["kind"], (e.get("evidence") or "")[:200]))
    if not rows:
        rows = [(*_order(a, b), NONE, None)]
    now = _now()
    for a2, b2, kind, evidence in rows:
        conn.execute(
            "INSERT OR REPLACE INTO source_relations "
            "(pmcid_a, pmcid_b, kind, evidence, source, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
            [a2, b2, kind, evidence, SOURCE, now])


def ensure_pairs(conn, new: str, others, *, fetch=None) -> int:
    """Fetch the relations between ``new`` and each paper in ``others`` that has no
    stored answer yet. Returns the number of pairs fetched.

    ``fetch(conn, a, b)`` returns the edges of one pair; it defaults to the Europe
    PMC reader. A pair whose fetch fails stores nothing, so a later call tries again.
    """
    if fetch is None:
        from backend.retrieval import relations
        fetch = relations.make_fetcher()
    done = 0
    for other in sorted({o for o in others if o and o != new}):
        if checked(conn, new, other):
            continue
        try:
            edges = fetch(new, other)
        except Exception as exc:   # noqa: BLE001 - a relation is an extra; never fail matching
            log.warning("relations for %s and %s not fetched: %s", new, other, exc)
            continue
        save_pair(conn, new, other, edges)
        done += 1
    return done


def groups(pmcids, edges) -> list[list[str]]:
    """Independent groups by union-find: papers joined by any edge are one group."""
    parent = {p: p for p in pmcids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for e in edges:
        if e["a"] in parent and e["b"] in parent:
            parent[find(e["a"])] = find(e["b"])
    out: dict[str, list[str]] = {}
    for p in pmcids:
        out.setdefault(find(p), []).append(p)
    return list(out.values())


def summary(conn, pmcids) -> dict | None:
    """The independence summary of the papers behind one statement, or None for
    fewer than two. ``{n_papers, n_independent_groups, groups, edges}``; each edge is
    ``{a, b, kind, evidence}``. A paper whose pair was never fetched counts as
    independent of the others."""
    papers = list(dict.fromkeys(pmcids))
    if len(papers) < 2:
        return None
    marks = ", ".join("?" for _ in papers)
    rows = conn.execute(
        "SELECT pmcid_a, pmcid_b, kind, evidence FROM source_relations "
        f"WHERE kind <> ? AND pmcid_a IN ({marks}) AND pmcid_b IN ({marks}) "
        "ORDER BY pmcid_a, pmcid_b, kind", [NONE, *papers, *papers]).fetchall()
    edges = [{"a": a, "b": b, "kind": k, "evidence": ev} for a, b, k, ev in rows]
    grouped = groups(papers, edges)
    return {"n_papers": len(papers), "n_independent_groups": len(grouped),
            "groups": grouped, "edges": edges}


def register_store_migrations() -> None:
    from backend.store import catalogue_map as cmap
    from backend.store.db import register_migration

    def _apply(conn) -> None:
        conn.execute(DDL)

    register_migration(
        43, "source_relations: why papers behind one statement may not be independent "
            "(statement engine P8)",
        _apply, dbs=(cmap.STATEMENTS,))


register_store_migrations()
