"""Decisions QL-2, QL-4 and QL-5 (2026-12-16): locator and hash, stricter licence, quote key.

Offline. Databases are temporary files; nothing here touches live data.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from lxml import etree

from backend.assessment.source_stamp import sha256_normalised
from backend.export.source_licence import (
    EXPORT_QUOTE_MAX_CHARS, locator, release_quotes,
)
from backend.retrieval.licence import (
    Licence, restrict_metadata, restrict_pairs, stricter,
)
from backend.store import backfill
from tests.unit.test_source_licence import LONG_QUOTE, _record, _stmt, store  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
L = Licence


# ── QL-5 ─────────────────────────────────────────────────────────────────────

def test_a_bare_quote_key_is_cut_for_release():
    out = release_quotes({"findings": [{"quote": LONG_QUOTE}]})
    assert len(out["findings"][0]["quote"]) <= EXPORT_QUOTE_MAX_CHARS + 4


def test_a_quote_key_follows_the_licence_of_its_paper():
    meta = [{"pmcid": "PMC1", "licence": "CC BY"}, {"pmcid": "PMC2", "licence": "CC BY-NC"}]
    out = release_quotes({"a": {"pmcid": "PMC1", "quote": LONG_QUOTE},
                          "b": {"pmcid": "PMC2", "quote": LONG_QUOTE}}, meta)
    assert out["a"]["quote"] == LONG_QUOTE
    assert out["b"]["quote"] != LONG_QUOTE


def test_the_progress_log_no_longer_carries_a_model_quote():
    src = (ROOT / "backend/assessment/assessor.py").read_text(encoding="utf-8")
    assert "quote not found verbatim in {pmcid} §{para_idx}: {quote" not in src
    assert all("quote[:80]" not in line for line in src.splitlines()
               if "progress_cb(" in line)


# ── QL-2: locator and hash ───────────────────────────────────────────────────

def test_the_locator_carries_the_link_the_place_and_the_hash():
    s = _stmt()
    loc = locator(s.span)
    assert loc == {"pmcid": "PMC1", "europepmc_url": "https://europepmc.org/article/PMC/1",
                   "section": "body/sec[1]/p[1]", "paragraph": 0,
                   "offsets": f"5:{5 + len(LONG_QUOTE)}",
                   "quote_sha256": sha256_normalised(LONG_QUOTE)}
    assert locator(s.span.model_dump())["quote_sha256"] == loc["quote_sha256"]


def test_a_released_span_gains_the_hash_of_the_full_quote_before_it_is_cut():
    s = _stmt(licence=None)
    out = release_quotes(json.loads(s.model_dump_json()))["span"]
    assert out["verbatim_quote"] != LONG_QUOTE            # cut, licence UNKNOWN
    assert out["quote_sha256"] == sha256_normalised(LONG_QUOTE)
    assert out["europepmc_url"].endswith("/PMC/1")


def test_both_xml_builders_ship_the_locator():
    from backend.synthesis import aopwiki_xml, xml_builder
    s = _stmt()
    rec = _record([s])
    parent = etree.Element("x")
    xml_builder._build_vendor_specific(parent, rec)
    span, quote = parent.find(".//span"), parent.find(".//verbatim-quote")
    assert span.get("europepmc-url").endswith("/PMC/1")
    assert span.get("section-xpath") == "body/sec[1]/p[1]"
    assert quote.get("quote-sha256") == sha256_normalised(LONG_QUOTE)

    el = aopwiki_xml._ke_evaluation_block(
        type("R", (), {"id": "k", "ke_id": "ke", "version": 1,
                       "topic_results": {}, "statements": [s]})())
    span, quote = el.find(".//span"), el.find(".//verbatim-quote")
    assert span.get("section-xpath") == "body/sec[1]/p[1]" and span.get("para-idx") == "0"
    assert span.get("europepmc-url").endswith("/PMC/1")
    assert quote.get("quote-sha256") == sha256_normalised(LONG_QUOTE)


def test_the_bank_listing_carries_the_locator(store):  # noqa: F811
    s = _stmt()
    store.save_evaluation(_record([s]))
    row = store.list_bank_statements()[0]
    assert row["locator"]["quote_sha256"] == sha256_normalised(LONG_QUOTE)
    from backend.api import app as app_mod
    assert "locator" in app_mod._BANK_PUBLIC_FIELDS


def test_the_hash_backfill_is_dry_by_default_and_idempotent(store):  # noqa: F811
    s = _stmt()
    store.save_evaluation(_record([s]))
    for table in ("grounded_statements", "statement_bank"):
        assert store.conn.execute(
            f"SELECT quote_sha256 FROM {table}").fetchone() == (None,)
    dry = backfill.backfill_quote_hashes(store.conn)
    assert dry["grounded_statements"] == 1 and dry["statement_bank"] == 1
    assert store.conn.execute(
        "SELECT quote_sha256 FROM grounded_statements").fetchone() == (None,)
    backfill.backfill_quote_hashes(store.conn, apply=True)
    want = sha256_normalised(LONG_QUOTE)
    for table in ("grounded_statements", "statement_bank"):
        sha, offsets, payload = store.conn.execute(
            f"SELECT quote_sha256, quote_offsets, CAST(payload AS VARCHAR) FROM {table}"
        ).fetchone()
        assert sha == want and offsets == f"5:{5 + len(LONG_QUOTE)}"
        assert json.loads(payload)["quote_sha256"] == want
    again = backfill.backfill_quote_hashes(store.conn, apply=True)
    assert again["grounded_statements"] == 0 and again["statement_bank"] == 0
    assert store.get_statements("e1")[0].quote_sha256 == want


def test_verify_corpus_confirms_a_full_quote_at_its_offsets_against_the_hash():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "verify_corpus", ROOT / "scripts" / "verify_corpus.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from types import SimpleNamespace as NS
    para = "Intro.  " + LONG_QUOTE + "  Outro."
    paragraphs = [NS(paragraph_index=3, section_xpath="body/sec[1]", text=para)]
    start = para.index(LONG_QUOTE)
    offsets = f"{start}:{start + len(LONG_QUOTE)}"
    good = sha256_normalised(LONG_QUOTE)
    assert mod.verify_quote(paragraphs, 3, offsets, good)[0] == 0
    assert mod.verify_quote(paragraphs, 3, offsets, good, "body/sec[1]")[0] == 0
    assert mod.verify_quote(paragraphs, 3, f"{start}:{start + 20}", good)[0] == 1
    assert mod.verify_quote(paragraphs, 4, offsets, good)[0] == 2
    assert mod.verify_quote(paragraphs, 3, "nonsense", good)[0] == 2


# ── QL-4: the stricter licence ───────────────────────────────────────────────

def test_stricter_picks_the_more_restrictive_and_fails_closed():
    assert stricter(L.CC_BY, L.CC_BY_NC) is L.CC_BY_NC
    assert stricter(L.CC_BY_NC, L.CC_BY) is L.CC_BY_NC
    assert stricter(L.CC_BY, L.UNKNOWN) is L.UNKNOWN
    assert stricter(L.CC0, L.CC_BY) is L.CC_BY
    assert stricter(L.CC_BY, L.CC_BY) is L.CC_BY


def test_a_text_licence_stricter_than_the_metadata_is_the_one_stamped():
    meta = [{"pmcid": "PMC1", "licence": "CC BY", "licence_url": "u"},
            {"pmcid": "PMC2", "licence": "CC BY-NC"}]
    changed = restrict_metadata(meta, {"PMC1": L.CC_BY_NC, "PMC2": L.CC_BY})
    assert changed == 1
    assert meta[0]["licence"] == "CC BY-NC" and meta[0]["licence_url"] is None
    assert meta[1]["licence"] == "CC BY-NC"
    pairs = {"PMC1": (L.CC_BY, "u")}
    restrict_pairs(pairs, {"PMC1": L.CC_BY_NC_SA})
    assert pairs["PMC1"] == (L.CC_BY_NC_SA, None)


def _licence_world(store, metadata_licence):                     # noqa: F811
    s = _stmt()
    rec = _record([s])
    rec.articles_metadata = [{"pmcid": "PMC1", "licence": metadata_licence}]
    store.save_evaluation(rec)
    return s


def _content(store, s):                                          # noqa: F811
    """Everything about the three copies except the licence fields."""
    def strip(payload):
        data = json.loads(payload)
        for key in ("source_licence", "source_licence_url"):
            data.pop(key, None)
        for meta in data.get("articles_metadata", []):
            meta.pop("licence", None), meta.pop("licence_url", None)
        for st in data.get("statements", []):
            st.pop("source_licence", None), st.pop("source_licence_url", None)
        return data
    q = store.conn.execute
    return (
        strip(q("SELECT CAST(payload AS VARCHAR) FROM grounded_statements").fetchone()[0]),
        strip(q("SELECT CAST(payload AS VARCHAR) FROM statement_bank").fetchone()[0]),
        strip(q("SELECT CAST(payload AS VARCHAR) FROM evaluations").fetchone()[0]),
        q("SELECT claim, validation_status, CAST(created_at AS VARCHAR) "
          "FROM statement_bank").fetchone(),
        q("SELECT status FROM grounded_statements").fetchone(),
    )


def test_the_licence_backfill_is_dry_by_default_and_never_touches_content(store):  # noqa: F811
    s = _licence_world(store, "UNKNOWN")
    before = _content(store, s)
    calls = []

    def lookup(pmcids):
        calls.append(list(pmcids))
        return {"PMC1": (L.CC_BY, "https://creativecommons.org/licenses/by/4.0/")}

    dry = backfill.backfill_licences(store.conn, lookup=lookup)
    assert dry["applied"] is False and dry["grounded_statements"] == 1
    assert dry["by_licence"] == {"CC BY": 1}
    assert store.conn.execute(
        "SELECT source_licence FROM grounded_statements").fetchone() == ("UNKNOWN",)

    done = backfill.backfill_licences(store.conn, lookup=lookup, apply=True)
    assert done["grounded_statements"] == done["statement_bank"] == done["evaluations"] == 1
    assert calls == [["PMC1"], ["PMC1"]]       # one lookup per run, one call for all papers
    assert _content(store, s) == before
    for table in ("grounded_statements", "statement_bank"):
        assert store.conn.execute(
            f"SELECT source_licence, source_licence_url FROM {table}").fetchone() == (
            "CC BY", "https://creativecommons.org/licenses/by/4.0/")
        payload = json.loads(store.conn.execute(
            f"SELECT CAST(payload AS VARCHAR) FROM {table}").fetchone()[0])
        assert payload["source_licence"] == "CC BY"
    ev = json.loads(store.conn.execute("SELECT CAST(payload AS VARCHAR) FROM evaluations"
                                       ).fetchone()[0])
    assert ev["articles_metadata"][0]["licence"] == "CC BY"
    assert ev["statements"][0]["source_licence"] == "CC BY"
    assert store.conn.execute(
        "SELECT count(*) FROM admin_audit WHERE action='licence.backfill'").fetchone() == (1,)

    again = backfill.backfill_licences(store.conn, lookup=lookup, apply=True)
    assert again["papers_unknown"] == 0        # idempotent: nothing is UNKNOWN now


def test_the_backfill_stamps_the_stricter_of_lookup_and_recorded_licence(store):  # noqa: F811
    _licence_world(store, "CC BY-NC")
    report = backfill.backfill_licences(
        store.conn, lookup=lambda ids: {"PMC1": (L.CC_BY, None)}, apply=True)
    assert report["by_licence"] == {"CC BY-NC": 1}
    assert store.conn.execute(
        "SELECT source_licence FROM statement_bank").fetchone() == ("CC BY-NC",)


def test_a_paper_the_lookup_cannot_read_stays_unknown_and_is_not_written(store):  # noqa: F811
    _licence_world(store, "UNKNOWN")
    report = backfill.backfill_licences(
        store.conn, lookup=lambda ids: {"PMC1": (L.UNKNOWN, None)}, apply=True)
    assert report["papers_resolved"] == 0
    assert store.conn.execute("SELECT count(*) FROM admin_audit WHERE "
                              "action='licence.backfill'").fetchone() == (0,)


def test_the_script_defaults_to_a_dry_run_and_names_its_scope(store, capsys):  # noqa: F811
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "backfill_statements", ROOT / "scripts" / "backfill_statements.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _licence_world(store, "UNKNOWN")
    lookup = lambda ids: {"PMC1": (L.CC_BY, None)}                # noqa: E731
    assert mod.main(["licences"], store=store, lookup=lookup) == 2   # no scope named
    assert mod.main(["licences", "--evaluation-id", "e1"], store=store,
                    lookup=lookup) == 0
    assert "DRY RUN" in capsys.readouterr().out
    assert store.conn.execute(
        "SELECT source_licence FROM grounded_statements").fetchone() == ("UNKNOWN",)
    mod.main(["licences", "--evaluation-id", "e1", "--apply"], store=store, lookup=lookup)
    assert store.conn.execute(
        "SELECT source_licence FROM grounded_statements").fetchone() == ("CC BY",)
    assert mod.main(["hashes"], store=store) == 0
