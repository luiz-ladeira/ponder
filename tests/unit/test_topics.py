"""Topic registry tests (design §1)."""

from backend.assessment import topics as T
from backend.assessment.topics import TopicKind


def test_registry_has_all_topics():
    # 12 original + uncertainties synthesis + 3 QU subtopics = 16
    assert len(T.TOPIC_REGISTRY) == 16
    assert len(T.TOPIC_ORDER) == 16


def test_essentiality_is_absent():
    # Handbook §4B: essentiality lives at the AOP level, not on the KER page.
    assert "essentiality" not in T.TOPIC_REGISTRY
    assert not any("essential" in k for k in T.TOPIC_REGISTRY)


def test_rated_topics_are_the_three_axes():
    rated = set(T.rated_topic_keys())
    assert rated == {
        "biological_plausibility",
        "empirical_support",
        "quantitative_understanding",
        "overall_ker_woe",
    }


def test_expand_selection_default_is_all():
    assert T.expand_selection(None) == list(T.TOPIC_ORDER)
    assert T.expand_selection([]) == list(T.TOPIC_ORDER)


def test_synthesis_topic_auto_includes_dependencies():
    out = T.expand_selection(["domain_of_applicability"])
    for dep in ("taxonomic_applicability", "sex_applicability", "life_stage_applicability"):
        assert dep in out
    assert "domain_of_applicability" in out


def test_overall_woe_pulls_in_three_rated_axes():
    out = T.expand_selection(["overall_ker_woe"])
    for dep in ("biological_plausibility", "empirical_support", "quantitative_understanding"):
        assert dep in out


def test_expand_selection_preserves_registry_order():
    out = T.expand_selection(["overall_ker_woe", "ker_description"])
    # output must follow TOPIC_ORDER, not input order
    assert out == [k for k in T.TOPIC_ORDER if k in set(out)]


def test_unknown_keys_dropped():
    assert T.expand_selection(["nope", "biological_plausibility"]) == ["biological_plausibility"]


def test_registry_payload_shape():
    payload = T.registry_payload()
    assert len(payload) == 16
    first = payload[0]
    assert {"key", "label", "handbook_section", "kind", "rated", "depends_on"} <= set(first)


def test_structural_topic_kind():
    assert T.TOPIC_REGISTRY["aops_referencing"].kind is TopicKind.STRUCTURAL


# ── new topics: uncertainties synthesis + QU subtopics ───────────────────────────

def test_new_topics_present():
    for k in ("uncertainties_inconsistencies", "response_response_relationship",
              "time_scale", "feedback_loops"):
        assert k in T.TOPIC_REGISTRY, k


def test_qu_auto_includes_its_subtopics():
    out = T.expand_selection(["quantitative_understanding"])
    for sub in ("response_response_relationship", "time_scale", "feedback_loops"):
        assert sub in out, sub


def test_uncertainties_pulls_rated_axes_and_qu_subtopics():
    out = T.expand_selection(["uncertainties_inconsistencies"])
    for dep in ("biological_plausibility", "empirical_support", "quantitative_understanding",
                "response_response_relationship", "time_scale", "feedback_loops"):
        assert dep in out, dep


def test_qu_subtopics_are_prose_and_unrated():
    for sub in ("response_response_relationship", "time_scale", "feedback_loops"):
        t = T.TOPIC_REGISTRY[sub]
        assert t.kind is TopicKind.PROSE and t.rated is False


def test_render_order_places_uncertainties_after_empirical():
    from backend.assessment.ker_page_order import KER_PAGE_ORDER
    assert KER_PAGE_ORDER.index("uncertainties_inconsistencies") == \
        KER_PAGE_ORDER.index("empirical_support") + 1
    # QU subtopics render immediately after quantitative_understanding
    qi = KER_PAGE_ORDER.index("quantitative_understanding")
    assert KER_PAGE_ORDER[qi + 1:qi + 4] == [
        "response_response_relationship", "time_scale", "feedback_loops"]


def test_search_strategy_hints_recompose_to_the_queries_the_run_sends():
    """
    The KER-entry screen rebuilds each derived pass from `topic_hints` as
    "({edited base}) AND {hint}" so the passes track the base query while it is
    being edited. That only tells the truth if the same recomposition reproduces
    `build_topic_queries` exactly -- otherwise the screen shows a query the run
    does not send.
    """
    from backend.assessment.assessor import build_topic_queries
    from backend.assessment.topics import TOPIC_REGISTRY, expand_selection

    base = "(aromatase inhibition) AND (vitellogenin)"
    derived = build_topic_queries(base, None)
    assert derived, "no derived passes to check"

    hints = {}
    for key in expand_selection(None):
        topic = TOPIC_REGISTRY.get(key)
        hint = (getattr(topic, "retrieval_query_hint", "") or "").strip()
        if hint and key in derived:
            hints[key] = hint

    # Every pass the run makes is shown, and shown as it will be sent.
    assert set(hints) == set(derived)
    for key, hint in hints.items():
        assert f"({base}) AND {hint}" == derived[key]
