"""P4: study design of a paper, assigned once and shared by every project.

No real model calls: the design call is a stub. No data directory is touched.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from backend.assessment import paper_design as pd
from backend.assessment.assessor import KERAssessor
from backend.retrieval.jats import Paragraph
from backend.retrieval.passage_store import PassageStore
from backend.store import catalogue_map as cmap
from backend.store import paper_db
from backend.store.db import CausalityStore
from backend.vocab import notations, scheme
from tests.unit.test_full_paper_extraction import (  # noqa: F401
    QUOTE_A, _record, _stmt)

METHODS = "Male C57BL/6 mice were housed under standard conditions and dosed by gavage."
ABSTRACT = "We tested a compound in mice."


def _para(idx, text, *, section="Methods", abstract=False):
    return Paragraph(
        pmcid="PMC1", section_xpath=("front/article-meta/abstract" if abstract
                                      else f"body/sec[{idx}]/p[1]"),
        section_title=section, paragraph_index=idx, text=text, unit_kind="paragraph",
        section_type=section)


def _paras(extra=""):
    return [_para(0, ABSTRACT, section="Abstract", abstract=True),
            _para(1, METHODS + extra)]


def _answer(**kw):
    base = {"record_type": "PRI", "system": "ANI", "design": "EXA",
            "design_sentence": METHODS, "paragraph_index": 1}
    base.update(kw)
    return base


def _assign(answer, pub_types=("Journal Article",), paras=None, calls=None):
    def call(prompt):
        if calls is not None:
            calls.append(prompt)
        if isinstance(answer, Exception):
            raise answer
        return answer
    return pd.assign_design(pmcid="PMC1", pub_types=list(pub_types),
                            paragraphs=paras or _paras(), call_model=call)


# ── vocabulary ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("key, codes", [
    ("record_type", ["PRI", "SYS", "MAN", "NAR", "GDL", "OTH"]),
    ("paper_system", ["HUM", "ANI", "EXV", "VIT", "CHM", "SIL", "FLD", "UNC"]),
    ("paper_design", ["RCT", "NRT", "COH", "CCS", "XSE", "CAS", "EXA", "NA"]),
])
def test_the_three_vocabularies_are_closed_and_coded(key, codes):
    s = scheme(key)
    assert s.closed is True
    assert list(notations(key)) == codes
    assert all(c.label and c.definition for c in s.concepts)


def test_ex_vivo_is_the_one_new_system_term():
    assert "EXV" in notations("paper_system")
    assert {c.notation: c.label for c in scheme("paper_system").concepts}["EXV"] == "Ex vivo"


def test_the_old_open_study_type_scheme_is_gone():
    from backend.vocab.terms import SCHEMES
    assert "study_type" not in SCHEMES


def test_normalise_keeps_the_three_fields_consistent():
    assert pd.normalise({"record_type": "SYS", "system": "HUM", "design": "RCT"}) == {
        "record_type": "SYS", "system": None, "design": "NA"}
    assert pd.normalise({"record_type": "PRI", "system": "VIT", "design": "COH"}) == {
        "record_type": "PRI", "system": "VIT", "design": "NA"}
    assert pd.normalise({"record_type": "PRI", "system": "ANI"})["design"] == "EXA"
    assert pd.normalise({"record_type": "junk"})["record_type"] == "OTH"


# ── assignment, with a stubbed model ─────────────────────────────────────────

def test_metadata_and_model_agree_gives_auto_with_a_verified_quote():
    row = _assign(_answer(), pub_types=["Journal Article"])
    assert (row["record_type"], row["system"], row["design"]) == ("PRI", "ANI", "EXA")
    assert row["design_status"] == "auto"
    assert row["design_paragraph"] == 1
    assert row["design_quote"] == METHODS
    assert row["design_by"] is None


def test_a_specific_metadata_answer_with_agreeing_cues_skips_the_model():
    calls = []
    text = ("Participants were randomised with concealed allocation to the two arms.")
    paras = [_para(1, text)]
    row = _assign(RuntimeError("must not be called"), pub_types=["Randomized Controlled Trial"],
                  paras=paras, calls=calls)
    assert calls == []
    assert (row["record_type"], row["system"], row["design"]) == ("PRI", "HUM", "RCT")
    assert row["design_status"] == "auto"


def test_a_review_with_no_primary_data_cues_skips_the_model():
    calls = []
    row = _assign(RuntimeError("no"), pub_types=["Review"],
                  paras=[_para(1, "This review summarises the field.")], calls=calls)
    assert calls == []
    assert row["record_type"] == "NAR" and row["system"] is None and row["design"] == "NA"


def test_metadata_specific_but_cues_disagree_calls_the_model():
    calls = []
    # RCT metadata, but the text shows no randomisation: the model is asked.
    row = _assign(_answer(), pub_types=["Randomized Controlled Trial"], calls=calls)
    assert len(calls) == 1
    # model says primary animal work: record type agrees, system and design differ.
    assert row["design_status"] == "disputed"
    assert row["record_type"] == "PRI"


def test_metadata_specific_and_model_different_is_disputed_and_keeps_metadata_record_type():
    row = _assign(_answer(record_type="PRI"), pub_types=["Systematic Review"])
    assert row["design_status"] == "disputed"
    assert row["record_type"] == "SYS"          # record type comes from metadata
    assert row["system"] is None


def test_a_failing_quote_stores_unc_and_unverified():
    row = _assign(_answer(design_sentence="A sentence that the paper never contains."))
    assert row["design_status"] == "unverified"
    assert row["system"] == "UNC" and row["design"] == "NA"
    assert row["design_quote"] is None and row["design_paragraph"] is None


def _two_answers(first, second):
    prompts, answers = [], iter([first, second])

    def call(prompt):
        prompts.append(prompt)
        return next(answers)
    row = pd.assign_design(pmcid="PMC1", pub_types=["Journal Article"],
                           paragraphs=_paras(), call_model=call)
    return row, prompts


def test_an_unlocatable_sentence_is_retried_once_and_a_second_answer_can_pass():
    bad = _answer(design_sentence="A sentence that the paper never contains.")
    row, prompts = _two_answers(bad, _answer())
    assert len(prompts) == 2
    assert prompts[1].startswith(prompts[0]) and pd.RETRY_NOTE in prompts[1]
    assert pd.RETRY_NOTE not in prompts[0]
    assert row["design_status"] == "auto" and row["design_paragraph"] == 1


def test_two_unlocatable_sentences_store_unverified_after_one_retry():
    bad = _answer(design_sentence="A sentence that the paper never contains.")
    row, prompts = _two_answers(bad, bad)
    assert len(prompts) == 2
    assert row["design_status"] == "unverified" and row["design_quote"] is None


def test_a_located_sentence_is_not_retried():
    calls = []
    _assign(_answer(), calls=calls)
    assert len(calls) == 1


def test_a_failure_on_the_retry_still_propagates():
    bad = _answer(design_sentence="A sentence that the paper never contains.")
    answers = iter([bad])

    def call(prompt):
        try:
            return next(answers)
        except StopIteration:
            raise RuntimeError("provider down") from None
    with pytest.raises(RuntimeError):
        pd.assign_design(pmcid="PMC1", pub_types=["Journal Article"],
                         paragraphs=_paras(), call_model=call)


def test_the_model_choosing_unc_is_unverified():
    row = _assign(_answer(system="UNC", design="NA"))
    assert row["design_status"] == "unverified"
    assert row["system"] == "UNC"


def test_a_cue_that_contradicts_the_answer_makes_it_disputed():
    # The model says animal in vivo, quoting a real sentence, but no animal cue exists.
    text = "Samples were processed in a laboratory following the standard protocol."
    row = _assign(_answer(design_sentence=text), paras=[_para(1, text)])
    assert row["design_status"] == "disputed"


def test_a_model_failure_propagates_so_nothing_is_stored():
    with pytest.raises(RuntimeError):
        _assign(RuntimeError("provider down"))


def test_the_quote_check_is_a_substring_check_on_the_cached_text():
    paras = _paras()
    assert pd.locate_quote(METHODS, paras) == 1
    assert pd.locate_quote("  " + METHODS.replace(" ", "  ") + " ", paras) == 1  # whitespace only
    assert pd.locate_quote("mice were dosed by gavage and housed", paras) is None  # reordered
    assert pd.locate_quote("short", paras) is None


def test_the_design_prompt_reads_the_abstract_and_methods_only():
    paras = _paras() + [_para(2, "Results text that must stay out.", section="Results")]
    text = pd.design_text(paras)
    assert ABSTRACT in text and METHODS in text and "Results text" not in text
    assert text.index(ABSTRACT) < text.index(METHODS)


def test_the_response_schema_is_a_closed_enum_not_a_string():
    props = pd.RESPONSE_SCHEMA.properties
    assert props["record_type"].enum == list(notations("record_type"))
    assert props["system"].enum == list(notations("paper_system"))
    assert props["design"].enum == list(notations("paper_design"))


# ── the summary and the histogram ────────────────────────────────────────────

def _p(rec, system=None, design=None):
    return {"record_type": rec, "system": system, "design": design,
            "design_status": "auto"}


def test_the_summary_counts_designs_and_states_absences():
    papers = [_p("PRI", "VIT"), _p("PRI", "VIT"), _p("PRI", "ANI", "EXA"),
              _p("PRI", "HUM", "COH"), _p("NAR")]
    assert pd.summarise(papers) == (
        "4 papers: 2 in vitro, 1 controlled animal experiment, 1 human cohort; 1 review")
    out = pd.summarise([_p("PRI", "VIT"), _p("PRI", "VIT"), _p("SYS")])
    assert out == ("2 papers: 2 in vitro; 1 review; no human evidence; "
                   "no animal in vivo evidence")


def test_the_summary_makes_no_absence_claim_when_a_paper_has_no_record():
    out = pd.summarise([_p("PRI", "VIT"), None])
    assert "no human evidence" not in out and "1 without a design record" in out


def test_the_histogram_is_keyed_by_codes_and_counts_each_paper_once():
    papers = [_p("PRI", "VIT", "NA"), _p("PRI", "VIT", "NA"), _p("SYS", None, "NA")]
    assert pd.histogram(papers) == {"PRI/VIT/NA": 2, "SYS/-/NA": 1}


def test_the_card_text_is_the_chips_and_an_unverified_mark():
    row = _p("PRI", "ANI", "EXA")
    assert pd.display(row) == "Primary research, Animal in vivo, Controlled experiment"
    assert pd.display({**row, "design_status": "unverified"}).endswith("(unverified)")
    assert pd.display(None) == ""


def test_the_engine_counts_papers_by_design_code_not_statements():
    from backend.assessment.verdict_engine import _counts_block
    rec = _record(["PMC1"])
    from tests.unit.test_statement_bank import _stmt as bank_stmt
    a = bank_stmt("e", claim="a", pmcid="PMC1")
    b = bank_stmt("e", claim="b", pmcid="PMC1")
    for s in (a, b):
        s.consideration_key = "empirical_support"
        s.paper_design = _p("PRI", "ANI", "EXA")
    rec.statements = [a, b]
    text, counts = _counts_block("empirical_support", {}, rec, {"supporting": [a, b]})
    assert counts["source_designs"] == {"PRI/ANI/EXA": 1}
    assert "1 paper: 1 controlled animal experiment" in counts["design_summary"]
    assert "Source designs: 1 paper" in text


# ── the table, migration 39 and the split wiring ─────────────────────────────

def _row(pmcid="PMC9", **kw):
    row = {"pmcid": pmcid, "pmid": None, "doi": None, "record_type": "PRI",
           "system": "VIT", "design": "NA", "design_status": "auto", "design_by": None,
           "design_quote": None, "design_paragraph": None}
    row.update(kw)
    return row


@pytest.fixture()
def store(tmp_path):
    s = CausalityStore(str(tmp_path / "p4.duckdb"))
    yield s
    s.close()


def test_paper_is_placed_in_the_statements_file():
    assert cmap.TABLE_FILE["paper"] == cmap.STATEMENTS


def test_migration_39_creates_the_table_in_the_statements_file(store):
    from backend.store.db import _MIGRATIONS
    mig = next(m for m in _MIGRATIONS if m.version == 39)
    assert mig.dbs == (cmap.STATEMENTS,)
    where = store.conn.execute(
        "SELECT database_name FROM duckdb_tables() WHERE table_name = 'paper'").fetchall()
    assert len(where) == 1
    if cmap.split_enabled():
        assert where[0][0] == cmap.ALIAS[cmap.STATEMENTS]
    cols = [r[1] for r in store.conn.execute("PRAGMA table_info('paper')").fetchall()]
    assert cols == ["pmcid", "pmid", "doi", "record_type", "system", "design",
                    "design_status", "design_by", "design_quote", "design_paragraph",
                    "checked_at"]


def test_migration_39_is_a_single_file_migration_too(tmp_path, monkeypatch):
    import duckdb
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    path = str(tmp_path / "single.duckdb")
    s = CausalityStore(path)
    s.save_paper(_row())
    s.close()
    con = duckdb.connect(path)
    con.execute("DROP TABLE paper")
    con.execute("DELETE FROM schema_meta WHERE version=39")
    con.close()
    s = CausalityStore(path)
    assert s.get_paper("PMC9") is None and s.conn.execute(
        "SELECT count(*) FROM paper").fetchone()[0] == 0
    s.close()


def test_paper_has_a_data_dictionary_entry_for_every_column(store):
    from backend.store import data_dictionary as dd
    assert [m for m in dd.missing_entries(store.conn) if m.startswith("paper.")] == []


def test_design_by_is_checked_as_a_user_column_by_reconcile():
    from backend.store.reconcile import _USER_COLUMNS
    assert "design_by" in _USER_COLUMNS


def test_a_code_outside_the_vocabulary_is_refused(store):
    with pytest.raises(ValueError):
        store.save_paper(_row(system="XYZ"))
    with pytest.raises(ValueError):
        store.save_paper(_row(design_status="maybe"))


def test_save_and_read_a_paper_and_an_automatic_row_never_replaces_a_confirmed_one(store):
    store.save_paper(_row(design_status="unverified"))
    paper_db.confirm_paper(store.conn, "PMC9", "user-1")
    got = store.get_paper("PMC9")
    assert got["design_status"] == "confirmed" and got["design_by"] == "user-1"
    store.save_paper(_row(system="ANI", design_status="auto"))
    assert store.get_paper("PMC9")["system"] == "VIT"          # still the confirmed row


def test_confirm_can_correct_a_field_including_to_null(store):
    store.save_paper(_row(system="UNC", design_status="unverified"))
    paper_db.confirm_paper(store.conn, "PMC9", "u", system="HUM", design="COH",
                           change=frozenset({"system", "design"}))
    got = store.get_paper("PMC9")
    assert (got["system"], got["design"]) == ("HUM", "COH")
    with pytest.raises(ValueError):
        paper_db.confirm_paper(store.conn, "PMC9", "u", system="nope",
                               change=frozenset({"system"}))
    with pytest.raises(LookupError):
        paper_db.confirm_paper(store.conn, "PMC404", "u")


def test_the_review_list_holds_disputed_and_unverified_only(store):
    store.save_paper(_row("PMC1", design_status="auto"))
    store.save_paper(_row("PMC2", design_status="disputed"))
    store.save_paper(_row("PMC3", design_status="unverified"))
    store.save_paper(_row("PMC4", design_status="confirmed"))
    assert [r["pmcid"] for r in paper_db.list_for_review(store.conn)] == ["PMC2", "PMC3"]


def test_statements_are_shown_the_current_design_of_their_paper(store):
    from tests.unit.test_statement_bank import _stmt as bank_stmt
    st = bank_stmt("e1", claim="c", pmcid="PMC7")
    store.save_paper(_row("PMC7", system="ANI", design="EXA", design_status="unverified"))
    store._overlay_paper_design([st])
    assert st.study_type == ("Primary research, Animal in vivo, Controlled experiment "
                             "(unverified)")
    paper_db.confirm_paper(store.conn, "PMC7", "u1")     # a person confirms it later
    store._overlay_paper_design([st])
    assert st.paper_design["design_status"] == "confirmed"
    assert "(unverified)" not in st.study_type


# ── the assessor wires it in ─────────────────────────────────────────────────

class _Resp:
    def __init__(self, text):
        self.text = text


class _Models:
    def __init__(self, answer, statements):
        self.answer, self.statements = answer, statements
        self.design_calls = 0

    def generate_content(self, **kw):
        prompt = kw.get("contents", "")
        if "record_type (what the record is)" in prompt:
            self.design_calls += 1
            return _Resp(json.dumps(self.answer))
        return _Resp(json.dumps({"statements": self.statements}))


class _Client:
    def __init__(self, answer, statements):
        self.models = _Models(answer, statements)


def _assessor(store, client, paras):
    return KERAssessor(api_key="k", passage_store=PassageStore(paras), client=client,
                       extraction_model="claude-haiku-5-5",
                       verdict_model="claude-sonnet-5-5", paper_store=store)


def test_statements_carry_the_paper_record_and_the_design_is_assigned_once(store):
    para = Paragraph(pmcid="PMC1", section_xpath="body/sec[1]/p[1]", section_title="Methods",
                     paragraph_index=0, unit_kind="paragraph", section_type="Methods",
                     text=f"{METHODS} {QUOTE_A}.")
    stmts = [_stmt(0, QUOTE_A), _stmt(0, QUOTE_A, key="biological_plausibility")]
    answer = _answer(paragraph_index=0)
    client = _Client(answer, stmts)
    assessor = _assessor(store, client, [para])
    out: list = []
    assessor._full_paper_extraction(_record(["PMC1"]), out, None, None, None)
    assert len(out) == 2
    assert client.models.design_calls == 1
    for s in out:
        assert s.paper_design == {"record_type": "PRI", "system": "ANI",
                                  "design": "EXA", "design_status": "auto"}
        assert s.study_type == "Primary research, Animal in vivo, Controlled experiment"
    assert store.get_paper("PMC1")["design_quote"] == METHODS
    # A second assessment reads the stored record: no further design call.
    client2 = _Client(answer, stmts)
    assessor2 = _assessor(store, client2, [para])
    assessor2._full_paper_extraction(_record(["PMC1"]), [], None, None, None)
    assert client2.models.design_calls == 0


def test_a_failed_design_call_stores_nothing_and_statements_still_ground(store):
    para = Paragraph(pmcid="PMC1", section_xpath="body/sec[1]/p[1]", section_title="Results",
                     paragraph_index=0, unit_kind="paragraph", section_type="Results",
                     text=f"Results: {QUOTE_A}.")

    class _Broken(_Client):
        def __init__(self):
            super().__init__({}, [_stmt(0, QUOTE_A)])
            orig = self.models.generate_content

            def gen(**kw):
                if "record_type (what the record is)" in kw.get("contents", ""):
                    raise RuntimeError("down")
                return orig(**kw)
            self.models.generate_content = gen

    assessor = _assessor(store, _Broken(), [para])
    out: list = []
    assessor._full_paper_extraction(_record(["PMC1"]), out, None, None, None)
    assert len(out) == 1 and out[0].paper_design is None and out[0].study_type == ""
    assert store.get_paper("PMC1") is None


def test_a_system_override_needs_its_own_quoted_sentence_in_the_paper(store):
    cell = "HepG2 cells were exposed to the compound for 24 h in culture."
    para = Paragraph(pmcid="PMC1", section_xpath="body/sec[1]/p[1]", section_title="Methods",
                     paragraph_index=0, unit_kind="paragraph", section_type="Methods",
                     text=f"{METHODS} {cell} {QUOTE_A}.")
    good = {**_stmt(0, QUOTE_A), "system_override": "VIT", "system_override_quote": cell}
    bad = {**_stmt(0, QUOTE_A, key="biological_plausibility"),
           "system_override": "VIT", "system_override_quote": "A sentence that is not there at all."}
    client = _Client(_answer(paragraph_index=0), [good, bad])
    out: list = []
    _assessor(store, client, [para])._full_paper_extraction(
        _record(["PMC1"]), out, None, None, None)
    by_key = {s.consideration_key: s for s in out}
    assert by_key["empirical_support"].system_override == "VIT"
    assert by_key["empirical_support"].system_override_quote == cell
    assert by_key["biological_plausibility"].system_override is None


def test_the_extraction_prompts_no_longer_ask_for_a_study_type():
    from backend.assessment import prompts
    from backend.assessment.assessor import KERAssessor as A
    text = prompts.build_paper_dossier_prompt(
        up="a", dn="b", ker_id="1", pmcid="PMC1", paper_body="body")
    assert "study_type" not in text and "Experimental — in vivo" not in text
    tools = A(api_key="k", passage_store=PassageStore([]), client=object())._tools
    decl = next(d for t in tools for d in t.function_declarations
                if d.name == "add_grounded_statement")
    props = decl.parameters.properties
    assert "study_type" not in props and "system_override" in props


# ── the evaluation script ────────────────────────────────────────────────────

def test_the_eval_script_reports_agreement_and_kappa(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    try:
        import study_design_eval as ev
    finally:
        sys.path.pop(0)
    gold = tmp_path / "gold.tsv"
    got = tmp_path / "paper.tsv"
    gold.write_text("pmcid\trecord_type\tsystem\tdesign\n"
                    "PMC1\tPRI\tVIT\tNA\nPMC2\tPRI\tANI\tEXA\n"
                    "PMC3\tSYS\t\tNA\nPMC4\tPRI\tHUM\tCOH\n", encoding="utf-8")
    got.write_text("pmcid\trecord_type\tsystem\tdesign\textra\n"
                   "PMC1\tPRI\tVIT\tNA\tx\nPMC2\tPRI\tANI\tEXA\tx\n"
                   "PMC3\tSYS\t\tNA\tx\nPMC4\tPRI\tHUM\tCCS\tx\nPMC5\tOTH\t\tNA\tx\n",
                   encoding="utf-8")
    rep = ev.evaluate(ev.read_tsv(str(gold)), ev.read_tsv(str(got)))
    assert rep["compared"] == 4 and rep["missing_in_store"] == []
    assert rep["fields"]["record_type"]["agreement"] == 1.0
    assert rep["fields"]["design"]["agreement"] == 0.75
    k = rep["fields"]["design"]["kappa"]
    assert 0 < k < 1
    assert ev.cohen_kappa([("a", "a"), ("b", "b")]) == 1.0
    assert ev.cohen_kappa([("a", "b"), ("b", "a")]) == -1.0
    assert "agreement=" in ev.format_report(rep)


# ── the routes ───────────────────────────────────────────────────────────────

from tests.unit.test_evidence_bank_sharing import world  # noqa: E402,F401


def test_the_review_routes_are_admin_only_and_confirmation_is_audited(world):
    c, admin, owner = world["c"], world["admin"], world["owner"]
    store = world["app"]._store
    store.save_paper(_row("PMC10", system="UNC", design_status="unverified",
                          design_quote=None))
    store.save_paper(_row("PMC11", design_status="auto"))
    assert c.get("/admin/papers/review", headers=owner).status_code in (401, 403)
    r = c.get("/admin/papers/review", headers=admin)
    assert r.status_code == 200
    body = r.json()
    assert [p["pmcid"] for p in body["papers"]] == ["PMC10"]
    assert [o["code"] for o in body["options"]["system"]] == list(notations("paper_system"))
    bad = c.post("/admin/papers/PMC10/confirm", headers=admin, json={"system": "nope"})
    assert bad.status_code == 400
    assert c.post("/admin/papers/PMC404/confirm", headers=admin, json={}).status_code == 404
    assert c.post("/admin/papers/PMC10/confirm", headers=owner, json={}).status_code in (401, 403)
    ok = c.post("/admin/papers/PMC10/confirm", headers=admin,
                json={"system": "HUM", "design": "COH"})
    assert ok.status_code == 200, ok.text
    paper = ok.json()["paper"]
    assert paper["design_status"] == "confirmed" and paper["design_by"] == world["admin_id"]
    assert (paper["system"], paper["design"]) == ("HUM", "COH")
    assert c.get("/admin/papers/review", headers=admin).json()["papers"] == []
    audit = c.get("/admin/audit", headers=admin,
                  params={"subject_id": "PMC10"}).json()["entries"]
    assert audit and audit[0]["action"] == "paper.confirm"
