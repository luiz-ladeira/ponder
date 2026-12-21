"""Binding assessment prose to the evidence behind it (plan phase 1).

An assessment narrative cites papers the way a paper does — "(Andersen et al.,
2026, narrative review)" — which tells a reader which SOURCE supports a sentence
but not which grounded statement, and gives an interface nothing to attach a card
to. The resolver turns those tokens into addressed anchors.

Checked here: the resolver is pure, it attaches only what the rating actually
read, an unmatched citation is counted and explained rather than dropped, and no
citation is ever published as a bare accession.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from backend.assessment.citations import (
    citation_is_identifier, display_citation, source_url,
)
from backend.assessment.evidence_anchors import (
    _CITATION, _clean_author, evidence_cards, resolve_anchors,
)
from backend.models import EvaluationRecord


#: Every path this module opens is resolved from the repository root, not from
#: the current working directory, so the module reports the same result from
#: wherever pytest is invoked.
_ROOT = Path(__file__).resolve().parents[2]

#: Archived evaluation runs (D-05). The directory is gitignored and is not part
#: of a checkout, so these tests say so by name instead of failing on an
#: IndexError.
_RUNS = _ROOT / "test_runs"


def _archived(pattern: str) -> EvaluationRecord:
    matches = sorted(_RUNS.glob(pattern))
    if not matches:
        pytest.skip(
            f"no archived run matching {pattern!r} in {_RUNS}; test_runs/ is "
            "untracked (D-05), so this assertion has no input on a clean checkout"
        )
    with open(matches[0], encoding="utf-8") as fh:
        return EvaluationRecord(**json.load(fh))


# ── what counts as a citation ────────────────────────────────────────────────

@pytest.mark.parametrize("text,expected", [
    ("(Andersen et al., 2026, narrative review)", True),
    ("(Smith, 2019)", True),
    ("(Doe et al., 2020; Roe, 2021)", True),
    # a parenthesis with no year is prose, not a citation
    ("(aromatase)", False),
    ("(E2 synthesis by granulosa cells)", False),
    ("(17\u03b1-hydroxylase/17,20-lyase activity)", False),
])
def test_only_a_year_bearing_parenthesis_is_a_citation(text, expected):
    assert bool(_CITATION.search(text)) is expected


def test_a_compound_surname_survives_normalisation():
    """Comparing only the final token would match "Berg" against "van der Berg"
    and miss every compound name, so both halves normalise the same way."""
    assert _clean_author("van der Berg et al.") == "van der berg"
    assert _clean_author("Andersen et al.,") == "andersen"
    assert _clean_author("Smith and colleagues") == "smith"


# ── the citation form Luiz specified ─────────────────────────────────────────

def test_a_citation_reads_as_surname_et_al_year():
    meta = {"authors": ["Claus Yding Andersen", "Liv la Cour Poulsen", "Ana Roe"],
            "year": "2026", "pmid": "42344416"}
    assert display_citation(meta, "PMC13286851") == "Andersen et al., 2026"
    assert display_citation({"authors": ["Jane Smith"], "year": "2019"}, "PMC1") == "Smith, 2019"


def test_a_citation_links_to_pubmed_and_never_fabricates_the_url():
    """PubMed is the record a reader expects behind an author-year citation. A
    PubMed URL built from a PMCID would resolve to the wrong record or to nothing,
    so a paper with no PMID links to its Europe PMC article page instead."""
    assert source_url({"pmid": "42344416"}, "PMC13286851") == (
        "https://pubmed.ncbi.nlm.nih.gov/42344416/")
    assert source_url({}, "PMC13286851") == "https://europepmc.org/article/PMC/13286851"
    assert source_url({}, "") == ""


def test_an_unretrieved_record_yields_no_citation_rather_than_an_invented_one():
    """Inventing an author to satisfy a format would be worse than showing none."""
    assert display_citation(None, "PMC1") == ""
    assert display_citation({"authors": [], "year": "2026"}, "PMC1") == ""


def test_a_bare_accession_is_recognised_as_not_a_citation():
    assert citation_is_identifier("PMC8944900, 2026") is True
    assert citation_is_identifier("Andersen et al., 2026") is False


# ── the resolver, against real stored records ────────────────────────────────

def test_every_anchor_addresses_real_text_in_its_own_narrative():
    rec = _archived("KER302_r1_record.json")
    anchors, _ = resolve_anchors(rec)
    assert anchors, "the archived narratives do carry citations"
    for a in anchors:
        narrative = rec.topic_results[a.topic_key].narrative
        assert 0 <= a.char_start < a.char_end <= len(narrative)
        span = narrative[a.char_start:a.char_end]
        if a.level == "accession":
            # An accession anchor exists precisely so the rendered label DIFFERS
            # from the text it replaces: the prose wrote a database identifier and
            # the reader should be shown an author and a year.
            assert re.search(r"PMC\d{5,}|PMID", span, re.I), span
            if a.pmcid and not a.unresolved_reason.startswith("The prose cites the"):
                assert a.pmcid.lower() not in a.label.lower(), (
                    "a resolved accession must render as a citation, not the accession")
        else:
            # the span must contain the author the label names
            assert _clean_author(a.label).split()[0] in span.lower()


def test_an_anchor_only_cites_statements_from_its_own_topic_slice():
    """The panel must not claim the narrative rests on evidence no rating call
    saw: an axis can hold hundreds of admitted statements and a rating that read
    thirty."""
    rec = _archived("KER302_r1_record.json")
    anchors, _ = resolve_anchors(rec)
    by_id = {s.id: s for s in rec.statements}
    for a in anchors:
        tr = rec.topic_results[a.topic_key]
        slice_ids = set((tr.supporting_statement_ids or [])
                        + (tr.counter_statement_ids or []))
        for sid in a.statement_ids:
            assert sid in by_id
            if slice_ids:
                assert sid in slice_ids, f"{a.topic_key} cites evidence outside its slice"


def test_an_anchor_never_cites_a_paper_outside_the_corpus():
    rec = _archived("KER302_r1_record.json")
    anchors, _ = resolve_anchors(rec)
    corpus = set(rec.pmcids_retrieved or [])
    for a in anchors:
        if a.pmcid:
            assert a.pmcid in corpus


def test_an_unmatched_citation_is_counted_and_explained_not_dropped():
    """A narrative citing a paper whose statements the rating never read is a real
    traceability gap. Rendering fewer markers than the prose has citations, with no
    indication why, would hide it."""
    rec = _archived("KER302_r1_record.json")
    anchors, report = resolve_anchors(rec)
    for a in anchors:
        if not a.resolved and not a.redundant:
            assert a.unresolved_reason, "an unresolved anchor must say why"
    for topic, r in report.items():
        counted = r["citations_resolved"] + r["citations_unresolved"]
        # A redundant accession is the SAME citation written a second way: it is
        # deleted from the rendered prose, so it must not inflate the count of
        # citations this narrative makes.
        assert counted == sum(1 for a in anchors
                              if a.topic_key == topic and not a.redundant)


def test_an_accession_beside_its_own_author_year_citation_is_deleted():
    """The prose writes "(PMC13647156; Niu et al., 2026)" \u2014 one source, two
    forms. The accession form is the one a reader should never be shown, and
    marking it separately would give two markers for one citation."""
    rec = _archived("KER302_r1_record.json")
    anchors, _ = resolve_anchors(rec)
    redundant = [a for a in anchors if a.redundant]
    assert redundant, "the archived narratives do print accessions beside citations"
    for a in redundant:
        narrative = rec.topic_results[a.topic_key].narrative
        span = narrative[a.char_start:a.char_end]
        assert re.search(r"PMC\d{5,}|PMID", span, re.I), span
        assert a.label == "", "a deleted span has nothing to render"
        # the separator it was joined with goes too, so no "(; Niu et al., 2026)"
        rendered = narrative[:a.char_start] + narrative[a.char_end:]
        assert "(;" not in rendered and "( ;" not in rendered
        # and the paper it names is still cited, by its author and year
        assert any(b.pmcid == a.pmcid and not b.redundant
                   and b.topic_key == a.topic_key for b in anchors)


def test_no_card_publishes_a_bare_accession_as_its_citation():
    rec = _archived("KER302_r1_record.json")
    anchors, _ = resolve_anchors(rec)
    for card in evidence_cards(rec, anchors).values():
        assert not citation_is_identifier(card["citation"]), card["citation"]
        assert card["verbatim_quote"], "a card without its quote is not evidence"


def test_the_resolver_is_pure():
    """It runs on read. A future edit that mutated the record here would corrupt
    stored evidence every time a reader opened the page."""
    rec = _archived("KER302_r1_record.json")
    before = rec.model_dump_json()
    anchors, _ = resolve_anchors(rec)
    evidence_cards(rec, anchors)
    assert rec.model_dump_json() == before


def test_cross_axis_topics_resolve_at_all():
    """No statement carries consideration_key='ker_description', so restricting a
    synthesis to its own key found nothing and every citation in the longest
    narrative on the page read as unresolved."""
    rec = _archived("KER302_r1_record.json")
    _, report = resolve_anchors(rec)
    cross = {k: v for k, v in report.items()
             if k in ("ker_description", "taxonomic_applicability",
                      "sex_applicability")}
    assert cross, "the archived record has cross-axis narratives"
    assert any(v["citations_resolved"] > 0 for v in cross.values())


# ── validating from the panel ────────────────────────────────────────────────

def test_rejecting_a_statement_removes_it_from_the_evidence_but_not_from_view():
    """An operator can accept or reject a statement from the evidence panel, and
    the two consequences must both hold: the statement stops being evidence, and
    it stays visible so the decision can be seen and undone. A rejection that
    made the card vanish would be a one-way door in a review interface."""
    from backend.models import StatementStatus

    rec = _archived("KER302_r1_record.json")
    before, _ = resolve_anchors(rec)
    bound = next(a for a in before if a.statement_ids)
    victim = bound.statement_ids[0]
    topic = bound.topic_key

    stmt = next(s for s in rec.statements if s.id == victim)
    stmt.status = StatementStatus.REJECTED

    after, report = resolve_anchors(rec)
    same = next(a for a in after
                if a.topic_key == topic and a.char_start == bound.char_start)
    assert victim not in same.statement_ids, "a rejected statement is not evidence"
    assert victim in same.rejected_statement_ids, "but it is still shown"

    # and its card is still built, so the panel can render it struck through
    cards = evidence_cards(rec, after)
    assert victim in cards
    assert cards[victim]["status"] == "rejected"

    # a rejected statement never inflates a resolved count
    assert all(victim not in a.statement_ids for a in after)
    assert sum(r["citations_resolved"] for r in report.values()) <= sum(
        r["citations_resolved"] for r in resolve_anchors(_archived(
            "KER302_r1_record.json"))[1].values())


def test_rejecting_every_statement_of_a_citation_reports_it_as_rejected():
    """The panel distinguishes "the rating never read this paper" from "the
    operator rejected everything it said". The second is a different fact about
    the assessment and gets its own count."""
    from backend.models import StatementStatus

    rec = _archived("KER302_r1_record.json")
    before, _ = resolve_anchors(rec)
    bound = next(a for a in before if a.statement_ids and a.pmcid)
    for s in rec.statements:
        if s.span and s.span.pmcid == bound.pmcid:
            s.status = StatementStatus.REJECTED

    after, report = resolve_anchors(rec)
    same = next(a for a in after
                if a.topic_key == bound.topic_key
                and a.char_start == bound.char_start)
    assert not same.statement_ids
    assert "rejected during validation" in same.unresolved_reason
    assert report[bound.topic_key]["citations_rejected"] >= 1


# ── claim-level binding (plan phase 3) ───────────────────────────────────────

def _topic_with_narrative(rec):
    return next(k for k, tr in rec.topic_results.items()
                if (getattr(tr, "narrative", "") or "").strip()
                and getattr(tr, "supporting_statement_ids", None))


def test_a_published_claim_binds_its_own_sentence_and_silences_the_citations():
    """Claim level is the stronger statement — "this sentence rests on these
    statements" rather than "this paper is cited nearby" — so where a rating
    published claims they carry the markers and the citations inside them stop
    carrying their own. Two markers for one sentence would double-count."""
    rec = _archived("KER302_r1_record.json")
    key = _topic_with_narrative(rec)
    tr = rec.topic_results[key]
    sentence = tr.narrative.split(". ")[0] + "."
    tr.narrative_claims = [{
        "text": sentence,
        "statement_ids": tr.supporting_statement_ids[:2],
        "not_characterised": False,
    }]

    anchors, report = resolve_anchors(rec)
    claims = [a for a in anchors if a.level == "claim" and a.topic_key == key]
    assert len(claims) == 1
    c = claims[0]
    assert rec.topic_results[key].narrative[c.char_start:c.char_end] == sentence
    assert c.statement_ids == tr.supporting_statement_ids[:2]
    assert c.replace_span is False, "a claim's sentence is kept, not replaced"
    assert c.marker is True
    # every citation in THIS topic now links without marking
    assert all(a.marker is False for a in anchors
               if a.topic_key == key and a.level != "claim")
    # other topics are untouched — the fallback is per topic, not per record
    assert any(a.marker for a in anchors if a.topic_key != key)
    assert report[key]["level"] == "claim"
    assert report[key]["claims_bound"] == 1


def test_a_claim_whose_text_is_not_in_the_narrative_is_dropped():
    """A claim is placed by finding its text. Placing one approximately would
    attach a marker to a sentence the rating never said rests on that evidence."""
    rec = _archived("KER302_r1_record.json")
    key = _topic_with_narrative(rec)
    rec.topic_results[key].narrative_claims = [
        {"text": "A sentence that appears nowhere in this narrative.",
         "statement_ids": rec.topic_results[key].supporting_statement_ids[:1]},
    ]
    anchors, _ = resolve_anchors(rec)
    assert not [a for a in anchors if a.level == "claim"]


def test_an_uncharacterised_claim_is_anchored_and_explained_not_hidden():
    """A claim resting on nothing is the finding the contract exists to surface,
    so it gets an anchor with no statements and a reason, not silence."""
    rec = _archived("KER302_r1_record.json")
    key = _topic_with_narrative(rec)
    tr = rec.topic_results[key]
    sentence = tr.narrative.split(". ")[0] + "."
    tr.narrative_claims = [
        {"text": sentence, "statement_ids": [], "not_characterised": True}]
    anchors, report = resolve_anchors(rec)
    c = next(a for a in anchors if a.level == "claim")
    assert c.statement_ids == []
    assert "resting on no statement" in c.unresolved_reason
    assert report[key]["claims_total"] == 1
    assert report[key]["claims_bound"] == 0


def test_a_claim_citing_a_statement_outside_the_evidence_does_not_bind_it():
    """A claim must not make the panel show evidence the assessment does not
    admit. An id that names no admitted statement is moved aside, not used."""
    rec = _archived("KER302_r1_record.json")
    key = _topic_with_narrative(rec)
    tr = rec.topic_results[key]
    sentence = tr.narrative.split(". ")[0] + "."
    tr.narrative_claims = [
        {"text": sentence, "statement_ids": ["not-a-real-statement-id"]}]
    anchors, _ = resolve_anchors(rec)
    c = next(a for a in anchors if a.level == "claim")
    assert c.statement_ids == []
    assert c.rejected_statement_ids == ["not-a-real-statement-id"]


def test_records_without_claims_keep_the_citation_level_binding():
    """The 61 stored evaluations have no claims, and must keep working."""
    rec = _archived("KER302_r1_record.json")
    anchors, report = resolve_anchors(rec)
    assert not [a for a in anchors if a.level == "claim"]
    assert all(a.marker for a in anchors if not a.redundant)
    assert all(r.get("level", "citation") == "citation" for r in report.values())


# ── marker / card correspondence (plan phase 4) ──────────────────────────────

def _payload(rec):
    """What the endpoint returns, built the way the endpoint builds it."""
    from backend.assessment.evidence_anchors import unanchored_by_topic
    anchors, report = resolve_anchors(rec)
    unanchored = unanchored_by_topic(rec, anchors)
    cards = evidence_cards(
        rec, anchors, {sid for ids in unanchored.values() for sid in ids})
    return anchors, report, unanchored, cards


@pytest.mark.parametrize("claim_level", [False, True])
def test_every_marker_has_a_card_and_every_card_a_marker(claim_level):
    """The interface draws a marker from an anchor and a card from the card map.
    A marker whose card is missing is a control that opens nothing; a card no
    marker reaches is evidence the reader cannot get to from the text."""
    rec = _archived("KER302_r1_record.json")
    if claim_level:
        key = _topic_with_narrative(rec)
        tr = rec.topic_results[key]
        tr.narrative_claims = [{
            "text": tr.narrative.split(". ")[0] + ".",
            "statement_ids": tr.supporting_statement_ids[:3],
        }]
    anchors, _, unanchored, cards = _payload(rec)

    for a in anchors:
        for sid in a.statement_ids + a.rejected_statement_ids:
            assert sid in cards, f"{a.level} anchor points at a card that is absent"

    reachable = ({sid for a in anchors for sid in a.statement_ids}
                 | {sid for a in anchors for sid in a.rejected_statement_ids}
                 | {sid for ids in unanchored.values() for sid in ids})
    assert set(cards) <= reachable, "a card no marker or group reaches"

    if claim_level:
        assert any(a.level == "claim" and a.statement_ids for a in anchors)


@pytest.mark.parametrize("claim_level", [False, True])
def test_no_marker_points_outside_its_topics_selected_evidence(claim_level):
    """A marker claiming the text rests on evidence the rating never read would
    misrepresent what the rating was based on — the one error the panel must
    not be able to make."""
    rec = _archived("KER302_r1_record.json")
    key = _topic_with_narrative(rec)
    if claim_level:
        tr = rec.topic_results[key]
        tr.narrative_claims = [{
            "text": tr.narrative.split(". ")[0] + ".",
            # deliberately includes ids from ANOTHER topic's slice
            "statement_ids": tr.supporting_statement_ids[:2] + [
                i for k, o in rec.topic_results.items() if k != key
                for i in (o.supporting_statement_ids or [])[:2]
            ],
        }]
    anchors, _, _, _ = _payload(rec)
    for a in anchors:
        tr = rec.topic_results.get(a.topic_key)
        slice_ids = set((getattr(tr, "supporting_statement_ids", None) or [])
                        + (getattr(tr, "counter_statement_ids", None) or []))
        if not slice_ids:
            continue   # a topic that published no slice reads the whole pool
        for sid in a.statement_ids:
            assert sid in slice_ids, (
                f"{a.level} anchor on {a.topic_key} cites a statement the "
                f"rating never read")


def test_the_resolver_never_mutates_the_record_it_reads():
    """It runs on every read of the page. A resolver that edited stored evidence
    would rewrite the assessment by being looked at."""
    rec = _archived("KER302_r1_record.json")
    before = rec.model_dump_json()
    resolve_anchors(rec)
    resolve_anchors(rec)
    evidence_cards(rec, resolve_anchors(rec)[0])
    assert rec.model_dump_json() == before


def test_the_panel_is_gated_to_the_two_narrative_pages():
    """The plan scopes the panel to the KER page and the WoE evaluation. On any
    other section there is no narrative for evidence to be bound to, and a
    docked panel would take width from pages that need it."""
    src = (_ROOT / "frontend/src/App.tsx").read_text(encoding="utf-8")
    gate = re.search(r"const showEvidence = ([^\n]*\n[^\n]*)", src)
    assert gate, "the panel's render gate should be a single named condition"
    cond = gate.group(1)
    assert "'topics'" in cond and "'tailored'" in cond
    assert cond.count("section ===") == 2, "exactly two sections, named"


# ── citation disambiguation and reference form ───────────────────────────────

def test_two_papers_with_the_same_author_and_year_are_told_apart():
    """"Zhang et al. 2026" twice is two sources a reader cannot distinguish,
    and cannot tell from one source cited twice."""
    from backend.assessment.citations import _apply_disambiguation, display_citation
    idx = _apply_disambiguation({
        "PMC13203172": {"pmcid": "PMC13203172", "authors": ["Zhang W", "Li N", "Wu X"], "year": "2026"},
        "PMC12989541": {"pmcid": "PMC12989541", "authors": ["Zhang H", "Bi J", "Wu X"], "year": "2026"},
        "PMC12913061": {"pmcid": "PMC12913061", "authors": ["Niu Y"], "year": "2026"},
        "PMC11111111": {"pmcid": "PMC11111111", "authors": ["Zhang W"], "year": "2025"},
    })
    assert display_citation(idx["PMC12989541"], "") == "Zhang et al., 2026a"
    assert display_citation(idx["PMC13203172"], "") == "Zhang et al., 2026b"
    # a different year, and a different author, are not collisions
    assert display_citation(idx["PMC11111111"], "") == "Zhang, 2025"
    assert display_citation(idx["PMC12913061"], "") == "Niu, 2026"


def test_the_suffix_is_stable_whatever_order_the_papers_arrive_in():
    """The same suffix has to appear in the narrative, the panel, the
    reference list and the export, which build in different orders."""
    from backend.assessment.citations import _apply_disambiguation
    a = {"pmcid": "PMC2", "authors": ["Zhang W"], "year": "2026"}
    b = {"pmcid": "PMC1", "authors": ["Zhang H"], "year": "2026"}
    one = _apply_disambiguation({"PMC2": dict(a), "PMC1": dict(b)})
    two = _apply_disambiguation({"PMC1": dict(b), "PMC2": dict(a)})
    assert one["PMC1"]["_suffix"] == two["PMC1"]["_suffix"] == "a"
    assert one["PMC2"]["_suffix"] == two["PMC2"]["_suffix"] == "b"


def test_a_reference_is_never_a_bare_accession():
    """An accession names a database row. A reference list that prints one is
    telling the reader nothing about whose work it is."""
    from backend.assessment.citations import is_wellformed_reference, reference_entry
    text, complete = reference_entry(None, "PMC12896029")
    assert complete is False
    assert is_wellformed_reference(text)
    assert text.startswith("Bibliographic record not retrieved")
    assert not is_wellformed_reference("PMC12896029")


def test_a_missing_record_is_reported_not_invented():
    """No author and no year are ever guessed to satisfy the format."""
    from backend.assessment.citations import reference_entry
    text, complete = reference_entry({"title": "A paper"}, "PMC1")
    assert complete is False
    assert "A paper" in text and "not retrieved" in text


def test_every_reference_in_a_stored_run_is_wellformed():
    """The regression this exists for: 19 bare accessions in one reference
    list of the stored assessments."""
    from backend.assessment.citations import (
        citation_index, is_wellformed_reference, reference_entry,
    )
    rec = _archived("KER302_r1_record.json")
    meta = citation_index(rec)
    pmcids = {s.span.pmcid for s in rec.statements if s.span}
    assert pmcids
    for pmcid in pmcids:
        text, _ = reference_entry(meta.get(pmcid), pmcid)
        assert is_wellformed_reference(text), pmcid
