"""Source licence on statements and release quotes (PLAN_fulltext_cache, step 7c).

Offline: Europe PMC is faked, no network is touched.
"""

from __future__ import annotations

import ast
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

from backend.assessment.source_stamp import sha256_normalised, stamp_statement
from backend.export.source_licence import (
    EXPORT_QUOTE_MAX_CHARS, for_source_paper, quote_for_release, release_quotes,
)
from backend.models import (
    EvaluationRecord, GroundedStatement, KERDetailLevel, KERStructure,
    KeyEventStructure, PassageSpan,
)
from backend.retrieval import epmc as epmc_mod
from backend.retrieval.epmc import DigestChanged, EpmcClient
from backend.retrieval.licence import (
    ALLOWED_FOR_VERBATIM_RELEASE, Licence, LicenceRefused,
)
from backend.store import CausalityStore
from backend.store.digest import jats_digest

L = Licence
ROOT = Path(__file__).resolve().parents[2]

# Four sentences, well over the cap in total, each under it.
_SENTENCES = [
    "Exposure increased receptor occupancy by forty percent in every treated cohort.",
    "Downstream signalling followed within two hours of the first dose in all animals.",
    "The effect was abolished by pre-treatment with the antagonist at a tenfold lower dose.",
    "No change was seen in vehicle controls at any time point examined in this study.",
]
LONG_QUOTE = " ".join(_SENTENCES)


# ── quote_for_release ────────────────────────────────────────────────────────

@pytest.mark.parametrize("lic", sorted(ALLOWED_FOR_VERBATIM_RELEASE, key=str))
def test_an_open_enough_licence_releases_the_full_quote(lic):
    assert len(LONG_QUOTE) > EXPORT_QUOTE_MAX_CHARS
    assert quote_for_release(LONG_QUOTE, lic) == LONG_QUOTE


@pytest.mark.parametrize("lic", [
    L.CC_BY_SA, L.CC_BY_NC, L.CC_BY_NC_SA, L.CC_BY_ND, L.CC_BY_NC_ND, L.OTHER_OA,
    L.UNKNOWN, None, "not a licence",
])
def test_every_other_or_unknown_licence_cuts_at_a_sentence_boundary(lic):
    out = quote_for_release(LONG_QUOTE, lic)
    assert len(out) <= EXPORT_QUOTE_MAX_CHARS + len(" […]")
    assert out.endswith(" […]")
    kept = out[: -len(" […]")]
    assert kept.endswith(".") and LONG_QUOTE.startswith(kept)
    # the cut falls between sentences, not inside one
    assert kept in {" ".join(_SENTENCES[:n]) for n in (1, 2, 3)}


def test_a_short_quote_is_never_changed_and_a_long_single_sentence_is_cut_at_a_word():
    assert quote_for_release("A short one.", L.UNKNOWN) == "A short one."
    one = "word " * 100
    out = quote_for_release(one, L.CC_BY_NC)
    assert out.endswith(" […]") and len(out) <= EXPORT_QUOTE_MAX_CHARS + 4
    assert out[: -len(" […]")].split() == ["word"] * len(out[: -len(" […]")].split())


def test_the_licence_may_be_given_as_its_string_value():
    assert quote_for_release(LONG_QUOTE, "CC BY") == LONG_QUOTE
    assert quote_for_release(LONG_QUOTE, "CC BY-NC") != LONG_QUOTE


# ── release_quotes (stored JSON) ─────────────────────────────────────────────

def _payload(licence=None):
    d = {"id": "s1", "span": {"pmcid": "PMC1", "verbatim_quote": LONG_QUOTE,
                              "model_quote": LONG_QUOTE}}
    if licence:
        d["source_licence"] = licence
    return d


def test_release_quotes_follows_the_statement_licence_and_cuts_model_quote_too():
    kept = release_quotes(_payload("CC BY"))
    assert kept["span"]["verbatim_quote"] == LONG_QUOTE
    cut = release_quotes(_payload("CC BY-NC"))
    assert cut["span"]["verbatim_quote"] != LONG_QUOTE
    assert cut["span"]["model_quote"] != LONG_QUOTE
    assert release_quotes(_payload())["span"]["verbatim_quote"] != LONG_QUOTE  # legacy row


def test_release_quotes_reads_a_study_span_licence_from_the_article_metadata():
    record = {"articles_metadata": [{"pmcid": "PMC1", "licence": "CC BY"},
                                    {"pmcid": "PMC2", "licence": "CC BY-NC"}],
              "study_records": [
                  {"up_dose_span": {"pmcid": "PMC1", "verbatim_quote": LONG_QUOTE}},
                  {"up_dose_span": {"pmcid": "PMC2", "verbatim_quote": LONG_QUOTE}},
                  {"up_dose_span": {"pmcid": "PMC3", "verbatim_quote": LONG_QUOTE}}]}
    out = release_quotes(record, record["articles_metadata"])
    quotes = [r["up_dose_span"]["verbatim_quote"] for r in out["study_records"]]
    assert quotes[0] == LONG_QUOTE and quotes[1] != LONG_QUOTE and quotes[2] != LONG_QUOTE
    assert record["study_records"][1]["up_dose_span"]["verbatim_quote"] == LONG_QUOTE  # input untouched


# ── for_source_paper ─────────────────────────────────────────────────────────

def test_for_source_paper_labels():
    meta = [{"pmcid": "PMC1", "licence": "CC BY", "licence_url": "https://x.example/by"},
            {"pmcid": "PMC2", "licence": "CC BY-SA"},
            {"pmcid": "PMC3"}]
    assert for_source_paper("PMC1", meta).label == "licence CC BY, https://x.example/by"
    assert "share-alike" in for_source_paper("PMC2", meta).label
    for missing in ("PMC3", "PMC404"):
        assert for_source_paper(missing, meta).label == (
            "licence not established, do not redistribute the quote")
    assert for_source_paper("PMC1", None).licence is L.UNKNOWN


# ── stamping ─────────────────────────────────────────────────────────────────

def _stmt(licence=None, quote=LONG_QUOTE, eval_id="e1") -> GroundedStatement:
    return GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id=eval_id, consideration_key="empirical_support",
        claim="a claim",
        span=PassageSpan(pmcid="PMC1", section_xpath="body/sec[1]/p[1]", paragraph_index=0,
                         char_start=5, char_end=5 + len(quote), verbatim_quote=quote),
        supports=True)


def test_stamp_writes_licence_and_the_triple_and_keeps_no_text():
    s = _stmt()
    assert s.source_licence == "UNKNOWN" and s.quote_sha256 is None
    para = "Intro.  " + LONG_QUOTE + "  Outro."
    stamp_statement(s, licence=L.CC_BY_NC, licence_url="https://x.example/nc", paragraph_text=para)
    assert s.source_licence == "CC BY-NC" and s.source_licence_url == "https://x.example/nc"
    assert isinstance(s.licence_checked_at, datetime)
    assert s.quote_sha256 == sha256_normalised(LONG_QUOTE)
    assert s.context_sha256 == sha256_normalised("Intro. " + LONG_QUOTE + " Outro.")
    assert s.quote_offsets == f"5:{5 + len(LONG_QUOTE)}"


def test_an_unrecognised_licence_stamps_unknown():
    s = _stmt()
    stamp_statement(s, licence=None, licence_url=None, paragraph_text="p")
    assert s.source_licence == "UNKNOWN"


# ── storage and migration 32 ─────────────────────────────────────────────────

@pytest.fixture()
def store(tmp_path):
    s = CausalityStore(str(tmp_path / "lic.duckdb"))
    yield s
    s.close()


def _record(statements):
    rec = EvaluationRecord(
        id="e1", ker_id="100", version=1, aop_wiki_snapshot_version="t",
        ker_structure=KERStructure(id="ker100", upstream_ke_id="ke1", downstream_ke_id="ke2",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="ke1", title="up", short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="ke2", title="down", short_name="d", description=""),
        statements=statements)
    rec.articles_metadata = [{"pmcid": "PMC1", "licence": "CC BY-NC", "pmid": "9"}]
    return rec


def test_both_statement_tables_carry_the_licence_columns(store):
    s = _stmt()
    stamp_statement(s, licence=L.CC_BY_NC, licence_url=None, paragraph_text="para " + LONG_QUOTE)
    store.save_evaluation(_record([s]))
    row = store.conn.execute(
        "SELECT source_licence, quote_sha256, context_sha256, quote_offsets "
        "FROM grounded_statements WHERE id=?", [s.id]).fetchone()
    assert row == ("CC BY-NC", s.quote_sha256, s.context_sha256, s.quote_offsets)
    bank = store.conn.execute(
        "SELECT source_licence, quote_sha256 FROM statement_bank WHERE statement_id=?",
        [s.id]).fetchone()
    assert bank == ("CC BY-NC", s.quote_sha256)
    listed = store.list_bank_statements()
    assert listed[0]["source_licence"] == "CC BY-NC"
    assert listed[0]["quote"] == LONG_QUOTE      # the stored quote, for members


def test_migration_32_backfills_existing_rows_as_unknown(store):
    from backend.store.db import _m032_statement_licence
    s = _stmt()
    store.save_evaluation(_record([s]))
    for table, key in (("grounded_statements", "id"), ("statement_bank", "statement_id")):
        store.conn.execute(f"UPDATE {table} SET source_licence = NULL")
        _m032_statement_licence(store.conn)          # idempotent
        assert store.conn.execute(
            f"SELECT source_licence FROM {table} WHERE {key}=?", [s.id]).fetchone() == ("UNKNOWN",)
    assert store.list_bank_statements()[0]["source_licence"] == "UNKNOWN"


# ── release surfaces ─────────────────────────────────────────────────────────

def test_the_xml_export_cuts_a_quote_unless_the_licence_allows_it():
    from backend.synthesis.xml_builder import _build_vendor_specific
    from lxml import etree
    rows = {}
    for lic in ("CC BY", "CC BY-NC", "UNKNOWN"):
        s = _stmt()
        s.source_licence = lic
        rec = _record([s])
        parent = etree.Element("x")
        _build_vendor_specific(parent, rec)
        el = parent.find(".//verbatim-quote")
        rows[lic] = el.text
        assert el.get("source-licence") == lic
    assert rows["CC BY"] == LONG_QUOTE
    assert rows["CC BY-NC"] != LONG_QUOTE and rows["UNKNOWN"] != LONG_QUOTE


def test_the_release_export_cuts_stored_payloads(store):
    open_, closed = _stmt(), _stmt()
    open_.source_licence, closed.source_licence = "CC BY", "CC BY-NC"
    store.save_evaluation(_record([open_, closed]))
    from backend.export import release
    payloads = [json.loads(p) for (p,) in store.conn.execute(
        "SELECT CAST(payload AS VARCHAR) FROM grounded_statements").fetchall()]
    out = {p["id"]: release.release_quotes(p)["span"]["verbatim_quote"] for p in payloads}
    assert out[open_.id] == LONG_QUOTE and out[closed.id] != LONG_QUOTE


def test_a_non_member_bank_projection_cuts_and_a_member_keeps_the_stored_quote(store, monkeypatch):
    from backend.api import app as app_mod
    monkeypatch.setattr(app_mod, "_store", store)
    s = _stmt()
    s.source_licence = "CC BY-NC"
    store.save_evaluation(_record([s]))
    row = store.list_bank_statements()[0]
    member = app_mod._bank_projection(dict(row), member=True)
    other = app_mod._bank_projection(dict(row), member=False)
    assert member["quote"] == LONG_QUOTE and member["source_licence"] == "CC BY-NC"
    assert other["quote"] != LONG_QUOTE and other["source_licence"] == "CC BY-NC"


def test_every_module_that_writes_a_quote_goes_through_the_release_function():
    """Inventory guard: a release module that reads ``verbatim_quote`` must also
    call ``quote_for_release`` or ``release_quotes``."""
    for path in ("backend/synthesis/xml_builder.py", "backend/synthesis/aopwiki_xml.py",
                 "backend/synthesis/aop_tables.py", "backend/export/release.py"):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert "quote_for_release" in text or "release_quotes" in text, path
        # no other direct assignment of the raw quote into an output
        for node in ast.walk(ast.parse(text)):
            if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Attribute)
                    and node.value.attr == "verbatim_quote"):
                pytest.fail(f"{path}:{node.lineno} copies the raw verbatim_quote")


def test_the_markdown_report_prints_the_licence_beside_each_reference():
    from backend.synthesis.report import render_report
    s = _stmt()
    s.source_licence = "CC BY-NC"
    rec = _record([s])
    rec.articles_metadata = [{"pmcid": "PMC1", "apa7": "Author A. (2020). Title.",
                              "licence": "CC BY-NC"}]
    assert "Author A. (2020). Title." in render_report(rec)
    assert "[licence CC BY-NC]" in render_report(rec)
    rec.articles_metadata = [{"pmcid": "PMC1", "apa7": "Author A. (2020). Title."}]
    assert "licence not established, do not redistribute the quote" in render_report(rec)


# ── replay: refetch through the gate, never a cache ──────────────────────────

_JATS = ('<article xmlns:xlink="http://www.w3.org/1999/xlink"><front><article-meta>'
         '<permissions><license xlink:href="https://creativecommons.org/licenses/by/4.0/">'
         '<license-p>CC BY</license-p></license></permissions></article-meta></front>'
         '<body><p>{}</p></body></article>')


class _Stream:
    def __init__(self, body: bytes):
        self.body, self.status_code, self.encoding = body, 200, "utf-8"

    def __enter__(self): return self
    def __exit__(self, *a): return False
    def raise_for_status(self): pass
    def iter_bytes(self): yield self.body


def _client(monkeypatch, text: str, urls: list, cache=None) -> EpmcClient:
    class _Http:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def stream(self, method, url):
            urls.append(url)
            return _Stream(text.encode())
    monkeypatch.setattr(epmc_mod.httpx, "Client", _Http)
    client = EpmcClient(cache=cache)
    monkeypatch.setattr(client, "_throttle", lambda: None)
    client._licences["PMC1"] = L.CC_BY
    return client


class _PoisonedCache:
    """A replay must never read this."""
    def get(self, *a, **k): raise AssertionError("replay read a cache")
    def put(self, *a, **k): return None


def test_replay_refetches_instead_of_reading_the_cache(monkeypatch):
    monkeypatch.setenv("PONDER_REPLAY", "1")
    urls: list[str] = []
    body = _JATS.format("one")
    client = _client(monkeypatch, body, urls, cache=_PoisonedCache())
    assert client.fetch_fulltext_xml("PMC1") == body
    assert len(urls) == 1


def test_a_pinned_digest_that_matches_returns_the_body(monkeypatch):
    urls: list[str] = []
    body = _JATS.format("one")
    client = _client(monkeypatch, body, urls, cache=_PoisonedCache())
    assert client.fetch_fulltext_xml("PMC1", pinned_sha=jats_digest(body)) == body


def test_a_changed_digest_gives_a_named_state(monkeypatch):
    urls: list[str] = []
    client = _client(monkeypatch, _JATS.format("two"), urls)
    with pytest.raises(DigestChanged) as exc:
        client.fetch_fulltext_xml("PMC1", pinned_sha=jats_digest(_JATS.format("one")))
    assert exc.value.status == "digest_changed"


def test_a_refused_paper_is_not_refetched_on_replay(monkeypatch):
    monkeypatch.setenv("PONDER_REPLAY", "1")
    urls: list[str] = []
    client = _client(monkeypatch, _JATS.format("one"), urls)
    client._licences["PMC1"] = L.CC_BY_NC_ND
    with pytest.raises(LicenceRefused) as exc:
        client.fetch_fulltext_xml("PMC1", pinned_sha="a" * 64)
    assert exc.value.status == "not_open_licence" and urls == []


# ── grounding diagnostics ────────────────────────────────────────────────────

def test_grounding_dump_is_off_unless_asked_and_holds_no_article_text(monkeypatch, tmp_path):
    from backend.assessment import grounding_diagnostics as gd
    secret = "the article sentence that must never reach a file"
    d = gd.GroundingDiagnosticsSession("e1")
    d.log_passage("PMC1", secret)
    d.log_validation_step("quote_found", False, f"Quote not found: '{secret}'",
                          expected=secret, actual=secret)
    d.log_final_decision(False, f"Quote not found: '{secret}'", {"quote": secret})
    d.log_gemini_response(secret)
    monkeypatch.delenv("PONDER_GROUNDING_DEBUG", raising=False)
    assert d.save() == ""
    monkeypatch.setenv("PONDER_GROUNDING_DEBUG", "1")
    monkeypatch.setattr(gd, "debug_dir", lambda: tmp_path / "dump")
    path = Path(d.save())
    assert (tmp_path / "dump").stat().st_mode & 0o777 == 0o700
    text = path.read_text(encoding="utf-8")
    assert secret not in text and "sha256" in text
    assert d.summary()["rejected"] == 1


def test_a_parse_failure_logs_the_class_not_its_text(caplog):
    from backend.retrieval.jats import JatsChunker
    with caplog.at_level("WARNING"):
        JatsChunker().chunk("PMC1", "<article><p>SECRET-FRAGMENT <b></p></article>")
    assert "SECRET-FRAGMENT" not in caplog.text
    assert "XMLSyntaxError" in caplog.text
