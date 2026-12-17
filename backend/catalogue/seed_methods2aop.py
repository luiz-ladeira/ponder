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
import hashlib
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

#: PONDER'S reading of which published fields are indispensable. This is NOT a
#: tier the Methods2AOP table carries: the workbook sheet has no tier column at
#: all, and the paper's own ranking (Table 1: 24 fields, grouped
#: scientific/technical, analysis/interpretation and validation/regulatory, each
#: marked ConVocab or Free Text) is not in the data Ponder loads. These six names
#: are an editorial choice made here and recorded in docs/DATA_DICTIONARY.md
#: under ``m2a_field.tier``. Everything else loads as ``optional``.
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

#: What may be stored in ``test_guideline``. The published "Publication" cell
#: holds a test-guideline identifier for three of the four worked examples
#: ("OECD Test Guideline 442E", "OECD Test No. 442C") but a literature citation
#: for the fourth ("PMID: 25944145", rat ECG). ``test_guideline`` is exported as
#: a column of the RO-Crate and read as a regulatory claim, so a PMID landing
#: there publishes the assertion that an assay follows a guideline that does not
#: exist. Anything not matching this is routed to ``catalogue_method_ref``
#: instead, where a citation belongs.
#:
#: Deliberately NOT solved by reading ("Study Documentation", "Study Test
#: Guideline") first: that cell holds a URL to the guideline PDF, not its
#: identifier, so preferring it would put a link where an identifier belongs and
#: would leave rat ECG — the only example with no such cell — exactly as wrong.
_GUIDELINE_RE = re.compile(r"\b(OECD|ISO|OPPTS|EPA|EN)\b|\bTG\s*\d|\bTest\s+(No\.|Guideline)",
                           re.IGNORECASE)

#: The published Direction cell, mapped onto EMOD's BiologicalActionEnum. Only
#: the two values the record actually uses are mapped; anything else is left
#: empty rather than guessed.
_DIRECTIONS = {"increase": "increased", "decrease": "decreased"}

_KE = re.compile(r"KE\s*(\d+)")


def _rows(path: Path) -> list[dict]:
    """Read one derived TSV, normalising whitespace per cell.

    The published workbook contains real U+00A0 non-breaking spaces inside four
    values — ``'PMID:\xa025944145'``, ``'DOI:\xa010.1002/jat.4559'`` and the two
    ``'Spontaneously Hypertensive (SHR)\xa0rat'`` strain cells. Left as they are,
    a search for "PMID: 25944145" does not match the stored value and the strain
    does not match the same strain written with an ordinary space.

    Normalising HERE and not in the converter is deliberate: the converter's
    output digests are pinned in ``MANIFEST.json`` and quoted in the phase-7F
    audit, so changing what it writes would invalidate both. The file on disk
    stays byte-identical to the published table; only what Ponder loads from it
    is normalised, which is also what keeps the CC BY "content unchanged"
    attribution true of the redistributed file.
    """
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    return [{k: _norm(v) for k, v in row.items()} for row in rows]


def _norm(value: str | None) -> str:
    """Collapse non-breaking spaces and whitespace runs; keep everything else."""
    if value is None:
        return ""
    return " ".join(value.replace("\u00a0", " ").split())


class SeedDigestMismatch(ValueError):
    """A derived TSV no longer matches the digest ``MANIFEST.json`` pinned for it."""


def verify_digests(seed_dir: Path | None = None) -> dict[str, bool]:
    """Compare each derived TSV against ``MANIFEST.json``. Returns name → matches.

    ``MANIFEST.json`` has always carried these digests and nothing has ever
    checked them, so a hand-edited TSV was indistinguishable from the published
    table. The seed refuses to load on a mismatch rather than quietly seeding a
    catalogue from altered reference data and attributing it to the
    collaboration under CC BY 4.0.
    """
    directory = Path(seed_dir or SEED_DIR)
    expected = manifest(directory)["derived_files"]
    out: dict[str, bool] = {}
    for name, want in expected.items():
        path = directory / name
        out[name] = (
            path.exists()
            and hashlib.sha256(path.read_bytes()).hexdigest() == want["sha256"]
        )
    return out


def manifest(seed_dir: Path | None = None) -> dict:
    return json.loads((Path(seed_dir or SEED_DIR) / "MANIFEST.json").read_text(
        encoding="utf-8"))


#: CC BY 4.0 asks that changes be indicated. The TSVs are unchanged, but a
#: catalogue row built from them is an adaptation (D8), so it carries this
#: second line beside the credit. The wording lives in MANIFEST.json; this is
#: the fallback when the file cannot be read.
ADAPTATION = ("Adapted by Ponder: workbook cells mapped to catalogue columns, "
              "whitespace normalised, a PMID moved into a reference, and "
              "Direction mapped to a closed value.")


def attribution_lines() -> dict:
    """The credit and the adaptation note shown beside a row built from the seed."""
    try:
        info = manifest()
        return {"credit": info["attribution"],
                "adaptation": info.get("adaptation") or ADAPTATION}
    except (OSError, KeyError, ValueError):
        return {"credit": SOURCE.get("attribution", ""), "adaptation": ADAPTATION}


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
    bad = [name for name, ok in verify_digests(directory).items() if not ok]
    if bad:
        raise SeedDigestMismatch(
            f"{', '.join(sorted(bad))} in {directory} do not match the digests in "
            f"MANIFEST.json. Regenerate them with "
            f"scripts/convert_methods2aop_seed.py against the pinned workbook "
            f"(sha256 {manifest(directory)['upstream_file']['sha256']}); do not "
            f"edit them by hand.")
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
    # The published "Publication" cell is a test-guideline identifier for three
    # of the four examples and a PMID for the fourth. Only a guideline goes in
    # the guideline field; see _GUIDELINE_RE.
    published = get(*_FIELD_MAP["test_guideline"])
    guideline = published if _GUIDELINE_RE.search(published) else ""
    m.set_emod_fields(conn, method_id, {
        "study_type": entry["study_type"],
        "detection_technology": get(*_FIELD_MAP["detection_technology"]),
        "instrument": get(*_FIELD_MAP["instrument"]),
        "classification": get(*_FIELD_MAP["classification"]),
        "test_guideline": guideline,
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
    if published and not guideline:
        # A citation, not a guideline. It is kept — losing it would be worse than
        # mis-filing it — but as a reference against the record that reported it,
        # with the citation itself as the locator. The source is the Methods2AOP
        # record because that is what Ponder read; no source_record is minted for
        # the cited paper, since the seed never retrieved it.
        m.add_method_ref(conn, method_id, source["id"], role="publication",
                         locator=published)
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
