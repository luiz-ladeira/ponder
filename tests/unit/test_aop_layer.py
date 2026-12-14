"""
The AOP layer: structure, the single essentiality call, levels, adjacency, export.

Every test here runs offline. The KER engine is supplied as a scripted stub, the
synthesis agent's model call is a dictionary, and the AOP structure comes from a
committed snapshot fixture — nothing reaches the network.

The two tests this module exists for are the structural ones:

* ``test_no_per_key_event_rating_field_exists`` walks the essentiality models and
  asserts that no per-key-event rating field is present. It is a check over the
  MODEL, not a string search over the source, so renaming a field cannot make it
  pass while the field is still there.
* ``test_exactly_one_rated_aop_topic`` asserts that essentiality is the only
  rated AOP topic and that the weight-of-evidence summary is unrated. A rolled-up
  AOP-level High/Moderate/Low is the specific error the registry exists to
  prevent.
"""

from __future__ import annotations

import enum
from datetime import datetime
from pathlib import Path

import pytest
from lxml import etree

from backend.agent import aop_orchestrator as orch
from backend.agent.aop_synthesis import AopSynthesisAgent
from backend.assessment import bio_levels
from backend.assessment.aop_topics import (
    AOP_TOPIC_REGISTRY,
    OVERALL_ASSESSMENT_PROSE_CHILDREN,
    rated_aop_topic_keys,
    topics_for_xsd_child,
)
from backend.assessment.essentiality import (
    ESSENTIALITY_DESCRIPTORS,
    ESSENTIALITY_RUBRIC_ATTRIBUTION,
    EssentialityCall,
    assess_essentiality,
    build_essentiality_query,
    essentiality_rubric_block,
)
from backend.sources.aopwiki import AdjacencyMissing, AopWikiSnapshot, fetch_aop
from backend.models.aop import (
    Adjacency,
    AopEssentiality,
    AopEvaluationRecord,
    KeEssentialityEvidence,
    LevelOrigin,
    LinkStatus,
)
from backend.models.evaluation import (
    ConsiderationResult,
    EvaluationRecord,
    EvidenceConfidence,
    TailoredBHAssessment,
)
from backend.models.xsd_types import ConfidenceLevel
from backend.store.aop_db import AopStore
from backend.synthesis.aop_page import (
    build_aop_page_html,
    build_aop_xml,
    essentiality_table_html,
    render_aop_report,
    unassessed_links,
    validate_aop_xml,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


# ── fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def record(snapshot):
    return orch.build_record_from_structure(fetch_aop("42", snapshot), snapshot=snapshot)


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    s = CausalityStore(str(tmp_path / "t.duckdb"))
    yield s
    s.close()


def _consideration(rating: str) -> ConsiderationResult:
    return ConsiderationResult(
        rating=ConfidenceLevel(rating),
        evidence_confidence=EvidenceConfidence.MODERATE,
        narrative=f"A narrative supporting the {rating} call.",
        uncertainties="What is unresolved here.",
        supporting_statement_ids=["stmt-1"],
    )


def _child_record(ker_id: str, up, dn, *, bp="High", emp="Moderate",
                  qu="Low", overall="Moderate") -> EvaluationRecord:
    """A stored KER assessment, as the KER engine would have produced it."""
    return EvaluationRecord(
        id=f"eval-{ker_id}",
        ker_id=ker_id,
        version=1,
        aop_wiki_snapshot_version="fixture",
        ker_structure=_ker_structure(ker_id, up, dn),
        upstream_ke=up.structure,
        downstream_ke=dn.structure,
        tailored_bh=TailoredBHAssessment(
            biological_plausibility=_consideration(bp),
            empirical_support=_consideration(emp),
            quantitative_understanding=_consideration(qu),
            overall_ker_woe=ConfidenceLevel(overall),
            rollup_rationale="Derived by the KER engine, unchanged by the AOP layer.",
        ),
    )


def _ker_structure(ker_id, up, dn):
    from backend.models.xsd_types import KERStructure
    return KERStructure(id=f"ker-{ker_id}", aop_wiki_id=ker_id,
                        upstream_ke_id=up.structure.id,
                        downstream_ke_id=dn.structure.id)


def _stub_runner(record: AopEvaluationRecord, store):
    """A scripted stand-in for the KER engine, storing an ordinary evaluation."""
    def run(ker_id, progress_cb=None, **kwargs):
        link = record.link(ker_id)
        up = record.ke(link.upstream_ke_id)
        dn = record.ke(link.downstream_ke_id)
        child = _child_record(ker_id, up, dn)
        store.save_evaluation(child)
        if progress_cb:
            progress_cb(f"stub assessed KER {ker_id}")
        return child
    return run


def _stub_collector(rows):
    def collect(_record):
        return list(rows)
    return collect


def _stub_rater(level="Moderate", rationale="One rationale for the whole AOP.",
                uncertainties="The three §4B questions, answered."):
    def rate(rubric_block, rows):
        assert ESSENTIALITY_RUBRIC_ATTRIBUTION in rubric_block
        return EssentialityCall(confidence=ConfidenceLevel(level),
                                rationale=rationale, uncertainties=uncertainties)
    return rate


def _stub_llm(payload=None):
    def call(prompt: str) -> dict:
        return dict(payload or {
            "claims": [
                {"text": "The pathway is supported from the initiating event to "
                         "the cellular step.",
                 "source_ker_ids": ["1688"], "statement_ids": ["stmt-1"],
                 "not_characterised": False},
            ],
            "uncertainties": "What the assembled relationships leave open.",
        })
    return call


# ── A-01: essentiality is ONE call for the whole AOP ──────────────────────────

def _rating_like_fields(model) -> list[str]:
    """Fields that carry, or could carry, a confidence judgement."""
    out = []
    for name, field in model.model_fields.items():
        annotation = field.annotation
        candidates = [annotation] + list(getattr(annotation, "__args__", ()) or [])
        if any(isinstance(c, type) and issubclass(c, enum.Enum)
               and issubclass(c, str) and set(ConfidenceLevel) <= set(c)
               for c in candidates if isinstance(c, type)) or any(tok in name.lower()
                 for tok in ("rating", "confidence", "woe", "weight_of_evidence",
                             "score", "level")):
            out.append(name)
    return out


def test_no_per_key_event_rating_field_exists():
    """§4B makes ONE call for the entire AOP; Annex 1 fn 5 requires one rationale.

    A per-key-event rating would be a second verdict the Handbook does not
    define, so the per-KE evidence model must carry none. Checked over the model
    itself, not by grepping the source.
    """
    offending = _rating_like_fields(KeEssentialityEvidence)
    assert offending == [], (
        "KeEssentialityEvidence carries per-key-event rating-like field(s) "
        f"{offending}. Handbook §4B assesses essentiality for the ENTIRE AOP and "
        "Annex 1 footnote 5 states that only one rationale is required; the "
        "per-key-event row holds evidence only.")

    # And nothing nested inside it does either.
    for name, field in KeEssentialityEvidence.model_fields.items():
        annotation = field.annotation
        for candidate in [annotation] + list(getattr(annotation, "__args__", ()) or []):
            if isinstance(candidate, type) and hasattr(candidate, "model_fields"):
                assert _rating_like_fields(candidate) == [], (
                    f"{name} nests a model carrying a rating field")


def test_exactly_one_confidence_one_rationale_one_uncertainties():
    confidence_fields = [
        n for n, f in AopEssentiality.model_fields.items()
        if f.annotation is ConfidenceLevel
        or ConfidenceLevel in (getattr(f.annotation, "__args__", ()) or ())]
    assert confidence_fields == ["confidence"], confidence_fields
    for required in ("rationale", "uncertainties"):
        assert required in AopEssentiality.model_fields
        assert AopEssentiality.model_fields[required].annotation is str

    ess = AopEssentiality()
    assert isinstance(ess.confidence, ConfidenceLevel)
    assert isinstance(ess.rationale, str) and isinstance(ess.uncertainties, str)


def test_assess_essentiality_makes_one_call_over_every_key_event(record):
    rows = [KeEssentialityEvidence(
        ke_id="100", ke_title="Inhibition of CYP17 enzyme activity",
        study_type="knock-out model",
        what_was_manipulated="Cyp17a1 was deleted in the mouse",
        observed_impact="Testosterone synthesis did not occur downstream",
        statement_ids=["stmt-1"])]
    ess = assess_essentiality(record, collector=_stub_collector(rows),
                              rater=_stub_rater())
    assert ess.confidence is ConfidenceLevel.MODERATE
    assert ess.rationale and ess.uncertainties
    # Every key event is represented, including the ones with nothing behind them.
    assert {e.ke_id for e in ess.evidence} == {ke.id for ke in record.key_events}
    assert sorted(ess.kes_without_data()) == ["200", "300"]


def test_essentiality_with_no_evidence_abstains_rather_than_rating_low(record):
    ess = assess_essentiality(record, collector=_stub_collector([]),
                              rater=_stub_rater("High"))
    assert ess.confidence is ConfidenceLevel.NOT_SPECIFIED
    assert ess.abstention_kind == "no_evidence"
    assert "not evidence that the key events are not essential" in ess.rationale


def test_the_4b_rubric_is_embedded_with_its_full_attribution():
    block = essentiality_rubric_block()
    assert ESSENTIALITY_RUBRIC_ATTRIBUTION == "§4B, cross-referencing Annex 1"
    assert ESSENTIALITY_RUBRIC_ATTRIBUTION in block
    # The quoted bullets are §4B's own text; "Annex 1" alone would misattribute them.
    assert "Annex 1" in block and "§4B" in block
    for level in ("High", "Moderate", "Low"):
        assert ESSENTIALITY_DESCRIPTORS[level] in block
    assert "only one rationale is required" in block


def test_essentiality_query_carries_the_manipulation_vocabulary():
    q = build_essentiality_query("Inhibition of CYP17 enzyme activity",
                                 "Impaired fertility")
    for term in ("knock-out", "stop exposure", "reversibility", "antagonism"):
        assert term in q
    assert "Inhibition of CYP17 enzyme activity" in q


# ── A-03: the AOP topic registry ──────────────────────────────────────────────

def test_exactly_one_rated_aop_topic():
    assert rated_aop_topic_keys() == ["key_event_essentiality"]


def test_weight_of_evidence_is_an_unrated_synthesis():
    topic = AOP_TOPIC_REGISTRY["aop_weight_of_evidence"]
    assert topic.rated is False
    assert topic.kind.value == "synthesis"
    assert topic.handbook_section == "4C"
    assert topic.xsd_target == "weight-of-evidence-summary"


def test_every_topic_names_a_handbook_section_or_is_flagged():
    for key, topic in AOP_TOPIC_REGISTRY.items():
        if topic.non_handbook:
            assert topic.handbook_section == "", key
        else:
            assert topic.handbook_section.startswith("4"), key


def test_every_overall_assessment_child_has_a_producing_topic():
    for child in OVERALL_ASSESSMENT_PROSE_CHILDREN:
        assert topics_for_xsd_child(child), (
            f"no AOP topic produces overall-assessment/{child}")


def test_the_prose_children_are_the_schema_s_own():
    """The list is checked against the XSD so it cannot drift from it."""
    schema = etree.parse(str(Path(__file__).parent.parent.parent / "schema" / "aop-wiki.xsd"))
    ns = {"xs": "http://www.w3.org/2001/XMLSchema"}
    names = []
    for el in schema.iter("{http://www.w3.org/2001/XMLSchema}element"):
        if el.get("name") == "overall-assessment":
            for child in el.iter("{http://www.w3.org/2001/XMLSchema}element"):
                if child.get("name") and child.get("name") != "overall-assessment":
                    names.append(child.get("name"))
    assert names, "overall-assessment was not found in the schema"
    # uri is a link list, not prose, and is deliberately excluded.
    assert set(OVERALL_ASSESSMENT_PROSE_CHILDREN) == set(names) - {"uri"}
    assert ns  # the namespace map is part of the lookup contract above


def test_the_synthesis_agent_discards_an_aggregate_rating(record):
    agent = AopSynthesisAgent(_stub_llm({
        "claims": [{"text": "A claim.", "source_ker_ids": ["1688"],
                    "statement_ids": [], "not_characterised": False}],
        "rating": "High",
    }))
    out = agent.compose(record, {})
    woe = out["aop_weight_of_evidence"]
    assert woe.rating is None, (
        "the §4C synthesis must not carry an aggregate AOP-level rating")
    assert woe.extra["discarded_rating"] == "High"


# ── adjacency (A-09) ──────────────────────────────────────────────────────────

def test_adjacency_is_read_per_relationship_from_the_aop(record):
    assert record.link("1688").adjacency is Adjacency.ADJACENT
    assert record.link("1689").adjacency is Adjacency.NON_ADJACENT


def test_each_relationship_exports_its_own_adjacency(record):
    root = build_aop_xml(record)
    ns = {"a": "http://www.aopkb.org/aop-xml"}
    got = {}
    for rel in root.iter("{http://www.aopkb.org/aop-xml}relationship"):
        adj = rel.find("a:adjacency", ns).text
        got[rel.get("id")] = adj
    assert sorted(got.values()) == ["adjacent", "non-adjacent"]
    assert validate_aop_xml(root) == []


def test_a_missing_adjacency_raises_a_named_error():
    snap = AopWikiSnapshot(FIXTURES / "missing_adjacency_aop.xml")
    with pytest.raises(AdjacencyMissing) as exc:
        fetch_aop("42", snap)
    assert exc.value.aop_id == "42"
    assert exc.value.ker_id == "1689"
    assert "42" in str(exc.value) and "1689" in str(exc.value)
    assert "not defaulted" in str(exc.value)


def test_a_non_adjacent_link_carries_its_caveat_everywhere(record):
    link = record.link("1689")
    assert link.caveat and "non-adjacent in this AOP" in link.caveat
    assert link.caveat in render_aop_report(record)
    assert "non-adjacent" in build_aop_page_html(record)


# ── the "Not Specified" export policy (A-04) ──────────────────────────────────

def test_an_unassessed_relationship_exports_not_specified_and_is_listed(record):
    assert len(unassessed_links(record)) == 2
    root = build_aop_xml(record)
    ns = {"a": "http://www.aopkb.org/aop-xml"}
    for rel in root.iter("{http://www.aopkb.org/aop-xml}relationship"):
        # All three children are mandatory in the schema: omitting one would be
        # invalid, and omitting the element would drop the relationship.
        assert rel.find("a:adjacency", ns) is not None
        assert rel.find("a:quantitative-understanding-value", ns).text == "Not Specified"
        assert rel.find("a:evidence", ns).text == "Not Specified"
    assert validate_aop_xml(root) == []

    report = render_aop_report(record)
    assert "Not assessed, exported as “Not Specified”" in report
    assert "KER 1688" in report and "KER 1689" in report
    assert "not *assessed and found weak*" in report


# ── biological levels ─────────────────────────────────────────────────────────

def test_a_level_read_from_aop_wiki_is_labelled_as_a_lookup(record):
    ke = record.ke("100")
    assert ke.level == "Molecular"
    assert ke.level_origin is LevelOrigin.AOPWIKI
    assert "read from AOP-Wiki" in ke.level_annotation()


def test_an_inferred_level_is_never_presented_as_a_lookup(snapshot):
    def infer(title, description):
        return "Individual", "the event is measured as fecundity in the whole animal"

    rec = orch.build_record_from_structure(
        fetch_aop("42", snapshot), snapshot=snapshot, infer_level=infer)
    ke = rec.ke("300")
    assert ke.level == "Individual"
    assert ke.level_origin is LevelOrigin.INFERRED
    note = ke.level_annotation()
    assert "inferred by Ponder" in note and "not an AOP-Wiki value" in note
    assert "read from AOP-Wiki" not in note


def test_a_user_placement_is_attributed_and_survives_a_recompute(record, store):
    AopStore(store).save(record)
    rec = orch.apply_level_placements(
        record, [{"ke_id": "300", "level": "Individual"}],
        store=store, placed_by="L. Ladeira")
    ke = rec.ke("300")
    assert ke.level_origin is LevelOrigin.USER
    assert ke.level_placed_by == "L. Ladeira"
    assert isinstance(ke.level_placed_at, datetime)

    rec = orch.derive_aop_assessment(
        rec, store=store, llm_json=_stub_llm(),
        essentiality_collector=_stub_collector([]),
        essentiality_rater=_stub_rater())
    ke = rec.ke("300")
    assert ke.level == "Individual"
    assert ke.level_origin is LevelOrigin.USER, (
        "a recompute must never silently change a placement")
    assert ke.level_placed_by == "L. Ladeira"

    # And it reaches the report and the export as an attributed annotation.
    report = render_aop_report(rec)
    assert "placed by L. Ladeira" in report
    root = build_aop_xml(rec)
    placed = [el for el in root.iter("key-event")
              if el.get("level-origin") == "user"]
    assert placed and placed[0].get("placed-by") == "L. Ladeira"


def test_an_unknown_level_is_refused_rather_than_stored(record):
    with pytest.raises(ValueError):
        orch.apply_level_placements(record, [{"ke_id": "300", "level": "Molecule"}],
                                    persist=False)


def test_level_span_and_crossing_are_computed_per_relationship(record):
    link = record.link("1688")
    assert link.crosses_levels is True
    assert link.level_span == bio_levels.level_span("Molecular", "Cellular") == 2
    # The downstream event of 1689 has no level, so no span can be claimed.
    assert record.link("1689").level_span == 0


# ── the evidence-type map is advisory and never gates a rating ────────────────

def test_the_evidence_type_map_is_advisory(record, store):
    advice = bio_levels.evidence_advice("Molecular", "Individual")
    assert advice["advisory"] is True
    assert advice["crosses_levels"] and advice["wide_span"]
    assert advice["bridging_evidence"]
    assert "never constrains" in advice["note"] or "Advisory only" in advice["note"]


def test_an_advisory_hint_cannot_change_a_rating(record, store, monkeypatch):
    """The ratings an AOP records are the KER engine's, byte for byte.

    The cross-level advice is offered to retrieval and printed in the report; if
    it could move a rating it would be a rubric nobody wrote.
    """
    AopStore(store).save(record)
    rec = orch.run_ker_in_aop(record.id, "1688", store=store,
                              runner=_stub_runner(record, store))
    before = dict(rec.link("1688").ratings)

    # Make every relationship look maximally cross-level, then re-derive.
    monkeypatch.setattr(bio_levels, "EVIDENCE_TYPES_BY_LEVEL",
                        {k: ("a completely different evidence type",)
                         for k in bio_levels.EVIDENCE_TYPES_BY_LEVEL})
    monkeypatch.setattr(bio_levels, "CROSS_LEVEL_BRIDGING_EVIDENCE",
                        ("something else entirely",))
    rec = orch.derive_aop_assessment(
        rec, store=store, llm_json=_stub_llm(),
        essentiality_collector=_stub_collector([]), essentiality_rater=_stub_rater())
    assert rec.link("1688").ratings == before
    child = store.get_evaluation(rec.link("1688").evaluation_id)
    assert child.tailored_bh.biological_plausibility.rating is ConfidenceLevel.HIGH


# ── the store ─────────────────────────────────────────────────────────────────

def test_the_record_round_trips_through_the_store(record, store):
    aop_store = AopStore(store)
    aop_store.save(record)
    again = aop_store.get(record.id)
    assert again is not None
    assert again.aop_id == "42"
    assert [link.adjacency for link in again.ker_links] == [
        Adjacency.ADJACENT, Adjacency.NON_ADJACENT]
    rows = aop_store.list_all()
    assert rows and rows[0]["n_kers"] == 2 and rows[0]["n_done"] == 0
    links = aop_store.links(record.id)
    assert {l["ker_id"]: l["adjacency"] for l in links} == {
        "1688": "adjacent", "1689": "non-adjacent"}


def test_a_ker_inside_an_aop_stays_an_ordinary_evaluation(record, store):
    AopStore(store).save(record)
    rec = orch.run_ker_in_aop(record.id, "1688", store=store,
                              runner=_stub_runner(record, store))
    link = rec.link("1688")
    assert link.status is LinkStatus.DONE and link.evaluation_id
    # Reachable through the ordinary KER surface, not only through the AOP.
    assert store.get_evaluation(link.evaluation_id) is not None
    assert store.list_evaluations_for_ker("1688")
    assert AopStore(store).aops_containing_ker("1688")[0]["adjacency"] == "adjacent"


# ── the essentiality table has no confidence column ───────────────────────────

def test_the_essentiality_table_has_no_confidence_column(record):
    record.essentiality = AopEssentiality(
        confidence=ConfidenceLevel.MODERATE,
        rationale="One rationale for the whole AOP.",
        uncertainties="The three §4B questions, answered.",
        evidence=[
            KeEssentialityEvidence(
                ke_id="100", ke_title="Inhibition of CYP17 enzyme activity",
                study_type="knock-out model",
                what_was_manipulated="Cyp17a1 deleted",
                observed_impact="No downstream testosterone synthesis",
                statement_ids=["stmt-1"]),
            KeEssentialityEvidence(ke_id="300", ke_title="Impaired fertility",
                                   has_no_data=True),
        ])
    html = essentiality_table_html(record)
    headers = etree.HTML(html).xpath("//th/text()")
    assert headers == ["Key event", "Study type", "What was manipulated",
                       "Observed impact on downstream KEs / the AO",
                       "Grounded statements"]
    assert not any(h.lower().startswith(("confidence", "rating", "level"))
                   for h in headers)
    # The one call is stated once, above the table.
    assert html.count("Moderate") == 1
    assert "for the\n                        entire AOP" in html or "entire AOP" in html

    report = render_aop_report(record)
    assert "no confidence column" in report
    assert "No essentiality evidence was retrieved for this key event." in report


# ── end to end, offline ───────────────────────────────────────────────────────

def test_end_to_end_two_ker_aop(record, store, tmp_path):
    """Load, enumerate, assess with a stub, derive §4A-4F, export."""
    aop_store = AopStore(store)
    aop_store.save(record)
    assert [link.ker_id for link in record.ker_links] == ["1688", "1689"]

    runner = _stub_runner(record, store)
    for ker_id in ("1688", "1689"):
        record = orch.run_ker_in_aop(record.id, ker_id, store=store, runner=runner)
    assert record.n_done() == 2

    rows = [KeEssentialityEvidence(
        ke_id="100", ke_title="Inhibition of CYP17 enzyme activity",
        study_type="knock-out model",
        what_was_manipulated="Cyp17a1 was deleted in the mouse",
        observed_impact="Downstream testosterone synthesis did not occur",
        statement_ids=["stmt-1"])]
    record = orch.derive_aop_assessment(
        record, store=store, llm_json=_stub_llm(),
        essentiality_collector=_stub_collector(rows),
        essentiality_rater=_stub_rater())

    # Every §4 section is present, essentiality is the only rated one.
    for key in ("aop_overall_description", "aop_domain_of_applicability",
                "key_event_essentiality", "aop_weight_of_evidence",
                "aop_known_modulating_factors", "aop_quantitative_considerations",
                "potential_applications", "aop_overview", "aop_stressors"):
        assert key in record.aop_topic_results, key
    rated = [k for k, tr in record.aop_topic_results.items() if tr.rating is not None]
    assert rated == ["key_event_essentiality"]

    # The XML is schema-valid and carries the §4 block.
    root = build_aop_xml(record)
    assert validate_aop_xml(root) == []
    ns = {"a": "http://www.aopkb.org/aop-xml"}
    oa = root.find(".//a:overall-assessment", ns)
    assert oa is not None
    assert oa.find("a:key-event-essentiality-summary", ns).text
    assert oa.find("a:weight-of-evidence-summary", ns) is not None

    # The page renders, and the contract payload is the shape the panel expects.
    html = build_aop_page_html(record)
    assert "Essentiality of the Key Events" in html
    payload = record.api_payload()
    assert payload["n_kers"] == 2 and payload["n_done"] == 2
    topic = payload["aop_topic_results"]["key_event_essentiality"]
    assert topic["rated"] is True and topic["handbook_section"] == "4B"
    assert payload["aop_topic_results"]["aop_weight_of_evidence"]["rated"] is False
    assert payload["aop_topic_results"]["aop_weight_of_evidence"]["rating"] is None
    assert payload["essentiality"]["confidence"] == "Moderate"
    assert all("rating" not in row and "confidence" not in row
               for row in payload["essentiality"]["evidence"])

    errors = []
    out = tmp_path / "aop.xml"
    from backend.synthesis.aop_page import export_aop_to_file
    errors = export_aop_to_file(record, out)
    assert errors == [] and out.exists()


def test_the_synthesis_agent_records_an_untraceable_citation(record, store):
    agent = AopSynthesisAgent(_stub_llm({
        "claims": [{"text": "A claim resting on a relationship not in this AOP.",
                    "source_ker_ids": ["9999"], "statement_ids": [],
                    "not_characterised": False}],
        "uncertainties": "",
    }))
    out = agent.compose(record, {})
    tr = out["aop_overall_description"]
    assert "9999" in tr.ungrounded_citations
    assert tr.narrative_claims[0]["source_ker_ids"] == []
    assert "Untraceable citations" in render_aop_report(_with_topics(record, out))


def _with_topics(record, topics):
    record.aop_topic_results.update(topics)
    return record


# ── the native-JSON path (live-first load) ────────────────────────────────────

def test_the_native_json_path_reads_the_biological_level():
    """The gap this closes: a live-first load produced key events with no level.

    An AOP whose levels are missing cannot be laid out, cannot say whether a
    relationship crosses levels, and cannot carry the level annotation into its
    exports — so the mapper has to read the field the snapshot path already did.
    """
    from backend.sources.aopwiki import native_json as N

    ke = N.ke_from_native_json("100", {
        "id": 100, "title": "Inhibition of CYP17 enzyme activity",
        "biological_organization_level": "Molecular"})
    assert ke.biological_organization_level.value == "Molecular"
    # Case variants in the feed are mapped; an unknown value is left unset.
    assert N.level_from_native_json({"level": "cellular"}).value == "Cellular"
    assert N.level_from_native_json({"level": "Subatomic"}) is None
    assert N.level_from_native_json({}) is None


def test_the_native_json_path_reads_adjacency_off_the_aop():
    """Adjacency comes from the AOP's own relationship list, per (aop, ker).

    It used to be read off the AOP object itself on this path, which is a
    different field and is not per-relationship.
    """
    from backend.sources.aopwiki import native_json as N

    structure = N.aop_from_native_json("42", {
        "id": 42, "title": "A pathway",
        "aop_mies": [{"event_id": 100}], "aop_kes": [{"event_id": 200}],
        "aop_aos": [{"event_id": 300}],
        "relationships": [
            {"id": 1688, "adjacency": "adjacent",
             "weight_of_evidence": "High"},          # never read
            {"id": 1689, "adjacency": "non-adjacent",
             "quantitative_understanding": "Low"},   # never read
        ],
    })
    assert structure.relationships == [("1688", Adjacency.ADJACENT),
                                       ("1689", Adjacency.NON_ADJACENT)]
    assert [ke_id for ke_id, _ in structure.key_event_ids] == ["100", "200", "300"]
    assert structure.key_event_ids[0][1].value == "MIE"
    assert structure.key_event_ids[-1][1].value == "AO"


def test_the_native_json_path_refuses_a_missing_adjacency():
    from backend.sources.aopwiki import native_json as N

    with pytest.raises(AdjacencyMissing) as exc:
        N.aop_from_native_json("42", {"id": 42, "relationships": [{"id": 1689}]})
    assert exc.value.aop_id == "42" and exc.value.ker_id == "1689"


def test_aop_wiki_confidence_ratings_never_enter_the_record(record):
    """The fixture AOP declares its own evidence and QU values. None is read."""
    stored = record.model_dump_json()
    # The fixture's authored values for KER 1688 are evidence=High, QU=Moderate.
    for link in record.ker_links:
        assert link.ratings == {}
    assert "weight-of-evidence" not in stored
    # The authored §4 prose is available as CONTEXT on the structure object, but
    # no rating is copied onto any link or topic.
    assert all(tr.rating is None
               for key, tr in record.aop_topic_results.items())


def test_the_derivation_reports_unassessed_relationships(record, store):
    AopStore(store).save(record)
    rec = orch.derive_aop_assessment(
        record, store=store, llm_json=_stub_llm(),
        essentiality_collector=_stub_collector([]), essentiality_rater=_stub_rater())
    assert any("not assessed" in d for d in rec.degradations)
