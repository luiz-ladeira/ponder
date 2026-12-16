"""The licence of a cited paper, and what a quote from it may do (full-text plan 7c).

Two questions, answered once:

* ``quote_for_release``: the only way a verbatim quote leaves on a release surface
  (exports, bundles, snapshots, the statement bank outside its project). A full
  quote goes out only when the paper's licence is in ``ALLOWED_FOR_VERBATIM_RELEASE``.
  Any other licence, and every ``UNKNOWN`` one, is cut at a sentence boundary to
  ``EXPORT_QUOTE_MAX_CHARS``. The stored quote is never changed.
* ``for_source_paper``: the licence printed next to a reference.

Members of the owning project still read the stored quote in their working views;
those views carry the licence field and do not call ``quote_for_release``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from backend.retrieval.licence import ALLOWED_FOR_VERBATIM_RELEASE, Licence

#: The longest quote a restricted or unknown licence lets out.
EXPORT_QUOTE_MAX_CHARS = 240

_SENTENCE_END = re.compile(r"[.!?][\"')\]]*(?=\s|$)")


def as_licence(value) -> Licence:
    """A ``Licence`` from a member, its string value, or anything else (UNKNOWN)."""
    if isinstance(value, Licence):
        return value
    try:
        return Licence(value)
    except ValueError:
        return Licence.UNKNOWN


def _cut(quote: str, limit: int) -> str:
    head = quote[:limit]
    ends = [m.end() for m in _SENTENCE_END.finditer(head)]
    if ends:
        return head[:ends[-1]].rstrip() + " […]"
    # One sentence longer than the cap: stop at the last word boundary.
    word_cut = head.rsplit(None, 1)[0] if " " in head else head
    return word_cut.rstrip() + " […]"


def quote_for_release(quote: str | None, licence) -> str:
    """The quote as it may leave Ponder, given the licence of its source paper."""
    text = quote or ""
    if as_licence(licence) in ALLOWED_FOR_VERBATIM_RELEASE:
        return text
    if len(text) <= EXPORT_QUOTE_MAX_CHARS:
        return text
    return _cut(text, EXPORT_QUOTE_MAX_CHARS)


def locator(span, quote_sha256: str | None = None) -> dict:
    """Where a reader can verify a cut quote at its source (QL-2, option B).

    Ships wherever a quote is cut: the Europe PMC link, the section and
    paragraph, the offsets in that paragraph, and the SHA-256 of the full
    normalised quote. A reader holding the paper can check the full quote at
    those offsets against the hash (``scripts/verify_corpus.py --quote``).
    ``span`` is a ``PassageSpan``, its stored dict, or anything with the same fields. The hash is
    the one stored on the statement, else computed from the stored quote.
    """
    from backend.assessment.source_stamp import sha256_normalised
    from backend.retrieval.links import europepmc_url
    get = span.get if isinstance(span, dict) else (lambda k: getattr(span, k, None))
    pmcid = get("pmcid")
    return {
        "pmcid": pmcid,
        "europepmc_url": europepmc_url(pmcid),
        "section": get("section_xpath"),
        "paragraph": get("paragraph_index"),
        "offsets": f"{get('char_start')}:{get('char_end')}",
        "quote_sha256": quote_sha256 or sha256_normalised(get("verbatim_quote") or ""),
    }


def release_quotes(node, articles_metadata: Iterable[dict] | None = None,
                   _licence=None):
    """A copy of a stored JSON record with every quote cut for release.

    Walks dicts and lists. A span (any dict with ``verbatim_quote``) takes the
    licence of the statement around it, or of its own paper from
    ``articles_metadata``; ``model_quote`` is third-party text too and is cut
    the same way, and so is the ``quote`` of a key-event measurement item
    (``pmcid`` and ``quote`` side by side). For the release export, which carries stored payloads.
    """
    metadata = list(articles_metadata or [])
    if isinstance(node, list):
        return [release_quotes(v, metadata, _licence) for v in node]
    if not isinstance(node, dict):
        return node
    licence = node.get("source_licence", _licence) if "span" in node else _licence
    out = {k: release_quotes(v, metadata, licence) for k, v in node.items()}
    if isinstance(node.get("quote"), str):
        # Any ``quote`` key (QL-5): a measurement item or review finding with its
        # own paper takes that paper's licence; otherwise the licence of the
        # statement around it; otherwise UNKNOWN, so it is cut. Never leaks.
        if "pmcid" in node:
            quote_licence = for_source_paper(node.get("pmcid"), metadata).licence
        else:
            quote_licence = _licence
        out["quote"] = quote_for_release(node["quote"], quote_licence)
    if "verbatim_quote" in node:
        if licence is None:
            licence = for_source_paper(node.get("pmcid"), metadata).licence
        for key in ("verbatim_quote", "model_quote"):
            if isinstance(node.get(key), str):
                out[key] = quote_for_release(node[key], licence)
        if "pmcid" in node and "char_start" in node:
            # QL-2: a span already carries pmcid, section, paragraph and
            # offsets; add the hash of the FULL quote and the link, so a cut
            # quote can be verified at its source.
            loc = locator(node)
            out["quote_sha256"] = loc["quote_sha256"]
            out["europepmc_url"] = loc["europepmc_url"]
    return out


@dataclass(frozen=True)
class SourcePaperLicence:
    licence: Licence
    url: str | None = None

    @property
    def label(self) -> str:
        """The text printed beside a reference."""
        if self.licence is Licence.UNKNOWN:
            return "licence not established, do not redistribute the quote"
        text = f"licence {self.licence.value}"
        if self.licence is Licence.CC_BY_SA:
            text += " (a quotation carries share-alike)"
        return text + (f", {self.url}" if self.url else "")


def for_source_paper(pmcid: str | None,
                     articles_metadata: Iterable[dict] | None = None) -> SourcePaperLicence:
    """The licence of one cited paper, read from the run's article metadata.

    A paper the metadata does not hold, or holds without a licence, is UNKNOWN.
    """
    for meta in articles_metadata or ():
        if pmcid and meta.get("pmcid") == pmcid:
            return SourcePaperLicence(as_licence(meta.get("licence")),
                                      meta.get("licence_url") or None)
    return SourcePaperLicence(Licence.UNKNOWN)
