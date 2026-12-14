"""Can this AOP be exported yet, answered from a stored payload (NA-16).

The projects list needs the answer for every AOP in a project at once, and it
has the stored payload column in hand already. Parsing each payload into an
:class:`AopEvaluationRecord` to ask would cost a full model validation per row
on a screen that is opened on every visit, so the cheap checks are done on the
raw dictionary and the structural pass is reserved for the AOP's own screen,
where there is one record and a reader looking at it.

The two paths must not disagree, so the blocker sentences are the same ones
:func:`backend.assessment.aop_structure_rules.readiness_blockers` produces for
the clauses it shares.
"""
from __future__ import annotations


def readiness_from_payload(data: dict) -> dict:
    """``{"ready": bool, "blockers": [str]}`` from a stored AOP payload."""
    kes = data.get("key_events", []) or []
    links = data.get("ker_links", []) or []
    blockers: list[str] = []
    if not kes:
        blockers.append("It has no key events.")
    if not links:
        blockers.append("It has no relationships.")
    pending = [link.get("ker_id", "?") for link in links
               if not (link.get("status") == "done" and link.get("evaluation_id"))]
    if pending:
        shown = ", ".join(str(p) for p in pending[:5])
        tail = "\u2026" if len(pending) > 5 else ""
        blockers.append(f"{len(pending)} relationship(s) are not assessed "
                        f"({shown}{tail}).")
    roles = {str(ke.get("role", "")) for ke in kes}
    if kes and "MIE" not in roles:
        blockers.append("It declares no molecular initiating event.")
    if kes and "AO" not in roles:
        blockers.append("It declares no adverse outcome.")
    return {"ready": not blockers, "blockers": blockers}


__all__ = ["readiness_from_payload"]
