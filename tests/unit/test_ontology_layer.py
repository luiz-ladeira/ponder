"""
NM-02 and NO-03: pinned ontology subsets, and key-event components with IRIs.

Owner decision OD-09 is pinned local subsets with OLS as a lookup helper only.
Everything below is asserted against a file on disk and a recorded checksum,
never against a network answer: NL-32's deterministic query and NRL-03's build
identity both require that the same database answers the same way twice.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.ontology.components import (
    components_of,
    key_events_annotated_with,
    load_component_table,
)
from backend.ontology.curies import UnknownPrefix, from_iri, to_curie, to_iri
from backend.ontology.loader import (
    TermNotPinned,
    descendants_of,
    load_subset,
    loaded_releases,
    lookup_via_ols,
    resolve_term,
)
from backend.store.db import CausalityStore

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "ontology" / "tiny_go.obo"
COMPONENT_TABLE = (
    Path(__file__).resolve().parents[2] / "docs" / "data" / "aop_ke_ec.tsv")


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "onto.duckdb"))
    yield s
    s.close()


@pytest.fixture()
def release(store):
    return load_subset(store.conn, FIXTURE, ontology="GO", licence="CC BY 4.0")


# ── NM-02, Done when: a tiny OBO fixture loads ────────────────────────────────

def test_a_tiny_obo_fixture_loads_with_its_checksum_recorded(store, release):
    releases = loaded_releases(store.conn)
    assert len(releases) == 1
    rec = releases[0]
    assert rec["ontology"] == "GO"
    assert rec["version_iri"] == "releases/2026-01-15"
    assert len(rec["sha256"]) == 64
    assert rec["licence"] == "CC BY 4.0"
    assert rec["term_count"] == 5, "five [Term] stanzas; the [Typedef] is not a term"
    assert release.startswith("GO@releases/2026-01-15")


def test_a_typedef_is_not_stored_as_a_term(store, release):
    with pytest.raises(TermNotPinned):
        resolve_term(store.conn, "part_of")


def test_reloading_the_same_file_is_a_no_op(store, release):
    again = load_subset(store.conn, FIXTURE, ontology="GO", licence="CC BY 4.0")
    assert again == release
    assert len(loaded_releases(store.conn)) == 1
    assert store.conn.execute(
        "SELECT COUNT(*) FROM ontology_term").fetchone()[0] == 5


# ── NM-02, Done when: an obsolete term resolves to its replacement ────────────

def test_an_obsolete_term_resolves_to_its_replacement_with_the_release_recorded(
        store, release):
    answer = resolve_term(store.conn, "GO:0007050")
    assert answer["obsolete"] is True
    assert answer["curie"] == "GO:0007050", "the annotation keeps its own identity"
    assert answer["replaced_by"] == "GO:0008283"
    assert answer["resolved_to"] == "GO:0008283"
    assert answer["resolved_label"] == "cell population proliferation"
    assert answer["release_id"] == release
    assert len(answer["release_sha256"]) == 64


def test_a_live_term_resolves_to_itself(store, release):
    answer = resolve_term(store.conn, "GO:0008283")
    assert answer["obsolete"] is False
    assert answer["resolved_to"] == "GO:0008283"
    assert answer["iri"] == "http://purl.obolibrary.org/obo/GO_0008283"


def test_an_unpinned_term_is_refused_rather_than_guessed(store, release):
    with pytest.raises(TermNotPinned, match="is in no loaded subset"):
        resolve_term(store.conn, "GO:9999999")


# ── OD-09: OLS is a labelled helper that never writes ─────────────────────────

def test_ols_lookup_is_labelled_and_writes_nothing(store, release):
    def fake_get(url: str):
        assert "ols4" in url
        return {"_embedded": {"terms": [
            {"iri": "http://purl.obolibrary.org/obo/GO_9999999",
             "label": "a term OLS knows and this store does not",
             "is_obsolete": False, "ontology_prefix": "go"}]}}

    before = store.conn.execute("SELECT COUNT(*) FROM ontology_term").fetchone()[0]
    answer = lookup_via_ols("GO:9999999", get_json=fake_get)
    assert answer["source"] == "ols"
    assert answer["pinned"] is False
    assert answer["label"].startswith("a term OLS knows")
    after = store.conn.execute("SELECT COUNT(*) FROM ontology_term").fetchone()[0]
    assert after == before, "OLS must never write into the pinned store"


# ── the CURIE table ───────────────────────────────────────────────────────────

def test_curies_expand_to_iris_and_back():
    assert to_iri("GO:0008283") == "http://purl.obolibrary.org/obo/GO_0008283"
    assert to_iri("PR:000031316") == "http://purl.obolibrary.org/obo/PR_000031316"
    assert to_iri("MESH:D006965") == "http://id.nlm.nih.gov/mesh/D006965"
    assert from_iri("http://purl.obolibrary.org/obo/CHEBI_15377") == "CHEBI:15377"
    assert from_iri("http://id.nlm.nih.gov/mesh/D006965") == "MESH:D006965"


def test_the_component_tables_spelling_of_each_id_normalises():
    assert to_curie("GO", "GO:0008283") == "GO:0008283"
    assert to_curie("MESH", "D006965") == "MESH:D006965"
    assert to_curie("PR", "PR:000031316") == "PR:000031316"


def test_an_unpinned_prefix_is_refused():
    with pytest.raises(UnknownPrefix):
        to_iri("NOTANONTOLOGY:1")


# ── NO-03, Done when: a fixture KE yields components with IRIs ────────────────

@pytest.mark.skipif(not COMPONENT_TABLE.exists(),
                    reason="docs/data/aop_ke_ec.tsv is not in this checkout")
def test_the_shipped_component_table_loads_with_the_census_it_claims(store):
    census = load_component_table(store.conn, COMPONENT_TABLE)
    assert census["rows"] == 3379
    assert census["key_events"] == 899
    assert census["no_object_term"] == 978
    assert census["no_process_term"] == 371
    # Two rows spell the object source "N/A", a curator's note and not an
    # ontology; everything else expands under a pinned prefix.
    assert census["unpinned_terms"] == 2
    # Every row carries an action, and the object/process prefixes are pinned.
    unpinned = store.conn.execute(
        "SELECT COUNT(*) FROM ke_component "
        "WHERE (object_curie IS NOT NULL AND object_iri IS NULL) "
        "   OR (process_curie IS NOT NULL AND process_iri IS NULL)").fetchone()[0]
    assert unpinned == 0


@pytest.mark.skipif(not COMPONENT_TABLE.exists(),
                    reason="docs/data/aop_ke_ec.tsv is not in this checkout")
def test_a_key_event_yields_components_with_iris(store):
    load_component_table(store.conn, COMPONENT_TABLE)
    comps = components_of(store.conn, "887")
    assert comps, "KE 887 is in the shipped table"
    first = comps[0]
    assert first["action"] == "decreased"
    assert first["object_curie"] == "PR:000031316"
    assert first["object_iri"] == "http://purl.obolibrary.org/obo/PR_000031316"
    assert first["process_curie"] == "GO:0008137"
    assert first["process_iri"] == "http://purl.obolibrary.org/obo/GO_0008137"


# ── NO-03, Done when: a parent-term search returns KEs annotated with children ──

def test_a_search_for_a_go_parent_returns_kes_annotated_with_its_children(
        store, release):
    """The whole point of the ancestor closure, on the fixture subset."""
    from backend.ontology.components import store_components

    store_components(store.conn, [
        {"ke_id": "100", "ordinal": 0, "action": "increased",
         "object_curie": None, "object_iri": None, "object_label": None,
         "process_curie": "GO:0008283",
         "process_iri": to_iri("GO:0008283"),
         "process_label": "cell population proliferation"},
        {"ke_id": "200", "ordinal": 0, "action": "decreased",
         "object_curie": None, "object_iri": None, "object_label": None,
         "process_curie": "GO:0006120",
         "process_iri": to_iri("GO:0006120"),
         "process_label": "mitochondrial electron transport"},
    ], release_id=release)

    # The parent itself annotates nothing; its children annotate both KEs.
    assert key_events_annotated_with(store.conn, "GO:0008283") == ["100"]
    assert key_events_annotated_with(store.conn, "GO:0009987") == ["100", "200"]
    assert key_events_annotated_with(store.conn, "GO:0008150") == ["100", "200"]
    # Without the closure, the parent matches only itself.
    assert key_events_annotated_with(
        store.conn, "GO:0008150", include_descendants=False) == []


def test_the_ancestor_closure_includes_the_term_itself(store, release):
    assert descendants_of(store.conn, "GO:0008283") == ["GO:0008283"]
    assert set(descendants_of(store.conn, "GO:0009987")) == {
        "GO:0009987", "GO:0008283", "GO:0006120"}


def test_migrations_8_and_9_are_recorded(store):
    taken = {r[0] for r in store.conn.execute(
        "SELECT version FROM schema_meta").fetchall()}
    assert {7, 8, 9} <= taken
    # The owner resolved the double claim on 6: the entities layer (NA-05)
    # keeps it and NRL-03's reservation moved to 27. Both halves are
    # asserted, so a later lane cannot quietly take either.
    assert 6 in taken, "migration 6 belongs to backend.store.entities_db (NA-05)"
    assert 27 not in taken, "migration 27 is reserved for NRL-03 (D-10)"
