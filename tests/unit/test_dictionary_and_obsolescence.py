"""
NF-07 and NO-11: the data dictionary, and what a release change does to
annotations already made.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.ontology import obsolescence
from backend.ontology import term_search as ts
from backend.ontology.loader import load_subset
from backend.store import data_dictionary as dd
from backend.store.db import CausalityStore

ONTOLOGY = Path(__file__).resolve().parents[1] / "fixtures" / "ontology"


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "dict.duckdb"))
    yield s
    s.close()


# ── NF-07 ────────────────────────────────────────────────────────────────────

def test_every_column_has_an_entry(store):
    """*Done when:* a test fails for any column that has no entry."""
    missing = dd.missing_entries(store.conn)
    assert missing == [], (
        "these columns have no data-dictionary entry; add a trailing comment in "
        "the CREATE TABLE text, or an entry in data_dictionary.SUPPLEMENT: "
        + ", ".join(missing))


def test_the_dictionary_describes_no_column_that_has_been_dropped(store):
    assert dd.stale_entries(store.conn) == []


def test_a_ddl_comment_wins_over_the_supplement(store):
    harvested = dd.harvest()
    assert harvested["source_record"]["licence_source"]
    assert dd.entries()["source_record"]["licence_source"] == (
        harvested["source_record"]["licence_source"])


def test_the_document_renders_every_table_and_the_views(store):
    text = dd.as_markdown(store.conn)
    assert text.startswith("# Ponder data dictionary")
    for table in ("catalogue_method", "method_ke_link", "source_record",
                  "entity_term", "stressor_xref", "retired_id"):
        assert f"### `{table}`" in text
    assert "**no entry**" not in text
    for view in dd.VIEW_NOTES:
        assert f"`{view}`" in text


def test_the_document_is_grouped_by_file(store):
    from backend.store import catalogue_map as cmap
    text = dd.as_markdown(store.conn)
    heads = {cmap.ASSESSMENTS: "## File: `assessments.duckdb`",
             cmap.STATEMENTS: "## File: `statements.duckdb`",
             cmap.USERS: "## File: `users.duckdb`"}
    spans = {}
    for db, head in heads.items():
        assert head in text
        start = text.index(head)
        later = [text.index(h) for h in list(heads.values()) + ["## In every file"]
                 if text.index(h) > start]
        spans[db] = text[start:min(later)]
    assert "### `users`" in spans[cmap.USERS]
    assert "### `user_validations`" in spans[cmap.STATEMENTS]
    assert "### `evaluations`" in spans[cmap.ASSESSMENTS]
    assert "### `schema_meta`" in text[text.index("## In every file"):]
    assert "## Unassigned" not in text
    assert "`legacy_session`" in text and "`user_session`" in text
    assert "shareable only through the filtered release export" in text.lower()


def test_the_shipped_document_is_the_generated_one(store):
    """The committed dictionary must be what the generator produces now."""
    path = Path(__file__).resolve().parents[2] / "docs" / "DATA_DICTIONARY.md"
    if not path.exists():
        pytest.skip("docs/DATA_DICTIONARY.md has not been generated in this tree")
    assert path.read_text(encoding="utf-8").strip() == dd.as_markdown(
        store.conn).strip()


# ── NO-11 ────────────────────────────────────────────────────────────────────

@pytest.fixture()
def annotated(store):
    conn = store.conn
    load_subset(conn, ONTOLOGY / "tiny_go.obo", ontology="GO", licence="CC-BY-4.0")
    ts.annotate(conn, "key_event", "1496", "process", "GO:0008283")
    return store


def test_a_release_change_reports_what_became_obsolete(annotated):
    conn = annotated.conn
    newer = load_subset(conn, ONTOLOGY / "tiny_go_2026_06.obo", ontology="GO",
                        licence="CC-BY-4.0")
    ts.annotate(conn, "key_event", "55", "process", "GO:0006120")
    ts.annotate(conn, "key_event", "77", "process", "GO:0007050")

    result = obsolescence.report(conn, release=newer)
    affected = {(a["entity_id"], a["curie"]): a for a in result["affected"]}
    assert ("77", "GO:0007050") in affected
    assert ("55", "GO:0006120") in affected
    assert ("1496", "GO:0008283") not in affected, (
        "a term that is still current is not affected")
    assert affected[("77", "GO:0007050")]["replaced_by"] == "GO:0008283"
    assert affected[("55", "GO:0006120")]["replaced_by"] is None
    assert len(result["with_replacement"]) == 1
    assert len(result["without_replacement"]) == 1
    assert "Nothing here has been changed" in obsolescence.as_markdown(result)


def test_the_report_changes_nothing_by_itself(annotated):
    conn = annotated.conn
    newer = load_subset(conn, ONTOLOGY / "tiny_go_2026_06.obo", ontology="GO",
                        licence="CC-BY-4.0")
    ts.annotate(conn, "key_event", "77", "process", "GO:0007050")
    before = conn.execute(
        "SELECT curie FROM entity_term WHERE entity_id='77'").fetchone()[0]
    obsolescence.report(conn, release=newer)
    after = conn.execute(
        "SELECT curie FROM entity_term WHERE entity_id='77'").fetchone()[0]
    assert before == after == "GO:0007050"


def test_reannotation_names_a_curator_and_refuses_without_a_replacement(annotated):
    conn = annotated.conn
    newer = load_subset(conn, ONTOLOGY / "tiny_go_2026_06.obo", ontology="GO",
                        licence="CC-BY-4.0")
    ts.annotate(conn, "key_event", "77", "process", "GO:0007050")
    ts.annotate(conn, "key_event", "55", "process", "GO:0006120")
    result = obsolescence.report(conn, release=newer)
    with_replacement = result["with_replacement"][0]
    without = result["without_replacement"][0]

    with pytest.raises(ValueError):
        obsolescence.reannotate(conn, with_replacement, curator_id="", release=newer)
    with pytest.raises(ValueError):
        obsolescence.reannotate(conn, without, curator_id="u-7", release=newer)

    moved = obsolescence.reannotate(conn, with_replacement, curator_id="u-7",
                                    release=newer)
    assert moved == {"from": "GO:0007050", "to": "GO:0008283",
                     "release": newer, "curator": "u-7", "at": moved["at"]}
    assert conn.execute(
        "SELECT curie FROM entity_term WHERE entity_id='77'").fetchone()[0] == "GO:0008283"
