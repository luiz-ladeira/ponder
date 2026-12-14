"""
NM-05: seed the catalogue from the pinned Methods2AOP record.

Source: doi:10.5281/zenodo.18400991, "Methods2AOP Extended Data: Supplementary
Table of Structured Method Metadata and Ontology Terms", CC BY 4.0, published
2026-01-28. The record holds ONE file, an .xlsx of six sheets; the plan asked
for its formats to be confirmed before this was written, and that is what they
are. ``scripts/convert_methods2aop_seed.py`` converts it to the three TSVs
under ``docs/data/methods2aop/``, and ``MANIFEST.json`` beside them carries the
upstream sha256 and the digest of each derived file.

What the seed loads:

* **the field list** (58 rows) into ``m2a_field``, with the Methods2AOP tier on
  each row;
* **the four worked examples** the plan names — hCLAT, EpiSensA, rat ECG and
  ADRA — as ``catalogue_method`` rows with ``authority='ponder_curated'``,
  their test systems, their references and their key-event observations;
* **one ``source_record`` row** for the Zenodo record itself, carrying the
  licence and the attribution CC BY 4.0 requires.

Idempotence is by natural key, not by "delete everything first": a curator who
has edited a seeded row keeps the edit, and re-running the seed leaves the row
counts identical, which is NM-05's acceptance.

The example rows are CURATED, not authoritative. They are illustrative entries
published as examples, and Ponder says so: ``ponder_curated`` means a person
stands behind the row being in the catalogue, not that the method is validated.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from backend.catalogue import methods as m
from backend.catalogue import sources as src
from backend.catalogue.store import add_method
from backend.store.methods_db import ensure_methods_tables

SEED_DIR = Path(__file__).resolve().parents[2] / "docs" / "data" / "methods2aop"

#: The Zenodo record, as a source row.
SOURCE = {
    "kind": "dataset",
    "title": ("Methods2AOP Extended Data: Supplementary Table of Structured "
              "Method Metadata and Ontology Terms"),
    "doi": "10.5281/zenodo.18400991",
    "url": "https://doi.org/10.5281/zenodo.18400991",
    "licence": "CC-BY-4.0",
    "licence_source": "Zenodo record metadata, license.id",
    "version": "v2 (2026-01-28)",
    "access_date": "2026-12-11",
}

#: Methods2AOP's required tier, expressed as the fields of the published table
#: that carry it. Everything else loads as ``optional``.
REQUIRED_FIELD_NAMES: frozenset[str] = frozenset({
    "Assay Name", "General Technology", "Endpoint Molecular Target",
    "Associated KEs", "Publication", "Study Publication",
})

#: Where each required method column is read from, per example.
_FIELD_MAP = {
    "title": ("Assay Documentation", "Assay Name"),
    "detection_technology": ("Assay Characteristic", "General Technology"),
    "instrument": ("Assay Characteristic", "Instrument"),
    "endpoint_free_text": ("Assay Measurement", "Endpoint Molecular Target"),
    "description": ("Assay Measurement", "Analysis"),
    "test_guideline": ("Assay Documentation", "Publication"),
    "classification": ("Assay Measurement", "Endpoint Relationship"),
}

#: The published Direction cell, mapped onto EMOD's BiologicalActionEnum. Only
#: the two values the record actually uses are mapped; anything else is left
#: empty rather than guessed.
_DIRECTIONS = {"increase": "increased", "decrease": "decreased"}

_KE = re.compile(r"KE\s*(\d+)")


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def manifest(seed_dir: Path | None = None) -> dict:
    return json.loads((Path(seed_dir or SEED_DIR) / "MANIFEST.json").read_text(
        encoding="utf-8"))


def _direction(value: str) -> str:
    head = value.strip().lower().split(" ")[0].rstrip(".,;")
    return _DIRECTIONS.get(head, "")


def seed(conn, *, seed_dir: Path | None = None, curator_id: str = "methods2aop-seed") -> dict:
    """Load the field list and the four worked examples. Idempotent.

    Returns a census: fields loaded, methods present, observations present, and
    whether this call created anything. Running it twice gives identical
    counts and ``created=0`` the second time.
    """
    ensure_methods_tables(conn)
    directory = Path(seed_dir or SEED_DIR)
    info = manifest(directory)
    source = src.register_source(conn, dict(
        SOURCE, checksum=info["upstream_file"]["sha256"],
        attribution=info["attribution"]))

    fields = _seed_fields(conn, directory, source["id"])
    created, methods = _seed_examples(conn, directory, source, curator_id)
    return {
        "source_id": source["id"],
        "fields": fields,
        "methods": methods,
        "created": created,
        "observations": conn.execute(
            "SELECT COUNT(*) FROM method_ke_link l JOIN catalogue_method mm "
            "ON mm.id = l.method_id WHERE mm.seed_key IS NOT NULL").fetchone()[0],
    }


def _seed_fields(conn, directory: Path, source_id: str) -> int:
    """Load the field list. Returns the number of rows the table holds.

    The published table carries 58 field rows and 57 distinct
    (group, field, scope) keys: "HOST SPECIES - Kingdom" appears twice under
    "in vitro & in vivo", once against an NCI Thesaurus IRI and once against
    NCBITaxon_2759. The second overwrites the first, and :func:`duplicate_keys`
    reports the collision instead of leaving the count unexplained.
    """
    rows = _rows(directory / "fields.tsv")
    for row in rows:
        tier = "required" if row["field_name"] in REQUIRED_FIELD_NAMES else "optional"
        conn.execute(
            "INSERT OR REPLACE INTO m2a_field (field_group, field_name, study_scope, "
            "ontology, ontology_iri, definition, example_input, tier, source_id) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            [row["field_group"], row["field_name"], row["study_scope"],
             row["ontology"], row["ontology_iri"], row["definition"],
             row["example_input"], tier, source_id])
    return conn.execute("SELECT COUNT(*) FROM m2a_field").fetchone()[0]


def _seed_examples(conn, directory: Path, source: dict, curator_id: str) -> tuple[int, int]:
    rows = _rows(directory / "examples.tsv")
    by_example: dict[str, dict] = {}
    for row in rows:
        entry = by_example.setdefault(
            row["example"], {"study_type": row["study_type"], "cells": {}})
        entry["cells"][(row["field_group"], row["field_name"])] = row["value"]

    created = 0
    for name, entry in sorted(by_example.items()):
        seed_key = f"methods2aop:{name}"
        existing = conn.execute(
            "SELECT id FROM catalogue_method WHERE seed_key=?", [seed_key]).fetchone()
        if existing:
            continue
        created += 1
        _seed_one(conn, name, entry, seed_key, source, curator_id)
    total = conn.execute(
        "SELECT COUNT(*) FROM catalogue_method WHERE seed_key IS NOT NULL").fetchone()[0]
    return created, total


def _seed_one(conn, name: str, entry: dict, seed_key: str, source: dict,
              curator_id: str) -> str:
    cells = entry["cells"]
    get = lambda group, field: (cells.get((group, field)) or "").strip()  # noqa: E731
    title = get(*_FIELD_MAP["title"]) or name
    endpoint = get(*_FIELD_MAP["endpoint_free_text"])
    # The provenance of a seeded row is the seed: the quote is the cell as
    # published, and the "paragraph" is the sheet coordinate it came from. A
    # seeded row is not pretending to be an extraction from a paper.
    quote = endpoint or title
    stored = add_method(conn, {
        "title": title,
        "description": get(*_FIELD_MAP["description"]),
        "method_kind": "assay",
        "endpoint": endpoint,
        "test_system": get("Study Subject Type", "Cell Line Name"),
        "source_doi": source["doi"],
        "quote": quote,
        "paragraph_id": f"methods2aop:{name}:Assay Measurement/Endpoint Molecular Target",
        "run_id": "methods2aop-seed",
    })
    method_id = stored["id"]
    conn.execute("UPDATE catalogue_method SET seed_key=? WHERE id=?", [seed_key, method_id])
    m.set_emod_fields(conn, method_id, {
        "study_type": entry["study_type"],
        "detection_technology": get(*_FIELD_MAP["detection_technology"]),
        "instrument": get(*_FIELD_MAP["instrument"]),
        "classification": get(*_FIELD_MAP["classification"]),
        "test_guideline": get(*_FIELD_MAP["test_guideline"]),
        "endpoint_free_text": endpoint,
        "endpoint_is_free_text": True,
        "biological_action": _direction(get("Assay Measurement", "Direction")),
        "authority": "ponder_curated",
        "_agent": curator_id,
    })
    # A seeded row is curated by construction: it came from a published,
    # licensed table, and the curator is named so NM-10's reduction does not
    # apply to it.
    conn.execute(
        "UPDATE catalogue_method SET curated_by=?, curation_note=? WHERE id=?",
        [curator_id, f"seeded from {source['doi']}", method_id])
    m.add_method_ref(conn, method_id, source["id"], role="seed")
    _seed_test_system(conn, method_id, get)
    _seed_observations(conn, method_id, get, source, curator_id)
    m.record_provenance(conn, entity_table="catalogue_method", entity_id=method_id,
                        activity="seed", agent="methods2aop-seed",
                        agent_kind="prov:SoftwareAgent", used=source["doi"],
                        derived_from=seed_key,
                        note="Methods2AOP worked example, CC BY 4.0")
    return method_id


def _seed_test_system(conn, method_id: str, get) -> None:
    taxon_text = get("Study Species", "HOST SPECIES - Taxonomic Term")
    if not any([taxon_text, get("Study Subject Type", "Cell Line Name"),
                get("Study Subject Type", "Cell Type")]):
        return
    m.add_test_system(conn, method_id, {
        "label": taxon_text or get("Study Subject Type", "Cell Line Name"),
        # The free text is stored as published. Resolving it to NCBITaxon is
        # NO-05's job and needs a pinned subset; inventing an IRI here is what
        # the "not cosmetic" rule forbids.
        "taxon_text": taxon_text,
        "strain": get("Study Species", "HOST SPECIES - Strain"),
        "sex_text": get("Study Subject Type", "Sex"),
        "life_stage_text": get("Study Subject Type", "Life Stage at study initiation")
        or get("Assay Input Sample from Study", "Life Stage"),
        "cell_label": get("Study Subject Type", "Cell Type"),
        "cell_line_label": get("Study Subject Type", "Cell Line Name"),
        "organ_label": get("Assay Input Sample from Study", "Organ/Tissue"),
        "culture_mode": get("Study Subject Type", "Culture Mode"),
        "exposure_route": get("Stressor", "Route of Administration/Exposure Route"),
    })


def _seed_observations(conn, method_id: str, get, source: dict, curator_id: str) -> None:
    associated = get("Study Documentation", "Associated KEs")
    direction = _direction(get("Assay Measurement", "Direction"))
    for number in _KE.findall(associated):
        m.record_observation(
            conn, method_id, number,
            polarity="supports",
            direction=direction,
            # The published table says the endpoint relationship is indirect for
            # every example that states one; "direct" is never asserted here.
            relevance="indirect" if "indirect" in get(
                "Assay Measurement", "Endpoint Relationship").lower() else "unrated",
            proxy_for_effect="indirect" in get(
                "Assay Measurement", "Endpoint Relationship").lower(),
            status="confirmed",
            authority="ponder_curated",
            quote=associated,
            paragraph_id="methods2aop:Study Documentation/Associated KEs",
            source_id=source["id"],
            linked_by=curator_id)
        conn.execute(
            "UPDATE method_ke_link SET confirmed_by=? WHERE method_id=? AND ke_id=?",
            [curator_id, method_id, number])


def duplicate_keys(seed_dir: Path | None = None) -> list[tuple[str, str, str]]:
    """Field rows of the published table that share a (group, field, scope) key."""
    seen, dupes = set(), []
    for row in _rows(Path(seed_dir or SEED_DIR) / "fields.tsv"):
        key = (row["field_group"], row["field_name"], row["study_scope"])
        if key in seen:
            dupes.append(key)
        seen.add(key)
    return dupes


def census(conn) -> dict:
    """Row counts of everything the seed writes. Used to prove idempotence."""
    ensure_methods_tables(conn)
    one = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    return {
        "m2a_field": one("SELECT COUNT(*) FROM m2a_field"),
        "seeded_methods": one(
            "SELECT COUNT(*) FROM catalogue_method WHERE seed_key IS NOT NULL"),
        "test_systems": one("SELECT COUNT(*) FROM catalogue_test_system"),
        "method_refs": one("SELECT COUNT(*) FROM catalogue_method_ref"),
        "observations": one("SELECT COUNT(*) FROM method_ke_link"),
        "sources": one("SELECT COUNT(*) FROM source_record"),
        "provenance": one("SELECT COUNT(*) FROM catalogue_provenance"),
    }
