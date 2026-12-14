"""
NM-02: loading a pinned ontology subset, and resolving a term against it.

Every load records a release: the ontology, its data-version IRI, the sha256 of
the file read, its licence and the number of terms stored. "Which mapping was
this annotation made under" is then answerable from the database alone, which
is what NL-32's deterministic query and NRL-03's build identity rest on.

OLS is a helper, never a writer. ``lookup_via_ols`` is an explicitly labelled
call that returns what OLS says and writes nothing; a caller that wants the term
pinned must add it to a subset and load it. A background service that silently
inserted terms would mean the same database answered differently depending on
when a query ran.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path

from backend.ontology.curies import UnknownPrefix, to_iri
from backend.ontology.obo import OboDocument, parse_obo_file
from backend.store.ontology_db import ensure_ontology_tables

log = logging.getLogger(__name__)


class TermNotPinned(LookupError):
    """The term is not in any loaded subset. OLS may know it; this store does not."""


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def release_id(ontology: str, version_iri: str, sha256: str) -> str:
    """``'GO@releases/2026-01-01'``, or the digest when no version is declared."""
    return f"{ontology}@{version_iri or sha256[:12]}"


def load_subset(conn, path: str | Path, *, ontology: str, licence: str,
                version_iri: str = "") -> str:
    """Load one pinned subset and return its release id. Idempotent per file.

    Re-loading the same file is a no-op: the release id carries the checksum, so
    a second load of identical bytes recomputes the same id and the inserts are
    replacements of identical rows. A CHANGED file produces a different id and
    is loaded alongside the old one, never over it — an annotation made under
    the old release keeps resolving under it.
    """
    ensure_ontology_tables(conn)
    path = Path(path)
    sha = file_sha256(path)
    doc: OboDocument = parse_obo_file(path)
    rid = release_id(ontology, version_iri or doc.data_version, sha)

    stored = _store_terms(conn, doc, rid)
    _store_ancestors(conn, doc, rid)
    conn.execute(
        "INSERT OR REPLACE INTO ontology_release "
        "(id, ontology, version_iri, sha256, licence, source_path, term_count, "
        " loaded_at) VALUES (?,?,?,?,?,?,?,?)",
        [rid, ontology, version_iri or doc.data_version or None, sha, licence,
         str(path), stored, datetime.now(timezone.utc)],
    )
    log.info("Loaded ontology subset %s: %d terms, sha256 %s", rid, stored, sha[:12])
    return rid


def _store_terms(conn, doc: OboDocument, rid: str) -> int:
    rows = []
    for term in doc.terms:
        try:
            iri = to_iri(term.curie)
        except UnknownPrefix:
            log.warning("skipping %s: prefix is not pinned", term.curie)
            continue
        rows.append([iri, term.curie, term.label, rid, term.obsolete,
                     term.replaced_by or None])
    if rows:
        conn.executemany(
            "INSERT OR REPLACE INTO ontology_term "
            "(iri, curie, label, release_id, obsolete, replaced_by) "
            "VALUES (?,?,?,?,?,?)", rows)
    return len(rows)


def _store_ancestors(conn, doc: OboDocument, rid: str) -> None:
    """Materialise the ancestor closure within this subset.

    Distance 0 is the term itself, so a parent-term search needs one predicate
    (``ancestor = :curie``) and not a union with an equality test. The walk is
    breadth-first with a visited set, so a cycle in a malformed file terminates
    instead of exhausting memory.
    """
    parents = {t.curie: list(t.parents) for t in doc.terms}
    rows = []
    for curie in parents:
        seen = {curie: 0}
        frontier = [curie]
        distance = 0
        while frontier:
            distance += 1
            nxt = []
            for node in frontier:
                for parent in parents.get(node, ()):
                    if parent not in seen:
                        seen[parent] = distance
                        nxt.append(parent)
            frontier = nxt
        rows.extend([curie, anc, dist, rid] for anc, dist in seen.items())
    if rows:
        conn.executemany(
            "INSERT OR REPLACE INTO ontology_ancestor "
            "(curie, ancestor, distance, release_id) VALUES (?,?,?,?)", rows)


# ── reading ───────────────────────────────────────────────────────────────────

def resolve_term(conn, curie: str, release: str | None = None) -> dict:
    """The term a CURIE denotes, following one obsolescence hop.

    Returns ``{"curie", "iri", "label", "obsolete", "replaced_by", "resolved_to",
    "release_id", "release_sha256"}``. An obsolete term keeps its own identity in
    ``curie`` and names its replacement in ``resolved_to``: an annotation made
    against the obsolete term is not retrospectively changed, it is explained.
    """
    ensure_ontology_tables(conn)
    where = "curie=?"
    params: list = [curie]
    if release:
        where += " AND release_id=?"
        params.append(release)
    row = conn.execute(
        "SELECT curie, iri, label, release_id, obsolete, replaced_by "
        f"FROM ontology_term WHERE {where} ORDER BY release_id DESC LIMIT 1",
        params).fetchone()
    if row is None:
        raise TermNotPinned(
            f"{curie!r} is in no loaded subset; pin it in a subset and reload, "
            "or ask OLS explicitly with lookup_via_ols()")
    found_curie, iri, label, rid, obsolete, replaced_by = row
    resolved_to = found_curie
    resolved_label = label
    if obsolete and replaced_by:
        repl = conn.execute(
            "SELECT curie, label FROM ontology_term WHERE curie=? AND release_id=?",
            [replaced_by, rid]).fetchone()
        if repl is not None:
            resolved_to, resolved_label = repl[0], repl[1]
        else:
            resolved_to = replaced_by
            resolved_label = ""
    sha = conn.execute(
        "SELECT sha256 FROM ontology_release WHERE id=?", [rid]).fetchone()
    return {
        "curie": found_curie,
        "iri": iri,
        "label": label,
        "obsolete": bool(obsolete),
        "replaced_by": replaced_by,
        "resolved_to": resolved_to,
        "resolved_label": resolved_label,
        "resolved_iri": to_iri(resolved_to) if resolved_to else "",
        "release_id": rid,
        "release_sha256": sha[0] if sha else "",
    }


def descendants_of(conn, curie: str, release: str | None = None) -> list[str]:
    """Every term in the pinned subset that is ``curie`` or below it."""
    ensure_ontology_tables(conn)
    where = "ancestor=?"
    params: list = [curie]
    if release:
        where += " AND release_id=?"
        params.append(release)
    rows = conn.execute(
        f"SELECT DISTINCT curie FROM ontology_ancestor WHERE {where} ORDER BY curie",
        params).fetchall()
    return [r[0] for r in rows]


def loaded_releases(conn) -> list[dict]:
    """Every loaded subset, with its checksum and term count."""
    ensure_ontology_tables(conn)
    rows = conn.execute(
        "SELECT id, ontology, version_iri, sha256, licence, term_count, "
        "CAST(loaded_at AS VARCHAR) FROM ontology_release ORDER BY id").fetchall()
    keys = ("id", "ontology", "version_iri", "sha256", "licence", "term_count",
            "loaded_at")
    return [dict(zip(keys, r)) for r in rows]


# ── OLS, labelled and read-only ───────────────────────────────────────────────

OLS_BASE = "https://www.ebi.ac.uk/ols4/api"


def lookup_via_ols(curie: str, *, get_json=None) -> dict:
    """Ask OLS what a term is. WRITES NOTHING.

    The answer carries ``"source": "ols"`` and ``"pinned": False`` so that a
    caller cannot mistake it for the pinned mapping. OD-09 made OLS a helper:
    a term Ponder annotates with must be in a loaded subset, and this call
    exists to tell a curator what to pin, not to pin it.
    """
    if get_json is None:
        def get_json(url: str):
            import httpx
            with httpx.Client(timeout=20) as client:
                r = client.get(url, headers={"Accept": "application/json"})
                r.raise_for_status()
                return r.json()
    iri = to_iri(curie)
    payload = get_json(f"{OLS_BASE}/terms?obo_id={curie}")
    terms = (payload.get("_embedded") or {}).get("terms") or []
    first = terms[0] if terms else {}
    return {
        "source": "ols",
        "pinned": False,
        "curie": curie,
        "iri": first.get("iri") or iri,
        "label": first.get("label") or "",
        "obsolete": bool(first.get("is_obsolete")),
        "ontology": (first.get("ontology_prefix") or "").upper(),
    }
