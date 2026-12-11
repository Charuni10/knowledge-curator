import asyncio
import json
import math
from dataclasses import dataclass

from app.models.chunk import Chunk
from app.models.resource import Resource
from app.repositories.chunk_repository import ChunkRepository
from app.repositories.resource_repository import ResourceRepository

from knowledge_curator.embeddings.base import EmbeddingClient
from knowledge_curator.llm.base import LLMClient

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
class Answer:
    text: str
    sources: list[Resource]


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class AskService:
    def __init__(self, session, llm_client: LLMClient, embedding_client: EmbeddingClient):
        self.resources = ResourceRepository(session)
        self.chunks = ChunkRepository(session)
        self.llm_client = llm_client
        self.embedding_client = embedding_client

    async def ask(
        self, user_id: str, question: str, resource_id: str | None, top_k: int
    ) -> Answer:
        chunks: list[Chunk] = (
            await self.chunks.list_for_resource(resource_id, user_id)
            if resource_id
            else await self.chunks.list_for_user(user_id)
        )
        if not chunks:
            return Answer(
                text="Nothing saved yet to answer from -- add some resources first.",
                sources=[],
            )

        query_embedding = await asyncio.to_thread(self.embedding_client.embed, question)

        scored = sorted(
            chunks,
            key=lambda c: _cosine_similarity(query_embedding, json.loads(c.embedding)),
            reverse=True,
        )[:top_k]

        resources = await self.resources.list_by_user(user_id)
        resources_by_id = {r.id: r for r in resources}

        context = "\n\n".join(
            f"[Source: {resources_by_id[c.resource_id].title or resources_by_id[c.resource_id].url}]\n"
            f"{c.text}"
            for c in scored
            if c.resource_id in resources_by_id
        )

        prompt = ANSWER_PROMPT_TEMPLATE.format(question=question, context=context)
        answer_text = await asyncio.to_thread(
            self.llm_client.complete, prompt, ANSWER_SYSTEM_PROMPT
        )

        seen_ids: set[str] = set()
        sources: list[Resource] = []
        for c in scored:
            resource = resources_by_id.get(c.resource_id)
            if resource and resource.id not in seen_ids:
                sources.append(resource)
                seen_ids.add(resource.id)

        return Answer(text=answer_text, sources=sources)
