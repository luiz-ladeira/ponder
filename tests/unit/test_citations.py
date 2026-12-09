"""Citations: one label per paper, and never an invented one.

Regression cover for the reference labels that rendered as
"PMC8944900 (author/year not stated in passages)" — the full-paper extraction
prompt asked the model for an "Author Year" label while supplying only a PMCID.
"""

from __future__ import annotations

import pytest

from backend.assessment.citations import short_citation, surname


@pytest.mark.parametrize("raw,expected", [
    ("Bourner LA", "Bourner"),          # Europe PMC form: "Surname Initials"
    ("van der Berg AB", "van der Berg"),  # multi-word surname kept whole
    ("John Smith", "Smith"),            # "Given Surname" form
    ("Ondrova K", "Ondrova"),
    ("Smith", "Smith"),
    ("", ""),
])
def test_surname(raw, expected):
    assert surname(raw) == expected


def test_single_author_has_no_et_al():
    assert short_citation({"authors": ["Ondrova K"], "year": "2023"}, "PMC1") == "Ondrova, 2023"


def test_multiple_authors_get_et_al():
    meta = {"authors": ["Bourner LA", "Muro I"], "year": "2022"}
    assert short_citation(meta, "PMC8944900") == "Bourner et al., 2022"
    assert short_citation(meta, "PMC8944900", parenthetical=True) == "Bourner et al. (2022)"


def test_unknown_paper_is_cited_by_pmcid_not_guessed():
    # The fallback must stay visible: a paper whose record was never retrieved
    # is cited by the only identity the run holds.
    assert short_citation(None, "PMC10257548") == "PMC10257548, n.d."
    assert short_citation({"authors": [], "year": "2023"}, "PMC1") == "PMC1, 2023"


def test_extraction_prompt_states_the_label_when_known():
    from backend.assessment import prompts
    p = prompts.build_paper_dossier_prompt(
        up="a", dn="b", ker_id="1", ker_description="", pmcid="PMC8944900",
        paper_body="[§0 | x | Intro] text", citation="Bourner et al. (2022)",
    )
    assert "## PAPER PMC8944900 — Bourner et al. (2022) — FULL TEXT" in p
    assert "Cite this paper as: Bourner et al. (2022)." in p
    assert "do not infer an author or year" in p


def test_extraction_prompt_says_so_when_the_label_is_unknown():
    from backend.assessment import prompts
    p = prompts.build_paper_dossier_prompt(
        up="a", dn="b", ker_id="1", ker_description="", pmcid="PMC999",
        paper_body="[§0 | x | Intro] text",
    )
    assert "## PAPER PMC999 — FULL TEXT" in p
    assert "Use the\nPMCID alone as its reference label" in p
