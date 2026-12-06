"""Provider-agnostic LLM client interface.

Every backend (Ollama, OpenAI, Azure OpenAI, Bedrock, ...) implements this one
method. Callers (summarize/categorize) only ever depend on this protocol, so
swapping providers never touches pipeline code.
"""

from __future__ import annotations

from typing import Protocol


class LLMClient(Protocol):
    def complete(self, prompt: str, system: str | None = None) -> str:
        """Return the model's plain-text completion for a single-turn prompt."""
        ...
