from fastapi import APIRouter

from .tracking_source import tracking_source_router
from .user import user_router

api_router = APIRouter()
api_router.include_router(user_router, prefix="/v1")
api_router.include_router(tracking_source_router, prefix="/v1")
