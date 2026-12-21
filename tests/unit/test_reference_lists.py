"""Reference lists: used papers only, in APA order, with the unused ones kept apart."""

from __future__ import annotations

import io
import zipfile

from backend.assessment import apa
from backend.assessment.reference_lists import attach_references, listed_references
from backend.assessment.reference_use import partition_references
from backend.models.aop import AopEvaluationRecord
from backend.models.evaluation import StatementStatus, TopicResult
from backend.synthesis.aop_page import build_aop_page_html, render_aop_report
from backend.synthesis.aopwiki_page import build_aopwiki_page_html
from backend.synthesis.report import render_report
from backend.synthesis.session_log import render_ker_log, render_progress_log
from backend.synthesis.workspace_export import readme_text, workspace_zip
from tests.unit.test_aop_assessment_view import _child
from tests.unit.test_reference_use import _stmt

META = {
    "PMC1": {"pmcid": "PMC1", "authors": ["Smith J"], "year": 2019, "title": "Used paper one",
             "journal": "J Tox", "volume": "4", "issue": "2", "pages": "1-9"},
    "PMC2": {"pmcid": "PMC2", "authors": ["Jones K", "Lee M"], "year": 2020,
             "title": "Rejected paper"},
    "PMC3": {"pmcid": "PMC3", "authors": ["Adams B"], "year": 2021, "title": "Used paper two"},
}


def _ker(eval_id, ker_id, used: dict[str, str], rejected: dict[str, str] | None = None):
    """A relationship whose topic cites one live statement per ``used`` paper."""
    rec = _child(eval_id, ker_id, None, None)
    stmts = [_stmt(sid, p) for sid, p in used.items()]
    stmts += [_stmt(sid, p, status=StatementStatus.REJECTED) for sid, p in (rejected or {}).items()]
    rec.statements = stmts
    rec.articles_metadata = [META[p] for p in {*used.values(), *(rejected or {}).values()}]
    rec.topic_results = {"x": TopicResult(
        topic_key="x", kind="prose", supporting_statement_ids=list(used) + list(rejected or {}))}
    return rec


def test_a_list_holds_no_paper_whose_statements_were_all_rejected():
    rec = _ker("e1", "1", {"s1": "PMC1"}, {"s2": "PMC2"})
    part = partition_references("ker", rec)
    texts = [r.text for r in listed_references(part, rec.articles_metadata)]
    assert len(texts) == 1 and texts[0].startswith("Smith, J. (2019).")
    assert [u.pmcid for u in part.unused] == ["PMC2"]
    assert part.unused[0].reason == "statements_rejected_by_reviewer"


def test_the_list_is_in_apa_order():
    rec = _ker("e1", "1", {"s1": "PMC1", "s3": "PMC3"})
    texts = [r.text for r in listed_references(partition_references("ker", rec),
                                               rec.articles_metadata)]
    assert [t.split(",")[0] for t in texts] == ["Adams", "Smith"]


def test_the_unused_section_is_in_the_report_the_page_and_the_log():
    rec = _ker("e1", "1", {"s1": "PMC1"}, {"s2": "PMC2"})
    md = render_report(rec)
    html = build_aopwiki_page_html(rec)
    log = render_ker_log(rec, rec.statements)
    for text in (md, html):
        assert "References not used" in text
        assert "Rejected paper" in text
        assert "rejected by a reviewer" in text
    assert md.index("References not used") < md.index("About this Ponder draft")
    assert "REFERENCES NOT USED" in log and "PMC2" in log and "rejected by a reviewer" in log
    assert "every paper this run read produced at least one statement" not in log
    assert "Jones" not in md.split("\n## References")[1].split("References not used")[0]


def test_the_aop_list_is_the_union_of_the_childrens_used_lists():
    a = _ker("e1", "1", {"s1": "PMC1"}, {"s2": "PMC2"})
    b = _ker("e2", "2", {"s3": "PMC3"})
    aop = AopEvaluationRecord(id="AE-1", aop_id="42", title="T")
    children = {"1": a, "2": b}
    part = partition_references("aop", aop, list(children.values()))
    assert {u.pmcid for u in part.used} == {"PMC1", "PMC3"}
    md = render_aop_report(aop, children)
    refs = md.split("\n## References")[1].split("## Appendix 1")[0]
    assert "Smith, J. (2019)" in refs and "Adams, B. (2021)" in refs
    assert refs.index("Adams") < refs.index("Smith")
    assert "References not used" in refs and "Rejected paper" in refs
    assert "Rejected paper" in build_aop_page_html(aop, children)
    assert "Rejected paper" in render_progress_log("AOP", "AOP 42", aop, children)


def test_year_letters_are_shared_over_the_union():
    one = {"pmcid": "PMC8", "authors": ["Smith J"], "year": 2020, "title": "Alpha"}
    two = {"pmcid": "PMC9", "authors": ["Smith J"], "year": 2020, "title": "Beta"}
    a = _ker("e1", "1", {"s1": "PMC1"})
    a.articles_metadata = [one]
    a.statements = [_stmt("s1", "PMC8")]
    a.topic_results["x"].supporting_statement_ids = ["s1"]
    b = _ker("e2", "2", {"s3": "PMC3"})
    b.articles_metadata = [two]
    b.statements = [_stmt("s3", "PMC9")]
    b.topic_results["x"].supporting_statement_ids = ["s3"]
    aop = AopEvaluationRecord(id="AE-1", aop_id="42", title="T")
    refs = render_aop_report(aop, {"1": a, "2": b})
    assert "Smith, J. (2020a). Alpha" in refs and "Smith, J. (2020b). Beta" in refs
    assert apa.year_suffixes([one, two]) == {"PMC8": "a", "PMC9": "b"}


def test_the_payload_carries_apa_and_the_used_unused_split():
    rec = _ker("e1", "1", {"s1": "PMC1"}, {"s2": "PMC2"})
    data = attach_references({"articles_metadata": [dict(m) for m in rec.articles_metadata]},
                             "ker", rec)
    row = next(m for m in data["articles_metadata"] if m["pmcid"] == "PMC1")
    assert set(row["apa"]) == {"in_text", "in_text_narrative", "reference", "reference_html"}
    assert row["apa"]["in_text"] == "Smith, 2019"
    used, unused = data["references"]["used"], data["references"]["unused"]
    assert [u["pmcid"] for u in used] == ["PMC1"] and used[0]["via"] == "statement_cited"
    assert used[0]["apa"]["in_text_narrative"] == "Smith (2019)"
    assert unused[0]["pmcid"] == "PMC2" and unused[0]["label"] and unused[0]["reason"]


def test_the_readme_names_the_unused_list():
    assert "References not used" in readme_text("ker", "KER 1", has_pdf=False)


def test_the_zip_log_and_report_both_carry_the_unused_list():
    aop = AopEvaluationRecord(id="AE-1", aop_id="42", title="T")
    children = {"1": _ker("e1", "1", {"s1": "PMC1"}, {"s2": "PMC2"})}
    z = zipfile.ZipFile(io.BytesIO(workspace_zip("aop", aop, children=children)))
    assert "References not used" in z.read("report.txt").decode()
    assert "REFERENCES NOT USED" in z.read("log.txt").decode()


def test_the_guard_accepts_the_apa_forms():
    from backend.assessment.citation_guard import allowed_citations, find_ungrounded

    allowed = allowed_citations(
        "- (Smith & Jones, 2020; in vivo) [PMC1] x\n- (Adams et al., 2021; review) [PMC2] y")
    ok = ("Seen in (Smith & Jones, 2020), (Adams et al., 2021) and Adams et al. (2021); "
          "Smith and Jones (2020) agree.")
    assert find_ungrounded(ok, allowed) == []
    bad = find_ungrounded("Shown by (Brown et al., 2018) and Green (2017).", allowed)
    assert {v.surname for v in bad} == {"Brown", "Green"}


def test_the_anchor_resolver_reads_two_author_and_lettered_citations():
    from backend.assessment.evidence_anchors import _author_year_variants

    two = {"pmcid": "PMC1", "authors": ["Smith J", "Jones K"], "year": 2020, "_suffix": "b"}
    v = _author_year_variants(two, "PMC1")
    assert "smith jones|2020b" in v and "smith|2020b" in v and "smith|2020" not in v


def test_unused_titles_print_without_markup():
    from backend.assessment.reference_lists import unused_html
    from backend.assessment.reference_use import RefPartition, UnusedRef, unused_lines
    part = RefPartition(used=[], unused=[UnusedRef(
        pmcid="PMC1", reason="no_statement_extracted", title="ACNP 61<sup>st</sup> Annual Meeting")])
    assert "ACNP 61st Annual Meeting" in unused_lines(part)[0]
    assert "<sup>" not in unused_lines(part)[0] and "&lt;sup" not in unused_html(part)


# ── payload order, year letters, labels, methodology references ──────────────

def _two_zhu_ker(used_ids):
    meta = {"PMC8": {"pmcid": "PMC8", "authors": ["Zhu A"], "year": 2026, "title": "Alpha"},
            "PMC9": {"pmcid": "PMC9", "authors": ["Zhu A"], "year": 2026, "title": "Beta"},
            "PMC7": {"pmcid": "PMC7", "authors": ["Kang B"], "year": 2025,
                     "title": "Colon &lt;i&gt;C. difficile&lt;/i&gt;"}}
    rec = _child("e", "5", None, None)
    rec.statements = [_stmt(f"s{p}", p) for p in used_ids] + [_stmt("sx", "PMC9" if "PMC9" not in used_ids else "PMC8")]
    rec.articles_metadata = list(meta.values())
    rec.topic_results = {"x": TopicResult(topic_key="x", kind="prose",
                                          supporting_statement_ids=[f"s{p}" for p in used_ids])}
    return rec


def test_used_payload_is_in_apa_order_and_letters_follow_the_used_set():
    rec = _two_zhu_ker(["PMC8", "PMC7"])
    data = attach_references(rec.model_dump(), "ker", rec)
    used = data["references"]["used"]
    assert [u["pmcid"] for u in used] == ["PMC7", "PMC8"]
    assert used[1]["apa"]["in_text"] == "Zhu, 2026"            # PMC9 is not used: no letter
    assert "2026a" not in used[1]["apa"]["reference"]
    assert "&lt;" not in used[0]["apa"]["reference"] and "<i>" not in used[0]["apa"]["reference"]
    unused = data["references"]["unused"]
    assert all("&lt;" not in u["title"] for u in unused)


def test_citation_index_letters_match_the_list():
    from backend.assessment.citations import citation_index
    rec = _two_zhu_ker(["PMC8", "PMC9"])
    idx = citation_index(rec)
    assert idx["PMC8"]["_suffix"] == "a" and idx["PMC9"]["_suffix"] == "b"
    one = _two_zhu_ker(["PMC8"])
    assert "_suffix" not in citation_index(one)["PMC8"]


def test_table_labels_are_recomputed_as_apa_in_text():
    rec = _ker("e1", "1", {"s1": "PMC1"})
    rec.articles_metadata = [{"pmcid": "PMC4", "authors": ["Xu J", "Wang L"], "year": 2026, "title": "T"},
                             {"pmcid": "PMC5", "authors": ["Xu J", "Wang L", "Li K"], "year": 2026, "title": "U"}, *rec.articles_metadata]
    rec.topic_results["x"].table_rows = [{"term": "rat", "references": [
        {"pmcid": "PMC4", "label": "Xu et al. 2026"}, {"pmcid": "PMC5", "label": "Xu et al. 2026"},
        {"pmcid": "PMC99", "label": "Kept 2020"}]}]
    data = attach_references(rec.model_dump(), "ker", rec)
    labels = [r["label"] for r in data["topic_results"]["x"]["table_rows"][0]["references"]]
    assert labels == ["Xu & Wang, 2026", "Xu et al., 2026", "Kept 2020"]


def test_the_ker_report_lists_the_methodology_references_last():
    md = render_report(_ker("e1", "1", {"s1": "PMC1"}))
    refs = md.split("## References", 1)[1].split("## About this Ponder draft", 1)[0]
    assert "Becker, R. A., et al. (2015)." in refs
    assert "Collier, A. C. (2003)." in refs and "Phillips, C. V., & Goodman, K. J. (2004)." in refs
    assert refs.index("Smith") < refs.index("Becker")
    assert "https://doi.org/10.1186/1742-5573-1-3" in refs


def test_unused_titles_are_clean_in_text_md_html_and_the_log():
    from backend.assessment.reference_lists import unused_html, unused_md
    rec = _two_zhu_ker(["PMC8"])
    rec.articles_metadata[2]["title"] = "FOXP3&lt;sup&gt;+&lt;/sup&gt; Treg"
    part = partition_references("ker", rec)
    assert any(u.title == "FOXP3+ Treg" for u in part.unused)
    assert "FOXP3+ Treg" in "\n".join(unused_md(part))
    assert "FOXP3+ Treg" in unused_html(part) and "&amp;lt;" not in unused_html(part)
    assert "FOXP3+ Treg" in render_progress_log("Key event", "KE 1", rec) and "&lt;" not in render_progress_log("Key event", "KE 1", rec)


def test_the_progress_log_and_the_report_call_the_id_an_evaluation():
    log = render_progress_log("Key event", "KE 1", _ker("e1", "1", {"s1": "PMC1"}))
    assert "Evaluation: e1" in log and "Assessment:" not in log
