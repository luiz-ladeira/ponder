"""Every LLM step of the pipeline, driven end-to-end on the Anthropic provider.

``test_llm_provider.py`` tests the adapter in isolation; this module runs the real
pipeline functions with ``LLM_PROVIDER=anthropic`` and a mocked Messages endpoint,
so each step the model participates in on Gemini is shown to participate on Claude:

  1. Europe PMC search-string building  — assessor.build_search_query
  2. PRISMA abstract screening          — epmc.screen_articles_for_relevance
  3. Evidence gather loop (tool use)    — covered in test_llm_provider (round trip)
  4. Per-species study extraction       — study_extractor.extract_study_records
     (its retrieval path; in section-complete mode the records come from the
     per-paper dossier instead)
  5. Rated verdict + overall narrative  — verdict_engine.derive_ratings

Each test also asserts the outgoing request carries no parameter the current models
reject — ``temperature`` (deprecated; anything but 1.0 is a 400) and ``tool_choice``
``any``/``tool`` (400 on Opus/Sonnet 5.5) — the two defects that broke the first
live Claude run.
"""

from __future__ import annotations

import json

import pytest

from backend.models import (
    EvaluationRecord, KERDetailLevel, KERStructure, KeyEventStructure,
)
from backend.retrieval.epmc import ArticleMetadata, screen_articles_for_relevance
from backend.retrieval.jats import Paragraph

MESSAGES_URL = "https://api.anthropic.com/v1/messages"


@pytest.fixture(autouse=True)
def anthropic_provider(monkeypatch, tmp_path):
    """Select the Anthropic provider with a dummy key, and keep httpx proxy-free."""
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", tmp_path / "settings.json")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    for var in ("ANTHROPIC_MODEL", "EXTRACTION_MODEL", "VERDICT_MODEL", "GEMINI_MODEL"):
        monkeypatch.delenv(var, raising=False)
    for var in ("ALL_PROXY", "all_proxy", "HTTP_PROXY", "http_proxy",
                "HTTPS_PROXY", "https_proxy"):
        monkeypatch.delenv(var, raising=False)


def _reply(text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_test", "type": "message", "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason,
        "usage": {"input_tokens": 500, "output_tokens": 40},
    }


def _bodies(httpx_mock) -> list[dict]:
    return [json.loads(r.content) for r in httpx_mock.get_requests()]


def _assert_accepted_params(body: dict) -> None:
    """No parameter the current Claude models reject with a 400."""
    assert "temperature" not in body
    assert "top_k" not in body
    assert body.get("tool_choice", {"type": "auto"})["type"] in ("auto", "none")
    assert isinstance(body.get("max_tokens"), int)


def _record() -> EvaluationRecord:
    return EvaluationRecord(
        id="eval1", ker_id="31", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="Oxidative stress", short_name="u",
                                      description=""),
        downstream_ke=KeyEventStructure(id="d", title="Hepatocyte apoptosis", short_name="d",
                                        description=""),
    )


# ── 1. search-string building ────────────────────────────────────────────────

def test_search_string_building_on_claude(httpx_mock):
    """The step that failed first on the live run: 'LLM query expansion failed'."""
    import backend.assessment.assessor as A

    query = ('("oxidative stress" OR "reactive oxygen species") AND '
             '("hepatocyte apoptosis" OR "liver cell death")')
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply(
        json.dumps({"mechanism": "ROS-driven mitochondrial permeabilisation", "query": query})))

    got_query, mechanism = A.build_search_query(
        ker_id="31", upstream_title="Oxidative stress",
        downstream_title="Hepatocyte apoptosis", ker_description="desc",
        api_key="test-key",
    )
    assert got_query == query                       # not the title-concatenation fallback
    assert mechanism == "ROS-driven mitochondrial permeabilisation"

    body = _bodies(httpx_mock)[0]
    _assert_accepted_params(body)
    assert body["model"] == "claude-haiku-5-5"      # extraction-stage default
    assert "JSON" in body["system"]                 # structured-output directive
    assert "Oxidative stress" in body["messages"][0]["content"]


def test_search_string_truncation_falls_back_on_claude(httpx_mock):
    """Parity with the Gemini guard: a truncated reply must not reach Europe PMC."""
    import backend.assessment.assessor as A
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply(
        '{"mechanism": "x", "query": "(oxidative stress) AND (apopt', stop_reason="max_tokens"))
    got_query, _ = A.build_search_query(
        ker_id="31", upstream_title="Up", downstream_title="Down",
        ker_description="desc", api_key="test-key",
    )
    assert got_query == "Up Down key event relationship causality"


# ── 2. PRISMA abstract screening ─────────────────────────────────────────────

def test_prisma_screening_on_claude(httpx_mock):
    from backend.llm_provider import make_client

    articles = [
        ArticleMetadata(pmcid=f"PMC{i}", pmid=str(i), title=f"Paper {i}", authors=["A"],
                        journal="J", year="2024", doi=None, abstract=f"Abstract {i}")
        for i in range(4)
    ]
    # markdown fences exercise the JSON salvage path as well
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply("```json\n[0, 2]\n```"))

    kept = screen_articles_for_relevance(
        articles, "Oxidative stress", "Hepatocyte apoptosis", "desc",
        model_client=make_client("test-key"), max_selected=2,
    )
    assert [a.pmcid for a in kept] == ["PMC0", "PMC2"]
    _assert_accepted_params(_bodies(httpx_mock)[0])


# ── 4. per-species study extraction ──────────────────────────────────────────

class _Store:
    def __init__(self, paras):
        self._paragraphs = paras

    def retrieve(self, query, top_k=6):
        class _RP:
            def __init__(self, p): self.paragraph = p
        return [_RP(p) for p in self._paragraphs[:top_k]]


def test_study_extraction_on_claude(httpx_mock, monkeypatch):
    """Provider parity for the study-record stage, on its retrieval path.

    In section-complete mode these records arrive from the paper dossier, whose
    provider parity is covered by the gather/extraction round trip; the flag is set
    explicitly so this test keeps a request to assert against.
    """
    from backend.assessment.study_extractor import extract_study_records
    from backend.llm_provider import make_client

    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "false")

    paras = [
        Paragraph(pmcid="PMC1", section_xpath="body/table-wrap", section_title="T",
                  paragraph_index=0, text="Rat oxidative stress BMD 0.5 mg/kg incidence 40%",
                  unit_kind="table"),
        Paragraph(pmcid="PMC1", section_xpath="body/table-wrap", section_title="T",
                  paragraph_index=1, text="Rat apoptosis BMD 2.0 mg/kg incidence 20%",
                  unit_kind="table"),
    ]
    payload = {"records": [{
        "species": "Rattus norvegicus", "pmcid": "PMC1", "up_effect": True,
        "up_dose": {"value": "0.5 mg/kg", "pmcid": "PMC1", "paragraph_index": 0,
                    "verbatim_quote": "BMD 0.5 mg/kg"},
        "dn_effect": True,
        "dn_dose": {"value": "2.0 mg/kg", "pmcid": "PMC1", "paragraph_index": 1,
                    "verbatim_quote": "BMD 2.0 mg/kg"},
    }]}
    httpx_mock.add_response(url=MESSAGES_URL, json=_reply(json.dumps(payload)))

    recs = extract_study_records(_record(), _Store(paras), make_client("test-key"))
    assert len(recs) == 1
    assert recs[0].species == "Rattus norvegicus"
    assert recs[0].up_dose == "0.5 mg/kg" and recs[0].up_dose_span is not None
    body = _bodies(httpx_mock)[0]
    _assert_accepted_params(body)
    assert body["model"] == "claude-haiku-5-5"      # extraction stage


# ── 3. gather loop: forced-tool parity ───────────────────────────────────────

def test_prose_only_turn_is_reprompted_not_concluded():
    """Gemini's mode="ANY" made a prose-only gather turn impossible.

    On Claude the equivalent is tool_choice=auto plus a directive, so one
    conversational turn can still slip through; the loop must re-prompt once
    instead of concluding the gather with no evidence.
    """
    import uuid

    from backend import llm_types as types

    from backend.assessment.assessor import KERAssessor
    from backend.models import KERDetailLevel, KERStructure
    from backend.models.xsd_types import KeyEventStructure
    from backend.retrieval.passage_store import PassageStore

    quote = "upstream event causes the downstream event"
    paras = [Paragraph(pmcid="PMC1", section_xpath="body/sec[1]/p[1]", section_title="Results",
                       paragraph_index=0, text=f"Study: the {quote} robustly in this model.")]
    add_args = {
        "pmcid": "PMC1", "paragraph_index": 0, "section_xpath": "body/sec[1]/p[1]",
        "verbatim_quote": quote, "consideration_key": "biological_plausibility",
        "claim": "claim", "supports": True, "study_type": "Experimental — in vivo",
    }

    class _Cand:
        def __init__(self, content): self.content = content; self.finish_reason = "STOP"

    class _Resp:
        def __init__(self, cand): self.candidates = [cand]

    class _Models:
        """Turn 1: prose only. Turn 2: one add. Turn 3+: prose (conclude)."""
        def __init__(self): self.seen: list = []

        def generate_content(self, **kw):
            contents = kw.get("contents", [])
            self.seen.append(contents)
            turns = len([c for c in contents if getattr(c, "role", None) == "model"])
            if turns == 0:
                parts = [types.Part(text="Let me think about this relationship.")]
            elif turns == 1:
                parts = [types.Part(function_call=types.FunctionCall(
                    name="add_grounded_statement", args=dict(add_args)))]
            else:
                parts = [types.Part(text="DONE")]
            return _Resp(_Cand(types.Content(role="model", parts=parts)))

    class _Client:
        def __init__(self): self.models = _Models()

    record = EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="31", version=1, aop_wiki_snapshot_version="t",
        ker_structure=KERStructure(id="k", upstream_ke_id="ke1", downstream_ke_id="ke2",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="ke1", title="KE 1", short_name="ke1", description="d"),
        downstream_ke=KeyEventStructure(id="ke2", title="KE 2", short_name="ke2", description="d"),
        statements=[], topics_selected=["biological_plausibility"],
    )
    record.pmcids_retrieved = ["PMC1"]
    client = _Client()
    assessor = KERAssessor(api_key="test-key", passage_store=PassageStore(paras), client=client)

    statements: list = []
    assessor._gather(record, statements, None, None, None, target_per_key=1)

    # the prose turn did not end the gather — the statement from turn 2 landed
    assert len(statements) == 1
    assert statements[0].consideration_key == "biological_plausibility"
    # and the re-prompt was actually injected into the conversation
    nudges = [
        part.text for contents in client.models.seen for c in contents
        for part in (getattr(c, "parts", None) or []) if getattr(part, "text", None)
        and "CALLING A TOOL" in part.text
    ]
    assert nudges, "expected one re-prompt turn after the prose-only reply"


# ── 5. rated verdict + overall narrative ─────────────────────────────────────

def test_derive_ratings_on_claude(httpx_mock):
    """Each rated axis plus the overall narrative is one Claude reasoning pass."""
    import uuid

    from backend.assessment.verdict_engine import derive_ratings
    from backend.llm_provider import make_client
    from backend.models import GroundedStatement, PassageSpan, StatementStatus

    def _stmt(key, supports, pmcid):
        return GroundedStatement(
            id=str(uuid.uuid4()), evaluation_id="e", consideration_key=key, claim="claim",
            span=PassageSpan(pmcid=pmcid, section_xpath="body/sec[1]/p[1]", paragraph_index=0,
                             char_start=0, char_end=20, verbatim_quote="verbatim test quote"),
            study_design_tier=2, supports=supports, status=StatementStatus.ACCEPTED,
        )

    statements = []
    for key in ("biological_plausibility", "empirical_support", "quantitative_understanding"):
        statements += [_stmt(key, True, f"PMC_{key[:3]}_{i}") for i in range(3)]
        statements.append(_stmt(key, False, f"PMC_{key[:3]}_ctr"))
    record = _record()
    record.statements = statements

    httpx_mock.add_response(url=MESSAGES_URL, is_reusable=True, json=_reply(json.dumps({
        "rating": "High", "narrative": "Concordant dose and temporal evidence.",
        "uncertainties": "Single species.",
    })))

    tbh = derive_ratings(record, api_key="test-key", client=make_client("test-key"))
    assert tbh is not None
    assert record.topic_results, "rated topics must be populated from the Claude verdict"
    bp = record.topic_results["biological_plausibility"]
    assert bp.rating.value == "High"                     # LLM rating, not the ordinal anchor
    assert "Concordant" in bp.narrative

    bodies = _bodies(httpx_mock)
    assert len(bodies) >= 3                              # one pass per rated axis
    for body in bodies:
        _assert_accepted_params(body)
        assert body["model"] == "claude-sonnet-5-5"      # verdict stage
        assert "JSON" in body["system"]
