"""The Methods2AOP seed data is present, unaltered, and reconciles.

NM-05. ``docs/data/methods2aop/fields.tsv`` and ``examples.tsv`` are derived from
the pinned Zenodo record (doi:10.5281/zenodo.18400991, CC BY 4.0) by
``scripts/convert_methods2aop_seed.py``. For a long time they were simply absent
from the tree, and the twenty tests that need them skipped rather than failed, so
the gap read as "passing" for as long as nobody counted the skips.

This module is the loud one. It does not seed anything and it does not need a
database: it asserts that the three derived files exist and still hash to what
``MANIFEST.json`` recorded when they were converted. If the files go missing or
drift, this fails by name and says why, instead of twenty tests quietly skipping
somewhere else.

It also pins two properties of the upstream data that the loader resolves
silently, so that a change upstream shows up here as a failing assertion rather
than as a changed row count nobody notices.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

_DATA = Path(__file__).resolve().parents[2] / "docs" / "data" / "methods2aop"
_MANIFEST = _DATA / "MANIFEST.json"


def _manifest() -> dict:
    return json.loads(_MANIFEST.read_text(encoding="utf-8"))


def _rows(name: str) -> list[dict]:
    with (_DATA / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def test_the_manifest_itself_is_present() -> None:
    assert _MANIFEST.exists(), f"{_MANIFEST} is missing; the seed cannot be verified"
    man = _manifest()
    assert man["licence"] == "CC-BY-4.0"
    assert man["record"] == "https://doi.org/10.5281/zenodo.18400991"
    assert man["converter"] == "scripts/convert_methods2aop_seed.py"


@pytest.mark.parametrize("name", ["fields.tsv", "examples.tsv", "ontology_sources.tsv"])
def test_every_derived_file_is_present_and_unaltered(name: str) -> None:
    """Byte-for-byte against MANIFEST.json.

    Not "parses" and not "has about the right number of rows": the digest. These
    files are a third party's data redistributed under CC BY 4.0, and the
    attribution says "content unchanged", so an edit to them is a licence
    problem and not only a data problem.
    """
    path = _DATA / name
    assert path.exists(), (
        f"docs/data/methods2aop/{name} is missing. Regenerate it with "
        f"scripts/convert_methods2aop_seed.py against the pinned workbook; do "
        f"not hand-write it."
    )
    expected = _manifest()["derived_files"][name]
    blob = path.read_bytes()
    assert len(blob) == expected["bytes"], (
        f"{name} is {len(blob)} bytes, MANIFEST.json records {expected['bytes']}"
    )
    assert hashlib.sha256(blob).hexdigest() == expected["sha256"], (
        f"{name} does not match the digest in MANIFEST.json. Either it was "
        f"edited by hand, or the upstream record changed and the manifest was "
        f"not re-pinned."
    )


def test_the_columns_the_loader_reads_are_the_columns_that_exist() -> None:
    """``seed_methods2aop`` indexes these by name; a renamed column is a KeyError."""
    fields = _rows("fields.tsv")
    assert fields, "fields.tsv has no data rows"
    assert set(fields[0]) == {
        "field_group", "field_name", "study_scope",
        "ontology", "ontology_iri", "definition", "example_input",
    }
    examples = _rows("examples.tsv")
    assert examples, "examples.tsv has no data rows"
    assert set(examples[0]) == {
        "example", "study_type", "field_group", "field_name", "value",
    }


def test_the_four_worked_examples_are_all_there() -> None:
    examples = _rows("examples.tsv")
    assert {r["example"] for r in examples} == {"hCLAT", "EpiSensA", "ADRA", "rat ECG"}


def test_example_study_types_stay_inside_the_closed_vocabulary() -> None:
    """``examples.tsv.study_type`` is vocabulary-controlled; ``fields.tsv.study_scope`` is not.

    The distinction matters and is easy to get backwards. ``m2a_study_type`` is a
    closed scheme of four single terms, and every worked example's study type is
    one of them. The *field* table's ``study_scope`` is free text from the
    workbook and its commonest value is the composite 'in vitro & in vivo',
    which is deliberately NOT a term in the scheme. Asserting the field column
    against the scheme would be a false test, so this asserts only the column
    that the scheme actually governs.
    """
    from backend.vocab.terms import SCHEMES

    allowed = {c.notation for c in SCHEMES["m2a_study_type"].concepts}
    seen = {r["study_type"] for r in _rows("examples.tsv")}
    assert seen <= allowed, f"study types outside m2a_study_type: {sorted(seen - allowed)}"


def test_the_upstream_duplicate_key_is_still_exactly_the_one_we_know_about() -> None:
    """fields.tsv carries 58 rows under 57 distinct primary keys.

    ``m2a_field``'s primary key is (field_group, field_name, study_scope) and the
    loader uses INSERT OR REPLACE, so a repeated key silently keeps whichever row
    the file lists last. Upstream repeats exactly one key, and the two rows are
    NOT identical: they give different ontology IRIs for the same field, and only
    the first carries a definition. Last-wins therefore stores the row with an
    empty definition.

    The collision itself is already known and handled: the loader documents it,
    ``seed_methods2aop.duplicate_keys()`` reports it, and
    ``test_methods_schema.py::test_the_seed_field_list_matches_the_published_table``
    asserts the census of 57 and the offending key. That test was one of the
    twenty that skipped while the TSVs were absent, which is how a documented,
    tested property still managed to be invisible.

    What this adds is the part no test states: WHAT last-wins discards. The two
    rows disagree on ``ontology_iri`` and only the first carries a definition, so
    the stored row is the one with no definition and an IRI naming a taxon
    (NCBITaxon_2759, Eukaryota) rather than the rank the field is about. That is
    an upstream ambiguity and not something to fix by editing a CC BY file, but
    it should not be able to change without a test noticing.
    """
    rows = _rows("fields.tsv")
    keys = [(r["field_group"], r["field_name"], r["study_scope"]) for r in rows]
    duplicated = {k for k in keys if keys.count(k) > 1}

    assert len(rows) == 58
    assert len(set(keys)) == 57
    assert duplicated == {("Study Species", "HOST SPECIES - Kingdom", "in vitro & in vivo")}

    pair = [r for r in rows if (r["field_group"], r["field_name"], r["study_scope"]) in duplicated]
    assert len(pair) == 2
    assert pair[0]["ontology_iri"] != pair[1]["ontology_iri"], (
        "the duplicate rows no longer disagree; if upstream reconciled them, "
        "drop the last-wins warning in backend/catalogue/seed_methods2aop.py"
    )
    # Last-wins keeps pair[1], which is the one with no definition.
    assert pair[0]["definition"] and not pair[1]["definition"]


def test_the_worked_examples_use_fields_the_field_table_does_not_list() -> None:
    """Thirteen (field_group, field_name) pairs in examples.tsv are not in fields.tsv.

    The worked examples report fields that the 'Suggested Ontologies and Fields'
    sheet does not enumerate — exposure duration, vehicle, diet, husbandry. This
    is a property of the published workbook, so a curation screen driven only by
    ``m2a_field`` cannot ask for everything the examples demonstrate.

    Pinned as a number rather than treated as an error: it is upstream's
    editorial choice. It fails here if the gap changes, which is the signal that
    the two sheets were reconciled upstream and the curation screen can widen.
    """
    fields = {(r["field_group"], r["field_name"]) for r in _rows("fields.tsv")}
    used = {(r["field_group"], r["field_name"]) for r in _rows("examples.tsv")}
    assert len(used - fields) == 13, sorted(used - fields)
