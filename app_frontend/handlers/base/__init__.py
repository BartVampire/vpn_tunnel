from aiogram import Router
from .start_handler import router as start_router
from .menu_handler import router as menu_router
from .profile_handler import protected_router as profile_router

base_routers = Router(name="base_router")

base_routers.include_router(start_router)
base_routers.include_router(menu_router)
base_routers.include_router(profile_router)
