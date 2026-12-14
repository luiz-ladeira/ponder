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
    # The seeded administrator's credentials are no longer compiled into the
    # source (LS-13), so the suite has to name them like any other deployment.
    monkeypatch.setenv("PONDER_ADMIN_EMAIL", "admin@ponder.test")
    monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "ponder-test-admin-pw")
    # A key-encryption key of the suite's own, so no test reads, writes or
    # depends on the developer's. Tests that exercise a MISSING key clear it.
    monkeypatch.setenv("PONDER_KEK", "ponder-suite-key-encryption-key-0001")
    yield


@pytest.fixture(autouse=True)
def fresh_throttle_counters():
    """Rate-limit counters start empty for every test.

    They live in the process, so without this one test's sign-ins spend the
    budget of the next one and the failure appears in whichever test happens
    to run eleventh. The throttle's own tests clear and then fill the counters
    deliberately, so nothing here hides a real limit.
    """
    from backend.api import throttle
    throttle.reset_for_tests()
    yield
    throttle.reset_for_tests()
