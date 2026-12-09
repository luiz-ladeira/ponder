"""JATS chunker tests — provenance and span verification."""

from backend.retrieval.jats import JatsChunker

_SAMPLE_JATS = """<?xml version="1.0"?>
<article>
  <body>
    <sec>
      <title>Introduction</title>
      <p>This is the first paragraph with meaningful content about the biological pathway.</p>
      <p>Second paragraph discussing the mechanism of action in detail here.</p>
    </sec>
    <sec>
      <title>Results</title>
      <p>We observed a dose-response relationship between the upstream and downstream key events.</p>
    </sec>
  </body>
</article>"""


def test_chunker_returns_paragraphs():
    chunker = JatsChunker()
    paras = chunker.chunk("PMC001", _SAMPLE_JATS)
    assert len(paras) >= 2


def test_paragraph_has_pmcid():
    chunker = JatsChunker()
    paras = chunker.chunk("PMC999", _SAMPLE_JATS)
    for p in paras:
        assert p.pmcid == "PMC999"


def test_paragraph_has_section_xpath():
    chunker = JatsChunker()
    paras = chunker.chunk("PMC001", _SAMPLE_JATS)
    for p in paras:
        assert len(p.section_xpath) > 0


def test_span_for_quote_found():
    chunker = JatsChunker()
    paras = chunker.chunk("PMC001", _SAMPLE_JATS)
    # Find a paragraph that contains "dose-response"
    dose_para = next((p for p in paras if "dose-response" in p.text), None)
    assert dose_para is not None
    span = dose_para.span_for_quote("dose-response")
    assert span is not None
    start, end = span
    assert dose_para.text[start:end] == "dose-response"


def test_span_for_quote_not_found_returns_none():
    chunker = JatsChunker()
    paras = chunker.chunk("PMC001", _SAMPLE_JATS)
    if paras:
        result = paras[0].span_for_quote("NONEXISTENT_TEXT_XYZ_12345")
        assert result is None


def test_span_for_quote_whitespace_normalised():
    """A quote that differs only by internal whitespace still matches, and the
    returned span maps to a real substring of the original paragraph text."""
    from backend.retrieval.jats import Paragraph
    p = Paragraph(
        pmcid="PMC1", section_xpath="body", section_title="",
        paragraph_index=0,
        text="The upstream key event   directly   causes the downstream event.",
    )
    # Quote uses single spaces where the original has runs of spaces.
    span = p.span_for_quote("upstream key event directly causes")
    assert span is not None
    start, end = span
    sub = p.text[start:end]
    # The mapped substring is the original (with its original whitespace runs).
    assert sub.startswith("upstream key event")
    assert sub.endswith("causes")
    assert "directly" in sub


def test_short_paragraphs_skipped():
    short_jats = """<?xml version="1.0"?><article><body><sec><title>T</title><p>Too short</p></sec></body></article>"""
    chunker = JatsChunker()
    paras = chunker.chunk("PMC001", short_jats)
    assert len(paras) == 0


# ── table-wrap + figure caption spannable units (design §3, Step 5) ────────────

_TABLE_JATS = """<?xml version="1.0"?>
<article><body><sec><title>Results</title>
<p>A results paragraph long enough to be retained by the chunker filter here.</p>
<table-wrap id="t1"><label>Table 1</label><caption><p>BMD values by species</p></caption>
<table><tbody>
<tr><td>Rat</td><td>BMD 0.5 mg/kg</td><td>incidence 40%</td></tr>
<tr><td>Mouse</td><td>BMD 1.2 mg/kg</td><td>incidence 25%</td></tr>
</tbody></table></table-wrap>
<fig id="f1"><label>Fig 1</label><caption><p>Dose-response curve for testosterone</p></caption></fig>
</sec></body></article>"""


def test_table_and_figure_units_emitted():
    paras = JatsChunker().chunk("PMC1", _TABLE_JATS)
    kinds = {p.unit_kind for p in paras}
    assert "table" in kinds
    assert "figure" in kinds


def test_table_values_are_spannable():
    paras = JatsChunker().chunk("PMC1", _TABLE_JATS)
    rows = [p for p in paras if p.unit_kind == "table"]
    # the dose/incidence numbers must be verbatim-findable (no-quote-without-span)
    joined = " ".join(p.text for p in rows)
    assert "BMD 0.5 mg/kg" in joined
    row = next(p for p in rows if "BMD 0.5 mg/kg" in p.text)
    assert row.span_for_quote("BMD 0.5 mg/kg") is not None


def test_figure_caption_text_present():
    paras = JatsChunker().chunk("PMC1", _TABLE_JATS)
    figs = [p for p in paras if p.unit_kind == "figure"]
    assert any("Dose-response curve" in p.text for p in figs)


def test_paragraph_indices_unique():
    paras = JatsChunker().chunk("PMC1", _TABLE_JATS)
    idxs = [p.paragraph_index for p in paras]
    assert len(idxs) == len(set(idxs))
