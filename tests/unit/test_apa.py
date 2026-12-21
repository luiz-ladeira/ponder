"""The APA 7 engine: in-text forms, reference layout, de-duplication, order, year letters."""

from backend.assessment import apa
from backend.assessment.apa import build_reference_list, format_in_text, format_reference, parse_authors
from backend.retrieval.epmc import _parse_metadata


def paper(authors, year="2020", **kw):
    return {"authors": authors, "year": year, "title": "A title", "journal": "J Tox",
            "volume": "12", "issue": "3", "pages": "45-67", "doi": "10.1/x", **kw}


def test_parse_authors_forms():
    a = parse_authors({"authors": ["Bourner LA", "van der Berg AB", "John Smith", "Smith, J. A.",
                                   "Jan van der Berg", "OECD Working Group"]})
    assert [(x.family, x.initials, x.org) for x in a] == [
        ("Bourner", "L. A.", False), ("van der Berg", "A. B.", False), ("Smith", "J.", False),
        ("Smith", "J. A.", False), ("van der Berg", "J.", False), ("OECD Working Group", "", True)]


def test_structured_authors_win_and_organisation_is_never_inverted():
    m = {"authors": ["x"], "authors_struct": [{"family": "Roe", "given": "Jean-Pierre"},
                                             {"org": "Tox Consortium"}]}
    assert [(a.family, a.initials, a.org) for a in parse_authors(m)] == [
        ("Roe", "J.-P.", False), ("Tox Consortium", "", True)]


def test_in_text_by_author_count():
    assert format_in_text(paper(["Smith J"])) == "Smith, 2020"
    assert format_in_text(paper(["Smith J", "Jones K"])) == "Smith & Jones, 2020"
    assert format_in_text(paper(["Smith J", "Jones K"]), narrative=True) == "Smith and Jones (2020)"
    assert format_in_text(paper(["Smith J", "Jones K", "Lee M"])) == "Smith et al., 2020"
    assert format_in_text(paper(["Smith J", "Jones K", "Lee M"]), narrative=True) == "Smith et al. (2020)"
    assert format_in_text(paper(["Smith J"]), suffix="b", page="p. 4") == "Smith, 2020b, p. 4"


def test_in_text_organisation_no_author_and_no_date():
    assert format_in_text(paper(["OECD Working Group"])) == "OECD Working Group, 2020"
    assert format_in_text(paper([], title="One two three four five six seven")
                          ) == '"One two three four five...", 2020'
    assert format_in_text(paper(["Smith J"], year=None)) == "Smith, n.d."
    assert format_in_text(paper(["Smith J"], year=None), suffix="a") == "Smith, n.d.-a"
    assert format_in_text({}) == ""


def test_reference_one_two_three_authors():
    assert format_reference(paper(["Smith J"])).text == (
        "Smith, J. (2020). A title. J Tox, 12(3), 45\u201367. https://doi.org/10.1/x")
    assert format_reference(paper(["Smith JM", "Jones K"])).text.startswith(
        "Smith, J. M., & Jones, K. (2020).")
    assert format_reference(paper(["Smith J", "Jones K", "Lee M"])).text.startswith(
        "Smith, J., Jones, K., & Lee, M. (2020).")


def test_twenty_and_twenty_one_authors():
    names = [f"Fam{i} A" for i in range(21)]
    t20 = format_reference(paper(names[:20])).text
    assert ", & Fam19, A. (2020)." in t20 and ". . ." not in t20
    t21 = format_reference(paper(names)).text
    assert "Fam18, A., . . . Fam20, A. (2020)." in t21 and "Fam19" not in t21


def test_organisation_and_no_author_references():
    assert format_reference(paper(["OECD Working Group"])).text.startswith("OECD Working Group. (2020). A title.")
    assert format_reference(paper([])).text.startswith("A title. (2020). J Tox, 12(3)")


def test_missing_year_volume_pages_are_omitted_not_invented():
    r = format_reference({"authors": ["Smith J"], "title": "T?", "journal": "J", "pmid": "7"})
    assert r.text == "Smith, J. (n.d.). T? J. https://pubmed.ncbi.nlm.nih.gov/7/"
    assert format_reference({"authors": ["Smith J"], "title": "T", "journal": "J",
                             "pmcid": "PMC9"}).text.endswith("https://europepmc.org/article/PMC/9")


def test_preprint_has_no_volume_or_pages():
    m = paper(["Smith J"], source="PPR", journal="bioRxiv")
    assert format_reference(m).text == "Smith, J. (2020). A title. bioRxiv. https://doi.org/10.1/x"
    assert format_reference(paper(["Smith J"], source="PPR", journal="PPR")).text.endswith("A title. https://doi.org/10.1/x")


def test_doi_is_normalised_but_case_kept():
    assert apa.normalise_doi("https://doi.org/10.1/AbC") == "10.1/AbC"
    assert apa.normalise_doi("doi: 10.1/AbC") == "10.1/AbC"
    assert format_reference(paper(["S J"], doi="https://dx.doi.org/10.1/AbC")).url == "https://doi.org/10.1/AbC"


def test_html_and_markdown_renderers():
    r = format_reference(paper(["Smith J"], title="A <3 & B title"))
    assert "<em>J Tox</em>, <em>12</em>(3)" in r.html and "A &lt;3 &amp; B title" in r.html
    assert '<a href="https://doi.org/10.1/x">' in r.html
    assert "*J Tox*, *12*(3)" in r.md and "[https://doi.org/10.1/x](https://doi.org/10.1/x)" in r.md


def test_list_sorts_dedupes_and_assigns_year_letters():
    metas = [
        {"pmcid": "PMC3", "authors": ["Zed Q"], "year": "2019", "title": "Zeta"},
        {"pmcid": "PMC1", "authors": ["Adams B"], "year": "2020", "title": "Beta", "doi": "10.1/b"},
        {"pmcid": "PMC2", "authors": ["Adams B"], "year": "2020", "title": "Alpha"},
        {"pmcid": "PMC4", "authors": ["Adams B"], "year": "2020", "title": "Beta again",
         "doi": "https://doi.org/10.1/B"},                      # same DOI as PMC1
        {"pmcid": "PMC5", "authors": ["Adams B"], "year": None, "title": "Undated"},
    ]
    out = build_reference_list(metas)
    assert list(out) == ["PMC5", "PMC2", "PMC1", "PMC4", "PMC3"]      # n.d. first, then year, title
    assert out["PMC4"] is out["PMC1"]
    assert out["PMC2"].suffix == "a" and out["PMC1"].suffix == "b"
    assert out["PMC2"].in_text == "Adams, 2020a"
    assert out["PMC1"].in_text_narrative == "Adams (2020b)"
    assert out["PMC1"].reference.text.startswith("Adams, B. (2020b). Beta.")
    assert out["PMC3"].suffix == "" and out["PMC5"].suffix == ""
    assert list(build_reference_list(metas, cited_order=["PMC3"])) == ["PMC3"]


def test_europe_pmc_record_carries_volume_pages_and_collective_author():
    m = _parse_metadata({
        "pmcid": "PMC5", "title": "T", "pubYear": "2024", "source": "MED", "pageInfo": "1-9",
        "journalInfo": {"volume": "7", "issue": "2", "journal": {"title": "J"}},
        "authorList": {"author": [{"firstName": "Ann", "lastName": "Roe"},
                                  {"collectiveName": "Tox Group"}]}})
    assert (m.volume, m.issue, m.pages) == ("7", "2", "1-9")
    assert m.authors_struct == [{"family": "Roe", "given": "Ann"}, {"org": "Tox Group"}]
    assert m.apa7_citation() == "Roe, A., & Tox Group. (2024). T. J, 7(2), 1\u20139. https://europepmc.org/article/PMC/5"


def test_europe_pmc_markup_in_a_title_becomes_plain_text():
    m = paper(["Smith J"], title="ACNP 61<sup>st</sup> Annual Meeting &amp; <i>more</i>")
    ref = format_reference(m)
    assert "ACNP 61st Annual Meeting & more." in ref.text
    assert "<sup>" not in ref.text and "<sup>" not in ref.html and "<sup>" not in ref.md
    assert "&amp; more" in ref.html
    assert format_in_text({"title": "ACNP 61<sup>st</sup> Meeting", "year": "2020"}) == '"ACNP 61st Meeting", 2020'


# ── escaped titles and year letters over the cited set ───────────────────────

_ESCAPED = ("Colorectal Carcinoma and &lt;i&gt;Clostridioides difficile&lt;/i&gt; Infection",
            "FOXP3&lt;sup&gt;+&lt;/sup&gt;")


def test_plain_title_decodes_then_strips_then_decodes_again():
    assert apa.plain_title(_ESCAPED[0]) == "Colorectal Carcinoma and Clostridioides difficile Infection"
    assert apa.plain_title(_ESCAPED[1]) == "FOXP3+"
    assert apa.plain_title("Fish &amp; <i>chips</i> &amp;amp; peas") == "Fish & chips & peas"


def test_escaped_titles_print_clean_in_text_md_and_html():
    for raw, clean in zip(_ESCAPED, ("Colorectal Carcinoma and Clostridioides difficile Infection",
                                     "FOXP3+")):
        ref = apa.format_reference({"authors": ["Xu J"], "year": 2026, "title": raw})
        assert clean in ref.text and clean in ref.md and "&" not in ref.text
        assert clean in ref.html and "&lt;" not in ref.html and "&amp;" not in ref.html


def test_year_letters_only_separate_works_in_the_list():
    a = {"pmcid": "PMC1", "authors": ["Zhu A"], "year": 2026, "title": "One"}
    b = {"pmcid": "PMC2", "authors": ["Zhu A"], "year": 2026, "title": "Two"}
    both = apa.build_reference_list([a, b])
    assert both["PMC1"].suffix == "a" and both["PMC2"].suffix == "b"
    cited = apa.build_reference_list([a, b], cited_order=["PMC2"])
    assert list(cited) == ["PMC2"] and cited["PMC2"].suffix == ""
    assert cited["PMC2"].in_text == "Zhu, 2026" and "2026a" not in cited["PMC2"].reference.text
