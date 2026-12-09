"""
Grounding diagnostics: log every step of span extraction and validation for root-cause analysis.
Outputs JSON to /tmp/grounding_logs/ with detailed per-statement entries and summary statistics.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger(__name__)


class GroundingDiagnosticsSession:
    """Log every step of the span-grounding loop for diagnosis."""

    def __init__(self, evaluation_id: str, output_dir: str = "/tmp/grounding_logs"):
        self.evaluation_id = evaluation_id
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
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
            "preview": passage_text[:150]
        })

    def log_gemini_request(self, query: str, passage_length: int):
        """Log that Gemini is being called."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "gemini_request",
            "query_preview": query[:100],
            "passage_length": passage_length
        })

    def log_gemini_response(self, raw_response: str):
        """Log raw response from Gemini."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "gemini_response_raw",
            "response_length": len(raw_response),
            "response_preview": raw_response[:300],
            "is_json_like": raw_response.strip().startswith("{")
        })

    def log_json_parse(self, success: bool, parsed: Optional[dict] = None, error: str = ""):
        """Log JSON parsing attempt."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "json_parse",
            "success": success,
            "error": error,
            "parsed_keys": list(parsed.keys()) if parsed else None
        })

    def log_validation_step(self, step_name: str, passed: bool, detail: str = "", expected: Any = None, actual: Any = None):
        """Log a validation step."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "validation_step",
            "step": step_name,
            "passed": passed,
            "detail": detail,
            "expected": str(expected)[:200] if expected is not None else None,
            "actual": str(actual)[:200] if actual is not None else None
        })

    def log_final_decision(self, accepted: bool, reason: str, statement_data: dict | None = None):
        """Log final accept/reject decision."""
        self.entries.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": "final_decision",
            "accepted": accepted,
            "reason": reason,
            "statement_preview": str(statement_data)[:200] if statement_data else None
        })
        self.statement_count += 1
        if accepted:
            self.accepted_count += 1
        else:
            self.rejected_count += 1
            # Track rejection reasons for summary
            self.rejection_reasons[reason] = self.rejection_reasons.get(reason, 0) + 1

    def save(self) -> str:
        """Save diagnostics to JSON file and return path."""
        output_file = self.output_dir / f"grounding_{self.evaluation_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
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
        with open(output_file, "w") as f:
            json.dump(summary, f, indent=2)
        log.info(f"Grounding diagnostics saved to {output_file}")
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
