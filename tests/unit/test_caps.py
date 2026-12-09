"""Tests for configurable retrieval caps in settings_mgr."""

from __future__ import annotations

import os

import pytest

from backend.api.settings_mgr import (
    RECOMMENDED_CAPS,
    get_cap,
    load_settings,
    reset_caps_to_recommended,
    save_settings,
    settings_status,
)


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.json"
    monkeypatch.setenv("SETTINGS_PATH", str(settings_file))
    monkeypatch.setenv("AOPWIKI_DUMP_PATH", str(tmp_path / "snapshot.xml"))
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", settings_file)
    monkeypatch.setattr(sm, "_AOPWIKI_SNAPSHOT_PATH", tmp_path / "snapshot.xml")
    # Clear cap env vars so tests start clean.
    for key in RECOMMENDED_CAPS:
        monkeypatch.delenv(key, raising=False)
    yield


def test_caps_default_to_recommended():
    for key, rec in RECOMMENDED_CAPS.items():
        assert get_cap(key) == rec


def test_caps_saved_and_loaded():
    save_settings({"MAX_ARTICLES": 100, "MAX_FULL_TEXT": 20})
    assert get_cap("MAX_ARTICLES") == 100
    assert get_cap("MAX_FULL_TEXT") == 20
    # Unsaved caps still return recommended.
    assert get_cap("MAX_STMTS_PER_KEY") == RECOMMENDED_CAPS["MAX_STMTS_PER_KEY"]


def test_caps_blank_keeps_recommended():
    # Save a value, then "clear" it with empty string — should fall back to recommended.
    save_settings({"MAX_ITER": 50})
    assert get_cap("MAX_ITER") == 50
    save_settings({"MAX_ITER": ""})   # empty → not saved (save_settings semantics)
    assert get_cap("MAX_ITER") == 50  # still 50 (empty didn't overwrite)

    # If the key was never saved, blank → recommended.
    s = load_settings()
    assert s.get("MAX_ARTICLES") is None
    assert get_cap("MAX_ARTICLES") == RECOMMENDED_CAPS["MAX_ARTICLES"]


def test_caps_clamped():
    lo, hi = 1, 500  # MAX_ARTICLES bounds
    save_settings({"MAX_ARTICLES": 0})     # below min → clamped to 1
    assert get_cap("MAX_ARTICLES") == lo
    save_settings({"MAX_ARTICLES": 9999})  # above max → clamped to 500
    assert get_cap("MAX_ARTICLES") == hi

    save_settings({"MAX_STMTS_PER_KEY": 0})
    assert get_cap("MAX_STMTS_PER_KEY") == 1
    save_settings({"MAX_STMTS_PER_KEY": 999})
    assert get_cap("MAX_STMTS_PER_KEY") == 100

    save_settings({"MAX_ITER": 0})
    assert get_cap("MAX_ITER") == 1
    save_settings({"MAX_ITER": 999})
    assert get_cap("MAX_ITER") == 100


def test_settings_status_exposes_caps_and_recommended():
    st = settings_status()
    assert "cap_max_articles" in st
    assert "cap_max_full_text" in st
    assert "cap_max_stmts_per_key" in st
    assert "cap_max_iter" in st
    assert "recommended_caps" in st
    recs = st["recommended_caps"]
    for key in ("MAX_ARTICLES", "MAX_FULL_TEXT", "MAX_STMTS_PER_KEY", "MAX_ITER"):
        assert key in recs
    # Effective values match recommended when nothing saved.
    assert st["cap_max_articles"] == RECOMMENDED_CAPS["MAX_ARTICLES"]
    assert st["cap_max_full_text"] == RECOMMENDED_CAPS["MAX_FULL_TEXT"]


def test_reset_caps_to_recommended_clears_saved(monkeypatch):
    """Startup reset drops persisted caps from settings.json but keeps API keys.

    (save_settings also mirrors caps into os.environ for the running process; a real
    restart starts with a clean env, so we delenv here to simulate the new session.)
    """
    save_settings({"MAX_ARTICLES": 42, "MAX_ITER": 90, "GEMINI_API_KEY": "sk-keep"})
    assert get_cap("MAX_ARTICLES") == 42
    reset_caps_to_recommended()
    # settings.json no longer carries the caps; API keys preserved
    assert load_settings().get("MAX_ARTICLES") is None
    assert load_settings().get("MAX_ITER") is None
    assert load_settings().get("GEMINI_API_KEY") == "sk-keep"
    # New session = fresh process env → effective caps fall back to recommended
    monkeypatch.delenv("MAX_ARTICLES", raising=False)
    monkeypatch.delenv("MAX_ITER", raising=False)
    assert get_cap("MAX_ARTICLES") == RECOMMENDED_CAPS["MAX_ARTICLES"]
    assert get_cap("MAX_ITER") == RECOMMENDED_CAPS["MAX_ITER"]
