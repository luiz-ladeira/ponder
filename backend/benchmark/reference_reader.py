"""The graded AOP-Wiki reference, re-exported (NA-19).

The parsing moved to :mod:`backend.sources.aopwiki.graded_reference`: reading
the AOP-Wiki XML is knowledge of one source, and NA-19 puts all of that under
``backend/sources/``. ``tests/unit/test_source_isolation.py`` is what keeps it
there. This module stays so that ST-02's and ST-03's scripts, and anything the
benchmark lane pinned, keep the import path they were written against.
"""

from backend.sources.aopwiki.graded_reference import (
    ENDORSED,
    GRADED_FIELDS,
    UNDER_REVIEW,
    ReferenceGrading,
    SnapshotIdentity,
    default_snapshot_path,
    read_gradings,
    snapshot_identity,
    universe_census,
)

__all__ = [
    "ENDORSED", "GRADED_FIELDS", "UNDER_REVIEW", "ReferenceGrading",
    "SnapshotIdentity", "default_snapshot_path", "read_gradings",
    "snapshot_identity", "universe_census",
]
