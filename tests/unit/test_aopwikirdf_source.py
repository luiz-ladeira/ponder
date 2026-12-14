"""
NR-01 and NR-05: the pinned AOPWikiRDF source, and the cross-references read
from it.

NO NETWORK IS USED HERE. The fixtures are shaped like the published VoID
descriptor and enrichment file; their values are invented, so a failure is a
defect in Ponder and not a change upstream. What the published files actually
say on 2026-12-11 is recorded in the module docstring and in this lane's
report, and was read once, by hand, to write them.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.catalogue import sources as src
from backend.ontology import stressors
from backend.sources import aopwikirdf as rdf
from backend.store.db import CausalityStore

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "aopwikirdf"


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "rdf.duckdb"))
    yield s
    s.close()


def _void(name: str = "void_fixture.ttl") -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_the_release_is_read_from_the_void_descriptor():
    facts = rdf.read_void(_void())
    assert facts["build_date"] == "2026-04-01"
    assert facts["version"] == "2026.04.01"
    assert facts["licence_stated"] == "CC-BY-SA-4.0"
    assert facts["declares_wiki_release"] is False


def test_a_dataset_whose_release_cannot_be_established_is_refused():
    """*Done when:* the loader refuses a dataset … whose release cannot be
    established."""
    with pytest.raises(rdf.ReleaseUnestablished):
        rdf.check_release(rdf.read_void(_void("void_no_release.ttl")),
                          snapshot_release="2026-04-01")


def test_a_dataset_that_does_not_match_the_snapshot_is_refused():
    """*Done when:* the loader refuses a dataset whose AOP-Wiki release does
    not match the active XML snapshot."""
    facts = rdf.read_void(_void())
    with pytest.raises(rdf.ReleaseMismatch):
        rdf.check_release(facts, snapshot_release="2026-01-01")
    accepted = rdf.check_release(facts, snapshot_release="2026-04-08")
    assert accepted["accepted"] and accepted["gap_days"] == 7


def test_the_match_is_recorded_as_a_proxy_not_as_a_declared_release():
    decision = rdf.check_release(rdf.read_void(_void()), snapshot_release="2026-04-01")
    assert decision["release_is_proxy"] is True, (
        "the published RDF names its own build date, not the AOP-Wiki dump it "
        "was built from; the match is a proxy and says so")


def test_an_override_is_allowed_and_is_recorded(store):
    decision = rdf.check_release(rdf.read_void(_void()), snapshot_release="2025-01-01",
                                 override_reason="operator pinned deliberately")
    assert decision["override_reason"] == "operator pinned deliberately"


def test_registering_a_release_records_the_checksum_and_the_licence(store):
    result = rdf.register(store.conn, version_doi="10.5281/zenodo.24734610",
                          void_text=_void(), sha256="d" * 64,
                          snapshot_release="2026-04-01", access_date="2026-12-11")
    source = src.get_source(store.conn, result["source"]["id"])
    assert source["checksum"] == "d" * 64
    assert source["licence"] == "CC-BY-SA-4.0"
    assert "CC-BY-4.0" in source["licence_source"], (
        "the Zenodo metadata and the VoID descriptor disagree; both are recorded")
    assert source["version"] == "AOPWikiRDF 2026.04.01"
    assert result["label"] == "AOPWikiRDF 2026.04.01"


def test_the_sparql_endpoint_is_behind_the_same_labels_and_is_unverified():
    assert rdf.SPARQL_ENDPOINT.startswith("https://")
    assert rdf.ENDPOINT_VERIFIED is False, (
        "the plan records the live endpoint as unverified; nothing here has "
        "verified it")


# ── NR-05 ────────────────────────────────────────────────────────────────────

def _xrefs() -> str:
    return (FIXTURES / "xrefs_fixture.ttl").read_text(encoding="utf-8")


def test_the_enrichment_file_parses_into_cross_references():
    parsed = rdf.parse_xrefs(_xrefs())
    assert parsed["cas:00-00-1"] == {
        "chebi": "CHEBI:25812", "pubchem_cid": "99901", "dtxsid": "DTXSID90000001"}
    assert "dtxsid" not in parsed["cas:00-00-2"]
    assert rdf.gene_xrefs(_xrefs()) == {
        "hgnc:00001": {"uniprot": "X00001", "ncbigene": "900001"}}


def test_a_fixture_stressor_resolves_with_the_release_as_its_source(store):
    """*Done when:* a fixture stressor resolves with ``source=AOPWikiRDF
    <version>``; an unresolved one stays unmapped."""
    conn = store.conn
    result = rdf.load_stressor_xrefs(
        conn, _xrefs(), label="AOPWikiRDF 2026.04.01",
        names_by_cas={"00-00-1": "fixture ozone", "00-00-3": "fixture unknown"})
    assert result["loaded"] == 2 and result["skipped_no_name"] == 1

    resolved = stressors.get_stressor(conn, "fixture ozone")
    assert resolved["mapped"] is True
    assert resolved["chebi_curie"] == "CHEBI:25812"
    assert resolved["cas"] == "00-00-1"
    assert resolved["dtxsid"] == "DTXSID90000001"
    assert resolved["source"] == "source=AOPWikiRDF 2026.04.01"

    unresolved = stressors.get_stressor(conn, "fixture unknown")
    assert unresolved["mapped"] is False
    assert unresolved["chebi_curie"] is None
    assert unresolved["pubchem_cid"] == "99903", (
        "what the pinned source does say is kept; what it does not say is not "
        "invented")


def test_a_cas_with_no_known_name_becomes_no_stressor_row(store):
    conn = store.conn
    rdf.load_stressor_xrefs(conn, _xrefs(), label="AOPWikiRDF 2026.04.01")
    assert conn.execute("SELECT COUNT(*) FROM stressor_xref").fetchone()[0] == 0


def test_nothing_in_this_path_comes_from_a_model(store):
    """NR-05's rule, as a structural check rather than a promise."""
    source = Path(rdf.__file__).read_text(encoding="utf-8")
    for forbidden in ("llm", "generate(", "anthropic", "prompt"):
        assert forbidden not in source.lower().replace("never from a model", ""), (
            f"{forbidden!r} appears in the enrichment loader")
