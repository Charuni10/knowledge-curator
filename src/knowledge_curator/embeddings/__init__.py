"""Pluggable embedding backends for RAG retrieval."""

from knowledge_curator.embeddings.base import EmbeddingClient
from knowledge_curator.embeddings.factory import get_embedding_client

__all__ = ["EmbeddingClient", "get_embedding_client"]
