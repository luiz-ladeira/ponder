"""NA-21: source and status labels on every surface.

Every renderer's output for a wiki-derived fixture must contain the source, the
release date, the checksum prefix and BOTH statuses; a block mixing wiki text
with Ponder text must show both labels; and no ingested string may render
without a label beside it.

"Every renderer" here is the set that renders a stored record: the Markdown KER
report, the HTML KER page, the KER ZIP bundle, the KER XML, the HTML AOP page,
the Markdown AOP report, the AOP XML and the AOP ZIP bundle.
"""

from __future__ import annotations

import re
import zipfile
import io

import pytest
from lxml import etree

from backend.synthesis.aop_page import (
    build_aop_page_bundle, build_aop_page_html, build_aop_xml, render_aop_report,
)
from backend.synthesis.aopwiki_page import (
    build_aopwiki_page_bundle, build_aopwiki_page_html,
)
from backend.synthesis.report import render_report
from backend.synthesis.source_labels import (
    LABEL_CLASS, MIXED_BLOCK_NOTE, STRUCTURE_NOTE, block_label, label_attrs, label_text,
)
from backend.synthesis.xml_builder import build_ker_xml
from tests.unit.conftest import FIXTURE_RELEASE


def _ker_renderers(record) -> dict[str, str]:
    bundle = build_aopwiki_page_bundle(record)
    return {
        "markdown report": render_report(record),
        "HTML KER page": build_aopwiki_page_html(record),
        "KER ZIP bundle": bundle["AOP-Wiki.htm"],
        "KER XML": etree.tostring(build_ker_xml(record), encoding="unicode"),
    }


def _aop_renderers(record) -> dict[str, str]:
    bundle = build_aop_page_bundle(record)
    return {
        "HTML AOP page": build_aop_page_html(record),
        "markdown AOP report": render_aop_report(record),
        "AOP XML": etree.tostring(build_aop_xml(record), encoding="unicode"),
        "AOP ZIP bundle": bundle["AOP-Wiki.htm"],
        "AOP ZIP report": bundle[f"aop_{record.aop_id}_v{record.version}_report.md"],
        "AOP ZIP xml": bundle[f"aop_{record.aop_id}_v{record.version}.xml"],
    }


# ── the four facts, in every renderer ────────────────────────────────────────

def test_every_ker_renderer_carries_source_release_checksum_and_both_statuses(
        wiki_ker_record, pinned_snapshot):
    prefix = pinned_snapshot.sha256[:12]
    for name, out in _ker_renderers(wiki_ker_record).items():
        assert "AOP-Wiki XML snapshot" in out, f"{name} does not name the source"
        assert FIXTURE_RELEASE in out, f"{name} does not carry the release date"
        assert prefix in out, f"{name} does not carry the checksum prefix"
        assert "wiki status" in out, f"{name} does not carry the wiki status"
        assert "Ponder status" in out, f"{name} does not carry the Ponder status"


def test_every_aop_renderer_carries_the_same_four_facts(
        wiki_aop_record, pinned_snapshot):
    prefix = pinned_snapshot.sha256[:12]
    for name, out in _aop_renderers(wiki_aop_record).items():
        assert "AOP-Wiki XML snapshot" in out, f"{name} does not name the source"
        assert FIXTURE_RELEASE in out, f"{name} does not carry the release date"
        assert prefix in out, f"{name} does not carry the checksum prefix"
        assert "wiki status" in out, f"{name} does not carry the wiki status"
        assert "Ponder status" in out, f"{name} does not carry the Ponder status"


def test_the_two_statuses_are_never_merged_into_one_string(wiki_ker_record):
    for name, out in _ker_renderers(wiki_ker_record).items():
        assert out.count("wiki status") >= 1 and out.count("Ponder status") >= 1
        assert "wiki/Ponder status" not in out and "status: wiki" not in out, name


# ── a Ponder block beside wiki structure shows both labels, no mixed note ────

def test_a_block_with_wiki_structure_and_ponder_text_shows_both_labels(wiki_ker_record):
    from backend.sources.source_ref import SourceKind, SourceRef

    both = block_label([wiki_ker_record.ker_structure,
                        SourceRef(source=SourceKind.PONDER_AUTHORED)])
    assert MIXED_BLOCK_NOTE not in both, "AOP-Wiki free text is never in a block"
    assert STRUCTURE_NOTE in both
    assert "AOP-Wiki XML snapshot" in both and "authored in Ponder" in both
    # The note is raised only when AOP-Wiki free text is actually in the block.
    assert block_label([wiki_ker_record.ker_structure,
                        SourceRef(source=SourceKind.PONDER_AUTHORED)],
                       has_wiki_text=True).startswith(MIXED_BLOCK_NOTE)

    html = build_aopwiki_page_html(wiki_ker_record)
    section = html[html.index('id="how_does_rel_work"'):]
    section = section[:section.index("</section>")]
    assert MIXED_BLOCK_NOTE not in section
    assert "AOP-Wiki XML snapshot" in section and "authored in Ponder" in section


def test_a_single_source_block_does_not_claim_to_be_mixed(wiki_ker_record):
    one = block_label([wiki_ker_record.ker_structure])
    assert MIXED_BLOCK_NOTE not in one


# ── no ingested string renders without a label ───────────────────────────────

def _html_sections(html: str) -> list[str]:
    return re.split(r"(?=<section)", html)


def test_no_ingested_string_renders_without_a_label_on_the_html_page(
        wiki_ker_record):
    html = build_aopwiki_page_html(wiki_ker_record)
    ingested = [wiki_ker_record.upstream_ke.title,
                wiki_ker_record.downstream_ke.title]
    for text in [t for t in ingested if t]:
        for section in _html_sections(html):
            if text in section and "<section" in section:
                assert LABEL_CLASS in section, \
                    f"ingested text rendered without a label: {text[:60]!r}"


def test_the_authored_description_and_strategy_are_never_rendered(
        wiki_ker_record, pinned_snapshot):
    """AOP-Wiki serves as structure only: its description and evidence-collection
    strategy are in the snapshot and in no renderer's output."""
    from backend.sources.aopwiki.snapshot import _parse_ker
    raw = _parse_ker(pinned_snapshot.find_ker("1688"), pinned_snapshot.version,
                     pinned_snapshot._taxonomy_map)
    authored = [t.strip() for t in (raw.description, raw.evidence_collection_strategy)
                if t and t.strip()]
    assert authored, "the fixture must hold the prose this test checks for"
    for name, out in _ker_renderers(wiki_ker_record).items():
        for text in authored:
            assert text not in out, f"{name} renders AOP-Wiki prose: {text[:60]!r}"


def test_no_ingested_string_renders_without_a_label_in_the_markdown_report(
        wiki_ker_record):
    md = render_report(wiki_ker_record)
    for text in (wiki_ker_record.upstream_ke.title,
                 wiki_ker_record.downstream_ke.title):
        if not text:
            continue
        idx = md.index(text)
        window = md[max(0, idx - 600):idx + 600]
        assert "Source: AOP-Wiki" in window, \
            f"ingested text with no label nearby: {text[:60]!r}"


def test_the_xml_carries_the_block_as_attributes_a_machine_can_read(
        wiki_ker_record, pinned_snapshot):
    root = build_ker_xml(wiki_ker_record)
    refs = root.findall(".//source-ref")
    assert refs, "the vendor-specific block carries no source-ref element"
    first = refs[0]
    assert first.get("source") == "aop-wiki-snapshot"
    assert first.get("release-date") == FIXTURE_RELEASE
    assert first.get("checksum") == pinned_snapshot.sha256[:12]
    assert first.get("wiki-status") and first.get("ponder-status")
    assert first.get("platform-version")
    assert {r.get("field") for r in refs} >= {"upstream key event",
                                              "downstream key event"}


def test_the_label_fields_are_the_same_ones_every_surface_shows(pinned_snapshot):
    ref = pinned_snapshot.source_ref()
    attrs = label_attrs(ref)
    text = label_text(ref)
    assert attrs["release-date"] in text
    assert attrs["checksum"] in text
    assert attrs["wiki-status"] in text and attrs["ponder-status"] in text


def test_a_record_with_no_block_still_renders_a_label_everywhere(wiki_ker_record):
    """A legacy record is labelled as unverifiable, not left unlabelled."""
    from backend.sources.source_ref import LEGACY_CHECKSUM_NOTE, SourceRef

    legacy = SourceRef.legacy("abcdef123456")
    wiki_ker_record.source_ref = legacy
    wiki_ker_record.ker_structure.source_ref = legacy
    wiki_ker_record.upstream_ke.source_ref = legacy
    wiki_ker_record.downstream_ke.source_ref = legacy
    for name, out in _ker_renderers(wiki_ker_record).items():
        assert LEGACY_CHECKSUM_NOTE in out, f"{name} hides a legacy record's gap"


def test_the_api_payload_carries_the_same_labels_the_page_shows(
        wiki_aop_record, pinned_snapshot):
    """NA-21 names the UI payloads among the surfaces the one module feeds."""
    payload = wiki_aop_record.api_payload()
    label = payload["source_label"]
    assert "AOP-Wiki XML snapshot" in label["text"]
    assert label["fields"]["release-date"] == FIXTURE_RELEASE
    assert label["fields"]["checksum"] == pinned_snapshot.sha256[:12]
    assert label["fields"]["wiki-status"] and label["fields"]["ponder-status"]

    per_ke = payload["key_event_source_labels"]
    assert len(per_ke) == len(wiki_aop_record.key_events)
    assert all("AOP-Wiki XML snapshot" in v["text"] for v in per_ke.values())
