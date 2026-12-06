"""Picks an LLMClient backend from the KC_LLM_PROVIDER env var. Default: free, local Ollama."""

from __future__ import annotations

import os

from knowledge_curator.llm.base import LLMClient


def get_client(provider: str | None = None) -> LLMClient:
    provider = (provider or os.environ.get("KC_LLM_PROVIDER") or "ollama").lower()

    if provider == "ollama":
        from knowledge_curator.llm.ollama_client import OllamaClient

        return OllamaClient(model=os.environ.get("KC_LLM_MODEL", "mistral"))

    if provider == "openai":
        from knowledge_curator.llm.openai_client import OpenAIClient

        return OpenAIClient(model=os.environ.get("KC_LLM_MODEL", "gpt-4o-mini"))

    raise ValueError(f"unknown KC_LLM_PROVIDER {provider!r} (expected 'ollama' or 'openai')")
