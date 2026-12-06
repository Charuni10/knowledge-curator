"""OpenAI-compatible backend. Optional: only imports `openai` when actually used."""

from __future__ import annotations

import os

DEFAULT_MODEL = "gpt-4o-mini"


class OpenAIClient:
    def __init__(self, model: str = DEFAULT_MODEL, api_key: str | None = None):
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError(
                "the openai package is required for OpenAIClient — install it with "
                "`pip install openai`"
            ) from exc

        key = api_key or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set")

        self.model = model
        self._client = OpenAI(api_key=key)

    def complete(self, prompt: str, system: str | None = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = self._client.chat.completions.create(model=self.model, messages=messages)
        return response.choices[0].message.content or ""
