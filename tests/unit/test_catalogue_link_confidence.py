"""
WP 7c, catalogue side (docs/roadmap/PLAN_uncertainty_statements.md, section 4.6).

* the Handbook v2.8 confidence fields on the method-to-KE link: blank at the start, written by a
  named user with a date, kept when the method is linked again, validation status untouched;
* measurement uncertainty assembled from the quoted catalogue fields, "not reported" when empty.
"""

from __future__ import annotations

import pytest

from backend.catalogue import methods as m
from backend.catalogue import uncertainty
from backend.catalogue.store import add_method, link_method_to_ke
from backend.store import methods_db
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables

FIELDS = {"fit_for_purpose": "fits the KE", "direct_or_indirect": "direct",
          "reproducible": "yes, two labs", "accepted": "OECD TG 455"}


@pytest.fixture
def conn(tmp_path):
    s = CausalityStore(str(tmp_path / "c.duckdb"))
    ensure_methods_tables(s.conn)
    yield s.conn
    s.close()


def _method(conn):
    row = add_method(conn, {"title": "Assay", "quote": "q" * 30, "paragraph_id": "p",
                            "source_pmcid": "PMC1"})
    link_method_to_ke(conn, row["id"], "KE 1", relation="measures")
    return row["id"]


def test_confidence_fields_start_blank(conn):
    link = m.observation(conn, _method(conn), "KE 1")
    assert all(link[k] == "" for k in m.CONFIDENCE_FIELDS)
    assert link["confidence_by"] == "" and link["confidence_at"] is None


def test_user_sets_fields_with_name_and_date(conn):
    mid = _method(conn)
    link = m.set_link_confidence(conn, mid, "KE 1", FIELDS, user_id="u1")
    assert {k: link[k] for k in FIELDS} == FIELDS
    assert link["confidence_by"] == "u1" and link["confidence_at"] is not None


def test_partial_update_leaves_other_fields(conn):
    mid = _method(conn)
    m.set_link_confidence(conn, mid, "KE 1", FIELDS, user_id="u1")
    link = m.set_link_confidence(conn, mid, "KE 1", {"accepted": ""}, user_id="u2")
    assert link["accepted"] == "" and link["reproducible"] == FIELDS["reproducible"]
    assert link["confidence_by"] == "u2"


def test_anonymous_and_unknown_fields_refused(conn):
    mid = _method(conn)
    with pytest.raises(ValueError):
        m.set_link_confidence(conn, mid, "KE 1", FIELDS, user_id=" ")
    with pytest.raises(ValueError):
        m.set_link_confidence(conn, mid, "KE 1", {"validation_state": "validated"}, user_id="u1")
    with pytest.raises(LookupError):
        m.set_link_confidence(conn, mid, "KE 9", FIELDS, user_id="u1")


def test_another_users_private_method_cannot_be_edited(conn):
    row = add_method(conn, {"title": "Mine", "quote": "q" * 30, "paragraph_id": "p",
                            "source_pmcid": "PMC1"})
    conn.execute("UPDATE catalogue_method SET origin='user_entered', visibility='private', "
                 "created_by='owner' WHERE id=?", [row["id"]])
    link_method_to_ke(conn, row["id"], "KE 1", relation="measures")
    with pytest.raises(LookupError):
        m.set_link_confidence(conn, row["id"], "KE 1", FIELDS, user_id="intruder")
    assert m.observation(conn, row["id"], "KE 1")["fit_for_purpose"] == ""
    link = m.set_link_confidence(conn, row["id"], "KE 1", FIELDS, user_id="owner")
    assert link["confidence_by"] == "owner"


def test_validation_state_stays_human_only_and_untouched(conn):
    assert "validation_state" not in m.CONFIDENCE_FIELDS
    assert "validation_state" not in m.QUOTED_FIELDS


def test_linking_again_keeps_the_user_fields(conn):
    mid = _method(conn)
    m.set_link_confidence(conn, mid, "KE 1", FIELDS, user_id="u1")
    link_method_to_ke(conn, mid, "KE 1", relation="measures", quote="new quote")
    link = m.observation(conn, mid, "KE 1")
    assert link["fit_for_purpose"] == FIELDS["fit_for_purpose"] and link["confidence_by"] == "u1"
    assert link["quote"] == "new quote"


def test_methods_for_ke_carries_the_fields(conn):
    mid = _method(conn)
    m.set_link_confidence(conn, mid, "KE 1", FIELDS, user_id="u1")
    row = m.methods_for_ke(conn, "KE 1")[0]
    assert row["accepted"] == FIELDS["accepted"] and row["confidence_by"] == "u1"


def test_migration_54_is_idempotent_and_defaults_blank(conn):
    mid = _method(conn)
    for name, _ in methods_db.LINK_CONFIDENCE_COLUMNS:
        conn.execute(f"ALTER TABLE method_ke_link DROP COLUMN {name}")
    methods_db._apply_migration_54(conn)
    methods_db._apply_migration_54(conn)
    assert m.observation(conn, mid, "KE 1")["fit_for_purpose"] == ""


# ── measurement uncertainty ──────────────────────────────────────────────────

def test_uncertainty_quotes_each_field_and_marks_empty_ones():
    text = uncertainty.measurement_uncertainty({
        "limit_of_detection": "0.5", "lod_unit": "nM", "interference_note": "serum albumin",
        "precision_intra_assay": "CV 4%"})
    assert "Limit of detection: 0.5 nM" in text
    assert "Interference: serum albumin" in text
    assert "Precision within assay: CV 4%" in text
    assert "Limit of quantification: not reported" in text
    assert "Window of sensitivity: not reported" in text


def test_uncertainty_all_empty_is_all_not_reported():
    text = uncertainty.measurement_uncertainty({})
    assert text.count("not reported") == len(uncertainty.UNCERTAINTY_FIELDS)


def test_uncertainty_adds_nothing_the_row_does_not_hold():
    row = {"limit_of_detection": "1", "applicability_domain": "adult rat liver", "title": "SECRET"}
    text = uncertainty.measurement_uncertainty(row)
    assert "SECRET" not in text and "adult rat liver" in text and "§" not in text


def test_recording_the_observation_again_keeps_the_user_fields(conn):
    mid = _method(conn)
    m.set_link_confidence(conn, mid, "KE 1", FIELDS, user_id="u1")
    m.record_observation(conn, mid, "KE 1", polarity="null")
    link = m.observation(conn, mid, "KE 1")
    assert link["polarity"] == "null"
    assert link["accepted"] == FIELDS["accepted"] and link["confidence_by"] == "u1"
