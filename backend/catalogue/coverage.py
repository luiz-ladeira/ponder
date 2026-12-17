"""
Catalogue phase 5: which key events have a method, and which do not.

Read-only arithmetic over the links of the key events a project assessed. Three
states, from the row's effective authority and not from the model's say-so:

* ``covered``        at least one method a person has entered or checked;
* ``proposed_only``  methods exist but every one is a model draft nobody has accepted;
* ``gap``            no method on record.

A rejected link or a rejected row counts for nothing. The view never rates a
method and never says a key event is well measured, only that something is on
record. Grouped by the key event's level of biological organisation.
"""

from __future__ import annotations

from backend.catalogue import authority as auth
from backend.catalogue import methods as m
from backend.catalogue import visibility as vis

#: Smallest to largest. A level the list does not know sorts after these, by name.
LEVEL_ORDER = ("molecular", "cellular", "tissue", "organ", "individual", "organism", "population")


def _level_key(level: str) -> tuple[int, str]:
    name = (level or "").strip().lower()
    return (LEVEL_ORDER.index(name) if name in LEVEL_ORDER else len(LEVEL_ORDER), name)


def coverage(conn, ke_scope: dict[str, dict], viewer=None) -> dict:
    """``{"key_events": [...], "levels": [...], "totals": {...}}`` for ``ke_scope``.

    A row ``viewer`` may not see counts for nothing, so a private method adds to no
    one else's total."""
    effective: dict[str, str | None] = {}

    def authority_of(method_id: str) -> str | None:
        if method_id not in effective:
            row = m.read_method(conn, method_id)
            hidden = row is None or not vis.visible(conn, method_id, viewer)
            effective[method_id] = (None if hidden or row["share_state"] == "rejected"
                                    else row["effective_authority"])
        return effective[method_id]

    entries = []
    for ke_id, info in ke_scope.items():
        covered = drafts = 0
        for method_id, status in conn.execute(
                "SELECT DISTINCT method_id, status FROM method_ke_link WHERE ke_id=?",
                [ke_id]).fetchall():
            if status == "rejected":
                continue
            effective_authority = authority_of(method_id)
            if effective_authority is None:
                continue
            if auth.rank(effective_authority) <= auth.rank("ponder_proposed"):
                covered += 1
            else:
                drafts += 1
        entries.append({
            "ke_id": ke_id, "title": info["title"], "level": info["level"],
            "aops": sorted(info.get("aops") or []),
            "methods": covered, "drafts": drafts,
            "state": "covered" if covered else ("proposed_only" if drafts else "gap")})
    entries.sort(key=lambda e: (_level_key(e["level"]), len(e["ke_id"]), e["ke_id"]))
    levels = []
    for level in sorted({e["level"] for e in entries}, key=_level_key):
        group = [e for e in entries if e["level"] == level]
        levels.append({"level": level or "unstated", "key_events": len(group),
                       **{s: sum(e["state"] == s for e in group)
                          for s in ("covered", "proposed_only", "gap")}})
    return {"key_events": entries, "levels": levels,
            "totals": {"key_events": len(entries),
                       **{s: sum(e["state"] == s for e in entries)
                          for s in ("covered", "proposed_only", "gap")}}}
