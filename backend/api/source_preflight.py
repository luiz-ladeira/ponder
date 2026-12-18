"""The check made before an assessment job is created (searches and downloads)."""

from __future__ import annotations

import asyncio

from fastapi import HTTPException

from backend.retrieval import source_status
from backend.retrieval.epmc import replay_mode

FALLBACK_NOTICE = "Downloading papers from NCBI PMC, an equivalent source."


async def preflight_sources() -> str | None:
    """Refuse (503) when the literature sources cannot serve an assessment.

    Returns an informational line for the job's progress when Europe PMC full text
    is down and NCBI PMC will serve instead, else None. A replay reads stored runs
    and is not checked.
    """
    if replay_mode():
        return None
    status = await asyncio.to_thread(
        source_status.get_status, False, source_status.START_MAX_AGE)
    if not status["assessment_possible"]:
        raise HTTPException(503, status["message"])
    if (status["europe_pmc"]["fulltext"] != "up"
            and status["ncbi_pmc"]["fulltext"] == "up"):
        return FALLBACK_NOTICE
    return None
