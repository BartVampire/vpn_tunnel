from fastapi import APIRouter
from .telegram import telegram_routers

router = APIRouter(prefix="/v1")

router.include_router(telegram_routers)
