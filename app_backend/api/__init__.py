from core import settings
from fastapi import APIRouter

from .v1 import api_router as v1_router

router = APIRouter(prefix=f"{settings.api.prefix}")

router.include_router(v1_router)
