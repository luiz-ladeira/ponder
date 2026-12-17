"""The validation tally, counted from rows.

Pure counting, no database access and no names: the caller supplies rows and
decides who may see a voter's name. Shared by the tally route (app.py
``_vote_summary``), the reuse gate (``Store.refresh_bank_status``) and the
release export, so all count one way.

The rule (owner decisions 5 and 7, 2026-12-17): each person's latest vote
counts once, ``pending`` is a withdrawal, one rejection with no accepts holds a
statement back, and a rejection is overturned only when at least
``MIN_VOTERS_TO_REINSTATE`` people have voted and ``REINSTATE_SHARE`` of them
accepted.
"""
from __future__ import annotations

MIN_VOTERS_TO_REINSTATE = 3
REINSTATE_SHARE = 2 / 3

#: The reasons a rejection may give. Accepting needs none.
REJECT_REASONS = ("quote_does_not_support", "wrong_direction", "wrong_study_type",
                  "wrong_key_events", "too_vague", "other")


def verdict(a: int, r: int, override: str | None = None) -> str:
    """The status for ``a`` accepts and ``r`` rejects; an admin override wins."""
    if override in ("accepted", "rejected"):
        return override
    n = a + r
    if n == 0:
        return "pending"
    if r == 0 or (n >= MIN_VOTERS_TO_REINSTATE and a / n >= REINSTATE_SHARE):
        return "accepted"
    return "rejected" if r > a else "unresolved"


def reason_problem(action: str, reason_code: str | None) -> str | None:
    """Why this vote is refused, or None. A rejection needs a pick-list reason."""
    if action == "rejected" and reason_code not in REJECT_REASONS:
        return f"a rejection needs a reason_code, one of {list(REJECT_REASONS)}"
    return None


def reusable(status: str | None) -> bool:
    """Whether a statement with this status may be reused in a new assessment."""
    return status in ("accepted", "pending")


def summarise(rows: list[tuple], override: str | None = None,
              stored: str | None = None) -> tuple[dict, dict[str, tuple]]:
    """Count rows ``(action, voter_id, timestamp, rationale)`` in timestamp
    order. Returns ``(counts, latest_per_voter)``.

    ``override`` is the admin's ruling, if any. ``stored`` is the status the
    bank row holds: a row with no votes at all and no override keeps it, so a
    status set before votes existed keeps working (owner decision 16).
    """
    latest: dict[str, tuple] = {}
    for r in rows:
        latest[r[1]] = r
    decisions = [r for r in latest.values() if r[0] in ("accepted", "rejected")]
    accepted = sum(1 for r in decisions if r[0] == "accepted")
    rejected = sum(1 for r in decisions if r[0] == "rejected")
    if not rows and override is None and stored in ("accepted", "rejected"):
        status = stored
    else:
        status = verdict(accepted, rejected, override)
    counts = {
        "accepted": accepted,
        "rejected": rejected,
        "total": len(decisions),
        "verdict": status,
        "overridden": override in ("accepted", "rejected"),
        # Votes on both sides, whatever the counts (what NP-09 unties).
        "split": bool(accepted and rejected),
        "withdrawn": sum(1 for r in latest.values() if r[0] == "pending"),
    }
    return counts, latest
