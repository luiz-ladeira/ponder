"""
NO-04: which key events are the same key event.

The AOP-Wiki's key events carry structured components (NO-03): an action, an
object term and a process term. Two key events that share all three are making
the same biological statement in different words, and a curator should see them
side by side. Two key events that share no component are not candidates,
however similar their titles read.

This is a REPORT, not a merge. Merging two key events is a curation decision
with consequences for every assessment that cites either one, and Phase 5's
alias table already refuses to re-point an alias for the same reason. What the
report produces is pairs, with the evidence for each pair stated.
"""

from __future__ import annotations

from collections import defaultdict

from backend.store.ontology_db import ensure_ontology_tables

#: What makes a pair. Ordered strongest first; a pair is reported under the
#: strongest rule that matches it.
RULES: tuple[str, ...] = ("action+object+process", "object+process", "action+object")


def _components(conn) -> dict[str, list[dict]]:
    ensure_ontology_tables(conn)
    rows = conn.execute(
        "SELECT ke_id, ordinal, action, object_curie, process_curie "
        "FROM ke_component ORDER BY ke_id, ordinal").fetchall()
    out: dict[str, list[dict]] = defaultdict(list)
    for ke_id, ordinal, action, obj, process in rows:
        out[ke_id].append({"ordinal": ordinal, "action": (action or "").strip().lower(),
                           "object": obj, "process": process})
    return out


def _signatures(component: dict) -> dict[str, tuple]:
    return {
        "action+object+process": (component["action"], component["object"],
                                  component["process"]),
        "object+process": (component["object"], component["process"]),
        "action+object": (component["action"], component["object"]),
    }


def _usable(rule: str, signature: tuple) -> bool:
    """A signature made of nothing is not a match.

    978 of the 3,379 shipped component rows carry no object term and 371 carry
    no process term. Two key events that both lack an object are not thereby
    the same key event, so a signature whose ontology parts are all empty is
    dropped before the grouping.
    """
    if rule == "action+object+process":
        return bool(signature[1]) and bool(signature[2])
    if rule == "object+process":
        return bool(signature[0]) and bool(signature[1])
    return bool(signature[1])


def duplicate_pairs(conn, *, rule: str = "action+object+process") -> list[dict]:
    """Key events that share a component under ``rule``.

    Each entry names the two key events, the rule, and the component values the
    pair was built from, so a curator sees the evidence and not only the claim.
    """
    if rule not in RULES:
        raise ValueError(f"{rule!r} is not a dedup rule; one of {', '.join(RULES)}")
    buckets: dict[tuple, set[str]] = defaultdict(set)
    for ke_id, components in _components(conn).items():
        for component in components:
            signature = _signatures(component)[rule]
            if _usable(rule, signature):
                buckets[signature].add(ke_id)
    pairs = []
    for signature, members in sorted(buckets.items(), key=lambda kv: str(kv[0])):
        if len(members) < 2:
            continue
        ordered = sorted(members, key=lambda value: (len(value), value))
        for i, left in enumerate(ordered):
            for right in ordered[i + 1:]:
                pairs.append({"rule": rule, "left": left, "right": right,
                              "signature": signature,
                              "shared": dict(zip(_SIGNATURE_PARTS[rule], signature))})
    return pairs


_SIGNATURE_PARTS = {
    "action+object+process": ("action", "object", "process"),
    "object+process": ("object", "process"),
    "action+object": ("action", "object"),
}


def report(conn, *, rule: str = "action+object+process") -> dict:
    """The dedup report: the pairs, and how much of the table could be compared."""
    components = _components(conn)
    comparable = sum(
        1 for parts in components.values()
        for part in parts if _usable(rule, _signatures(part)[rule]))
    pairs = duplicate_pairs(conn, rule=rule)
    return {
        "rule": rule,
        "key_events": len(components),
        "components": sum(len(v) for v in components.values()),
        "comparable_components": comparable,
        "pairs": pairs,
        "paired_key_events": sorted({p["left"] for p in pairs} | {p["right"] for p in pairs}),
    }


def as_markdown(result: dict) -> str:
    """The report, for a curator to read."""
    lines = [
        f"# Key-event duplicate report ({result['rule']})",
        "",
        f"- key events with components: {result['key_events']}",
        f"- component rows: {result['components']}",
        f"- component rows comparable under this rule: {result['comparable_components']}",
        f"- candidate pairs: {len(result['pairs'])}",
        "",
    ]
    if result["pairs"]:
        lines += ["| key event | key event | shared |", "|---|---|---|"]
        for pair in result["pairs"]:
            shared = ", ".join(f"{k}={v}" for k, v in pair["shared"].items() if v)
            lines.append(f"| {pair['left']} | {pair['right']} | {shared} |")
    else:
        lines.append("No pair shares a component under this rule.")
    return "\n".join(lines) + "\n"
