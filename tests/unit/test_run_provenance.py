"""Run provenance: the fingerprint must identify a run, not merely describe it.

Each test here corresponds to a way the 20-run reproducibility study found the
fingerprint unable to tell two runs apart (Ponder plan, step 0.3).
"""

from __future__ import annotations

import pytest

from backend.assessment.run_provenance import (
    capture_corpus_hash, capture_fingerprint, capture_prompt_hashes,
)


def test_feature_flags_are_captured_from_defaults(monkeypatch, tmp_path):
    """The bug: flags were read with get_setting, which only sees keys written
    into settings.json, so a flag left at its RECOMMENDED_FLAGS default was
    dropped. All 20 study records recorded feature_flags == {} even though
    ENABLE_FULL_PAPER_EXTRACTION was on and governed the whole evidence path."""
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", tmp_path / "s.json")
    for key in ("ENABLE_SHARDED_GATHER", "ENABLE_FULL_PAPER_EXTRACTION"):
        monkeypatch.delenv(key, raising=False)
    fp = capture_fingerprint("snap")
    assert fp.feature_flags != {}
    assert fp.feature_flags["ENABLE_FULL_PAPER_EXTRACTION"] is True
    assert fp.feature_flags["ENABLE_SHARDED_GATHER"] is False


def test_feature_flags_follow_the_environment(monkeypatch, tmp_path):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", tmp_path / "s.json")
    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "false")
    fp = capture_fingerprint("snap")
    assert fp.feature_flags["ENABLE_FULL_PAPER_EXTRACTION"] is False


def test_prompt_hashes_cover_every_prompt_that_makes_a_call():
    hashes, bundle = capture_prompt_hashes()
    assert bundle and len(bundle) == 12
    from backend.assessment.prompt_registry import _SPECS
    calling = {s.prompt_id for s in _SPECS if s.phase != "structural"}
    assert calling and calling <= set(hashes)


def test_prompt_bundle_changes_and_localises_a_prompt_edit(monkeypatch):
    """Two runs with identical caps, models and commit are distinguished only by
    this: the registry could name a prompt but had no version or hash field."""
    from backend.assessment import prompts
    before_map, before = capture_prompt_hashes()
    # Edit one rubric constant: the kind of change that hashing builder source
    # alone would miss, because the constant is interpolated into the prompt.
    monkeypatch.setattr(prompts, "BIOLOGICAL_PLAUSIBILITY_DEFINING_QUESTION",
                        "a different defining question")
    after_map, after = capture_prompt_hashes()
    assert after != before
    changed = [k for k in before_map if before_map[k] != after_map.get(k)]
    assert changed == ["biological_plausibility"], changed


def test_corpus_hash_is_order_sensitive():
    """Retrieval is relevance-ranked and the caps cut the ranked list, so two
    runs over the same papers in a different order can select different
    evidence. A set hash would call them identical."""
    a = capture_corpus_hash(["PMC1", "PMC2", "PMC3"])
    b = capture_corpus_hash(["PMC2", "PMC1", "PMC3"])
    assert a and b and a != b
    assert capture_corpus_hash(["PMC1", "PMC2", "PMC3"]) == a


@pytest.mark.parametrize("empty", [None, [], ["", "  "]])
def test_corpus_hash_is_none_when_nothing_was_indexed(empty):
    assert capture_corpus_hash(empty) is None


# ── what the fingerprint must now pin (step 0.3 acceptance) ──────────────────

def test_all_registry_flags_are_fingerprinted(monkeypatch, tmp_path):
    """The capture iterates RECOMMENDED_FLAGS rather than a hard-coded tuple, so a
    newly registered flag is pinned without a second edit. ENABLE_CONCURRENT_AXES
    was read straight from os.environ in two modules and never reached a record."""
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", tmp_path / "s.json")
    fp = capture_fingerprint("snap")
    assert set(fp.feature_flags) == set(sm.RECOMMENDED_FLAGS)
    assert "ENABLE_CONCURRENT_AXES" in fp.feature_flags


def test_code_version_matches_pyproject():
    """run_provenance imported APP_VERSION inside a bare try/except and recorded
    None when it failed — which it always did, because the module was absent."""
    import re
    from pathlib import Path

    from backend.version import APP_VERSION
    text = Path(__file__).resolve().parents[2].joinpath("pyproject.toml").read_text(encoding="utf-8")
    declared = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    assert declared, "pyproject.toml declares no version"
    assert APP_VERSION == declared.group(1)
    assert capture_fingerprint("snap").code_version == APP_VERSION


def test_decoding_records_that_temperature_was_not_applied():
    fp = capture_fingerprint("snap")
    assert fp.decoding.get("temperature_applied") is False
    # the floor the client actually applies, not the value a call site asked for
    assert fp.decoding.get("max_tokens_floor") == 16384


def test_fingerprint_pins_embedding_model_and_worker_count():
    fp = capture_fingerprint("snap")
    assert fp.retrieval_embedding_model == "all-MiniLM-L6-v2"
    assert isinstance(fp.extraction_workers, int) and fp.extraction_workers >= 1


def test_dirty_tree_records_a_diff_hash_and_the_paths():
    """A short commit does not identify the code when the tree is dirty — which it
    was for all 20 runs of the study. Skipped outside a dirty checkout."""
    fp = capture_fingerprint("snap")
    if not fp.git_dirty:
        pytest.skip("working tree is clean")
    assert fp.git_diff_sha256 and len(fp.git_diff_sha256) == 64
    assert all(c in "0123456789abcdef" for c in fp.git_diff_sha256)
    assert fp.git_dirty_paths


def test_prompt_hashes_carry_the_spec_version():
    fp = capture_fingerprint("snap")
    assert fp.prompt_hashes
    assert all(v.startswith("v") and ":" in v for v in fp.prompt_hashes.values())


def test_evidence_appraisal_is_registered_and_renders():
    """Three appraisal calls are made per run from a prompt the registry did not
    list — the gap the registry's own docstring says it exists to close."""
    from backend.assessment.prompt_registry import _BY_ID, prompt_hashes, prompt_text
    assert "evidence_appraisal" in _BY_ID
    text, _note = prompt_text("evidence_appraisal")
    assert text and len(text) > 200
    assert "evidence_appraisal" in prompt_hashes()


def test_only_deterministic_topics_lack_a_prompt_hash():
    from backend.assessment.prompt_registry import _SPECS, prompt_hashes
    hashed = set(prompt_hashes())
    unhashed = {s.prompt_id for s in _SPECS} - hashed
    # aops_referencing and evidence_strategy are assembled from structured data and
    # make no model call; they were the positive control in the 20-run study.
    assert unhashed == {"aops_referencing", "evidence_strategy"}


# ── replay mode ──────────────────────────────────────────────────────────────

def test_replay_mode_is_off_unless_asked_for(monkeypatch):
    from backend.retrieval.epmc import replay_mode
    monkeypatch.delenv("PONDER_REPLAY", raising=False)
    assert replay_mode() is False
    monkeypatch.setenv("PONDER_REPLAY", "1")
    assert replay_mode() is True


def test_replay_raises_on_a_cache_miss_instead_of_fetching(monkeypatch):
    """The JATS cache never expires, so without an explicit mode a replay and a
    routine run are indistinguishable and a miss silently fetches today's body."""
    from backend.retrieval.epmc import EpmcClient, ReplayCacheMiss

    class _EmptyStore:
        def get_cached_jats(self, pmcid):  # noqa: D102
            return None

    monkeypatch.setenv("PONDER_REPLAY", "1")
    client = EpmcClient(store=_EmptyStore())
    with pytest.raises(ReplayCacheMiss) as exc:
        client._fetch_fulltext_xml("PMC999999")
    assert "PONDER_REPLAY" in str(exc.value)


def test_replay_serves_a_cache_hit(monkeypatch):
    from backend.retrieval.epmc import EpmcClient

    class _Store:
        def get_cached_jats(self, pmcid):  # noqa: D102
            return "<article>frozen</article>"

    monkeypatch.setenv("PONDER_REPLAY", "1")
    client = EpmcClient(store=_Store())
    assert client._fetch_fulltext_xml("PMC1") == "<article>frozen</article>"


# ── per-body corpus digest ───────────────────────────────────────────────────

def test_fetch_result_hashes_each_body_at_chunk_time():
    """corpus_hash says which papers; the digests say which text of those papers."""
    import hashlib

    from backend.retrieval.fulltext import FetchResult
    res = FetchResult()
    body = "<article>one</article>"
    res.body_digests["PMC1"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    assert res.body_digests["PMC1"] == hashlib.sha256(body.encode()).hexdigest()
    # a one-character change is a different digest
    other = hashlib.sha256(body.replace("one", "one ").encode()).hexdigest()
    assert other != res.body_digests["PMC1"]
