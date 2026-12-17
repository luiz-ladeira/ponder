"""Unit tests for the provider-agnostic LLM layer (backend/llm_provider.py).

Covers the Anthropic adapter's two contracts:
  1. Request translation — an ``llm_types.GenerateContentConfig`` (system
     instruction, JSON mime type, tools, tool_config) becomes a valid Messages API
     body, including the tool_use/tool_result round trip the gather loop depends on.
  2. Response translation — Messages API content blocks surface through the
     ``response.text`` / ``candidates[0].content.parts[].function_call`` surface the
     assessment code already reads, with stop_reason mapped to the Gemini
     finish_reason tokens (MAX_TOKENS) the truncation guards test for.

HTTP is mocked with pytest-httpx; no API key or network is involved.
"""

from __future__ import annotations

import json

import pytest
from backend import llm_types as types

from backend.llm_provider import (
    PROVIDER_ANTHROPIC,
    AnthropicClient,
    forced_tool_directive,
    LLMProviderError,
    LLMTransientError,
    _first_json_value,
    active_provider,
    api_key,
    contents_to_messages,
    make_client,
    tool_choice_from,
    tools_to_anthropic,
)

MESSAGES_URL = "https://api.anthropic.com/v1/messages"


def _reply(blocks: list[dict], stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": blocks,
        "stop_reason": stop_reason,
        "usage": {"input_tokens": 1200, "output_tokens": 64},
    }


@pytest.fixture(autouse=True)
def _no_env_proxy(monkeypatch):
    """httpx reads proxy settings from the environment; a SOCKS proxy in the dev
    shell would otherwise require httpx[socks] just to build a mocked client."""
    for var in ("ALL_PROXY", "all_proxy", "HTTP_PROXY", "http_proxy",
                "HTTPS_PROXY", "https_proxy"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def client() -> AnthropicClient:
    return AnthropicClient(api_key="test-key")


# ── provider / key resolution ────────────────────────────────────────────────

def test_active_provider_defaults_to_anthropic(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.setattr("backend.llm_provider._setting", lambda key, default=None: None)
    assert active_provider() == PROVIDER_ANTHROPIC


@pytest.mark.parametrize("raw,expected", [
    ("anthropic", PROVIDER_ANTHROPIC),
    ("claude", PROVIDER_ANTHROPIC),
    ("ANTHROPIC", PROVIDER_ANTHROPIC),
    # A settings.json written before the Gemini provider was removed must still
    # start the app rather than erroring; both aliases resolve to Claude.
    ("gemini", PROVIDER_ANTHROPIC),
    ("google", PROVIDER_ANTHROPIC),
    ("nonsense", PROVIDER_ANTHROPIC),   # unknown → the only provider
])
def test_active_provider_aliases(monkeypatch, raw, expected):
    monkeypatch.setattr("backend.llm_provider._setting",
                        lambda key, default=None: raw if key == "LLM_PROVIDER" else None)
    assert active_provider() == expected


def test_api_key_resolves_anthropic(monkeypatch):
    store = {"ANTHROPIC_API_KEY": "a-key", "LLM_PROVIDER": "anthropic"}
    monkeypatch.setattr("backend.llm_provider._setting",
                        lambda key, default=None: store.get(key, default))
    assert api_key() == "a-key"
    assert api_key(PROVIDER_ANTHROPIC) == "a-key"


def test_config_has_no_temperature_field():
    """temperature is rejected by the Messages API on current models, so the
    request type must not offer it — a silent no-op became a TypeError."""
    import dataclasses
    from backend import llm_types
    fields = {f.name for f in dataclasses.fields(llm_types.GenerateContentConfig)}
    assert "temperature" not in fields
    assert "thinking_config" not in fields
    with pytest.raises(TypeError):
        llm_types.GenerateContentConfig(temperature=0.0)


def test_make_client_without_key_returns_none(monkeypatch):
    monkeypatch.setattr("backend.llm_provider._setting", lambda key, default=None: None)
    assert make_client("", PROVIDER_ANTHROPIC) is None


def test_make_client_anthropic(monkeypatch):
    assert isinstance(make_client("a-key", PROVIDER_ANTHROPIC), AnthropicClient)


# ── JSON salvage (Claude has no response_mime_type without a schema) ─────────

@pytest.mark.parametrize("raw,expected", [
    ('{"a": 1}', '{"a": 1}'),
    ('```json\n{"a": 1}\n```', '{"a": 1}'),
    ('Here is the result:\n{"a": {"b": [1, 2]}}\nHope that helps.', '{"a": {"b": [1, 2]}}'),
    ('[0, 3, 7]', '[0, 3, 7]'),
    ('{"q": "a } brace \\" inside a string"}', '{"q": "a } brace \\" inside a string"}'),
    ('no json at all', 'no json at all'),
])
def test_first_json_value(raw, expected):
    assert _first_json_value(raw) == expected


# ── request translation ─────────────────────────────────────────────────────

def test_json_call_builds_messages_body(httpx_mock, client):
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply([{"type": "text", "text": '```json\n{"ok": true}\n```'}]))
    resp = client.models.generate_content(
        model="claude-sonnet-5-5",
        contents="Rate this evidence.",
        config=types.GenerateContentConfig(
            max_output_tokens=8192,
            response_mime_type="application/json",
            system_instruction="You are a causality assessor.",
        ),
    )
    body = json.loads(httpx_mock.get_requests()[0].content)
    assert body["model"] == "claude-sonnet-5-5"
    # the inherited 8192 is floored so adaptive thinking cannot eat the whole budget
    assert body["max_tokens"] >= 16384
    # temperature is rejected upstream (models after Opus 4.6 accept only 1.0), and the
    # request type no longer defines the field, so no body can ever carry one
    assert "temperature" not in body
    assert body["messages"] == [{"role": "user", "content": "Rate this evidence."}]
    assert body["system"].startswith("You are a causality assessor.")
    assert "JSON" in body["system"]              # JSON-only directive appended
    assert "tools" not in body
    # fences stripped by the json_mode salvage path
    assert json.loads(resp.text) == {"ok": True}
    assert resp.usage_metadata.prompt_token_count == 1200


def test_request_headers(httpx_mock, client):
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply([{"type": "text", "text": "hi"}]))
    client.models.generate_content(model="claude-haiku-5-5", contents="hello", config=None)
    headers = httpx_mock.get_requests()[0].headers
    assert headers["x-api-key"] == "test-key"
    assert headers["anthropic-version"] == "2023-06-01"
    # Messages API requires max_tokens even when the caller set none
    assert json.loads(httpx_mock.get_requests()[0].content)["max_tokens"] == 16384


def test_max_tokens_floor_and_override(httpx_mock, client, monkeypatch):
    from backend import llm_types as t
    httpx_mock.add_response(url=MESSAGES_URL, is_reusable=True,
                            json=_reply([{"type": "text", "text": "ok"}]))
    # a caller asking for MORE than the floor keeps its own value
    client.models.generate_content(model="claude-sonnet-5-5", contents="x",
                                   config=t.GenerateContentConfig(max_output_tokens=64000))
    assert json.loads(httpx_mock.get_requests()[-1].content)["max_tokens"] == 64000
    # and the floor itself is configurable
    monkeypatch.setenv("ANTHROPIC_MAX_TOKENS", "32768")
    client.models.generate_content(model="claude-sonnet-5-5", contents="x",
                                   config=t.GenerateContentConfig(max_output_tokens=4096))
    assert json.loads(httpx_mock.get_requests()[-1].content)["max_tokens"] == 32768


def test_effort_is_opt_in(httpx_mock, client, monkeypatch):
    httpx_mock.add_response(url=MESSAGES_URL, is_reusable=True,
                            json=_reply([{"type": "text", "text": "ok"}]))
    monkeypatch.delenv("ANTHROPIC_EFFORT", raising=False)
    client.models.generate_content(model="claude-sonnet-5-5", contents="x", config=None)
    assert "output_config" not in json.loads(httpx_mock.get_requests()[-1].content)

    monkeypatch.setenv("ANTHROPIC_EFFORT", "low")
    client.models.generate_content(model="claude-sonnet-5-5", contents="x", config=None)
    body = json.loads(httpx_mock.get_requests()[-1].content)
    assert body["output_config"] == {"effort": "low"}

    monkeypatch.setenv("ANTHROPIC_EFFORT", "turbo")      # invalid → model default
    client.models.generate_content(model="claude-sonnet-5-5", contents="x", config=None)
    assert "output_config" not in json.loads(httpx_mock.get_requests()[-1].content)


def test_response_schema_sets_output_config(httpx_mock, client):
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply([{"type": "text", "text": '{"verdict": "High"}'}]))
    client.models.generate_content(
        model="claude-sonnet-5-5",
        contents="x",
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=types.Schema(
                type=types.Type.OBJECT,
                properties={"verdict": types.Schema(type=types.Type.STRING)},
                required=["verdict"],
            ),
        ),
    )
    fmt = json.loads(httpx_mock.get_requests()[0].content)["output_config"]["format"]
    assert fmt["type"] == "json_schema"
    assert fmt["schema"] == {
        "type": "object",
        "properties": {"verdict": {"type": "string"}},
        "required": ["verdict"],
        "additionalProperties": False,
    }


def test_tool_declarations_translate():
    tools = [types.Tool(function_declarations=[
        types.FunctionDeclaration(
            name="retrieve_passages",
            description="Search the indexed literature.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(type=types.Type.STRING, description="Search query"),
                    "top_k": types.Schema(type=types.Type.INTEGER),
                },
                required=["query"],
            ),
        ),
    ])]
    assert tools_to_anthropic(tools) == [{
        "name": "retrieve_passages",
        "description": "Search the indexed literature.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "top_k": {"type": "integer"},
            },
            "required": ["query"],
        },
    }]


def test_tool_choice_mapping():
    def cfg(mode, allowed=None):
        return types.ToolConfig(function_calling_config=types.FunctionCallingConfig(
            mode=mode, allowed_function_names=allowed,
        ))
    assert tool_choice_from(None) is None
    # "any"/"tool" are rejected with a 400 by the current reasoning models, so a
    # Gemini ANY mode maps to auto + a directive rather than to a forced choice
    assert tool_choice_from(cfg("ANY", ["a", "b"])) == {"type": "auto"}
    assert tool_choice_from(cfg("ANY", ["only_one"])) == {"type": "auto"}
    assert tool_choice_from(cfg("AUTO")) == {"type": "auto"}
    assert tool_choice_from(cfg("NONE")) == {"type": "none"}


def test_forced_tool_directive_names_allowed_tools():
    tools = [{"name": "retrieve_passages"}, {"name": "add_grounded_statement"}]
    cfg = types.ToolConfig(function_calling_config=types.FunctionCallingConfig(
        mode="ANY", allowed_function_names=["retrieve_passages"]))
    directive = forced_tool_directive(cfg, tools)
    assert directive is not None
    assert "retrieve_passages" in directive
    assert "add_grounded_statement" not in directive      # restricted to the allowed set
    auto = types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="AUTO"))
    assert forced_tool_directive(auto, tools) is None     # no directive unless ANY


def test_empty_text_parts_are_dropped():
    history = [types.Content(role="user", parts=[types.Part(text="   "), types.Part(text="real")])]
    assert contents_to_messages(history) == [
        {"role": "user", "content": [{"type": "text", "text": "real"}]},
    ]


# ── tool-calling round trip (the gather loop) ───────────────────────────────

def test_tool_use_round_trip(httpx_mock, client):
    """One gather iteration: forced tool call → dispatch → tool_result turn."""
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply([
        {"type": "text", "text": "Searching for dose-response evidence."},
        {"type": "tool_use", "id": "toolu_01abc", "name": "retrieve_passages",
         "input": {"query": "dose response", "top_k": 8}},
    ], stop_reason="tool_use"))
    tools = [types.Tool(function_declarations=[
        types.FunctionDeclaration(name="retrieve_passages", description="Search.",
                                  parameters=types.Schema(type=types.Type.OBJECT)),
        types.FunctionDeclaration(name="add_grounded_statement", description="Add.",
                                  parameters=types.Schema(type=types.Type.OBJECT)),
    ])]
    config = types.GenerateContentConfig(
        tools=tools,
        tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(
            mode="ANY", allowed_function_names=["retrieve_passages", "add_grounded_statement"],
        )),
        system_instruction="Ground every claim.",
    )
    history: list = [types.Content(role="user", parts=[types.Part(text="Assess KER 31.")])]
    response = client.models.generate_content(
        model="claude-haiku-5-5", contents=history, config=config,
    )

    first = json.loads(httpx_mock.get_requests()[0].content)
    assert [t["name"] for t in first["tools"]] == ["retrieve_passages", "add_grounded_statement"]
    assert first["tool_choice"] == {"type": "auto"}
    assert "TOOL USE IS REQUIRED" in first["system"]      # stands in for mode="ANY"
    assert first["system"].startswith("Ground every claim.")
    assert "temperature" not in first

    # the response surface the gather loop reads
    candidate = response.candidates[0]
    assert candidate.finish_reason == "STOP"
    parts = candidate.content.parts
    fn_calls = [p for p in parts if p.function_call is not None]
    assert len(fn_calls) == 1
    assert fn_calls[0].function_call.name == "retrieve_passages"
    assert fn_calls[0].function_call.args == {"query": "dose response", "top_k": 8}
    assert response.text == "Searching for dose-response evidence."

    # the loop appends the model turn verbatim, then answers each call by name
    history.append(types.Content(role="model", parts=parts))
    history.append(types.Content(role="user", parts=[
        types.Part(function_response=types.FunctionResponse(
            name="retrieve_passages", response={"result": "p1: dose-dependent increase"},
        )),
    ]))
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply([{"type": "text", "text": "done"}]))
    client.models.generate_content(model="claude-haiku-5-5", contents=history, config=config)

    second = json.loads(httpx_mock.get_requests()[1].content)
    assert [m["role"] for m in second["messages"]] == ["user", "assistant", "user"]
    assistant_blocks = second["messages"][1]["content"]
    assert [b["type"] for b in assistant_blocks] == ["text", "tool_use"]
    assert assistant_blocks[1]["id"] == "toolu_01abc"
    tool_result = second["messages"][2]["content"][0]
    assert tool_result == {
        "type": "tool_result",
        "tool_use_id": "toolu_01abc",            # paired back to the originating call
        "content": "p1: dose-dependent increase",
    }


def test_parallel_tool_results_pair_in_order(httpx_mock, client):
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply([
        {"type": "tool_use", "id": "toolu_1", "name": "add_grounded_statement", "input": {"claim": "a"}},
        {"type": "tool_use", "id": "toolu_2", "name": "add_grounded_statement", "input": {"claim": "b"}},
    ], stop_reason="tool_use"))
    resp = client.models.generate_content(model="claude-haiku-5-5", contents="go", config=None)
    history = [
        types.Content(role="user", parts=[types.Part(text="go")]),
        types.Content(role="model", parts=resp.candidates[0].content.parts),
        types.Content(role="user", parts=[
            types.Part(function_response=types.FunctionResponse(
                name="add_grounded_statement", response={"result": "accepted"})),
            types.Part(function_response=types.FunctionResponse(
                name="add_grounded_statement", response={"result": "rejected: quote not found"})),
        ]),
    ]
    messages = contents_to_messages(history)
    results = messages[2]["content"]
    assert [r["tool_use_id"] for r in results] == ["toolu_1", "toolu_2"]
    assert results[1]["content"] == "rejected: quote not found"


def test_tool_result_blocks_lead_their_turn():
    """Anthropic requires tool_result blocks first in the user turn that answers them."""
    history = [
        types.Content(role="model", parts=[types.Part(
            function_call=types.FunctionCall(name="retrieve_passages", args={}))]),
        types.Content(role="user", parts=[
            types.Part(text="Continue gathering."),
            types.Part(function_response=types.FunctionResponse(
                name="retrieve_passages", response={"result": "ok"})),
        ]),
    ]
    blocks = contents_to_messages(history)[1]["content"]
    assert [b["type"] for b in blocks] == ["tool_result", "text"]


# ── stop reasons and errors ─────────────────────────────────────────────────

def test_max_tokens_surfaces_as_finish_reason(httpx_mock, client):
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply(
        [{"type": "text", "text": '{"query": "truncated'}], stop_reason="max_tokens"))
    resp = client.models.generate_content(model="claude-haiku-5-5", contents="x", config=None)
    finish = resp.candidates[0].finish_reason
    assert str(finish).endswith("MAX_TOKENS")   # the guard used in assessor.build_search_query


def test_overloaded_is_transient(httpx_mock, client):
    httpx_mock.add_response(url=MESSAGES_URL, status_code=529,
                            json={"error": {"type": "overloaded_error", "message": "Overloaded"}})
    with pytest.raises(LLMTransientError) as exc:
        client.post_messages({"model": "claude-haiku-5-5", "max_tokens": 16, "messages": []},
                             max_attempts=1)
    # the pipeline's existing backoff keys on these substrings, provider-independently
    assert "503" in str(exc.value) and "UNAVAILABLE" in str(exc.value)


def test_bad_request_is_fatal(httpx_mock, client):
    httpx_mock.add_response(url=MESSAGES_URL, status_code=400,
                            json={"error": {"type": "invalid_request_error", "message": "bad model"}})
    with pytest.raises(LLMProviderError) as exc:
        client.post_messages({"model": "nope", "max_tokens": 16, "messages": []}, max_attempts=1)
    assert "400" in str(exc.value) and "bad model" in str(exc.value)
