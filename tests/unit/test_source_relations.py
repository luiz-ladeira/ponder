"""P8: why papers behind one statement may not be independent.

Europe PMC is stubbed: the stub answers the two calls the reader makes (the core
record and the references) from a dict, and counts them. No network.
"""
from __future__ import annotations

import pytest

from backend.retrieval import relations as rel
from backend.store import catalogue_map as cmap
from backend.store import claim_links as cl
from backend.store import source_relations as sr
from backend.store.db import CausalityStore
from tests.unit.test_claim_match import (
    Judge, _match, _save, _two, stub_embed,  # noqa: F401
)
from tests.unit.test_evidence_bank_sharing import world  # noqa: E402,F401  (fixture)
from tests.unit.test_statement_bank import _stmt


def record(pmcid, *, pmid=None, doi=None, authors=(), source="MED", pub_types=(),
           corrections=(), datasets=()):
    """A Europe PMC core record. ``authors`` are (last name, initials, affiliation)."""
    return {
        "pmcid": pmcid, "pmid": pmid, "doi": doi, "source": source,
        "pubTypeList": {"pubType": list(pub_types)},
        "authorList": {"author": [
            {"lastName": n, "initials": i,
             "authorAffiliationDetailsList": {"authorAffiliation": [{"affiliation": a}]}}
            for n, i, a in authors]},
        "commentCorrectionList": {"commentCorrection": list(corrections)},
        "dbCrossReferenceList": {"dbCrossReference": [
            {"dbName": db, "dbCrossReferenceInfo": [{"info1": acc}]} for db, acc in datasets]},
    }


class Epmc:
    """Stub of ``get_json``: records by PMCID, references by PMCID, a call counter."""

    def __init__(self, records, references=None):
        self.records, self.references, self.calls = records, references or {}, []

    def __call__(self, path, params):
        self.calls.append(path)
        if path == "search":
            rec = self.records.get(params["query"].split(":")[1])
            return {"resultList": {"result": [rec] if rec else []}}
        pmcid = path.split("/")[1]
        return {"referenceList": {"reference": self.references.get(pmcid, [])}}


LAB = ("Smith", "J", "Institute of Toxicology, University of Utrecht, Utrecht, NL")
OTHER = ("Jones", "K", "Department of Biology, Somewhere College")


def edges(epmc, a="PMC1", b="PMC2"):
    return rel.make_fetcher(epmc)(a, b)


def kinds(found):
    return sorted(e["kind"] for e in found)


# ── each kind, from stubbed payloads ─────────────────────────────────────────

def test_a_reference_list_edge_goes_from_the_citing_to_the_cited_paper():
    epmc = Epmc({"PMC1": record("PMC1", pmid="11", authors=[OTHER]),
                 "PMC2": record("PMC2", pmid="22", authors=[LAB])},
                {"PMC2": [{"source": "MED", "id": "11"}]})
    (e,) = edges(epmc)
    assert (e["a"], e["b"], e["kind"]) == ("PMC2", "PMC1", "cites")


def test_a_reference_is_matched_by_pmcid_or_doi_too():
    epmc = Epmc({"PMC1": record("PMC1", doi="10.1/ABC"), "PMC2": record("PMC2")},
                {"PMC2": [{"doi": "10.1/abc"}], "PMC1": [{"source": "PMC", "id": "2"}]})
    assert [(e["a"], e["b"]) for e in edges(epmc)] == [("PMC1", "PMC2"), ("PMC2", "PMC1")]


def test_a_preprint_edge_points_from_the_preprint_to_the_published_paper():
    epmc = Epmc({
        "PMC1": record("PMC1", pmid="11", pub_types=["Preprint"], source="PPR",
                       corrections=[{"type": "Preprint of", "source": "MED", "id": "22"}]),
        "PMC2": record("PMC2", pmid="22")})
    (e,) = edges(epmc)
    assert (e["a"], e["b"], e["kind"]) == ("PMC1", "PMC2", "preprint_of")


def test_a_shared_accession_in_the_same_database_is_a_shared_dataset():
    epmc = Epmc({"PMC1": record("PMC1", datasets=[("GEO", "GSE1"), ("PDB", "1ABC")]),
                 "PMC2": record("PMC2", datasets=[("GEO", "GSE1")])})
    (e,) = edges(epmc)
    assert e["kind"] == "same_dataset" and "GSE1" in e["evidence"]


def test_the_same_accession_in_another_database_is_not_a_shared_dataset():
    epmc = Epmc({"PMC1": record("PMC1", datasets=[("GEO", "X1")]),
                 "PMC2": record("PMC2", datasets=[("PDB", "X1")])})
    assert edges(epmc) == []


def test_the_same_last_author_and_affiliation_make_a_same_lab_edge():
    epmc = Epmc({"PMC1": record("PMC1", authors=[OTHER, LAB]),
                 "PMC2": record("PMC2", authors=[("Lee", "A", "Elsewhere"), LAB])})
    (e,) = edges(epmc)
    assert e["kind"] == "same_group"


def test_a_name_alone_is_not_a_group_and_nor_is_the_first_author():
    same_name = ("Smith", "J", "Completely different company, Mars")
    epmc = Epmc({"PMC1": record("PMC1", authors=[LAB, OTHER]),
                 "PMC2": record("PMC2", authors=[LAB, same_name])})
    assert edges(epmc) == []                      # first author alone, last author differs
    epmc = Epmc({"PMC1": record("PMC1", authors=[OTHER, LAB]),
                 "PMC2": record("PMC2", authors=[OTHER, same_name])})
    assert edges(epmc) == []                      # last author's name matches, affiliation does not


def test_a_missing_or_odd_payload_finds_no_edge():
    assert edges(Epmc({})) == []
    assert rel.paper_facts("PMC1", lambda p, q: {})["refs"] == set()


# ── union-find ───────────────────────────────────────────────────────────────

def _edge(a, b, kind="cites"):
    return {"a": a, "b": b, "kind": kind}


def test_groups_join_papers_through_any_chain_of_edges():
    g = sr.groups(["A", "B", "C", "D"], [_edge("A", "B"), _edge("C", "B", "same_group")])
    assert sorted(map(sorted, g)) == [["A", "B", "C"], ["D"]]


def test_no_edges_means_every_paper_is_its_own_group():
    assert len(sr.groups(["A", "B", "C"], [])) == 3


def test_an_edge_to_a_paper_outside_the_statement_is_ignored():
    assert len(sr.groups(["A", "B"], [_edge("A", "Z")])) == 2


# ── the table, the cache and the summary ────────────────────────────────────

@pytest.fixture(params=["split", "single"])
def store(request, tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "1" if request.param == "split" else "0")
    s = CausalityStore(str(tmp_path / "causality.duckdb"))
    s.pid = s.create_project(name="P", owner_id=s.get_user_by_email("admin@ponder.test")["id"])["id"]
    yield s
    s.close()


def test_a_pair_is_fetched_once_and_kept(store):
    epmc = Epmc({"PMC1": record("PMC1", datasets=[("GEO", "G")]),
                 "PMC2": record("PMC2", datasets=[("GEO", "G")])})
    fetch = lambda a, b: rel.make_fetcher(epmc)(a, b)          # noqa: E731
    assert sr.ensure_pairs(store.conn, "PMC1", ["PMC2"], fetch=fetch) == 1
    n = len(epmc.calls)
    assert n == 4                                               # record and references, twice
    assert sr.ensure_pairs(store.conn, "PMC2", ["PMC1"], fetch=fetch) == 0   # either order
    assert len(epmc.calls) == n


def test_a_pair_without_a_relation_is_cached_too_and_is_no_edge(store):
    epmc = Epmc({"PMC1": record("PMC1"), "PMC2": record("PMC2")})
    fetch = lambda a, b: rel.make_fetcher(epmc)(a, b)          # noqa: E731
    sr.ensure_pairs(store.conn, "PMC1", ["PMC2"], fetch=fetch)
    sr.ensure_pairs(store.conn, "PMC1", ["PMC2"], fetch=fetch)
    assert len(epmc.calls) == 4
    s = sr.summary(store.conn, ["PMC1", "PMC2"])
    assert s["edges"] == [] and s["n_independent_groups"] == 2


def test_a_failed_fetch_stores_nothing_so_a_later_call_retries(store):
    def boom(a, b):
        raise RuntimeError("503")
    assert sr.ensure_pairs(store.conn, "PMC1", ["PMC2"], fetch=boom) == 0
    assert not sr.checked(store.conn, "PMC1", "PMC2")


def test_one_new_paper_is_read_once_for_several_others(store):
    epmc = Epmc({p: record(p) for p in ("PMC1", "PMC2", "PMC3")})
    fetch = rel.make_fetcher(epmc)
    sr.ensure_pairs(store.conn, "PMC1", ["PMC2", "PMC3"], fetch=fetch)
    assert epmc.calls.count("PMC/PMC1/references") == 1


def test_the_summary_counts_independent_groups_and_lists_the_edges(store):
    epmc = Epmc({"PMC1": record("PMC1", pmid="1"), "PMC2": record("PMC2", pmid="2"),
                 "PMC3": record("PMC3", pmid="3")}, {"PMC2": [{"source": "MED", "id": "1"}]})
    sr.ensure_pairs(store.conn, "PMC3", ["PMC1", "PMC2"], fetch=rel.make_fetcher(epmc))
    sr.ensure_pairs(store.conn, "PMC2", ["PMC1"], fetch=rel.make_fetcher(epmc))
    s = sr.summary(store.conn, ["PMC1", "PMC2", "PMC3"])
    assert (s["n_papers"], s["n_independent_groups"]) == (3, 2)
    assert [(e["a"], e["b"], e["kind"]) for e in s["edges"]] == [("PMC2", "PMC1", "cites")]
    assert sr.summary(store.conn, ["PMC1"]) is None


def test_migration_43_is_in_the_statements_file_in_both_layouts(store):
    from backend.store.db import _MIGRATIONS
    mig = next(m for m in _MIGRATIONS if m.version == 43)
    assert mig.dbs == (cmap.STATEMENTS,)
    assert cmap.TABLE_FILE["source_relations"] == cmap.STATEMENTS
    where = store.conn.execute(
        "SELECT database_name FROM duckdb_tables() WHERE table_name = 'source_relations'").fetchall()
    assert len(where) == 1
    if cmap.split_enabled():
        assert where[0][0] == cmap.ALIAS[cmap.STATEMENTS]
    cols = [r[1] for r in store.conn.execute("PRAGMA table_info('source_relations')").fetchall()]
    assert cols == ["pmcid_a", "pmcid_b", "kind", "evidence", "source", "fetched_at"]


def test_migration_43_re_applies_in_a_single_file(tmp_path, monkeypatch):
    import duckdb
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    path = str(tmp_path / "single.duckdb")
    CausalityStore(path).close()
    con = duckdb.connect(path)
    con.execute("DROP TABLE source_relations")
    con.execute("DELETE FROM schema_meta WHERE version=43")
    con.close()
    s = CausalityStore(path)
    assert s.conn.execute("SELECT count(*) FROM source_relations").fetchone()[0] == 0
    s.close()


def test_the_data_dictionary_describes_every_column(store):
    from backend.store import data_dictionary as dd
    assert [m for m in dd.missing_entries(store.conn) if m.startswith("source_relations")] == []


# ── the matching step and the card ───────────────────────────────────────────

def test_a_same_verdict_fetches_the_pair_and_the_card_reports_it(world, monkeypatch):
    from tests.unit.test_claim_match import _routes_setup
    epmc = Epmc({"PMC1": record("PMC1", pmid="1", authors=[OTHER, LAB]),
                 "PMC2": record("PMC2", pmid="2", authors=[OTHER, LAB])})
    monkeypatch.setattr(rel, "get_json", epmc)
    c, owner = world["c"], world["owner"]
    store, link = _routes_setup(world)
    assert sr.checked(store.conn, "PMC1", "PMC2")
    c.post(f"/claim-links/{link}/confirm", headers=owner)
    shown = c.get("/evaluation/r2/statements", headers=owner).json()[0]
    ind = shown["independence"]
    assert (ind["n_papers"], ind["n_independent_groups"]) == (2, 1)
    assert [e["kind"] for e in ind["edges"]] == ["same_group"]
    assert shown["n_papers"] == 2


def test_a_failing_europe_pmc_does_not_stop_matching(store):
    _two(store)                                    # the conftest stub raises on any call
    assert store.conn.execute("SELECT count(*) FROM claim_links").fetchone()[0] == 1
    assert store.conn.execute("SELECT count(*) FROM source_relations").fetchone()[0] == 0


def test_a_statement_with_one_paper_has_no_independence_summary(world):
    c, owner = world["c"], world["owner"]
    from tests.unit.test_claim_match import _routes_setup
    _routes_setup(world, judge_verdict="CONFLICT")
    assert c.get("/evaluation/r2/statements", headers=owner).json()[0]["independence"] is None
