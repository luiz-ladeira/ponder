"""
NF-08: the attribution a wiki-derived export must carry.

The AOP-Wiki's content is CC BY-SA 4.0. Two obligations follow and neither is
optional: the credit (BY) and the share-alike (SA). An export that mixes
wiki-derived content with Ponder's own must say which parts are which, because
share-alike attaches to the derived part and a reader who cannot tell the parts
apart has to assume it attaches to everything.

So an export declares its PROVENANCE MIX, and this module turns that
declaration into the licence block. A mix that contains wiki-derived content
and claims a licence incompatible with BY-SA is refused here rather than
discovered by a lawyer later.
"""

from __future__ import annotations

#: The wiki's own terms.
WIKI_LICENCE = "CC-BY-SA-4.0"
WIKI_LICENCE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"

#: What Ponder's own content is offered under. Ponder is all rights reserved
#: pre-release, so an export of Ponder-only content carries no open licence and
#: says so instead of implying one.
PONDER_RESERVED = "All rights reserved"

#: Licences a BY-SA derivative may be published under.
BY_SA_COMPATIBLE: frozenset[str] = frozenset({"CC-BY-SA-4.0"})


class IncompatibleLicence(ValueError):
    """A wiki-derived export was given a licence share-alike does not permit."""


def attribution_block(*, wiki_derived: bool, wiki_release: str = "",
                      ponder_version: str = "", extra_sources: list[str] | None = None,
                      licence: str | None = None,
                      reserved_notice: str = "") -> dict:
    """The licence and credit block an export carries.

    ``wiki_release`` names WHICH snapshot the derived content came from. "Taken
    from the AOP-Wiki" without a release is not attribution: the wiki changes,
    and a reader cannot check a claim against a moving target.
    """
    sources = list(extra_sources or [])
    if not wiki_derived:
        return {
            "licence": licence or PONDER_RESERVED,
            "licence_url": "",
            "attribution": f"Ponder {ponder_version}".strip(),
            "share_alike": False,
            "sources": sources,
        }
    chosen = licence or WIKI_LICENCE
    if chosen not in BY_SA_COMPATIBLE:
        raise IncompatibleLicence(
            f"this export contains AOP-Wiki content, which is {WIKI_LICENCE}; "
            f"{chosen!r} is not share-alike compatible. Publish it under "
            f"{WIKI_LICENCE}, or export the Ponder-only subset.")
    release = wiki_release or "release not recorded"
    # NH-07: the credit line below says the content is CC-BY-SA, which is true of
    # most AOPs but not of the ones the wiki marks "All rights reserved". A caller
    # exporting such an AOP passes licence.attention_text(record) here, and the
    # block then carries it beside the credit instead of leaving the claim bare.
    credit = (f"Contains content from the AOP-Wiki ({release}), "
              f"licensed {WIKI_LICENCE}. Adapted and extended in Ponder "
              f"{ponder_version}.").strip()
    block = {
        "licence": chosen,
        "licence_url": WIKI_LICENCE_URL,
        "attribution": credit,
        "share_alike": True,
        "sources": sources + [f"AOP-Wiki {release}"],
    }
    if reserved_notice:
        block["attention"] = reserved_notice
    return block


def assert_attributed(document: dict) -> None:
    """Refuse a document whose wiki-derived content carries no attribution."""
    block = document.get("licence")
    if not block:
        raise IncompatibleLicence("an export carries its licence; this one has none")
    if document.get("wiki_derived") and not (document.get("attribution") or "").strip():
        raise IncompatibleLicence(
            "this export contains AOP-Wiki content and names no attribution; "
            "CC BY-SA 4.0 requires the credit and the release")
