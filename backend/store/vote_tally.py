"""The validation tally, counted from rows (rollout step 5).

Pure counting, no database access and no names: the caller supplies rows and
decides who may see a voter's name. Shared by the tally route (app.py
``_vote_summary``) and the release export, so both count one way.
"""
from __future__ import annotations


def summarise(rows: list[tuple]) -> tuple[dict, dict[str, tuple]]:
    """Count rows ``(action, voter_id, timestamp, rationale)`` in timestamp
    order. Returns ``(counts, latest_per_voter)``.

    The owner's rule of 2026-10-24: each user's most recent action counts
    once; ``pending`` is a withdrawal; more accepts is ``accepted``, more
    rejects ``rejected``, equal non-zero counts ``unresolved``.
    """
    latest: dict[str, tuple] = {}
    for r in rows:
        latest[r[1]] = r
    decisions = [r for r in latest.values() if r[0] in ("accepted", "rejected")]
    accepted = sum(1 for r in decisions if r[0] == "accepted")
    rejected = sum(1 for r in decisions if r[0] == "rejected")
    if accepted > rejected:
        verdict = "accepted"
    elif rejected > accepted:
        verdict = "rejected"
    elif accepted:            # equal and non-zero
        verdict = "unresolved"
    else:
        verdict = "pending"
    counts = {
        "accepted": accepted,
        "rejected": rejected,
        "total": len(decisions),
        "verdict": verdict,
        # Votes on both sides, whatever the counts (what NP-09 unties).
        "split": bool(accepted and rejected),
        "withdrawn": sum(1 for r in latest.values() if r[0] == "pending"),
    }
    return counts, latest
