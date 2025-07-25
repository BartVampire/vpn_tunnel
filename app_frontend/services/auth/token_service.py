from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from core import log as logger
from services.cache import redis_cache_manager
from services.http_manager import http_client


class TokenService:
    """
    Сервис для работы с токенами на frontend.
    Отвечает только за получение токенов из Redis и обновление через backend
    """

    def __init__(self):
        self.redis_cache = redis_cache_manager
        # Локальный кеш для минимизации запросов к Redis (для высокого RPS)
        self._local_cache: Dict[str, tuple[str, datetime]] = {}
        self._cache_ttl = 120  # 120 секунд локального кеша

    async def get_valid_access_token(self, telegram_id: int) -> Optional[str]:
        """
        Получение валидного access токена
        Сначала проверяет локальный кеш, затем Redis

        :param telegram_id: ID пользователя
        :return: Access токен или None
        """
        # Проверяем локальный кеш
        cache_key = f"access_token:{telegram_id}"

        if cache_key in self._local_cache:
            token, expires_at = self._local_cache[cache_key]
            if expires_at > datetime.now():
                return token
            else:
                # Удаляем истекший токен из локального кеша
                del self._local_cache[cache_key]

        # Проверяем Redis
        try:
            token = await self.redis_cache.get(cache_key)
            if token:
                # Сохраняем в локальный кеш
                self._local_cache[cache_key] = (
                    token,
                    datetime.now() + timedelta(seconds=self._cache_ttl),
                )
                return token
        except Exception as exc:
            logger.error(
                "Ошибка при получении токена из Redis",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )

        return None

    async def refresh_or_authenticate(
        self, telegram_id: int, device_fingerprint: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Попытка обновить токен или требование аутентификации

        :param telegram_id: ID пользователя
        :param device_fingerprint: Отпечаток устройства
        :return: Результат операции
        """
        try:
            # Запрашиваем у backend
            response = await http_client.post(
                "/auth/telegram/refresh-or-auth",
                json_data={
                    "telegram_id": telegram_id,
                    "device_fingerprint": device_fingerprint
                    or f"telegram_bot_{telegram_id}",
                },
            )

            if response and "access_token" in response:
                # Backend сам сохранит токены в Redis
                # Мы только кешируем локально для производительности
                cache_key = f"access_token:{telegram_id}"
                self._local_cache[cache_key] = (
                    response["access_token"],
                    datetime.now() + timedelta(seconds=300),
                )

                return {
                    "success": True,
                    "access_token": response["access_token"],
                    "refresh_token": response.get("refresh_token"),
                }

            return {"success": False, "error": "Токен не получен"}

        except Exception as exc:
            # Проверяем если это 401 ошибка
            if hasattr(exc, "status_code") and exc.status_code == 401:
                return {
                    "success": False,
                    "auth_required": True,
                    "deep_link": (
                        exc.details.get("X-Deep-Link")
                        if hasattr(exc, "details")
                        else None
                    ),
                }

            logger.error(
                "Ошибка при обновлении токена",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            return {"success": False, "error": str(exc)}

    def clear_local_cache(self, telegram_id: Optional[int] = None):
        """
        Очистка локального кеша

        :param telegram_id: ID пользователя или None для очистки всего кеша
        """
        if telegram_id:
            cache_key = f"access_token:{telegram_id}"
            self._local_cache.pop(cache_key, None)
        else:
            self._local_cache.clear()

    async def process_auth_callback(
        self, init_data: str, telegram_id: int, device_fingerprint: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Обработка callback от Telegram Web App после аутентификации

        :param init_data: Данные от Telegram
        :param telegram_id: ID пользователя
        :param device_fingerprint: Отпечаток устройства
        :return: Результат аутентификации
        """
        try:
            # Отправляем на backend для проверки и получения токенов
            response = await http_client.post(
                "/auth/telegram/auth",
                json_data={
                    "init_data": init_data,
                    "device_fingerprint": device_fingerprint
                    or f"telegram_webapp_{telegram_id}",
                },
            )

            if response and "access_token" in response:
                # Кешируем локально
                cache_key = f"access_token:{telegram_id}"
                self._local_cache[cache_key] = (
                    response["access_token"],
                    datetime.now() + timedelta(seconds=300),
                )

                return {
                    "success": True,
                    "access_token": response["access_token"],
                    "refresh_token": response.get("refresh_token"),
                }

            return {"success": False, "error": "Authentication failed"}

        except Exception as exc:
            logger.error(
                "Ошибка при обработке auth callback",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            return {"success": False, "error": str(exc)}


# Глобальный экземпляр сервиса
token_service = TokenService()
