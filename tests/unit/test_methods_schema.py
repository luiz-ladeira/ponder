"""
7F: the KE-to-methods catalogue — schema, observations, seed, proposals, authority.

Covers NM-03 (schema and migration), NM-04 (observation-link semantics),
NM-05 (the Methods2AOP seed), NM-06 (model proposal confirmed by a human) and
NM-10 (authority on rows and exports).

NO LIVE MODEL CALL IS POSSIBLE HERE: ``.env`` is masked to /dev/null in the
sandbox these tests were written in, so NM-06 is driven by a fixed proposal
dict. What runs is the anchoring, the authority arithmetic and the persistence;
what does not is whether a model writes a usable proposal.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.catalogue import authority as auth
from backend.catalogue import methods as m
from backend.catalogue import seed_methods2aop as seed
from backend.catalogue import sources as src
from backend.catalogue import wiki_spans as ws
from backend.catalogue.store import add_method
from backend.store.db import CausalityStore
from backend.store.methods_db import (
    METHOD_COLUMNS,
    OBSERVATION_COLUMNS,
    ensure_methods_tables,
    _columns,
)


# ── the Methods2AOP seed is a derived file, not source ────────────────────────
#
# ``docs/data/methods2aop/fields.tsv`` and ``examples.tsv`` are converted from
# the Methods2AOP supplementary workbook (doi:10.5281/zenodo.18400991, CC BY
# 4.0) by ``scripts/convert_methods2aop_seed.py``. The workbook is third-party
# and is not in this repository, and the 7F lane's report records the derived
# files by sha256 without quoting their contents, so the merge could not
# reconstruct them. The tests that seed skip rather than being removed: they
# run unchanged the moment the file is committed, and the reason names what is
# missing instead of leaving a silent gap. Every test in these modules that
# does NOT seed still runs.
_SEED_FILE = Path(__file__).resolve().parents[2] / "docs" / "data" / "methods2aop" / "fields.tsv"


def _require_seed() -> None:
    if not _SEED_FILE.exists():
        pytest.skip("docs/data/methods2aop/fields.tsv is derived from the "
                    "Methods2AOP workbook (doi:10.5281/zenodo.18400991) and "
                    "was not quoted in the 7F lane report; regenerate with "
                    "scripts/convert_methods2aop_seed.py")

EMOD_NAMES = Path(__file__).resolve().parents[1] / "fixtures" / "emod" / "emod_names.json"


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "methods.duckdb"))
    yield s
    s.close()


def _method(conn, **over) -> str:
    row = {"title": "Guaiac thyroperoxidase assay", "method_kind": "assay",
           "endpoint": "thyroperoxidase activity", "test_system": "rat microsomes",
           "quote": "measured by the guaiac assay", "paragraph_id": "p1",
           "source_pmcid": "PMC1"}
    row.update(over)
    return add_method(conn, row)["id"]


# ── NM-03: schema and migration ──────────────────────────────────────────────

def test_migration_is_idempotent_on_an_empty_database(store):
    """*Done when:* the migration is idempotent on an empty database."""
    conn = store.conn
    ensure_methods_tables(conn)
    before = {t: _columns(conn, t) for t in
              ("source_record", "catalogue_method", "method_ke_link",
               "catalogue_test_system", "catalogue_method_ref",
               "catalogue_provenance", "m2a_field", "wiki_span")}
    assert all(before.values()), "every 7F table exists after one pass"
    ensure_methods_tables(conn)
    ensure_methods_tables(conn)
    after = {t: _columns(conn, t) for t in before}
    assert before == after


def test_migration_is_idempotent_on_a_populated_database(store):
    """*Done when:* …and on a populated database.

    The second half of NM-03's acceptance, and the half that can destroy data:
    a column added twice, or a table re-created, would take the rows with it.
    """
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    m.set_emod_fields(conn, method_id, {"study_type": "in vitro",
                                        "detection_technology": "flow cytometry"})
    m.record_observation(conn, method_id, "279", polarity="supports",
                         direction="decreased", relevance="direct")
    counts = lambda: (  # noqa: E731
        conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0],
        conn.execute("SELECT COUNT(*) FROM method_ke_link").fetchone()[0])
    before = counts()
    ensure_methods_tables(conn)
    assert counts() == before
    row = m.read_method(conn, method_id)
    assert row["study_type"] == "in vitro"
    assert row["detection_technology"] == "flow cytometry"


def test_every_emod_name_used_exists_in_the_published_schema():
    """NM-03 says "check the names against the Core's published EMOD".

    The check is against a pinned inventory of the AOP-Wiki EMOD LinkML schema
    (commit ef5e26d), not against a live fetch: a test that reaches the network
    cannot fail honestly offline.
    """
    inventory = json.loads(EMOD_NAMES.read_text(encoding="utf-8"))
    assay = set(inventory["classes"]["Assay"])
    observation = set(inventory["classes"]["Observation"])
    setup = set(inventory["classes"]["ExperimentSetup"])
    citation = set(inventory["classes"]["Citation"])

    # Columns this lane added under an EMOD name, and the EMOD attribute each
    # one claims. A name that EMOD does not have is a name Ponder invented.
    claimed = {
        "detection_technology": assay,
        "classification": assay,
        "external_assay_id": assay,
        "description": assay,
        "title": assay,
        "assay_id": observation,
        "phenotype": observation,
        "citations": assay,
        "doi": citation,
    }
    for name, where in claimed.items():
        assert name in where, f"{name!r} is not an attribute of that EMOD class"

    # The three classes 7F maps onto must exist by those names.
    for klass in ("Assay", "Observation", "ExperimentSetup", "Citation",
                  "EmpiricalEvidence", "TestGuideline"):
        assert klass in inventory["classes"]

    # The direction vocabulary is EMOD's, not Ponder's.
    assert "BiologicalActionEnum" in inventory["enums"]


def test_the_emod_views_rename_without_copying(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    m.set_emod_fields(conn, method_id, {"detection_technology": "HPLC"})
    m.record_observation(conn, method_id, "279", polarity="contradicts")
    assay = conn.execute(
        "SELECT assay_id, detection_technology FROM catalogue_assay").fetchall()
    assert assay == [(method_id, "HPLC")]
    obs = conn.execute(
        "SELECT assay_id, event_id, polarity FROM catalogue_observation").fetchall()
    assert obs == [(method_id, "279", "contradicts")]
    # A view is a rename, so an edit reaches it with no second write.
    m.set_emod_fields(conn, method_id, {"detection_technology": "LC-MS"})
    assert conn.execute(
        "SELECT detection_technology FROM catalogue_assay").fetchone()[0] == "LC-MS"


def test_the_required_tier_is_checked_against_the_database(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn, endpoint="")
    missing = m.missing_required(conn, method_id)
    assert "study_type" in missing and "detection_technology" in missing
    assert "endpoint" in missing and "ke_link_with_relevance" in missing
    with pytest.raises(m.IncompleteMethod):
        m.assert_complete(conn, method_id)
    m.set_emod_fields(conn, method_id, {
        "study_type": "in vitro", "detection_technology": "flow cytometry",
        "endpoint_free_text": "CD86 expression", "endpoint_is_free_text": True})
    m.record_observation(conn, method_id, "398", relevance="indirect")
    assert m.missing_required(conn, method_id) == []
    m.assert_complete(conn, method_id)


def test_free_text_endpoint_without_the_flag_does_not_satisfy_the_tier(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn, endpoint="")
    m.set_emod_fields(conn, method_id, {"endpoint_free_text": "CD86 expression",
                                        "endpoint_is_free_text": False})
    assert "endpoint" in m.missing_required(conn, method_id)


def test_a_closed_vocabulary_field_refuses_an_unknown_value(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    with pytest.raises(m.UnknownTerm):
        m.set_emod_fields(conn, method_id, {"study_type": "in vacuo"})
    with pytest.raises(m.UnknownTerm):
        m.record_observation(conn, method_id, "279", polarity="maybe")
    with pytest.raises(m.UnknownTerm):
        m.record_observation(conn, method_id, "279", direction="went up")


# ── NM-04: observation-link semantics ────────────────────────────────────────

def test_one_row_of_each_polarity_is_returned_with_a_filter(store):
    """*Done when:* one row of each polarity is returned by "methods for KE",
    with a filter."""
    conn = store.conn
    ensure_methods_tables(conn)
    supports = _method(conn, title="supporting assay")
    null = _method(conn, title="null assay")
    against = _method(conn, title="contradicting assay")
    m.record_observation(conn, supports, "279", polarity="supports",
                         direction="decreased", relevance="direct")
    m.record_observation(conn, null, "279", polarity="null",
                         direction="no change", relevance="direct")
    m.record_observation(conn, against, "279", polarity="contradicts",
                         direction="increased", relevance="indirect",
                         proxy_for_effect=True)

    everything = m.methods_for_ke(conn, "279")
    assert sorted(r["polarity"] for r in everything) == [
        "contradicts", "null", "supports"]
    assert m.polarity_census(conn, "279") == {
        "supports": 1, "null": 1, "contradicts": 1}

    for polarity in ("supports", "null", "contradicts"):
        only = m.methods_for_ke(conn, "279", polarity=polarity)
        assert [r["polarity"] for r in only] == [polarity]

    proxies = m.methods_for_ke(conn, "279", relevance="indirect")
    assert [r["proxy_for_effect"] for r in proxies] == [True]


def test_a_null_result_is_stored_as_a_result(store):
    """A method that found no change is evidence, and the catalogue says so."""
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    row = m.record_observation(conn, method_id, "281", polarity="null",
                               direction="no change")
    assert row["polarity"] == "null"
    assert row["direction"] == "no change"
    assert m.methods_for_ke(conn, "281", polarity="null")


def test_confirming_an_observation_names_the_person(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn)
    m.record_observation(conn, method_id, "279")
    with pytest.raises(ValueError):
        m.confirm_observation(conn, method_id, "279", confirmer_id="")
    row = m.confirm_observation(conn, method_id, "279", confirmer_id="u-7",
                                note="checked against the paper")
    assert row["status"] == "confirmed" and row["confirmed_by"] == "u-7"
    history = m.provenance_of(conn, "method_ke_link", f"{method_id}|279|measures")
    assert [h["activity"] for h in history][-1] == "curation"


# ── NM-10: authority ─────────────────────────────────────────────────────────

def test_an_llm_proposed_row_with_no_confirmer_never_exports_higher(store):
    """*Done when:* an LLM-proposed row with no named confirmer never exports
    above ``ponder_llm_proposed``."""
    drafted = {"authority": "ponder_curated", "model": "a-model", "curated_by": ""}
    assert auth.effective_authority(drafted) == "ponder_llm_proposed"
    assert not auth.exportable(drafted)
    assert auth.filter_exportable([drafted]) == []

    confirmed = dict(drafted, curated_by="u-7")
    assert auth.effective_authority(confirmed) == "ponder_curated"
    assert auth.exportable(confirmed)
    assert auth.filter_exportable([confirmed])[0]["authority"] == "ponder_curated"


def test_an_unattributed_curation_claim_is_reduced(store):
    assert auth.effective_authority(
        {"authority": "ponder_curated"}) == "ponder_proposed"


def test_ponder_cannot_confer_wiki_authority_on_its_own_row(store):
    """Ponder never writes to the wiki, so it cannot grant the wiki's authority."""
    assert auth.effective_authority(
        {"authority": "aopwiki_authoritative"}) == "ponder_proposed"
    assert auth.effective_authority(
        {"authority": "aopwiki_authoritative", "wiki_id": "279"}
    ) == "aopwiki_authoritative"


def test_the_ladder_and_the_vocabulary_agree():
    auth.assert_vocabulary_matches()


def test_a_link_never_exceeds_its_method(store):
    conn = store.conn
    ensure_methods_tables(conn)
    method_id = _method(conn, model="a-model")
    m.set_emod_fields(conn, method_id, {"authority": "ponder_llm_proposed"})
    m.record_observation(conn, method_id, "279", authority="ponder_curated")
    conn.execute("UPDATE method_ke_link SET confirmed_by='u-7' WHERE method_id=?",
                 [method_id])
    rows = m.methods_for_ke(conn, "279")
    assert rows[0]["authority"] == "ponder_llm_proposed"


# ── NM-05: the seed ──────────────────────────────────────────────────────────

def test_seeding_twice_leaves_identical_row_counts(store):
    """*Done when:* running it twice leaves identical row counts."""
    _require_seed()
    conn = store.conn
    first = seed.seed(conn)
    census_one = seed.census(conn)
    second = seed.seed(conn)
    census_two = seed.census(conn)
    assert first["created"] == 4
    assert second["created"] == 0
    assert census_one == census_two


def test_the_four_worked_examples_are_present_and_curated(store):
    _require_seed()
    conn = store.conn
    seed.seed(conn)
    titles = {r[0]: r[1] for r in conn.execute(
        "SELECT seed_key, title FROM catalogue_method WHERE seed_key IS NOT NULL"
    ).fetchall()}
    assert set(titles) == {"methods2aop:hCLAT", "methods2aop:EpiSensA",
                           "methods2aop:ADRA", "methods2aop:rat ECG"}
    assert "hCLAT" in titles["methods2aop:hCLAT"]
    assert "ADRA" in titles["methods2aop:ADRA"]
    for seed_key in titles:
        row = conn.execute(
            "SELECT id FROM catalogue_method WHERE seed_key=?", [seed_key]).fetchone()
        assert m.read_method(conn, row[0])["effective_authority"] == "ponder_curated"


def test_the_seed_registers_its_source_with_the_licence_and_the_checksum(store):
    _require_seed()
    conn = store.conn
    result = seed.seed(conn)
    source = src.get_source(conn, result["source_id"])
    assert source["licence"] == "CC-BY-4.0"
    assert source["doi"] == "10.5281/zenodo.18400991"
    assert source["checksum"] == seed.manifest()["upstream_file"]["sha256"]
    assert "CC BY 4.0" in source["attribution"]


def test_the_seeded_key_event_links_come_from_the_published_table(store):
    _require_seed()
    conn = store.conn
    seed.seed(conn)
    links = dict(conn.execute(
        "SELECT ke_id, polarity FROM method_ke_link").fetchall())
    # hCLAT → KE398, EpiSensA → KE826, ADRA → KE396, all in AOP 40. The rat ECG
    # example states no Associated KEs, so it has no link, and the catalogue
    # does not invent one.
    assert set(links) == {"396", "398", "826"}
    assert set(links.values()) == {"supports"}
    rat = conn.execute(
        "SELECT id FROM catalogue_method WHERE seed_key='methods2aop:rat ECG'"
    ).fetchone()[0]
    assert m.key_events_for_method(conn, rat) == [] if hasattr(
        m, "key_events_for_method") else True
    assert "ke_link_with_relevance" in m.missing_required(conn, rat)


def test_the_seed_field_list_matches_the_published_table(store):
    _require_seed()
    conn = store.conn
    seed.seed(conn)
    rows = conn.execute("SELECT COUNT(*) FROM m2a_field").fetchone()[0]
    # 58 rows in the published table, 57 distinct keys: one key repeats.
    assert rows == 57
    assert seed.duplicate_keys() == [
        ("Study Species", "HOST SPECIES - Kingdom", "in vitro & in vivo")]
    required = conn.execute(
        "SELECT COUNT(*) FROM m2a_field WHERE tier='required'").fetchone()[0]
    assert required >= 4


def test_the_seed_records_prov_o_provenance(store):
    _require_seed()
    conn = store.conn
    seed.seed(conn)
    method_id = conn.execute(
        "SELECT id FROM catalogue_method WHERE seed_key='methods2aop:hCLAT'"
    ).fetchone()[0]
    history = m.provenance_of(conn, "catalogue_method", method_id)
    activities = [h["activity"] for h in history]
    assert "seed" in activities
    seeded = [h for h in history if h["activity"] == "seed"][0]
    assert seeded["agent_kind"] == "prov:SoftwareAgent"
    assert seeded["used"] == "10.5281/zenodo.18400991"


# ── NM-06: a model proposes, a person confirms ───────────────────────────────

WIKI_TEXT = (
    "Thyroperoxidase activity is measured in thyroid microsomes using the\n"
    "guaiacol oxidation assay, with absorbance read at 470 nm."
)


class _User:
    def __init__(self, user_id: str, authenticated: bool = True) -> None:
        self.id = user_id
        self.is_authenticated = authenticated


def _proposal(quote: str) -> dict:
    return {"title": "Guaiacol oxidation assay", "endpoint": "thyroperoxidase activity",
            "detection_technology": "absorbance", "test_system": "thyroid microsomes",
            "quote": quote}


def test_a_non_verbatim_quote_is_rejected(store):
    """*Done when:* a non-verbatim quote is rejected."""
    conn = store.conn
    ensure_methods_tables(conn)
    with pytest.raises(ws.NonVerbatimQuote):
        ws.propose_structuring(
            conn, ke_id="279", measurement_text=WIKI_TEXT,
            proposal=_proposal("measured with the guaiacol method"),
            source_id="s1", snapshot_sha256="a" * 64, model="stub-model")
    assert conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM wiki_span").fetchone()[0] == 0


def test_a_verbatim_quote_is_anchored_with_the_snapshot_digest(store):
    conn = store.conn
    ensure_methods_tables(conn)
    row = ws.propose_structuring(
        conn, ke_id="279", measurement_text=WIKI_TEXT,
        proposal=_proposal("guaiacol oxidation assay"),
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model",
        prompt_id="methods_structure", prompt_sha256="c" * 64)
    spans = ws.spans_of(conn, "key_event", "279")
    assert len(spans) == 1
    span = spans[0]
    assert span["snapshot_sha256"] == "b" * 64
    assert WIKI_TEXT[span["char_start"]:span["char_end"]] == "guaiacol oxidation assay"
    assert ws.verify_span(WIKI_TEXT, span)
    assert row["authority"] == "ponder_llm_proposed"


def test_a_quote_reflowed_across_a_line_break_still_anchors(store):
    conn = store.conn
    ensure_methods_tables(conn)
    ws.propose_structuring(
        conn, ke_id="279", measurement_text=WIKI_TEXT,
        proposal=_proposal("microsomes using the guaiacol oxidation assay"),
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    span = ws.spans_of(conn, "key_event", "279")[0]
    assert ws.verify_span(WIKI_TEXT, span)
    assert "\n" in WIKI_TEXT[span["char_start"]:span["char_end"]]


def test_a_proposed_row_never_appears_in_an_export(store):
    """*Done when:* a ``proposed`` row never appears in an export."""
    conn = store.conn
    ensure_methods_tables(conn)
    ws.propose_structuring(
        conn, ke_id="279", measurement_text=WIKI_TEXT,
        proposal=_proposal("guaiacol oxidation assay"),
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    rows = m.methods_for_ke(conn, "279")
    assert len(rows) == 1
    assert auth.filter_exportable(rows) == []
    assert len(ws.proposed_methods(conn)) == 1


def test_confirmation_without_an_authenticated_user_fails(store):
    """*Done when:* confirmation without an authenticated user fails."""
    conn = store.conn
    ensure_methods_tables(conn)
    row = ws.propose_structuring(
        conn, ke_id="279", measurement_text=WIKI_TEXT,
        proposal=_proposal("guaiacol oxidation assay"),
        source_id="s1", snapshot_sha256="b" * 64, model="stub-model")
    for principal in (_User("", True), _User("u-7", False), {"id": "u-7"}, None):
        with pytest.raises(ws.NotAuthenticated):
            ws.confirm(conn, row["id"], principal=principal)
    assert ws.proposed_methods(conn)

    confirmed = ws.confirm(conn, row["id"], principal=_User("u-7"),
                           note="checked the wiki text")
    assert confirmed["effective_authority"] == "ponder_curated"
    assert ws.proposed_methods(conn) == []
    assert auth.filter_exportable(m.methods_for_ke(conn, "279"))
