"""The disconfirming-search obligation (plan step 5.1).

The pipeline's comment claimed every axis gets a disconfirming search. Across the
twenty-run study it fired in 0 of 20 runs, because the directive was gated on EVERY
axis having met a shared supporting-statement target — and quantitative
understanding cannot reach that target, since its evidence is a quantitative object
rather than a quotable claim. One axis being permanently "not done" silenced the
guarantee for all three.
"""
from __future__ import annotations

import inspect

from backend.api.settings_mgr import get_cap
from backend.assessment import assessor


def test_the_gather_target_is_not_the_rating_ceiling():
    """MAX_STMTS_PER_KEY caps how many statements a RATING reads. Using it as the
    gather target ANDed the obligation to a quota one axis cannot fill."""
    src = inspect.getsource(assessor)
    assert 'get_cap("GATHER_TARGET_PER_KEY")' in src
    assert 'target_per_key = max(1, get_cap("MAX_STMTS_PER_KEY"))' not in src
    assert int(get_cap("GATHER_TARGET_PER_KEY")) != int(get_cap("MAX_STMTS_PER_KEY"))


def test_the_quantitative_axis_has_a_lower_target():
    """A corpus holding one or two quantitative objects is not a thin corpus, and
    holding that axis to the plausibility target made it permanently unfinished."""
    share = assessor._AXIS_TARGET_SHARE
    assert share["quantitative_understanding"] < share["biological_plausibility"]
    target = int(get_cap("GATHER_TARGET_PER_KEY"))
    per_axis = {k: max(1, round(target * v)) for k, v in share.items()}
    assert per_axis["quantitative_understanding"] < per_axis["empirical_support"]
    assert all(v >= 1 for v in per_axis.values())      # never zero


def test_the_directive_fires_per_axis_not_once_every_axis_is_done():
    """The conjunction WAS the defect. Read off the source: the directive is issued
    for the axes that owe one, with no global precondition."""
    src = inspect.getsource(assessor.KERAssessor._gather)
    assert "_owing = [k for k in _TBH_KEYS if _support_done(k) and not _counter_done(k)]" in src
    # the gate that silenced it
    assert "if _owing and all(_support_done(k) for k in _TBH_KEYS):" not in src
    assert "if _owing:" in src


def test_the_obligation_can_complete_on_its_own_terms():
    """A run that has honestly searched for disconfirming evidence on every axis has
    discharged the guarantee, whether or not every axis filled its support quota."""
    src = inspect.getsource(assessor.KERAssessor._gather)
    assert "if all(_counter_done(k) for k in _TBH_KEYS) and stall >=" in src


def test_the_budget_is_spent_unconditionally_not_satisfied_by_finding():
    """The defect the first live run exposed.

    An axis used to be discharged by holding ONE admitted counter statement OR by
    spending its queries. Under the dossier every axis holds counter statements
    before the gather starts, so the first reference run issued ZERO disconfirming
    queries while admitting 181 counter statements — the guarantee was discharged
    without ever being exercised.

    Finding counter-evidence and searching for it answer different questions:
    counter-statements say what the retrieved papers happen to contradict, a
    disconfirming query is the act of looking. Only the second makes "no
    counter-evidence was found" mean "searched and found none", so only the second
    discharges the obligation.
    """
    assert assessor._COUNTER_QUERY_BUDGET >= 2
    src = inspect.getsource(assessor.KERAssessor._gather)
    assert "return ctr_q[k] >= _COUNTER_QUERY_BUDGET" in src
    # the arm that short-circuited it must be gone
    assert "ctr[k] >= _COUNTER_TARGET_PER_KEY" not in src


def test_a_counter_query_turn_is_not_a_stall():
    """AOP 277: the gather stopped after 0-2 counter queries because a turn that
    only searched added no statement and counted towards the stall limit."""
    src = inspect.getsource(assessor.KERAssessor._gather)
    assert "if len(statements) == prev_total and not _spent_counter:" in src


def test_the_budget_gives_a_guaranteed_number_of_queries_per_run():
    """Six per run against the 1-3 total observed across the whole 20-run study."""
    axes = 3
    assert assessor._COUNTER_QUERY_BUDGET * axes >= 6


def test_both_caps_are_in_the_run_fingerprint():
    from backend.assessment.run_provenance import capture_fingerprint
    caps = capture_fingerprint("x").caps
    assert "GATHER_TARGET_PER_KEY" in caps
    assert "MAX_STMTS_PER_KEY" in caps
