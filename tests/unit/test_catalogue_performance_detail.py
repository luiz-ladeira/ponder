"""
Migration 50: how each limit was obtained, and the method-level details a paper may state.

The catalogue is study-agnostic. These fields describe what a method can do and what it is
(precision from a validation source, saturation, interference, applicability, guideline number,
demonstrated taxon). None of them describes one experiment. No network: the model is a stub.
"""

from __future__ import annotations

import ast
import csv
import io
import json
from pathlib import Path

import pytest

from backend.catalogue import curation, field_lists
from backend.catalogue import methods as m
from backend.catalogue import prompt as methods_prompt
from backend.catalogue import user_methods
from backend.export import catalogue_export as export
from backend.store import methods_db
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables
from tests.unit.test_catalogue_extraction import (  # noqa: F401  (fixtures and helpers)
    _assess, _paper, _propose, _reply, store)
from tests.unit.test_custom_methods import _create, world  # noqa: F401

NEW_TEXT = ("saturation_note", "interference_note", "applicability_domain",
            "precision_intra_assay", "precision_inter_assay", "demonstrated_taxon")


# ── one list for the prompt and the store ────────────────────────────────────

def test_the_prompt_and_the_store_share_one_tuple():
    assert methods_prompt.QUOTED_FIELDS is field_lists.QUOTED_FIELDS
    assert m.QUOTED_FIELDS is field_lists.QUOTED_FIELDS
    schema = methods_prompt.response_schema()
    item = schema.properties["methods"].items.properties["fields"].items
    assert tuple(item.properties["field"].enum) == m.QUOTED_FIELDS
    for name in field_lists.QUOTED_FIELDS_NEW:
        assert name in methods_prompt.INSTRUCTION


def test_the_migration_columns_equal_the_field_lists():
    assert set(methods_db.PERFORMANCE_DETAIL_NAMES) | set(methods_db.METHOD_DETAIL_NAMES) == (
        set(field_lists.QUOTED_FIELDS_NEW) | set(field_lists.HUMAN_FIELDS))
    assert set(methods_db.PERFORMANCE_DETAIL_NAMES) <= set(m.EMOD_METHOD_FIELDS)


def test_no_field_describes_a_run_of_the_method():
    banned = ("dose", "timepoint", "duration", "replicate", "sample_size", "n_levels",
              "exposure", "randomi")
    for name in (*field_lists.QUOTED_FIELDS, *field_lists.HUMAN_FIELDS):
        assert not any(b in name for b in banned), name
    for word in ("dose range", "timepoint", "replicates", "sample size"):
        assert word not in methods_prompt.INSTRUCTION.lower() or word == "replicates" and False


def test_the_prompt_rules_replace_the_ban_on_precision():
    text = methods_prompt.INSTRUCTION
    assert "Do not report a coefficient of variation" not in text
    assert "intra-assay" in text and "inter-assay" in text
    assert "Never estimate a CV" in text
    assert '"Maximum LOD"' in text and "NOT the uloq" in text
    assert "Do not rate, score or rank a method" in text            # the no-rating rule stays
    assert methods_prompt.PROMPT_VERSION >= 4


def test_controls_now_means_the_controls_the_method_requires():
    assert "controls is what the METHOD requires" in methods_prompt.INSTRUCTION
    assert field_lists.QUOTED_FIELDS.count("controls") == 1          # no duplicate column
    assert "required_controls" not in m.EMOD_METHOD_FIELDS


# ── migration 50 ─────────────────────────────────────────────────────────────

def test_migration_50_adds_the_columns_with_empty_defaults_and_is_idempotent(tmp_path):
    s = CausalityStore(str(tmp_path / "m50.duckdb"))
    ensure_methods_tables(s.conn)
    from backend.catalogue.store import add_method
    row = add_method(s.conn, {"title": "Old", "quote": "q" * 30, "paragraph_id": "p",
                              "source_pmcid": "PMC1"})
    for name, _ in methods_db.PERFORMANCE_DETAIL_COLUMNS:
        s.conn.execute(f"ALTER TABLE catalogue_method DROP COLUMN {name}")
    methods_db._migrate_50(s.conn)
    assert set(methods_db.PERFORMANCE_DETAIL_NAMES) <= methods_db._columns(s.conn, "catalogue_method")
    old = m.read_method(s.conn, row["id"])
    assert all(old[n] == "" for n in methods_db.PERFORMANCE_DETAIL_NAMES)
    methods_db._migrate_50(s.conn)
    s.close()


# ── extraction ───────────────────────────────────────────────────────────────

def _with_fields(*items):
    reply = json.loads(_reply())
    reply["methods"][0]["fields"] += list(items)
    return json.dumps(reply)


def _field(name, value, quote, para="§1"):
    return {"field": name, "value": value, "quote": quote, "paragraph_id": para}


@pytest.mark.parametrize("name", ["saturation_note", "interference_note", "applicability_domain",
                                  "precision_intra_assay", "precision_inter_assay",
                                  "demonstrated_taxon", "tg_number"])
def test_each_new_quoted_field_is_stored_with_its_quote(store, name):
    quote = "the assay followed OECD TG 456 closely"
    report = _propose(store, _with_fields(_field(name, "text as written", quote)))
    row = m.read_method(store.conn, report["stored"][0]["method_id"])
    assert row[name] == "text as written"
    assert m.field_quotes_of(store.conn, row["id"])[name]["quote"] == quote


def test_a_new_field_whose_quote_is_not_in_the_paper_stays_empty(store):
    report = _propose(store, _with_fields(_field("tg_number", "442D", "OECD TG 442D was followed")))
    row = m.read_method(store.conn, report["stored"][0]["method_id"])
    assert row["tg_number"] == "" and report["dropped_fields_not_found"] == 1


def test_a_basis_is_stored_only_when_it_is_on_the_closed_list(store):
    quote = "The limit of detection was 0.5 nM"
    good = _propose(store, _with_fields(_field("lod_basis", "cited_from_source", quote)))
    row = m.read_method(store.conn, good["stored"][0]["method_id"])
    assert row["lod_basis"] == "cited_from_source"
    bad = _propose(store, _with_fields(_field("loq_basis", "from the kit insert", quote)))
    other = m.read_method(store.conn, bad["stored"][0]["method_id"])
    assert other["loq_basis"] == ""                       # not on the list: left empty, no crash


def test_set_quoted_field_refuses_a_basis_outside_the_list(store):
    row_id = _propose(store)["stored"][0]["method_id"]
    with pytest.raises(m.UnknownTerm, match="lod_basis must be one of"):
        m.set_quoted_field(store.conn, row_id, "uloq_basis" if False else "lod_basis",
                           "guessed", quote="q", paragraph_id="§1")


def test_an_extraction_never_fills_the_human_fields(store):
    report = _propose(store, _with_fields(_field("domain_match", "match", "The limit of detection was 0.5 nM")))
    row = m.read_method(store.conn, report["stored"][0]["method_id"])
    assert row["domain_match"] == "" and row["tg_version"] == "" and row["gd_number"] == ""


# ── validation state and domain match: closed, and '' is not 'unknown' ───────

def test_validation_state_is_the_one_closed_list_everywhere():
    assert user_methods.VALIDATION_STATES is field_lists.VALIDATION_STATES
    assert "" not in field_lists.VALIDATION_STATES and "unknown" in field_lists.VALIDATION_STATES


def test_set_emod_fields_enforces_the_closed_lists(store):
    row_id = _propose(store)["stored"][0]["method_id"]
    with pytest.raises(m.UnknownTerm, match="validation_state must be one of"):
        m.set_emod_fields(store.conn, row_id, {"validation_state": "validated"})
    with pytest.raises(m.UnknownTerm, match="domain_match must be one of"):
        m.set_emod_fields(store.conn, row_id, {"domain_match": "yes"})
    with pytest.raises(m.UnknownTerm):
        m.set_emod_fields(store.conn, row_id, {"uloq_basis": "invented"})


def test_curation_enforces_the_same_lists_and_keeps_empty_apart_from_unknown(store):
    pid = _assess(store)
    method_id = _propose(store)["stored"][0]["method_id"]
    with pytest.raises(m.UnknownTerm):
        curation._edit(store.conn, method_id, {"validation_state": "gold standard"}, "reviewer")
    with pytest.raises(m.UnknownTerm):
        curation._edit(store.conn, method_id, {"domain_match": "maybe"}, "reviewer")
    curation._edit(store.conn, method_id, {"validation_state": "unknown", "domain_match": "unknown"},
                   "reviewer")
    row = m.read_method(store.conn, method_id)
    assert row["validation_state"] == "unknown" and row["domain_match"] == "unknown"
    curation._edit(store.conn, method_id, {"validation_state": "", "domain_match": ""}, "reviewer")
    row = m.read_method(store.conn, method_id)
    assert row["validation_state"] == "" and row["domain_match"] == ""     # not folded into unknown
    assert pid


def test_a_reviewer_may_set_the_human_fields_and_the_guideline_split(store):
    method_id = _propose(store)["stored"][0]["method_id"]
    curation._edit(store.conn, method_id, {"tg_version": "2022", "gd_number": "211",
                                           "tg_number": "442D"}, "reviewer")
    row = m.read_method(store.conn, method_id)
    assert (row["tg_version"], row["gd_number"], row["tg_number"]) == ("2022", "211", "442D")
    assert row["test_guideline"] == "OECD TG 456"           # the quoted free string is kept


# ── typed methods and exports ────────────────────────────────────────────────

def test_a_typed_method_keeps_the_new_fields_and_refuses_a_bad_basis(world):
    row = _create(world, lod_basis="manufacturer_stated", saturation_note="hook effect above 500 ng/mL",
                  interference_note="biotin interferes", applicability_domain="serum only",
                  precision_intra_assay="CV 4% (n=10)", precision_inter_assay="CV 8% (n=5)",
                  tg_number="442D", tg_version="2022", gd_number="211",
                  demonstrated_taxon="Rattus norvegicus", domain_match="mismatch")
    assert row["lod_basis"] == "manufacturer_stated" and row["domain_match"] == "mismatch"
    assert row["precision_inter_assay"] == "CV 8% (n=5)" and row["gd_number"] == "211"
    bad = world.post("/catalogue/custom-methods", json={"title": "x", "ke_ids": ["398"],
                     "source_kind": "none", "loq_basis": "guess"}, headers=world.AUTHOR)
    assert bad.status_code in (400, 422) and "loq_basis" in bad.text


def test_withdrawing_a_shared_method_blanks_the_new_fields(world):
    row = _create(world, saturation_note="hook effect", demonstrated_taxon="rat", tg_number="442D",
                  lod_basis="determined_here", domain_match="match")
    url = f"/catalogue/custom-methods/{row['id']}"
    world.post(f"{url}/visibility", headers=world.AUTHOR,
               json={"visibility": "platform", "consent": True})
    assert world.delete(url, headers=world.AUTHOR).json() == {"outcome": "withdrawn"}
    kept = world.store.conn.execute(
        "SELECT saturation_note, demonstrated_taxon, tg_number, lod_basis, domain_match "
        "FROM catalogue_method WHERE id=?", [row["id"]]).fetchone()
    assert kept == ("", "", "", "", "")


def test_the_exports_carry_the_new_columns(world):
    row = _create(world, lod_basis="determined_here", interference_note="biotin",
                  precision_intra_assay="CV 3%", tg_number="442D", domain_match="match")
    world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "projects", "project_ids": [world.mine]})
    url = f"/catalogue/projects/{world.mine}/export?format="
    table = list(csv.DictReader(io.StringIO(world.get(url + "csv", headers=world.PEER).text)))
    for name in methods_db.PERFORMANCE_DETAIL_NAMES:
        assert name in table[0] and name in export.PERFORMANCE_COLUMNS
    assert table[0]["lod_basis"] == "determined_here" and table[0]["tg_number"] == "442D"
    assert table[0]["domain_match"] == "match"


def test_the_data_dictionary_describes_every_new_column(store):
    from backend.store import data_dictionary
    assert not [c for c in data_dictionary.missing_entries(store.conn)
                if c.split(".")[-1] in methods_db.PERFORMANCE_DETAIL_NAMES]
    text = data_dictionary.entries()["catalogue_method"]["controls"]
    assert "requires" in text and "Never the controls one experiment used" in text


# ── NM-08: the catalogue stays out of weight of evidence ─────────────────────

def test_the_shared_field_module_imports_nothing_from_ponder_and_no_verdict_module_uses_it():
    backend = Path(__file__).resolve().parents[2] / "backend"
    tree = ast.parse((backend / "catalogue" / "field_lists.py").read_text(encoding="utf-8"))
    imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
               and not (isinstance(n, ast.ImportFrom) and n.module == "__future__")]
    assert imports == []
    from tests.unit.test_catalogue_import_graph import VERDICT_MODULES, _imported_modules
    for relative in VERDICT_MODULES:
        path = backend / relative
        if path.exists():
            assert not any(n.startswith("backend.catalogue") for n in _imported_modules(path))
