"""P3: one stance per statement (supports | contradicts | context).

The two booleans the API and the exports carry are derived from it. These tests
make no model call: the second pass runs against a stub client.
"""

from __future__ import annotations

import json
import types as _t

import pytest
from lxml import etree

from backend.assessment import prompts, stance_check
from backend.assessment.statement_selection import (
    CONTEXT_CAP, select_for_rating,
)
from backend.assessment.verdict_engine import build_evidence_context
from backend.models import COUNTER_REASONS, GroundedStatement, PassageSpan, Stance


def _stmt(sid="s1", *, quote="The marker rose 3-fold.", key="empirical_support",
          pmcid="PMC1", para=0, **kw) -> GroundedStatement:
    return GroundedStatement(
        id=sid, evaluation_id="e1", consideration_key=key, claim=f"claim {sid}",
        span=PassageSpan(pmcid=pmcid, section_xpath="body/sec[1]/p[1]",
                         paragraph_index=para, char_start=0, char_end=len(quote),
                         verbatim_quote=quote),
        **kw)


# ── derivation ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("stance, supports, counter", [
    (Stance.SUPPORTS, True, False),
    (Stance.CONTRADICTS, False, True),
    (Stance.CONTEXT, False, False),
])
def test_the_booleans_are_derived_from_the_stance(stance, supports, counter):
    s = _stmt(stance=stance)
    assert (s.supports, s.counter) == (supports, counter)
    dumped = json.loads(s.model_dump_json())
    assert (dumped["supports"], dumped["counter"]) == (supports, counter)
    assert GroundedStatement.model_validate_json(s.model_dump_json()).stance is stance


def test_both_booleans_are_never_true_together():
    for stance in Stance:
        s = _stmt(stance=stance)
        assert not (s.supports and s.counter)


def test_a_contradiction_always_carries_one_of_the_six_reasons():
    assert len(COUNTER_REASONS) == 6 and COUNTER_REASONS[-1] == "other"
    assert _stmt(stance=Stance.CONTRADICTS).counter_reason == "other"
    s = _stmt(stance=Stance.CONTRADICTS, counter_reason="no_effect")
    assert s.counter_reason == "no_effect"
    with pytest.raises(ValueError):
        _stmt(stance=Stance.CONTRADICTS, counter_reason="nonsense")


def test_only_a_contradiction_keeps_a_reason():
    assert _stmt(stance=Stance.SUPPORTS, counter_reason="no_effect").counter_reason is None
    assert _stmt(stance=Stance.CONTEXT, counter_reason="no_effect").counter_reason is None


def test_the_constructor_shorthand_names_a_stance():
    assert _stmt(supports=True).stance is Stance.SUPPORTS
    assert _stmt(supports=False).stance is Stance.CONTRADICTS


def test_defaults_record_who_set_the_stance():
    s = _stmt(stance=Stance.SUPPORTS)
    assert (s.stance_by, s.stance_status, s.stance_basis) == ("llm", "auto", "")


# ── the tool input ───────────────────────────────────────────────────────────

def test_the_tool_input_needs_a_stance_and_a_reason_for_contradicting():
    from backend.assessment.assessor import _read_stance

    assert isinstance(_read_stance({}), str)
    assert isinstance(_read_stance({"stance": "supports?"}), str)
    assert isinstance(_read_stance({"stance": "contradicts"}), str)
    assert isinstance(_read_stance({"stance": "contradicts", "counter_reason": "x"}), str)
    ok = _read_stance({"stance": "Contradicts", "counter_reason": "no_effect",
                       "stance_basis": "both ends measured in one group no change"})
    assert ok["stance"] is Stance.CONTRADICTS and ok["counter_reason"] == "no_effect"
    assert _read_stance({"stance": "context"})["counter_reason"] is None


# ── the prompt contract ──────────────────────────────────────────────────────

def test_the_stance_block_states_the_rules():
    rules = prompts.STANCE_RULES
    assert "a change in the upstream" in rules and "causes the corresponding change" in rules
    assert "SUPPORTS the link" in rules and "rescue" in rules
    assert "context      neither supports nor conflicts" in rules
    assert "context      the default" not in rules
    assert "Never use context for an\n               observed result that went against the link" in rules
    assert "did not follow" in rules and "failure to replicate" in rules
    assert "never for\n               a limitation they list" in rules
    for reason in COUNTER_REASONS:
        assert reason in rules
    assert "stance_basis" in rules


def test_every_extraction_prompt_carries_the_one_block():
    from backend.assessment import assessor

    dossier = prompts.build_paper_dossier_prompt(
        up="U", dn="D", ker_id="1", pmcid="PMC1", paper_body="body",
        truncated=False, citation=None, budget_chars=1000)
    assert prompts.STANCE_RULES in dossier
    assert "COUNTER-EVIDENCE. Look for it on purpose" in dossier
    assert '"stance": "supports"|"contradicts"|"context"' in dossier
    assert "supports=false" not in dossier and '"supports": true|false' not in dossier
    assert prompts.STANCE_RULES in prompts.build_stance_recheck_prompt("U", "D", "[0] \"q\"")
    import inspect
    source = inspect.getsource(assessor)
    for forbidden in ("(supports=false)", "supports=true or false", "is NOT support",
                      "NOT support UNLESS"):
        assert forbidden not in source
    assert "PREVENTS the downstream" in source     # the rescue-experiment rule


def test_the_tool_schema_asks_for_a_stance_not_a_boolean():
    from backend.assessment.assessor import KERAssessor

    schema = KERAssessor._build_tools(types_self := _t.SimpleNamespace())[0] \
        .function_declarations[1].parameters
    assert "stance" in schema.properties and "supports" not in schema.properties
    assert schema.properties["stance"].enum == ["supports", "contradicts", "context"]
    assert schema.properties["counter_reason"].enum == list(COUNTER_REASONS)
    assert "stance" in schema.required and "supports" not in schema.required


# ── blind second pass ────────────────────────────────────────────────────────

def test_only_contradictions_and_null_results_are_rechecked():
    contra = _stmt("c", stance=Stance.CONTRADICTS, counter_reason="no_effect")
    null = _stmt("n", quote="Levels did not change after exposure.", stance=Stance.SUPPORTS)
    plain = _stmt("p", quote="Levels rose 3-fold after exposure.", stance=Stance.SUPPORTS)
    ctx = _stmt("x", stance=Stance.CONTEXT)
    assert stance_check.select_for_recheck([contra, null, plain, ctx]) == [contra, null]


def test_the_second_reader_never_sees_the_first_stance():
    s = _stmt("c", quote="No significant change in IL-6.", stance=Stance.CONTRADICTS,
              counter_reason="no_effect", stance_basis="first reader basis words")
    s.claim = "FIRST READER CLAIM"
    evidence = stance_check.render_evidence([s])
    prompt = prompts.build_stance_recheck_prompt("U", "D", evidence)
    assert "No significant change in IL-6." in prompt
    for leaked in ("FIRST READER CLAIM", "first reader basis words"):
        assert leaked not in prompt


def test_a_disagreement_sets_check_and_changes_nothing_else():
    a = _stmt("a", stance=Stance.CONTRADICTS, counter_reason="no_effect")
    b = _stmt("b", stance=Stance.CONTRADICTS, counter_reason="no_effect")
    c = _stmt("c", stance=Stance.CONTRADICTS, counter_reason="no_effect")
    marked = stance_check.apply_recheck([a, b, c], {"stances": [
        {"ref": 0, "stance": "contradicts"},
        {"ref": 1, "stance": "context"},
    ]})
    assert (a.stance_status, b.stance_status, c.stance_status) == ("auto", "check", "check")
    assert marked == 2
    assert b.stance is Stance.CONTRADICTS and b.counter_reason == "no_effect"


def test_a_person_confirmation_is_not_overridden():
    a = _stmt("a", stance=Stance.CONTRADICTS, stance_status="confirmed")
    stance_check.apply_recheck([a], {"stances": [{"ref": 0, "stance": "context"}]})
    assert a.stance_status == "confirmed"


def _stub_client(reply: dict):
    calls = []

    class _Models:
        def generate_content(self, **kwargs):
            calls.append(kwargs)
            return _t.SimpleNamespace(text=json.dumps(reply), candidates=[])
    return _t.SimpleNamespace(models=_Models()), calls


def test_the_recheck_is_one_batched_call_per_paper():
    import threading
    from backend.assessment.assessor import KERAssessor

    contra = _stmt("c", stance=Stance.CONTRADICTS, counter_reason="no_effect")
    other = _stmt("n", quote="Levels did not change.", stance=Stance.SUPPORTS)
    plain = _stmt("p", quote="Levels rose.", stance=Stance.SUPPORTS)
    client, calls = _stub_client({"stances": [
        {"ref": 0, "stance": "contradicts"}, {"ref": 1, "stance": "contradicts"}]})
    me = _t.SimpleNamespace(_client=client, _extraction_model="m")
    KERAssessor._recheck_stances(
        me, _t.SimpleNamespace(failures=[]), [contra, other, plain], ["c", "n", "p"],
        "U", "D", "PMC1", threading.Lock(), None)
    assert len(calls) == 1
    assert (contra.stance_status, other.stance_status, plain.stance_status) == (
        "auto", "check", "auto")


def test_no_call_when_nothing_needs_a_recheck():
    import threading
    from backend.assessment.assessor import KERAssessor

    plain = _stmt("p", quote="Levels rose.", stance=Stance.SUPPORTS)
    client, calls = _stub_client({})
    me = _t.SimpleNamespace(_client=client, _extraction_model="m")
    KERAssessor._recheck_stances(
        me, _t.SimpleNamespace(failures=[]), [plain], ["p"], "U", "D", "PMC1",
        threading.Lock(), None)
    assert calls == []


# ── selection and the rating inputs ──────────────────────────────────────────

class _Rec:
    def __init__(self, statements):
        self.statements = statements
        self.pmcids_retrieved = ["PMC1"]
        self.prisma_counts = {}


def test_selection_buckets_by_axis_and_stance_with_a_fixed_context_cap():
    stmts = (
        [_stmt(f"s{i}", para=i, stance=Stance.SUPPORTS) for i in range(4)]
        + [_stmt(f"c{i}", para=10 + i, stance=Stance.CONTRADICTS) for i in range(4)]
        + [_stmt(f"x{i}", para=20 + i, stance=Stance.CONTEXT) for i in range(CONTEXT_CAP + 3)]
    )
    report = select_for_rating(_Rec(stmts), cap=2)
    assert set(report["buckets"]) == {"empirical_support+", "empirical_support-",
                                      "empirical_support~"}
    assert report["buckets"]["empirical_support+"]["selected"] == 2
    assert report["buckets"]["empirical_support~"]["selected"] == CONTEXT_CAP
    assert report["buckets"]["empirical_support~"]["cut"] == 3


def test_context_never_enters_the_counts_or_the_sources():
    stmts = [
        _stmt("s", pmcid="PMC1", stance=Stance.SUPPORTS),
        _stmt("c", pmcid="PMC2", stance=Stance.CONTRADICTS, counter_reason="no_effect"),
        _stmt("x", pmcid="PMC3", stance=Stance.CONTEXT),
    ]
    from tests.unit.test_verdict_engine import _record
    ctx = build_evidence_context(_record(stmts))["considerations"]["empirical_support"]
    assert ctx["supporting_ids"] == ["s"] and ctx["counter_ids"] == ["c"]
    assert [x["id"] for x in ctx["context"]] == ["x"]
    assert ctx["n_sources"] == 1 and ctx["has_counter"] is True
    assert ctx["counter_by_reason"] == {"no_effect": 1}
    assert ctx["n_admitted_context"] == 1


def test_the_rating_prompt_shows_context_apart_from_the_evidence():
    from backend.assessment.verdict_engine import _format_evidence

    from tests.unit.test_verdict_engine import _record
    stmts = [_stmt("s", stance=Stance.SUPPORTS), _stmt("x", pmcid="PMC3", stance=Stance.CONTEXT)]
    ctx = build_evidence_context(_record(stmts))["considerations"]["empirical_support"]
    text, refs = _format_evidence(ctx)
    assert "Context (background" in text and len(refs) == 2
    assert text.index("Counter-evidence:") < text.index("Context (background")


# ── producers outside the model ──────────────────────────────────────────────

def test_a_structured_producer_writes_a_rule_stance():
    from backend.assessment.subject_extractor import SubjectExtractor

    para = _t.SimpleNamespace(
        pmcid="PMC1", paragraph_index=0, section_xpath="body/sec[1]/p[1]",
        text="Inhibition of the enzyme reduced androgen output in treated cells.")
    ex = SubjectExtractor(topic_key="description", query=lambda s: "", prompt=lambda s, p: "")
    quote = "Inhibition of the enzyme reduced androgen output"
    ok = ex.verify({"pmcid": "PMC1", "paragraph_index": 0, "verbatim_quote": quote,
                    "claim": "Inhibition lowers androgen output."}, [para], evaluation_id="e")
    bad = ex.verify({"pmcid": "PMC1", "paragraph_index": 0, "verbatim_quote": quote,
                     "claim": "Inhibition lowers androgen output.", "discordant": True},
                    [para], evaluation_id="e")
    assert (ok.stance, ok.stance_by) == (Stance.SUPPORTS, "rule")
    assert (bad.stance, bad.counter_reason, bad.stance_by) == (
        Stance.CONTRADICTS, "dose_or_incidence", "rule")
    assert bad.stance_basis


# ── ids ──────────────────────────────────────────────────────────────────────

def test_a_new_id_carries_no_topic_direction_or_paper_letters():
    from backend.sources.identifiers import EntityKind, parse_local_id
    from backend.store.statement_ids import STATEMENT_PREFIX, format_public_id

    pid = format_public_id(STATEMENT_PREFIX, 123)
    assert pid == "PS000123"
    assert pid[2:].isdigit()
    assert parse_local_id(pid)[0] is EntityKind.STATEMENT


def test_one_allocator_sequence_serves_every_statement(tmp_path, monkeypatch):
    from backend.store.db import CausalityStore as Store

    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    store = Store(str(tmp_path / "p.duckdb"))
    a = _stmt("a", key="empirical_support", stance=Stance.SUPPORTS)
    b = _stmt("b", key="biological_plausibility", stance=Stance.CONTRADICTS,
              study_type="Experimental \u2014 in vivo")
    store._ensure_public_id(a)
    store._ensure_public_id(b)
    assert (a.public_id, b.public_id) == ("PS000001", "PS000002")
    store._ensure_public_id(a)               # kept once given
    assert a.public_id == "PS000001"


# ── exports ──────────────────────────────────────────────────────────────────

def test_the_xml_export_emits_stance_reason_and_the_derived_booleans():
    from backend.synthesis.xml_builder import build_ker_xml
    from tests.unit.test_xml_builder import _make_minimal_record

    rec = _make_minimal_record()
    rec.statements = [
        _stmt("s", stance=Stance.SUPPORTS),
        _stmt("c", stance=Stance.CONTRADICTS, counter_reason="opposite_direction"),
        _stmt("x", stance=Stance.CONTEXT),
    ]
    xml = etree.tostring(build_ker_xml(rec), encoding="unicode")
    root = etree.fromstring(xml.encode())
    by_id = {e.get("id"): e for e in root.iter() if e.tag.endswith("statement")}
    assert (by_id["s"].get("stance"), by_id["s"].get("supports"), by_id["s"].get("counter")) \
        == ("supports", "true", "false")
    assert (by_id["c"].get("stance"), by_id["c"].get("reason"), by_id["c"].get("supports"),
            by_id["c"].get("counter")) == ("contradicts", "opposite_direction", "false", "true")
    assert (by_id["x"].get("supports"), by_id["x"].get("counter")) == ("false", "false")
    assert by_id["x"].get("consideration") == "empirical_support"      # kept


def test_the_evidence_card_carries_stance_and_derived_flags():
    from backend.assessment.evidence_anchors import evidence_cards
    from tests.unit.test_verdict_engine import _record

    s = _stmt("c", stance=Stance.CONTRADICTS, counter_reason="no_effect",
              stance_status="check")
    card = evidence_cards(_record([s]), [], extra_ids={"c"})["c"]
    assert (card["stance"], card["counter_reason"], card["stance_status"]) == (
        "contradicts", "no_effect", "check")
    assert (card["supports"], card["counter"]) == (False, True)


# ── the measurement helper ───────────────────────────────────────────────────

def _load_eval():
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / "scripts" / "stance_eval.py"
    spec = importlib.util.spec_from_file_location("stance_eval", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_kappa_and_contradicts_precision():
    ev = _load_eval()
    gold = ["supports", "supports", "contradicts", "context"]
    assert ev.cohen_kappa(gold, gold) == 1.0
    assert ev.cohen_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == 0.0
    assert ev.contradicts_precision(gold, ["supports", "contradicts", "contradicts", "context"]) == 0.5
    assert ev.contradicts_precision(gold, gold[:1] * 4) is None


def test_the_script_reports_from_a_labelled_tsv(tmp_path, capsys):
    ev = _load_eval()
    f = tmp_path / "l.tsv"
    f.write_text("statement\tquote\thypothesis\tgold\tpredicted\n"
                 "a\tq1\th\tsupports\tsupports\n"
                 "b\tq2\th\tcontradicts\tcontradicts\n"
                 "c\tq3\th\tcontext\tcontext\n", encoding="utf-8")
    assert ev.main([str(f)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["n"] == 3 and out["kappa"] == 1.0 and out["contradicts_precision"] == 1.0
    f.write_text("statement\tquote\thypothesis\tgold\nx\tq\th\tmaybe\n", encoding="utf-8")
    assert ev.main([str(f)]) == 2
