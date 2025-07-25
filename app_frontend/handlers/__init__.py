from aiogram import Router
from .base import base_routers

router = Router()
router.include_router(base_routers)
