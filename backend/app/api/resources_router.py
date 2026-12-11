from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.core.clients import get_embedding_client_singleton, get_llm_client
from app.core.responses import ApiResponse
from app.db.session import get_db
from app.models.user import User
from app.schemas.resource import (
    AddResourceRequest,
    AskRequest,
    AskResponse,
    ResourceResponse,
    StudyPathTopic,
    UpdateCategoryRequest,
)
from app.services.ask_service import AskService
from app.services.resource_service import ResourceService

router = APIRouter()


def _resource_service(db: AsyncSession) -> ResourceService:
    return ResourceService(db, get_llm_client(), get_embedding_client_singleton())


def _ask_service(db: AsyncSession) -> AskService:
    return AskService(db, get_llm_client(), get_embedding_client_singleton())


@router.post("", status_code=201)
async def add_resource(
    request: AddResourceRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resource = await _resource_service(db).add_resource(current_user.id, request)
    return ApiResponse(
        success=True, message="Resource added", data=ResourceResponse.model_validate(resource)
    )


@router.get("")
async def list_resources(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resources = await _resource_service(db).list_resources(current_user.id)
    return ApiResponse(
        success=True,
        message="OK",
        data=[ResourceResponse.model_validate(r) for r in resources],
    )


@router.patch("/{resource_id}")
async def update_category(
    resource_id: str,
    request: UpdateCategoryRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    resource = await _resource_service(db).update_category(
        current_user.id, resource_id, request.category
    )
    return ApiResponse(
        success=True, message="Category updated", data=ResourceResponse.model_validate(resource)
    )


@router.get("/study-path")
async def study_path(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    topics = await _resource_service(db).get_study_path(current_user.id)
    data = [
        StudyPathTopic(
            topic=topic, resources=[ResourceResponse.model_validate(r) for r in resources]
        )
        for topic, resources in topics
    ]
    return ApiResponse(success=True, message="OK", data=data)


@router.post("/ask")
async def ask(
    request: AskRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    answer = await _ask_service(db).ask(
        current_user.id, request.question, request.resource_id, request.top_k
    )
    return ApiResponse(
        success=True,
        message="OK",
        data=AskResponse(
            text=answer.text, sources=[ResourceResponse.model_validate(r) for r in answer.sources]
        ),
    )
