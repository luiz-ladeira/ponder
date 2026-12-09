"""
Regression tests for build_search_query (the EPMC query generator).

Bugs guarded against:
  1. max_output_tokens too small → reasoning tokens exhaust the budget → query
     truncated mid-string (unclosed paren) → zero EPMC results.
  2. Two-step prompt regression → the model writes its full reasoning blob to the
     visible channel → the entire markdown blob (with "### Step A", "### Step B"
     headers) is passed to EPMC as the query → zero results. Fix:
     response_mime_type="application/json", parse ["query"] only, guardrail
     rejects blobs.

The LLM client is mocked in every test (no network). We assert on RETURNED VALUES,
not just prompt content — that's what the prior regression shipped green by missing.
"""

from __future__ import annotations

import json
import pytest

import backend.assessment.assessor as A

FALLBACK = "Up Down key event relationship causality"


def _J(query: str, mechanism: str = "test mechanism") -> str:
    """Wrap a query string in the JSON shape that build_search_query now expects."""
    return json.dumps({"mechanism": mechanism, "query": query})


# ── mock LLM client ──────────────────────────────────────────────────────────

class _FakeCandidate:
    def __init__(self, finish_reason):
        self.finish_reason = finish_reason


class _FakeResp:
    def __init__(self, text, finish_reason="STOP"):
        self.text = text
        self.candidates = [_FakeCandidate(finish_reason)]


class _FakeModels:
    def __init__(self, resp, recorder):
        self._resp = resp
        self._recorder = recorder

    def generate_content(self, **kwargs):
        self._recorder.append(kwargs)
        return self._resp


class _FakeClient:
    def __init__(self, resp, recorder):
        self.models = _FakeModels(resp, recorder)


@pytest.fixture
def patch_client(monkeypatch):
    """Install a fake client returning a chosen response; returns the kwargs
    recorder so tests can inspect the generation config.

    ``build_search_query`` builds its client through ``llm_provider.make_client``,
    so that is what is patched (it used to reach the Gemini SDK's ``genai.Client``
    directly, which no longer exists).
    """
    recorder: list = []

    def _install(text, finish_reason="STOP"):
        resp = _FakeResp(text, finish_reason)
        monkeypatch.setattr("backend.llm_provider.make_client",
                            lambda key=None, provider=None: _FakeClient(resp, recorder))
        return recorder

    return _install


def _q(**over):
    kw = dict(ker_id="1", upstream_title="Up", downstream_title="Down",
              ker_description="desc", api_key="x", model="claude-haiku-5-5")
    kw.update(over)
    query, _mechanism = A.build_search_query(**kw)
    return query


# ── truncation handling ───────────────────────────────────────────────────────

def test_max_tokens_finish_falls_back(patch_client):
    patch_client("(lysolecithin OR LPC) AND (inflammation", finish_reason="MAX_TOKENS")
    assert _q() == FALLBACK


def test_max_tokens_enum_repr_falls_back(patch_client):
    # finish_reason often stringifies as 'FinishReason.MAX_TOKENS'
    patch_client("(a OR b) AND (c", finish_reason="FinishReason.MAX_TOKENS")
    assert _q() == FALLBACK


def test_no_candidates_does_not_crash(patch_client, monkeypatch):
    recorder = patch_client(_J("(a OR b)"), finish_reason="STOP")
    # Blank out candidates to simulate an empty response object
    resp = _FakeResp(_J("(a OR b)"), "STOP")
    resp.candidates = []
    monkeypatch.setattr("backend.llm_provider.make_client",
                        lambda key=None, provider=None: _FakeClient(resp, recorder))
    q = _q()
    assert q == "(a OR b)"  # no candidates → no truncation signal → use JSON text


# ── parenthesis balancing ─────────────────────────────────────────────────────

def test_unclosed_opening_paren_is_closed(patch_client):
    patch_client(_J("(lysolecithin OR LPC) AND (inflammation OR inflammatory"))
    q = _q()
    assert q.count("(") == q.count(")")
    assert q == "(lysolecithin OR LPC) AND (inflammation OR inflammatory)"


def test_excess_closing_paren_is_stripped(patch_client):
    patch_client(_J("(lysolecithin OR LPC))"))
    q = _q()
    assert q.count("(") == q.count(")")


def test_balanced_query_unchanged(patch_client):
    patch_client(_J("(a OR b) AND (c OR d)"))
    assert _q() == "(a OR b) AND (c OR d)"


# ── trailing operators / empties ──────────────────────────────────────────────

def test_trailing_boolean_operator_stripped(patch_client):
    patch_client(_J("(a OR b) AND"))
    q = _q()
    assert not q.rstrip().upper().endswith("AND")
    assert q.count("(") == q.count(")")


def test_empty_response_falls_back(patch_client):
    patch_client("   ")
    assert _q() == FALLBACK


def test_none_text_falls_back(patch_client):
    patch_client(None)
    assert _q() == FALLBACK


def test_oa_filter_clauses_stripped(patch_client):
    patch_client(_J("(lysolecithin) AND OPEN_ACCESS:Y AND IN_EPMC:Y"))
    q = _q()
    assert "OPEN_ACCESS" not in q
    assert "IN_EPMC" not in q


# ── no api key short-circuit ──────────────────────────────────────────────────

def test_missing_api_key_returns_fallback():
    query, mechanism = A.build_search_query("1", "Up", "Down", "desc", api_key="")
    assert query == FALLBACK
    assert mechanism is None


# ── the generation config actually sent ───────────────────────────────────────

def test_query_config_is_json_mode_with_a_budget(patch_client):
    recorder = patch_client(_J("(a OR b)"))
    _q()
    cfg = recorder[-1]["config"]
    assert cfg.max_output_tokens == 4096
    assert cfg.response_mime_type == "application/json"


def test_query_config_carries_no_temperature_or_thinking_budget(patch_client):
    """Both fields were removed with the Gemini provider: temperature because the
    Messages API rejects it, thinking_config because it only ever applied to
    Gemini and resolved to None for every Claude model."""
    recorder = patch_client(_J("(a OR b)"))
    _q()
    cfg = recorder[-1]["config"]
    assert not hasattr(cfg, "temperature")
    assert not hasattr(cfg, "thinking_config")


# ── evidence collection strategy is used in the prompt ────────────────────────

def test_ecs_text_included_in_prompt(patch_client):
    recorder = patch_client(_J("(a OR b)"))
    _q(evidence_collection_strategy="Use rodent EAE models and LPC injection assays.")
    prompt = recorder[-1]["contents"]
    assert "rodent EAE" in prompt
    assert "LPC injection" in prompt


def test_query_not_verbatim_ecs(patch_client):
    recorder = patch_client(_J("(a OR b)"))
    _q(evidence_collection_strategy="Use rodent EAE models and LPC injection assays.")
    prompt = recorder[-1]["contents"]
    # Mechanism extraction step must be present.
    assert "mechanism extraction" in prompt.lower()
    # The model is told to discard AOP-specific context (organ/species/etc.).
    assert "discard" in prompt.lower()
    assert "reusable mechanistic module" in prompt.lower()
    # ECS is explicitly framed as context only, not to be mirrored verbatim.
    assert "context only" in prompt.lower()
    assert "mirror" not in prompt.lower()


def test_absent_ecs_prompts_first_principles_reasoning(patch_client):
    recorder = patch_client(_J("(a OR b)"))
    _q(evidence_collection_strategy=None)
    prompt = recorder[-1]["contents"]
    # When no ECS is provided the model is told to reason about mechanisms itself.
    assert "first principles" in prompt.lower()
    assert "mechanis" in prompt.lower()


# ── regression: two-step blob must never be returned as the query ─────────────

_BLOB = (
    "### Step A — mechanism extraction\n"
    "LPC is a bioactive lipid mediator released by phospholipase A2 activation.\n"
    "It triggers TLR4/NF-κB signalling leading to cytokine release.\n\n"
    "### Step B — query generation\n"
    "(lysolecithin OR lysophosphatidylcholine OR LPC) AND "
    "(inflammation OR inflammatory response OR neuroinflammation)"
)


def test_two_step_blob_is_not_returned_as_query(patch_client):
    """If the model returns a two-step reasoning blob, the guardrail must reject it
    and fall back — NOT pass the entire blob to EPMC as the query."""
    # The blob is not valid JSON, so the JSON parse fails → fallback.
    patch_client(_BLOB)
    q = _q()
    assert "\n" not in q
    assert "###" not in q
    assert "Step A" not in q
    assert "Step B" not in q
    assert len(q) <= 400


def test_valid_json_returns_only_query(patch_client):
    """A well-formed JSON response yields exactly the query field after sanitising."""
    patch_client(_J("(lysolecithin OR LPC) AND (inflammation OR neuroinflammation)"))
    q = _q()
    assert q == "(lysolecithin OR LPC) AND (inflammation OR neuroinflammation)"
    assert "\n" not in q
    assert "###" not in q


def test_malformed_json_falls_back(patch_client):
    """Non-JSON text (plain prose or partial JSON) falls back to the title query."""
    patch_client("This is not JSON at all.")
    assert _q() == FALLBACK


def test_overlong_query_falls_back(patch_client):
    """A runaway query longer than 1500 characters is rejected → fallback."""
    long_query = "(term OR " * 200 + "x)"
    assert len(long_query) > 1500
    patch_client(_J(long_query))
    assert _q() == FALLBACK


def test_rich_long_query_is_kept(patch_client):
    """A legitimately long (>400 char) mechanistic boolean query is NOT rejected —
    the length backstop is generous so rich synonym lists survive."""
    rich = (
        "(lysolecithin OR lysophosphatidylcholine OR LPC OR lysoPC OR lyso-PC) AND "
        "(inflammation OR inflammatory OR pro-inflammatory OR cytokine OR chemokine OR "
        '"NF-kB" OR "NFkB" OR "MAPK pathway" OR "p38 pathway" OR "JNK pathway" OR '
        "interleukin OR IL-6 OR IL-1beta OR TNF-alpha OR microglia OR microglial OR "
        "astrocyte OR astrocytic OR astrogliosis OR demyelination OR neuroinflammation OR "
        "phospholipase OR PLA2 OR oxidative stress OR reactive oxygen species OR macrophage)"
    )
    assert len(rich) > 400
    patch_client(_J(rich))
    q = _q()
    assert q == rich  # kept verbatim (already balanced, no OA clauses)
