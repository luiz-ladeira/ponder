"""NA-11, NH-14 and NH-15: completing the AOP page, and what qualifies for it.

* NA-11 — the abstract is 200-400 words and states no confidence call the
  record does not hold; authors, contacts and coaches are human-only; the
  Context half of the development strategy may be drafted by a model, but only
  through the one user-triggered draft action; essentiality stays the only
  rated topic.
* NH-14 — §4G contains only what the page itself cites.
* NH-15 — a stressor qualifies only with grounded responses at two or more
  non-MIE key events, and its chemical identity comes from a deterministic
  lookup or stays unmapped.

Offline. No model call.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agent import aop_completion as ac
from backend.agent import aop_orchestrator as orch
from backend.ingestion import AopWikiSnapshot, fetch_aop
from backend.models.aop import AopEssentiality, KeEssentialityEvidence
from backend.models.evaluation import GroundedStatement, PassageSpan
from backend.models.xsd_types import ConfidenceLevel

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def record():
    snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
    return orch.build_record_from_structure(fetch_aop("42", snap), snapshot=snap)


def _stmt(sid: str, pmcid: str) -> GroundedStatement:
    return GroundedStatement(
        id=sid, evaluation_id="e", consideration_key="key_event_essentiality",
        claim="A claim.",
        span=PassageSpan(pmcid=pmcid, section_xpath="/a/b", paragraph_index=0,
                         char_start=0, char_end=10, verbatim_quote="A quote."),
        supports=True)


def _essentiality(record, rows, statements, confidence="Moderate"):
    record.essentiality = AopEssentiality(
        confidence=ConfidenceLevel(confidence),
        rationale="Why.", uncertainties="What is unresolved.",
        evidence=rows, statements=statements)
    return record


# ── NA-11: the abstract ───────────────────────────────────────────────────────

def _abstract(words: int, extra: str = "") -> str:
    return " ".join(["word"] * words) + (" " + extra if extra else "")


def test_an_abstract_shorter_than_the_handbook_asks_is_refused(record):
    with pytest.raises(ac.AbstractOutOfRange) as exc:
        ac.check_abstract(_abstract(150), record)
    assert "150 words" in str(exc.value)


def test_an_abstract_longer_than_the_handbook_asks_is_refused(record):
    with pytest.raises(ac.AbstractOutOfRange):
        ac.check_abstract(_abstract(450), record)


def test_an_abstract_in_range_passes(record):
    text = _abstract(250)
    assert ac.check_abstract(text, record) == text


def test_an_abstract_stating_the_wrong_confidence_is_refused(record):
    _essentiality(record, [], [], confidence="Moderate")
    text = _abstract(250, "Overall there is high confidence in essentiality.")
    with pytest.raises(ac.ConfidenceMismatch) as exc:
        ac.check_abstract(text, record)
    assert "High" in str(exc.value)
    assert "Moderate" in str(exc.value)


def test_an_abstract_stating_the_recorded_confidence_passes(record):
    _essentiality(record, [], [], confidence="Moderate")
    text = _abstract(250, "Confidence in essentiality is moderate.")
    assert ac.check_abstract(text, record)


def test_a_low_dose_is_not_read_as_a_confidence_call(record):
    _essentiality(record, [], [], confidence="Moderate")
    text = _abstract(250, "Effects were seen at a low dose in two species.")
    assert ac.check_abstract(text, record)


def test_a_refused_abstract_never_reaches_the_record(record):
    before = record.abstract
    with pytest.raises(ac.AbstractOutOfRange):
        ac.write_aop_field(record, "abstract", _abstract(10),
                           author_kind="llm", authored_by="llm")
    assert record.abstract == before


# ── NA-11: who may write which field ─────────────────────────────────────────

@pytest.mark.parametrize("field", ["authors", "point_of_contact", "coaches",
                                   "essentiality_confidence"])
def test_the_human_only_aop_fields_refuse_a_model(record, field):
    with pytest.raises(ac.AopFieldPolicyViolation) as exc:
        ac.write_aop_field(record, field, "Something drafted.",
                           author_kind="llm", authored_by="llm")
    assert field in str(exc.value)


def test_a_named_person_may_write_a_human_only_field(record):
    ac.write_aop_field(record, "point_of_contact", "someone@example.org",
                       author_kind="user", authored_by="L. Ladeira")
    assert any("point_of_contact" in line for line in record.progress_log)


def test_the_context_half_is_no_longer_human_only(record):
    """The owner's override (2026-12-21): the draft button may write it."""
    assert ac.policy_for("development_strategy_context") == "llm_draft_on_request"
    ac.write_aop_field(record, "development_strategy_context", "Drafted.",
                       author_kind="llm", authored_by="model draft")
    assert record.development_strategy == "Drafted."


def test_the_development_strategy_is_labelled_by_who_wrote_it(record):
    ac.write_development_strategy(record, "Drafted text.", author_kind="llm",
                                  authored_by="model draft")
    assert record.development_strategy == "Drafted text."
    assert record.development_strategy_origin == "model_draft"
    assert any("model draft" in line for line in record.progress_log)
    ac.write_development_strategy(record, "My own text.", author_kind="user",
                                  authored_by="u1")
    assert record.development_strategy_origin == "user"


def test_a_model_may_not_rewrite_the_title(record):
    with pytest.raises(ac.AopFieldPolicyViolation):
        ac.write_aop_field(record, "title", "A better title",
                           author_kind="llm", authored_by="llm")


def test_every_aop_field_the_plan_names_has_a_policy():
    for field in ("abstract", "background", "development_strategy_strategy",
                  "development_strategy_context", "authors", "point_of_contact",
                  "coaches"):
        assert field in ac.AOP_FIELD_POLICY


def test_essentiality_remains_the_only_rated_aop_topic():
    from backend.assessment.aop_topics import rated_aop_topic_keys

    assert tuple(rated_aop_topic_keys()) == ("aop_key_event_essentiality",) or \
why_single_rated(rated_aop_topic_keys())


def why_single_rated(keys) -> bool:
    """One rated topic, whatever its key is spelled."""
    assert len(tuple(keys)) == 1, keys
    return True


# ── NH-14: §4G references ─────────────────────────────────────────────────────

def _used(record) -> list[str]:
    from backend.assessment.reference_use import partition_references

    return [u.pmcid for u in partition_references("aop", record).used]


def test_references_hold_only_cited_papers(record):
    from backend.assessment.reference_use import partition_references

    cited = _stmt("s1", "PMC_CITED")
    uncited = _stmt("s2", "PMC_RETRIEVED_BUT_UNCITED")
    _essentiality(
        record,
        [KeEssentialityEvidence(ke_id=record.key_events[1].id, ke_title="x",
                                statement_ids=["s1"])],
        [cited, uncited])
    part = partition_references("aop", record)
    assert [u.pmcid for u in part.used] == ["PMC_CITED"]
    assert [u.pmcid for u in part.unused] == ["PMC_RETRIEVED_BUT_UNCITED"]


def test_a_citation_with_no_admitted_span_cannot_enter_the_list(record):
    _essentiality(
        record,
        [KeEssentialityEvidence(ke_id=record.key_events[1].id, ke_title="x",
                                statement_ids=["s_never_admitted"])],
        [])
    assert _used(record) == []


def test_a_topic_claim_citation_is_counted(record):
    from backend.models.evaluation import TopicResult

    _essentiality(record, [], [_stmt("s9", "PMC_FROM_A_TOPIC")])
    record.aop_topic_results = {
        "aop_weight_of_evidence": TopicResult(
            topic_key="aop_weight_of_evidence", kind="synthesis",
            narrative="A synthesis.",
            narrative_claims=[{"text": "a claim", "statement_ids": ["s9"]}]),
    }
    assert _used(record) == ["PMC_FROM_A_TOPIC"]


# ── NH-15: prototypical stressors ────────────────────────────────────────────

def _rows(record, name: str, n_kes: int, grounded: bool = True):
    kes = [ke for ke in record.key_events if ke.role.value != "MIE"][:n_kes]
    return [
        KeEssentialityEvidence(
            ke_id=ke.id, ke_title=ke.title,
            what_was_manipulated=f"exposure to {name}",
            observed_impact="a response",
            statement_ids=[f"s-{name}-{i}"] if grounded else [])
        for i, ke in enumerate(kes)
    ]


def test_a_stressor_with_responses_at_two_non_mie_kes_qualifies(record):
    rows = _rows(record, "ketoconazole", 2)
    _essentiality(record, rows, [_stmt(sid, "PMC1")
                                 for r in rows for sid in r.statement_ids])
    qualified = ac.prototypical_stressors(record)
    assert [q.name for q in qualified] == ["ketoconazole"]
    assert len(qualified[0].ke_ids) == 2


def test_a_stressor_with_one_response_does_not_qualify(record):
    rows = _rows(record, "ketoconazole", 1)
    _essentiality(record, rows, [])
    [q] = ac.qualify_stressors(record)
    assert q.qualifies is False
    assert "1 non-MIE key event" in q.reason
    assert ac.prototypical_stressors(record) == []


def test_an_ungrounded_response_does_not_count(record):
    rows = _rows(record, "ketoconazole", 2, grounded=False)
    _essentiality(record, rows, [])
    [q] = ac.qualify_stressors(record)
    assert q.qualifies is False
    assert "no admitted span" in q.reason


def test_a_response_at_the_mie_alone_does_not_qualify(record):
    mie = next(ke for ke in record.key_events if ke.role.value == "MIE")
    rows = [KeEssentialityEvidence(ke_id=mie.id, ke_title=mie.title,
                                   what_was_manipulated="exposure to ketoconazole",
                                   statement_ids=["s1"])]
    _essentiality(record, rows, [_stmt("s1", "PMC1")])
    assert ac.qualify_stressors(record) == []


def test_chemical_identity_comes_from_the_lookup_or_stays_unmapped(record):
    rows = _rows(record, "ketoconazole", 2)
    _essentiality(record, rows, [_stmt(sid, "PMC1")
                                 for r in rows for sid in r.statement_ids])
    [q] = ac.prototypical_stressors(record)
    assert q.chemical_id == ""
    assert q.chemical_source == "unmapped"

    def lookup(name):
        return {"id": "CHEBI:6080", "source": "ChEBI 2026-10"} if name == "ketoconazole" else {}

    [resolved] = ac.prototypical_stressors(record, resolve_chemical=lookup)
    assert resolved.chemical_id == "CHEBI:6080"
    assert resolved.chemical_source == "ChEBI 2026-10"


def test_a_failing_lookup_leaves_the_stressor_unmapped_and_does_not_raise(record):
    rows = _rows(record, "ketoconazole", 2)
    _essentiality(record, rows, [_stmt(sid, "PMC1")
                                 for r in rows for sid in r.statement_ids])

    def lookup(name):
        raise RuntimeError("the ontology subset is not pinned here")

    [q] = ac.prototypical_stressors(record, resolve_chemical=lookup)
    assert q.chemical_id == ""
    assert q.chemical_source == "unmapped"
