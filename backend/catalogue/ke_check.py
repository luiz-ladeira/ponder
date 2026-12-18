"""
A read-only check: which stored method links point at a key event the AOP-Wiki snapshot no
longer holds.

A snapshot update can retire or renumber a key event while a method row still links to it. The
catalogue does not change anything about that; this report names the links so a person can look.
It uses the same lookup the catalogue routes use for a key event (``ke_lookup``), so it adds no
data source. A key event authored in Ponder is not in the AOP-Wiki and is never reported.
"""

from __future__ import annotations

from collections.abc import Callable


def missing_key_events(conn, ke_lookup: Callable[[str], dict | None]) -> list[dict]:
    """``[{ke_id, methods: [public ids]}]`` for links whose key event the snapshot lacks."""
    authored = {r[0] for r in conn.execute(
        "SELECT id FROM authored_entities WHERE kind='ke'").fetchall()}
    found: dict[str, list[str]] = {}
    for ke_id, public_id in conn.execute(
            "SELECT l.ke_id, m.public_id FROM method_ke_link l "
            "JOIN catalogue_method m ON m.id = l.method_id "
            "WHERE l.status <> 'rejected' AND m.share_state <> 'rejected' "
            "ORDER BY l.ke_id, m.public_id").fetchall():
        if ke_id not in authored and ke_lookup(str(ke_id)) is None:
            found.setdefault(str(ke_id), []).append(public_id)
    return [{"ke_id": k, "methods": v} for k, v in found.items()]
