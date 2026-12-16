"""Stamp a grounded statement with its source licence and verification triple.

Called where a statement is grounded, while the paragraph is still in memory
(full-text plan 7c). Nothing of the article is kept: the stamp is the licence
the gate read, two SHA-256 digests and the quote's offsets.
"""

from __future__ import annotations

import hashlib
import unicodedata
from datetime import datetime, timezone

from backend.export.source_licence import as_licence


def normalise(text: str) -> str:
    """NFC, whitespace collapsed: the form both digests and the verifier use."""
    return " ".join(unicodedata.normalize("NFC", text or "").split())


def sha256_normalised(text: str) -> str:
    return hashlib.sha256(normalise(text).encode("utf-8")).hexdigest()


def stamp_statement(stmt, *, licence, licence_url: str | None,
                    paragraph_text: str) -> None:
    """Write the licence and the triple onto ``stmt`` in place."""
    stmt.source_licence = as_licence(licence).value
    stmt.source_licence_url = licence_url or None
    stmt.licence_checked_at = datetime.now(timezone.utc)
    stmt.quote_sha256 = sha256_normalised(stmt.span.verbatim_quote)
    stmt.context_sha256 = sha256_normalised(paragraph_text)
    stmt.quote_offsets = f"{stmt.span.char_start}:{stmt.span.char_end}"
