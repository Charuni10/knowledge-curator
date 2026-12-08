"""OpenAI embedding backend. Optional: only imports `openai` when actually used."""

from __future__ import annotations

import os

DEFAULT_MODEL = "text-embedding-3-small"


class OpenAIEmbeddingClient:
    def __init__(self, model: str = DEFAULT_MODEL, api_key: str | None = None):
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError(
                "the openai package is required for OpenAIEmbeddingClient — install it with "
                "`pip install openai`"
            ) from exc

        key = api_key or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set")

        self.model = model
        self._client = OpenAI(api_key=key)

    def embed(self, text: str) -> list[float]:
        response = self._client.embeddings.create(model=self.model, input=text)
        return response.data[0].embedding
