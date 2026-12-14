"""
NA-19, third *Done when*: a fake source drives a KER assessment offline.

"Offline" is asserted, not assumed: every outbound HTTP entry point is replaced
with one that raises, for the whole test. A path that reached the network would
fail here rather than quietly succeeding on a machine that happens to have one.

What this does NOT exercise. The LLM stages cannot run in this environment —
``.env`` is masked to /dev/null, so there is no provider key and no model call
is possible. What runs is the whole deterministic half: source selection,
record retrieval, the bridge onto the structure models, and the topic-engine
inputs an assessment is built from.
"""

from __future__ import annotations

import pytest

from backend.sources import SOURCE_ENV, EntityNotFound, available_sources, get_source
from backend.sources.bridge import resolve_ker


@pytest.fixture()
def no_network(monkeypatch):
    """Every HTTP entry point raises. Nothing in this test may reach a host."""
    import httpx

    def refuse(*args, **kwargs):
        raise AssertionError(
            "this test reached the network; the fake source must be self-contained")

    for name in ("get", "post", "request", "stream"):
        monkeypatch.setattr(httpx.Client, name, refuse, raising=False)
        monkeypatch.setattr(httpx.AsyncClient, name, refuse, raising=False)
    monkeypatch.setattr(httpx, "get", refuse, raising=False)
    monkeypatch.setattr(httpx, "post", refuse, raising=False)
    yield


def test_source_is_selected_by_the_environment(monkeypatch):
    monkeypatch.setenv(SOURCE_ENV, "fake")
    assert get_source().name == "fake"
    monkeypatch.setenv(SOURCE_ENV, "aopwiki2")
    assert get_source().name == "aopwiki2"


def test_aopwiki2_is_registered():
    assert "aopwiki2" in available_sources()
    assert "aopwiki" in available_sources()
    assert "fake" in available_sources()


def test_an_unknown_source_is_refused_rather_than_defaulted(monkeypatch):
    from backend.sources import SourceUnavailable

    monkeypatch.setenv(SOURCE_ENV, "not-a-source")
    with pytest.raises(SourceUnavailable, match="unknown knowledge source"):
        get_source()


def test_fake_source_resolves_a_ker_offline(no_network, monkeypatch):
    monkeypatch.setenv(SOURCE_ENV, "fake")
    source = get_source()
    ker, up, down = resolve_ker(source, "F-KER-1")

    assert ker.id == "F-KER-1"
    assert ker.upstream_ke_id == "F-KE-1"
    assert ker.downstream_ke_id == "F-KE-2"
    assert up.title == "Fixture upstream event, increased"
    assert down.title == "Fixture downstream event, decreased"
    # A non-wiki source never claims a wiki id.
    assert ker.aop_wiki_id is None
    assert up.aop_wiki_id is None
    assert up.origin == "fake"
    assert up.source == "fake"


def test_the_assessment_inputs_are_buildable_from_the_fake_source(no_network, monkeypatch):
    """The deterministic half of an assessment: structures in, topic inputs out."""
    monkeypatch.setenv(SOURCE_ENV, "fake")
    ker, up, down = resolve_ker(get_source(), "F-KER-1")

    from backend.assessment.topics import ALL_TOPIC_KEYS

    assert ALL_TOPIC_KEYS, "the topic list is what an assessment walks"
    # The search-strategy inputs an assessment starts from, with no wiki present.
    assert up.short_name and down.short_name
    assert ker.source == "fake"


def test_source_identity_is_recorded_for_the_fake_source(monkeypatch):
    monkeypatch.setenv(SOURCE_ENV, "fake")
    identity = get_source().source_identity()
    assert identity.name == "fake"
    assert identity.release == "fixture-1"
    assert identity.as_dict()["licence"].startswith("not applicable")


def test_a_missing_entity_is_not_found_rather_than_unavailable(monkeypatch):
    monkeypatch.setenv(SOURCE_ENV, "fake")
    with pytest.raises(EntityNotFound):
        get_source().get_relationship("F-KER-999")


def test_emod_mapping_is_declared_and_injective():
    from backend.sources.emod import EMOD_TO_PONDER, MAPPINGS, PONDER_TO_EMOD, emod_class

    assert PONDER_TO_EMOD == {
        "ke_measurement": "Assay",
        "study_evidence_record": "Observation",
        "ker_axis_evidence": "Evidence",
    }
    assert len(EMOD_TO_PONDER) == len(MAPPINGS), "two Ponder concepts share an EMOD class"
    assert emod_class("ke_measurement") == "Assay"
    with pytest.raises(KeyError, match="no declared EMOD correspondence"):
        emod_class("weight_of_evidence")
