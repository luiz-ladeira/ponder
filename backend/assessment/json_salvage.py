"""Reading a model's JSON reply when it is not quite JSON.

Three failure modes were costing whole sections of an assessment, all of them
silent:

1. **Literal control characters inside strings.** ``json.loads`` defaults to
   ``strict=True``, which rejects a raw newline or tab inside a string literal.
   Several prompts ask for multi-paragraph prose *inside* a JSON string, so a
   well-formed, complete, useful reply was being thrown away for a reason the
   prompt itself had invited. This is what replaced 10 of the 20 study runs' KER
   descriptions with a 23-33 word template while the other 10 carried 377-556
   words of real prose.

2. **Truncation at max_tokens.** A reply cut mid-array is not recoverable by
   ``json.loads``, but its valid prefix is: 40 of 45 extracted statements are
   worth more than zero. ``raw_decode`` reads the longest valid prefix, and the
   objects completed before the cut are kept.

3. **Prose around the JSON.** Handled upstream by the provider's
   ``_first_json_value`` on the Anthropic path; repeated here because this module
   is also reached by paths that do not go through it.

Every salvage is reported, never silent: the caller receives a note describing
what had to be repaired, so a record can say "40 statements, reply truncated,
count is a floor" instead of showing 40 as if that were the finding.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

log = logging.getLogger(__name__)

_FENCE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.I)


class SalvageResult:
    """A parsed payload plus what it cost to parse it."""

    __slots__ = ("payload", "note", "kind", "recovered", "lost_tail")

    def __init__(self, payload: Any, *, note: str = "", kind: str = "clean",
                 recovered: int = 0, lost_tail: bool = False) -> None:
        self.payload = payload
        #: Human-readable account of the repair, for the record and the operator.
        self.note = note
        #: "clean" | "control_chars" | "fenced" | "truncated" | "unparseable"
        self.kind = kind
        #: How many list items survived a truncation salvage.
        self.recovered = recovered
        #: True when the reply was cut off, so the payload is a PREFIX of what the
        #: model intended to send. A count taken from it is a floor, not a total.
        self.lost_tail = lost_tail

    def __bool__(self) -> bool:
        return self.payload not in (None, {}, [])

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<SalvageResult kind={self.kind} recovered={self.recovered}>"


def _strip_fence(text: str) -> str:
    return _FENCE.sub("", text).strip()


def _salvage_truncated_array(text: str, key: str | None) -> tuple[list | None, int]:
    """Recover the completed objects from a cut-off ``{"key": [ ... ``.

    Walks the array element by element with ``raw_decode``, keeping every object
    that closed before the cut. Returns ``(items, count)`` or ``(None, 0)``.
    """
    if key:
        m = re.search(r'"' + re.escape(key) + r'"\s*:\s*\[', text)
        start = m.end() if m else None
    else:
        i = text.find("[")
        start = i + 1 if i >= 0 else None
    if start is None:
        return None, 0

    decoder = json.JSONDecoder(strict=False)
    items: list = []
    pos = start
    n = len(text)
    while pos < n:
        while pos < n and text[pos] in " \t\r\n,":
            pos += 1
        if pos >= n or text[pos] == "]":
            break
        try:
            obj, end = decoder.raw_decode(text, pos)
        except ValueError:
            break                      # the element at `pos` is the truncated one
        items.append(obj)
        pos = end
    return (items, len(items)) if items else (None, 0)


def parse_json_payload(text: str | None, *, list_key: str | None = None,
                       finish_reason: str | None = None) -> SalvageResult:
    """Parse a model reply into JSON, repairing what can be repaired.

    ``list_key`` names the array to salvage from a truncated reply (e.g.
    ``"statements"``, ``"records"``). ``finish_reason`` is the provider's stop
    reason, used to describe a truncation accurately rather than infer it.
    """
    raw = (text or "").strip()
    truncated_flag = str(finish_reason or "").upper().endswith("MAX_TOKENS")
    if not raw:
        note = ("The model returned an empty reply"
                + (" after hitting its output-token ceiling." if truncated_flag else "."))
        return SalvageResult({}, note=note,
                             kind="truncated" if truncated_flag else "unparseable")

    # 1. Strict, as the contract intends.
    try:
        return SalvageResult(json.loads(raw))
    except ValueError:
        pass

    # 2. Fenced or prose-wrapped.
    stripped = _strip_fence(raw)
    if stripped != raw:
        try:
            return SalvageResult(
                json.loads(stripped), kind="fenced",
                note="The reply was wrapped in a markdown code fence, which was stripped.",
            )
        except ValueError:
            pass

    # 3. Literal control characters inside strings - the prompts ask for prose, so
    #    this is the model doing as it was told.
    try:
        payload = json.loads(stripped, strict=False)
        return SalvageResult(
            payload, kind="control_chars",
            note=("The reply contained literal newlines or tabs inside JSON strings "
                  "(strict JSON forbids them). It was read with strict=False; no "
                  "content was discarded."),
        )
    except ValueError:
        pass

    # 4. Truncated: keep the valid prefix.
    items, count = _salvage_truncated_array(stripped, list_key)
    if items:
        why = ("the reply hit its output-token ceiling"
               if truncated_flag else "the reply ended mid-value")
        return SalvageResult(
            {list_key: items} if list_key else items,
            kind="truncated", recovered=count, lost_tail=True,
            note=(f"The reply could not be parsed because {why}. "
                  f"{count} complete item(s) were recovered from the valid prefix; "
                  f"an unknown number were lost, so this count is a floor, not a total."),
        )

    return SalvageResult(
        {}, kind="truncated" if truncated_flag else "unparseable",
        note=("The reply hit its output-token ceiling and nothing could be recovered."
              if truncated_flag else
              "The reply was not valid JSON and nothing could be recovered from it."),
    )


def finish_reason_of(response: Any) -> str | None:
    """The provider's stop reason, or None. Defensive: a response shim may carry no
    candidates at all."""
    try:
        cands = getattr(response, "candidates", None) or []
        if not cands:
            return None
        return getattr(cands[0], "finish_reason", None)
    except Exception:   # noqa: BLE001 - accounting must never break a call
        return None
