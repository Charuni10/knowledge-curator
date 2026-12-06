"""Pluggable LLM backends. Swap providers via KC_LLM_PROVIDER without touching callers."""

from knowledge_curator.llm.base import LLMClient
from knowledge_curator.llm.factory import get_client

__all__ = ["LLMClient", "get_client"]
