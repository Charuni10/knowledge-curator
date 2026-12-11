from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.models.resource import Resource


class ChunkRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def replace_for_resource(
        self, resource_id: str, chunks: list[str], embeddings: list[str]
    ) -> None:
        await self.session.execute(delete(Chunk).where(Chunk.resource_id == resource_id))
        for index, (text, embedding) in enumerate(zip(chunks, embeddings)):
            self.session.add(
                Chunk(resource_id=resource_id, chunk_index=index, text=text, embedding=embedding)
            )
        await self.session.commit()

    async def list_for_user(self, user_id: str) -> list[Chunk]:
        result = await self.session.execute(
            select(Chunk).join(Resource).where(Resource.user_id == user_id)
        )
        return list(result.scalars().all())

    async def list_for_resource(self, resource_id: str, user_id: str) -> list[Chunk]:
        result = await self.session.execute(
            select(Chunk)
            .join(Resource)
            .where(Chunk.resource_id == resource_id, Resource.user_id == user_id)
        )
        return list(result.scalars().all())
