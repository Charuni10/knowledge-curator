from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.base_repository import BaseRepository
from app.models.resource import Resource


class ResourceRepository(BaseRepository[Resource]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Resource)

    async def list_by_user(self, user_id: str) -> list[Resource]:
        result = await self.session.execute(
            select(Resource).where(Resource.user_id == user_id).order_by(Resource.created_at)
        )
        return list(result.scalars().all())

    async def get_by_id_for_user(self, resource_id: str, user_id: str) -> Resource | None:
        result = await self.session.execute(
            select(Resource)
            .options(selectinload(Resource.chunks))
            .where(Resource.id == resource_id, Resource.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def exists_by_url_for_user(self, url: str, user_id: str) -> bool:
        result = await self.session.execute(
            select(Resource.id).where(Resource.url == url, Resource.user_id == user_id)
        )
        return result.scalar_one_or_none() is not None

    async def save(self, resource: Resource) -> Resource:
        await self.session.commit()
        await self.session.refresh(resource)
        return resource
