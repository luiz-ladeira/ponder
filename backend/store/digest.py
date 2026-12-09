"""
The one definition of a retrieved paper's content address.

A JATS body is identified by the sha256 of its text, hashed the same way
everywhere it is hashed: by the full-text fetch when it records what a run
actually chunked (``EvaluationRecord.corpus_digest``), and by the JATS cache
when it stores a revision. The two agree because they call this function; while
they did not, a cached body and the digest an evaluation claimed to be grounded
in could disagree with nothing able to detect it.
"""

from __future__ import annotations

import hashlib


def jats_digest(xml_text: str | None) -> str:
    """sha256 hex digest of a JATS body.

    ``errors="replace"`` matches the fetch path: a body that cannot be encoded
    cleanly must still hash to something stable rather than raise mid-run.
    """
    return hashlib.sha256(str(xml_text or "").encode("utf-8", "replace")).hexdigest()
