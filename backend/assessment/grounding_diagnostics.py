"""
Grounding diagnostics: log every step of span extraction and validation for root-cause analysis.

Off by default. A dump is written only when ``PONDER_GROUNDING_DEBUG`` is set, to a
mode 0700 directory on tmpfs (``/dev/shm`` where it exists), and it holds a SHA-256
and a length for anything that could be article text, never the text itself
(full-text plan, section 7). The directory is deleted at startup (``purge``).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger(__name__)

DEBUG_DIR_NAME = "ponder-grounding-debug"


def debug_enabled() -> bool:
    return (os.getenv("PONDER_GROUNDING_DEBUG") or "").strip().lower() in (
        "1", "true", "yes", "on")


def debug_dir() -> Path:
    """The dump directory: tmpfs where there is one, the temp dir otherwise."""
    base = Path("/dev/shm") if Path("/dev/shm").is_dir() else Path(tempfile.gettempdir())
    return base / DEBUG_DIR_NAME


def purge() -> None:
    """Delete any dump left by an earlier process. Called at startup."""
    shutil.rmtree(debug_dir(), ignore_errors=True)


def _ref(value: Any) -> dict | None:
    """A hash and a length in place of text that could come from an article."""
    if value is None:
        return None
    text = str(value)
    return {"sha256": hashlib.sha256(text.encode("utf-8", "replace")).hexdigest(),
            "length": len(text)}


def _category(reason: str) -> str:
    """The reason up to its first colon: the text after it quotes the paper."""
    return reason.split(":", 1)[0]


class GroundingDiagnosticsSession:
    """Log every step of the span-grounding loop for diagnosis."""

    def __init__(self, evaluation_id: str):
        self.evaluation_id = evaluation_id
        self.entries: list[dict] = []
        self.statement_count = 0
        self.accepted_count = 0
        self.rejected_count = 0
        self.rejection_reasons: dict[str, int] = {}

    def log_passage(self, pmcid: str, passage_text: str, passage_id: str = ""):
        """Log a passage being processed."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "passage_received",
            "pmcid": pmcid,
            "passage_id": passage_id,
            "length_chars": len(passage_text),
            "length_words": len(passage_text.split()),
            "text": _ref(passage_text),
        })

    def log_gemini_request(self, query: str, passage_length: int):
        """Log that Gemini is being called."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "gemini_request",
            "query": _ref(query),
            "passage_length": passage_length
        })

    def log_gemini_response(self, raw_response: str):
        """Log raw response from Gemini."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "gemini_response_raw",
            "response_length": len(raw_response),
            "response": _ref(raw_response),
            "is_json_like": raw_response.strip().startswith("{")
        })

    def log_json_parse(self, success: bool, parsed: Optional[dict] = None, error: str = ""):
        """Log JSON parsing attempt."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "json_parse",
            "success": success,
            "error": _ref(error) if error else "",
            "parsed_keys": list(parsed.keys()) if parsed else None
        })

    def log_validation_step(self, step_name: str, passed: bool, detail: str = "", expected: Any = None, actual: Any = None):
        """Log a validation step."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "validation_step",
            "step": step_name,
            "passed": passed,
            "detail": _category(detail),
            "expected": _ref(expected),
            "actual": _ref(actual),
        })

    def log_final_decision(self, accepted: bool, reason: str, statement_data: dict | None = None):
        """Log final accept/reject decision."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "final_decision",
            "accepted": accepted,
            "reason": _category(reason),
            "statement": _ref(statement_data) if statement_data else None,
        })
        self.statement_count += 1
        if accepted:
            self.accepted_count += 1
        else:
            self.rejected_count += 1
            # Track rejection reasons for summary
            key = _category(reason)
            self.rejection_reasons[key] = self.rejection_reasons.get(key, 0) + 1

    def save(self) -> str:
        """Write the dump when ``PONDER_GROUNDING_DEBUG`` is set; return its path
        or an empty string. The directory is 0700 and holds hashes, not text."""
        if not debug_enabled():
            return ""
        out_dir = debug_dir()
        out_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(out_dir, 0o700)
        output_file = out_dir / f"grounding_{self.evaluation_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        summary = {
            "evaluation_id": self.evaluation_id,
            "total_statements": self.statement_count,
            "accepted": self.accepted_count,
            "rejected": self.rejected_count,
            "acceptance_rate": self.accepted_count / self.statement_count if self.statement_count > 0 else 0,
            "acceptance_rate_percent": (self.accepted_count / self.statement_count * 100) if self.statement_count > 0 else 0,
            "top_rejection_reasons": dict(sorted(
                self.rejection_reasons.items(),
                key=lambda x: x[1],
                reverse=True
            )[:10]),
            "saved_at": datetime.utcnow().isoformat(),
            "log_entries": self.entries
        }
        fd = os.open(output_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(summary, f, indent=2)
        log.info("Grounding diagnostics saved to %s", output_file)
        return str(output_file)

    def acceptance_rate(self) -> float:
        """Return acceptance rate as percentage."""
        if self.statement_count == 0:
            return 0.0
        return (self.accepted_count / self.statement_count) * 100

    def summary(self) -> dict:
        """Return summary statistics."""
        return {
            "total_statements": self.statement_count,
            "accepted": self.accepted_count,
            "rejected": self.rejected_count,
            "acceptance_rate_percent": self.acceptance_rate(),
            "top_rejection_reasons": dict(sorted(
                self.rejection_reasons.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]),
        }
