"""Compatibility shim. The AOP-Wiki code moved to ``backend.sources.aopwiki`` (NA-19).

Kept for one release so that an external script or a pinned import keeps
working. Nothing in ``backend/`` should import from here: the isolation test
asserts it, and this module is removed at the release after the one that
introduces it.
"""

import warnings

from backend.sources.aopwiki import (
    AdjacencyMissing,
    AopStructureUnavailable,
    AopWikiSnapshot,
    AopWikiUnavailable,
    fetch_aop,
    fetch_ke,
    fetch_ker,
    get_active_snapshot,
    is_stub,
    resolve_referencing_aops,
    set_active_snapshot,
)

warnings.warn(
    "backend.ingestion has moved to backend.sources.aopwiki and is kept for one "
    "release only (NA-19).",
    DeprecationWarning,
    stacklevel=2,
)

__all__ = [
    "fetch_ker", "fetch_ke", "fetch_aop", "AopStructureUnavailable",
    "AopWikiSnapshot", "is_stub",
    "set_active_snapshot", "get_active_snapshot",
    "resolve_referencing_aops", "AopWikiUnavailable", "AdjacencyMissing",
]
