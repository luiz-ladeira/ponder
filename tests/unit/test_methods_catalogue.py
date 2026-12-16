"""
NM-11 to NM-14: the methods catalogue.

Owner decision OD-12 answered B ruled federation out, so Ponder holds its own
catalogue. Four properties are asserted, one per task.

NO LIVE MODEL CALL IS POSSIBLE HERE: ``.env`` is masked to /dev/null, so there
is no provider key. Every test drives a stub model, and what runs is the
agent's own logic — prompt rendering, quote verification, provenance, reuse,
curation. What is NOT exercised is whether a real model produces usable JSON
for this prompt.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.catalogue import prompt as methods_prompt
from backend.catalogue.extractor import MethodsExtractor, persist
from backend.catalogue.method_ids import (
    allocate_method_id,
    format_method_id,
    parse_method_id,
)
from backend.catalogue.store import (
    MissingProvenance,
    SHARED_STATE,
    UncuratedShare,
    add_method,
    assert_shareable,
    curate,
    get_method,
    key_events_for_method,
    link_method_to_ke,
    methods_for_ke,
    reuse_census,
)
from backend.store.db import CausalityStore

PARAGRAPHS = {
    "p1": "Thyroperoxidase activity was measured by the guaiac assay in rat "
          "thyroid microsomes, with absorbance read at 470 nm.",
    "p2": "Serum T4 was quantified by radioimmunoassay in the same animals, and "
          "the fall in T4 tracked the loss of thyroperoxidase activity.",
    "p3": "Histological sections were scored blind by two readers.",
}

KEY_EVENTS = [
    {"id": "279", "title": "Thyroperoxidase, Inhibition"},
    {"id": "281", "title": "Thyroxine (T4) in serum, Decreased"},
]

GOOD_REPLY = json.dumps({"methods": [
    {"title": "Guaiac thyroperoxidase assay", "method_kind": "assay",
     "endpoint": "thyroperoxidase activity", "test_system": "rat thyroid microsomes",
     "description": "Absorbance-based measurement of thyroperoxidase activity.",
     "quote": "Thyroperoxidase activity was measured by the guaiac assay in rat "
              "thyroid microsomes",
     "paragraph_id": "p1",
     "key_events": [{"ke_id": "279", "relation": "measures",
                     "quote": "Thyroperoxidase activity was measured by the guaiac assay",
                     "paragraph_id": "p1"}]},
    {"title": "T4 radioimmunoassay", "method_kind": "assay",
     "endpoint": "serum thyroxine", "test_system": "rat serum",
     "description": "Radioimmunoassay for circulating T4.",
     "quote": "Serum T4 was quantified by radioimmunoassay in the same animals",
     "paragraph_id": "p2",
     "key_events": [{"ke_id": "281", "relation": "measures",
                     "quote": "Serum T4 was quantified by radioimmunoassay",
                     "paragraph_id": "p2"}]},
]})


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "catalogue.duckdb"))
    yield s
    s.close()


def _stub(reply: str):
    return lambda prompt: reply


# ── NM-11: a dedicated agent, its own prompt, provenance per row ──────────────

def test_the_prompt_is_its_own_and_forbids_rating():
    text = methods_prompt.render(key_events=KEY_EVENTS, paper_title="A paper",
                                 pmcid="PMC123")
    assert methods_prompt.PROMPT_ID == "methods_extract"
    assert "279: Thyroperoxidase, Inhibition" in text
    assert "VERBATIM" in text
    for forbidden in ("rate", "score", "rank", "validated"):
        assert forbidden in text.lower(), "the prompt names what it forbids"
    assert len(methods_prompt.prompt_sha256(text)) == 64


def test_extraction_carries_provenance_on_every_row(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub-model-1")
    result = agent.extract(paragraphs=PARAGRAPHS, key_events=KEY_EVENTS,
                           pmcid="PMC123", jats_sha256="deadbeef" * 8,
                           run_id="run-1")
    assert len(result.methods) == 2
    for row in result.methods:
        assert row["quote"] and row["paragraph_id"]
        assert row["source_pmcid"] == "PMC123"
        assert row["jats_sha256"] == "deadbeef" * 8
        assert row["prompt_id"] == "methods_extract"
        assert len(row["prompt_sha256"]) == 64
        assert row["model"] == "stub-model-1"
        assert row["run_id"] == "run-1"


def test_a_method_whose_quote_is_not_in_the_paper_is_dropped(store):
    reply = json.dumps({"methods": [
        {"title": "Invented assay", "method_kind": "assay", "test_system": "rat",
         "quote": "A mass spectrometry panel was run on every sample",
         "paragraph_id": "p1", "key_events": []}]})
    result = MethodsExtractor(_stub(reply)).extract(
        paragraphs=PARAGRAPHS, key_events=KEY_EVENTS, pmcid="PMC123")
    assert result.methods == []
    assert result.dropped_quote_not_found == 1


def test_a_method_with_no_quote_is_dropped_before_verification(store):
    reply = json.dumps({"methods": [
        {"title": "Unsourced assay", "method_kind": "assay", "quote": "",
         "paragraph_id": "", "key_events": []}]})
    result = MethodsExtractor(_stub(reply)).extract(
        paragraphs=PARAGRAPHS, key_events=KEY_EVENTS)
    assert result.methods == []
    assert result.dropped_no_quote == 1


def test_an_unparseable_reply_is_recorded_not_raised(store):
    result = MethodsExtractor(_stub("I could not find any methods.")).extract(
        paragraphs=PARAGRAPHS, key_events=KEY_EVENTS)
    assert result.methods == []
    assert result.parse_error.startswith("JSONDecodeError")


def test_the_store_refuses_a_row_without_provenance(store):
    with pytest.raises(MissingProvenance, match="paragraph_id"):
        add_method(store.conn, {"title": "No span", "quote": "", "paragraph_id": ""})
    with pytest.raises(MissingProvenance, match="source_pmcid"):
        add_method(store.conn, {"title": "No paper", "quote": "something",
                                "paragraph_id": "p1"})


# ── NM-12: reuse recorded, never copied ───────────────────────────────────────

def test_a_method_measuring_two_key_events_is_one_row_and_two_links(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub")
    persist(store.conn, agent.extract(paragraphs=PARAGRAPHS,
                                      key_events=KEY_EVENTS, pmcid="PMC123"))
    method = methods_for_ke(store.conn, "279")[0]
    link_method_to_ke(store.conn, method["id"], "281", relation="reports",
                      quote="the fall in T4 tracked the loss of thyroperoxidase activity",
                      paragraph_id="p2")
    assert key_events_for_method(store.conn, method["id"]) == ["279", "281"]
    assert store.conn.execute(
        "SELECT COUNT(*) FROM catalogue_method WHERE id=?",
        [method["id"]]).fetchone()[0] == 1, "the method was copied, not linked"


def test_a_second_paper_reuses_a_method_rather_than_copying_it(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub")
    persist(store.conn, agent.extract(paragraphs=PARAGRAPHS,
                                      key_events=KEY_EVENTS, pmcid="PMC123"))
    before = reuse_census(store.conn)
    # The same two methods, read out of a second paper.
    second = persist(store.conn, agent.extract(
        paragraphs=PARAGRAPHS, key_events=KEY_EVENTS, pmcid="PMC999"))
    after = reuse_census(store.conn)
    assert after["methods"] == before["methods"], "a reused method was copied"
    assert all(row["reused"] for row in second)


def test_a_correction_to_a_reused_method_reaches_every_key_event(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub")
    persist(store.conn, agent.extract(paragraphs=PARAGRAPHS,
                                      key_events=KEY_EVENTS, pmcid="PMC123"))
    method = methods_for_ke(store.conn, "279")[0]
    link_method_to_ke(store.conn, method["id"], "281")
    store.conn.execute("UPDATE catalogue_method SET endpoint=? WHERE id=?",
                       ["thyroperoxidase activity, corrected", method["id"]])
    for ke in ("279", "281"):
        assert methods_for_ke(store.conn, ke)[0]["endpoint"] == (
            "thyroperoxidase activity, corrected")


# ── NM-13: a Ponder identifier minted by the bank allocator ───────────────────

def test_every_method_row_carries_an_allocated_public_id(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub")
    persist(store.conn, agent.extract(paragraphs=PARAGRAPHS,
                                      key_events=KEY_EVENTS, pmcid="PMC123"))
    ids = sorted(r[0] for r in store.conn.execute(
        "SELECT public_id FROM catalogue_method").fetchall())
    assert ids == ["PMA00001", "PMA00002"]
    assert parse_method_id("PMA00001") == {
        "public_id": "PMA00001", "kind": "assay", "sequence": 1}


def test_identifiers_are_allocated_per_kind_and_never_reissued(store):
    assert allocate_method_id(store.conn, "assay") == "PMA00001"
    assert allocate_method_id(store.conn, "imaging") == "PMI00001"
    assert allocate_method_id(store.conn, "assay") == "PMA00002"
    assert allocate_method_id(store.conn, "something else") == "PMO00001"
    assert format_method_id("sequencing", 7) == "PMS00007"


def test_a_method_code_is_never_shaped_like_a_source_number():
    for n in (1, 42, 99999):
        for kind in ("assay", "imaging", "sequencing", "other"):
            code = format_method_id(kind, n)
            assert not code.isdigit()
            assert parse_method_id(code) is not None


def test_the_allocator_is_the_banks_own_table(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")  # single-file layout: one allocator table
    store = CausalityStore(str(tmp_path / "single.duckdb"))
    allocate_method_id(store.conn, "assay")
    prefixes = {r[0] for r in store.conn.execute(
        "SELECT prefix FROM statement_id_seq").fetchall()}
    store.close()
    assert "PMA" in prefixes, "NF-12 contract C2: one allocator table, keyed by prefix"


# ── NM-14: a human curation step before a row is shared ───────────────────────

def test_a_row_enters_as_draft_and_cannot_be_shared(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub")
    persist(store.conn, agent.extract(paragraphs=PARAGRAPHS,
                                      key_events=KEY_EVENTS, pmcid="PMC123"))
    method = methods_for_ke(store.conn, "279")[0]
    assert method["share_state"] == "draft"
    with pytest.raises(UncuratedShare, match="draft"):
        assert_shareable(store.conn, method["id"])


def test_an_approved_row_names_the_curator_and_the_moment(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub")
    persist(store.conn, agent.extract(paragraphs=PARAGRAPHS,
                                      key_events=KEY_EVENTS, pmcid="PMC123"))
    method = methods_for_ke(store.conn, "279")[0]
    curated = curate(store.conn, method["id"], decision="approved",
                     curator_id="user-7", note="checked against the paper")
    assert curated["share_state"] == SHARED_STATE
    assert curated["curated_by"] == "user-7"
    assert curated["curated_at"]
    assert curated["curation_note"] == "checked against the paper"
    assert assert_shareable(store.conn, method["id"])["public_id"] == "PMA00001"


def test_a_rejected_row_is_still_not_shareable(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub")
    persist(store.conn, agent.extract(paragraphs=PARAGRAPHS,
                                      key_events=KEY_EVENTS, pmcid="PMC123"))
    method = methods_for_ke(store.conn, "279")[0]
    curate(store.conn, method["id"], decision="rejected", curator_id="user-7")
    with pytest.raises(UncuratedShare, match="rejected"):
        assert_shareable(store.conn, method["id"])


def test_an_unattributed_decision_is_refused(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub")
    persist(store.conn, agent.extract(paragraphs=PARAGRAPHS,
                                      key_events=KEY_EVENTS, pmcid="PMC123"))
    method = methods_for_ke(store.conn, "279")[0]
    with pytest.raises(ValueError, match="name the curator"):
        curate(store.conn, method["id"], decision="approved", curator_id="")
    with pytest.raises(ValueError, match="approved.*rejected"):
        curate(store.conn, method["id"], decision="maybe", curator_id="user-7")


def test_shared_only_listing_shows_approved_rows_alone(store):
    agent = MethodsExtractor(_stub(GOOD_REPLY), model_name="stub")
    persist(store.conn, agent.extract(paragraphs=PARAGRAPHS,
                                      key_events=KEY_EVENTS, pmcid="PMC123"))
    assert methods_for_ke(store.conn, "279", shared_only=True) == []
    method = methods_for_ke(store.conn, "279")[0]
    curate(store.conn, method["id"], decision="approved", curator_id="user-7")
    assert len(methods_for_ke(store.conn, "279", shared_only=True)) == 1


def test_migrations_10_and_11_are_recorded(store):
    taken = {r[0] for r in store.conn.execute(
        "SELECT version FROM schema_meta").fetchall()}
    assert {7, 8, 9, 10, 11} <= taken
    # The owner resolved the double claim on 6: the entities layer (NA-05)
    # keeps it and NRL-03's reservation moved to 27. Both halves are
    # asserted, so a later lane cannot quietly take either.
    assert 6 in taken, "migration 6 belongs to backend.store.entities_db (NA-05)"
    assert 27 not in taken, "migration 27 is reserved for NRL-03 (D-10)"
