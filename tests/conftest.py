"""Shared test isolation.

Settings resolution (``settings_mgr.get_setting``) reads the environment first and
then ``data/settings.json`` — the developer's own saved settings. Once the LLM
provider became a setting, any test that exercises model routing without patching
``_SETTINGS_PATH`` started to depend on whichever provider the developer last saved
in the UI: with ``LLM_PROVIDER=anthropic`` saved, the Gemini-path tests resolved
Claude model ids and failed.

This fixture makes every test hermetic: settings point at an empty tmp file and the
provider is set explicitly. A test that wants a different provider sets
``LLM_PROVIDER`` itself (env wins over the settings file, and a module-level autouse
fixture runs after this one).

The value was ``gemini`` until NA-29. That was written when there were two
adapters, and it outlived the Gemini adapter: once the provider was removed in step
0.2, every test in the suite ran against a provider name with no transport behind
it, which ``llm_provider.active_provider`` silently resolves to Anthropic with a
warning. The suite was therefore exercising the legacy-alias path rather than the
configuration a deployment actually runs, and anything asserting a resolved model id
was measuring the alias. It is now the one registered provider; per-provider
parametrisation lands with the second adapter, where it has something to iterate
over.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH", tmp_path / "settings.json", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    # The daily look at aopwiki.org/downloads is a network call; a test never starts it.
    monkeypatch.setenv("PONDER_SNAPSHOT_CHECK", "0")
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


@pytest.fixture(autouse=True)
def no_europe_pmc_relations(monkeypatch):
    """The paper-relations reader (P8) never reaches the network in a test. A test
    of it passes its own stub; anything else finds the call raising, which the
    matching step logs and survives."""
    from backend.retrieval import relations

    def _no_network(path, params):
        raise RuntimeError("no network in tests")

    monkeypatch.setattr(relations, "get_json", _no_network)
    yield


@pytest.fixture(autouse=True)
def no_literature_network(monkeypatch):
    """No test probes Europe PMC or NCBI. The status probes answer "up", the NCBI
    download raises, and the status cache and the Europe PMC breaker start fresh.
    A test of any of them installs its own stub."""
    from backend.retrieval import epmc, ncbi_pmc, source_status

    up = (True, "answering", 0.1)
    monkeypatch.setattr(source_status, "_probe_epmc_search", lambda: up)
    monkeypatch.setattr(source_status, "_probe_epmc_fulltext", lambda: up)
    monkeypatch.setattr(source_status, "_probe_ncbi", lambda: up)

    def _no_network(pmcid, timeout=0):
        raise ncbi_pmc.NcbiUnavailable("no network in tests")

    monkeypatch.setattr(ncbi_pmc, "get_once", _no_network)
    source_status.clear_cache()
    epmc.BREAKER.success()
    yield
    source_status.clear_cache()
    epmc.BREAKER.success()
