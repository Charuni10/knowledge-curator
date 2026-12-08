"""Provider-agnostic embedding interface, mirroring the LLMClient pattern."""

from __future__ import annotations

from typing import Protocol


class EmbeddingClient(Protocol):
    def embed(self, text: str) -> list[float]:
        """Return a dense vector embedding for a single piece of text."""
        ...
