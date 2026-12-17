"""
Turn an issued Europe PMC search into the record of that search.

``search_articles`` reports what it sent through its ``resolved`` out-parameter;
this builds the ``RetrievalSpec`` for one arm from it, so neither the API job nor
the CLI orchestrator has to reconstruct a query string it did not assemble.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.models.evaluation import RetrievalSpec

#: Manifest/spec source tags. One per search arm, so a paper in the corpus
#: manifest can be traced back to the search that produced it.
SOURCE_MAIN = "epmc-search"
SOURCE_BP_RELAXED = "epmc-bp-relaxed"
SOURCE_AXIS = "epmc-axis"
SOURCE_COUNTER = "epmc-counter"


def axis_source(axis_key: str) -> str:
    """The source tag for one applicability/empirical axis pass."""
    return f"{SOURCE_AXIS}:{axis_key}" if axis_key else SOURCE_AXIS


def spec_from_resolved(
    resolved: dict | None,
    *,
    source: str = SOURCE_MAIN,
    epmc_total_hit_count: int | None = None,
    retrieved_at: datetime | None = None,
) -> RetrievalSpec:
    """One ``RetrievalSpec``, sha stamped, from a ``search_articles`` out-dict.

    Unknown keys in ``resolved`` are ignored (it also carries the legacy
    ``query`` / ``date_filter`` aliases), and a missing key leaves the model
    default in place rather than inventing a value.
    """
    payload = {
        key: value for key, value in (resolved or {}).items()
        if key in RetrievalSpec.model_fields
    }
    payload["source"] = source
    payload["epmc_total_hit_count"] = epmc_total_hit_count
    payload["retrieved_at"] = retrieved_at or datetime.now(timezone.utc)
    return RetrievalSpec(**payload).stamp_sha256()
