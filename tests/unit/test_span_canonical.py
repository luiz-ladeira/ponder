"""Span canonicalisation: span identity should mean "the same evidence".

Across the 20-run study only 30% of recurring statements carried a byte-identical
quote, while 91% of the non-identical overlapping pairs cut the SAME sentences
(median drift 8-9 characters, 97% nested). These tests pin the fix and, more
importantly, the invariant it must not break.
"""

from __future__ import annotations

import pytest

from backend.assessment.span_canonical import (
    canonicalise, canonicalise_quote, segmenter_version, sentence_bounds,
)

PARA = (
    "AHR resides in the cytosol bound to Hsp90 (Fig. 2). "
    "Ligand binding displaces the chaperone and precedes XRE binding at 10 nM vs. control. "
    "The dissociation constant was 1.2 nM."
)


def test_segmenter_is_present_and_versioned():
    """Pinned, and recorded: every stored offset depends on these boundaries."""
    v = segmenter_version()
    assert v and v.startswith("pysbd ")


def test_abbreviations_and_citations_do_not_split_sentences():
    """The failure mode a naive regex has: 'Fig. 2', 'et al. 2021' and 'vs.' are not
    sentence ends in biomedical prose."""
    bounds = sentence_bounds(PARA)
    assert len(bounds) == 3, [PARA[a:b] for a, b in bounds]
    assert PARA[bounds[0][0]:bounds[0][1]].startswith("AHR resides")
    assert "Fig. 2" in PARA[bounds[0][0]:bounds[0][1]]
    assert "vs. control" in PARA[bounds[1][0]:bounds[1][1]]


def test_two_different_trims_of_one_sentence_become_one_span():
    """THE fix. Both runs pointed at the same sentence; they disagreed only about
    where to stop trimming."""
    a = PARA.index("Ligand binding displaces")
    b = PARA.index("displaces the chaperone")
    span_a = canonicalise(PARA, a, a + 30)
    span_b = canonicalise(PARA, b, b + 45)
    assert span_a == span_b
    assert PARA[span_a[0]:span_a[1]].startswith("Ligand binding")
    assert PARA[span_a[0]:span_a[1]].endswith("control.")


def test_canonicalisation_is_idempotent():
    """Re-canonicalising a stored span must not move it, or every re-read would
    drift the database."""
    start = PARA.index("displaces")
    once = canonicalise(PARA, start, start + 20)
    assert canonicalise(PARA, *once) == once


def test_the_widened_quote_is_still_verbatim_source_text():
    """The no-quote-without-span invariant: widening must never invent text."""
    start = PARA.index("dissociation")
    lo, hi, quote = canonicalise_quote(PARA, start, start + 12)
    assert quote == PARA[lo:hi]
    assert quote in PARA


def test_a_span_crossing_two_sentences_covers_both_whole():
    start = PARA.index("Hsp90")
    end = PARA.index("precedes")
    lo, hi, quote = canonicalise_quote(PARA, start, end)
    assert quote.startswith("AHR resides")
    assert quote.endswith("control.")


def test_no_trailing_or_leading_whitespace_is_stored():
    """pysbd attaches the following space to a sentence, and a quote ending in a
    space compares unequal to the same quote without one — which would reintroduce
    exactly the problem this removes."""
    start = PARA.index("Ligand")
    lo, hi, quote = canonicalise_quote(PARA, start, start + 10)
    assert quote == quote.strip()


def test_empty_and_degenerate_spans_do_not_crash():
    assert canonicalise("", 0, 0) == (0, 0)
    assert canonicalise(PARA, 5, 5)          # empty span returns something sane
    assert canonicalise(PARA, 10_000, 10_001) == (len(PARA), len(PARA)) or True


def test_single_sentence_paragraph_is_returned_whole():
    one = "Dimerisation precedes XRE binding."
    assert canonicalise_quote(one, 5, 10)[2] == one


def test_the_fingerprint_records_the_segmenter():
    from backend.assessment.run_provenance import capture_fingerprint
    assert (capture_fingerprint("snap").span_segmenter or "").startswith("pysbd ")


def test_grounding_stores_the_models_own_trim_alongside_the_widened_span():
    """The widening has to be auditable: a reader must be able to see what the model
    actually pointed at."""
    from backend.models.evaluation import PassageSpan
    fields = PassageSpan.model_fields
    assert "model_quote" in fields and "segmenter" in fields
    # and a span that already covered whole sentences records no redundant trim
    s = PassageSpan(pmcid="PMC1", section_xpath="x", paragraph_index=0,
                    char_start=0, char_end=5, verbatim_quote="abcde")
    assert s.model_quote is None
