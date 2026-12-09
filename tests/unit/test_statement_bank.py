"""
Tests for the cross-evaluation statement bank: the store table + the
mechanism-similarity reuse matcher.

The embedding ranker (`_rank_by_similarity`) is monkeypatched so these tests run
without torch/sentence-transformers — they exercise the store denormalisation,
the validated/non-validated tagging + sync, the never-reuse-rejected rule, the
validated-preferred ordering, the similarity threshold, the cap, provenance
tagging, and the source-metadata merge.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from backend.models import (
    EvaluationRecord,
    GroundedStatement,
    KeyEventStructure,
    KERStructure,
    KERDetailLevel,
    PassageSpan,
    StatementStatus,
    UserValidation,
)
from backend.store import CausalityStore
from backend.assessment import statement_bank


# ── fixtures ──────────────────────────────────────────────────────────────────

def _span(pmcid: str) -> PassageSpan:
    return PassageSpan(pmcid=pmcid, section_xpath="body/sec[1]/p[1]", paragraph_index=0,
                       char_start=0, char_end=20, verbatim_quote="verbatim test quote here")


def _ke(i: str, title: str = "") -> KeyEventStructure:
    return KeyEventStructure(id=i, title=title or f"KE {i}", short_name=i, description="")


def _record(eval_id: str, ker_id: str, *, mechanism: str = "", statements=None,
            up_title="oxidative stress", dn_title="cell death") -> EvaluationRecord:
    rec = EvaluationRecord(
        id=eval_id,
        ker_id=ker_id,
        version=1,
        aop_wiki_snapshot_version="test",
        ker_structure=KERStructure(id=f"ker{ker_id}", upstream_ke_id="ke1", downstream_ke_id="ke2",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=_ke("ke1", up_title),
        downstream_ke=_ke("ke2", dn_title),
        statements=statements or [],
    )
    rec.query_mechanism_rationale = mechanism
    rec.articles_metadata = [{"pmcid": s.span.pmcid, "authors": ["A B"], "year": "2020"}
                             for s in (statements or []) if s.span]
    return rec


def _stmt(eval_id, key="biological_plausibility", supports=True,
          status=StatementStatus.PENDING, pmcid="PMC1", claim="claim", origin="epmc") -> GroundedStatement:
    return GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id=eval_id, consideration_key=key, claim=claim,
        span=_span(pmcid), supports=supports, status=status, study_type="Experimental — in vivo",
        origin=origin,
    )


@pytest.fixture
def store(tmp_path):
    s = CausalityStore(str(tmp_path / "bank.duckdb"))
    yield s
    s.close()


# ── store: banking + status sync ───────────────────────────────────────────────

def test_saving_evaluation_populates_bank(store):
    s1 = _stmt("e1", pmcid="PMC1", claim="ROS drives apoptosis")
    rec = _record("e1", "100", mechanism="ROS oxidative apoptosis caspase", statements=[s1])
    store.save_evaluation(rec)

    stats = store.bank_stats()
    assert stats["total"] == 1
    assert stats["unvalidated"] == 1
    assert stats["validated"] == 0

    listed = store.list_bank_statements()
    assert len(listed) == 1
    assert listed[0]["claim"] == "ROS drives apoptosis"
    assert listed[0]["ker_id"] == "100"
    assert listed[0]["validation_status"] == "pending"


def test_validation_syncs_bank_status(store):
    s1 = _stmt("e1", pmcid="PMC1")
    rec = _record("e1", "100", statements=[s1])
    store.save_evaluation(rec)

    store.save_validation(UserValidation(
        id=str(uuid.uuid4()), evaluation_id="e1", user_session="u",
        statement_id=s1.id, action=StatementStatus.ACCEPTED, rationale=None,
        timestamp=datetime.now(timezone.utc),
    ))
    entry = store.get_bank_entry(s1.id)
    assert entry["validation_status"] == "accepted"
    assert store.bank_stats()["validated"] == 1


def test_reused_statements_not_rebanked(store):
    """A seeded (origin='bank') statement in a later eval must not duplicate the bank."""
    s1 = _stmt("e1", pmcid="PMC1")
    store.save_evaluation(_record("e1", "100", statements=[s1]))
    reused = _stmt("e2", pmcid="PMC1", origin="bank")
    store.save_evaluation(_record("e2", "200", statements=[reused]))
    assert store.bank_stats()["total"] == 1  # only the original


def test_query_candidates_excludes_rejected_and_current_eval(store):
    good = _stmt("e1", pmcid="PMC1")
    bad = _stmt("e1", pmcid="PMC2")
    store.save_evaluation(_record("e1", "100", statements=[good, bad]))
    store.save_validation(UserValidation(
        id=str(uuid.uuid4()), evaluation_id="e1", user_session="u",
        statement_id=bad.id, action=StatementStatus.REJECTED, rationale=None,
        timestamp=datetime.now(timezone.utc),
    ))
    cands = store.query_bank_candidates(exclude_evaluation_id="e2")
    ids = {c["statement_id"] for c in cands}
    assert good.id in ids
    assert bad.id not in ids  # rejected never reused

    # excluding the current evaluation drops its own statements
    assert store.query_bank_candidates(exclude_evaluation_id="e1") == []


def test_validated_only_excludes_pending(store):
    s1 = _stmt("e1", pmcid="PMC1")
    store.save_evaluation(_record("e1", "100", statements=[s1]))
    assert store.query_bank_candidates(include_unvalidated=False) == []
    store.save_validation(UserValidation(
        id=str(uuid.uuid4()), evaluation_id="e1", user_session="u",
        statement_id=s1.id, action=StatementStatus.ACCEPTED, rationale=None,
        timestamp=datetime.now(timezone.utc),
    ))
    assert len(store.query_bank_candidates(include_unvalidated=False)) == 1


# ── matcher: reuse selection (embeddings monkeypatched) ─────────────────────────

def _fake_ranker(scores_by_claim):
    """Return a ranker that scores candidates by a claim→score lookup."""
    def _rank(query_text, candidates):
        out = [(c, scores_by_claim.get(c["claim"], 0.0)) for c in candidates]
        return sorted(out, key=lambda x: x[1], reverse=True)
    return _rank


def test_reuse_prefers_validated_and_respects_cap(store, monkeypatch):
    # Two validated + two pending, all high similarity; cap=3 → both validated + 1 pending.
    src = "e_src"
    stmts = [
        _stmt(src, pmcid="PMCv1", claim="validated one"),
        _stmt(src, pmcid="PMCv2", claim="validated two"),
        _stmt(src, pmcid="PMCp1", claim="pending one"),
        _stmt(src, pmcid="PMCp2", claim="pending two"),
    ]
    store.save_evaluation(_record(src, "100", mechanism="ROS apoptosis", statements=stmts))
    for st in stmts[:2]:
        store.save_validation(UserValidation(
            id=str(uuid.uuid4()), evaluation_id=src, user_session="u",
            statement_id=st.id, action=StatementStatus.ACCEPTED, rationale=None,
            timestamp=datetime.now(timezone.utc),
        ))

    monkeypatch.setattr(statement_bank, "_rank_by_similarity", _fake_ranker({
        "validated one": 0.9, "validated two": 0.85, "pending one": 0.8, "pending two": 0.7,
    }))

    target = _record("e_new", "200", mechanism="ROS apoptosis caspase")
    seeds = statement_bank.gather_bank_evidence(store, target, limit=3)

    assert len(seeds) == 3
    claims = [s.claim for s in seeds]
    assert "validated one" in claims and "validated two" in claims  # both validated kept
    assert sum(1 for s in seeds if s.bank_validation_status == "accepted") == 2
    for s in seeds:
        assert s.origin == "bank"
        assert s.reused_from_ker_id == "100"
        assert s.reused_from_evaluation_id == src
        assert s.status == StatementStatus.PENDING
        assert s.mechanism_similarity is not None
    assert target.prisma_counts["bank_reused"] == 3
    assert target.prisma_counts["bank_reused_validated"] == 2


def test_reuse_similarity_threshold_filters(store, monkeypatch):
    st = _stmt("e_src", pmcid="PMCx", claim="off topic")
    store.save_evaluation(_record("e_src", "100", statements=[st]))
    monkeypatch.setattr(statement_bank, "_rank_by_similarity", _fake_ranker({"off topic": 0.1}))
    target = _record("e_new", "200", mechanism="something unrelated")
    seeds = statement_bank.gather_bank_evidence(store, target, limit=5, min_similarity=0.45)
    assert seeds == []


def test_reuse_merges_source_article_metadata(store, monkeypatch):
    st = _stmt("e_src", pmcid="PMC_meta", claim="needs cite")
    store.save_evaluation(_record("e_src", "100", mechanism="m", statements=[st]))
    monkeypatch.setattr(statement_bank, "_rank_by_similarity", _fake_ranker({"needs cite": 0.9}))
    target = _record("e_new", "200", mechanism="m")
    target.articles_metadata = []  # no metadata yet
    seeds = statement_bank.gather_bank_evidence(store, target, limit=5)
    assert len(seeds) == 1
    pmcids = {m["pmcid"] for m in target.articles_metadata}
    assert "PMC_meta" in pmcids  # source metadata merged so the citation resolves


def test_reuse_disabled_when_limit_zero(store):
    st = _stmt("e_src", pmcid="PMC1", claim="c")
    store.save_evaluation(_record("e_src", "100", statements=[st]))
    assert statement_bank.gather_bank_evidence(store, _record("e_new", "200"), limit=0) == []


# ── R-17: bank-blind extraction, post-merge reuse ──────────────────────────

def _assessor(paras=()):
    """A KERAssessor over ``paras`` with no live client."""
    from backend.assessment.assessor import KERAssessor
    from backend.retrieval.passage_store import PassageStore
    return KERAssessor(api_key="k", passage_store=PassageStore(list(paras)), client=object())


def _bank_seed(eval_id, *, key="biological_plausibility", supports=True, pmcid="PMC1",
               claim="banked claim", para_idx=0, char_start=0, char_end=20,
               source_eval="e_src") -> GroundedStatement:
    """A seed as gather_bank_evidence would hand it over: origin='bank', provenance set."""
    span = PassageSpan(pmcid=pmcid, section_xpath="body/sec[1]/p[1]",
                       paragraph_index=para_idx, char_start=char_start, char_end=char_end,
                       verbatim_quote="verbatim test quote here"[:char_end - char_start])
    return GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id=eval_id, consideration_key=key, claim=claim,
        span=span, supports=supports, status=StatementStatus.PENDING,
        study_type="Experimental — in vivo", origin="bank",
        reused_from_evaluation_id=source_eval, reused_from_ker_id="100",
        bank_validation_status="accepted", mechanism_similarity=0.9,
    )


def _fresh(eval_id, *, key="biological_plausibility", supports=True, pmcid="PMC1",
           claim="fresh claim", para_idx=0, char_start=0, char_end=20) -> GroundedStatement:
    span = PassageSpan(pmcid=pmcid, section_xpath="body/sec[1]/p[1]",
                       paragraph_index=para_idx, char_start=char_start, char_end=char_end,
                       verbatim_quote="verbatim test quote here"[:char_end - char_start])
    return GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id=eval_id, consideration_key=key, claim=claim,
        span=span, supports=supports, status=StatementStatus.PENDING,
        study_type="Experimental — in vivo", origin="epmc",
    )


_AXES = ("biological_plausibility", "empirical_support", "quantitative_understanding")


def test_extraction_context_never_shows_the_model_the_bank():
    """12 reused seeds in the pool, and not one of them reaches the extraction prompt.

    The context used to open with a PRIOR EVIDENCE REUSED FROM THE STATEMENT BANK
    block listing each seeded claim and instructing the model not to re-derive it.
    A pass told what the last run concluded cannot be used to check this run against
    it, so the block is gone and reuse happens after extraction instead.
    """
    rec = _record("e_new", "200", mechanism="ROS apoptosis")
    seeds = [_bank_seed("e_new", key=_AXES[i % 3], claim=f"banked claim {i}",
                        pmcid=f"PMC{i}") for i in range(12)]
    rec.statements.extend(seeds)

    ctx = _assessor()._build_context(rec)

    assert len(seeds) == 12
    for seed in seeds:
        assert seed.claim not in ctx
    assert "STATEMENT BANK" not in ctx.upper()
    assert "do NOT re-add" not in ctx


def test_gather_target_counts_fresh_statements_only(monkeypatch):
    """Bank statements in the pool must not discharge the gather's per-axis target.

    Observable through the disconfirming-search directive: it fires for every axis
    whose SUPPORT target is already met. With 4 bank statements per axis against a
    target of 2, the pre-R-17 counters called all three axes done on the first
    iteration and the directive went out before the model had grounded anything.
    """
    from backend import llm_types as types
    from backend.assessment import assessor as A

    sent: list[str] = []

    class _Models:
        def generate_content(self, **kw):
            for content in kw.get("contents", []):
                for part in getattr(content, "parts", []) or []:
                    if getattr(part, "text", None):
                        sent.append(part.text)
            cand = type("C", (), {"content": types.Content(
                role="model", parts=[types.Part(text="DONE")]), "finish_reason": "STOP"})()
            return type("R", (), {"candidates": [cand]})()

    client = type("Cl", (), {"models": _Models()})()
    monkeypatch.setattr(A, "get_cap", lambda k: {"MAX_ITER": 2, "MAX_STMTS_PER_KEY": 30}.get(k, 30))

    rec = _record("e_new", "200", mechanism="ROS apoptosis")
    # Four bank statements per axis — twice the target on every axis.
    pool = [_bank_seed("e_new", key=axis, claim=f"banked {axis} {i}", pmcid=f"PMC{axis}{i}")
            for axis in _AXES for i in range(4)]
    rec.statements.extend(pool)

    assessor = A.KERAssessor(api_key="k", passage_store=_assessor()._ps, client=client)
    assessor._gather(rec, list(pool), None, None, None, target_per_key=2)

    assert sent, "the gather made no call at all"
    assert not any("no disconfirming search has been recorded" in t for t in sent), (
        "bank statements discharged the support target"
    )


def test_an_overlapping_seed_corroborates_the_fresh_statement_without_duplicating_it():
    assessor = _assessor()
    rec = _record("e_new", "200")
    fresh = _fresh("e_new", char_start=10, char_end=60, claim="fresh wording of the claim")
    statements = [fresh]
    rec.statements.append(fresh)
    # Same axis, same stance, same paper and paragraph, overlapping span: the same
    # evidence, cut by a different segmenter in the run that first grounded it.
    seed = _bank_seed("e_new", char_start=30, char_end=80, claim="banked wording of the claim")

    assessor._merge_bank_seeds(rec, statements, [seed], None)

    assert len(statements) == 1
    assert statements[0] is fresh
    assert fresh.corroboration_count == 2
    assert fresh.corroborated_by_evaluation_ids == ["e_src"]
    assert fresh.origin == "epmc"            # it is still this run's own statement
    assert fresh.status == StatementStatus.PENDING   # corroboration is not validation
    assert rec.prisma_counts["bank_merged_into_fresh"] == 1
    assert rec.prisma_counts["bank_appended"] == 0


def test_an_unmatched_seed_is_appended_as_bank_evidence():
    assessor = _assessor()
    rec = _record("e_new", "200")
    fresh = _fresh("e_new", pmcid="PMC_fresh")
    statements = [fresh]
    rec.statements.append(fresh)
    seed = _bank_seed("e_new", pmcid="PMC_other", claim="unmatched banked claim")

    assessor._merge_bank_seeds(rec, statements, [seed], None)

    assert len(statements) == 2
    appended = statements[1]
    assert appended.origin == "bank"
    assert appended.claim == "unmatched banked claim"
    assert appended in rec.statements
    assert fresh.corroboration_count == 1     # nothing was folded into the fresh one
    assert rec.prisma_counts["bank_appended"] == 1


@pytest.mark.parametrize("differ", ["axis", "stance", "paper", "paragraph", "span"])
def test_a_seed_that_differs_in_any_identity_field_is_not_a_corroboration(differ):
    """Each field of the match is load-bearing, stance most of all: the same sentence
    read as support and as counter-evidence is a disagreement between two readings."""
    assessor = _assessor()
    rec = _record("e_new", "200")
    fresh = _fresh("e_new", char_start=10, char_end=60)
    statements = [fresh]
    kwargs = {}
    if differ == "axis":
        kwargs["key"] = "empirical_support"
    elif differ == "stance":
        kwargs["supports"] = False
    elif differ == "paper":
        kwargs["pmcid"] = "PMC_other"
    elif differ == "paragraph":
        kwargs["para_idx"] = 7
    else:
        kwargs.update(char_start=70, char_end=90)
    kwargs.setdefault("char_start", 10)
    kwargs.setdefault("char_end", 60)
    seed = _bank_seed("e_new", **kwargs)

    assessor._merge_bank_seeds(rec, statements, [seed], None)

    assert fresh.corroboration_count == 1
    assert len(statements) == 2
    assert statements[1].origin == "bank"


def test_two_seeds_cannot_corroborate_each_other():
    assessor = _assessor()
    rec = _record("e_new", "200")
    statements: list = []
    seeds = [_bank_seed("e_new", claim="a", char_start=0, char_end=40),
             _bank_seed("e_new", claim="b", char_start=20, char_end=60)]

    assessor._merge_bank_seeds(rec, statements, seeds, None)

    assert len(statements) == 2
    assert all(s.corroboration_count == 1 for s in statements)
    assert rec.prisma_counts["bank_merged_into_fresh"] == 0


def test_max_bank_reuse_default_is_forty():
    """The budget bump ships WITH the bank-blind change, not before it."""
    from backend.api.settings_mgr import _CAP_BOUNDS, RECOMMENDED_CAPS
    assert RECOMMENDED_CAPS["MAX_BANK_REUSE"] == 40
    lo, hi = _CAP_BOUNDS["MAX_BANK_REUSE"]
    assert lo <= 40 <= hi
