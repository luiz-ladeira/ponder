"""Shared test isolation.

Settings resolution (``settings_mgr.get_setting``) reads the environment first and
then ``data/settings.json`` — the developer's own saved settings. Once the LLM
provider became a setting, any test that exercises model routing without patching
``_SETTINGS_PATH`` started to depend on whichever provider the developer last saved
in the UI: with ``LLM_PROVIDER=anthropic`` saved, the Gemini-path tests resolved
Claude model ids and failed.

This fixture makes every test hermetic: settings point at an empty tmp file and the
provider defaults to Gemini. A test that wants the Anthropic path sets
``LLM_PROVIDER`` itself (env wins over the settings file, and a module-level autouse
fixture runs after this one).
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", tmp_path / "settings.json", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    yield
