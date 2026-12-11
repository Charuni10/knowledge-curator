from functools import lru_cache

from knowledge_curator.embeddings.base import EmbeddingClient
from knowledge_curator.embeddings.factory import get_embedding_client
from knowledge_curator.llm.base import LLMClient
from knowledge_curator.llm.factory import get_client


@lru_cache
def get_llm_client() -> LLMClient:
    return get_client()


@lru_cache
def get_embedding_client_singleton() -> EmbeddingClient:
    return get_embedding_client()
