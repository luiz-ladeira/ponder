"""Only a paper with a grounding statement may be cited in an assessment.

The source base of an assessment is the set of full texts the run retrieved and
grounded. Three ways prose escapes it, all blocked by the same membership test:
a reference lifted out of a quoted passage, a methodology paper named in
Ponder's own guidance, and a paper written from the model's memory.
"""
from __future__ import annotations

from backend.assessment.citation_guard import (
    allowed_citations, find_ungrounded, retry_instruction,
)

EVIDENCE = (
    "Supporting evidence (citation; source study design):\n"
    "  [S1] + (Niu et al. 2026; in vivo rodent) [PMC13647156] Theca cells respond.  "
    '"CREBZF knockout lowered T, as shown previously (Reinsberg et al., 2009)."\n'
    "  [S2] + (Shirafuji et al. 2025; in vitro) [PMC12855059] FSH drives it.  "
    '"T and E2 both fell."\n'
    "Counter-evidence:\n"
    "  [S3] \u2212 (Bi et al. 2026; in vitro) [PMC12913061] No change observed.  \"q\"\n"
)


def test_the_citable_set_is_what_the_prompt_showed():
    allowed = allowed_citations(EVIDENCE)
    assert ("niu", "2026") in allowed
    assert ("shirafuji", "2025") in allowed
    assert ("bi", "2026") in allowed
    # The citation INSIDE the quote is not a source of this assessment.
    assert ("reinsberg", "2009") not in allowed


def test_a_citation_lifted_from_inside_a_quote_is_caught():
    """The commonest way prose escapes the corpus. Reinsberg is cited BY a
    retrieved paper; this run never read it and cannot check it."""
    allowed = allowed_citations(EVIDENCE)
    bad = find_ungrounded(
        "Theca output falls (Niu et al., 2026), an effect reported earlier "
        "(Reinsberg et al., 2009).", allowed)
    assert [v.surname for v in bad] == ["Reinsberg"]
    assert bad[0].kind == "ungrounded"
    # the instruction names the fix, not just the fault
    assert "quoted passage" in bad[0].as_instruction()


def test_a_methodology_citation_is_caught_and_named_as_such():
    """Becker is not a fabrication \u2014 it is in Ponder's own guidance. Reporting it
    as an invented source would be wrong, and letting it stand beside retrieved
    papers would invite a reader to treat it as evidence."""
    bad = find_ungrounded(
        "Plausibility is strong (Becker et al., 2015).", allowed_citations(EVIDENCE))
    assert len(bad) == 1 and bad[0].kind == "methodology"
    assert "guidance" in bad[0].reason


def test_grounded_citations_pass_untouched():
    allowed = allowed_citations(EVIDENCE)
    assert find_ungrounded(
        "Both fell (Niu et al., 2026; Shirafuji et al., 2025) but not always "
        "(Bi et al., 2026).", allowed) == []


def test_an_accession_is_not_read_as_an_author():
    """PMC13072056 contains '2056'. The author-year pattern read that as a year
    and invented 'Pmc1307 et al. 2056' \u2014 five phantom citations in the archive."""
    assert find_ungrounded("Shown in (PMC13072056).", allowed_citations(EVIDENCE)) == []


def test_the_same_bad_citation_is_reported_once():
    bad = find_ungrounded(
        "A (Reinsberg et al., 2009). B (Reinsberg et al., 2009).",
        allowed_citations(EVIDENCE))
    assert len(bad) == 1


def test_the_retry_forbids_substituting_a_different_paper():
    """A model told to remove a citation must not swap in a listed paper to keep
    the sentence: that would attach a claim to evidence that does not make it."""
    bad = find_ungrounded("X (Reinsberg et al., 2009).", allowed_citations(EVIDENCE))
    msg = retry_instruction(bad)
    assert "do not substitute a different paper" in msg.lower()
    assert "remove the point" in msg
