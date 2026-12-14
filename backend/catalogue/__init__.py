"""Ponder's methods catalogue (NM-11 to NM-14, owner decision OD-12 B).

Federation was ruled out, so the catalogue is Ponder's own: a dedicated
extraction agent with its own prompt (:mod:`prompt`, :mod:`extractor`), rows
that carry the provenance of the call that made them, reuse recorded as links
rather than copies (:mod:`store`), an identifier minted by the Evidence-bank
allocator (:mod:`method_ids`), and a human curation step before anything is
shared.
"""

from backend.catalogue.method_ids import (
    allocate_method_id,
    format_method_id,
    parse_method_id,
)
from backend.catalogue.store import (
    SHARE_STATES,
    SHARED_STATE,
    MissingProvenance,
    UncuratedShare,
    add_method,
    assert_shareable,
    curate,
    get_method,
    key_events_for_method,
    link_method_to_ke,
    methods_for_ke,
    reuse_census,
)

__all__ = [
    "allocate_method_id", "format_method_id", "parse_method_id",
    "SHARE_STATES", "SHARED_STATE", "MissingProvenance", "UncuratedShare",
    "add_method", "assert_shareable", "curate", "get_method",
    "key_events_for_method", "link_method_to_ke", "methods_for_ke",
    "reuse_census",
]
