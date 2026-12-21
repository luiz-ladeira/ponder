"""Settings manager unit tests."""

import json
import os
from pathlib import Path

import pytest

# NA-19: the download and the release discovery moved out of the settings
# manager into the source that owns them.
from backend.sources.aopwiki import download as _aopwiki_download

from backend.api.settings_mgr import (
    snapshot_release_label,
    apply_saved_settings,
    get_cap,
    is_configured,
    load_settings,
    RECOMMENDED_CAPS,
    save_settings,
    settings_status,
)


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.json"
    monkeypatch.setenv("SETTINGS_PATH", str(settings_file))
    monkeypatch.setenv("AOPWIKI_DUMP_PATH", str(tmp_path / "snapshot.xml"))
    # Clear any existing key or cap env vars so tests start from a clean slate.
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    for cap_key in RECOMMENDED_CAPS:
        monkeypatch.delenv(cap_key, raising=False)
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", settings_file)
    monkeypatch.setattr(sm, "_AOPWIKI_SNAPSHOT_PATH", tmp_path / "snapshot.xml")
    yield


def test_load_settings_empty_when_no_file():
    assert load_settings() == {}


def test_save_and_load_settings():
    save_settings({"ANTHROPIC_API_KEY": "sk-test-123"})
    s = load_settings()
    assert s["ANTHROPIC_API_KEY"] == "sk-test-123"


def test_save_merges_with_existing():
    save_settings({"ANTHROPIC_API_KEY": "sk-first"})
    save_settings({"NCBI_API_KEY": "ncbi-key"})
    s = load_settings()
    assert s["ANTHROPIC_API_KEY"] == "sk-first"
    assert s["NCBI_API_KEY"] == "ncbi-key"


def test_empty_string_not_saved():
    save_settings({"ANTHROPIC_API_KEY": "sk-first"})
    save_settings({"ANTHROPIC_API_KEY": ""})  # empty → should NOT overwrite
    s = load_settings()
    assert s["ANTHROPIC_API_KEY"] == "sk-first"


def test_is_configured_false_when_no_key():
    assert not is_configured()


def test_is_configured_true_after_save():
    save_settings({"ANTHROPIC_API_KEY": "sk-ant-valid"})
    assert is_configured()


def test_a_saved_provider_key_is_readable_but_never_enters_the_environment():
    """NS-07 reverses what this test used to assert, deliberately.

    The key used to be copied into ``os.environ`` on startup so downstream
    code could read it. An environment variable is inherited by every
    subprocess, appears in ``/proc`` to anyone running as the same user, and is
    dumped verbatim by most crash reporters — for a value whose only consumer
    is one function call away. It is now resolved on read and decrypted there.
    """
    import backend.api.settings_mgr as sm
    os.environ.pop("ANTHROPIC_API_KEY", None)
    save_settings({"ANTHROPIC_API_KEY": "sk-env-test"})
    apply_saved_settings()
    assert os.environ.get("ANTHROPIC_API_KEY") != "sk-env-test"
    assert sm.get_setting("ANTHROPIC_API_KEY") == "sk-env-test"
    assert "sk-env-test" not in sm._SETTINGS_PATH.read_text()


def test_a_non_secret_setting_still_reaches_the_environment():
    """The model picker is not a credential and the pipeline reads it there."""
    save_settings({"ANTHROPIC_MODEL": "claude-sonnet-5-5"})
    apply_saved_settings()
    assert os.environ.get("ANTHROPIC_MODEL") == "claude-sonnet-5-5"


def test_settings_status_keys():
    status = settings_status()
    assert "anthropic_api_key_set" in status
    assert "aopwiki_snapshot_exists" in status
    assert "is_configured" in status


# ── cap tests ──────────────────────────────────────────────────────────────────

def test_caps_default_to_recommended():
    """With no saved settings and no env vars, get_cap returns recommended defaults."""
    for key, rec in RECOMMENDED_CAPS.items():
        assert get_cap(key) == rec, f"{key}: expected {rec}, got {get_cap(key)}"


def test_caps_saved_and_loaded():
    """A saved cap value persists and get_cap returns it."""
    save_settings({"MAX_ARTICLES": 42})
    assert get_cap("MAX_ARTICLES") == 42


def test_caps_blank_keeps_recommended():
    """Saving an empty string for a cap does not overwrite the recommended default."""
    save_settings({"MAX_ARTICLES": ""})
    assert get_cap("MAX_ARTICLES") == RECOMMENDED_CAPS["MAX_ARTICLES"]


def test_caps_clamped():
    """Out-of-range cap values are clamped to the documented bounds."""
    save_settings({"MAX_ARTICLES": 9999})   # above max 500
    assert get_cap("MAX_ARTICLES") == 500
    save_settings({"MAX_ARTICLES": 0})      # below min 1
    assert get_cap("MAX_ARTICLES") == 1
    save_settings({"MAX_STMTS_PER_KEY": 999})  # above max 100
    assert get_cap("MAX_STMTS_PER_KEY") == 100
    save_settings({"MAX_ITER": 0})          # below min 1
    assert get_cap("MAX_ITER") == 1


def test_settings_status_exposes_caps_and_recommended():
    """settings_status() returns both effective cap values and recommended defaults."""
    save_settings({"MAX_FULL_TEXT": 10})
    status = settings_status()
    assert status["cap_max_articles"] == RECOMMENDED_CAPS["MAX_ARTICLES"]
    assert status["cap_max_full_text"] == 10
    assert status["cap_max_stmts_per_key"] == RECOMMENDED_CAPS["MAX_STMTS_PER_KEY"]
    assert status["cap_max_iter"] == RECOMMENDED_CAPS["MAX_ITER"]
    assert "recommended_caps" in status
    assert status["recommended_caps"] == RECOMMENDED_CAPS


# ── AOP-Wiki snapshot currency (quarterly version check) ─────────────────────

_FAKE_DOWNLOADS_HTML = """
<table><tr><th>Date</th><th>Link</th></tr>
<tr><td>2026-10-01</td><td><a href="downloads/aop-wiki-xml-2026-10-01.gz">Download</a></td></tr>
<tr><td>2026-07-01</td><td><a href="downloads/aop-wiki-xml-2026-07-01.gz">Download</a></td></tr>
<tr><td>2026-04-01</td><td><a href="downloads/aop-wiki-xml-2026-04-01.gz">Download</a></td></tr>
</table>
"""


def _patch_meta_path(monkeypatch, tmp_path):
    """Point the sidecar meta at tmp_path (fixture only patches the snapshot path)."""
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_AOPWIKI_META_PATH", tmp_path / "snapshot.xml.meta.json")
    return sm


def test_discover_latest_quarterly_picks_newest():
    from backend.api.settings_mgr import discover_latest_quarterly
    res = discover_latest_quarterly(fetch_html=lambda url: _FAKE_DOWNLOADS_HTML)
    assert res["date"] == "2026-10-01"
    assert res["url"] == "https://aopwiki.org/downloads/aop-wiki-xml-2026-10-01.gz"
    assert res["error"] is None


def test_discover_latest_quarterly_no_links():
    from backend.api.settings_mgr import discover_latest_quarterly
    res = discover_latest_quarterly(fetch_html=lambda url: "<html>no releases</html>")
    assert res["date"] is None
    assert res["error"]


def test_discover_latest_quarterly_network_error_is_reported():
    from backend.api.settings_mgr import discover_latest_quarterly
    def boom(url):
        raise RuntimeError("connection refused")
    res = discover_latest_quarterly(fetch_html=boom)
    assert res["date"] is None
    assert "connection refused" in res["error"]


def test_currency_no_snapshot_not_outdated(monkeypatch, tmp_path):
    sm = _patch_meta_path(monkeypatch, tmp_path)
    monkeypatch.setattr(_aopwiki_download, "_default_fetch_html", lambda url: _FAKE_DOWNLOADS_HTML)
    monkeypatch.setattr(_aopwiki_download, "_latest_cache", {"ts": 0.0, "value": None})
    res = sm.snapshot_currency()
    assert res["exists"] is False
    assert res["outdated"] is False
    assert res["latest_quarterly"] == "2026-10-01"


def test_currency_unknown_provenance_is_outdated(monkeypatch, tmp_path):
    sm = _patch_meta_path(monkeypatch, tmp_path)
    (tmp_path / "snapshot.xml").write_text("<data/>")  # snapshot exists, no sidecar
    monkeypatch.setattr(_aopwiki_download, "_default_fetch_html", lambda url: _FAKE_DOWNLOADS_HTML)
    monkeypatch.setattr(_aopwiki_download, "_latest_cache", {"ts": 0.0, "value": None})
    res = sm.snapshot_currency()
    assert res["exists"] is True
    assert res["local_release_known"] is False
    assert res["outdated"] is True


def test_currency_pinned_to_latest_not_outdated(monkeypatch, tmp_path):
    sm = _patch_meta_path(monkeypatch, tmp_path)
    (tmp_path / "snapshot.xml").write_text("<data/>")
    sm._write_snapshot_meta("2026-10-01", "https://aopwiki.org/x.gz", "abc")
    monkeypatch.setattr(_aopwiki_download, "_default_fetch_html", lambda url: _FAKE_DOWNLOADS_HTML)
    monkeypatch.setattr(_aopwiki_download, "_latest_cache", {"ts": 0.0, "value": None})
    res = sm.snapshot_currency()
    assert res["local_release"] == "2026-10-01"
    assert res["local_release_known"] is True
    assert res["outdated"] is False


def test_currency_old_quarterly_is_outdated(monkeypatch, tmp_path):
    sm = _patch_meta_path(monkeypatch, tmp_path)
    (tmp_path / "snapshot.xml").write_text("<data/>")
    sm._write_snapshot_meta("2026-07-01", "https://aopwiki.org/old.gz", "abc")
    monkeypatch.setattr(_aopwiki_download, "_default_fetch_html", lambda url: _FAKE_DOWNLOADS_HTML)
    monkeypatch.setattr(_aopwiki_download, "_latest_cache", {"ts": 0.0, "value": None})
    res = sm.snapshot_currency()
    assert res["local_release"] == "2026-07-01"
    assert res["outdated"] is True


def test_the_daily_check_forces_a_fresh_look_and_stamps_the_time(monkeypatch, tmp_path):
    sm = _patch_meta_path(monkeypatch, tmp_path)
    (tmp_path / "snapshot.xml").write_text("<data/>")
    sm._write_snapshot_meta("2026-07-01", "https://aopwiki.org/old.gz", "abc")
    calls = []
    monkeypatch.setattr(_aopwiki_download, "_default_fetch_html",
                        lambda url: calls.append(url) or _FAKE_DOWNLOADS_HTML)
    # A fresh cache entry would be served without a fetch; the daily check ignores it.
    import time
    monkeypatch.setattr(_aopwiki_download, "_latest_cache",
                        {"ts": time.time(), "value": {"date": "2026-04-01", "url": "u", "error": None}})
    monkeypatch.setattr(sm, "_daily_check", {"checked_at": None})
    assert sm.snapshot_currency()["checked_at"] is None
    res = sm.check_snapshot_daily()
    assert calls, "the check must reach aopwiki.org's downloads page"
    assert res["latest_quarterly"] == "2026-10-01" and res["outdated"] is True
    assert res["checked_at"]


def test_currency_offline_does_not_nag(monkeypatch, tmp_path):
    sm = _patch_meta_path(monkeypatch, tmp_path)
    (tmp_path / "snapshot.xml").write_text("<data/>")
    sm._write_snapshot_meta("2026-07-01", "https://aopwiki.org/old.gz", "abc")
    def boom(url):
        raise RuntimeError("offline")
    monkeypatch.setattr(_aopwiki_download, "_default_fetch_html", boom)
    monkeypatch.setattr(_aopwiki_download, "_latest_cache", {"ts": 0.0, "value": None})
    res = sm.snapshot_currency()
    assert res["latest_quarterly"] is None
    assert res["outdated"] is False      # cannot check → do not nag
    assert res["error"]


# ── snapshot provenance label (human-readable quarterly date, not the hash) ──────

def test_snapshot_release_label_quarterly(monkeypatch):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_read_snapshot_meta",
                        lambda: {"release": "2026-10-01", "sha256": "68d69ec06e92ffff"})
    assert snapshot_release_label("68d69ec06e92") == "2026-10-01 quarterly release"
    # no-arg also resolves from the sidecar
    assert snapshot_release_label() == "2026-10-01 quarterly release"


def test_snapshot_release_label_nightly(monkeypatch):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_read_snapshot_meta",
                        lambda: {"release": "nightly", "sha256": "abc123abc123"})
    assert "nightly" in snapshot_release_label("abc123abc123")


def test_snapshot_release_label_unknown_falls_back_to_id(monkeypatch):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_read_snapshot_meta", lambda: None)
    assert snapshot_release_label("68d69ec06e92deadbeef") == "id 68d69ec06e92"


def test_snapshot_release_label_mismatched_id_not_trusted(monkeypatch):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_read_snapshot_meta",
                        lambda: {"release": "2026-10-01", "sha256": "aaaaaaaaaaaa"})
    # version differs from the sidecar's file → do not claim its date
    assert snapshot_release_label("bbbbbbbbbbbb") == "id bbbbbbbbbbbb"


# ── Phase-3: per-stage model routing (EXTRACTION_MODEL / VERDICT_MODEL) ───────

# The Gemini role-routing tests that stood here were removed with the provider
# (step 0.2); the Claude equivalents below cover the same routing rules.

def _anthropic_env(monkeypatch, tmp_path):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", tmp_path / "s.json")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    for k in ("ANTHROPIC_MODEL", "GEMINI_MODEL", "EXTRACTION_MODEL", "VERDICT_MODEL"):
        monkeypatch.delenv(k, raising=False)
    return sm


def test_get_model_anthropic_role_defaults(monkeypatch, tmp_path):
    sm = _anthropic_env(monkeypatch, tmp_path)
    assert sm.get_model("extraction") == "claude-haiku-5-5"
    assert sm.get_model("verdict") == "claude-sonnet-5-5"


def test_get_model_anthropic_picker_and_role_override(monkeypatch, tmp_path):
    sm = _anthropic_env(monkeypatch, tmp_path)
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
    assert sm.get_model("extraction") == "claude-sonnet-5-5"
    monkeypatch.setenv("EXTRACTION_MODEL", "claude-haiku-5-5")
    assert sm.get_model("extraction") == "claude-haiku-5-5"
    assert sm.get_model("verdict") == "claude-sonnet-5-5"


def test_anthropic_extraction_never_routes_to_opus(monkeypatch, tmp_path):
    sm = _anthropic_env(monkeypatch, tmp_path)
    monkeypatch.setenv("EXTRACTION_MODEL", "claude-opus-5-5")
    assert sm.get_model("extraction") == "claude-sonnet-5-5"   # downgraded
    monkeypatch.setenv("VERDICT_MODEL", "claude-opus-5-5")
    assert sm.get_model("verdict") == "claude-opus-5-5"        # verdict may be Opus


def test_stale_gemini_model_ignored_under_anthropic(monkeypatch, tmp_path):
    """A GEMINI_MODEL left in settings must not leak into Claude requests."""
    sm = _anthropic_env(monkeypatch, tmp_path)
    monkeypatch.setenv("VERDICT_MODEL", "gemini-2.5-pro")
    assert sm.get_model("verdict") == "claude-sonnet-5-5"


def test_is_configured_follows_provider(monkeypatch, tmp_path):
    sm = _anthropic_env(monkeypatch, tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert sm.is_configured() is False
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")      # wrong provider's key
    assert sm.is_configured() is False
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-key")
    assert sm.is_configured() is True


def test_settings_status_reports_provider(monkeypatch, tmp_path):
    sm = _anthropic_env(monkeypatch, tmp_path)
    status = sm.settings_status()
    assert status["llm_provider"] == "anthropic"
    assert "anthropic" in status["provider_model_choices"]
    assert status["verdict_model_effective"] == "claude-sonnet-5-5"


# ── Phase-5: speed presets ────────────────────────────────────────────────────

def test_preset_bundle_values():
    import backend.api.settings_mgr as sm
    assert sm.PRESETS["fast"] == {"MAX_FULL_TEXT": 25, "MAX_ITER": 20, "MAX_STMTS_PER_KEY": 10, "GATHER_SHARDS": 4}
    assert sm.PRESETS["balanced"] == {"MAX_FULL_TEXT": 40, "MAX_ITER": 30, "MAX_STMTS_PER_KEY": 12, "GATHER_SHARDS": 4}
    assert sm.PRESETS["thorough"] == {"MAX_FULL_TEXT": 60, "MAX_ITER": 40, "MAX_STMTS_PER_KEY": 15, "GATHER_SHARDS": 6}


def test_active_preset_detection(monkeypatch, tmp_path):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", tmp_path / "s.json")
    for k in ("MAX_FULL_TEXT", "MAX_ITER", "MAX_STMTS_PER_KEY", "GATHER_SHARDS"):
        monkeypatch.delenv(k, raising=False)
    assert sm._active_preset_name() is None          # defaults match no preset
    sm.save_settings(dict(sm.PRESETS["balanced"]))
    assert sm._active_preset_name() == "balanced"
    # a single divergent cap breaks the match
    sm.save_settings({"MAX_ITER": 99})
    assert sm._active_preset_name() is None
