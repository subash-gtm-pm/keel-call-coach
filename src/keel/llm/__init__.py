"""Provider selection."""

from __future__ import annotations

from pathlib import Path

from keel.config import Settings
from keel.llm.mock import MockLLM
from keel.llm.providers import (
    AnthropicProvider,
    OllamaProvider,
    OpenAIProvider,
    ProviderConfigError,
)

__all__ = ["ProviderConfigError", "build_provider"]


def build_provider(settings: Settings, hallucination_path: Path | None = None):
    name = settings.llm_provider
    if name == "mock":
        path = hallucination_path
        if path is None:
            path = settings.root / "data" / "fixtures" / "llm" / "hallucinations.json"
        return MockLLM(path)
    if name == "openai":
        return OpenAIProvider(settings)
    if name == "anthropic":
        return AnthropicProvider(settings)
    if name == "ollama":
        return OllamaProvider(settings)
    raise ProviderConfigError(
        f"Unknown KEEL_LLM_PROVIDER={name!r}. Use mock, openai, anthropic, or ollama."
    )
