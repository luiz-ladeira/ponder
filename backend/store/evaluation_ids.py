"""
Readable, stable identities for evaluation versions.

An evaluation's ``id`` is a UUID: unique, but unquotable in a review. Its
``public_id`` is the identity a reviewer cites, built on the same reading logic
as the statement codes in ``backend.store.statement_ids``:

    PE W 00031 V09
    │  │ │     └── version of that relationship, two digits (wider past 99)
    │  │ └──────── the relationship: the AOP-Wiki KER number, or a stable
    │  │           five-digit digest of a user-assembled relationship key
    │  └────────── source: W = AOP-Wiki relationship, C = custom relationship
    └───────────── Ponder evaluation

Unlike a statement code, this one is DERIVED, not allocated. ``(ker_id,
version)`` is already unique and immutable — a stored version is never re-rated
in place — so the code can be recomputed from the row anywhere, with no
sequence table and no risk of two processes handing out the same value. Nothing
mutable (weight of evidence, statement count, staleness) enters the code, so an
evaluation keeps the identity it was first cited under.
"""

from __future__ import annotations

import hashlib
import re

WIKI_LETTER = "W"
CUSTOM_LETTER = "C"

_DIGITS = re.compile(r"\d+")


def is_custom_ker_id(key: str) -> bool:
    from backend.store.entity_ids import is_custom_ker_id as _is_custom
    return _is_custom(key)


def _relationship_digits(ker_id: str, aop_wiki_id: str | None) -> tuple[str, str]:
    """``(source letter, five digits)`` for a relationship.

    An AOP-Wiki relationship carries its own number and uses it. A custom
    relationship (``custom:ke25--x-slug``) has no number, so the key is hashed
    into the same five-digit field: stable across processes and restarts,
    because it is a digest of the key and not of anything run-specific.
    """
    key = (ker_id or "").strip()
    wiki = (aop_wiki_id or "").strip()
    from backend.sources.identifiers import is_ponder_minted
    if is_ponder_minted(key):
        # A Ponder-minted relationship (PR0007): its own number, but a custom
        # letter, so it is never read as AOP-Wiki relationship 7.
        number = int(_DIGITS.search(key).group())
        if number < 100000:
            return CUSTOM_LETTER, f"{number:05d}"
    is_custom = (key.lower().startswith("custom:") or is_custom_ker_id(key)
                 or (not wiki and not key))
    if not is_custom:
        source = wiki or key
        match = _DIGITS.search(source)
        if match:
            return WIKI_LETTER, f"{int(match.group()):05d}"
    digest = hashlib.blake2s((key or wiki).encode("utf-8"), digest_size=8).hexdigest()
    return CUSTOM_LETTER, f"{int(digest, 16) % 100000:05d}"


def evaluation_public_id(
    ker_id: str, version: int, aop_wiki_id: str | None = None,
) -> str:
    """The code for one stored version of one relationship."""
    letter, digits = _relationship_digits(ker_id, aop_wiki_id)
    try:
        n = int(version)
    except (TypeError, ValueError):
        n = 0
    return f"PE{letter}{digits}V{n:02d}"


def parse_evaluation_public_id(public_id: str) -> dict | None:
    """Explain a code, for display. ``None`` if it is not one of ours."""
    pid = (public_id or "").strip().upper()
    match = re.fullmatch(r"PE([WC])(\d{5,})V(\d{2,})", pid)
    if not match:
        return None
    letter, digits, version = match.groups()
    return {
        "public_id": pid,
        "source": "aop-wiki" if letter == WIKI_LETTER else "custom",
        "relationship_number": int(digits) if letter == WIKI_LETTER else None,
        "version": int(version),
    }


# ── the identity of a user-assembled relationship ─────────────────────────────

CUSTOM_KER_PREFIX = "custom:"


def custom_ke_token(aop_wiki_id: str | None, short_name: str, title: str) -> str:
    """One endpoint's token inside a user-assembled relationship id.

    An AOP-Wiki endpoint contributes its number, so the same wiki event always
    produces the same token; a user-defined endpoint contributes a slug of its
    short name or title.
    """
    if aop_wiki_id:
        return f"ke{aop_wiki_id}"
    text = (short_name or title or "ke").lower()
    slug = "".join(ch if ch.isalnum() else "-" for ch in text).strip("-")
    slug = "-".join(p for p in slug.split("-") if p)[:40] or "ke"
    return f"x-{slug}"


def custom_ker_id(upstream_token: str, downstream_token: str) -> str:
    """A stable identifier for a user-assembled relationship.

    Built from the two endpoint tokens so the same pair always resolves to the
    same relationship and re-running it produces a new VERSION rather than a
    duplicate. The ``custom:`` prefix is load-bearing: everything downstream
    (exports, the AOP-Wiki link, snapshot comparison, benchmark eligibility)
    keys off it to avoid presenting the relationship as if the wiki held it.

    It lives here rather than in the API module because two callers now need the
    SAME answer: the KER route, which assembles a standalone custom
    relationship, and the AOP authoring route, which assembles one inside an AOP
    and must store it under the identifier the KER route would have used.
    """
    return f"{CUSTOM_KER_PREFIX}{upstream_token}--{downstream_token}"
