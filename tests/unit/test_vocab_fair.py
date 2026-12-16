"""
7G: vocabulary, FAIR and the AOPWikiRDF reuse.

Covers NO-04 (KE dedup), NO-05 (taxonomy, sex and life stage as terms), NO-06
(stressor identifiers), NO-09 (LLM output constrained to term ids), NO-10 and
NR-04 (JSON-LD context and SHACL shapes), NF-04 (the source register), NF-05
(persistent identifiers), NF-06 (JSON-LD, CSV and RO-Crate), NF-08 (BY-SA
attribution) and NR-02 and NR-03 (identifiers.org IRIs, AOPO terms).

``docs/data/aop_ke_ec.tsv`` is NOT in this checkout, so the component tests run
on a small fixture table written here, not on the shipped 3,379 rows. Phase 5
reported the same gap. The parent-term search is therefore demonstrated, not
measured at scale.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.catalogue import sources as src
from backend.export import attribution as attrib
from backend.export import catalogue_export as export
from backend.export import identifiers_org as idorg
from backend.export import jsonld, shapes
from backend.ontology import dedup, stressors
from backend.ontology import term_search as ts
from backend.ontology import term_validator as tv
from backend.ontology.loader import load_subset
from backend.sources import persistence
from backend.sources.identifiers import EntityKind, next_local_id
from backend.store.annotations_db import ensure_annotation_tables
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables
from backend.store.ontology_db import ensure_ontology_tables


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

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
ONTOLOGY = FIXTURES / "ontology"


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "vocab.duckdb"))
    yield s
    s.close()


@pytest.fixture()
def taxonomy(store):
    load_subset(store.conn, ONTOLOGY / "tiny_ncbitaxon.obo",
                ontology="NCBITaxon", licence="CC0-1.0")
    return store


def _load(conn, name: str, ontology: str) -> str:
    return load_subset(conn, ONTOLOGY / name, ontology=ontology, licence="CC-BY-4.0")


# ── NO-09: the gate on a model's term ids ────────────────────────────────────

def test_an_unknown_id_is_rejected(taxonomy):
    """*Done when:* an unknown id is rejected…"""
    conn = taxonomy.conn
    with pytest.raises(tv.UnknownTermId):
        tv.validate_term(conn, "taxonomy", "NCBITaxon:999999")
    with pytest.raises(tv.UnknownTermId):
        tv.validate_term(conn, "taxonomy", "NOTAPREFIX:1")
    assert conn.execute("SELECT COUNT(*) FROM entity_term").fetchone()[0] == 0


def test_a_free_text_label_is_stored_as_unmapped(taxonomy):
    """*Done when:* …and a free-text label is stored as unmapped."""
    conn = taxonomy.conn
    record = tv.validate_term(conn, "taxonomy", "Sprague-Dawley rat")
    assert record["mapped"] is False
    assert record["curie"] is None
    assert record["free_text"] == "Sprague-Dawley rat"
    tv.store_annotation(conn, "test_system", "ts-1", record)
    assert tv.unmapped_values(conn, "taxonomy")[0]["free_text"] == "Sprague-Dawley rat"


def test_a_pinned_id_is_stored_with_its_iri_label_and_release(taxonomy):
    record = tv.validate_term(taxonomy.conn, "taxonomy", "NCBITaxon:10116")
    assert record["mapped"] is True
    assert record["curie"] == "NCBITaxon:10116"
    assert record["iri"] == "http://purl.obolibrary.org/obo/NCBITaxon_10116"
    assert record["label"] == "Rattus norvegicus"
    assert record["release_id"].startswith("NCBITaxon@")


def test_a_term_from_the_wrong_ontology_is_refused(taxonomy):
    _load(taxonomy.conn, "tiny_pato.obo", "PATO")
    with pytest.raises(tv.WrongOntology):
        tv.validate_term(taxonomy.conn, "taxonomy", "PATO:0000384")
    assert tv.validate_term(taxonomy.conn, "sex", "PATO:0000384")["mapped"]


def test_the_underscore_form_of_a_curie_is_accepted(taxonomy):
    assert tv.validate_term(
        taxonomy.conn, "taxonomy", "NCBITaxon_10116")["curie"] == "NCBITaxon:10116"


def test_a_whole_reply_is_gated_field_by_field(taxonomy):
    _load(taxonomy.conn, "tiny_pato.obo", "PATO")
    result = tv.validate_reply(taxonomy.conn, {
        "taxonomy": "NCBITaxon:10116",
        "sex": "PATO:0000384",
        "life_stage": "adult",
        "stressor": "CHEBI:999999",
    })
    assert set(result["accepted"]) == {"taxonomy", "sex", "life_stage"}
    assert result["accepted"]["life_stage"]["mapped"] is False
    assert "stressor" in result["rejected"]


def test_the_prompt_constraint_comes_from_the_same_table_as_the_gate():
    text = tv.prompt_constraint("taxonomy")
    assert "NCBITaxon" in text and "do not invent" in text
    assert "PATO" in tv.prompt_constraint("sex")


# ── NO-05: taxonomy, sex and life stage as terms ─────────────────────────────

def test_filtering_on_a_parent_returns_its_descendants(taxonomy):
    """*Done when:* filtering on an NCBITaxon parent returns its descendants'
    KEs and study records."""
    conn = taxonomy.conn
    ts.annotate(conn, "key_event", "1496", "taxonomy", "NCBITaxon:10116")
    ts.annotate(conn, "key_event", "386", "taxonomy", "NCBITaxon:10090")
    ts.annotate(conn, "key_event", "55", "taxonomy", "NCBITaxon:9606")
    ts.annotate(conn, "test_system", "ts-rat", "taxonomy", "NCBITaxon:10116")
    ts.annotate_free_text(conn, "test_system", "ts-text", "taxonomy", "rat")

    rodents = ts.filter_by_term(conn, "NCBITaxon:9989")
    assert rodents["key_events"] == ["1496", "386"]
    assert rodents["study_records"] == ["ts-rat"]

    mammals = ts.filter_by_term(conn, "NCBITaxon:40674")
    assert mammals["key_events"] == ["1496", "386", "55"]

    # The free-text row is invisible to the filter, which is the difference the
    # annotation buys and the reason the audit below exists.
    assert "ts-text" not in rodents["study_records"]
    assert ts.coverage(conn, "taxonomy") == {
        "field": "taxonomy", "mapped": 4, "unmapped": 1, "total": 5}


def test_without_the_closure_a_parent_returns_nothing(taxonomy):
    conn = taxonomy.conn
    ts.annotate(conn, "key_event", "1496", "taxonomy", "NCBITaxon:10116")
    assert ts.filter_by_term(conn, "NCBITaxon:9989",
                             include_descendants=False)["key_events"] == []


def test_sex_and_life_stage_filter_the_same_way(taxonomy):
    conn = taxonomy.conn
    _load(conn, "tiny_pato.obo", "PATO")
    _load(conn, "tiny_uberon.obo", "UBERON")
    ts.annotate(conn, "test_system", "ts-1", "sex", "PATO:0000384")
    ts.annotate(conn, "test_system", "ts-1", "life_stage", "UBERON:0007023")
    assert ts.filter_by_term(conn, "PATO:0000047", field="sex")["study_records"] == ["ts-1"]
    assert ts.filter_by_term(
        conn, "UBERON:0000105", field="life_stage")["study_records"] == ["ts-1"]


# ── NO-06: stressor identifiers ──────────────────────────────────────────────

def test_a_fixture_name_resolves_to_chebi(store):
    """*Done when:* a fixture name resolves to ChEBI…"""
    conn = store.conn
    _load(conn, "tiny_chebi.obo", "CHEBI")
    row = stressors.record_stressor(conn, "Ozone")
    assert row["mapped"] is True
    assert row["chebi_curie"] == "CHEBI:25812"
    assert row["chebi_iri"] == "http://purl.obolibrary.org/obo/CHEBI_25812"
    assert stressors.get_stressor(conn, "ozone")["chebi_label"] == "ozone"


def test_an_unresolved_name_stays_unmapped_and_is_never_guessed(store):
    """*Done when:* …an unresolved name is stored as unmapped and never guessed."""
    conn = store.conn
    _load(conn, "tiny_chebi.obo", "CHEBI")
    row = stressors.record_stressor(conn, "a mixture of unknown composition")
    assert row["mapped"] is False
    assert row["chebi_curie"] is None and row["cas"] is None
    assert [r["display_name"] for r in stressors.unmapped_stressors(conn)] == [
        "a mixture of unknown composition"]


def test_cross_references_must_name_the_source_that_asserted_them(store):
    conn = store.conn
    _load(conn, "tiny_chebi.obo", "CHEBI")
    with pytest.raises(ValueError):
        stressors.record_stressor(conn, "ozone", xrefs={"cas": "10028-15-6"})
    row = stressors.record_stressor(conn, "ozone", xrefs={"cas": "10028-15-6"},
                                    source="AOPWikiRDF 2026.05")
    assert row["cas"] == "10028-15-6" and row["source"] == "AOPWikiRDF 2026.05"


# ── NO-04: the dedup report ──────────────────────────────────────────────────

def _component(conn, ke_id, ordinal, action, obj, process):
    conn.execute(
        "INSERT OR REPLACE INTO ke_component (ke_id, ordinal, action, object_curie, "
        "process_curie) VALUES (?,?,?,?,?)", [ke_id, ordinal, action, obj, process])


def test_key_events_sharing_all_three_components_are_paired(store):
    """*Done when:* two KEs that share action, object and process are paired,
    and KEs with no shared component are not."""
    conn = store.conn
    ensure_ontology_tables(conn)
    _component(conn, "1496", 1, "decreased", "PR:000031316", "GO:0008137")
    _component(conn, "9001", 1, "Decreased", "PR:000031316", "GO:0008137")
    _component(conn, "55", 1, "increased", "CHEBI:25812", "GO:0006915")
    report = dedup.report(conn)
    assert len(report["pairs"]) == 1
    pair = report["pairs"][0]
    assert {pair["left"], pair["right"]} == {"1496", "9001"}
    assert pair["shared"]["object"] == "PR:000031316"
    assert "55" not in report["paired_key_events"]
    assert "1496" in dedup.as_markdown(report)


def test_two_key_events_with_no_components_are_not_paired(store):
    """978 of 3,379 shipped rows carry no object term; empty is not a match."""
    conn = store.conn
    ensure_ontology_tables(conn)
    _component(conn, "a", 1, "increased", None, None)
    _component(conn, "b", 1, "increased", None, None)
    assert dedup.report(conn)["pairs"] == []


# ── NF-04: the shared source and citation register ───────────────────────────

def test_every_cited_pmcid_has_a_licence_or_an_explicit_unknown(store):
    """*Done when:* every cited PMCID has a licence or an explicit "unknown"."""
    conn = store.conn
    manifest = [
        {"pmcid": "PMC1", "doi": "10.1/a", "fetched_at": "2026-05-01T00:00:00",
         "jats_sha256": "a" * 64},
        {"pmcid": "PMC2", "doi": "10.1/b", "fetched_at": "2026-05-02T00:00:00"},
        {"pmcid": "", "pmid": "", "doi": ""},            # a candidate never fetched
    ]
    licences = {"PMC1": {"licence": "CC-BY-4.0", "licence_source": "Europe PMC licence field"}}
    result = src.register_corpus_manifest(
        conn, manifest, licence_lookup=lambda row: licences.get(row.get("pmcid")))
    assert result == {"registered": 2, "unknown_licence": 1}

    audit = src.licence_audit(conn, ["PMC1", "PMC2"])
    assert audit["passes"] is True
    assert audit["licence_stated"] == ["PMC1"]
    assert audit["unknown_licence"] == ["PMC2"]
    assert src.source_for_pmcid(conn, "PMC2")["licence"] == src.UNKNOWN_LICENCE


def test_a_citation_with_no_register_row_fails_the_audit(store):
    audit = src.licence_audit(store.conn, ["PMC404"])
    assert audit["unregistered"] == ["PMC404"] and audit["passes"] is False


def test_registering_the_same_paper_twice_is_one_row(store):
    conn = store.conn
    first = src.register_source(conn, {"kind": "article", "pmcid": "PMC9", "title": ""})
    second = src.register_source(conn, {"kind": "article", "pmcid": "PMC9",
                                        "title": "A paper", "licence": "CC-BY-4.0"})
    assert first["id"] == second["id"]
    assert second["title"] == "A paper"
    assert len(src.all_sources(conn)) == 1


def test_a_disagreeing_licence_is_reported_not_overwritten(store):
    conn = store.conn
    src.register_source(conn, {"kind": "article", "pmcid": "PMC9",
                               "licence": "CC-BY-4.0"})
    again = src.register_source(conn, {"kind": "article", "pmcid": "PMC9",
                                       "licence": "CC-BY-NC-4.0"})
    assert again["licence"] == "CC-BY-4.0"
    assert again["conflicts"]["licence"] == ("CC-BY-4.0", "CC-BY-NC-4.0")


def test_an_unknown_source_kind_is_refused(store):
    with pytest.raises(src.UnknownSourceKind):
        src.register_source(store.conn, {"kind": "rumour", "title": "x"})


# ── NF-05: persistent identifiers ────────────────────────────────────────────

def test_an_id_is_stable_across_export_reimport_and_rename(store):
    """*Done when:* an id is stable across export, re-import and rename…"""
    conn = store.conn
    ensure_annotation_tables(conn)
    local_id = next_local_id(conn, EntityKind.KEY_EVENT)
    result = persistence.round_trip(conn, local_id, new_title="a different title")
    assert result["stable"] is True
    assert result["exported"] == result["reimported"] == result["after_rename"]
    assert result["urn"].startswith("urn:")


def test_an_id_is_never_reused_after_deletion(store):
    """*Done when:* …and an id is never reused after deletion."""
    conn = store.conn
    ensure_annotation_tables(conn)
    first = persistence.allocate_checked(conn, EntityKind.KEY_EVENT)
    persistence.retire(conn, first, reason="deleted", retired_by="u-7")
    assert persistence.is_retired(conn, first) is True
    handed_out = {persistence.allocate_checked(conn, EntityKind.KEY_EVENT)
                  for _ in range(5)}
    assert first not in handed_out
    assert persistence.retirement(conn, first)["reason"] == "deleted"


def test_a_retired_id_still_explains_itself(store):
    conn = store.conn
    ensure_annotation_tables(conn)
    gone = next_local_id(conn, EntityKind.KEY_EVENT)
    survivor = next_local_id(conn, EntityKind.KEY_EVENT)
    persistence.retire(conn, gone, reason="merged", merged_into=survivor)
    record = persistence.export_record(conn, gone)
    assert record["retired"] is True
    assert persistence.retirement(conn, gone)["merged_into"] == survivor


def test_an_imported_record_keeps_its_identifier(store):
    conn = store.conn
    ensure_annotation_tables(conn)
    local_id = next_local_id(conn, EntityKind.KEY_EVENT)
    assert persistence.import_record(conn, {"identifier": local_id}) == local_id
    with pytest.raises(ValueError):
        persistence.import_record(conn, {})


# ── NR-02 and NR-03: identifiers.org and AOPO ────────────────────────────────

def test_a_wiki_entity_exports_under_an_identifiers_org_iri():
    """*Done when:* a JSON-LD export uses them, and a pattern test passes."""
    assert idorg.iri_for("key_event", "1496") == "https://identifiers.org/aop.events/1496"
    assert idorg.iri_for("relationship", "KER:2039") == (
        "https://identifiers.org/aop.relationships/2039")
    assert idorg.iri_for("aop", 40) == "https://identifiers.org/aop/40"
    assert idorg.iri_for("stressor", "17") == "https://identifiers.org/aop.stressor/17"
    for value in ("https://identifiers.org/aop.events/1496",
                  "https://identifiers.org/aop/40"):
        assert idorg.is_identifiers_org(value)
    assert not idorg.is_identifiers_org("https://aopwiki.org/events/1496")


def test_a_ponder_minted_entity_gets_no_identifiers_org_iri():
    assert idorg.iri_for("key_event", "PK0031") is None
    with pytest.raises(idorg.NotAWikiEntity):
        idorg.iri_or_urn("key_event", "PK0031")
    assert idorg.iri_or_urn("key_event", "PK0031",
                            urn="urn:ponder:ke:PK0031").startswith("urn:")


def test_the_context_uses_aopo_iris_from_the_verified_list():
    """*Done when:* the context's IRIs come from a verified list, and the
    prefix inconsistencies are documented."""
    verified = jsonld.verified_aopo_names()
    names = set(verified["classes"]) | set(verified["object_properties"])
    used = list(jsonld.AOPO_TYPES.values()) + list(jsonld.AOPO_PROPERTIES.values())
    for term in used:
        assert term.startswith("aopo:")
        assert term.split(":", 1)[1] in names, f"{term} is not in the pinned AOPO copy"
    assert jsonld.PREFIXES["aopo"] == verified["source"]["namespace"]
    assert len(jsonld.PREFIX_NOTES) >= 3
    assert verified["source"]["sha256"]


def test_the_context_is_generated_from_the_vocabulary():
    context = jsonld.context()
    assert context["authority"]["@type"] == "@vocab"
    assert "authority:ponder_curated" in context
    assert "observation_polarity:supports" in context
    assert "confidence:Not Specified" in context


# ── NO-10 and NR-04: shapes ──────────────────────────────────────────────────

def test_the_shapes_are_generated_and_carry_the_vocabulary():
    turtle = shapes.turtle()
    assert "sh:NodeShape" in turtle and "aopo:KeyEvent" in turtle
    assert '"ponder_llm_proposed"' in turtle
    assert "sh:targetClass ponder:Observation" in turtle


def test_an_export_validates_and_a_missing_required_property_fails(store):
    """*Done when:* an export validates, and removing a required term makes
    validation fail."""
    document = jsonld.document([
        {"id": "https://identifiers.org/aop.events/1496", "type": "aopo:KeyEvent",
         "identifier": "1496", "title": "Thyroperoxidase, Inhibition",
         "source": "https://identifiers.org/aop.events/1496"},
        {"id": "urn:ponder:method:PMA00001", "type": "ponder:Method",
         "identifier": "PMA00001", "title": "Guaiac assay",
         "detectionTechnology": "absorbance", "authority": "ponder_curated"},
    ], licence="CC-BY-SA-4.0")
    assert shapes.validate(document) == []
    assert shapes.report([]) == "conforms: true\n"

    del document["@graph"][1]["detectionTechnology"]
    violations = shapes.validate(document)
    assert [v.constraint for v in violations] == ["sh:minCount"]
    assert violations[0].path == "detectionTechnology"
    assert "conforms: false" in shapes.report(violations)


def test_a_value_outside_the_vocabulary_fails_validation():
    document = jsonld.document([
        {"id": "urn:ponder:observation:1", "type": "ponder:Observation",
         "measures": "https://identifiers.org/aop.events/1496",
         "polarity": "probably", "relevance": "direct", "authority": "ponder_curated"},
    ], licence="CC-BY-SA-4.0")
    violations = shapes.validate(document)
    assert [v.constraint for v in violations] == ["sh:in"]


def test_the_adaptation_is_traceable_to_the_upstream_shapes():
    pinned = json.loads(
        (FIXTURES / "aopwikirdf" / "upstream_shapes.json").read_text(encoding="utf-8"))
    upstream = pinned["files"]["key-event-shape.ttl"]["shapes"]["shapes:KeyEventShape"]
    assert upstream["targetClass"] == "aopo:KeyEvent"
    assert "dc:identifier" in upstream["required_paths"]
    # Ponder's key-event shape keeps identifier and title, which Ponder writes,
    # and drops foaf:page and dcterms:alternative, which it does not.
    ponder = shapes.SHAPES_BY_CLASS["aopo:KeyEvent"]
    assert {p.path for p in ponder.properties if p.min_count} == {
        "identifier", "title", "id", "source"}
    assert all(len(entry["sha256"]) == 64 for entry in pinned["files"].values())


# ── NF-06 and NF-08: the exports ─────────────────────────────────────────────

@pytest.fixture()
def seeded(store):
    _require_seed()
    from backend.catalogue import seed_methods2aop as seed
    ensure_methods_tables(store.conn)
    seed.seed(store.conn)
    return store


def test_the_jsonld_export_uses_identifiers_org_and_validates(seeded):
    document = export.jsonld_export(seeded.conn, ["398"], licence="CC-BY-SA-4.0",
                                    attribution="AOP-Wiki, CC BY-SA 4.0")
    ids = [node["id"] for node in document["@graph"]]
    assert "https://identifiers.org/aop.events/398" in ids
    assert any(idorg.is_identifiers_org(i) for i in ids)
    assert shapes.validate(document) == []
    assert document["licence"] == "CC-BY-SA-4.0"


def test_the_csv_export_is_one_row_per_observation(seeded):
    text = export.csv_export(seeded.conn, ["398", "826"])
    lines = [line for line in text.splitlines() if line.strip()]
    assert lines[0].startswith("method_public_id,")
    assert len(lines) == 3          # a header and the two seeded observations
    assert "hCLAT" in text and "EpiSensA" in text


def test_a_model_drafted_row_is_absent_from_every_export(seeded):
    from backend.catalogue import methods as m
    from backend.catalogue.store import add_method
    conn = seeded.conn
    row = add_method(conn, {
        "title": "Unconfirmed stub readout", "method_kind": "assay",
        "quote": "flow cytometry", "paragraph_id": "p1", "source_pmcid": "PMC1",
        "model": "stub-model"})
    m.set_emod_fields(conn, row["id"], {"authority": "ponder_llm_proposed"})
    m.record_observation(conn, row["id"], "398", polarity="supports",
                         relevance="unrated", status="proposed",
                         authority="ponder_llm_proposed", quote="flow cytometry",
                         paragraph_id="p1", source_id="")
    document = export.jsonld_export(conn, ["398"], licence="CC-BY-SA-4.0")
    titles = [node.get("title") for node in document["@graph"]]
    assert "Unconfirmed stub readout" not in titles
    assert "Unconfirmed stub readout" not in export.csv_export(conn, ["398"])


def test_the_ro_crate_validates(seeded, tmp_path):
    """*Done when:* RO-Crate validation passes."""
    crate = export.write_ro_crate(seeded.conn, tmp_path / "crate", ["398", "826"],
                                  wiki_derived=True, wiki_release="2026-04-01")
    assert export.validate_ro_crate(crate) == []
    metadata = json.loads((crate / "ro-crate-metadata.json").read_text())
    root = [e for e in metadata["@graph"] if e["@id"] == "./"][0]
    assert {p["@id"] for p in root["hasPart"]} == {
        "catalogue.jsonld", "catalogue.csv", "sources.csv", "shapes.ttl"}
    assert all((crate / name).exists() for name in
               ("catalogue.jsonld", "catalogue.csv", "sources.csv", "shapes.ttl"))


def test_a_crate_missing_a_required_property_fails_validation(seeded, tmp_path):
    crate = export.write_ro_crate(seeded.conn, tmp_path / "crate", ["398"])
    metadata = json.loads((crate / "ro-crate-metadata.json").read_text())
    for entity in metadata["@graph"]:
        if entity["@id"] == "./":
            del entity["datePublished"]
    (crate / "ro-crate-metadata.json").write_text(json.dumps(metadata))
    problems = export.validate_ro_crate(crate)
    assert any("datePublished" in p for p in problems)


def test_wiki_derived_content_carries_the_by_sa_block():
    block = attrib.attribution_block(wiki_derived=True, wiki_release="2026-04-01",
                                     ponder_version="0.3.0")
    assert block["licence"] == "CC-BY-SA-4.0"
    assert block["share_alike"] is True
    assert "2026-04-01" in block["attribution"]
    assert "AOP-Wiki 2026-04-01" in block["sources"]


def test_a_wiki_derived_export_cannot_claim_an_incompatible_licence():
    with pytest.raises(attrib.IncompatibleLicence):
        attrib.attribution_block(wiki_derived=True, wiki_release="2026-04-01",
                                 licence="CC-BY-4.0")


def test_a_ponder_only_export_does_not_imply_an_open_licence():
    block = attrib.attribution_block(wiki_derived=False, ponder_version="0.3.0")
    assert block["licence"] == attrib.PONDER_RESERVED
    assert block["share_alike"] is False


def test_an_export_with_no_licence_is_refused():
    with pytest.raises(ValueError):
        jsonld.document([], licence="")
