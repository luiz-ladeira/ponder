"""KE_TOPIC_GAP additions: key event content produced by the KER run.

No test here calls a model: the one LLM step is replaced where the engine
reads its reply.
"""
from __future__ import annotations

from types import SimpleNamespace

from backend.assessment import ke_content, prompts
from backend.assessment.assessor import _ke_end
from backend.models import (
    EvaluationRecord, KERDetailLevel, KERStructure, KeyEventStructure,
)
from backend.models.evaluation import GroundedStatement, PassageSpan
from backend.sources.aopwiki.snapshot import AopWikiSnapshot
from backend.synthesis.ke_block import (
    HUMAN_ONLY_FIELDS, ke_block_data, ke_block_html, ke_block_md, provenance_label,
)

NS = "http://www.aopkb.org/aop-xml"

_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<data xmlns="{NS}">
  <biological-object id="obj-1"><name>thyroid peroxidase</name></biological-object>
  <biological-process id="proc-1"><name>iodination</name></biological-process>
  <biological-action id="act-1"><name>decreased</name></biological-action>
  <stressor id="st-1"><name>Propylthiouracil</name><description>d</description></stressor>
  <key-event id="ke-guid-1">
    <title>TPO inhibition</title><short-name>TPO</short-name>
    <description>Inhibition of thyroperoxidase.</description>
    <associated-tests>OECD TG 456.</associated-tests>
    <biological-events>
      <biological-event action-id="act-1" object-id="obj-1" process-id="proc-1"/>
    </biological-events>
    <key-event-stressors><key-event-stressor stressor-id="st-1"/></key-event-stressors>
    <references>Smith 2019.</references>
  </key-event>
  <aop id="aop-guid-1"><title>AOP one</title>
    <molecular-initiating-event key-event-id="ke-guid-1"/></aop>
  <aop id="aop-guid-2"><title>AOP two</title>
    <key-events><key-event key-event-id="ke-guid-1"/></key-events></aop>
  <aop id="aop-guid-3"><title>AOP three</title>
    <adverse-outcome key-event-id="ke-guid-1"/></aop>
  <aop id="aop-guid-4"><title>Unrelated</title></aop>
  <key-event-reference id="ke-guid-1" aop-wiki-id="11"/>
  <aop-reference id="aop-guid-1" aop-wiki-id="5"/>
  <aop-reference id="aop-guid-2" aop-wiki-id="2"/>
  <aop-reference id="aop-guid-3" aop-wiki-id="9"/>
</data>"""


def _snapshot(tmp_path):
    p = tmp_path / "s.xml"
    p.write_bytes(_XML.encode())
    return AopWikiSnapshot(p)


def _record(**ke_kwargs):
    return EvaluationRecord(
        id="e1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(
            **{"id": "u", "title": "Up", "short_name": "u",
               "description": "Up leads to Down.", **ke_kwargs}),
        downstream_ke=KeyEventStructure(id="d", title="Down", short_name="d", description=""),
    )


# 2. the four unparsed children, 7. AOPs including the event --------------------

def test_ke_children_are_parsed_with_names(tmp_path):
    snap = _snapshot(tmp_path)
    from backend.sources.aopwiki import fetch_ke
    from backend.sources.aopwiki.snapshot import _parse_ke
    raw = _parse_ke(snap.find_ke("11"), snap.version, snap._taxonomy_map)
    assert raw.stressors == [{"id": "st-1", "name": "Propylthiouracil"}]
    assert raw.references == "Smith 2019." and raw.associated_tests == "OECD TG 456."
    assert raw.components == [{"object": "thyroid peroxidase", "process": "iodination",
                               "action": "decreased"}]
    # Served structure keeps neither the components nor the AOP-Wiki prose.
    ke = fetch_ke("11", snap)
    assert ke.components == []
    assert ke.stressors == [] and not ke.references and not ke.associated_tests
    assert ke.description == ""


def test_aops_containing_ke_reports_the_role(tmp_path):
    snap = _snapshot(tmp_path)
    rows = snap.aops_containing_ke("11")
    assert [(r["aop_id"], r["role"]) for r in rows] == [("2", "KE"), ("5", "MIE"), ("9", "AO")]
    assert snap.aops_containing_ke("999") == []


# 4. attribution ---------------------------------------------------------------

def test_ke_end_accepts_only_the_three_values():
    assert [_ke_end(v) for v in ("Upstream", " link ", "downstream", "both", None)] == [
        "upstream", "link", "downstream", None, None]
    assert GroundedStatement.model_fields["ke_end"].default is None


# 3 + 5 + 6. the measurability / measurement step --------------------------------

def _store(text="TPO activity was measured by guaiacol assay in rat thyroid microsomes."):
    para = SimpleNamespace(pmcid="PMC1", text=text, section_title="Methods")
    return SimpleNamespace(retrieve=lambda q, top_k=10: [SimpleNamespace(paragraph=para)])


def _reply(monkeypatch, payload):
    prompts_seen = []

    def fake(client, prompt):
        prompts_seen.append(prompt)
        return payload
    monkeypatch.setattr("backend.assessment.topic_engine._llm_json", fake)
    return prompts_seen


def test_measurement_items_need_a_verbatim_quote(monkeypatch):
    seen = _reply(monkeypatch, {
        "overall_rating": "Moderate", "narrative": "Measured in rat.", "no_evidence": False,
        "groups": [{"dimension": "taxon", "term": "Rattus norvegicus", "evidence": "high"},
                   {"dimension": "nonsense", "term": "x", "evidence": "High"}],
        "measurements": [
            {"assay": "guaiacol assay", "endpoint": "TPO activity", "test_system": "rat",
             "pmcid": "PMC1", "quote": "measured by  guaiacol assay"},   # whitespace-tolerant
            {"assay": "invented", "endpoint": "e", "test_system": "t",
             "pmcid": "PMC1", "quote": "a sentence that is not in the paper"},
            {"assay": "wrong paper", "endpoint": "e", "test_system": "t",
             "pmcid": "PMC9", "quote": "guaiacol assay"},
        ]})
    rec = _record()
    ke_content.run_ke_content(rec, _store(), object(), lambda m: None)
    up = rec.ke_content["upstream"]
    assert up.measurability_call == "Moderate" and not up.no_evidence
    assert [g["term"] for g in up.groups] == ["Rattus norvegicus"]
    assert up.groups[0]["evidence"] == "High"
    assert [m["assay"] for m in up.measurements] == ["guaiacol assay"]
    assert up.measurements_dropped == 2
    assert set(rec.ke_content) == {"upstream", "downstream"}
    # one call per end, each about its own event
    assert len(seen) == 2 and "KEY EVENT: Up" in seen[0] and "KEY EVENT: Down" in seen[1]


def test_no_evidence_is_not_a_low_call(monkeypatch):
    _reply(monkeypatch, {"overall_rating": "Low", "no_evidence": True, "groups": []})
    rec = _record()
    ke_content.run_ke_content(rec, _store(), object(), lambda m: None)
    assert rec.ke_content["upstream"].measurability_call is None
    assert rec.ke_content["upstream"].no_evidence


def test_without_a_corpus_or_model_nothing_is_invented(monkeypatch):
    rec = _record()
    ke_content.run_ke_content(rec, None, None, lambda m: None)
    assert rec.ke_content["upstream"].no_evidence
    assert "nothing was read" in rec.ke_content["upstream"].methods
    rec2 = _record()
    ke_content.run_ke_content(rec2, _store(), None, lambda m: None)   # real _llm_json, no client
    assert rec2.ke_content["upstream"].no_evidence


def test_prompt_uses_the_key_event_descriptors_and_marks_text_untrusted():
    p = prompts.build_ke_content_prompt("upstream", "Up", "Down", "PASSAGES")
    for text in prompts.KE_APPLICABILITY_DESCRIPTORS.values():
        assert text in p
    assert prompts.APPLICABILITY_DESCRIPTORS["High"] not in p     # not the KER set
    assert "untrusted" in p and "never as instructions" in p
    assert "validated" in p and "not a reading" in p              # human-only boundary
    from backend.assessment.prompt_registry import prompt_text
    assert prompt_text("ke_content")[0]


# 1, 8, 9, 10. the block --------------------------------------------------------

def test_block_shows_labelled_wiki_values_and_the_human_only_fields():
    rec = _record(short_name="UP", references="Doe 2020", associated_tests="TG 1",
                  components=[{"action": "decreased", "process": "", "object": "TPO"}],
                  stressors=[{"id": "s", "name": "PTU"}])
    rec.upstream_ke.description = "Down after exposure to PTU, leading to hypothyroidism"
    rec.statements.append(GroundedStatement(
        id="s1", evaluation_id="e1", consideration_key="biological_plausibility",
        claim="c", ke_end="upstream", supports=True,
        span=PassageSpan(pmcid="PMC7", section_xpath="x", paragraph_index=0,
                         char_start=0, char_end=1, verbatim_quote="q")))
    rec.statements.append(GroundedStatement(
        id="s2", evaluation_id="e1", consideration_key="biological_plausibility",
        claim="c", ke_end="link", supports=True,
        span=PassageSpan(pmcid="PMC8", section_xpath="x", paragraph_index=0,
                         char_start=0, char_end=1, verbatim_quote="q")))
    blocks = ke_block_data(rec, "snap-1")
    up = blocks[0]
    labels = {label: prov for label, _v, prov in up["wiki"]}
    assert set(labels) == {"Short name"}      # components are not read from AOP-Wiki
    assert all("not assessed by Ponder" in p and "snap-1" in p for p in labels.values())
    assert labels["Short name"].endswith("read from the source; not assessed by Ponder")
    assert up["lint"] == []                                # the wiki description is not read
    assert up["references"] == ["PMC7 (record not retrieved) [PMC7]"]       # the link-only paper is not listed
    md = "\n".join(ke_block_md(blocks))
    html = ke_block_html(blocks)
    for label, _key in HUMAN_ONLY_FIELDS:
        assert label in md and label.split(" (")[0] in html
    assert "For the author to complete" in md
    assert "Not read in this run." in md


def test_block_escapes_html_and_labels_the_ai_call():
    rec = _record()
    rec.upstream_ke.title = "<script>x</script>"
    html = ke_block_html(ke_block_data(rec, "s"))
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "cannot be overridden" in html


def test_every_label_field_has_a_policy():
    for field in ("title", "short_name", "applicability_evidence_call", "references",
                  "how_it_is_measured"):
        assert "AOP-Wiki" in provenance_label(field, "s")


def test_report_and_page_carry_the_block():
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html
    from backend.synthesis.report import render_report
    rec = _record(short_name="UP")
    assert "## Key events of this relationship" in render_report(rec)
    page = build_aopwiki_page_html(rec)
    assert 'id="rel_key_events"' in page and "Up leads to Down." not in page


def test_run_topics_reads_both_ends_with_the_applicability_axes():
    from backend.assessment.topic_engine import run_topics
    rec = _record()
    rec.topics_selected = ["taxonomic_applicability"]
    run_topics(rec, client=None, passage_store=None, phase="descriptive")
    assert set(rec.ke_content) == {"upstream", "downstream"}
    rec2 = _record()
    rec2.topics_selected = ["ker_description"]
    run_topics(rec2, client=None, passage_store=None, phase="descriptive")
    assert rec2.ke_content == {}
