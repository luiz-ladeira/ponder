"""Reviewer references: validation, the check route, override storage, reading at
reassessment, the strategy narrative and the job progress figures."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace as NS

import pytest

from backend.assessment import reviewer_refs as rr
from backend.job_progress import REASSESS_STAGES, JobProgress
from backend.models import EvaluationRecord, RatingOverride
from backend.models.evaluation import RetrievalSpec
from backend.models.xsd_types import ConfidenceLevel, KERStructure, KeyEventStructure
from tests.unit.test_route_policy import _seed, app_and_client  # noqa: F401  (fixture)


def _record(**kw) -> EvaluationRecord:
    def ke(i):
        return KeyEventStructure(id=i, title=f"KE {i}", short_name=i, description="")
    return EvaluationRecord(
        id="e1", ker_id="302", version=1, aop_wiki_snapshot_version="s",
        ker_structure=KERStructure(id="302", upstream_ke_id="up", downstream_ke_id="dn"),
        upstream_ke=ke("up"), downstream_ke=ke("dn"), **kw)


# ── validation ───────────────────────────────────────────────────────────────

def test_a_doi_is_cleaned_and_a_pmid_checked():
    assert rr.clean_reference({"type": "doi", "value": " https://doi.org/10.1000/ABC.1 "}) == {
        "type": "doi", "value": "10.1000/ABC.1"}
    assert rr.clean_reference({"type": "pmid", "value": "123456789"})["value"] == "123456789"
    for bad in ({"type": "doi", "value": "abc"}, {"type": "pmid", "value": "1234567890"},
                {"type": "pmid", "value": "12a"}, {"type": "pmcid", "value": "PMC1"}):
        with pytest.raises(ValueError):
            rr.clean_reference(bad)


def test_duplicates_ignore_case_and_more_than_twenty_are_refused():
    with pytest.raises(ValueError, match="twice"):
        rr.clean_references([{"type": "doi", "value": "10.1000/AB"},
                             {"type": "doi", "value": "https://doi.org/10.1000/ab"}])
    with pytest.raises(ValueError, match="At most 20"):
        rr.clean_references([{"type": "pmid", "value": str(i)} for i in range(1, 22)])
    assert len(rr.clean_references([{"type": "pmid", "value": str(i)} for i in range(1, 21)])) == 20


def test_check_reports_found_not_found_and_error(monkeypatch):
    meta = NS(apa7_citation=lambda: "Smith, J. (2020). T. J.")
    ref = {"type": "pmid", "value": "1"}
    monkeypatch.setattr(rr, "lookup", lambda r: meta)
    assert rr.check_reference(ref) == {"status": "found", "citation": "Smith, J. (2020). T. J."}
    monkeypatch.setattr(rr, "lookup", lambda r: None)
    assert rr.check_reference(ref)["status"] == "not_found"

    def boom(r):
        raise RuntimeError("down")
    monkeypatch.setattr(rr, "lookup", boom)
    assert rr.check_reference(ref) == {"status": "error", "citation": ""}


# ── the routes ───────────────────────────────────────────────────────────────

def test_override_needs_a_rationale_and_a_reference_and_stores_them(app_and_client):
    app, c = app_and_client
    _pr, tok = _seed(app, c)
    h = tok["full"]
    body = {"consideration_key": "overall", "rating": "High", "rationale": "Strong body of work"}
    assert c.post("/evaluation/e1/override", headers=h, json=body).status_code == 422
    assert c.post("/evaluation/e1/override", headers=h, json={
        **body, "rationale": " ", "references": [{"type": "pmid", "value": "1"}]}).status_code == 422
    assert c.post("/evaluation/e1/override", headers=h, json={
        **body, "references": [{"type": "doi", "value": "nope"}]}).status_code == 422
    ok = c.post("/evaluation/e1/override", headers=h, json={
        **body, "references": [{"type": "doi", "value": "https://doi.org/10.1000/x1"},
                               {"type": "pmid", "value": "42"}]})
    assert ok.status_code == 200, ok.text
    import backend.api.app as app_mod
    ov = app_mod._store.get_evaluation("e1").rating_overrides[0]
    assert [(r["type"], r["value"]) for r in ov.references] == [("doi", "10.1000/x1"), ("pmid", "42")]
    assert ov.references[0]["added_by"] == ov.overridden_by
    assert c.delete("/evaluation/e1/override/overall", headers=h).status_code == 200


def test_check_reference_route(app_and_client, monkeypatch):
    app, c = app_and_client
    _pr, tok = _seed(app, c)
    monkeypatch.setattr(rr, "lookup", lambda r: NS(apa7_citation=lambda: "Doe (2021). T."))
    r = c.post("/evaluation/override/check-reference", headers=tok["full"],
               json={"type": "pmid", "value": "7"})
    assert r.json() == {"status": "found", "citation": "Doe (2021). T."}
    assert c.post("/evaluation/override/check-reference", headers=tok["full"],
                  json={"type": "pmid", "value": "x"}).status_code == 422
    assert c.post("/evaluation/override/check-reference",
                  json={"type": "pmid", "value": "7"}).status_code == 401


def test_strategy_routes_follow_the_rights(app_and_client, monkeypatch):
    import backend.api.app as app_mod
    app, c = app_and_client
    _pr, tok = _seed(app, c)
    monkeypatch.setattr(app_mod, "search_articles", lambda *a, **k: ([], [], 17))
    assert c.get("/evaluation/e1/strategy", headers=tok["read_only"]).status_code == 200
    body = {"query": "androgen AND testis", "date_from": 2015, "date_to": 2025}
    assert c.post("/evaluation/e1/strategy/searches", headers=tok["curator"], json=body).status_code == 403
    r = c.post("/evaluation/e1/strategy/searches", headers=tok["full"], json=body)
    assert r.status_code == 200
    assert r.json()["searches"][0]["records_returned"] == 17
    assert r.json()["searches"][0]["source"] == "user"
    r = c.post("/evaluation/e1/strategy/references", headers=tok["full"],
               json={"references": [{"type": "pmid", "value": "5"}]})
    assert r.json()["added_by_reviewers"][-1]["value"] == "PMID 5"
    assert r.json()["added_by_reviewers"][-1]["who"] == "full"        # the name, not the id
    assert "1 complementary search and 1 reference were added by reviewers." in r.json()["narrative"]
    dup = c.post("/evaluation/e1/strategy/references", headers=tok["full"],
                 json={"references": [{"type": "pmid", "value": "5"}]})
    assert dup.status_code == 422


# ── reading the references at reassessment ───────────────────────────────────

def _meta(pmcid="PMC123"):
    return NS(pmcid=pmcid, pmid="9", title="T", authors=["Doe J"], journal="J", year="2021",
              doi="10.1/x", abstract="An abstract.", pub_types=[],
              licence=NS(value="cc_by"), licence_url="",
              apa7_citation=lambda: "Doe, J. (2021). T. J.")


def _overridden() -> EvaluationRecord:
    rec = _record()
    rec.rating_overrides.append(RatingOverride(
        consideration_key="overall", rating=ConfidenceLevel.HIGH, rationale="Mechanism is settled",
        overridden_by="u1", timestamp=datetime(2026, 12, 1, tzinfo=timezone.utc),
        references=[{"type": "doi", "value": "10.1/x", "added_by": "u1", "added_at": "2026-12-01"},
                    {"type": "pmid", "value": "77", "added_by": "u1", "added_at": "2026-12-01"}]))
    return rec


def test_references_are_read_and_marked_full_text_or_metadata_only(monkeypatch):
    rec = _overridden()
    monkeypatch.setattr(rr, "lookup", lambda ref: _meta() if ref["type"] == "doi" else None)
    fetched = []

    async def fetch(meta):
        fetched.append(meta.pmcid)
        return True
    seen = []
    rows = asyncio.run(rr.read_reviewer_references(rec, fetch, units=lambda d, t: seen.append((d, t))))
    assert fetched == ["PMC123"]
    assert [r["access"] for r in rows] == [rr.FULL_TEXT, rr.METADATA_ONLY]
    assert seen == [(1, 2), (2, 2)]
    assert rec.articles_metadata[0]["pmcid"] == "PMC123"      # joins the evidence set
    line = rr.prompt_lines(rec)[0]
    assert ("reviewer-supplied reference supporting an override to High, "
            "rationale: Mechanism is settled") in line
    assert "[full text]" in line and "Doe, J. (2021)" in line


def test_a_failed_full_text_stays_metadata_only(monkeypatch):
    rec = _overridden()
    monkeypatch.setattr(rr, "lookup", lambda ref: _meta())

    async def fetch(meta):
        return False
    rows = asyncio.run(rr.read_reviewer_references(rec, fetch))
    assert {r["access"] for r in rows} == {rr.METADATA_ONLY}


def test_the_prompt_block_carries_the_reference_lines(monkeypatch):
    from backend.annotators import context as actx
    rec = _overridden()
    monkeypatch.setattr(rr, "lookup", lambda ref: _meta())

    async def fetch(meta):
        return True
    asyncio.run(rr.read_reviewer_references(rec, fetch))
    block, _ = actx.build(None, rec, [])
    assert "reviewer-supplied reference supporting an override to High" in block


# ── the strategy narrative ───────────────────────────────────────────────────

def _spec(source="epmc-search", hits=120):
    return RetrievalSpec(source=source, issued_query="q", date_filter_absolute="FIRST_PDATE:[2011 TO 2026]",
                         epmc_total_hit_count=hits,
                         retrieved_at=datetime(2026, 12, 1, tzinfo=timezone.utc))


def test_the_narrative_uses_only_the_numbers_the_record_holds():
    from backend.synthesis.evidence_strategy import narrative
    assert narrative(_record()) == ""
    rec = _record(prisma_counts={"identified": 120, "after_date_oa_filter": 80, "fulltext_retrieved": 30},
                  retrieval_specs=[_spec(), _spec("epmc-counter", 9)])
    text = narrative(rec)
    assert text.startswith("Literature was searched in Europe PMC (open-access full text, 2011 to 2026) "
                           "with 1 query covering KE up and KE dn.")
    assert ("120 records were identified, 80 records remained after the date and open-access filters, "
            "and 30 full texts were read.") in text
    assert "A counter-evidence search ran separately and returned 9 records." in text
    assert "statements were extracted" not in text and "reviewers" not in text


def test_the_narrative_follows_reviewer_additions():
    from backend.synthesis.evidence_strategy import narrative, strategy_payload
    rec = _record(prisma_counts={"identified": 5})
    rec.complementary_searches.append({"query": "x", "added_by": "u1", "added_at": "2026-12-02T10:00:00"})
    rec.added_references.append({"type": "pmid", "value": "5", "added_by": "u1", "added_at": "2026-12-02"})
    assert narrative(rec).endswith("1 complementary search and 1 reference were added by reviewers.")
    kinds = [r["kind"] for r in strategy_payload(rec)["added_by_reviewers"]]
    assert kinds == ["search", "reference"]


def test_the_report_opens_the_section_with_the_narrative_and_lists_additions():
    from backend.models.evaluation import TopicResult
    from backend.synthesis.report import _topic_body_md
    rec = _record(prisma_counts={"identified": 5})
    rec.added_references.append({"type": "pmid", "value": "5", "added_by": "u1", "added_at": "2026-12-02"})
    t = TopicResult(topic_key="evidence_strategy", kind="prose", narrative="- Search terms: a")
    lines = _topic_body_md(rec, "evidence_strategy", t)
    first = next(i for i, x in enumerate(lines) if x.startswith("Literature was searched"))
    assert first < lines.index("- Search terms: a")
    assert "**Added by reviewers**" in lines and "u1" not in " ".join(lines)


# ── progress ─────────────────────────────────────────────────────────────────

class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_progress_is_null_until_a_stage_starts_and_weighted_after():
    clock = Clock()
    p = JobProgress(REASSESS_STAGES, clock)
    assert p.snapshot() == {"percent": None, "stage": None, "eta_seconds": None}
    p.step("load")
    assert p.snapshot()["percent"] == 0
    p.step("load", "done")
    p.step("references")
    snap = p.snapshot()
    assert snap["percent"] == 3 and snap["stage"] == "Reading reviewer-supplied references"
    p.units(1, 4)
    assert p.snapshot()["percent"] == 6          # 3 + 12 * 1/4 (of a total weight of 100)
    p.step("references", "done")
    p.step("ratings")
    assert p.snapshot()["percent"] == 15          # skipped and finished stages count in full
    p.step("done", "done")
    assert p.snapshot() == {"percent": 100, "stage": "Done", "eta_seconds": None}


def test_eta_needs_two_finished_units_and_comes_from_the_observed_rate():
    clock = Clock()
    p = JobProgress(REASSESS_STAGES, clock)
    p.step("references")
    clock.now = 10
    p.units(1, 4)
    assert p.snapshot()["eta_seconds"] is None            # one unit is not a rate
    clock.now = 20
    p.units(2, 4)
    snap = p.snapshot()
    # 3% before, 6% gained in 20 s: 91% still to go at 0.3 %/s
    assert snap["percent"] == 9 and snap["eta_seconds"] == 303


def test_the_jobs_payload_carries_the_progress_figures(app_and_client):
    import backend.api.app as app_mod
    job = {"status": "running", "progress": [], "evaluation_id": "e1", "error": None,
           "cancelled": False, "tracker": JobProgress(REASSESS_STAGES)}
    view = app_mod._job_view(job)
    assert (view["percent"], view["stage"], view["eta_seconds"]) == (None, None, None)
    assert "tracker" not in view
    job["tracker"].step("save")
    assert app_mod._job_view(job)["percent"] == 95
