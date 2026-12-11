import asyncio
import json
from pathlib import Path
from uuid import uuid4

from app.core.error_codes import ErrorCode
from app.core.exceptions import BadRequestException, NotFoundException
from app.models.resource import Resource
from app.repositories.chunk_repository import ChunkRepository
from app.repositories.resource_repository import ResourceRepository
from app.schemas.resource import AddResourceRequest

from knowledge_curator.embeddings.base import EmbeddingClient
from knowledge_curator.enrich import enrich_resource
from knowledge_curator.graph.memory_client import MemoryGraphClient
from knowledge_curator.ingest import classify_url, extract_blog, extract_youtube
from knowledge_curator.llm.base import LLMClient
from knowledge_curator.rag import chunk_text
from knowledge_curator.study_path import generate_study_path, place_new_topic, seed_taxonomy

GRAPH_DIR = Path("backend_data/graphs")


def graph_path_for_user(user_id: str) -> Path:
    GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    return GRAPH_DIR / f"{user_id}.json"


def graph_client_for_user(user_id: str) -> MemoryGraphClient:
    """Per-user topic graph. Memory/JSON backend only for the web app for now --
    Neo4j multi-tenancy would need a user_id property on every node, left for later."""
    return MemoryGraphClient(graph_path_for_user(user_id))


class ResourceService:
    def __init__(self, session, llm_client: LLMClient, embedding_client: EmbeddingClient):
        self.resources = ResourceRepository(session)
        self.chunks = ChunkRepository(session)
        self.llm_client = llm_client
        self.embedding_client = embedding_client

    async def add_resource(self, user_id: str, request: AddResourceRequest) -> Resource:
        if request.url:
            if await self.resources.exists_by_url_for_user(request.url, user_id):
                raise BadRequestException(
                    message="Resource already saved", error_code=ErrorCode.DUPLICATE_RESOURCE
                )
            source_type = await asyncio.to_thread(classify_url, request.url)
            if source_type == "youtube":
                extracted = await asyncio.to_thread(extract_youtube, request.url)
                title, content = None, extracted.text
            else:
                extracted = await asyncio.to_thread(extract_blog, request.url)
                title, content = extracted.title, extracted.text
            url = request.url
        else:
            url = f"manual://{uuid4()}"
            source_type = "manual"
            title, content = request.title, request.text

        enrichment = await asyncio.to_thread(enrich_resource, content, self.llm_client)

        resource = Resource(
            user_id=user_id,
            url=url,
            source_type=source_type,
            title=title,
            content=content,
            summary=enrichment.summary,
            key_points=json.dumps(enrichment.key_points),
            category=enrichment.category,
            is_new_category=enrichment.is_new_category,
        )
        resource = await self.resources.create(resource)

        chunks = chunk_text(resource.content)
        embeddings = await asyncio.to_thread(
            lambda: [self.embedding_client.embed(c) for c in chunks]
        )
        await self.chunks.replace_for_resource(
            resource.id, chunks, [json.dumps(e) for e in embeddings]
        )

        await asyncio.to_thread(self._place_in_graph, user_id, enrichment.category)

        return resource

    def _place_in_graph(self, user_id: str, category: str) -> None:
        graph = graph_client_for_user(user_id)
        seed_taxonomy(graph)
        if category not in graph.topics():
            place_new_topic(category, graph, self.llm_client)

    async def list_resources(self, user_id: str) -> list[Resource]:
        return await self.resources.list_by_user(user_id)

    async def update_category(self, user_id: str, resource_id: str, category: str) -> Resource:
        resource = await self.resources.get_by_id_for_user(resource_id, user_id)
        if resource is None:
            raise NotFoundException(message="Resource not found", error_code=ErrorCode.NOT_FOUND)

        resource.category = category
        resource.is_new_category = False
        await self.resources.save(resource)

        await asyncio.to_thread(self._place_in_graph, user_id, category)

        return resource

    async def get_study_path(self, user_id: str) -> list[tuple[str, list[Resource]]]:
        graph = graph_client_for_user(user_id)
        seed_taxonomy(graph)

        resources = await self.resources.list_by_user(user_id)
        for resource in resources:
            if resource.category and resource.category not in graph.topics():
                await asyncio.to_thread(
                    self._place_in_graph, user_id, resource.category
                )

        order = generate_study_path(graph)

        by_category: dict[str, list[Resource]] = {topic: [] for topic in order}
        for resource in resources:
            if resource.category in by_category:
                by_category[resource.category].append(resource)

        return [(topic, by_category[topic]) for topic in order]
