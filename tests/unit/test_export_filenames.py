"""UX-11, the other half: every name Ponder writes goes through the grammar.

``tests/unit/test_export_names.py`` proves the grammar is sound. This file
proves it is *used* — which is the part that actually failed before, because the
grammar's absence was never the problem. The problem was that there was no
single place to build a name, so fifteen places built their own and nobody could
see them all at once.

So the tests here are enumerations, not examples. They walk the bundle builders
and the backend source tree and fail when a name appears that the one module did
not build. Two of them carry an explicit, shrinking list of the sites that still
build their own names: those live in files this change does not own, and naming
them in a test is how the obligation stays visible instead of becoming a comment
nobody reads.

All offline. No model call, no network, no running app.
"""

from __future__ import annotations

import ast
import re
from datetime import datetime
from pathlib import Path

import pytest

from backend.agent import aop_orchestrator as orch
from backend.agent import ke_orchestrator as ko
from backend.ingestion import AopWikiSnapshot, fetch_aop, fetch_ker
from backend.models.evaluation import (
    ConsiderationResult,
    EvaluationRecord,
    EvidenceConfidence,
    RunFingerprint,
    TailoredBHAssessment,
)
from backend.models.xsd_types import ConfidenceLevel
from backend.synthesis.aopwiki_page import build_aopwiki_page_bundle
from backend.synthesis.export_names import EXPORT_KINDS, export_filename, subject_of
from backend.synthesis.ke_page import build_ke_proposal_bundle

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"
BACKEND = Path(__file__).resolve().parents[2] / "backend"

GRAMMAR = re.compile(
    r"^ponder_[A-Za-z0-9-]+_[a-z-]+_v\d+_(\d{8}T\d{4}Z|undated)\.[a-z0-9]+$")

#: Entry paths inside a proposal ZIP that deliberately do NOT follow the
#: grammar. A ZIP entry path is a contract with whatever script reads the
#: bundle, and these are the entries a script is likeliest to have hardcoded,
#: so they keep their names. ``docs/EXPORTS.md`` states the same split.
FIXED_ENTRIES = {
    "proposal.htm", "AOP-Wiki.htm", "README.md", "PROVENANCE.txt",
    "origins.csv", "prov.jsonld", "fields.csv", "XML_NOT_EXPORTED.txt",
}


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def aop_record(snapshot):
    return orch.build_record_from_structure(fetch_aop("42", snapshot), snapshot=snapshot)


def _axis(text: str, rating: str) -> ConsiderationResult:
    return ConsiderationResult(
        rating=ConfidenceLevel(rating),
        evidence_confidence=EvidenceConfidence.MODERATE,
        narrative=text, uncertainties="What is unresolved.")


@pytest.fixture()
def ker_record(aop_record, snapshot):
    link = aop_record.ker_links[0]
    return EvaluationRecord(
        id="11111111-2222-4333-8444-555555555555",
        ker_id=link.ker_id, version=2,
        aop_wiki_snapshot_version=aop_record.snapshot_version,
        ker_structure=fetch_ker(link.ker_id, snapshot),
        upstream_ke=aop_record.key_events[0].structure,
        downstream_ke=aop_record.key_events[1].structure,
        tailored_bh=TailoredBHAssessment(
            biological_plausibility=_axis("Plausibility.", "High"),
            empirical_support=_axis("Empirical.", "Moderate"),
            quantitative_understanding=_axis("Quantitative.", "Low"),
            overall_ker_woe=ConfidenceLevel.MODERATE,
            rollup_rationale="Why they combine."),
        run_fingerprint=RunFingerprint(
            llm_provider="anthropic", models={"verdict": "m-2"},
            code_version="0.3.0", git_commit="c74c6b7",
            recorded_at=datetime(2026, 12, 10, 9, 0, 0)),
    )


@pytest.fixture()
def ke_record(snapshot):
    return ko.build_ke_record("100", snapshot=snapshot)


# ── the bundles ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("which", ["ker", "ke"])
def test_every_stemmed_entry_in_a_bundle_follows_the_grammar(
        which, ker_record, ke_record):
    """The entries that used to carry an ad-hoc ``<kind>_<id>_v<n>`` stem.

    Three builders each invented their own: ``ker_31_v1.xml``, ``ke_100_v1.xml``,
    ``aop_42_v1_report.md``. Same artefact, three spellings, and the name told a
    reader nothing about when the assessment was made.
    """
    bundle = (build_aopwiki_page_bundle(ker_record) if which == "ker"
              else build_ke_proposal_bundle(ke_record))
    stemmed = [p for p in bundle
               if p not in FIXED_ENTRIES and not p.startswith("AOP-Wiki_files/")]
    assert stemmed, "the bundle carries no stemmed entry at all"
    for path in stemmed:
        assert GRAMMAR.match(path), f"{which} bundle entry {path!r} is off-grammar"


@pytest.mark.parametrize("which", ["ker", "ke"])
def test_the_fixed_entries_keep_their_names(which, ker_record, ke_record):
    """The other half of the promise: a script reading the ZIP keeps working."""
    bundle = (build_aopwiki_page_bundle(ker_record) if which == "ker"
              else build_ke_proposal_bundle(ke_record))
    for path in ("proposal.htm", "README.md", "PROVENANCE.txt", "origins.csv",
                 "prov.jsonld"):
        assert path in bundle, path


@pytest.mark.parametrize("which", ["ker", "ke"])
def test_the_xml_entry_is_the_one_the_readme_and_the_builder_agree_on(
        which, ker_record, ke_record):
    record = ker_record if which == "ker" else ke_record
    bundle = (build_aopwiki_page_bundle(ker_record) if which == "ker"
              else build_ke_proposal_bundle(ke_record))
    expected = export_filename(record, "aopwiki-xml", "xml")
    assert expected in bundle
    assert f"`{expected}`" in bundle["README.md"]


def test_a_bundles_entries_all_carry_the_same_subject_version_and_stamp(ker_record):
    """One artefact, several renditions: only the kind differs between them."""
    bundle = build_aopwiki_page_bundle(ker_record)
    stemmed = [p for p in bundle
               if p not in FIXED_ENTRIES and not p.startswith("AOP-Wiki_files/")]
    heads = {p.split("_")[1] for p in stemmed}
    tails = {p.rsplit("_", 2)[-2] + "_" + p.rsplit("_", 1)[-1].split(".")[0]
             for p in stemmed}
    assert heads == {subject_of(ker_record)}
    assert len(tails) == 1, tails


def test_the_readme_says_how_the_files_are_named(ker_record):
    """The undocumented convention is exactly how fifteen f-strings happened."""
    readme = build_aopwiki_page_bundle(ker_record)["README.md"]
    assert "ponder_<subject>_<kind>_v<version>_<stamp>.<ext>" in readme
    assert "docs/EXPORTS.md" in readme


# ── VZ-02: what the exports CONTAIN ───────────────────────────────────────────
#
# docs/EXPORTS.md section 5 makes a claim about every export: that no export
# carries the three Handbook calls without the Ponder roll-up, or the roll-up
# without the three calls. The styled KER page broke the second half of that
# claim — it printed the three axis ratings as section badges and printed the
# KER confidence summary nowhere, so the number the UI shows most prominently
# was absent from the one artefact a reviewer prints. These assertions are the
# claim, enforced. They live beside the naming tests because both are the
# export convention, and because test_export_names.py is pure unit tests with
# no record fixture.

def test_the_ker_page_carries_all_four_ratings(ker_record):
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html

    html = build_aopwiki_page_html(ker_record)
    for header in ("Biological plausibility (\u00a73G-i)",
                   "Empirical support (\u00a73G-ii)",
                   "Quantitative understanding (\u00a73I)"):
        assert header in html, header
    assert "OUTSIDE the Handbook" in html


def test_the_ker_page_shows_the_rollup_as_a_ponder_indicator_not_a_verdict(ker_record):
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html

    html = build_aopwiki_page_html(ker_record)
    # The fixture is High / Moderate / Low rolled up to Moderate: every value
    # must appear, so a renderer that shows only the roll-up fails here.
    assert "High" in html and "Moderate" in html and "Low" in html
    assert "not</strong> a Handbook element" in html
    assert "those are the headline result" in html
    assert "Why they combine." in html          # the roll-up rationale


def test_an_unrated_axis_says_not_assessed_rather_than_wearing_a_badge(ker_record):
    """Not assessed is not a rung on the scale, and must not be painted like one."""
    from backend.synthesis.aopwiki_page import _ponder_ratings_html

    ker_record.topic_results = {}
    ker_record.tailored_bh.quantitative_understanding = None
    ker_record.tailored_bh.essentiality = None
    block = _ponder_ratings_html(ker_record)
    assert "<em>not assessed</em>" in block
    assert 'badge">not assessed' not in block
    assert "It does not mean rated and found weak" in block


def test_a_record_with_no_assessment_renders_no_ratings_block(ker_record):
    from backend.synthesis.aopwiki_page import _ponder_ratings_html

    ker_record.tailored_bh = None
    assert _ponder_ratings_html(ker_record) == ""


# ── the source tree ───────────────────────────────────────────────────────────

def _python_files():
    return [p for p in BACKEND.rglob("*.py") if "__pycache__" not in p.parts]


def _code_literals(path: Path):
    """Every string and f-string in a module that is not a docstring.

    Parsed rather than grepped, and docstrings excluded, because this codebase
    documents its own defects in prose: ``app.py`` explains at length why
    ``filename="sample.zip"`` was wrong, and a grep cannot tell that
    explanation apart from the bug it describes.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)):
            body = getattr(node, "body", None)
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                docstrings.add(id(body[0].value))
    for node in ast.walk(tree):
        if id(node) in docstrings:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.lineno, node.value
        elif isinstance(node, ast.JoinedStr):
            yield node.lineno, ast.unparse(node)


def test_sample_zip_is_gone_from_the_backend():
    """UX-11's literal acceptance clause.

    ``filename="sample.zip"`` was sent for every AOP-Wiki ZIP of every
    evaluation, so every download saved under one name and the second silently
    became ``sample (1).zip``. The explanation of that bug is allowed to stay in
    the prose; the literal is not allowed to stay in the code.
    """
    offenders = [f"{path.name}:{line}" for path in _python_files()
                 for line, text in _code_literals(path) if "sample.zip" in text]
    assert offenders == [], offenders


#: Sites in ``backend/`` that still build an artefact name themselves, each with
#: the file that owns it and the line that replaces it. This list may only ever
#: SHRINK. The assertion is ``<=``, not ``==``, so landing one of these fixes
#: does not break the test, while adding a sixteenth f-string does.
#:
#:   backend/api/aop_routes.py     aop_<id>_v<n>.zip
#:       -> headers=export_names.content_disposition(record, "proposal", "zip")
#:   backend/api/ke_routes.py      ke_<id>_v<n>_proposal.zip
#:       -> headers=export_names.content_disposition(record, "proposal", "zip")
#:   backend/api/app.py            KER-log-<uuid8>.txt
#:       -> headers=export_names.content_disposition(record, "session-log", "txt")
#:   backend/synthesis/aop_page.py aop_<id>_v<n>{.xml,_report.md}
#:       -> export_names.export_filename(record, "aopwiki-xml"/"report")
#:   backend/agent/orchestrator.py ker_<id>_v<n>{.xml,_report.md}
#:       -> the CLI's on-disk output, not a download; same grammar would suit it
KNOWN_OFF_GRAMMAR_SITES = {
    "backend/api/aop_routes.py",
    "backend/api/ke_routes.py",
    "backend/api/app.py",
    "backend/synthesis/aop_page.py",
    "backend/agent/orchestrator.py",
    # A project's export zip and a project's methods CSV are not versioned
    # assessment records, so the record-based grammar has no subject for them.
    "backend/api/project_items_routes.py",
    "backend/api/catalogue_routes.py",
}

#: A literal file name inside a Content-Disposition header, or an f-string
#: carrying the ad-hoc ``_v<version>`` stem the three bundle builders invented.
_LITERAL_NAME = re.compile(r'filename="(?!\{)')
_ADHOC_STEM = re.compile(r"_v\{")


def test_no_new_place_builds_an_export_name_of_its_own():
    found = set()
    for path in _python_files():
        if path.name == "export_names.py":
            continue
        for _line, text in _code_literals(path):
            if _LITERAL_NAME.search(text) or _ADHOC_STEM.search(text):
                found.add(str(path.relative_to(BACKEND.parent)).replace("\\", "/"))
    assert found <= KNOWN_OFF_GRAMMAR_SITES, sorted(found - KNOWN_OFF_GRAMMAR_SITES)


#: Kinds passed to a Content-Disposition helper that the grammar does not know.
#: EMPTY, and it must stay empty.
#:
#: It briefly held ``{"aopwiki", "ker"}``: /aopwiki.html and /aopwiki.zip both
#: passed ``aopwiki`` and /xml passed ``ker``, none of which is in
#: ``EXPORT_KINDS``. ``export_filename`` raised on each, the helper's broad
#: ``except Exception`` caught the refusal, and the route fell back to its own
#: ad-hoc name -- so three routes reported themselves as using the shared builder
#: while using a different scheme, and the closed vocabulary that exists to
#: prevent exactly that was being silently overruled. They are now ``page``,
#: ``proposal`` and ``aopwiki-xml``, and the helper catches only ``ImportError``,
#: so a wrong kind raises in this test instead of degrading in production.
KNOWN_UNKNOWN_KINDS: set[str] = set()

_HELPER_CALL = re.compile(r'_download_headers\(\s*record,\s*"([a-z-]+)"')


def test_the_routes_pass_kinds_the_grammar_knows():
    app_py = (BACKEND / "api" / "app.py").read_text(encoding="utf-8")
    kinds = set(_HELPER_CALL.findall(app_py))
    assert kinds, "the header helper's call sites moved; update this regex"
    unknown = kinds - EXPORT_KINDS
    assert unknown <= KNOWN_UNKNOWN_KINDS, sorted(unknown - KNOWN_UNKNOWN_KINDS)
    assert not unknown, (
        "every Content-Disposition kind must be in the closed vocabulary; the "
        "allowance above is empty on purpose and may not grow")
