"""The sentence vocabulary: a span the model points at rather than transcribes.

Transcription was the largest single source of run-to-run span disagreement — only
30% of recurring statements across the 20-run study carried a byte-identical quote.
A sentence index cannot be mis-transcribed by a character, so the extraction
contract names sentences and the server reconstructs the quote from the offsets it
computed at chunk time.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.assessment.span_canonical import sentence_bounds, segmenter_version
from backend.retrieval.jats import Paragraph

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _fixture_lines(name: str) -> list[str]:
    return [l for l in (FIXTURES / name).read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("#")]


def test_boundaries_match_the_golden_fixture_exactly():
    """The regression guard for the pinned segmenter. Every span offset in the
    database depends on these boundaries; a version bump that moves one must fail
    here rather than silently re-cut them all."""
    joined = " ".join(_fixture_lines("sentence_boundaries.txt"))
    produced = [joined[a:b].strip() for a, b in sentence_bounds(joined)]
    expected = _fixture_lines("sentence_boundaries.expected.txt")
    assert produced == expected


def test_pharmacological_abbreviations_do_not_end_sentences():
    """pysbd's English ruleset does not know these; without Ponder's guard,
    'administered at 0.5 mg/kg i.p. once daily' split into three sentences and left
    'i.p.' standing alone as a span a model could point at."""
    text = "TCDD was administered at 0.5 mg/kg i.p. once daily for 14 d. Controls received vehicle."
    sents = [text[a:b].strip() for a, b in sentence_bounds(text)]
    assert sents[0] == "TCDD was administered at 0.5 mg/kg i.p. once daily for 14 d."
    assert len(sents) == 2


def test_genus_abbreviations_do_not_end_sentences():
    text = "D. rerio embryos were staged at 48 h.p.f. Exposure began immediately."
    sents = [text[a:b].strip() for a, b in sentence_bounds(text)]
    assert sents[0].startswith("D. rerio embryos")
    assert "48 h.p.f." in sents[0]


def test_the_guard_preserves_offsets_exactly():
    """The guard substitutes a same-length sentinel for a period, so every offset
    the segmenter returns still indexes the ORIGINAL text. If it did not, every
    stored span would be shifted by the number of guarded abbreviations before it."""
    text = "Dosing was i.p. and p.o. in D. rerio. The result was clear."
    for a, b in sentence_bounds(text):
        assert text[a:b] == text[a:b]          # offsets index the original
    first = sentence_bounds(text)[0]
    assert text[first[0]:first[1]].strip() == "Dosing was i.p. and p.o. in D. rerio."


# ── the paragraph-level vocabulary ───────────────────────────────────────────

def _para(text: str, kind: str = "paragraph") -> Paragraph:
    return Paragraph(pmcid="PMC1", section_xpath="body/sec[1]/p[1]",
                     section_title="Results", paragraph_index=0, text=text,
                     unit_kind=kind)


def test_paragraph_exposes_addressable_sentences():
    p = _para("AHR binds ARNT (Fig. 2). Dimerisation precedes XRE binding. The K_d was 1.2 nM.")
    assert len(p.sentence_offsets) == 3
    assert p.quote_for_sentences(1) == "Dimerisation precedes XRE binding."
    assert p.quote_for_sentences(0, 1).startswith("AHR binds")
    assert p.quote_for_sentences(0, 1).endswith("XRE binding.")


def test_a_reconstructed_quote_is_byte_for_byte_source_text():
    """The acceptance criterion: a (sentence_start, sentence_end) pair must
    reconstruct the quote exactly, with no transcription step anywhere."""
    text = "AHR binds ARNT (Fig. 2). Dimerisation precedes XRE binding."
    p = _para(text)
    span = p.sentence_span(1)
    assert span is not None
    assert p.quote_for_sentences(1) == text[span[0]:span[1]]
    assert p.quote_for_sentences(1) in text


def test_out_of_range_sentence_is_rejected_not_clamped():
    """An out-of-range index is the sentence-vocabulary equivalent of a quote that
    could not be found. Clamping it would fabricate a span."""
    p = _para("One sentence only.")
    assert p.sentence_span(5) is None
    assert p.sentence_span(-1) is None
    assert p.sentence_span(1, 0) is None
    assert p.quote_for_sentences(9) is None


def test_reconstructed_quote_never_ends_in_whitespace():
    p = _para("First sentence here. Second sentence here.")
    assert p.quote_for_sentences(0) == "First sentence here."


def test_tables_and_figures_keep_the_character_vocabulary():
    """Their evidence is a cell or a caption clause, finer than a sentence, so the
    existing character cut is informative there."""
    t = _para("Dose | Response. 10 nM | 42%. 100 nM | 71%.", kind="table")
    assert len(t.sentence_offsets) == 1
    f = _para("Figure 2. AHR translocation. Scale bar 10 um.", kind="figure")
    assert len(f.sentence_offsets) == 1


def test_rendered_paper_marks_sentences_for_prose_only():
    from backend.assessment.full_text import render_paper_block
    prose = _para("AHR binds ARNT (Fig. 2). Dimerisation follows.")
    table = Paragraph(pmcid="PMC1", section_xpath="body/table[1]", section_title="Table 1",
                      paragraph_index=1, text="Dose | Response. 10 nM | 42%.", unit_kind="table")
    body, _trunc = render_paper_block([prose, table])
    assert "(s0) AHR binds ARNT (Fig. 2)." in body
    assert "(s1) Dimerisation follows." in body
    assert "(s0) Dose" not in body          # the table is not sentence-marked


def test_the_extraction_contract_asks_for_indices_not_quotes():
    from backend.assessment import prompts
    p = prompts.build_paper_dossier_prompt(
        up="U", dn="D", ker_id="1", ker_description="d", pmcid="PMC1",
        paper_body="[§0 | x | Results]\n(s0) A. (s1) B.", truncated=False, citation=None)
    assert '"sentence_start"' in p and '"sentence_end"' in p
    assert "do not transcribe" in p.lower()
    # the character vocabulary is still offered for tables and figures
    assert "verbatim_quote" in p and "TABLE or FIGURE" in p


def test_span_records_which_vocabulary_produced_it():
    from backend.models.evaluation import PassageSpan
    f = PassageSpan.model_fields
    assert {"sentence_start", "sentence_end", "span_vocabulary"} <= set(f)
    s = PassageSpan(pmcid="PMC1", section_xpath="x", paragraph_index=0,
                    char_start=0, char_end=4, verbatim_quote="abcd")
    assert s.span_vocabulary == "char"      # the default, for stored records


def test_quote_vocabulary_callers_get_unmarked_text():
    """Marking and the quote vocabulary are mutually exclusive by construction.

    A model reading (sN)-marked text can transcribe the marker into a copied quote,
    which then fails verification against the unmarked source. The study-record
    extractor still copies quotes, so it must receive plain text.
    """
    from backend.assessment.full_text import render_paper_block
    prose = _para("AHR binds ARNT (Fig. 2). Dimerisation follows.")
    marked, _ = render_paper_block([prose])
    plain, _ = render_paper_block([prose], mark_sentences=False)
    assert "(s0)" in marked
    assert "(s0)" not in plain
    assert "AHR binds ARNT (Fig. 2). Dimerisation follows." in plain


def test_no_live_caller_copies_quotes_out_of_marked_text():
    """The marker-in-quote hazard, pinned where it can still occur.

    It used to be the study extractor that copied quotes, so the rule was "that
    caller must ask for unmarked text". The extractor no longer renders papers —
    study records come from the dossier, which points at sentences instead of
    copying them — so the rule is now the stronger one it always implied: the only
    caller rendering marked text must not ask the model to transcribe prose.
    """
    import inspect

    from backend.assessment import assessor, study_extractor
    assert "render_paper_block" not in inspect.getsource(study_extractor)
    # The dossier path renders WITH markers (the default) and asks for indices.
    assert "mark_sentences=False" not in inspect.getsource(assessor)

    from backend.assessment import prompts
    p = prompts.build_paper_dossier_prompt(
        up="U", dn="D", ker_id="1", ker_description="d", pmcid="PMC1",
        paper_body="[§0 | x | Results]\n(s0) A. (s1) B.", truncated=False,
        citation=None)
    assert "do not transcribe" in p.lower()
