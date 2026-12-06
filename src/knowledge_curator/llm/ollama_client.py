"""Local, free LLM backend via Ollama's REST API. No API key required."""

from __future__ import annotations

import requests

DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "mistral"


class OllamaClient:
    def __init__(self, model: str = DEFAULT_MODEL, base_url: str = DEFAULT_BASE_URL):
        self.model = model
        self.base_url = base_url.rstrip("/")

    def complete(self, prompt: str, system: str | None = None) -> str:
        payload = {"model": self.model, "prompt": prompt, "stream": False}
        if system:
            payload["system"] = system

        try:
            response = requests.post(f"{self.base_url}/api/generate", json=payload, timeout=120)
            response.raise_for_status()
        except requests.ConnectionError as exc:
            raise RuntimeError(
                "could not reach Ollama at "
                f"{self.base_url} — is it running? (`ollama serve`, and `ollama pull {self.model}`)"
            ) from exc

        return response.json()["response"]
