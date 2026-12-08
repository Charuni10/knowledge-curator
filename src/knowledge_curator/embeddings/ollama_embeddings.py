"""Local, free embedding backend via Ollama's REST API. No API key required."""

from __future__ import annotations

import requests

DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "nomic-embed-text"


class OllamaEmbeddingClient:
    def __init__(self, model: str = DEFAULT_MODEL, base_url: str = DEFAULT_BASE_URL):
        self.model = model
        self.base_url = base_url.rstrip("/")

    def embed(self, text: str) -> list[float]:
        payload = {"model": self.model, "prompt": text}

        try:
            response = requests.post(f"{self.base_url}/api/embeddings", json=payload, timeout=60)
            response.raise_for_status()
        except requests.ConnectionError as exc:
            raise RuntimeError(
                "could not reach Ollama at "
                f"{self.base_url} — is it running? (`ollama serve`, and `ollama pull {self.model}`)"
            ) from exc

        return response.json()["embedding"]
