"""
Catalogue phase 3: a reviewer accepts, edits or rejects a proposed method.

A method extracted from a paper is a draft until a named person decides. The
decision is made inside a project and touches only the links to the key events
that project assessed:

* **accept** approves the row, confirms the project's links, and gives the row
  ``ponder_curated`` authority under the reviewer's name. It is refused while the
  Methods2AOP required tier is incomplete (``methods.assert_complete``), so a
  reviewer supplies what is missing through ``edits`` first.
* **reject** rejects the project's links. The row itself is rejected only when no
  other link of it is left standing, because another project may rely on it.
* **edit** saves a correction and leaves the row a draft.

``validation_state`` is entered by a person here and nowhere else: a status is
conferred by a process, not by a sentence in a paper (plan 3.5).
"""

from __future__ import annotations

from backend.catalogue import field_lists
from backend.catalogue import methods as m
from backend.catalogue import scope
from backend.catalogue import units
from backend.catalogue import visibility as vis
from backend.catalogue.store import curate

DECISIONS = ("accept", "reject", "edit")

#: What a reviewer may correct. A quoted field keeps the quote it was extracted with.
EDITABLE: tuple[str, ...] = (
    "title", "description", "endpoint", "test_system", "detection_technology",
    "study_type", "instrument", "validation_state",
) + m.QUOTED_FIELDS + field_lists.HUMAN_FIELDS


def _links_in(conn, method_id: str, ke_ids) -> list[tuple[str, str]]:
    return [(r[0], r[1]) for r in conn.execute(
        "SELECT ke_id, relation FROM method_ke_link WHERE method_id=? ORDER BY ke_id",
        [method_id]).fetchall() if r[0] in ke_ids]


def proposals(conn, ke_scope: dict[str, dict], viewer=None) -> list[dict]:
    """Draft methods linked to a key event of ``ke_scope``, each with what a reviewer needs."""
    out = []
    for (method_id,) in conn.execute(
            "SELECT id FROM catalogue_method WHERE share_state='draft' ORDER BY public_id").fetchall():
        if not vis.visible(conn, method_id, viewer):
            continue
        links = [dict(ke_id=k, relation=r, ke_title=ke_scope[k]["title"], ke_level=ke_scope[k]["level"],
                      **_link_state(conn, method_id, k, r)) for k, r in _links_in(conn, method_id, ke_scope)]
        if not links:
            continue
        out.append({
            "method": vis.present(m.read_method(conn, method_id), viewer),
            "field_quotes": m.field_quotes_of(conn, method_id, viewer),
            "missing_required": m.missing_required(conn, method_id),
            "source_licence": scope.source_licence_of(conn, method_id),
            "links": links,
        })
    return out


def _link_state(conn, method_id: str, ke_id: str, relation: str) -> dict:
    row = m.observation(conn, method_id, ke_id, relation=relation) or {}
    return {k: row.get(k) for k in ("polarity", "relevance", "status", "quote", "paragraph_id")}


def decide(conn, method_id: str, ke_ids, *, decision: str, user_id: str, note: str = "",
           edits: dict | None = None, relevance: str | None = None) -> dict:
    """Apply one decision by ``user_id`` to the links of ``method_id`` under ``ke_ids``."""
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {', '.join(DECISIONS)}, not {decision!r}")
    if not (user_id or "").strip():
        raise ValueError("a decision must name the person who made it")
    links = _links_in(conn, method_id, ke_ids)
    if not links:
        raise LookupError(f"method {method_id} is not linked to a key event of this project")
    if edits:
        _edit(conn, method_id, edits, user_id)
    if decision == "edit":
        return m.read_method(conn, method_id)
    if decision == "reject":
        for ke_id, relation in links:
            conn.execute("UPDATE method_ke_link SET status='rejected' WHERE method_id=? "
                         "AND ke_id=? AND relation=?", [method_id, ke_id, relation])
        left = conn.execute("SELECT COUNT(*) FROM method_ke_link WHERE method_id=? AND status<>'rejected'",
                            [method_id]).fetchone()[0]
        m.record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                            activity="curation", agent=user_id, note=f"rejected: {note}".strip())
        return curate(conn, method_id, decision="rejected", curator_id=user_id, note=note) \
            if not left else m.read_method(conn, method_id)
    # accept
    if relevance is not None:
        m._check("method_relevance", relevance, "relevance")
        for ke_id, relation in links:
            conn.execute("UPDATE method_ke_link SET relevance=? WHERE method_id=? AND ke_id=? "
                         "AND relation=?", [relevance, method_id, ke_id, relation])
    m.assert_complete(conn, method_id)
    for ke_id, relation in links:
        m.confirm_observation(conn, method_id, ke_id, relation=relation, confirmer_id=user_id, note=note)
    curate(conn, method_id, decision="approved", curator_id=user_id, note=note)
    conn.execute("UPDATE catalogue_method SET authority='ponder_curated' WHERE id=?", [method_id])
    return m.read_method(conn, method_id)


def _edit(conn, method_id: str, edits: dict, user_id: str) -> None:
    unknown = sorted(set(edits) - set(EDITABLE))
    if unknown:
        raise ValueError(f"not editable: {', '.join(unknown)}; one of {', '.join(EDITABLE)}")
    if edits.get("study_type"):
        m._check("m2a_study_type", edits["study_type"], "study_type")
    m.check_closed_fields(edits)      # validation_state, domain_match, the bases: one list each
    for name, value in edits.items():
        value = (value or "").strip()
        if name in units.UNIT_FIELDS:
            stored, free = units.map_written(value)
            conn.execute(f"UPDATE catalogue_method SET {name}=?, {units.flag_of(name)}=? WHERE id=?",
                         [stored, free, method_id])
        else:
            conn.execute(f"UPDATE catalogue_method SET {name}=? WHERE id=?", [value, method_id])
        if name in m.QUOTED_FIELDS:
            conn.execute("UPDATE catalogue_method_field SET value=? WHERE method_id=? AND field=?",
                         [value, method_id, name])
    m.record_provenance(conn, entity_table="catalogue_method", entity_id=method_id, activity="edit",
                        agent=user_id, note="edited: " + ", ".join(sorted(edits)))
