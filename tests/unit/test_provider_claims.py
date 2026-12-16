"""Phase 4 (NA-29): the providers Ponder claims equal the adapters that exist.

``backend.llm_provider.PROVIDERS`` is the registry of adapters that can actually
run. Two directions have to hold, and until NA-29 only one of them was tested.

*Documents over registry* (tested since Phase 4): a current-facing document may
name a provider that is in the registry as something Ponder runs; it may name any
other provider only as planned work. When an NL- task registers a new adapter,
this test fails until the documents are updated, and that is its purpose.

*Registry over code* (added by NA-29): nothing made the code authoritative over
``PROVIDERS``. ``test_registry_is_not_empty`` was the only assertion about the
registry, so adding ``"openai"`` to the tuple with no transport behind it would
have made this file MORE permissive -- the documents would then have been allowed
to claim OpenAI, and ``make_client`` would have handed every caller an
``AnthropicClient`` regardless, because it ignores its ``provider`` argument when
it builds the transport. The three tests below close that: a provider is in the
registry only if an adapter class is named for it, ``make_client`` actually
returns that class, the provider id resolves to itself rather than through the
legacy-alias path, and its key/model settings exist.

What this file still does NOT audit, and a reader should not assume it does: the
in-app help page (``backend/api/app.py``), ``settings_mgr.SECRET_SETTINGS`` and
the session-log labels. Those are the surfaces a user sees, they still name
providers with no adapter, and they belong to files outside this change.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from backend import llm_provider
from backend.llm_provider import PROVIDERS

ROOT = Path(__file__).resolve().parents[2]

#: provider name as it appears in prose -> registry key
KNOWN_PROVIDERS = {
    "anthropic": "anthropic",
    "claude": "anthropic",
    "gemini": "gemini",
    "openai": "openai",
    "gpt-4": "openai",
}

#: registry key -> (name of the adapter class in ``llm_provider``, model-id prefix
#: that class can call). Deliberately written out here rather than derived from the
#: module: this table is the test's own statement of what an adapter IS, so a
#: provider added to ``PROVIDERS`` without one fails below instead of quietly
#: inheriting another provider's transport. Adding a line here is a claim that the
#: named class speaks that provider's API, and the assertions then check it.
ADAPTERS = {
    "anthropic": ("AnthropicClient", "claude"),
}

#: documents that describe what Ponder does now
CURRENT_FACING = [
    "README.md",
    ".env.example",
    "docs/ARCHITECTURE.md",
]

#: a paragraph naming an unregistered provider must say so in one of these words
PLANNED_WORDS = ("planned", "not called by this version", "after the first release")


def test_registry_is_not_empty():
    assert PROVIDERS, "no LLM adapter is registered"


@pytest.mark.parametrize("provider", PROVIDERS)
def test_every_registered_provider_has_an_adapter(provider: str):
    """A registered provider has a transport, and it is that provider's own.

    ``make_client`` takes a ``provider`` argument and then builds an
    ``AnthropicClient`` whatever it is given, which is correct while there is one
    adapter and silently wrong the moment there are two names and one transport.
    Asserting the returned object's class against this file's own table is what
    makes "Ponder calls X" a statement about code rather than about a tuple.
    """
    assert provider in ADAPTERS, (
        f"{provider!r} is registered in PROVIDERS but this test knows no adapter "
        "class for it. Either it has no transport -- in which case it is a planned "
        "provider and does not belong in PROVIDERS -- or the adapter exists and "
        "must be named in ADAPTERS here."
    )
    class_name, model_prefix = ADAPTERS[provider]
    adapter = getattr(llm_provider, class_name, None)
    assert adapter is not None, (
        f"{provider!r} claims adapter {class_name!r}, which llm_provider does not define"
    )
    client = llm_provider.make_client(key="test-key-never-sent", provider=provider)
    assert isinstance(client, adapter), (
        f"make_client(provider={provider!r}) returned {type(client).__name__}, not "
        f"{class_name} -- the provider axis is being ignored, so a second registered "
        "provider would be served another provider's API."
    )
    assert hasattr(client.models, "generate_content"), (
        f"{class_name} does not expose the models.generate_content surface the "
        "pipeline calls"
    )
    choices = llm_provider.PROVIDER_MODEL_CHOICES.get(provider) or []
    assert choices, f"{provider!r} is registered but offers no model in the picker"
    assert all(m.lower().startswith(model_prefix) for m in choices), (
        f"{provider!r} offers models {choices} that {class_name} cannot call "
        f"(expected ids beginning {model_prefix!r})"
    )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_registered_provider_resolves_to_itself(provider: str, monkeypatch):
    """Configuring a registered provider selects it, not a redirect.

    ``active_provider`` resolves the removed ``gemini``/``google`` names to
    Anthropic with a warning so an old settings file keeps working. That mercy is
    also the hole: a name put into PROVIDERS that the resolver does not recognise
    comes back as ``anthropic``, and every caller then runs a provider the user did
    not configure. A registered provider must survive its own round trip.
    """
    monkeypatch.setenv(llm_provider.PROVIDER_SETTING, provider)
    assert llm_provider.active_provider() == provider


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_registered_provider_has_key_and_model_settings(provider: str):
    """The per-provider setting names exist, and name no unregistered provider."""
    assert provider in llm_provider.API_KEY_SETTING, (
        f"{provider!r} is registered but has no API-key setting name"
    )
    assert provider in llm_provider.MODEL_SETTING, (
        f"{provider!r} is registered but has no model setting name"
    )


@pytest.mark.parametrize(
    "mapping_name", ["API_KEY_SETTING", "MODEL_SETTING", "PROVIDER_MODEL_CHOICES"],
)
def test_no_unregistered_provider_carries_settings(mapping_name: str):
    """A provider with no adapter contributes no settable key or model.

    A key that can be saved for a provider that cannot be called is a claim in
    itself: the Settings screen offering it tells the user Ponder will use it.
    """
    mapping = getattr(llm_provider, mapping_name)
    extra = set(mapping) - set(PROVIDERS)
    assert not extra, (
        f"llm_provider.{mapping_name} carries entries for {sorted(extra)}, which are "
        f"not registered adapters {PROVIDERS}"
    )


def test_env_example_default_provider_is_registered():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("LLM_PROVIDER="))
    value = line.split("=", 1)[1].split("#", 1)[0].strip()
    assert value in PROVIDERS, (
        f".env.example defaults LLM_PROVIDER to {value!r}, which is not a registered "
        f"adapter {PROVIDERS}"
    )


def test_the_suite_itself_runs_on_a_registered_provider(monkeypatch):
    """conftest's autouse fixture configures a provider that exists.

    Until NA-29 it set ``LLM_PROVIDER=gemini``, so the whole suite ran against a
    provider with no transport and reached Anthropic only through the legacy-alias
    redirect. Asserting it here means the next edit of that line cannot quietly put
    the suite back on a provider nothing can call.
    """
    import os
    assert os.environ.get("LLM_PROVIDER") in PROVIDERS, (
        "tests/conftest.py configures LLM_PROVIDER="
        f"{os.environ.get('LLM_PROVIDER')!r}, which is not a registered adapter "
        f"{PROVIDERS}"
    )


def test_the_topic_engine_refuses_a_model_no_adapter_can_call(monkeypatch):
    """A fallback to an uncallable model is not graceful degradation.

    ``topic_engine._fallback_model`` is the live path for every caller that reaches
    ``_llm_json`` without going through ``run_topics`` (aop_routes, essentiality,
    subject_extractor, the KE orchestrator). It used to sit beside a module-level
    ``_MODEL_DEFAULT = "gemini-2.5-flash"``; that constant had no reader, but the
    behaviour it described -- post a Gemini id to the only adapter there is -- would
    have produced a 404 that the topic layer's broad ``except`` reads as "the model
    returned nothing". The engine now says which model was configured and that
    nothing can call it.
    """
    from backend.assessment import topic_engine

    assert not hasattr(topic_engine, "_MODEL_DEFAULT"), (
        "topic_engine declares a module-level model default again; the model is "
        "resolved from settings and this module should declare none"
    )
    monkeypatch.setattr(
        llm_provider, "default_model",
        lambda role="verdict", provider=None: "gemini-2.5-flash",
    )
    with pytest.raises(llm_provider.LLMProviderError) as excinfo:
        topic_engine._fallback_model()
    assert "gemini-2.5-flash" in str(excinfo.value)


@pytest.mark.parametrize("relpath", CURRENT_FACING)
def test_unregistered_providers_are_named_only_as_planned(relpath: str):
    text = (ROOT / relpath).read_text(encoding="utf-8")
    bad = []
    for para in text.split("\n\n"):
        low = para.lower()
        named = {key for word, key in KNOWN_PROVIDERS.items() if word in low}
        unregistered = named - set(PROVIDERS)
        if unregistered and not any(w in low for w in PLANNED_WORDS):
            bad.append(f"{sorted(unregistered)} in: {' '.join(para.split())[:160]}")
    assert not bad, (
        f"{relpath} names an adapter that is not registered {PROVIDERS}, without saying "
        "it is planned:\n" + "\n".join(bad)
    )
