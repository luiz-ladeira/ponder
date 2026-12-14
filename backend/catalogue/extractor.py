"""
NM-11: the methods-extraction agent.

One pass over one paper: render the prompt, call the model, verify every quote
against the text the model was given, and write the rows that survive with the
provenance of the call that produced them.

The verification is not a formality. A span that cannot be found in the body is
the single failure mode this agent has, and it is checked here rather than
trusted, in the same way the assessment path checks a grounded statement's
quote. A method whose quote cannot be located is DROPPED and counted, never
stored with the quote removed.

The model client is injected. No provider key exists in this environment
(``.env`` is masked), so every test below drives a stub; the agent's own logic
— rendering, verification, provenance, linking — is what runs.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from backend.catalogue import prompt as methods_prompt
from backend.catalogue.store import add_method, link_method_to_ke

log = logging.getLogger(__name__)

#: Whitespace differences between a model's quote and the body are not a
#: mismatch; a changed word is. Normalising before comparison is what keeps a
#: correct quote from being dropped for a line break.
_WS = re.compile(r"\s+")


def _normalise(text: str) -> str:
    return _WS.sub(" ", (text or "")).strip().lower()


@dataclass
class ExtractionResult:
    """What one pass over one paper produced, and what it could not."""
    run_id: str
    pmcid: str
    methods: list[dict] = field(default_factory=list)
    dropped_no_quote: int = 0
    dropped_quote_not_found: int = 0
    dropped_links_not_found: int = 0
    parse_error: str = ""

    def as_dict(self) -> dict:
        return {
            "run_id": self.run_id, "pmcid": self.pmcid,
            "methods": len(self.methods),
            "dropped_no_quote": self.dropped_no_quote,
            "dropped_quote_not_found": self.dropped_quote_not_found,
            "dropped_links_not_found": self.dropped_links_not_found,
            "parse_error": self.parse_error,
        }


class MethodsExtractor:
    """The agent. One paper in, verified method rows out."""

    def __init__(self, call_model, *, model_name: str = "") -> None:
        """``call_model(prompt: str) -> str`` returns the model's raw reply."""
        self._call = call_model
        self.model_name = model_name

    def extract(self, *, paragraphs: dict[str, str], key_events: list[dict],
                pmcid: str = "", pmid: str = "", doi: str = "",
                paper_title: str = "", jats_sha256: str = "",
                run_id: str | None = None) -> ExtractionResult:
        """Run one extraction pass. Writes nothing; returns verified rows.

        ``paragraphs`` maps paragraph id to its text — the same unit the
        assessment path grounds in, so a method's span is locatable by the same
        means a statement's span is.
        """
        run_id = run_id or str(uuid.uuid4())
        result = ExtractionResult(run_id=run_id, pmcid=pmcid)
        text = methods_prompt.render(
            key_events=key_events, paper_title=paper_title, pmcid=pmcid)
        sha = methods_prompt.prompt_sha256(text)

        try:
            payload = _parse(self._call(text))
        except Exception as exc:   # noqa: BLE001 — a bad reply is a recorded outcome
            result.parse_error = f"{exc.__class__.__name__}: {exc}"
            log.warning("methods extraction for %s produced no usable reply: %s",
                        pmcid or "(no pmcid)", exc)
            return result

        index = {pid: _normalise(body) for pid, body in paragraphs.items()}
        whole = " ".join(index.values())

        for raw in payload.get("methods") or []:
            quote = (raw.get("quote") or "").strip()
            para = (raw.get("paragraph_id") or "").strip()
            if not quote or not para:
                result.dropped_no_quote += 1
                continue
            if not _found(quote, para, index, whole):
                result.dropped_quote_not_found += 1
                log.info("dropping method %r: its quote is not in the body",
                         raw.get("title", ""))
                continue
            links = []
            for link in raw.get("key_events") or []:
                lquote = (link.get("quote") or "").strip()
                lpara = (link.get("paragraph_id") or "").strip()
                if lquote and not _found(lquote, lpara, index, whole):
                    result.dropped_links_not_found += 1
                    continue
                links.append({
                    "ke_id": str(link.get("ke_id") or "").strip(),
                    "relation": (link.get("relation") or "measures").strip(),
                    "quote": lquote,
                    "paragraph_id": lpara,
                })
            result.methods.append({
                "title": (raw.get("title") or "").strip(),
                "description": (raw.get("description") or "").strip(),
                "method_kind": _kind(raw.get("method_kind")),
                "endpoint": (raw.get("endpoint") or "").strip(),
                "test_system": (raw.get("test_system") or "").strip(),
                "quote": quote,
                "paragraph_id": para,
                "source_pmcid": pmcid or None,
                "source_pmid": pmid or None,
                "source_doi": doi or None,
                "jats_sha256": jats_sha256,
                "prompt_id": methods_prompt.PROMPT_ID,
                "prompt_sha256": sha,
                "model": self.model_name,
                "run_id": run_id,
                "key_events": [l for l in links if l["ke_id"]],
            })
        return result


def persist(conn, result: ExtractionResult, *, reuse_matcher=None) -> list[dict]:
    """Write an extraction's rows, reusing a method rather than copying it (NM-12).

    ``reuse_matcher(conn, row) -> method_id | None`` decides whether an
    extracted method is one the catalogue already holds. The default matches on
    the normalised title and test system within the catalogue, which is
    deliberately conservative: a false reuse merges two methods and is worse
    than a duplicate a curator can merge by hand.
    """
    matcher = reuse_matcher or _default_reuse_matcher
    stored: list[dict] = []
    for row in result.methods:
        existing = matcher(conn, row)
        if existing:
            method_id = existing
            log.info("method %r reused from %s rather than copied",
                     row["title"], method_id)
        else:
            method_id = add_method(conn, row)["id"]
        for link in row["key_events"]:
            link_method_to_ke(
                conn, method_id, link["ke_id"], relation=link["relation"],
                quote=link["quote"], paragraph_id=link["paragraph_id"],
                source_pmcid=row.get("source_pmcid"), linked_by="")
        stored.append({"method_id": method_id, "title": row["title"],
                       "reused": bool(existing),
                       "key_events": [l["ke_id"] for l in row["key_events"]]})
    return stored


def _default_reuse_matcher(conn, row: dict) -> str | None:
    """The method already in the catalogue with this title and test system."""
    found = conn.execute(
        "SELECT id FROM catalogue_method "
        "WHERE lower(trim(title))=? AND lower(trim(test_system))=? LIMIT 1",
        [row["title"].strip().lower(), row["test_system"].strip().lower()]).fetchone()
    return found[0] if found else None


def _kind(value) -> str:
    text = (value or "").strip().lower()
    return text if text in methods_prompt.METHOD_KINDS else "other"


def _found(quote: str, paragraph_id: str, index: dict[str, str], whole: str) -> bool:
    """Is this span in the body? The named paragraph first, then the whole text.

    A quote found in a DIFFERENT paragraph than the one named is accepted and
    the paragraph is what the model said; the alternative is dropping a correct
    quote because a model miscounted a paragraph id, which loses evidence to
    protect a pointer.
    """
    needle = _normalise(quote)
    if not needle:
        return False
    named = index.get(paragraph_id)
    if named and needle in named:
        return True
    return needle in whole


def _parse(reply: str) -> dict:
    """The JSON object in a model reply, with a fenced block tolerated."""
    text = (reply or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("the reply is not a JSON object")
    return payload
