"""The AOP-Wiki source: snapshot, download, per-entity JSON, links, adapter."""

from backend.sources.aopwiki.snapshot import (
    AopStructureUnavailable,
    AopWikiSnapshot,
    fetch_aop,
    fetch_ke,
    fetch_ker,
    get_active_snapshot,
    is_stub,
    set_active_snapshot,
)
from backend.sources.aopwiki.native_json import (
    AdjacencyMissing,
    AopWikiUnavailable,
    resolve_referencing_aops,
)

__all__ = [
    "AopStructureUnavailable", "AopWikiSnapshot", "fetch_aop", "fetch_ke",
    "fetch_ker", "get_active_snapshot", "is_stub", "set_active_snapshot",
    "AdjacencyMissing", "AopWikiUnavailable", "resolve_referencing_aops",
]
