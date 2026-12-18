"""
Units in the methods catalogue (owner request of 2026-12-17: units are standardised).

A unit is a UCUM code from one curated list, with its Units of Measurement Ontology
(UO) term beside it. A unit outside the list is kept as flagged free text. Nothing
converts a value between units.
"""

from __future__ import annotations

import csv
import io
import json
import re

import pytest

from backend.catalogue import curation
from backend.catalogue import methods as m
from backend.catalogue import paper_extraction as pe
from backend.catalogue import prompt as methods_prompt
from backend.catalogue import units
from backend.export import catalogue_export as export
from backend.store import methods_db
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables
from tests.unit.test_catalogue_extraction import (  # noqa: F401  (fixtures and helpers)
    _paper, _propose, _reply, store)
from tests.unit.test_custom_methods import _body, _create, world  # noqa: F401


# ── the list ─────────────────────────────────────────────────────────────────

def test_the_list_has_unique_codes_known_groups_and_well_formed_uo_ids():
    codes = [u.ucum for u in units.UNITS]
    assert len(codes) == len(set(codes))
    assert 60 <= len(codes) <= 110
    assert {u.group for u in units.UNITS} <= set(units.GROUPS)
    assert all(re.fullmatch(r"UO:\d{7}", u.uo) for u in units.UNITS if u.uo)
    # A group the pickers offer is never empty.
    assert {u.group for u in units.UNITS} == set(units.GROUPS)


def test_every_alias_and_label_resolves_to_its_own_unit():
    for u in units.UNITS:
        for spelling in (u.ucum, u.label, *u.aliases):
            assert units.resolve(spelling) is u, f"{spelling!r} should resolve to {u.ucum}"


@pytest.mark.parametrize("written, code", [
    ("uM", "umol/L"), ("µM", "umol/L"), ("umol/l", "umol/L"), ("nM", "nmol/L"),
    ("ng/ml", "ng/mL"), ("ng / mL", "ng/mL"), ("mg/kg bw/d", "mg/(kg.d)"),
    ("mg/kg/day", "mg/(kg.d)"), ("h", "h"), ("hr", "h"), ("hours", "h"), ("min", "min"),
    ("%", "%"), ("fold", "{fold}"), ("RLU", "{RLU}"), ("cells/mL", "{cells}/mL"),
    ("CFU/mL", "[CFU]/mL"), ("°C", "Cel"),
])
def test_common_spellings_map_to_the_list(written, code):
    assert units.resolve(written).ucum == code


def test_a_spelling_that_could_mean_two_units_is_not_guessed():
    # nM (nanomolar) and nm (nanometre) differ only in case; an unlisted case is left alone.
    assert units.resolve("nM").ucum == "nmol/L" and units.resolve("nm").ucum == "nm"
    assert units.resolve("NM") is None
    assert units.resolve("furlongs") is None


def test_the_uo_term_is_read_from_the_list_and_empty_for_free_text():
    assert units.uo_for("ng/mL", False) == "UO:0000275"
    assert units.uo_for("{fold}", False) == ""           # listed, but UO has no term for it
    assert units.uo_for("ng/mL", True) == ""             # free text is never given a term
    assert units.uo_for("", False) == ""


def test_map_written_never_converts():
    assert units.map_written("µg/mL") == ("ug/mL", False)
    assert units.map_written("bananas per well") == ("bananas per well", True)
    assert units.map_written("  ") == ("", False)


def test_the_closed_lists_match_the_owner_request():
    assert units.READOUT_SCALES == ("ratio", "interval", "ordinal", "count", "binary",
                                    "nominal", "censored")
    assert units.READOUT_BASES == ("absolute", "relative_to_control", "other")


def test_the_prompt_and_the_catalogue_agree_on_the_quoted_fields():
    assert methods_prompt.QUOTED_FIELDS == m.QUOTED_FIELDS
    assert set(units.UNIT_FIELDS) <= set(m.QUOTED_FIELDS)


# ── validation ───────────────────────────────────────────────────────────────

def test_a_listed_unit_for_the_right_dimension_is_accepted():
    assert units.check("lod_unit", "ng/mL", False) == ("ng/mL", False)
    assert units.check("readout_unit", "h", False) == ("h", False)     # a readout may be any unit
    assert units.check("lod_unit", "", False) == ("", False)


def test_an_unknown_unit_is_refused_with_a_suggestion():
    with pytest.raises(ValueError, match="not a unit in the list"):
        units.check("lod_unit", "furlongs", False)
    with pytest.raises(ValueError, match="did you mean ng/mL"):
        units.check("lod_unit", "ng/ml", False)


def test_a_unit_of_the_wrong_dimension_is_refused():
    with pytest.raises(ValueError, match="time unit; the limit of detection takes"):
        units.check("lod_unit", "h", False)


def test_free_text_is_kept_and_flagged_but_not_when_the_list_knows_it():
    assert units.check("loq_unit", "arbitrary fluorescence", True) == ("arbitrary fluorescence", True)
    with pytest.raises(ValueError, match="pick it from the list"):
        units.check("loq_unit", "ng/ml", True)


def test_the_units_route_serves_the_one_list(world):
    body = world.get("/catalogue/units", headers=world.AUTHOR).json()
    assert len(body["units"]) == len(units.UNITS)
    assert {"ucum", "label", "uo", "group"} == set(body["units"][0])
    assert body["fields"]["readout_unit"] is None and "time" not in body["fields"]["lod_unit"]
    assert body["readout_bases"] == list(units.READOUT_BASES)


def test_a_typed_method_stores_units_scale_and_basis(world):
    row = _create(world, limit_of_detection="0.4", lod_unit="ng/mL",
                  limit_of_quantification="1.2", loq_unit="ng/mL", uloq="80", uloq_unit="ng/mL",
                  dynamic_range="1.2 to 80", dynamic_range_unit="ng/mL",
                  readout_unit="{fold}", readout_scale="ratio", readout_basis="relative_to_control",
                  readout_basis_note="fold of vehicle")
    assert row["lod_unit"] == "ng/mL" and row["lod_unit_uo"] == "UO:0000275"
    assert row["readout_unit_uo"] == "" and row["readout_unit_free"] is False
    assert row["readout_scale"] == "ratio" and row["readout_basis_note"] == "fold of vehicle"
    assert row["uloq"] == "80" and row["dynamic_range"] == "1.2 to 80"


def test_free_text_unit_is_flagged_and_has_no_uo_term(world):
    row = _create(world, limit_of_detection="3", lod_unit="ug per 10^6 cells", lod_unit_free=True)
    assert row["lod_unit"] == "ug per 10^6 cells" and row["lod_unit_free"] is True
    assert row["lod_unit_uo"] == ""


def test_the_api_refuses_a_bad_unit_scale_or_basis(world):
    for over, text in (
            ({"lod_unit": "h"}, "time unit"),
            ({"lod_unit": "furlongs"}, "not a unit in the list"),
            ({"readout_scale": "tasty"}, "readout_scale"),
            ({"readout_basis": "vibes"}, "readout_basis")):
        response = world.post("/catalogue/custom-methods", json=_body(**over), headers=world.AUTHOR)
        assert response.status_code == 400 and text in response.text


def test_an_edit_changes_a_unit_and_the_flag_follows_it(world):
    row = _create(world, lod_unit="furlong", lod_unit_free=True)
    assert row["lod_unit_free"] is True
    response = world.patch(f"/catalogue/custom-methods/{row['id']}", headers=world.AUTHOR,
                           json={"lod_unit": "pg/mL"})
    assert response.status_code == 200
    changed = response.json()["method"]
    assert changed["lod_unit"] == "pg/mL" and changed["lod_unit_free"] is False
    assert changed["lod_unit_uo"] == "UO:0010070"


def test_a_row_without_units_reads_as_not_recorded(world):
    row = _create(world)
    assert row["limit_of_detection"] == "0.1 nM"
    assert row["lod_unit"] == "" and row["lod_unit_uo"] == "" and row["lod_unit_free"] is False


# ── extraction ───────────────────────────────────────────────────────────────

def _unit_fields(unit: str) -> list[dict]:
    quote = "The limit of detection was 0.5 nM"
    return [
        {"field": "limit_of_detection", "value": "0.5", "quote": quote, "paragraph_id": "§1"},
        {"field": "lod_unit", "value": unit, "quote": quote, "paragraph_id": "§1"}]


def test_an_extracted_unit_is_mapped_to_the_list_and_keeps_the_papers_wording_in_its_quote(store):
    report = _propose(store, _reply(fields=_unit_fields("nM")))
    row = m.read_method(store.conn, report["stored"][0]["method_id"])
    assert row["lod_unit"] == "nmol/L" and row["lod_unit_free"] is False
    assert row["lod_unit_uo"] == "UO:0000065"
    quoted = m.field_quotes_of(store.conn, row["id"])["lod_unit"]
    assert quoted["value"] == "nM" and quoted["quote"] == "The limit of detection was 0.5 nM"


def test_an_unmapped_extracted_unit_is_kept_as_flagged_free_text(store):
    report = _propose(store, _reply(fields=_unit_fields("bananas per well")))
    row = m.read_method(store.conn, report["stored"][0]["method_id"])
    assert row["lod_unit"] == "bananas per well" and row["lod_unit_free"] is True
    assert row["lod_unit_uo"] == ""


def test_a_reviewer_edit_of_a_unit_goes_through_the_same_mapping(store):
    report = _propose(store, _reply(fields=_unit_fields("bananas per well")))
    method_id = report["stored"][0]["method_id"]
    curation._edit(store.conn, method_id, {"lod_unit": "ng/ml"}, "reviewer")
    row = m.read_method(store.conn, method_id)
    assert row["lod_unit"] == "ng/mL" and row["lod_unit_free"] is False


def test_the_prompt_says_to_copy_units_and_reports_precision_only_with_its_kind():
    text = methods_prompt.INSTRUCTION
    assert "Never convert a unit" in text and "inter-assay" in text and "out of scope" not in text
    assert "lod_unit" in text and "readout_unit" in text


def test_figure_captions_are_read_with_the_paragraphs_and_tables():
    from types import SimpleNamespace
    def unit(i, kind):
        return SimpleNamespace(paragraph_index=i, text=f"t{i}", unit_kind=kind, section_type="Results")
    got = pe.ordered_paragraphs([unit(0, "paragraph"), unit(1, "figure"), unit(2, "table"),
                                 unit(3, "reference")])
    assert list(got) == ["§0", "§1", "§2"]


# ── the schema and the exports ───────────────────────────────────────────────

def test_migration_47_adds_the_unit_columns_with_empty_defaults(tmp_path):
    s = CausalityStore(str(tmp_path / "m47.duckdb"))
    ensure_methods_tables(s.conn)
    from backend.catalogue.store import add_method
    row = add_method(s.conn, {"title": "Old", "quote": "q" * 30, "paragraph_id": "p",
                              "source_pmcid": "PMC1"})
    s.conn.execute("UPDATE catalogue_method SET limit_of_detection='0.5 nM' WHERE id=?", [row["id"]])
    for name, _ in methods_db.UNIT_COLUMNS:
        s.conn.execute(f"ALTER TABLE catalogue_method DROP COLUMN {name}")
    methods_db._migrate_47(s.conn)
    assert {n for n, _ in methods_db.UNIT_COLUMNS} <= methods_db._columns(s.conn, "catalogue_method")
    old = m.read_method(s.conn, row["id"])
    assert old["limit_of_detection"] == "0.5 nM"          # the old text stays as it was
    assert old["lod_unit"] == "" and old["lod_unit_free"] is False
    methods_db._migrate_47(s.conn)                         # idempotent
    s.close()


def test_the_exports_carry_the_units_and_their_uo_terms(world):
    row = _create(world, limit_of_detection="0.4", lod_unit="ng/mL", readout_unit="{fold}",
                  readout_scale="ratio", readout_basis="relative_to_control",
                  readout_basis_note="fold of vehicle")
    world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "projects", "project_ids": [world.mine]})
    url = f"/catalogue/projects/{world.mine}/export?format="
    table = list(csv.DictReader(io.StringIO(world.get(url + "csv", headers=world.PEER).text)))
    assert set(export.PERFORMANCE_COLUMNS) <= set(table[0])
    assert table[0]["lod_unit"] == "ng/mL" and table[0]["lod_unit_uo"] == "UO:0000275"
    assert table[0]["readout_unit"] == "{fold}" and table[0]["readout_basis_note"] == "fold of vehicle"
    body = world.get(url + "json", headers=world.PEER).text
    assert "UO:0000275" in body
    emod = json.loads(world.get(url + "emod", headers=world.PEER).text)
    assert emod["assays"][0]["lod_unit_uo"] == "UO:0000275"
