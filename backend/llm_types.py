"""Ponder's own LLM request types — the request surface the pipeline builds.

Ponder was originally written against ``google-genai``, so every call site built
``google.genai.types`` objects and ``llm_provider`` translated them into Anthropic
Messages API bodies. With the Gemini provider removed (Ponder plan, step 0.2),
carrying a Google SDK purely for its request dataclasses would mean a dependency
whose only remaining job is to be converted away from.

These are those dataclasses, owned here, with **the same attribute names** the
converters in ``llm_provider`` already read (``system_instruction``,
``max_output_tokens``, ``response_mime_type``, ``response_schema``, ``tools``,
``tool_config``, ``function_declarations``, ``parameters``, ``function_call``,
``function_response``, ...). The converters are duck-typed via ``getattr``, so they
work on these objects unchanged and the migration at each call site is the import
line.

Deliberate differences from the Google originals:

* ``temperature`` is **not** a field. It was accepted and silently dropped by the
  Anthropic adapter — the Messages API rejects every value but 1.0 on models after
  Claude Opus 4.6 — and four module docstrings claimed a determinism it never
  delivered. A field that cannot be honoured should not be offerable; removing it
  turns a silent no-op into an immediate ``TypeError`` at the call site.
* ``thinking_config`` is **not** a field. It existed only for Gemini and resolved to
  ``None`` for every Claude model. Reasoning effort is set with ``ANTHROPIC_EFFORT``.
* ``Type`` carries JSON Schema spellings directly rather than Google's enum.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class Type:
    """JSON Schema type names, spelled as the pipeline's call sites reference them."""

    STRING = "string"
    NUMBER = "number"
    INTEGER = "integer"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"
    NULL = "null"


@dataclass
class Schema:
    """A parameter or response schema. ``type`` takes a :class:`Type` constant."""

    type: str | None = None
    description: str | None = None
    properties: dict[str, "Schema"] | None = None
    required: list[str] | None = None
    items: "Schema | None" = None
    enum: list[str] | None = None
    format: str | None = None


@dataclass
class FunctionDeclaration:
    name: str = ""
    description: str = ""
    parameters: Schema | dict[str, Any] | None = None


@dataclass
class Tool:
    function_declarations: list[FunctionDeclaration] = field(default_factory=list)


@dataclass
class FunctionCallingConfig:
    """``mode`` is one of ANY / AUTO / NONE.

    Note that Anthropic models released after Claude Opus 4.6 reject
    ``tool_choice`` of ``any``/``tool``; ``llm_provider.tool_choice_from`` maps ANY
    to ``{"type": "auto"}`` plus a system directive naming the required tool.
    """

    mode: str = "AUTO"
    allowed_function_names: list[str] = field(default_factory=list)


@dataclass
class ToolConfig:
    function_calling_config: FunctionCallingConfig | None = None


@dataclass
class FunctionCall:
    name: str = ""
    args: dict[str, Any] = field(default_factory=dict)
    id: str | None = None


@dataclass
class FunctionResponse:
    name: str = ""
    response: dict[str, Any] = field(default_factory=dict)
    id: str | None = None


@dataclass
class Part:
    text: str | None = None
    function_call: FunctionCall | None = None
    function_response: FunctionResponse | None = None


@dataclass
class Content:
    """One conversation turn. ``role`` is ``"user"`` or ``"model"``.

    ``"model"`` is kept as the pipeline's spelling (it is what every call site and
    test writes); ``llm_provider.contents_to_messages`` maps it to Anthropic's
    ``"assistant"``.
    """

    role: str = "user"
    parts: list[Part] = field(default_factory=list)


@dataclass
class GenerateContentConfig:
    """Per-call configuration.

    There is no ``temperature`` and no ``thinking_config`` — see the module
    docstring for why.
    """

    system_instruction: Any = None
    max_output_tokens: int | None = None
    response_mime_type: str | None = None
    response_schema: Any = None
    tools: list[Tool] | None = None
    tool_config: ToolConfig | None = None


__all__ = [
    "Content", "FunctionCall", "FunctionCallingConfig", "FunctionDeclaration",
    "FunctionResponse", "GenerateContentConfig", "Part", "Schema", "Tool",
    "ToolConfig", "Type",
]
