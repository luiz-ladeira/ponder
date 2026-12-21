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
    assert short_citation(meta, "PMC8944900") == "Bourner & Muro, 2022"
    assert short_citation(meta, "PMC8944900", parenthetical=True) == "Bourner and Muro (2022)"
    meta["authors"].append("Roe K")
    assert short_citation(meta, "PMC8944900") == "Bourner et al., 2022"
    assert short_citation(meta, "PMC8944900", parenthetical=True) == "Bourner et al. (2022)"


def test_unknown_paper_is_cited_by_pmcid_not_guessed():
    # The fallback must stay visible: a paper whose record was never retrieved
    # is cited by the only identity the run holds.
    assert short_citation(None, "PMC10257548") == "PMC10257548 (record not retrieved)"
    assert short_citation({"authors": [], "year": "2023"}, "PMC1") == "PMC1 (record not retrieved)"


def test_extraction_prompt_states_the_label_when_known():
    from backend.assessment import prompts
    p = prompts.build_paper_dossier_prompt(
        up="a", dn="b", ker_id="1", pmcid="PMC8944900",
        paper_body="[§0 | x | Intro] text", citation="Bourner et al. (2022)",
    )
    assert "## PAPER PMC8944900 — Bourner et al. (2022) — FULL TEXT" in p
    assert "Cite this paper as: Bourner et al. (2022)." in p
    assert "do not infer an author or year" in p


def test_extraction_prompt_says_so_when_the_label_is_unknown():
    from backend.assessment import prompts
    p = prompts.build_paper_dossier_prompt(
        up="a", dn="b", ker_id="1", pmcid="PMC999",
        paper_body="[§0 | x | Intro] text",
    )
    assert "## PAPER PMC999 — FULL TEXT" in p
    assert "Cite this paper as: PMC999 (record not retrieved)" in p
    assert "not supplied" not in p.lower()


def test_scrub_rewrites_the_models_own_excuses():
    from backend.assessment.citations import scrub_missing_record_phrases as scrub
    assert scrub("Unattributed review (author not supplied)", "PMC1") == "PMC1 (record not retrieved)"
    assert (scrub("Study record PMC13666650 (author and year not supplied)", "PMC13666650")
            == "Study record PMC13666650 (record not retrieved)")
    assert scrub("Bourner et al. (2022) measured it", "PMC1") == "Bourner et al. (2022) measured it"


def test_scrub_payload_reaches_nested_strings():
    from backend.assessment.citations import scrub_payload
    out = scrub_payload({"a": [{"b": "x (year not available)"}], "n": 3}, "PMC1")
    assert out == {"a": [{"b": "x (record not retrieved)"}], "n": 3}


def test_old_fallback_wordings_are_gone_from_owned_files():
    """One wording for a missing record; the model is never offered the old ones."""
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2] / "backend"
    owned = [*root.glob("assessment/*.py"), *root.glob("retrieval/*.py"),
             *root.glob("sources/*.py"), *root.glob("catalogue/*.py"),
             *root.glob("agent/*.py"), *root.glob("synthesis/*.py"), root / "api" / "app.py"]
    old = ("not supplied", "Unattributed", '"n.d."', "{pmcid}, {year}")
    skip = {"citations.py"}   # defines the scrubber that names them
    hits = [f"{f.name}: {w}" for f in owned if f.name not in skip
            for w in old if w in f.read_text(encoding="utf-8")]
    assert not hits, hits


def test_parse_metadata_reads_collective_name_and_author_string():
    from backend.retrieval.epmc import _parse_metadata
    group = _parse_metadata({"pmcid": "PMC5", "pubYear": "2024", "authorList": {
        "author": [{"collectiveName": "OECD Working Group"}]}})
    assert group.authors == ["OECD Working Group"]
    flat = _parse_metadata({"pmcid": "PMC6", "authorString": "Bourner LA, Muro I."})
    assert flat.authors == ["Bourner LA", "Muro I"]


def test_backfill_fills_empty_rows_and_study_record_papers(monkeypatch):
    from types import SimpleNamespace as NS
    from backend.assessment.assessor import KERAssessor
    from backend.retrieval import epmc

    def Found(pmcid):
        return epmc.ArticleMetadata(pmcid, "9", "T", ["Bourner LA"], "J", "2022", None)

    asked = []
    monkeypatch.setattr(epmc, "fetch_metadata_for_pmcids",
                        lambda ids: asked.extend(ids) or [Found(i) for i in ids])
    record = NS(
        articles_metadata=[{"pmcid": "PMC1", "authors": [], "year": None, "licence": "cc_by_nc"}],
        statements=[NS(span=NS(pmcid="PMC1"))],
        study_records=[NS(pmcid="PMC2")],
    )
    KERAssessor._fill_missing_article_metadata(NS(), record, extra_pmcids=["PMC3"])
    assert sorted(asked) == ["PMC1", "PMC2", "PMC3"]
    held = {m["pmcid"]: m for m in record.articles_metadata}
    assert held["PMC1"]["authors"] == ["Bourner LA"] and held["PMC1"]["year"] == "2022"
    assert held["PMC1"]["licence"] == "cc_by_nc"          # the row's own licence is kept
    assert len(record.articles_metadata) == 3


def test_relabelled_gives_apa_in_text_for_two_and_many_authors():
    from types import SimpleNamespace
    from backend.assessment.citations import relabelled
    rec = SimpleNamespace(articles_metadata=[
        {"pmcid": "PMC1", "authors": ["Xu J", "Wang L"], "year": 2026, "title": "A"},
        {"pmcid": "PMC2", "authors": ["Xu J", "Wang L", "Li K"], "year": 2026, "title": "B"}],
        statements=[], topic_results={})
    out = relabelled([{"pmcid": "PMC1", "label": "Xu et al. 2026"}, {"pmcid": "PMC2", "label": "x"}], rec)
    assert [r["label"] for r in out] == ["Xu & Wang, 2026", "Xu et al., 2026"]
