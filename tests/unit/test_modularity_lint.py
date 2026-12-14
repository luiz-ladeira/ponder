"""The modularity lint, and the sign-off it blocks (NH-04).

The task names four key event rules and one relationship rule, and one
acceptance clause: an unresolved flag blocks Ponder sign-off.
"""
from __future__ import annotations

import pytest

from backend.assessment.modularity_lint import (
    LintRule,
    SignOffBlocked,
    assert_sign_off_allowed,
    lint_key_event,
    lint_relationship,
)


def _rules(report):
    return {flag.rule for flag in report.flags}


def test_a_description_naming_another_key_event_is_flagged():
    report = lint_key_event("This event follows KE 386 in the pathway.")
    assert LintRule.NAMES_OTHER_EVENTS in _rules(report)
    assert report.flags[0].quote.upper().startswith("KE")


def test_a_description_naming_an_aop_is_flagged():
    report = lint_key_event("Characterised while assembling AOP 42.")
    assert LintRule.NAMES_OTHER_EVENTS in _rules(report)


def test_mie_or_ao_wording_is_flagged():
    report = lint_key_event("This is the molecular initiating event of the "
                            "pathway.")
    assert LintRule.MIE_AO_WORDING in _rules(report)


def test_stressor_framing_is_flagged():
    report = lint_key_event("Testosterone falls following exposure to "
                            "ketoconazole.")
    assert LintRule.STRESSOR_FRAMING in _rules(report)


def test_threshold_wording_is_flagged():
    report = lint_key_event("A decrease is considered relevant above the "
                            "threshold of 10 mg/kg.")
    assert LintRule.THRESHOLD_WORDING in _rules(report)


def test_a_modular_description_is_clean():
    report = lint_key_event(
        "Testosterone concentration in Leydig cells is reduced relative to "
        "controls of the same age and strain.",
        title="Reduced testosterone synthesis")
    assert report.flags == []
    assert report.clean() is True


def test_a_relationship_naming_a_third_event_is_flagged():
    report = lint_relationship(
        "Reduced testosterone lowers spermatocyte number, and Impaired "
        "fertility follows from that.",
        upstream_title="Reduced testosterone",
        downstream_title="Reduced spermatocyte number",
        other_event_titles=["Impaired fertility"])
    assert LintRule.OUTSIDE_THE_PAIR in _rules(report)


def test_a_relationship_citing_a_numbered_key_event_is_flagged():
    report = lint_relationship("Shown to depend on KE 386 as well.",
                               upstream_title="A", downstream_title="B")
    assert LintRule.OUTSIDE_THE_PAIR in _rules(report)


def test_a_relationship_about_its_own_pair_is_clean():
    report = lint_relationship(
        "A sustained fall in testosterone reduces the number of spermatocytes "
        "surviving meiosis.",
        upstream_title="Reduced testosterone",
        downstream_title="Reduced spermatocyte number",
        other_event_titles=["Impaired fertility"])
    assert report.flags == []


# ── Done when: an unresolved flag blocks Ponder sign-off ─────────────────────

def test_an_unresolved_flag_blocks_sign_off():
    report = lint_key_event("Follows KE 386 in the pathway.")
    with pytest.raises(SignOffBlocked) as exc:
        assert_sign_off_allowed(report)
    assert "modularity flag" in str(exc.value)
    assert LintRule.NAMES_OTHER_EVENTS.value in str(exc.value)


def test_an_answered_flag_does_not_block_sign_off():
    from backend.assessment.modularity_lint import LintFlag

    report = lint_key_event("Follows KE 386 in the pathway.")
    report.flags = [LintFlag(rule=f.rule, quote=f.quote, message=f.message,
                             resolution="Named as a contrast, not a dependency.")
                    for f in report.flags]
    assert_sign_off_allowed(report)          # does not raise
    assert report.clean() is True


def test_a_clean_record_signs_off():
    assert_sign_off_allowed(lint_key_event("A measurable fall in testosterone."))


# ── the lint travels with the authored record ────────────────────────────────

def test_the_save_path_stores_the_flags_and_the_answers():
    from backend.models.authored import AuthoredKeIn, build_ke_payload, report_from_payload
    from backend.models.ke_components import ComponentVocabulary

    body = AuthoredKeIn(title="Reduced testosterone",
                        description="Follows KE 386 in the pathway.")
    payload = build_ke_payload("uke:1", body,
                               vocabulary=ComponentVocabulary(release="x"))
    assert payload["modularity"]["unresolved"] == 1

    answered = AuthoredKeIn(
        title="Reduced testosterone",
        description="Follows KE 386 in the pathway.",
        flag_resolutions={LintRule.NAMES_OTHER_EVENTS.value:
                          "Cited as a contrast; this event does not depend on it."})
    payload2 = build_ke_payload("uke:1", answered,
                                vocabulary=ComponentVocabulary(release="x"))
    assert payload2["modularity"]["unresolved"] == 0
    assert report_from_payload(payload2).clean() is True
