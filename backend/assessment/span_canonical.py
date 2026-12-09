"""Canonicalising a verified span to sentence boundaries.

Two runs over an identical corpus quote the same evidence and store different
spans. Measured across the 20-run study: only 30% of recurring statements had a
byte-identical quote, but **91% of non-identical overlapping span pairs cut the
same sentences**, with a median drift of 8-9 characters and 97% of pairs nested
one inside the other. The disagreement was almost never about which text supports
the claim; it was about where the model chose to start and stop trimming.

That is a vocabulary problem, not a reasoning problem, so it is fixed in the
vocabulary. A span that verifies is widened to the sentence boundaries that
contain it before it is stored. Two runs that quote any overlapping part of the
same sentence then store the identical span, and span identity becomes a usable
equality test for "the same evidence".

Why this is safe for the no-quote-without-span invariant
--------------------------------------------------------
Verification is unchanged and still happens first: the model's quote must be found
verbatim in the indexed paragraph before anything here runs. Canonicalisation only
*widens* an already-verified span to a boundary, and the widened text is taken from
the same paragraph, so the stored quote remains a verbatim substring of the source.
The model's own trim is kept in ``model_quote`` so nothing it chose is lost and a
reader can see what it actually pointed at.

Determinism
-----------
The segmenter is a pinned dependency (``pysbd``), recorded by name and version in
the run fingerprint, because every stored span's offsets depend on it: changing the
segmenter silently re-cuts every span in the database. ``pysbd`` is rule-based
rather than statistical, so it returns the same boundaries for the same text in
every process — which matters here more than raw accuracy, since the pipeline has
no temperature control to fall back on.
"""

from __future__ import annotations

import functools
import logging
import re

log = logging.getLogger(__name__)

#: Pinned so the fingerprint can record what cut the spans.
SEGMENTER_NAME = "pysbd"

#: Abbreviations whose full stop is NOT a sentence end in biomedical prose.
#:
#: pysbd's English ruleset covers titles and common prose abbreviations ("Dr.",
#: "e.g."), but not the pharmacological and experimental ones that saturate
#: toxicology papers. Checked against the fixture in
#: ``tests/fixtures/sentence_boundaries.txt``, the unguarded segmenter cut
#: "administered at 0.5 mg/kg i.p. once daily" into three sentences and left
#: "i.p." standing alone as one — a span a model could point at that is not
#: evidence at all.
#:
#: Guarding is done by substituting the period for a sentinel of the SAME length
#: before segmentation and restoring it afterwards, so every offset the segmenter
#: returns is still an offset into the original text. Nothing is rewritten.
_PROTECTED_ABBREVIATIONS = (
    # routes of administration
    "i.p.", "i.v.", "s.c.", "p.o.", "i.m.", "i.c.v.", "i.n.", "i.d.", "p.r.",
    # dosing schedules
    "q.d.", "b.i.d.", "t.i.d.", "q.i.d.", "p.r.n.",
    # developmental staging
    "h.p.f.", "d.p.f.", "h.p.i.", "d.p.c.",
    # statistics and measurement
    "S.D.", "S.E.", "S.E.M.", "s.d.", "s.e.m.", "C.I.", "r.p.m.", "w.r.t.",
    # prose abbreviations pysbd misses or that recur in captions
    "ca.", "approx.", "wt.", "vol.", "av.", "viz.", "cf.",
    # taxonomy
    "sp.", "spp.", "subsp.", "var.", "cv.",
)

#: A genus initial before a species epithet — "D. rerio", "M. musculus". The
#: period is part of the name, never a sentence end.
_GENUS_RE = re.compile(r"\b([A-Z])\.(\s+[a-z])")

#: A unit abbreviation after a number — "within 1 h.", "for 14 d.", "over 6 wk.".
#: Unguarded, pysbd split "formation within 1 h. No. 4 of the six replicates"
#: after the bare digit, producing a fragment that began "h. No. 4" — a span a
#: model could point at that reads as nonsense. Guarding merges the two sentences
#: instead, which is benign: a merged sentence is still verbatim evidence, only a
#: longer quote. The ambiguity is real (compare "within 1 h. later"), so the
#: conservative resolution is the one that never fabricates a fragment.
#:
#: The lookahead matters: the period is guarded only when the next word is
#: LOWERCASE, i.e. unambiguously mid-sentence ("for 14 d. once daily"). Guarding
#: it unconditionally merged every sentence that genuinely ended in a unit
#: ("...for 14 d." followed by a new sentence), trading one error for another.
_UNIT_RE = re.compile(
    r"(\d\s*(?:h|d|s|w|wk|mo|yr|hr|min|sec|ms|mL|mg|kg|nM|uM|mM|g))\.(?=\s+[a-z])")

#: Same length as ".", so substituting it preserves every offset. Chosen from a
#: Unicode private-use area: it cannot occur in JATS body text.
_DOT = "\ue000"


def _protect(text: str) -> str:
    """Mask the full stops that are not sentence ends. Length-preserving."""
    out = text
    for abbr in _PROTECTED_ABBREVIATIONS:
        if abbr in out:
            out = out.replace(abbr, abbr.replace(".", _DOT))
    out = _GENUS_RE.sub(lambda m: f"{m.group(1)}{_DOT}{m.group(2)}", out)
    out = _UNIT_RE.sub(lambda m: f"{m.group(1)}{_DOT}", out)
    return out


@functools.lru_cache(maxsize=1)
def _segmenter():
    """One segmenter per process. Construction parses rule tables, so it is not
    free; it is also thread-safe to reuse because ``segment`` holds no state."""
    import pysbd
    return pysbd.Segmenter(language="en", clean=False, char_span=True)


#: What to run when the segmenter is missing. Stated in the startup log and in
#: the refusal a run gets, so the remedy is next to the problem.
SEGMENTER_INSTALL_HINT = (
    "uv pip install --python .venv/bin/python pysbd==0.3.4   "
    "(or: UV_PROJECT_ENVIRONMENT=.venv uv sync)"
)


def segmenter_available() -> bool:
    """True when the pinned sentence segmenter can be imported.

    Without it every span is widened to its whole paragraph, so quotes stop being
    sentences and a re-run cannot reproduce the spans of a run that had it. That
    is a different evidence base, not a cosmetic degradation — runs are refused
    while this is False (``POST /evaluate``)."""
    return segmenter_version() is not None


_missing_logged = False


def segmenter_version() -> str | None:
    """``pysbd 0.3.4``, or None when the package is absent."""
    try:
        import pysbd
        return f"{SEGMENTER_NAME} {pysbd.__version__}"
    except Exception:   # noqa: BLE001
        return None


def sentence_bounds(text: str) -> list[tuple[int, int]]:
    """``(start, end)`` for each sentence in ``text``, covering it exactly.

    Trailing whitespace stays attached to the sentence that precedes it, as pysbd
    returns it; callers that need a tight boundary strip it themselves.
    """
    if not text:
        return []
    # Segment the guarded text, then report offsets against the original. The guard
    # is length-preserving, so the offsets are identical in both.
    guarded = _protect(text)
    try:
        spans = _segmenter().segment(guarded)
    except ImportError as exc:
        # A missing package is one fact about the installation, not one per
        # paragraph: a single run used to print it ~1000 times, burying it.
        global _missing_logged
        if not _missing_logged:
            _missing_logged = True
            log.error("sentence segmenter unavailable (%s) — every span will be a "
                      "whole paragraph. Install it: %s", exc, SEGMENTER_INSTALL_HINT)
        return [(0, len(text))]
    except Exception as exc:   # noqa: BLE001 — never fail grounding on segmentation
        log.warning("sentence segmentation failed, treating the paragraph as one "
                    "sentence: %s", exc)
        return [(0, len(text))]
    out: list[tuple[int, int]] = []
    for s in spans:
        start = getattr(s, "start", None)
        end = getattr(s, "end", None)
        if start is None or end is None:
            continue
        out.append((int(start), int(end)))
    return out or [(0, len(text))]


def canonicalise(text: str, start: int, end: int) -> tuple[int, int]:
    """Widen ``[start, end)`` to the sentence boundaries that contain it.

    Returns the widened offsets, with trailing whitespace trimmed so the stored
    quote does not end in a space. A span already covering whole sentences is
    returned unchanged, which is why re-canonicalising is idempotent.
    """
    if not text:
        return (start, end)
    start = max(0, min(int(start), len(text)))
    end = max(start, min(int(end), len(text)))
    bounds = sentence_bounds(text)

    # The first sentence that ends after the span begins, and the last that begins
    # before the span ends. A span inside one sentence hits the same one twice.
    lo = next((b[0] for b in bounds if b[1] > start), bounds[0][0])
    hi = next((b[1] for b in reversed(bounds) if b[0] < end), bounds[-1][1])
    if hi <= lo:                      # degenerate (empty span at a boundary)
        return (start, end)
    # Keep the widened span tight: pysbd attaches the following space to a
    # sentence, and a stored quote ending in whitespace compares unequal to the
    # same quote without it — reintroducing the very problem this removes.
    while hi > lo and text[hi - 1].isspace():
        hi -= 1
    while lo < hi and text[lo].isspace():
        lo += 1
    return (lo, hi)


def canonicalise_quote(text: str, start: int, end: int) -> tuple[int, int, str]:
    """``canonicalise`` plus the widened quote read back out of the paragraph."""
    lo, hi = canonicalise(text, start, end)
    return lo, hi, text[lo:hi]
