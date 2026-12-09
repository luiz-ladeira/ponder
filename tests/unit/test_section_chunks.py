"""
Section-tagged full-text chunk tests.

Covers the JATS chunker's section-type tagging (Methods / Results / Discussion /
Table), which the PassageStore indexes and the applicability full-text scan
retrieves over. (The former per-paper "credibility addendum" — structural
summaries + per-topic credibility judgement — was removed and deferred to a
future version; see ROADMAP.md / docs/IMPLEMENTATION_PLAN.md.)
"""

from __future__ import annotations

from backend.retrieval.jats import JatsChunker, infer_section_type


# ── abstract indexing ────────────────────────────────────────────────────────────

_JATS_WITH_ABSTRACT = """<article>
<front><article-meta>
<abstract><p>Exposure produced a dose-dependent rise in apoptosis in treated animals.</p></abstract>
<abstract abstract-type="author-summary"><p>Plain-language summary of the same finding here.</p></abstract>
</article-meta></front>
<body>
<sec><title>Methods</title><p>We exposed N=25 rats for 28 days with vehicle controls and randomized groups here.</p></sec>
<sec><title>Results</title><p>A clear dose-response relationship between the two events was observed in this work.</p></sec>
</body></article>"""


def test_abstract_paragraphs_are_indexed_and_quotable():
    paras = JatsChunker().chunk("PMC1", _JATS_WITH_ABSTRACT)
    abstracts = [p for p in paras if p.section_xpath.startswith("front/article-meta/abstract")]
    assert len(abstracts) == 2                      # plain + typed (author summary)
    plain = next(p for p in abstracts if "@abstract-type" not in p.section_xpath)
    assert plain.section_title == "Abstract"
    assert "dose-dependent rise in apoptosis" in plain.text
    # quotable like any other unit: the span lookup must resolve inside it
    assert plain.span_for_quote("dose-dependent rise in apoptosis") is not None
    typed = next(p for p in abstracts if "author-summary" in p.section_xpath)
    assert typed.section_title == "Author Summary"


_SAME_BODY_NO_ABSTRACT = """<article>
<body>
<sec><title>Methods</title><p>We exposed N=25 rats for 28 days with vehicle controls and randomized groups here.</p></sec>
<sec><title>Results</title><p>A clear dose-response relationship between the two events was observed in this work.</p></sec>
</body></article>"""


def test_abstract_does_not_renumber_body_paragraphs():
    """Stored spans and bank-reused statements point at (pmcid, paragraph_index)."""
    without = JatsChunker().chunk("PMC1", _SAME_BODY_NO_ABSTRACT)
    with_abs = JatsChunker().chunk("PMC1", _JATS_WITH_ABSTRACT)
    body_before = {(p.section_title, p.paragraph_index) for p in without}
    body_after = {
        (p.section_title, p.paragraph_index) for p in with_abs
        if not p.section_xpath.startswith("front/article-meta/abstract")
    }
    assert body_before == body_after                # body indices unchanged
    abs_idx = [p.paragraph_index for p in with_abs
               if p.section_xpath.startswith("front/article-meta/abstract")]
    assert min(abs_idx) > max(p.paragraph_index for p in without)   # appended last


def test_structured_abstract_keeps_its_section_headings():
    xml = ("""<article><front><article-meta><abstract>"""
           """<sec><title>Background</title><p>Oxidative stress is implicated in liver injury here.</p></sec>"""
           """<sec><title>Results</title><p>Apoptosis rose with dose across all treated groups tested.</p></sec>"""
           """</abstract></article-meta></front><body><sec><title>Methods</title>"""
           """<p>We exposed N=25 rats for 28 days with vehicle controls and randomized groups.</p>"""
           """</sec></body></article>""")
    paras = JatsChunker().chunk("PMC1", xml)
    titles = [p.section_title for p in paras
              if p.section_xpath.startswith("front/article-meta/abstract")]
    assert titles == ["Abstract — Background", "Abstract — Results"]


def test_abstract_renders_first_in_a_full_paper_block():
    from backend.assessment.full_text import render_paper_block
    paras = JatsChunker().chunk("PMC1", _JATS_WITH_ABSTRACT)
    body, truncated = render_paper_block(sorted(paras, key=lambda p: p.paragraph_index))
    assert truncated is False
    assert body.index("dose-dependent rise in apoptosis") < body.index("We exposed N=25 rats")


# ── section-type tagging ─────────────────────────────────────────────────────────

def test_infer_section_type():
    assert infer_section_type("Materials and Methods") == "Methods"
    assert infer_section_type("Results") == "Results"
    assert infer_section_type("Discussion") == "Discussion"
    assert infer_section_type("Conclusions") == "Conclusion"
    assert infer_section_type("Background") == "Other"


_JATS = """<article><body>
<sec><title>Methods</title><p>We exposed N=25 rats for 28 days with vehicle controls and randomized groups here.</p></sec>
<sec><title>Results</title><p>A clear dose-response relationship between the two events was observed in this work.</p></sec>
<sec><title>Discussion</title><p>The data may suggest a mechanism that could possibly be relevant, though it might be confounded.</p></sec>
</body></article>"""


def test_chunker_tags_section_type():
    paras = JatsChunker().chunk("PMC1", _JATS)
    by_type = {p.section_type for p in paras}
    assert "Methods" in by_type
    assert "Results" in by_type
    assert "Discussion" in by_type


def test_table_units_tagged_table():
    xml = ('<article><body><sec><title>Results</title>'
           '<table-wrap><label>Table 1</label><caption><p>BMD by species</p></caption>'
           '<table><tbody><tr><td>Rat</td><td>BMD 0.5</td></tr></tbody></table></table-wrap>'
           '</sec></body></article>')
    paras = JatsChunker().chunk("PMC1", xml)
    assert any(p.section_type == "Table" for p in paras)
