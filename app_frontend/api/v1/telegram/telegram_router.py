from datetime import datetime
from typing import Any, Dict

from aiogram import Bot, Dispatcher
from aiogram.types import Update
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse

from core import log as logger
from core import settings
from services.cache import redis_cache_manager
from services.webhook import WebhookService

router = APIRouter(prefix="/telegram", tags=["Telegram"])


# Глобальные переменные для бота и диспетчера
bot: Bot = None
dp: Dispatcher = None
webhook_service: WebhookService = None


def setup_webhook_router(bot_instance: Bot, dp_instance: Dispatcher) -> APIRouter:
    """
    Настройка роутера с переданными инстансами бота и диспетчера
    """
    global bot, dp, webhook_service
    bot = bot_instance
    dp = dp_instance
    webhook_service = WebhookService(bot, dp)
    return router


@router.post(
    f"/webhook/{settings.telegram.webhook_secret}",
    include_in_schema=False,  # Скрываем из документации
    response_class=JSONResponse,
)
async def telegram_webhook(request: Request, update_data: Dict[str, Any]):
    """
    Обработка вебхуков от Telegram
    """
    try:
        # Проверяем секретный токен
        secret_token = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
        if secret_token != settings.telegram.webhook_secret_token:
            logger.warning(
                "Невалидный секретный токен вебхука", extra={"ip": request.client.host}
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden"
            )

        # Создаем объект Update
        update = Update(**update_data)

        # Логируем
        logger.debug(
            f"Получен update: {update.update_id}",
            extra={
                "update_id": update.update_id,
                "type": update.event_type,
                "user_id": (
                    update.event_from_user.id if update.event_from_user else None
                ),
            },
        )

        # Обрабатываем update через диспетчер
        await dp.feed_update(bot, update)

        return {"ok": True}

    except Exception as exc:
        logger.error(
            "Ошибка при обработке вебхука",
            exc_info=exc,
            extra={"update_data": update_data},
        )
        # Возвращаем 200 чтобы Telegram не повторял запрос
        return {"ok": False, "error": str(exc)}


@router.get(
    "/healthz",
    summary="🏥 Проверка здоровья",
    response_model=Dict[str, Any],
    responses={
        200: {"description": "Сервис работает"},
        503: {"description": "Сервис недоступен"},
    },
)
async def health_check():
    """
    Проверка здоровья сервиса

    Проверяет:
    - Статус бота
    - Подключение к Redis
    - Подключение к Backend API
    """
    health_status = {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": settings.app.version,
        "checks": {},
    }

    # Проверка бота
    try:
        bot_user = await bot.get_me()
        health_status["checks"]["telegram_bot"] = {
            "status": "healthy",
            "username": bot_user.username,
        }
    except Exception as exc:
        health_status["checks"]["telegram_bot"] = {
            "status": "unhealthy",
            "error": str(exc),
        }
        health_status["status"] = "unhealthy"

    # Проверка Redis
    try:
        # Пробуем записать и прочитать тестовое значение
        test_key = "health:check"
        await redis_cache_manager.set(test_key, "ok", ttl=5)
        test_value = await redis_cache_manager.get(test_key)

        health_status["checks"]["redis"] = {
            "status": "healthy" if test_value == "ok" else "unhealthy"
        }
    except Exception as exc:
        health_status["checks"]["redis"] = {"status": "unhealthy", "error": str(exc)}
        health_status["status"] = "unhealthy"

    # Проверка Backend API
    try:
        from services.http_manager import http_client

        # Пробуем получить healthz от backend
        backend_health = await http_client.get("/healthz")
        health_status["checks"]["backend_api"] = {
            "status": "healthy",
            "response": backend_health,
        }
    except Exception as exc:
        health_status["checks"]["backend_api"] = {
            "status": "unhealthy",
            "error": str(exc),
        }
        health_status["status"] = "unhealthy"

    # Возвращаем соответствующий статус код
    if health_status["status"] == "unhealthy":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=health_status
        )

    return health_status


@router.get(
    "/healthz/liveness",
    summary="🫀 Проверка жизнеспособности",
    response_model=Dict[str, str],
    responses={200: {"description": "Сервис жив"}},
)
async def liveness_probe():
    """
    Простая проверка жизнеспособности для Kubernetes
    """
    return {"status": "Сервис жив", "timestamp": datetime.now().isoformat()}


@router.get(
    "/healthz/readiness",
    summary="✅ Проверка готовности",
    response_model=Dict[str, Any],
    responses={
        200: {"description": "Сервис готов"},
        503: {"description": "Сервис не готов"},
    },
)
async def readiness_probe():
    """
    Проверка готовности для Kubernetes
    """
    try:
        # Проверяем только критичные компоненты
        bot_user = await bot.get_me()

        # Проверка Redis
        await redis_cache_manager.get("test")

        return {
            "status": "ready",
            "timestamp": datetime.now().isoformat(),
            "bot_username": bot_user.username,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not_ready", "error": str(exc)},
        )
