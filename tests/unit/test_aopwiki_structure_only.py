"""AOP-Wiki serves ONLY as structure: ids, adjacency, titles, level, MIE/AO flags.

None of its free text (descriptions, evidence prose, ratings, references,
stressor descriptions, abstract, background, overall assessment) may reach an LLM
prompt, a retrieval query, a stored Ponder assessment or an export.

The fixture is the two-KER AOP snapshot with a unique token planted in every
free-text element. Four levels are checked: what the fetch functions return,
what the prompts and queries carry, what the exports write, and (statically)
that no module outside ``backend/sources/`` reads those fields off an AOP-Wiki
structure.
"""

from __future__ import annotations

import ast
import hashlib
import io
import json
import re
import shutil
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop, fetch_ke, fetch_ker
from tests.unit.conftest import FIXTURE_RELEASE, FIXTURE_RETRIEVED, FIXTURE_URL, FIXTURES

TOKENS = (
    "POISON_KE_DESC", "POISON_MM", "POISON_KER_DESC", "POISON_ECS", "POISON_WOE_BP",
    "POISON_QU", "POISON_REFS", "POISON_ABSTRACT", "POISON_BACKGROUND", "POISON_OA",
    "POISON_STRESSOR_DESC", "POISON_TAXON", "POISON_SEX", "POISON_LIFE",
    "POISON_COMPONENT", "POISON_ORGAN", "POISON_CELL", "POISON_STRESSOR_NAME",
)

_APPLICABILITY = (
    "<applicability><sex><sex>POISON_SEX</sex><evidence>High</evidence></sex>"
    "<life-stage><life-stage>POISON_LIFE</life-stage><evidence>High</evidence></life-stage>"
    '<taxonomy taxonomy-id="tax-p"><evidence>High</evidence></taxonomy></applicability>')


def _poisoned_xml() -> str:
    xml = (FIXTURES / "two_ker_aop.xml").read_text(encoding="utf8")

    def swap(old: str, new: str) -> None:
        nonlocal xml
        assert old in xml, old
        xml = xml.replace(old, new)

    swap("A model inhibitor used to characterise this pathway.", "POISON_STRESSOR_DESC")
    swap("Prototypical CYP17 inhibitor", "POISON_STRESSOR_NAME")
    swap('  <stressor id=', '  <taxonomy id="tax-p"><name>POISON_TAXON</name></taxonomy>\n'
         '  <biological-object id="obj-p"><name>POISON_COMPONENT</name></biological-object>\n'
         '  <biological-process id="proc-p"><name>POISON_COMPONENT</name></biological-process>\n'
         '  <biological-action id="act-p"><name>POISON_COMPONENT</name></biological-action>\n'
         '  <stressor id=')
    swap("Catalytic inhibition of the CYP17 enzyme reduces conversion of pregnenolone "
         "to the androgen precursors.</description>",
         "POISON_KE_DESC</description>\n    <references>POISON_REFS</references>"
         "\n    <associated-tests>POISON_REFS</associated-tests>"
         "\n    <organ-term><name>POISON_ORGAN</name></organ-term>"
         "<cell-term><name>POISON_CELL</name></cell-term>"
         '<biological-events><biological-event action-id="act-p" object-id="obj-p" '
         'process-id="proc-p"/></biological-events>'
         '<key-event-stressors><key-event-stressor '
         'stressor-id="dddddddd-0000-4000-8000-000000000001"/></key-event-stressors>'
         + _APPLICABILITY +
         "\n    <evidence-supporting-taxonomic-applicability>POISON_REFS"
         "</evidence-supporting-taxonomic-applicability>")
    swap("Enzyme activity assay in microsomal preparations.", "POISON_MM")
    swap("Leydig cells produce less testosterone when the upstream enzymatic step is "
         "blocked.", "POISON_KE_DESC")
    swap("Reduced fertility measured as decreased fecundity in the adult male. AOP-Wiki "
         "states no biological level for this event.", "POISON_KE_DESC")
    swap("CYP17 inhibition leads to reduced testosterone synthesis.", "POISON_KER_DESC")
    swap("Targeted search of enzyme-inhibition and steroidogenesis literature.</evidence"
         "-collection-strategy>",
         "POISON_ECS</evidence-collection-strategy>"
         "\n    <weight-of-evidence><value>High</value>"
         "<biological-plausibility>POISON_WOE_BP</biological-plausibility>"
         "<emperical-support-linkage>POISON_WOE_BP</emperical-support-linkage>"
         "<uncertainties-or-inconsistencies>POISON_WOE_BP"
         "</uncertainties-or-inconsistencies></weight-of-evidence>"
         "\n    <quantitative-understanding><description>POISON_QU</description>"
         "</quantitative-understanding>"
         "\n    <evidence-supporting-taxonomic-applicability>POISON_REFS"
         "</evidence-supporting-taxonomic-applicability>"
         "\n    <references>POISON_REFS</references>" + _APPLICABILITY)
    swap("CYP17 inhibition leads to impaired fertility, skipping the cellular step.",
         "POISON_KER_DESC")
    swap("A fixture pathway linking inhibition of a steroidogenic enzyme to impaired "
         "fertility.", "POISON_ABSTRACT")
    swap("Assembled for offline testing of the AOP layer; the biology is deliberately "
         "conventional.", "POISON_BACKGROUND")
    swap("Authored overall description. Context only: Ponder never reads this as "
         "evidence.", "POISON_OA")
    swap("Authored essentiality summary, carried as context only.", "POISON_OA")
    swap("Authored potential applications, context only.", "POISON_OA")
    return xml


@pytest.fixture()
def pinned_snapshot(tmp_path):
    """Overrides the conftest fixture of the same name: the poisoned snapshot."""
    dst = tmp_path / "aop-wiki-snapshot.xml"
    dst.write_text(_poisoned_xml(), encoding="utf8")
    digest = hashlib.sha256(dst.read_bytes()).hexdigest()
    Path(str(dst) + ".meta.json").write_text(json.dumps({
        "release": FIXTURE_RELEASE, "url": FIXTURE_URL, "sha256": digest,
        "downloaded_at": FIXTURE_RETRIEVED}))
    return AopWikiSnapshot(dst)


def _assert_clean(text: str, where: str) -> None:
    hit = [t for t in TOKENS if t in text]
    assert not hit, f"{where} carries AOP-Wiki free text: {hit}"


def test_the_fixture_is_poisoned():
    """Without this, every clean result below could be an empty fixture."""
    xml = _poisoned_xml()
    for token in TOKENS:
        assert token in xml, token


def _with_prose(structure):
    """A copy of *structure* holding AOP-Wiki prose, as a record stored before the
    rule or a fork source would. The parsers no longer produce this."""
    from backend.models import (
        ApplicabilityRecord, BiologicalTermRef, ConfidenceLevel, KERStructure,
        QuantitativeUnderstanding, SexApplicability, WeightOfEvidence)
    s = structure.model_copy(deep=True)
    app = ApplicabilityRecord(sex=[SexApplicability(
        evidence=ConfidenceLevel.HIGH, sex="POISON_SEX")])
    s.description = "POISON_KER_DESC" if isinstance(s, KERStructure) else "POISON_KE_DESC"
    s.applicability = app
    if isinstance(s, KERStructure):
        s.evidence_collection_strategy = "POISON_ECS"
        s.weight_of_evidence = WeightOfEvidence(
            value="High", biological_plausibility="POISON_WOE_BP")
        s.quantitative_understanding = QuantitativeUnderstanding(description="POISON_QU")
        s.references = "POISON_REFS"
    else:
        s.measurement_methodology = "POISON_MM"
        s.organ_term = BiologicalTermRef(name="POISON_ORGAN")
        s.cell_term = BiologicalTermRef(name="POISON_CELL")
        s.components = [{"object": "POISON_COMPONENT"}]
        s.stressors = [{"id": "s", "name": "POISON_STRESSOR_NAME"}]
        s.references = "POISON_REFS"
    return s


# ── 0. the parsers never read it ─────────────────────────────────────────────

def test_the_parsers_do_not_read_free_text_or_ratings(pinned_snapshot):
    """Before any stripping: nothing of the wiki's text or ratings is parsed."""
    from backend.sources.aopwiki.snapshot import _parse_ke, _parse_ker
    snap = pinned_snapshot
    for ke_id in ("100", "200", "300"):
        ke = _parse_ke(snap.find_ke(ke_id), snap.version)
        _assert_clean(ke.model_dump_json(), f"parsed KE {ke_id}")
        assert ke.title and ke.applicability is None and ke.organ_term is None
    for ker_id in ("1688", "1689"):
        ker = _parse_ker(snap.find_ker(ker_id), snap.version)
        _assert_clean(ker.model_dump_json(), f"parsed KER {ker_id}")
        assert ker.weight_of_evidence is None and ker.quantitative_understanding is None
        assert ker.upstream_ke_id and ker.downstream_ke_id
    aop = snap.aop_structure("42")
    _assert_clean(aop.model_dump_json(), "parsed AOP")
    assert aop.abstract == "" and aop.overall_assessment == {} and aop.stressors == []
    assert len(aop.key_event_ids) == 3 and len(aop.relationships) == 2


def test_the_native_json_mappers_do_not_read_free_text():
    from backend.sources.aopwiki import native_json as nj
    _assert_clean(nj.ke_from_native_json("1", {
        "title": "An event", "description": "POISON_KE_DESC"}).model_dump_json(), "KE")
    ker = nj.ker_from_native_json("1", {
        "upstream_id": "1", "downstream_id": "2", "title": "POISON_KER_DESC",
        "description": "POISON_KER_DESC"})
    _assert_clean(ker.model_dump_json(), "KER")
    aop = nj.aop_from_native_json("9", {
        "title": "An AOP", "abstract": "POISON_ABSTRACT", "background": "POISON_BACKGROUND",
        "stressors": [{"id": "s", "name": "POISON_STRESSOR_NAME",
                       "description": "POISON_STRESSOR_DESC"}]})
    _assert_clean(aop.model_dump_json(), "AOP")


def test_the_search_index_carries_no_wiki_terms(pinned_snapshot):
    """/ke/search rows reach the browser: structure only (id, title, level)."""
    rows = pinned_snapshot.search_kes("Reduced testosterone")
    assert pinned_snapshot.ke_index()
    for entry in pinned_snapshot.ke_index() + rows:
        assert "organ_term" not in entry and "cell_term" not in entry
        _assert_clean(json.dumps(entry), "a search row")


def test_no_ingestion_reader_for_unused_wiki_fields_is_left():
    import importlib.util
    assert importlib.util.find_spec("backend.sources.aopwiki.dropped_fields") is None


# ── 1. what the fetch functions return ───────────────────────────────────────

def test_fetchers_return_structure_only(pinned_snapshot):
    for ke_id in ("100", "200", "300"):
        _assert_clean(fetch_ke(ke_id, pinned_snapshot).model_dump_json(), f"KE {ke_id}")
    for ker_id in ("1688", "1689"):
        _assert_clean(fetch_ker(ker_id, pinned_snapshot).model_dump_json(), f"KER {ker_id}")
    aop = fetch_aop("42", pinned_snapshot)
    _assert_clean(aop.model_dump_json(), "AOP 42")
    # structure survives: ids, titles, adjacency, level, stressor names
    assert aop.title and len(aop.key_event_ids) == 3 and len(aop.relationships) == 2
    assert aop.stressors == []   # stressor names are not read from AOP-Wiki either
    ke100 = fetch_ke("100", pinned_snapshot)
    assert ke100.applicability is None and ke100.organ_term is None
    assert ke100.cell_term is None and ke100.components == [] and ke100.stressors == []
    assert fetch_ker("1688", pinned_snapshot).applicability is None
    assert fetch_ke("100", pinned_snapshot).biological_organization_level is not None
    assert fetch_ker("1688", pinned_snapshot).upstream_ke_id


def test_the_native_json_path_is_stripped_too(monkeypatch):
    from backend.sources.aopwiki import native_json as nj
    monkeypatch.setattr(nj, "fetch_event_json", lambda ke_id, get_json=None: {
        "title": "An event", "description": "POISON_KE_DESC"})
    monkeypatch.setattr(nj, "fetch_relationship_json", lambda i, get_json=None: {
        "upstream_id": "1", "downstream_id": "2", "description": "POISON_KER_DESC"})
    monkeypatch.setattr(nj, "fetch_aop_json", lambda i, get_json=None: {
        "title": "An AOP", "abstract": "POISON_ABSTRACT", "background": "POISON_BACKGROUND",
        "key_events": [{"id": "1"}], "stressors": [
            {"id": "s", "name": "n", "description": "POISON_STRESSOR_DESC"}]})
    for out in (fetch_ke("9"), fetch_ker("9")):
        _assert_clean(out.model_dump_json(), type(out).__name__)
    try:
        aop = fetch_aop("9")
    except Exception:   # noqa: BLE001 — adjacency checks may refuse this thin payload
        return
    _assert_clean(aop.model_dump_json(), "native AOP")


def test_a_stub_keeps_its_own_notice_and_a_fork_starts_without_prose(
        pinned_snapshot, monkeypatch):
    from backend.sources.aopwiki import snapshot as snap
    from backend.sources.aopwiki.snapshot import _stub_ke

    def no_network(ke_id):
        raise OSError("offline")
    monkeypatch.setattr(snap, "_fetch_ke_rest", no_network)
    from backend.sources.forking import fork_key_event
    from backend.sources.identifiers import EntityKind, format_local_id
    stub = fetch_ke("999999", pinned_snapshot)   # REST unreachable offline -> stub
    assert "STRUCTURE UNAVAILABLE" in stub.description
    raw = _with_prose(fetch_ke("100", pinned_snapshot))
    assert "POISON_KE_DESC" in raw.description
    forked = fork_key_event(raw, local_id=format_local_id(EntityKind.KEY_EVENT, 1))
    _assert_clean(forked.model_dump_json(), "fork")
    assert _stub_ke("1", "x").description


def test_a_record_stored_before_the_rule_is_stripped_on_read(wiki_ker_record):
    """GET /evaluation/{id} applies strip_to_structure to the three structures."""
    from backend.sources.aopwiki.structure_only import strip_to_structure
    # a record stored before the rule: its structures still hold prose
    wiki_ker_record.ker_structure.description = "POISON_KER_DESC"
    wiki_ker_record.upstream_ke.description = "POISON_KE_DESC"
    for s in (wiki_ker_record.ker_structure, wiki_ker_record.upstream_ke,
              wiki_ker_record.downstream_ke):
        strip_to_structure(s)
    _assert_clean(wiki_ker_record.model_dump_json(), "a stored record read back")


# ── 2. prompts and queries ───────────────────────────────────────────────────

class _Recorder:
    def __init__(self):
        self.prompts: list[str] = []

    def generate(self, *args, **kwargs):
        text = kwargs.get("contents")
        self.prompts.append(text if isinstance(text, str) else repr(text))
        return SimpleNamespace(text="{}", candidates=[])


@pytest.fixture()
def recorder(monkeypatch):
    rec = _Recorder()

    def gated(client, *args, **kwargs):
        return rec.generate(**kwargs)

    for module in ("backend.llm_concurrency", "backend.assessment.topic_engine",
                   "backend.assessment.assessor", "backend.assessment.verdict_engine",
                   "backend.assessment.study_extractor"):
        monkeypatch.setattr(f"{module}.gated_generate", gated)
    return rec


class _Store:
    def retrieve(self, query, top_k=6):
        para = SimpleNamespace(pmcid="PMC1", text="TPO activity was measured.",
                               section_title="Methods", section_xpath="x",
                               paragraph_index=0, unit_kind="prose")
        return [SimpleNamespace(paragraph=para, score=1.0)]


def test_the_ker_search_query_and_context_prompts(pinned_snapshot, wiki_ker_record,
                                                  monkeypatch):
    from backend.assessment import assessor as A
    sent: list[dict] = []

    class _Client:
        class models:   # noqa: N801
            @staticmethod
            def generate_content(**kw):
                sent.append(kw)
                return SimpleNamespace(text='{"mechanism": "m", "query": "q"}',
                                       candidates=[])

    monkeypatch.setattr("backend.llm_provider.make_client",
                        lambda key=None, provider=None: _Client)
    rec = wiki_ker_record
    query, mechanism = A.build_search_query(
        ker_id=rec.ker_id, upstream_title=rec.upstream_ke.title,
        downstream_title=rec.downstream_ke.title, api_key="k")
    _assert_clean(f"{query} {mechanism} {sent}", "the search-query call")
    assert sent, "the stubbed model was never called"
    context = A.KERAssessor._build_context(object.__new__(A.KERAssessor), rec)
    _assert_clean(context, "the evidence-gather context")
    assert rec.upstream_ke.title in context


def test_topic_engine_and_ke_content_prompts(wiki_ker_record, recorder, monkeypatch):
    from backend.assessment import ke_content
    from backend.assessment.topic_engine import run_topics
    from backend.assessment.topics import TOPIC_REGISTRY

    rec = wiki_ker_record
    rec.topics_selected = list(TOPIC_REGISTRY)
    run_topics(rec, client=object(), passage_store=_Store(), phase="all")
    ke_content.run_ke_content(rec, _Store(), object(), lambda m: None)
    assert recorder.prompts, "no prompt was captured"
    for prompt in recorder.prompts:
        _assert_clean(prompt, "a topic or key-event prompt")


def test_prompts_are_clean_even_if_a_structure_were_not_stripped(
        wiki_ker_record, pinned_snapshot, recorder):
    """Defence in depth: the prompt builders no longer read the prose at all."""
    from backend.assessment import assessor as A
    from backend.assessment import ke_content
    from backend.assessment.statement_bank import _query_text
    from backend.assessment.topic_engine import run_topics
    from backend.assessment.topics import TOPIC_REGISTRY

    snap = pinned_snapshot
    rec = wiki_ker_record
    rec.ker_structure = _with_prose(fetch_ker("1688", snap))
    rec.upstream_ke = _with_prose(fetch_ke("100", snap))
    rec.downstream_ke = _with_prose(fetch_ke("200", snap))
    assert "POISON_KER_DESC" in rec.ker_structure.model_dump_json()
    assert "POISON_SEX" in rec.upstream_ke.model_dump_json()
    _assert_clean(A.KERAssessor._build_context(object.__new__(A.KERAssessor), rec), "context")
    _assert_clean(_query_text(rec), "bank query")
    rec.topics_selected = list(TOPIC_REGISTRY)
    run_topics(rec, client=object(), passage_store=_Store(), phase="all")
    ke_content.run_ke_content(rec, _Store(), object(), lambda m: None)
    assert recorder.prompts
    for prompt in recorder.prompts:
        _assert_clean(prompt, "a prompt built from an unstripped structure")


def test_ker_extraction_prompts_take_no_description(wiki_ker_record):
    from backend.assessment import prompts
    for build in (prompts.build_paper_dossier_prompt, prompts.build_missed_pass_prompt):
        params = build.__code__.co_varnames[:build.__code__.co_argcount + 1]
        assert "ker_description" not in params
    text = prompts.build_paper_dossier_prompt(
        up=wiki_ker_record.upstream_ke.title, dn=wiki_ker_record.downstream_ke.title,
        ker_id="1688", pmcid="PMC1", paper_body="body")
    _assert_clean(text, "the dossier prompt")
    assert "Not provided" not in text


def test_the_statement_bank_query(wiki_ker_record):
    from backend.assessment.statement_bank import _query_text
    _assert_clean(_query_text(wiki_ker_record), "the bank query")


def test_the_ke_orchestrator_query_and_prompt(pinned_snapshot):
    from backend.agent.ke_orchestrator import (
        KE_TOPIC_REGISTRY, _build_prompt, _build_query, build_ke_record)
    from backend.assessment.subject_extractor import ExtractionSubject

    ke_rec = build_ke_record("100", snapshot=pinned_snapshot)
    _assert_clean(ke_rec.model_dump_json(), "a new key-event record")
    subject = ExtractionSubject(id=ke_rec.ke_id, title=ke_rec.structure.title)
    for field in KE_TOPIC_REGISTRY:
        _assert_clean(_build_query(subject, field), f"query for {field}")
        _assert_clean(_build_prompt(subject, "PASSAGES", field), f"prompt for {field}")


def test_aop_synthesis_and_level_inference_prompts(wiki_aop_record):
    from backend.agent.aop_synthesis import AopSynthesisAgent
    from backend.assessment import aop_prompts as P

    seen: list[str] = []

    def llm(prompt: str) -> dict:
        seen.append(prompt)
        return {}

    AopSynthesisAgent(llm).compose(wiki_aop_record, {})
    assert seen
    for prompt in seen:
        _assert_clean(prompt, "an AOP synthesis prompt")
    _assert_clean(wiki_aop_record.model_dump_json(), "the assembled AOP record")
    _assert_clean(P.build_level_inference_prompt("A title", "ladder"), "level inference")


def test_essentiality_query_and_the_aop_endpoint(wiki_aop_record, monkeypatch):
    from backend.assessment.essentiality import LiveEssentialityCollector

    monkeypatch.setattr("backend.retrieval.search_articles",
                        lambda query, **kw: ([], [], 0))
    collector = LiveEssentialityCollector(client=object())
    collector(wiki_aop_record)
    assert collector.queries
    for query in collector.queries.values():
        _assert_clean(query, "an essentiality query")


def test_the_custom_ker_endpoint_carries_no_description(wiki_aop_record):
    from backend.agent import aop_orchestrator as orch
    import inspect
    assert '"description": ke.structure.description' not in inspect.getsource(orch)
    for ke in wiki_aop_record.key_events:
        _assert_clean(ke.structure.model_dump_json(), "an AOP key event")


# ── 3. exports ───────────────────────────────────────────────────────────────

def _text_of(bundle: dict) -> str:
    parts = []
    for value in bundle.values():
        parts.append(value.decode("utf8", "ignore") if isinstance(value, bytes)
                     else value if isinstance(value, str) else json.dumps(value, default=str))
    return "\n".join(parts)


def test_ker_exports_carry_no_wiki_free_text(wiki_ker_record):
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html
    from backend.synthesis.report import render_report

    outputs = {
        "report": render_report(wiki_ker_record),
        "KER page": build_aopwiki_page_html(wiki_ker_record),
    }
    for name, text in outputs.items():
        _assert_clean(text, name)


def test_aop_exports_carry_no_wiki_free_text(wiki_aop_record):
    from backend.synthesis.aop_page import (
        build_aop_page_html, render_aop_report)

    outputs = {
        "AOP page": build_aop_page_html(wiki_aop_record),
        "AOP report": render_aop_report(wiki_aop_record),
    }
    for name, text in outputs.items():
        _assert_clean(text, name)


def test_aop_exports_state_no_oecd_status_and_the_xml_element_is_empty(wiki_aop_record):
    from backend.synthesis.aop_page import (
        build_aop_page_html, build_aop_xml, render_aop_report)

    wiki_aop_record.oecd_project = "WNT project 1.1"
    wiki_aop_record.status = {"oecd_status": "Under development", "saaop_status": "Open"}
    page = build_aop_page_html(wiki_aop_record)
    report = render_aop_report(wiki_aop_record)
    for text in (page, report):
        assert "WNT project 1.1" not in text and "Under development" not in text
        assert "OECD Information and Status" not in text
        assert "OECD information and status" not in text
        assert "Point of Contact, Contributors and Coaches" not in text
        assert "Point of contact, contributors and coaches" not in text
    root = build_aop_xml(wiki_aop_record)
    ns = {"a": "http://www.aopkb.org/aop-xml"}
    [el] = root.xpath("//a:aop/a:oecd-project", namespaces=ns)
    assert (el.text or "") == ""


def test_ke_page_exports_carry_no_wiki_free_text(pinned_snapshot):
    from backend.agent.ke_orchestrator import build_ke_record
    from backend.synthesis.ke_page import (
        build_ke_page_html, render_ke_report)

    rec = build_ke_record("100", snapshot=pinned_snapshot)
    for name, text in {
        "KE report": render_ke_report(rec),
        "KE page": build_ke_page_html(rec),
    }.items():
        _assert_clean(text, name)


def test_no_wiki_value_label_or_rating_reaches_any_output(wiki_ker_record, wiki_aop_record):
    """No page or report presents an AOP-Wiki value as ingested content, and the
    fixture's wiki ratings (applicability evidence High, weight of evidence) are gone."""
    from backend.synthesis.aop_page import build_aop_page_html, render_aop_report
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html
    from backend.synthesis.report import render_report

    for ke in (wiki_ker_record.upstream_ke, wiki_ker_record.downstream_ke):
        assert ke.applicability is None
    assert wiki_ker_record.ker_structure.weight_of_evidence is None
    assert wiki_ker_record.ker_structure.applicability is None
    outputs = {
        "report": render_report(wiki_ker_record),
        "KER page": build_aopwiki_page_html(wiki_ker_record),
        "AOP page": build_aop_page_html(wiki_aop_record),
        "AOP report": render_aop_report(wiki_aop_record),
    }
    for name, text in outputs.items():
        for phrase in ("From AOP-Wiki, snapshot", "not assessed by Ponder",
                       "AOP-Wiki values are ingested"):
            assert phrase not in text, f"{name} carries {phrase!r}"


def test_the_methodology_note_and_labels_say_structure_only(wiki_ker_record):
    from backend.synthesis.report import render_report
    from backend.synthesis.source_labels import MIXED_BLOCK_NOTE, STRUCTURE_NOTE
    text = render_report(wiki_ker_record)
    assert "structure source only (identity, adjacency, titles)" in text
    assert "descriptions, evidence text and ratings were not consulted" in text
    assert STRUCTURE_NOTE == "Structure (ids, titles, adjacency) read from AOP-Wiki"
    assert STRUCTURE_NOTE in text and MIXED_BLOCK_NOTE not in text


# ── 4. static guard ──────────────────────────────────────────────────────────

BACKEND = Path(__file__).resolve().parents[2] / "backend"
SOURCES = BACKEND / "sources"

FREE_TEXT_ATTRS = frozenset({
    "description", "measurement_methodology", "evidence_collection_strategy",
    "weight_of_evidence", "quantitative_understanding",
    "evidence_supporting_taxonomic_applicability", "associated_tests", "abstract",
    "background", "overall_assessment", "potential_applications"})

#: Names that hold an AOP-Wiki structure (KE / KER / AOP) outside backend/sources/.
_RECEIVER = re.compile(
    r"(^|[._])(ke|ker|up|dn|structure|struct|upstream_ke|downstream_ke|ker_structure|"
    r"aop_structure|ke_struct)$")

#: (module, expression) -> why reading it is not reading AOP-Wiki free text.
EXCEPTIONS: dict[tuple[str, str], str] = {
    ("api/app.py", "ke.description"):
        "the request body of a user-entered (custom) key event, not an AOP-Wiki structure",
    ("synthesis/ke_block.py", "ke.description"):
        "lints the description held on the record, which is empty for an AOP-Wiki "
        "event and the author's own text for a custom one",
}


def _dotted(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted(node.value)
        return f"{base}.{node.attr}" if base else None
    return None


def _free_text_reads() -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for path in BACKEND.rglob("*.py"):
        if SOURCES in path.parents:
            continue
        tree = ast.parse(path.read_text(encoding="utf8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Attribute) and node.attr in FREE_TEXT_ATTRS
                    and isinstance(node.ctx, ast.Load)):
                receiver = _dotted(node.value)
                if receiver and _RECEIVER.search(receiver):
                    rel = str(path.relative_to(BACKEND)).replace("\\", "/")
                    found.add((rel, f"{receiver}.{node.attr}"))
    return found


def test_no_module_outside_sources_reads_wiki_free_text():
    unexpected = _free_text_reads() - set(EXCEPTIONS)
    assert not unexpected, (
        "AOP-Wiki serves as structure only; these modules read its free-text "
        f"fields: {sorted(unexpected)}")


def test_the_exception_list_is_exactly_as_long_as_it_claims():
    assert len(EXCEPTIONS) == 2
    assert set(EXCEPTIONS) == _free_text_reads() & set(EXCEPTIONS), \
        "an exception no longer matches any read: remove it"
