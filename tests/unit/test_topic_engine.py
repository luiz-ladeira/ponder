"""Topic engine tests (design §5.4–§5.8) — prose/applicability/synthesis topics."""

from __future__ import annotations

import json
import uuid

from backend.models import (
    EvaluationRecord, GroundedStatement, KeyEventStructure, KERStructure,
    KERDetailLevel, PassageSpan, StatementStatus, TopicResult, ConfidenceLevel,
)
from backend.assessment.topic_engine import run_topics, epmc_url


def _record(topics_selected=None, statements=None) -> EvaluationRecord:
    return EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="U", short_name="U", description=""),
        downstream_ke=KeyEventStructure(id="d", title="D", short_name="D", description=""),
        topics_selected=topics_selected or [],
        statements=statements or [],
    )


class _FakeModels:
    def __init__(self, payload: dict):
        self._payload = payload

    def generate_content(self, **kwargs):
        prompt = kwargs.get("contents", "")
        # Route per topic by unique system-line markers (order matters: the DOA
        # prompt also contains "applicability of ONE KER").
        if "Synthesise the overall biological domain" in prompt:
            data = {"narrative": "domain", "most_restrictive": "rat", "uncertainties": "regulation unknown"}
        elif "APPLICABILITY of ONE" in prompt:
            data = {"overall_rating": "High", "narrative": "applic", "uncertainties": "few species",
                    "no_evidence": False, "rows": [
                {"term": "Rattus norvegicus", "ncbi_id": "10116", "evidence": "High",
                 "references": [{"label": "Smith 2019", "pmcid": "PMC123"}], "note": "n"}
            ]}
        elif "KNOWN MODULATING FACTORS" in prompt:
            # The A.3.8 contract: each row carries its own quote and paper, and
            # anything considered but excluded is returned rather than dropped.
            data = {"no_evidence": False, "rows": [
                {"factor": "Age", "details": "neonatal", "effect_on_ker": "4-fold",
                 "direction": "increases", "pmcid": "PMC9",
                 "verbatim_quote": "neonatal animals were four-fold more sensitive",
                 "references": [{"label": "Doe 2020", "pmcid": "PMC9"}]}
            ], "rejected": [{"factor": "Species", "reason": "applicability, not modulation"}]}
        elif "descriptive summation" in prompt:
            data = {"narrative": "U leads to D.", "uncertainties": "magnitude unclear"}
        else:
            data = {}

        class _R:
            text = json.dumps(data)
        return _R()


class _FakeClient:
    def __init__(self, payload=None):
        self.models = _FakeModels(payload or {})


def test_epmc_url():
    assert epmc_url("PMC123") == "https://europepmc.org/article/PMC/123"
    assert epmc_url("456") == "https://europepmc.org/article/PMC/456"


def test_no_client_degrades_to_no_evidence():
    rec = _record(["taxonomic_applicability"])
    run_topics(rec, client=None, api_key="")
    t = rec.topic_results["taxonomic_applicability"]
    assert t.no_evidence is True
    assert t.uncertainty_state == "not_drafted"  # optional field, no filler sentence
    assert t.uncertainties == ""
    assert "No" in t.narrative


def test_applicability_rows_get_epmc_urls():
    rec = _record(["taxonomic_applicability"])
    run_topics(rec, client=_FakeClient())
    t = rec.topic_results["taxonomic_applicability"]
    assert t.no_evidence is False
    assert t.rating is None   # WP3: the applicability topics carry no rating
    assert t.table_rows[0]["references"][0]["url"] == "https://europepmc.org/article/PMC/123"


def test_modulating_factors_table():
    rec = _record(["modulating_factors"])
    run_topics(rec, client=_FakeClient())
    t = rec.topic_results["modulating_factors"]
    assert t.table_rows[0]["factor"] == "Age"
    assert t.uncertainty_state in ("text", "none_identified")  # may be empty (plan item 8)


def test_ker_description_prose():
    rec = _record(["ker_description"])
    run_topics(rec, client=_FakeClient())
    t = rec.topic_results["ker_description"]
    assert "leads to" in t.narrative.lower() or t.narrative
    assert t.uncertainties


def test_domain_auto_includes_applicability_inputs():
    # selecting only DOA expands to include the three applicability modules
    rec = _record(["domain_of_applicability"])
    run_topics(rec, client=_FakeClient())
    for k in ("taxonomic_applicability", "sex_applicability", "life_stage_applicability",
              "domain_of_applicability"):
        assert k in rec.topic_results
    assert rec.topic_results["domain_of_applicability"].extra.get("most_restrictive") == "rat"


def test_evidence_strategy_is_deterministic_without_client():
    rec = _record(["evidence_strategy"])
    rec.search_terms_used = ["term a", "term b"]
    run_topics(rec, client=None)
    t = rec.topic_results["evidence_strategy"]
    assert "term a" in t.narrative
    assert t.uncertainty_state == "not_applicable"  # decision B: no statement on this topic
    assert t.uncertainties == ""


def test_unselected_topics_not_rendered():
    rec = _record(["ker_description"])
    run_topics(rec, client=_FakeClient())
    assert "modulating_factors" not in rec.topic_results
    assert "ker_description" in rec.topic_results


def test_every_topic_has_an_uncertainty_state():
    # uncertainties are optional (PLAN_uncertainty_statements items 1-8); what every
    # topic carries is the state, so "not drafted" is never read as "none".
    rec = _record([])  # empty ⇒ all topics
    run_topics(rec, client=_FakeClient())
    for key, t in rec.topic_results.items():
        assert t.uncertainty_state, f"{key} has no uncertainty state"


# ── applicability full-text scan (passage store) ─────────────────────────────────

class _FakeSpan:
    def __init__(self, pmcid):
        self.pmcid = pmcid


class _FakePassage:
    """Mirrors retrieval.passage_store.RetrievedPassage: pmcid lives on .span /
    .paragraph, NOT directly on the passage (regression guard for that bug)."""
    def __init__(self, pmcid, quote):
        self.quote = quote
        self.span = _FakeSpan(pmcid)
        self.paragraph = _FakeSpan(pmcid)


class _FakePassageStore:
    def __init__(self):
        self.queries = []
    def retrieve(self, query, top_k=20):
        self.queries.append(query)
        return [_FakePassage("PMC123", "KE measured in rat by qPCR and Western blot.")]


def test_applicability_scans_full_text_corpus():
    rec = _record(["taxonomic_applicability"])
    ps = _FakePassageStore()
    run_topics(rec, client=_FakeClient(), passage_store=ps)
    t = rec.topic_results["taxonomic_applicability"]
    assert ps.queries, "passage store should have been queried (full-text scan)"
    assert t.rating is None   # WP3: no rating on the applicability topics
    assert "Full-text scan" in t.methods
    assert t.table_rows[0]["term"] == "Rattus norvegicus"


# ── model routing (configured GEMINI_MODEL reaches the topic LLM calls) ──────────

class _ModelRecordingModels:
    def __init__(self, recorder):
        self.recorder = recorder
    def generate_content(self, **kwargs):
        self.recorder.append(kwargs.get("model"))
        class _R:
            text = json.dumps({"narrative": "x", "uncertainties": "y"})
        return _R()


class _ModelRecordingClient:
    def __init__(self, recorder):
        self.models = _ModelRecordingModels(recorder)


def test_topics_use_configured_model_explicit():
    rec = _record(["ker_description"])
    recorder: list = []
    run_topics(rec, client=_ModelRecordingClient(recorder), model="sentinel-model-pro")
    assert recorder and set(recorder) == {"sentinel-model-pro"}, recorder


def test_topics_fall_back_to_env_model(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-env-sentinel")
    rec = _record(["ker_description"])
    recorder: list = []
    run_topics(rec, client=_ModelRecordingClient(recorder))  # no explicit model → env
    assert recorder and set(recorder) == {"claude-env-sentinel"}, recorder


# ── KER description synthesises the whole assessment (runs last, over a digest) ───

class _PromptRecorder:
    def __init__(self):
        self.prompts = []
    class _M:
        def __init__(self, outer): self.outer = outer
        def generate_content(self, **kwargs):
            self.outer.prompts.append(kwargs.get("contents", ""))
            class _R:
                text = json.dumps({"narrative": "Integrated summary.", "uncertainties": "Bounded by OA subset."})
            return _R()
    @property
    def models(self):
        return _PromptRecorder._M(self)


def test_ker_description_synthesises_assessment():
    rec = _record(["ker_description"])
    # Pre-populate rated results (as derive_ratings would, before run_topics).
    rec.topic_results["biological_plausibility"] = TopicResult(
        topic_key="biological_plausibility", kind="rated", rating=ConfidenceLevel.HIGH,
        narrative="Receptor-mediated mechanism is well characterised.")
    rec.topic_results["empirical_support"] = TopicResult(
        topic_key="empirical_support", kind="rated", rating=ConfidenceLevel.MODERATE,
        narrative="Dose concordance holds in rat; temporal untested.")
    rec_client = _PromptRecorder()
    run_topics(rec, client=rec_client)
    # the ker_description prompt must carry the assessment digest with the rated findings
    desc_prompts = [p for p in rec_client.prompts if "descriptive summation of ONE KER" in p]
    assert desc_prompts, "ker_description prompt not issued"
    p = desc_prompts[0]
    assert "ASSESSMENT SO FAR" in p
    assert "Biological Plausibility [High]" in p
    assert "Empirical Evidence [Moderate]" in p
    assert rec.topic_results["ker_description"].narrative == "Integrated summary."


# ── QU subtopics: each is now its OWN focused grounded LLM pass ───────────────────

class _QUSubModels:
    """Returns a per-subtopic narrative when it sees the focused QU subtopic prompt."""
    def generate_content(self, **kwargs):
        p = kwargs.get("contents", "")
        if "subsection of the Quantitative Understanding" in p:
            if "Response-response relationship" in p:
                data = {"narrative": "Sigmoidal dose-response (Smith, 2019).", "uncertainties": "range narrow"}
            elif "Time-scale" in p:
                data = {"narrative": "Onset within hours (Doe, 2020).", "uncertainties": "persistence unknown"}
            else:
                data = {"narrative": "None reported.", "uncertainties": "n/a"}
        else:
            data = {}
        class _R:
            text = json.dumps(data)
        return _R()


class _QUSubClient:
    models = _QUSubModels()


def test_qu_subtopics_get_own_focused_narrative():
    rec = _record(["response_response_relationship", "time_scale", "feedback_loops"])
    # QU rated result present with short seed fields (as verdict_engine would leave them)
    rec.topic_results["quantitative_understanding"] = TopicResult(
        topic_key="quantitative_understanding", kind="rated", rating=ConfidenceLevel.MODERATE,
        extra={"response_response": "linear", "time_scale": "hours", "feedback_loops": "none"})
    run_topics(rec, client=_QUSubClient())
    rr = rec.topic_results["response_response_relationship"]
    ts = rec.topic_results["time_scale"]
    fb = rec.topic_results["feedback_loops"]
    assert rr.narrative == "Sigmoidal dose-response (Smith, 2019)."   # LLM pass, not the "linear" seed
    assert ts.narrative == "Onset within hours (Doe, 2020)."
    assert fb.narrative == "None reported."
    assert not rr.no_evidence


def test_qu_subtopic_no_longer_inherits_the_ratings_seed():
    """The seeding was circular and is gone (plan step 4.3).

    The quantitative-understanding RATING used to emit a short hint, the subsection
    then elaborated that hint, and the rating had already been decided without the
    characteristics Annex 2 states its descriptors in terms of. The subsections now
    run BEFORE the rating and read the evidence directly, so a stale hint left on a
    prior rating must not leak into them — if it did, re-assessing a record would
    quietly reproduce the previous run's wording instead of re-reading the
    evidence.

    When the call yields nothing the subsection says so; it does not borrow text.
    """
    rec = _record(["response_response_relationship"])
    rec.topic_results["quantitative_understanding"] = TopicResult(
        topic_key="quantitative_understanding", kind="rated", rating=ConfidenceLevel.LOW,
        extra={"response_response": "linear within tested range"})
    run_topics(rec, client=_FakeClient())  # _FakeClient returns {} for the QU subtopic prompt
    rr = rec.topic_results["response_response_relationship"]
    assert "linear within tested range" not in (rr.narrative or "")


# ── Phase-2: concurrent applicability axes produce identical results to serial ──

class _WarmPassageStore(_FakePassageStore):
    """Pre-warmed store (embeddings 'built') so run_topics skips the warm-up call
    and we can count exactly one retrieve per applicability axis."""
    def __init__(self):
        super().__init__()
        self._embeddings = object()  # signal 'already built' → no warm-up retrieve


def test_concurrent_applicability_axes_match_serial(monkeypatch):
    axes = ["taxonomic_applicability", "sex_applicability", "life_stage_applicability"]

    def _run(flag):
        monkeypatch.setenv("ENABLE_CONCURRENT_AXES", flag)
        rec = _record(axes)
        ps = _WarmPassageStore()
        run_topics(rec, client=_FakeClient(), passage_store=ps)
        return {a: rec.topic_results[a] for a in axes}, ps

    par, ps_par = _run("1")
    ser, ps_ser = _run("0")

    for a in axes:
        assert par[a].rating is None and ser[a].rating is None
        assert par[a].table_rows == ser[a].table_rows
        assert par[a].methods == ser[a].methods
    # one retrieve per axis in both modes (no warm-up fired; no double-scan), plus
    # one per key event for the read-through of how each end is measured
    assert len(ps_par.queries) == len(axes) + 2
    assert len(ps_ser.queries) == len(axes) + 2


# ── NCBI taxon-id resolution: taxonomic axis only ────────────────────────────

class _NoIdApplicClient:
    """Applicability client returning rows WITHOUT ncbi_id (forces resolution)."""
    class _M:
        def generate_content(self, **kwargs):
            data = {"overall_rating": "High", "narrative": "a", "uncertainties": "u",
                    "no_evidence": False,
                    "rows": [{"term": "Rattus norvegicus", "evidence": "High",
                              "references": [], "note": "n"}]}
            class _R: text = json.dumps(data)
            return _R()
    def __init__(self): self.models = self._M()


def test_taxonomic_axis_resolves_ncbi_id(monkeypatch):
    import backend.retrieval.taxonomy as tx
    calls = []
    monkeypatch.setattr(tx, "resolve_taxon_id",
                        lambda name, api_key="": (calls.append(name) or "10116"))
    rec = _record(["taxonomic_applicability"])
    run_topics(rec, client=_NoIdApplicClient())
    row = rec.topic_results["taxonomic_applicability"].table_rows[0]
    assert row["ncbi_id"] == "10116"
    assert row["ncbi_url"].endswith("id=10116")
    assert calls == ["Rattus norvegicus"]


def test_sex_axis_does_not_resolve_ncbi_id(monkeypatch):
    """Sex applicability has no NCBI taxon id (sex rows are Male/Female, not species)
    — the taxon resolver must NOT be invoked for the sex axis."""
    import backend.retrieval.taxonomy as tx
    calls = []
    monkeypatch.setattr(tx, "resolve_taxon_id",
                        lambda name, api_key="": (calls.append(name) or "999"))
    rec = _record(["sex_applicability"])
    run_topics(rec, client=_NoIdApplicClient())
    row = rec.topic_results["sex_applicability"].table_rows[0]
    assert "ncbi_url" not in row         # sex rows carry no taxon link
    assert calls == []                   # resolver never invoked for sex


# ── evidence-strategy collection record derives statement counts live ──────────

def test_evidence_strategy_counts_live_not_zero():
    """Regression: the Evidence Collection Strategy must show the real grounded-
    statement counts even though the PRISMA statement counts are only populated
    after assess() returns (previously rendered as zeros)."""
    from backend.assessment.topic_engine import _evidence_strategy_topic
    from backend.models import GroundedStatement, PassageSpan, StatementStatus

    rec = _record(["evidence_strategy"])
    # retrieval counts seeded (as app.py now does before assess); statement counts absent
    rec.prisma_counts = {"identified": 90, "after_date_oa_filter": 90, "fulltext_retrieved": 60}

    def _stmt(pmcid):
        return GroundedStatement(
            id=__import__("uuid").uuid4().hex, evaluation_id="e",
            consideration_key="biological_plausibility", claim="c",
            span=PassageSpan(pmcid=pmcid, section_xpath="x", paragraph_index=0,
                             char_start=0, char_end=5, verbatim_quote="quote"),
            study_design_tier=2, supports=True, status=StatementStatus.PENDING)
    rec.statements = [_stmt("PMC1"), _stmt("PMC1"), _stmt("PMC2")]  # 3 stmts, 2 sources

    tr = _evidence_strategy_topic(rec, {})
    assert "Records identified: 90" in tr.narrative
    assert "full texts retrieved: 60" in tr.narrative
    assert "sources with ≥1 grounded statement: 2" in tr.narrative
    assert "total grounded statements: 3" in tr.narrative


def test_evidence_strategy_reads_finalised_prisma_counts_as_single_source():
    """F5: once populate_prisma_counts() has finalised the counts (incl. with_statement /
    total_statements), the strategy topic renders those values — the single finalised
    prisma_counts source — rather than re-deriving a possibly-divergent live count."""
    from backend.assessment.topic_engine import _evidence_strategy_topic
    from backend.models import GroundedStatement, PassageSpan, StatementStatus
    rec = _record(["evidence_strategy"])
    # finalised prisma_counts (as populate_prisma_counts leaves them) say 7 sources / 11 stmts
    rec.prisma_counts = {
        "identified": 90, "after_date_oa_filter": 80, "fulltext_retrieved": 60,
        "with_statement": 7, "total_statements": 11,
    }
    # a divergent in-memory statement list (2 sources / 3 stmts) must NOT override the
    # finalised numbers
    def _stmt(pmcid):
        return GroundedStatement(
            id=__import__("uuid").uuid4().hex, evaluation_id="e",
            consideration_key="biological_plausibility", claim="c",
            span=PassageSpan(pmcid=pmcid, section_xpath="x", paragraph_index=0,
                             char_start=0, char_end=5, verbatim_quote="quote"),
            study_design_tier=2, supports=True, status=StatementStatus.PENDING)
    rec.statements = [_stmt("PMC1"), _stmt("PMC1"), _stmt("PMC2")]
    tr = _evidence_strategy_topic(rec, None)
    assert "Records identified: 90" in tr.narrative
    assert "full texts retrieved: 60" in tr.narrative
    assert "sources with ≥1 grounded statement: 7" in tr.narrative
    assert "total grounded statements: 11" in tr.narrative
