"""
NO-07 and NO-08: the wording audit, and the Terms appendix.

NO-07 gates NO-08: an appendix built over wording that does not match the
vocabulary would list terms that are not the ones on the page.

The audit RUNS over this repository, so the counts below are facts about the
tree it ran in, not thresholds. The tests assert the audit's behaviour — that
it finds a near miss, that it does not report code as wording, that a scheme
with no occurrence is reported — and record the counts found on 2026-12-11 in
the report rather than pinning them here, where a legitimate edit elsewhere
would turn them into a failure.
"""

from __future__ import annotations

from pathlib import Path

from backend.synthesis.terms_appendix import TermCollector
from backend.vocab import wording_audit as wa
from backend.vocab.terms import SCHEMES


def test_a_near_miss_is_found_and_names_the_term(tmp_path: Path):
    root = tmp_path
    (root / "backend" / "synthesis").mkdir(parents=True)
    (root / "backend" / "synthesis" / "page.py").write_text(
        'LABEL = "not specified"\nOK = "Not Specified"\n', encoding="utf-8")
    misses = wa.near_misses(root)
    assert [m["written"] for m in misses] == ["not specified"]
    assert misses[0]["term"] == "Not Specified"
    assert misses[0]["scheme"] in SCHEMES


def test_code_is_not_reported_as_wording(tmp_path: Path):
    root = tmp_path
    (root / "backend" / "api").mkdir(parents=True)
    (root / "backend" / "api" / "app.py").write_text(
        'log = ", user["\ntemplate = "{user}"\nurl = "https://example.org/user"\n',
        encoding="utf-8")
    assert wa.near_misses(root) == []


def test_an_unqualified_claim_word_is_reported_and_a_qualified_one_is_not(tmp_path: Path):
    root = tmp_path
    (root / "frontend" / "src").mkdir(parents=True)
    (root / "frontend" / "src" / "Card.tsx").write_text(
        'const a = "validated";\nconst b = "checked in Ponder by a curator";\n'
        'const c = "AI-drafted, not expert reviewed";\n', encoding="utf-8")
    found = wa.unqualified_claims(root)
    assert [f["written"] for f in found] == ["validated"]


def test_the_audit_runs_over_the_repository_and_returns_all_three_parts():
    result = wa.audit()
    assert set(result) == {"near_misses", "unqualified_claims", "coverage"}
    assert set(result["coverage"]) == set(SCHEMES)
    assert isinstance(result["near_misses"], list)
    assert "# Wording audit" in wa.as_markdown(result)


# ── NO-08 ────────────────────────────────────────────────────────────────────

def test_a_term_renders_as_label_plus_linked_id():
    collector = TermCollector()
    rendered = collector.render(label="cell population proliferation",
                                curie="GO:0008283")
    assert rendered == ("cell population proliferation "
                        "([GO:0008283](http://purl.obolibrary.org/obo/GO_0008283))")


def test_an_unmapped_value_says_so_rather_than_inventing_an_id():
    collector = TermCollector()
    assert collector.render(label="", free_text="Sprague-Dawley rat") == (
        "Sprague-Dawley rat (unmapped)")
    assert collector.terms()[0]["mapped"] is False


def test_the_appendix_lists_exactly_the_terms_used():
    """*Done when:* the appendix lists exactly the terms used in the report."""
    collector = TermCollector()
    body = [
        "The key event is " + collector.render(
            label="cell population proliferation", curie="GO:0008283") + ".",
        "Measured in " + collector.render(
            label="Rattus norvegicus", curie="NCBITaxon:10116") + ".",
        "Confidence " + collector.render_vocabulary(
            scheme="confidence", notation="Moderate") + ".",
    ]
    appendix = collector.appendix()
    used = {entry["curie"] for entry in collector.terms()}
    assert used == {"GO:0008283", "NCBITaxon:10116", "confidence:Moderate"}
    for curie in used:
        assert curie in appendix
    # Nothing the report did not use appears in the appendix.
    assert "GO:0006915" not in appendix
    assert "High" not in appendix
    assert all(curie in " ".join(body) or curie.startswith("confidence")
               for curie in used)


def test_a_report_with_no_terms_gets_an_appendix_that_says_so():
    assert "No controlled term" in TermCollector().appendix()


def test_an_unpinned_prefix_renders_without_a_link_rather_than_a_broken_one():
    collector = TermCollector()
    rendered = collector.render(label="something", curie="NOTAPREFIX:1")
    assert rendered == "something (NOTAPREFIX:1)"
    assert "](" not in rendered
