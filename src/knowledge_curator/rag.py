"""Retrieval-augmented chat over saved resources.

Brute-force cosine similarity over chunk embeddings stored in SQLite — no
vector DB needed at this scale (a personal library of saved links, not a
production search index).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from knowledge_curator.embeddings.base import EmbeddingClient
from knowledge_curator.llm.base import LLMClient
from knowledge_curator.models import Resource, ResourceStore

CHUNK_SIZE = 800
CHUNK_OVERLAP = 100
DEFAULT_TOP_K = 5

ANSWER_SYSTEM_PROMPT = (
    "You answer questions using ONLY the provided excerpts from the user's saved "
    "resources. If the excerpts don't contain the answer, say so plainly instead of "
    "guessing or using outside knowledge."
)

ANSWER_PROMPT_TEMPLATE = """Question: {question}

Excerpts from saved resources:
{context}

Answer the question using only the excerpts above. Be concise."""


@dataclass
class RetrievedChunk:
    resource_id: int
    text: str
    score: float


@dataclass
class Answer:
    text: str
    sources: list[Resource]


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping fixed-size chunks for embedding."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def embed_resource(resource: Resource, embedding_client: EmbeddingClient, store: ResourceStore) -> int:
    """Chunk a resource's content and store an embedding per chunk. Returns chunk count."""
    chunks = chunk_text(resource.content)
    embeddings = [embedding_client.embed(chunk) for chunk in chunks]
    store.replace_chunks(resource.id, chunks, embeddings)
    return len(chunks)


def retrieve(
    question: str,
    store: ResourceStore,
    embedding_client: EmbeddingClient,
    top_k: int = DEFAULT_TOP_K,
) -> list[RetrievedChunk]:
    """Return the top-k stored chunks most similar to the question."""
    all_chunks = store.all_chunks()
    if not all_chunks:
        return []

    query_embedding = embedding_client.embed(question)
    scored = [
        RetrievedChunk(
            resource_id=chunk.resource_id,
            text=chunk.text,
            score=_cosine_similarity(query_embedding, chunk.embedding),
        )
        for chunk in all_chunks
    ]
    scored.sort(key=lambda c: c.score, reverse=True)
    return scored[:top_k]


def answer_question(
    question: str,
    store: ResourceStore,
    embedding_client: EmbeddingClient,
    llm_client: LLMClient,
    top_k: int = DEFAULT_TOP_K,
) -> Answer:
    """Retrieve relevant chunks and ask the LLM to answer grounded only in them."""
    retrieved = retrieve(question, store, embedding_client, top_k=top_k)
    if not retrieved:
        return Answer(text="Nothing saved yet to answer from — add some resources first.", sources=[])

    resources_by_id = {resource.id: resource for resource in store.list()}
    context = "\n\n".join(
        f"[Source: {resources_by_id[chunk.resource_id].title or resources_by_id[chunk.resource_id].url}]\n"
        f"{chunk.text}"
        for chunk in retrieved
        if chunk.resource_id in resources_by_id
    )

    prompt = ANSWER_PROMPT_TEMPLATE.format(question=question, context=context)
    answer_text = llm_client.complete(prompt, system=ANSWER_SYSTEM_PROMPT)

    seen_ids: set[int] = set()
    sources: list[Resource] = []
    for chunk in retrieved:
        resource = resources_by_id.get(chunk.resource_id)
        if resource and resource.id not in seen_ids:
            sources.append(resource)
            seen_ids.add(resource.id)

    return Answer(text=answer_text, sources=sources)
