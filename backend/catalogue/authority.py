"""
NM-10: who stands behind a catalogue row, and what that permits on export.

Four values, in one order, weakest last:

    aopwiki_authoritative   the AOP-Wiki published it; Ponder is reporting it
    ponder_curated          a named person in Ponder checked it
    ponder_proposed         entered in Ponder, nobody has checked it
    ponder_llm_proposed     drafted by a model, confirmed by nobody

The rule NM-10 names: **an LLM-proposed row with no named confirmer never
exports above ``ponder_llm_proposed``.** It is written here as a function of the
row rather than as a column the writer sets, because a column can be set
wrongly and a function cannot be bypassed by a careless INSERT.

``effective_authority`` is therefore the only authority an export may print,
and ``AUTHORITY_FLOOR`` is what an export filter compares against.
"""

from __future__ import annotations

from backend.vocab.terms import notations

#: Strongest first. The vocabulary itself lives in ``backend.vocab.terms``
#: (NO-02's rule: one module defines the terms), and this is the ORDER, which
#: is a fact about export policy rather than about the vocabulary.
LADDER: tuple[str, ...] = (
    "aopwiki_authoritative", "ponder_curated", "ponder_proposed", "ponder_llm_proposed",
)

#: The weakest value. A row that claims nothing claims this.
WEAKEST = LADDER[-1]


class UnknownAuthority(ValueError):
    """An authority value outside the vocabulary."""


def _check(value: str) -> str:
    if value not in LADDER:
        raise UnknownAuthority(
            f"{value!r} is not an authority; one of {', '.join(LADDER)}")
    return value


class ForbiddenAuthority(ValueError):
    """An authority a method row may never carry."""


def refuse_on_method(value: str | None) -> None:
    """A method row, and its link to a key event, is never ``aopwiki_authoritative``.

    AOP-Wiki supplies key-event structure only (ids, titles, adjacency, level);
    it publishes no method, so Ponder has nothing of the wiki's to report on a
    method row. The value stays on the ladder for other kinds of row.
    """
    if (value or "").strip() == "aopwiki_authoritative":
        raise ForbiddenAuthority(
            "a method row or its key-event link is never aopwiki_authoritative: "
            "AOP-Wiki supplies key-event structure, not methods")


def rank(value: str) -> int:
    """Position on the ladder; lower is stronger."""
    return LADDER.index(_check(value))


def stronger_of(a: str, b: str) -> str:
    return a if rank(a) <= rank(b) else b


def weaker_of(a: str, b: str) -> str:
    return a if rank(a) >= rank(b) else b


def effective_authority(row: dict) -> str:
    """The authority a row may be exported under, whatever its column says.

    Three reductions, each with the reason it exists:

    1. A row whose provenance names a model and whose confirmer is empty is
       ``ponder_llm_proposed``, however it was labelled. This is NM-10's
       acceptance.
    2. A row claiming ``ponder_curated`` with no curator is reduced to
       ``ponder_proposed``: an unattributed check is indistinguishable from
       none.
    3. A row claiming ``aopwiki_authoritative`` that Ponder minted itself is
       reduced to ``ponder_proposed``. Ponder never writes to the wiki
       (NH-22/NA-22), so it cannot confer the wiki's authority on its own row.
    4. A user-entered row is never above ``ponder_proposed``, reviewed or not.
    """
    claimed = (row.get("authority") or WEAKEST).strip() or WEAKEST
    _check(claimed)
    confirmer = (row.get("curated_by") or row.get("confirmed_by") or "").strip()
    model = (row.get("model") or "").strip()
    drafted_by_model = bool(model) or claimed == "ponder_llm_proposed"
    if drafted_by_model and not confirmer:
        return "ponder_llm_proposed"
    if claimed == "ponder_curated" and not confirmer:
        return "ponder_proposed"
    if (row.get("origin") or "") == "user_entered" and rank(claimed) < rank("ponder_proposed"):
        # 4. A method typed by a user is the user's statement. A curator's review
        #    clears its "not reviewed" label and never lifts it above proposed.
        return "ponder_proposed"
    if claimed == "aopwiki_authoritative":
        wiki_id = (row.get("aop_wiki_id") or row.get("wiki_id") or "").strip()
        origin = (row.get("origin") or "").strip()
        if not wiki_id and origin not in ("aopwiki", "aop-wiki"):
            return "ponder_proposed"
    return claimed


def exportable(row: dict, *, floor: str = "ponder_proposed") -> bool:
    """Whether a row may appear in an export whose floor is ``floor``.

    The default floor keeps model-drafted, unconfirmed rows out of every export
    that does not explicitly ask for them, which is NM-06's "a ``proposed`` row
    never appears in an export" read from the authority side.
    """
    return rank(effective_authority(row)) <= rank(floor)


def filter_exportable(rows: list[dict], *, floor: str = "ponder_proposed") -> list[dict]:
    """The rows of ``rows`` that may be exported, each with its effective value.

    The effective value REPLACES the claimed one in the returned dict, so a
    caller cannot print a claim the row does not support by reading the column
    directly.
    """
    kept = []
    for row in rows:
        effective = effective_authority(row)
        if rank(effective) <= rank(floor):
            out = dict(row)
            out["authority"] = effective
            out["authority_claimed"] = (row.get("authority") or WEAKEST)
            kept.append(out)
    return kept


def assert_vocabulary_matches() -> None:
    """The ladder and the vocabulary scheme hold the same values (NO-02)."""
    declared = set(notations("authority"))
    if declared != set(LADDER):
        raise AssertionError(
            "authority ladder and backend.vocab.terms disagree: "
            f"{sorted(declared ^ set(LADDER))}")
