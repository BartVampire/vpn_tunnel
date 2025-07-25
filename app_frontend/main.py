import asyncio
import sys
from contextlib import asynccontextmanager

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.base import DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from api.v1.telegram.telegram_router import webhook_service, setup_webhook_router
from core import settings
from core.structlog_config import log as logger
from handlers import router
from middlewares.auth_middleware import AuthMiddleware
from middlewares.auth_required_middleware import AuthRequiredMiddleware
from services import redis_cache_manager, http_client, monitoring_service

# Инициализация бота и диспетчера
default_properties = DefaultBotProperties(parse_mode=ParseMode.HTML)
bot = Bot(token=settings.telegram.bot_token, default=default_properties)

key_builder = DefaultKeyBuilder(
    prefix="fsm"
)  # Создаем экземпляр KeyBuilder с нужным префиксом

# Redis storage для FSM
storage = RedisStorage.from_url(settings.redis.get_redis_url(), key_builder=key_builder)

dp = Dispatcher(storage=storage)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Управление жизненным циклом приложения
    """
    logger.info("🚀 Запуск Frontend сервиса...")

    try:
        # Подключаемся к Redis
        await redis_cache_manager.connect()
        logger.info("✅ Redis подключен")

        # Инициализируем HTTP клиент
        await http_client.initialize()
        logger.info("✅ HTTP клиент инициализирован")

        # Настраиваем мониторинг
        monitoring_service.setup_sentry(service_name="vpn-frontend")
        logger.info("✅ Sentry настроен")

        # Регистрируем middleware
        auth_middleware = AuthMiddleware()
        auth_required_middleware = AuthRequiredMiddleware()
        dp.update.middleware(auth_middleware)
        dp.update.middleware(auth_required_middleware)
        logger.info("✅ Middleware зарегистрированы")

        # Регистрируем роутеры
        dp.include_router(router)
        logger.info("✅ Роутеры зарегистрированы")

        # Устанавливаем вебхук
        if settings.telegram.use_webhook:
            await webhook_service.setup_webhook()
        else:
            # Запускаем polling в отдельной задаче
            asyncio.create_task(start_polling())

        logger.info("✅ Frontend сервис запущен успешно!")

        yield

    except Exception as exc:
        logger.error("Ошибка при запуске сервиса", exc_info=exc)
        monitoring_service.capture_exception(exc)
        sys.exit(1)

    finally:
        logger.info("🛑 Остановка Frontend сервиса...")

        # Останавливаем бота
        if settings.telegram.use_webhook:
            await webhook_service.remove_webhook()
        else:
            await dp.stop_polling()

        # Закрываем сессию бота
        await bot.session.close()

        # Закрываем соединения
        await http_client.close()
        await redis_cache_manager.disconnect()

        logger.info("✅ Frontend сервис остановлен")


async def start_polling():
    """Запуск polling режима"""
    try:
        logger.info("🔄 Запуск polling режима...")
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    except Exception as exc:
        logger.error("Ошибка в polling режиме", exc_info=exc)
        monitoring_service.capture_exception(exc)


# Создание FastAPI приложения
app = FastAPI(
    title="VPN Bot Frontend",
    description="Frontend сервис для VPN бота",
    version=settings.app.version,
    docs_url=settings.app.api_prefix + "/docsss" if settings.app.debug else None,
    redoc_url=settings.app.api_prefix + "/redoccc" if settings.app.debug else None,
    openapi_url=settings.app.api_prefix + "/openapi.json",
    swagger_ui_oauth2_redirect_url=settings.app.api_prefix + "/oauth2callback",
    lifespan=lifespan,
)

# CORS настройки
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.security.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Настройка Prometheus
instrumentator = monitoring_service.setup_prometheus(app_name="vpn_frontend")
instrumentator.instrument(app=app).expose(
    app=app, endpoint=settings.app.api_prefix + "/project_d_metrics"
)

# Подключение webhook роутера
webhook_router = setup_webhook_router(bot, dp)
app.include_router(prefix=settings.app.api_prefix, router=webhook_router)


print(app.routes)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.app.host,
        port=settings.app.port,
        reload=settings.app.debug,
    )
