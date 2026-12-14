"""Phase 4 (NA-29): the providers the documents name equal the adapters that exist.

``backend.llm_provider.PROVIDERS`` is the registry of adapters that can actually
run. A current-facing document may name a provider that is in that registry as
something Ponder runs; it may name any other provider only as planned work. When
an NL- task registers a new adapter, this test fails until the documents are
updated, and that is its purpose.
"""
from __future__ import annotations

from pathlib import Path

import pytest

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


def test_env_example_default_provider_is_registered():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("LLM_PROVIDER="))
    value = line.split("=", 1)[1].split("#", 1)[0].strip()
    assert value in PROVIDERS, (
        f".env.example defaults LLM_PROVIDER to {value!r}, which is not a registered "
        f"adapter {PROVIDERS}"
    )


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
