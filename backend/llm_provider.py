"""LLM client layer — Anthropic Claude over the Messages API.

Ponder was originally written against the ``google-genai`` surface and this module
was an adapter that translated it to Anthropic. The Gemini provider has been
removed (Ponder plan, step 0.2): Claude is the only provider, the request types
are Ponder's own (:mod:`backend.llm_types`), and what remains here is one client
plus the translation from those types to Messages API bodies and back.

The call surface the pipeline uses is unchanged::

    response = client.models.generate_content(model=..., contents=..., config=...)
    response.text
    response.candidates[0].content.parts[i].function_call

Request translation:

    llm_types                             Anthropic Messages API
    ─────────────────────────             ──────────────────────────────────
    config.system_instruction          →  system
    config.max_output_tokens           →  max_tokens (required; floor below)
    config.response_mime_type="…json"  →  JSON-only system directive + first
                                          balanced JSON value extracted from text
    config.response_schema             →  output_config.format (json_schema)
    config.tools (FunctionDeclaration) →  tools[{name, description, input_schema}]
    config.tool_config mode ANY/AUTO   →  tool_choice {"type": "auto"} + a system
                                          directive (models after Opus 4.6 reject
                                          "any"/"tool" with a 400)
    Content(role="model"|"user")       →  messages[{"role": "assistant"|"user"}]
    Part.function_call                 →  content block {"type": "tool_use"}
    Part.function_response             →  content block {"type": "tool_result"}

    response.text                      ←  concatenated text blocks
    candidates[0].content.parts        ←  content blocks (tool_use → function_call)
    candidate.finish_reason            ←  stop_reason, mapped to the tokens the
                                          pipeline already tests for (MAX_TOKENS)

**There is no temperature.** It is deprecated upstream and models released after
Claude Opus 4.6 reject every value but 1.0 with a 400, so it was accepted and
silently dropped — while four module docstrings claimed a determinism it never
delivered. ``llm_types.GenerateContentConfig`` has no such field, so passing one is
now a ``TypeError`` at the call site rather than a no-op. Reproducibility has to be
bought elsewhere: in the output contract, the ordering and the span vocabulary.
Reasoning effort is set with ``ANTHROPIC_EFFORT`` (see ``_effort``).

Transport is ``httpx`` (already a Ponder dependency) rather than the ``anthropic``
SDK, so no new package is required. Transient upstream conditions (429, 5xx, 529
overloaded) are raised as :class:`LLMTransientError`, whose message deliberately
contains ``503 UNAVAILABLE`` so the existing ``[5,15,30]s`` backoff in
``assessor._gather`` and friends treats them as retryable without modification.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any

log = logging.getLogger(__name__)

PROVIDER_ANTHROPIC = "anthropic"
#: Kept as a one-element tuple so settings validation and the API keep a provider
#: axis; Gemini was removed in step 0.2 and Claude is the only entry.
PROVIDERS = (PROVIDER_ANTHROPIC,)

#: Settings/env key holding the active provider.
PROVIDER_SETTING = "LLM_PROVIDER"
#: Per-provider API-key setting names.
API_KEY_SETTING = {
    PROVIDER_ANTHROPIC: "ANTHROPIC_API_KEY",
}
#: Per-provider "single model picker" setting names.
MODEL_SETTING = {
    PROVIDER_ANTHROPIC: "ANTHROPIC_MODEL",
}

#: Models offered in the Settings picker (first entry = default).
PROVIDER_MODEL_CHOICES: dict[str, list[str]] = {
    PROVIDER_ANTHROPIC: ["claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"],
}

#: Per-stage defaults (see settings_mgr.get_model). Gather/extraction is mechanical
#: and runs on the cheapest capable model; the verdict does the reasoning.
ANTHROPIC_ROLE_DEFAULTS = {
    "extraction": "claude-haiku-5-5",
    "verdict": "claude-sonnet-5-5",
}

_ANTHROPIC_BASE_URL = "https://api.anthropic.com"
_ANTHROPIC_VERSION = "2023-06-01"
#: The Messages API requires max_tokens. Used when a call site
#: passes no max_output_tokens (e.g. the tool-calling gather loop).
_DEFAULT_MAX_TOKENS = 16384
#: Floor applied to every caller-supplied max_output_tokens. Adaptive thinking is on
#: by default on the current models and its tokens count against ``max_tokens`` even
#: when the thinking text is not returned, so the pipeline's inherited caps
#: (4096 / 8192) can be consumed by reasoning before any tool call or JSON body is
#: emitted. max_tokens is a ceiling, not a reservation: billing and OTPM count only
#: the tokens actually produced. Override with ANTHROPIC_MAX_TOKENS.
_MIN_MAX_TOKENS = 16384
#: output_config.effort — how many tokens Claude spends reasoning. Unset = the
#: model default (high on Sonnet 5.5, medium on Haiku 5.5). The docs recommend
#: medium/low for multistep tool use and latency-sensitive work. Thinking cannot be
#: disabled on the current reasoning models, so ANTHROPIC_EFFORT=low is the floor.
_EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")
_REQUEST_TIMEOUT_S = 600.0

_JSON_DIRECTIVE = (
    "Respond with a single valid JSON value and nothing else: no preamble, no "
    "explanation, no markdown code fences."
)


class LLMTransientError(RuntimeError):
    """Retryable upstream condition (429 / 5xx / overloaded).

    The message embeds ``503 UNAVAILABLE`` for historical reasons: the assessment
    code used to retry on that substring. Retry is now centralised in
    ``llm_concurrency.gated_generate``, which matches on the exception type.

    ``retry_after`` carries the server's own ``retry-after`` header in seconds when
    it sent one. A 429 means the limiter's estimate was optimistic, and the server
    knows better than any fixed backoff ladder how long to wait.
    """

    def __init__(self, *args: Any, retry_after: float | None = None) -> None:
        super().__init__(*args)
        self.retry_after = retry_after


class LLMProviderError(RuntimeError):
    """Non-retryable provider error (bad request, auth, unsupported model)."""


class LLMCallExhausted(RuntimeError):
    """Every retry of one LLM call failed.

    Distinct from :class:`LLMTransientError` so a call site can tell "the upstream
    hiccuped, and we handled it" from "we gave up". The 20-run study lost 0-19
    papers per run to 429s that were caught by a bare ``except Exception`` and
    counted as papers with no evidence; this exception exists so that an exhausted
    call is a recorded failure rather than a silent absence.
    """

    def __init__(self, message: str, *, attempts: int = 0,
                 last_error: BaseException | None = None) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.last_error = last_error


# ── provider / key / model resolution ────────────────────────────────────────

def _setting(key: str, default: str | None = None) -> str | None:
    """Read a setting via settings_mgr when importable, else from the environment."""
    try:
        from backend.api.settings_mgr import get_setting
        return get_setting(key, default)
    except Exception:  # noqa: BLE001 — settings not importable (unit tests) → env
        return os.environ.get(key) or default


def active_provider() -> str:
    """Return the configured provider id. Claude is the only provider.

    A stored ``LLM_PROVIDER=gemini`` from before step 0.2 resolves to Anthropic with
    a warning rather than an error, so an existing settings file keeps working.
    """
    raw = (_setting(PROVIDER_SETTING) or PROVIDER_ANTHROPIC).strip().lower()
    if raw in ("claude", "anthropic"):
        return PROVIDER_ANTHROPIC
    if raw in ("google", "gemini"):
        log.warning("%s=%r is no longer supported — the Gemini provider was removed. "
                    "Using %s.", PROVIDER_SETTING, raw, PROVIDER_ANTHROPIC)
        return PROVIDER_ANTHROPIC
    if raw:
        log.warning("Unknown %s=%r — using %s.", PROVIDER_SETTING, raw, PROVIDER_ANTHROPIC)
    return PROVIDER_ANTHROPIC


def api_key(provider: str | None = None) -> str:
    """API key for the active (or given) provider; empty string when unset."""
    prov = provider or active_provider()
    return (_setting(API_KEY_SETTING.get(prov, "ANTHROPIC_API_KEY")) or "").strip()


def default_model(role: str = "verdict", provider: str | None = None) -> str:
    """Model id for a pipeline stage, honouring Settings when available.

    Kept as a module-level helper so call sites resolve a stage-correct default
    rather than hardcoding one.
    """
    _ = provider or active_provider()
    try:
        from backend.api.settings_mgr import get_model
        return get_model(role)
    except Exception:  # noqa: BLE001 — settings not importable → static default
        return (os.environ.get("ANTHROPIC_MODEL")
                or ANTHROPIC_ROLE_DEFAULTS.get(role, "claude-sonnet-5-5"))


def is_anthropic_model(model: str | None) -> bool:
    """True for a Claude model id. Retained because call sites and tests still ask;
    with Gemini gone it is true for every model the pipeline runs."""
    return (model or "").lower().startswith("claude")


def make_client(key: str | None = None, provider: str | None = None) -> Any | None:
    """Build the LLM client, or ``None`` when no API key is configured.

    Returns an :class:`AnthropicClient` exposing the
    ``.models.generate_content()`` surface the pipeline calls.
    """
    prov = provider or active_provider()
    resolved = (key if key is not None else api_key(prov)) or ""
    if not resolved:
        log.warning("No API key configured for provider %s — LLM calls will be skipped.", prov)
        return None
    client = AnthropicClient(api_key=resolved)
    # Bound here, in the job's own context: the worker pools that use the client
    # later do not inherit contextvars.
    from backend.run_usage import CURRENT_RUN
    client.meter = CURRENT_RUN.get()
    return client


# ── response objects (the surface the pipeline reads) ────────────────────────

class _FunctionCall:
    __slots__ = ("args", "id", "name")

    def __init__(self, call_id: str, name: str, args: dict[str, Any]) -> None:
        self.id = call_id
        self.name = name
        self.args = args or {}

    def __repr__(self) -> str:  # pragma: no cover — debugging aid
        return f"_FunctionCall(name={self.name!r}, args={self.args!r})"


class _Part:
    """A response Part that also carries its original Anthropic block.

    The gather loop appends model parts straight back into the conversation
    history; keeping ``anthropic_block`` means the next request re-sends the exact
    block (including the ``tool_use`` id) instead of a lossy reconstruction.
    """

    __slots__ = ("anthropic_block", "function_call", "function_response", "text")

    def __init__(self, text: str | None = None, function_call: _FunctionCall | None = None,
                 function_response: Any | None = None, anthropic_block: dict | None = None) -> None:
        self.text = text
        self.function_call = function_call
        self.function_response = function_response
        self.anthropic_block = anthropic_block


class _Content:
    __slots__ = ("parts", "role")

    def __init__(self, role: str, parts: list[_Part]) -> None:
        self.role = role
        self.parts = parts


class _Candidate:
    __slots__ = ("content", "finish_reason", "index")

    def __init__(self, content: _Content, finish_reason: str | None) -> None:
        self.content = content
        self.finish_reason = finish_reason
        self.index = 0


class _Usage:
    __slots__ = ("cache_read_tokens", "cache_write_tokens", "candidates_token_count",
                 "model", "prompt_token_count", "total_token_count")

    def __init__(self, raw: dict[str, Any], model: str | None = None) -> None:
        self.prompt_token_count = int(raw.get("input_tokens") or 0)
        self.candidates_token_count = int(raw.get("output_tokens") or 0)
        # Input tokens do not include these two; they are priced separately.
        self.cache_read_tokens = int(raw.get("cache_read_input_tokens") or 0)
        self.cache_write_tokens = int(raw.get("cache_creation_input_tokens") or 0)
        self.model = model
        self.total_token_count = self.prompt_token_count + self.candidates_token_count


class AnthropicResponse:
    """The pipeline's view over one Messages API response."""

    def __init__(self, raw: dict[str, Any], json_mode: bool = False) -> None:
        self.raw = raw
        blocks = raw.get("content") or []
        parts: list[_Part] = []
        texts: list[str] = []
        for block in blocks:
            btype = block.get("type")
            if btype == "text":
                txt = block.get("text") or ""
                texts.append(txt)
                parts.append(_Part(text=txt, anthropic_block=block))
            elif btype == "tool_use":
                parts.append(_Part(
                    function_call=_FunctionCall(
                        block.get("id") or "", block.get("name") or "", block.get("input") or {},
                    ),
                    anthropic_block=block,
                ))
            elif btype == "thinking":
                # Preserved so a thinking block round-trips in history, but not text.
                parts.append(_Part(anthropic_block=block))
        joined = "".join(texts)
        self.text: str | None = _first_json_value(joined) if (json_mode and joined) else joined
        self.candidates = [_Candidate(
            _Content("model", parts), _map_stop_reason(raw.get("stop_reason")),
        )]
        self.usage_metadata = _Usage(raw.get("usage") or {}, model=raw.get("model"))

    @property
    def function_calls(self) -> list[_FunctionCall]:
        return [p.function_call for p in self.candidates[0].content.parts if p.function_call]


def _map_stop_reason(stop_reason: str | None) -> str | None:
    """Map an Anthropic stop_reason to the Gemini finish_reason token the code tests.

    ``assessor`` detects truncation with ``str(finish).endswith("MAX_TOKENS")``, so
    ``max_tokens`` must surface under that name.
    """
    return {
        "end_turn": "STOP",
        "stop_sequence": "STOP",
        "tool_use": "STOP",
        "pause_turn": "STOP",
        "max_tokens": "MAX_TOKENS",
        "refusal": "SAFETY",
        "model_context_window_exceeded": "MAX_TOKENS",
    }.get(stop_reason or "", (stop_reason or "").upper() or None)


_FENCE_RE = re.compile(r"^\s*```[a-zA-Z0-9_-]*\s*|\s*```\s*$")


def _first_json_value(text: str) -> str:
    """Return the first balanced JSON object/array in ``text``.

    Claude has no ``response_mime_type`` equivalent without a schema, so JSON-mode
    callers get a JSON-only directive plus this salvage step: strip markdown fences
    and slice out the first balanced ``{...}`` / ``[...]``. Returns the stripped
    input unchanged when no JSON value is found (callers already handle that).
    """
    stripped = _FENCE_RE.sub("", text.strip()).strip()
    start = min((i for i in (stripped.find("{"), stripped.find("[")) if i >= 0), default=-1)
    if start < 0:
        return stripped
    opener = stripped[start]
    closer = "}" if opener == "{" else "]"
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(stripped)):
        ch = stripped[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == opener:
            depth += 1
        elif ch == closer:
            depth -= 1
            if depth == 0:
                return stripped[start:i + 1]
    return stripped[start:]


# ── request translation ──────────────────────────────────────────────────────

_GENAI_TYPE_MAP = {
    "STRING": "string", "NUMBER": "number", "INTEGER": "integer",
    "BOOLEAN": "boolean", "ARRAY": "array", "OBJECT": "object", "NULL": "null",
}


def _type_name(value: Any) -> str:
    raw = getattr(value, "value", value)
    name = str(raw).split(".")[-1].upper()
    return _GENAI_TYPE_MAP.get(name, name.lower())


def schema_to_json_schema(schema: Any) -> dict[str, Any]:
    """Convert an :class:`llm_types.Schema` (or plain dict) to JSON Schema."""
    if schema is None:
        return {}
    if isinstance(schema, dict):
        out = dict(schema)
        if "type" in out:
            out["type"] = _type_name(out["type"])
        if isinstance(out.get("properties"), dict):
            out["properties"] = {k: schema_to_json_schema(v) for k, v in out["properties"].items()}
        if out.get("items") is not None:
            out["items"] = schema_to_json_schema(out["items"])
        return out
    out: dict[str, Any] = {}
    if getattr(schema, "type", None) is not None:
        out["type"] = _type_name(schema.type)
    for attr in ("description", "enum", "format"):
        val = getattr(schema, attr, None)
        if val:
            out[attr] = val
    props = getattr(schema, "properties", None)
    if props:
        out["properties"] = {k: schema_to_json_schema(v) for k, v in props.items()}
    required = getattr(schema, "required", None)
    if required:
        out["required"] = list(required)
    items = getattr(schema, "items", None)
    if items is not None:
        out["items"] = schema_to_json_schema(items)
    return out


def _closed_objects(node: Any) -> Any:
    """Set ``additionalProperties: false`` on every object of a JSON schema.

    The API refuses a structured-output schema whose objects leave it open.
    """
    if isinstance(node, dict):
        out = {k: _closed_objects(v) for k, v in node.items()}
        if out.get("type") == "object":
            out.setdefault("additionalProperties", False)
        return out
    if isinstance(node, list):
        return [_closed_objects(v) for v in node]
    return node


def tools_to_anthropic(tools: Any) -> list[dict[str, Any]]:
    """Convert :mod:`llm_types` ``Tool``/``FunctionDeclaration`` objects to Anthropic tools."""
    out: list[dict[str, Any]] = []
    for tool in tools or []:
        if isinstance(tool, dict) and "input_schema" in tool:
            out.append(tool)  # already Anthropic-shaped
            continue
        decls = getattr(tool, "function_declarations", None) or []
        for decl in decls:
            params = schema_to_json_schema(getattr(decl, "parameters", None))
            params.setdefault("type", "object")
            params.setdefault("properties", {})
            out.append({
                "name": getattr(decl, "name", ""),
                "description": getattr(decl, "description", "") or "",
                "input_schema": params,
            })
    return out


def _calling_mode(tool_config: Any) -> tuple[str, list[str]]:
    """Return (MODE, allowed_function_names) from an :class:`llm_types.ToolConfig`."""
    if tool_config is None:
        return "", []
    fcc = getattr(tool_config, "function_calling_config", None)
    mode = str(getattr(getattr(fcc, "mode", None), "value", getattr(fcc, "mode", ""))).upper()
    return mode.split(".")[-1], list(getattr(fcc, "allowed_function_names", None) or [])


def tool_choice_from(tool_config: Any) -> dict[str, Any] | None:
    """Map an :class:`llm_types.ToolConfig` to an Anthropic ``tool_choice``.

    Gemini's ``mode="ANY"`` (the model MUST call a tool) has no portable equivalent:
    the current reasoning models reject ``tool_choice`` ``any`` and ``tool`` with a
    400 ("not supported for this model"). The documented substitute is ``auto`` plus
    an explicit instruction, which :func:`forced_tool_directive` supplies — so ANY
    maps to ``auto`` here instead of failing the request.
    """
    mode, _allowed = _calling_mode(tool_config)
    if not mode:
        return None
    if mode == "NONE":
        return {"type": "none"}
    return {"type": "auto"}


def forced_tool_directive(tool_config: Any, tools: list[dict[str, Any]]) -> str | None:
    """System directive standing in for Gemini's forced-tool-call mode.

    Returns ``None`` unless the caller asked for ``mode="ANY"``; otherwise it names
    the callable tools so ``tool_choice: auto`` still yields a tool call per turn —
    the gather loop reads a prose-only turn as "evidence exhausted" and stops.
    """
    mode, allowed = _calling_mode(tool_config)
    if mode != "ANY":
        return None
    names = allowed or [t["name"] for t in tools]
    if not names:
        return None
    listed = ", ".join(f"`{n}`" for n in names)
    return (
        f"TOOL USE IS REQUIRED: respond by calling one of these tools - {listed}. "
        "Do not reply with prose instead of a tool call; only when there is nothing "
        "left to retrieve or add should you answer in a single short sentence."
    )


def _text_of(part: Any) -> str | None:
    txt = getattr(part, "text", None)
    return txt if isinstance(txt, str) and txt.strip() else None


def _blocks_for_part(part: Any, pending_tool_ids: list[str]) -> list[dict[str, Any]]:
    """Translate one :class:`llm_types.Part` into Anthropic content blocks."""
    block = getattr(part, "anthropic_block", None)
    if isinstance(block, dict):
        return [block]
    fc = getattr(part, "function_call", None)
    if fc is not None:
        return [{
            "type": "tool_use",
            "id": getattr(fc, "id", None) or f"toolu_{abs(hash((fc.name, str(fc.args)))) & 0xffffffff:08x}",
            "name": fc.name,
            "input": dict(getattr(fc, "args", None) or {}),
        }]
    fr = getattr(part, "function_response", None)
    if fr is not None:
        # FunctionResponse may carry no tool_use id; pair it with the
        # next unanswered tool_use from the preceding assistant turn (same order
        # the loop dispatched them in).
        tool_id = pending_tool_ids.pop(0) if pending_tool_ids else ""
        payload = getattr(fr, "response", None)
        if isinstance(payload, dict) and set(payload) == {"result"}:
            payload = payload["result"]
        content = payload if isinstance(payload, str) else json.dumps(payload, default=str)
        return [{"type": "tool_result", "tool_use_id": tool_id, "content": content}]
    txt = _text_of(part)
    return [{"type": "text", "text": txt}] if txt else []


def contents_to_messages(contents: Any) -> list[dict[str, Any]]:
    """Translate ``contents`` into Anthropic ``messages``.

    Accepts a bare prompt string, a list of strings, or a list of ``Content``
    objects whose parts hold text / function_call / function_response.
    """
    if contents is None:
        return []
    if isinstance(contents, str):
        return [{"role": "user", "content": contents}]
    items = list(contents) if isinstance(contents, (list, tuple)) else [contents]
    messages: list[dict[str, Any]] = []
    pending_tool_ids: list[str] = []
    for item in items:
        if isinstance(item, str):
            if item.strip():
                messages.append({"role": "user", "content": item})
            continue
        role = str(getattr(item, "role", "user") or "user").lower()
        role = "assistant" if role == "model" else "user"
        parts = getattr(item, "parts", None)
        if parts is None:  # a bare Part handed in directly
            parts = [item]
        blocks: list[dict[str, Any]] = []
        for part in parts:
            blocks.extend(_blocks_for_part(part, pending_tool_ids))
        if not blocks:
            continue
        if role == "assistant":
            pending_tool_ids = [b["id"] for b in blocks if b.get("type") == "tool_use"]
        # tool_result blocks must lead the user turn that answers a tool call
        blocks.sort(key=lambda b: 0 if b.get("type") == "tool_result" else 1)
        if messages and messages[-1]["role"] == role and isinstance(messages[-1]["content"], list):
            messages[-1]["content"].extend(blocks)
        else:
            messages.append({"role": role, "content": blocks})
    return messages


def _max_tokens_for(config: Any) -> int:
    """Resolve max_tokens: caller value floored to leave room for thinking."""
    env = os.environ.get("ANTHROPIC_MAX_TOKENS", "").strip()
    floor = int(env) if env.isdigit() and int(env) > 0 else _MIN_MAX_TOKENS
    requested = int(getattr(config, "max_output_tokens", None) or 0) if config is not None else 0
    return max(requested, floor)


def _effort(profile: str | None = None) -> str | None:
    """Configured reasoning effort, or ``None`` to use the model default.

    ``profile`` selects a per-profile override (``<PROFILE>_EFFORT``) before the
    process-wide setting. One variable for the whole process cannot express "be
    careful quoting and quick summarising", which is the actual shape of this
    pipeline: the extractor is high-volume and mechanical, the appraiser applies a
    rubric to a small evidence set.
    """
    if profile:
        from backend.llm_profiles import _effort_for
        scoped = _effort_for(profile)
        if scoped:
            return scoped
    raw = (os.environ.get("ANTHROPIC_EFFORT") or "").strip().lower()
    if not raw:
        return None
    if raw not in _EFFORT_LEVELS:
        log.warning("Ignoring ANTHROPIC_EFFORT=%r — expected one of %s.",
                    raw, ", ".join(_EFFORT_LEVELS))
        return None
    return raw


def _system_text(config: Any, json_mode: bool) -> str | None:
    raw = getattr(config, "system_instruction", None) if config is not None else None
    if isinstance(raw, (list, tuple)):
        raw = "\n".join(str(getattr(x, "text", x)) for x in raw)
    text = (str(raw).strip() if raw else "")
    if json_mode:
        text = f"{text}\n\n{_JSON_DIRECTIVE}".strip()
    return text or None


# ── Anthropic client ─────────────────────────────────────────────────────────

class _AnthropicModels:
    def __init__(self, client: AnthropicClient) -> None:
        self._client = client

    def generate_content(self, *, model: str, contents: Any, config: Any = None) -> AnthropicResponse:
        """Messages API call shaped like the pipeline's ``generate_content``."""
        mime = (getattr(config, "response_mime_type", None) or "") if config is not None else ""
        response_schema = getattr(config, "response_schema", None) if config is not None else None
        json_mode = "json" in mime.lower()

        body: dict[str, Any] = {
            "model": model,
            "max_tokens": _max_tokens_for(config),
            "messages": contents_to_messages(contents),
        }
        output_config: dict[str, Any] = {}
        effort = _effort()
        if effort:
            output_config["effort"] = effort
        system = _system_text(config, json_mode and response_schema is None)
        # There is no temperature to forward: ``llm_types.GenerateContentConfig``
        # does not define one, because the Messages API rejects every value but 1.0
        # on models after Claude Opus 4.6. See the module docstring.
        tools = tools_to_anthropic(getattr(config, "tools", None) if config is not None else None)
        if tools:
            body["tools"] = tools
            tool_config = getattr(config, "tool_config", None)
            choice = tool_choice_from(tool_config)
            if choice:
                body["tool_choice"] = choice
            directive = forced_tool_directive(tool_config, tools)
            if directive:
                system = f"{system}\n\n{directive}".strip() if system else directive
        if system:
            body["system"] = system
        if json_mode and response_schema is not None:
            output_config["format"] = {
                "type": "json_schema",
                "schema": _closed_objects(schema_to_json_schema(response_schema)),
            }
        if output_config:
            body["output_config"] = output_config
        raw = self._client.post_messages(body)
        return AnthropicResponse(raw, json_mode=json_mode)


class AnthropicClient:
    """Minimal Messages API client with the ``client.models.generate_content`` surface.

    Thread-safe: one pooled ``httpx.Client`` shared by the assessment thread pool.
    """

    def __init__(self, api_key: str, base_url: str | None = None,
                 timeout: float = _REQUEST_TIMEOUT_S) -> None:
        self._api_key = api_key
        self._base_url = (base_url or os.environ.get("ANTHROPIC_BASE_URL")
                          or _ANTHROPIC_BASE_URL).rstrip("/")
        self._timeout = timeout
        self._http: Any | None = None
        #: The run this client's calls count against (see ``make_client``).
        self.meter: Any | None = None
        self.models = _AnthropicModels(self)

    # -- transport -----------------------------------------------------------
    def _client(self) -> Any:
        if self._http is None:
            import httpx
            self._http = httpx.Client(
                timeout=httpx.Timeout(self._timeout, connect=15.0),
                limits=httpx.Limits(max_connections=32, max_keepalive_connections=16),
            )
        return self._http

    def close(self) -> None:
        if self._http is not None:
            self._http.close()
            self._http = None

    def post_messages(self, body: dict[str, Any], max_attempts: int = 2) -> dict[str, Any]:
        """POST /v1/messages, honouring ``retry-after`` once before giving up.

        Raises :class:`LLMTransientError` for retryable upstream states so the
        pipeline's own backoff can take over, and :class:`LLMProviderError` otherwise.
        """
        import httpx
        url = f"{self._base_url}/v1/messages"
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": _ANTHROPIC_VERSION,
            "content-type": "application/json",
        }
        last_exc: Exception | None = None
        for attempt in range(max_attempts):
            try:
                resp = self._client().post(url, json=body, headers=headers)
            except httpx.HTTPError as exc:  # network/timeout → retryable
                last_exc = LLMTransientError(f"503 UNAVAILABLE — transport error: {exc}")
                if attempt + 1 < max_attempts:
                    time.sleep(2.0)
                    continue
                raise last_exc from exc
            if resp.status_code == 200:
                return resp.json()
            detail = _error_detail(resp)
            if resp.status_code in (408, 409, 429, 500, 502, 503, 504, 529):
                wait = _retry_after(resp)
                last_exc = LLMTransientError(
                    f"503 UNAVAILABLE — Claude API {resp.status_code}: {detail}",
                    retry_after=wait,
                )
                if attempt + 1 < max_attempts:
                    time.sleep(min(wait, 30.0))
                    continue
                raise last_exc
            raise LLMProviderError(f"Claude API {resp.status_code}: {detail}")
        raise last_exc or LLMProviderError("Claude API request failed")


def _error_detail(resp: Any) -> str:
    try:
        payload = resp.json()
    except Exception:  # noqa: BLE001 — non-JSON error body
        return (getattr(resp, "text", "") or "")[:300]
    err = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(err, dict):
        return f"{err.get('type', '')}: {err.get('message', '')}".strip(": ")
    return json.dumps(payload)[:300]


def _retry_after(resp: Any) -> float:
    raw = (getattr(resp, "headers", {}) or {}).get("retry-after")
    try:
        return float(raw)
    except (TypeError, ValueError):
        return 5.0
