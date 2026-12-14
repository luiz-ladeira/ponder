"""AOP-Wiki KER page export tests (faithful markup + offline ZIP bundle)."""

from __future__ import annotations

import io
import uuid
import zipfile

from backend.models import (
    EvaluationRecord, KERStructure, KeyEventStructure, KERDetailLevel,
    TopicResult, GroundedStatement, PassageSpan, StatementStatus, ConfidenceLevel,
)
from backend.synthesis.aopwiki_page import (
    build_aopwiki_page_html, build_aopwiki_page_bundle, build_aopwiki_page_zip,
)


def _ke(i, t, wid):
    return KeyEventStructure(id=i, aop_wiki_id=wid, title=t, short_name=i, description="")


def _record():
    rec = EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="1685", version=1, aop_wiki_snapshot_version="68d69ec06e92",
        ker_structure=KERStructure(id="k", aop_wiki_id="1685", upstream_ke_id="u",
                                   downstream_ke_id="d", detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=_ke("u", "Increase, Intracellular cAMP", "1392"),
        downstream_ke=_ke("d", "Occurrence, afterdepolarizations", "1488"),
    )
    sp = PassageSpan(pmcid="PMC123", section_xpath="b", paragraph_index=0,
                     char_start=0, char_end=5, verbatim_quote="xxxxx")
    rec.statements = [GroundedStatement(id=str(uuid.uuid4()), evaluation_id=rec.id,
                      consideration_key="biological_plausibility", claim="c", span=sp,
                      study_design_tier=2, supports=True, status=StatementStatus.ACCEPTED)]
    rec.articles_metadata = [{"pmcid": "PMC123", "apa7": "Smith J (2019). cAMP. J Physiol.", "pmid": "111"}]
    rec.topic_results = {
        "ker_description": TopicResult(topic_key="ker_description", kind="prose",
            narrative="A rise in cAMP promotes afterdepolarizations.", uncertainties="Magnitude unclear."),
        "biological_plausibility": TopicResult(topic_key="biological_plausibility", kind="rated",
            rating=ConfidenceLevel.HIGH, narrative="Strong mechanism."),
        "empirical_support": TopicResult(topic_key="empirical_support", kind="rated",
            rating=ConfidenceLevel.MODERATE, narrative="Partial concordance.",
            extra={"by_species": [{"species": "Rat", "dose": "holds", "temporal": "holds",
                                   "incidence": "untestable", "note": "n"}]}),
        "taxonomic_applicability": TopicResult(topic_key="taxonomic_applicability", kind="applicability",
            rating=ConfidenceLevel.HIGH, table_rows=[{"term": "Rattus norvegicus", "ncbi_id": "10116",
            "evidence": "High", "references": [{"label": "Smith 2019", "pmcid": "PMC123"}]}]),
        "quantitative_understanding": TopicResult(topic_key="quantitative_understanding", kind="rated",
            rating=ConfidenceLevel.LOW, narrative="Few models."),
        "domain_of_applicability": TopicResult(topic_key="domain_of_applicability", kind="prose",
            narrative="Mammalian cardiomyocytes."),
    }
    return rec


def test_aopwiki_page_sections_in_order():
    html = build_aopwiki_page_html(_record())
    for section in [">Title<", "Key Event Relationship Overview", "Key Event Relationship Description",
                    "Evidence Supporting this KER", "Quantitative Understanding of the Linkage",
                    "Domain of Applicability", ">References<"]:
        assert section in html, section
    assert "Increase, Intracellular cAMP leads to Occurrence, afterdepolarizations" in html


def test_aopwiki_page_uses_real_aopwiki_markup():
    html = build_aopwiki_page_html(_record())
    # AOP-Wiki's own section scaffolding + classes (so it renders identically)
    assert 'class="section-h2"' in html
    assert 'class="section-content"' in html
    assert '<h1 class="title">' in html            # the KER title element
    assert 'table table-bordered' in html and 'thead-light' in html
    assert 'class="doc-container"' in html
    assert "window.print()" not in html            # HTML-only, no Save-as-PDF button


def test_aopwiki_page_reproduces_full_page_frame():
    html = build_aopwiki_page_html(_record())
    # top navbar + logo
    assert "navbar fixed-top navbar-expand-md navbar-dark bg-dark" in html
    assert 'class="aop-wiki-logo"' in html
    assert 'body class="body-nav"' in html
    # two-column layout with the sticky Table-of-Contents sidebar
    assert 'class="doc-wrapper"' in html
    assert 'class="page-nav"' in html and "Table of Contents" in html
    assert ".page-nav{display:block !important}" in html   # always show the TOC
    # exact AOP-Wiki section ids (so the TOC anchors resolve + CSS applies)
    for hid in ["rel_title", "rel_overview", "aops_referencing", "taxon_terms",
                "how_does_rel_work", "evidence", "bio_plausibility", "link_support",
                "uncertainties", "understand_link", "tax_evidence", "references"]:
        assert f'id="{hid}"' in html, hid
        assert f'href="#{hid}"' in html, "TOC link " + hid


def test_aopwiki_page_shows_quarterly_date_not_hash(monkeypatch):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_read_snapshot_meta",
                        lambda: {"release": "2026-10-01", "sha256": "68d69ec06e92ffff"})
    html = build_aopwiki_page_html(_record())
    assert "2026-10-01 quarterly release" in html
    # The hash is not what the page LEADS with: the draft note quotes the
    # quarterly date. NA-13 then requires the checksum itself to appear, so it
    # is looked for in the provenance block and nowhere else.
    body = html.split("</head>")[1]
    before_provenance = body.split('class="ponder-note ponder-provenance"')[0]
    assert "68d69ec06e92" not in before_provenance
    assert "68d69ec06e92" in body


def test_aopwiki_page_renders_badges_and_tables():
    html = build_aopwiki_page_html(_record())
    assert "badge-success" in html and ">High<" in html       # rating badge (bootstrap)
    assert "badge-warning" in html and ">Moderate<" in html
    assert "Rattus norvegicus" in html                        # applicability table
    assert ">Rat<" in html                                    # empirical by-species table
    assert "Smith J (2019)" in html                           # APA reference


#: NA-22 and NA-13 added four files to every bundle, and renamed the page to
#: ``proposal.htm`` while keeping ``AOP-Wiki.htm`` as an alias for one release.
BUNDLE_CONTENTS = {
    "proposal.htm", "AOP-Wiki.htm",
    "AOP-Wiki_files/bootstrap.min.css", "AOP-Wiki_files/application.css",
    "AOP-Wiki_files/logo.png",
    "README.md", "PROVENANCE.txt", "origins.csv", "prov.jsonld",
}


def test_aopwiki_bundle_has_html_and_css_assets():
    bundle = build_aopwiki_page_bundle(_record())
    xml = {n for n in bundle if n.endswith(".xml")}
    assert len(xml) == 1
    assert set(bundle) == BUNDLE_CONTENTS | xml
    htm = bundle["AOP-Wiki.htm"]
    assert './AOP-Wiki_files/bootstrap.min.css' in htm   # links the local assets
    assert './AOP-Wiki_files/application.css' in htm
    assert './AOP-Wiki_files/logo.png' in htm
    assert len(bundle["AOP-Wiki_files/bootstrap.min.css"]) > 1000
    assert ".section-h2" in bundle["AOP-Wiki_files/application.css"]
    assert bundle["AOP-Wiki_files/logo.png"][:8] == b"\x89PNG\r\n\x1a\n"


def test_aopwiki_zip_is_valid_and_complete():
    data = build_aopwiki_page_zip(_record())
    z = zipfile.ZipFile(io.BytesIO(data))
    names = set(z.namelist())
    assert names == BUNDLE_CONTENTS | {n for n in names if n.endswith(".xml")}
    assert "README.md" in names          # NA-22: every ZIP carries it
    assert "PROVENANCE.txt" in names     # NA-13
    assert z.testzip() is None


# ── R-08: the run configuration reaches BOTH exported renderers ─────────────

def _fingerprinted_record():
    from datetime import UTC, datetime

    from backend.models.evaluation import RunFingerprint
    rec = _record()
    rec.search_terms_used = ["cAMP", "afterdepolarization"]
    rec.run_fingerprint = RunFingerprint(
        llm_provider="anthropic",
        models={"extraction": "claude-haiku-5-5", "verdict": "claude-sonnet-5-5"},
        caps={"MAX_FULL_TEXT": 60, "MAX_PAPER_CHARS": 400000},
        feature_flags={"ENABLE_FULL_PAPER_EXTRACTION": True, "ENABLE_SHARDED_GATHER": False},
        preset="thorough",
        code_version="0.4.1",
        git_commit="deadbee",
        git_dirty=True,
        aopwiki_snapshot="68d69ec06e92",
        recorded_at=datetime.now(UTC),
    )
    return rec


def test_markdown_report_prints_the_run_configuration():
    """R-08's acceptance clause: 'the report renders both model ids'. The fingerprint
    was captured, stored and shown in the interface, and named nowhere in the
    artefact that leaves the application."""
    from backend.synthesis.report import render_report
    md = render_report(_fingerprinted_record())
    assert "## Run configuration" in md
    assert "claude-haiku-5-5" in md           # extraction model id
    assert "claude-sonnet-5-5" in md          # verdict model id
    assert "deadbee" in md                    # commit sha
    assert "dirty" in md                      # and whether the tree was clean
    assert "anthropic" in md
    assert "thorough" in md
    assert "MAX_PAPER_CHARS=400000" in md     # the caps snapshot
    assert "ENABLE_FULL_PAPER_EXTRACTION=on" in md


def test_aopwiki_page_footer_prints_the_run_configuration():
    html = build_aopwiki_page_html(_fingerprinted_record())
    assert "<strong>Run configuration.</strong>" in html
    assert "claude-haiku-5-5" in html
    assert "claude-sonnet-5-5" in html
    assert "deadbee" in html
    assert "0.4.1" in html
    assert "ENABLE_SHARDED_GATHER=off" in html


def test_both_renderers_omit_the_block_when_no_fingerprint_was_captured():
    """A record written before the capture renders exactly as it did before."""
    from backend.synthesis.report import render_report
    rec = _record()
    rec.search_terms_used = ["cAMP"]
    assert rec.run_fingerprint is None
    assert "Run configuration" not in render_report(rec)
    assert "<strong>Run configuration.</strong>" not in build_aopwiki_page_html(rec)
