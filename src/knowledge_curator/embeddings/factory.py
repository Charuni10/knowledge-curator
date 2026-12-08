"""Picks an EmbeddingClient backend from KC_EMBEDDING_PROVIDER. Default: free, local Ollama."""

from __future__ import annotations

import os

from knowledge_curator.embeddings.base import EmbeddingClient


def get_embedding_client(provider: str | None = None) -> EmbeddingClient:
    provider = (provider or os.environ.get("KC_EMBEDDING_PROVIDER") or "ollama").lower()

    if provider == "ollama":
        from knowledge_curator.embeddings.ollama_embeddings import OllamaEmbeddingClient

        return OllamaEmbeddingClient(model=os.environ.get("KC_EMBEDDING_MODEL", "nomic-embed-text"))

    if provider == "openai":
        from knowledge_curator.embeddings.openai_embeddings import OpenAIEmbeddingClient

        return OpenAIEmbeddingClient(model=os.environ.get("KC_EMBEDDING_MODEL", "text-embedding-3-small"))

    raise ValueError(f"unknown KC_EMBEDDING_PROVIDER {provider!r} (expected 'ollama' or 'openai')")
