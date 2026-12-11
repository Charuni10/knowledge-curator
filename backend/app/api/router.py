from fastapi import APIRouter

from app.api.resources_router import router as resources_router
from app.auth.router import router as auth_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router, prefix="/auth", tags=["Auth"])
api_router.include_router(resources_router, prefix="/resources", tags=["Resources"])
