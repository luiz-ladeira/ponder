"""
NR-02: identifiers.org IRIs for AOP-Wiki entities.

An AOP-Wiki entity has a number. A number is not an identifier anybody else can
resolve, and "KE 1496" in an export is a string that means nothing outside the
wiki. identifiers.org publishes resolvable namespaces for exactly these
entities, so an export that uses them can be followed by a reader who has never
heard of Ponder.

Four namespaces, as the plan names them::

    aop                  https://identifiers.org/aop/<n>
    aop.events           https://identifiers.org/aop.events/<n>
    aop.relationships    https://identifiers.org/aop.relationships/<n>
    aop.stressor         https://identifiers.org/aop.stressor/<n>

A Ponder-minted entity has no wiki number and therefore no identifiers.org IRI.
It gets Ponder's own URN instead (NF-12, Phase 3), and :func:`iri_for` returns
``None`` rather than inventing one: an identifiers.org IRI for an entity the
registry has never seen would resolve to a 404 while looking authoritative.
"""

from __future__ import annotations

import re

BASE = "https://identifiers.org"

#: Ponder entity kind → identifiers.org namespace.
NAMESPACES: dict[str, str] = {
    "aop": "aop",
    "key_event": "aop.events",
    "relationship": "aop.relationships",
    "stressor": "aop.stressor",
}

#: What a wiki number looks like. Digits only: "KE:1496", "1496" and "KE 1496"
#: all mean the same entity, and the IRI carries the number alone.
_NUMBER = re.compile(r"(\d+)")


class NotAWikiEntity(ValueError):
    """The id is Ponder's own, so it has no identifiers.org IRI."""


def wiki_number(value: str | int) -> str | None:
    """The wiki number inside an id, or ``None`` for a Ponder-minted one."""
    text = str(value or "").strip()
    if not text:
        return None
    # Ponder's own codes (PK0042, PKU00031, uke:<uuid>, custom-ke:…) are not
    # wiki numbers, even though some contain digits.
    if text.upper().startswith(("PK", "PR", "PS", "PE", "PJ", "PA", "PM")) or ":" in text[:12]:
        if not text.lower().startswith(("ke:", "ker:", "aop:", "stressor:")):
            return None
    match = _NUMBER.search(text)
    return match.group(1) if match else None


def iri_for(kind: str, value: str | int) -> str | None:
    """The identifiers.org IRI for a wiki entity, or ``None``."""
    namespace = NAMESPACES.get(kind)
    if namespace is None:
        raise KeyError(f"{kind!r} has no identifiers.org namespace; "
                       f"one of {', '.join(sorted(NAMESPACES))}")
    number = wiki_number(value)
    return f"{BASE}/{namespace}/{number}" if number else None


def iri_or_urn(kind: str, value: str | int, *, urn: str | None = None) -> str:
    """The identifiers.org IRI, or Ponder's own URN for a minted entity."""
    iri = iri_for(kind, value)
    if iri:
        return iri
    if urn:
        return urn
    raise NotAWikiEntity(
        f"{value!r} is not an AOP-Wiki entity and no Ponder URN was given; "
        "a minted entity is exported under its own URN (NF-12), never under "
        "an identifiers.org IRI it does not have")


#: The pattern a test asserts an export against (NR-02's acceptance).
PATTERN = re.compile(
    r"^https://identifiers\.org/(aop|aop\.events|aop\.relationships|aop\.stressor)/\d+$")


def is_identifiers_org(value: str) -> bool:
    return bool(PATTERN.match(value or ""))
