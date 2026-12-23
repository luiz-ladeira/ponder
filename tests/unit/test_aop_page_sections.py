"""The AOP page's own sections: Summary with subtopics, applications, References."""
from __future__ import annotations

from backend.models.evaluation import TopicResult
from backend.synthesis.aop_page import build_aop_page_sections
from tests.unit.test_aop_assessment_view import _children, _record


def _ids(sections):
    return [s["id"] for s in sections]


def test_summary_subtopics_come_in_aop_wiki_order():
    sections = build_aop_page_sections(_record(), _children())
    assert _ids(sections) == ["aop_summary", "aop_references"]
    assert _ids(sections[0]["subsections"]) == [
        "aop_events", "aop_network", "aop_stressors", "aop_applicability"]
    assert [s["title"] for s in sections[0]["subsections"]][0] == "Events"


def test_the_overview_and_assessment_content_is_not_on_the_page():
    record = _record(abstract="An abstract only the overview shows.",
                     development_strategy="A strategy only the overview shows.")
    text = " ".join(
        s["html"] + "".join(x["html"] for x in s["subsections"])
        for s in build_aop_page_sections(record, _children()))
    assert "abstract only the overview" not in text
    assert "strategy only the overview" not in text
    titles = [s["title"] for s in build_aop_page_sections(record, _children())]
    assert not any(t in titles for t in ("Abstract", "Development Strategy",
                                         "Graphical Representation"))


def test_applications_appear_only_when_written():
    record = _record()
    assert "aop_applications" not in _ids(build_aop_page_sections(record, _children()))
    record.aop_topic_results["potential_applications"] = TopicResult(
        topic_key="potential_applications", kind="prose",
        narrative="Useful for <b>screening</b>.", uncertainties="Few data.")
    sections = build_aop_page_sections(record, _children())
    assert _ids(sections) == ["aop_summary", "aop_applications", "aop_references"]
    html = sections[1]["html"]
    assert "screening" in html and "<b>" not in html
    assert "Few data." in html


def test_titles_are_escaped_into_the_events_table():
    record = _record()
    record.key_events[0].structure.title = "<script>alert(1)</script>"
    html = build_aop_page_sections(record, _children())[0]["subsections"][0]["html"]
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_references_are_not_completed_without_children():
    sections = build_aop_page_sections(_record(), {})
    assert "Not completed." in sections[-1]["html"]

