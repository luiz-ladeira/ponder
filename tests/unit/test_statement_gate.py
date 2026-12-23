"""P5: short claims and quotes. The deterministic gate, key_text, entailment, the
retry, the renderer window, the length report and the two P4 leftovers.

No real model calls: the client is a stub that answers by the kind of prompt.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from backend.assessment import entailment_check, prompts
from backend.assessment import statement_gate as gate
from backend.assessment.assessor import KERAssessor
from backend.assessment.prompt_registry import prompt_text
from backend.retrieval.jats import Paragraph
from backend.retrieval.passage_store import PassageStore
from tests.unit.test_full_paper_extraction import _para, _record

S0 = "Rats given the compound showed a 45% increase in hepatocyte apoptosis at 10 mg/kg."
S1 = "The effect was reversed by an antioxidant."
S2 = "Serum ALT rose later."
TEXT = f"{S0} {S1} {S2}"


# ── the gate ─────────────────────────────────────────────────────────────────

GOOD_CLAIM = "The compound increased hepatocyte apoptosis by 45% in rats at 10 mg/kg."


def test_a_clean_statement_passes_every_check():
    assert gate.check_statement(GOOD_CLAIM, S0, key_text="45% increase") == []


@pytest.mark.parametrize("claim,expected", [
    (" ".join(["word"] * 26), "claim_too_long"),
    ("x" * 201, "claim_too_long"),
    ("This increased apoptosis in rats by 45%.", "claim_pronoun_start"),
    ("It increased apoptosis in rats by 45%.", "claim_pronoun_start"),
    ("These rats showed 45% more apoptosis.", "claim_pronoun_start"),
    ("The compound increased apoptosis by 60% in rats.", "claim_number_not_in_quote"),
    ("The compound raised apoptosis [in 12 week old male Wistar rats under anaesthesia] by 45%.",
     "claim_bracket_too_long"),
])
def test_claim_checks(claim, expected):
    assert expected in gate.check_statement(claim, S0)


def test_a_number_in_the_claim_may_differ_in_case_spacing_and_dash_only():
    quote = "Levels fell by −3.5 fold (p < 0.05) in the 10 mg/kg group."
    assert gate.check_statement("Levels fell by -3.5 fold at 10 mg/kg.", quote) == []


def test_quote_sentence_and_length_caps():
    three = f"{S0} {S1} {S2}"
    assert "quote_too_many_sentences" in gate.check_statement(GOOD_CLAIM, three)
    assert "quote_too_many_sentences" not in gate.check_statement(GOOD_CLAIM, f"{S0} {S1}")
    long_quote = "Apoptosis rose 45% " + "and " * 120 + "so on."
    assert "quote_too_long" in gate.check_statement(GOOD_CLAIM, long_quote)


def test_key_text_must_be_a_short_substring_of_the_quote():
    assert "key_text_not_in_quote" in gate.check_statement(GOOD_CLAIM, S0, key_text="a 90% rise")
    assert "key_text_too_long" in gate.check_statement(GOOD_CLAIM, "x" * 300, key_text="x" * 250)
    assert gate.locate_key(S0, "45% INCREASE") == (S0.lower().find("45% increase"),
                                                   S0.lower().find("45% increase") + 12)
    assert gate.locate_key(S0, "nothing like it") is None


TABLE_ROW = "Liver ALT (U/L) | 41 | 96 | 150"
TABLE_HEAD = "Analyte | Control | Low dose | High dose"


def test_table_evidence_is_one_cell_checked_against_the_indexed_table():
    ref = {"row_label": "Liver ALT (U/L)", "column_header": "High dose", "cell_value": "150"}
    ok = gate.check_statement("Liver ALT was 150 U/L at the high dose.", TABLE_ROW,
                              table_ref=ref, is_table=True, row_text=TABLE_ROW,
                              table_texts=[TABLE_HEAD, TABLE_ROW])
    assert ok == []
    bad = gate.check_statement(
        "Liver ALT was 150 U/L at the high dose.", TABLE_ROW,
        table_ref={"row_label": "Kidney ALT", "column_header": "Mid dose", "cell_value": "999"},
        is_table=True, row_text=TABLE_ROW, table_texts=[TABLE_HEAD, TABLE_ROW])
    assert bad == ["table_row_label_not_found", "table_column_header_not_found",
                   "table_cell_value_not_found"]
    assert gate.check_statement("Liver ALT was 150.", TABLE_ROW, is_table=True,
                                row_text=TABLE_ROW) == ["table_cell_missing"]


def test_caps_are_log_only_by_default_and_one_switch_enforces_them(monkeypatch):
    assert gate.ENFORCE_STATEMENT_CAPS is False
    assert gate.blocks(["claim_too_long"]) is False
    monkeypatch.setattr(gate, "ENFORCE_STATEMENT_CAPS", True)
    assert gate.blocks(["claim_too_long"]) is True
    assert gate.blocks([]) is False


# ── prompt contract ──────────────────────────────────────────────────────────

def test_every_extraction_prompt_carries_the_claim_rules():
    for needle in ("at most 25 words and 200 characters", "never \"this\", \"it\" or \"these\"",
                   "[square brackets]", "at most 8 words", "two statements that point",
                   "never more than 400", "key_text", "240", "row_label, column_header"):
        assert needle in prompts.CLAIM_RULES, needle
    dossier = prompts.build_paper_dossier_prompt("A", "B", "1", "PMC1", "body")
    assert prompts.CLAIM_RULES in dossier
    assert '"key_text"' in dossier and '"table_cell"' in dossier
    assert "one sentence in your own words" not in dossier
    missed = prompts.build_missed_pass_prompt(
        up="A", dn="B", ker_id="1", pmcid="PMC1", paper_body="body", truncated=False,
        citation=None)
    assert prompts.CLAIM_RULES in missed and '"key_text"' in missed


def test_the_gather_agent_is_told_the_same_rules():
    a = KERAssessor(api_key="k", passage_store=PassageStore([]), client=object())
    declared = a._build_tools()[0].function_declarations[1]
    props = declared.parameters.properties
    assert "key_text" in props and "table_cell" in props
    assert "25 words" in props["claim"].description
    assert "400 characters" in props["verbatim_quote"].description


def test_the_new_prompts_are_registered_and_render():
    for pid in ("entailment_check", "statement_retry"):
        text, _ = prompt_text(pid)
        assert text, pid
    assert "entails" in prompt_text("entailment_check")[0]


# ── the assessor path: key_text, gate record, entailment, retry ──────────────

class _Resp:
    def __init__(self, text): self.text = text


class _Models:
    """Answers by the kind of prompt; records every prompt it saw."""

    def __init__(self, dossier, retry=None, entail=None):
        self.dossier, self.retry, self.entail = dossier, retry, entail
        self.prompts: list[str] = []

    def generate_content(self, **kw):
        prompt = kw.get("contents", "")
        self.prompts.append(prompt)
        if "FAILED STATEMENTS" in prompt:
            return _Resp(json.dumps({"statements": self.retry or []}))
        if "PAIRS" in prompt:
            return _Resp(json.dumps({"entailment": self.entail or []}))
        if "FULL TEXT" in prompt:
            return _Resp(json.dumps({"statements": self.dossier}))
        return _Resp(json.dumps({}))


class _Client:
    def __init__(self, **kw): self.models = _Models(**kw)


def _item(claim=GOOD_CLAIM, key="45% increase", s0=0, s1=0, **extra):
    base = {"claim": claim, "topic_tags": ["empirical_support"], "ke_end": "link",
            "paragraph_index": 0, "section_xpath": "body/sec[1]/p[1]",
            "sentence_start": s0, "sentence_end": s1, "key_text": key,
            "stance": "supports"}
    base.update(extra)
    return base


def _run(items, **client_kw):
    paras = [Paragraph(pmcid="PMC1", section_xpath="body/sec[1]/p[1]", section_title="Results",
                       paragraph_index=0, text=TEXT, unit_kind="paragraph")]
    client = _Client(dossier=items, **client_kw)
    assessor = KERAssessor(api_key="k", passage_store=PassageStore(paras), client=client,
                           extraction_model="claude-haiku-5-5", verdict_model="claude-sonnet-5-5")
    statements: list = []
    assessor._full_paper_extraction(_record(["PMC1"]), statements, None, None, None)
    return statements, client, assessor


def test_key_text_is_located_server_side_as_offsets_into_the_stored_quote():
    stmts, _, _ = _run([_item()])
    s = stmts[0]
    q = s.span.verbatim_quote
    assert q == S0
    assert s.key_text == "45% increase"
    assert q[s.key_start:s.key_end] == "45% increase"
    assert s.gate == []


def test_key_text_is_not_part_of_span_identity():
    """Two readings of one sentence with different key phrases are one span."""
    stmts, _, assessor = _run([_item(key="45% increase"), _item(key="hepatocyte apoptosis")])
    assert len(stmts) == 1
    assert assessor._duplicate_skipped == 1


def test_a_failing_statement_is_admitted_with_its_failures_recorded_while_log_only():
    stmts, client, _ = _run([_item(claim="This raised apoptosis by 60%.", key="not there")])
    assert len(stmts) == 1
    assert stmts[0].gate == ["claim_pronoun_start", "claim_number_not_in_quote",
                             "key_text_not_in_quote"]
    assert stmts[0].key_start is None
    assert not any("FAILED STATEMENTS" in p for p in client.models.prompts)


def test_a_two_sentence_quote_is_kept_and_a_three_sentence_one_is_flagged():
    stmts, _, _ = _run([_item(s1=1), _item(claim=GOOD_CLAIM + " Extra.", s1=2, key=None)])
    by_len = {len(s.span.verbatim_quote): s for s in stmts}
    two, three = by_len[len(f"{S0} {S1}")], by_len[len(TEXT)]
    assert two.gate == []
    assert "quote_too_many_sentences" in three.gate


def test_entailment_is_one_batched_call_recorded_on_the_statement_and_blocks_nothing():
    items = [_item(), _item(claim="The compound reversed ALT in rats.", s0=1, s1=1, key=None)]
    entail = [{"ref": 0, "verdict": "entails"}, {"ref": 1, "verdict": "unrelated"}]
    stmts, client, _ = _run(items, entail=entail)
    assert [s.entailment for s in stmts] == ["entails", "unrelated"]
    assert len(stmts) == 2
    asked = [p for p in client.models.prompts if "PAIRS" in p]
    assert len(asked) == 1
    assert "FULL TEXT" not in asked[0]          # the claim and its quote only, never the paper


def test_entailment_apply_leaves_unanswered_and_unknown_verdicts_unchecked():
    class S:
        def __init__(self): self.entailment = None
    a, b, c = S(), S(), S()
    counts = entailment_check.apply_entailment(
        [a, b, c], {"entailment": [{"ref": 0, "verdict": "PARTIAL"},
                                   {"ref": 1, "verdict": "maybe"}]})
    assert (a.entailment, b.entailment, c.entailment) == ("partial", None, None)
    assert counts["partial"] == 1 and counts["unchecked"] == 2


def test_enforced_caps_send_a_failing_statement_back_once_then_admit_the_fix(monkeypatch):
    monkeypatch.setattr(gate, "ENFORCE_STATEMENT_CAPS", True)
    bad = _item(claim="This raised apoptosis by 60%.")
    fixed = {"ref": 0, "claim": GOOD_CLAIM, "paragraph_index": 0, "sentence_start": 0,
             "sentence_end": 0, "key_text": "45% increase"}
    stmts, client, _ = _run([bad], retry=[fixed])
    retries = [p for p in client.models.prompts if "FAILED STATEMENTS" in p]
    assert len(retries) == 1
    assert "claim_pronoun_start" in retries[0] and "(s0)" in retries[0]
    assert [s.claim for s in stmts] == [GOOD_CLAIM]
    assert stmts[0].gate == []


def test_enforced_caps_reject_after_the_one_retry_fails_too(monkeypatch):
    monkeypatch.setattr(gate, "ENFORCE_STATEMENT_CAPS", True)
    bad = _item(claim="This raised apoptosis by 60%.")
    again = {"ref": 0, "claim": "It raised apoptosis by 60%.", "paragraph_index": 0,
             "sentence_start": 0, "sentence_end": 0}
    stmts, client, assessor = _run([bad], retry=[again])
    assert stmts == []
    assert len(assessor._gate_rejected) == 1
    assert len([p for p in client.models.prompts if "FAILED STATEMENTS" in p]) == 1


def test_the_gather_tool_returns_the_failure_once_then_rejects(monkeypatch):
    monkeypatch.setattr(gate, "ENFORCE_STATEMENT_CAPS", True)
    paras = [Paragraph(pmcid="PMC1", section_xpath="body/sec[1]/p[1]", section_title="Results",
                       paragraph_index=0, text=TEXT, unit_kind="paragraph")]
    a = KERAssessor(api_key="k", passage_store=PassageStore(paras), client=object())
    rec, stmts = _record(["PMC1"]), []
    call = {"consideration_key": "empirical_support", "claim": "This raised apoptosis.",
            "pmcid": "PMC1", "section_xpath": "body/sec[1]/p[1]", "paragraph_index": 0,
            "verbatim_quote": S0, "stance": "supports"}
    first = a._tool_add_statement(dict(call), rec, stmts, None)
    assert "one retry" in first["error"] and not stmts
    second = a._tool_add_statement(dict(call), rec, stmts, None)
    assert second["error"].startswith("Statement rejected") and not stmts


def test_a_table_statement_records_its_cell_and_is_checked_against_the_table():
    head = Paragraph(pmcid="PMC1", section_xpath="body/table-wrap[1]", section_title="Table 1",
                     paragraph_index=0, text=TABLE_HEAD, unit_kind="table")
    row = Paragraph(pmcid="PMC1", section_xpath="body/table-wrap[1]", section_title="Table 1",
                    paragraph_index=1, text=TABLE_ROW, unit_kind="table")
    a = KERAssessor(api_key="k", passage_store=PassageStore([head, row]), client=object())

    def add(ref):
        rec, stmts = _record(["PMC1"]), []
        a._tool_add_statement(
            {"consideration_key": "empirical_support", "claim": "Liver ALT was 150 U/L at the high dose.",
             "pmcid": "PMC1", "section_xpath": "body/table-wrap[1]", "paragraph_index": 1,
             "verbatim_quote": TABLE_ROW, "stance": "supports", "table_cell": ref}, rec, stmts, None)
        return stmts[0]

    ok = add({"row_label": "Liver ALT (U/L)", "column_header": "High dose", "cell_value": "150"})
    assert ok.gate == [] and ok.table_ref["cell_value"] == "150"
    bad = add({"row_label": "Liver ALT (U/L)", "column_header": "Mid dose", "cell_value": "150"})
    assert bad.gate == ["table_column_header_not_found"]


# ── D9: the renderer shows the quote the reader sees ─────────────────────────

def test_the_prompt_renderer_no_longer_cuts_the_quote():
    from backend.assessment.statement_selection import render_statement_line
    quote = "q" * 390
    line = render_statement_line(cite="Doe 2020", pmcid="PMC1", claim="c", quote=quote)
    assert quote in line


def test_the_export_licence_cut_is_unchanged():
    from backend.export import source_licence
    import inspect
    assert "240" in inspect.getsource(source_licence)


# ── the length report ────────────────────────────────────────────────────────

def _payload(claim, quote, pmcid="PMC1", ev="e1", **extra):
    return {"claim": claim, "evaluation_id": ev,
            "span": {"pmcid": pmcid, "verbatim_quote": quote, "section_xpath": "body/sec[1]/p[1]"},
            **extra}


def test_report_measures_a_list_of_payloads():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import statement_length_report as rep
    long_quote = "Apoptosis rose " + "and " * 110 + "end."
    r = rep.measure([
        _payload(GOOD_CLAIM, S0),
        _payload("This raised apoptosis by 60%.", S0, pmcid="PMC2"),
        _payload(GOOD_CLAIM, long_quote, entailment="partial"),
    ])
    assert r["statements"] == 3 and r["papers"] == 2
    assert r["m1_share_above"][400] == pytest.approx(1 / 3)
    assert r["m1_share_above"][240] == pytest.approx(1 / 3)
    assert r["m2_claim_at_most_25_words"] == 1.0
    assert r["m4_pronoun_initial"] == pytest.approx(1 / 3)
    assert r["m3_numbers_in_claim"] == 5          # 45% and 10 twice, 60% once
    assert r["m3_numbers_found_in_quote"] == pytest.approx(2 / 5)
    assert r["m8_statements_per_paper_median"] == 1.5
    assert r["m8_gate_failure_share"] == pytest.approx(2 / 3)
    assert r["entailment"] == {"partial": 1}
    assert "M1 quote length" in rep.format_report(r)


def test_report_reads_a_temp_store_and_only_reads(tmp_path, capsys):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import statement_length_report as rep
    from backend.store.db import CausalityStore
    from tests.unit.test_statement_bank import _record as bank_record, _stmt
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        store.save_evaluation(bank_record("e1", "100", statements=[_stmt("e1", claim="Rats died.")]))
        before = store.conn.execute("SELECT COUNT(*) FROM statement_use").fetchone()[0]
        assert rep.main([], store=store) == 0
        out = capsys.readouterr().out
        assert "1 statement(s) from 1 paper(s)" in out and "M4 pronoun-initial" in out
        assert rep.main(["--evaluation-id", "nope"], store=store) == 2
        assert store.conn.execute("SELECT COUNT(*) FROM statement_use").fetchone()[0] == before
    finally:
        store.close()


# ── P4 leftovers ─────────────────────────────────────────────────────────────

def test_the_orchestrator_passes_the_paper_store_to_the_assessor():
    import inspect
    from backend.agent import orchestrator
    src = inspect.getsource(orchestrator.run_ker_assessment)
    assert "paper_store=store" in src


def test_the_bank_listing_shows_the_live_paper_design(tmp_path):
    from backend.store.db import CausalityStore
    from tests.unit.test_statement_bank import _record as bank_record, _stmt
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        store.save_evaluation(bank_record("e1", "100", statements=[_stmt("e1", pmcid="PMC1")]))
        assert store.list_bank_statements()[0]["study_type"] is None   # no design on record yet
        store.save_paper({"pmcid": "PMC1", "pmid": None, "doi": None, "record_type": "PRI",
                          "system": "ANI", "design": "EXA", "design_status": "unverified",
                          "design_by": None, "design_quote": None, "design_paragraph": None})
        listed = store.list_bank_statements()[0]
        assert listed["study_type"] != "Experimental \u2014 in vivo"
        assert listed["study_type"].startswith("Primary research, Animal in vivo")
    finally:
        store.close()


# ── #75: names with digits are not claim numbers ─────────────────────────────

@pytest.mark.parametrize("claim", [
    "IL-1β induced IRAK4 and TAK1 phosphorylation.",
    "CYP3A4 metabolised 1,4-Naphthoquinone.",
    "(IRAK4) and [TAK1] were activated.",
])
def test_identifiers_with_digits_are_not_claim_numbers(claim):
    assert gate.digit_tokens(claim) == []
    assert "claim_number_not_in_quote" not in gate.check_statement(claim, "Unrelated text.")


@pytest.mark.parametrize("claim,tokens", [
    ("IRAK4 rose 45% (p<0.05, n=12).", ["45%", "p<0.05", "n=12"]),
    ("TAK1 rose 3.5-fold at 10 mg/kg.", ["3.5-fold", "10"]),
])
def test_measured_values_next_to_names_are_still_checked(claim, tokens):
    assert gate.digit_tokens(claim) == tokens
    assert "claim_number_not_in_quote" in gate.check_statement(claim, "IRAK4 and TAK1 rose.")


@pytest.mark.parametrize("claim,quote,flagged", [
    ("Rose 5 fold.", "Levels reached 45 units.", True),
    ("Rose 5 fold.", "Levels reached 2.5 and 15 units.", True),
    ("Rose 5 fold.", "Levels reached 5 units.", False),
    ("Rose 45%.", "It rose by 45% overall.", False),
    ("Rose 3.5.", "It rose to 13.5 units.", True),
    ("Rose 3.5.", "It rose to 3.5 units.", False),
    ("Dosed 10.", "Dosed at 10 mg/kg.", False),
    ("Dosed 10.", "Dosed at 100 mg/kg.", True),
    ("Rose (p<0.05).", "The rise was significant (p<0.05).", False),
    ("Rose (p<0.05).", "The rise was significant (p<0.5).", True),
])
def test_claim_number_matches_whole_numbers_only(claim, quote, flagged):
    assert ("claim_number_not_in_quote" in gate.check_statement(claim, quote)) is flagged
