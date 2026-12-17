"""Plain-text session log of an AOP or key-event assessment: its progress messages."""
from __future__ import annotations

from datetime import UTC, datetime

from backend.app_info import APP_NAME, APP_VERSIONED


def render_progress_log(kind: str, label: str, record) -> str:
    """``kind`` is 'AOP' or 'Key event'; ``label`` names the item, e.g. 'AOP 42'."""
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"{APP_NAME} - Session Log", f"Version:    {APP_VERSIONED}",
             f"Exported:   {now}", f"{kind}:".ljust(12) + label,
             f"Assessment: {record.id} (version {record.version})", "", "PROGRESS LOG"]
    lines += [f"  {m}" for m in (record.progress_log or [])] or ["  (no messages were recorded)"]
    degradations = getattr(record, "degradations", None)
    if degradations:
        lines += ["", "WHAT THE RUN DID DIFFERENTLY FROM ITS CONFIGURATION"]
        lines += [f"  {d}" for d in degradations]
    return "\n".join(lines) + "\n"
