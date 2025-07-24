import hashlib
import hmac
from typing import Any, Awaitable, Callable, Dict, Optional
from urllib.parse import parse_qs, unquote

import aiohttp
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User
from core import log as logger
from services.cache.redis_cache import redis_cache_manager


class AuthMiddleware(BaseMiddleware):
    """
    Middleware для аутентификации в Aiogram

    Проверяет наличие access токена в Redis и обновляет его
    при необходимости через refresh токен
    """

    def __init__(self, backend_url: str, bot_token: str, redis_cache=None):
        """
        Инициализация middleware

        :param backend_url: URL backend API
        :param bot_token: Токен бота для проверки HMAC
        :param redis_cache: Менеджер Redis кеша
        """
        self.backend_url = backend_url.rstrip("/")
        self.bot_token = bot_token
        self.redis_cache = redis_cache or redis_cache_manager
        self.session: Optional[aiohttp.ClientSession] = None

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        """
        Обработка события с проверкой аутентификации
        """
        # Получаем пользователя из события
        user: Optional[User] = data.get("event_from_user")

        if not user:
            # Если нет пользователя, пропускаем
            return await handler(event, data)

        # Инициализируем сессию если нужно
        if not self.session:
            self.session = aiohttp.ClientSession()

        try:
            # Получаем или обновляем токен
            access_token = await self._get_or_refresh_token(user.id)

            # Добавляем токен в контекст
            data["access_token"] = access_token
            data["auth_headers"] = (
                {"Authorization": f"Bearer {access_token}"} if access_token else {}
            )

            # Вызываем обработчик
            return await handler(event, data)

        except Exception as exc:
            logger.error(
                "Ошибка в AuthMiddleware", exc_info=exc, extra={"user_id": user.id}
            )
            # Все равно вызываем обработчик, но без токена
            data["access_token"] = None
            data["auth_headers"] = {}
            return await handler(event, data)

    async def _get_or_refresh_token(self, telegram_id: int) -> Optional[str]:
        """
        Получение access токена из Redis или обновление через refresh

        :param telegram_id: ID пользователя в Telegram
        :return: Access токен или None
        """
        # Проверяем токен в Redis
        redis_key = f"access_token:{telegram_id}"
        access_token = await self.redis_cache.get(redis_key)

        if access_token:
            logger.debug(
                "Access токен найден в Redis", extra={"telegram_id": telegram_id}
            )
            return access_token

        # Пытаемся получить refresh токен
        refresh_key = f"refresh_token:{telegram_id}"
        refresh_token = await self.redis_cache.get(refresh_key)

        if not refresh_token:
            logger.debug("Refresh токен не найден", extra={"telegram_id": telegram_id})
            return None

        # Обновляем токены через backend
        try:
            new_tokens = await self._refresh_tokens(refresh_token)

            if new_tokens:
                # Сохраняем новый access токен в Redis
                await self.redis_cache.set(
                    redis_key,
                    new_tokens["access_token"],
                    ttl=new_tokens.get("expires_in", 900),
                )

                logger.info(
                    "Токены успешно обновлены", extra={"telegram_id": telegram_id}
                )

                return new_tokens["access_token"]

        except Exception as exc:
            logger.error(
                "Ошибка при обновлении токенов",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )

        return None

    async def _refresh_tokens(self, refresh_token: str) -> Optional[Dict[str, Any]]:
        """
        Обновление токенов через backend API

        :param refresh_token: Refresh токен
        :return: Словарь с новыми токенами или None
        """
        url = f"{self.backend_url}/auth/refresh"

        try:
            async with self.session.post(
                url,
                json={"refresh_token": refresh_token},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error_text = await response.text()
                    logger.error(
                        f"Ошибка обновления токенов: {response.status}",
                        extra={"error": error_text},
                    )
                    return None

        except aiohttp.ClientError as exc:
            logger.error("Сетевая ошибка при обновлении токенов", exc_info=exc)
            return None

    async def authenticate_telegram_user(
        self, init_data: str, telegram_id: int
    ) -> Optional[Dict[str, Any]]:
        """
        Аутентификация пользователя Telegram через проверку HMAC
        и получение токенов от backend

        :param init_data: Данные инициализации от Telegram Web App
        :param telegram_id: ID пользователя в Telegram
        :return: Токены или None
        """
        # Проверяем HMAC подпись
        if not self._verify_telegram_webapp_data(init_data):
            logger.warning(
                "Невалидная HMAC подпись", extra={"telegram_id": telegram_id}
            )
            return None

        # Запрашиваем токены у backend
        url = f"{self.backend_url}/auth/token"

        try:
            async with self.session.post(
                url,
                json={"telegram_id": telegram_id},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status == 200:
                    tokens = await response.json()

                    # Сохраняем токены в Redis
                    await self._save_tokens_to_redis(telegram_id, tokens)

                    return tokens
                else:
                    error_text = await response.text()
                    logger.error(
                        f"Ошибка получения токенов: {response.status}",
                        extra={"error": error_text, "telegram_id": telegram_id},
                    )
                    return None

        except aiohttp.ClientError as exc:
            logger.error(
                "Сетевая ошибка при получении токенов",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            return None

    async def _save_tokens_to_redis(
        self, telegram_id: int, tokens: Dict[str, Any]
    ) -> None:
        """
        Сохранение токенов в Redis

        :param telegram_id: ID пользователя
        :param tokens: Словарь с токенами
        """
        try:
            # Сохраняем access токен
            if "access_token" in tokens:
                await self.redis_cache.set(
                    f"access_token:{telegram_id}",
                    tokens["access_token"],
                    ttl=tokens.get("expires_in", 900),
                )

            # Сохраняем refresh токен
            if "refresh_token" in tokens:
                await self.redis_cache.set(
                    f"refresh_token:{telegram_id}",
                    tokens["refresh_token"],
                    ttl=30 * 24 * 3600,  # 30 дней
                )

            logger.info("Токены сохранены в Redis", extra={"telegram_id": telegram_id})

        except Exception as exc:
            logger.error(
                "Ошибка при сохранении токенов в Redis",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )

    def _verify_telegram_webapp_data(self, init_data: str) -> bool:
        """
        Проверка HMAC подписи данных от Telegram Web App

        :param init_data: Строка с данными инициализации
        :return: True если подпись валидна
        """
        try:
            # Парсим данные
            parsed_data = parse_qs(init_data)

            # Извлекаем hash
            received_hash = parsed_data.get("hash", [""])[0]
            if not received_hash:
                return False

            # Создаем data-check-string
            data_check_string = "\n".join(
                f"{k}={unquote(v[0])}"
                for k, v in sorted(parsed_data.items())
                if k != "hash"
            )

            # Создаем secret key
            secret_key = hmac.new(
                b"WebAppData", self.bot_token.encode(), hashlib.sha256
            ).digest()

            # Вычисляем hash
            calculated_hash = hmac.new(
                secret_key, data_check_string.encode(), hashlib.sha256
            ).hexdigest()

            # Сравниваем
            return hmac.compare_digest(calculated_hash, received_hash)

        except Exception as exc:
            logger.error("Ошибка при проверке HMAC", exc_info=exc)
            return False

    async def close(self):
        """Закрытие aiohttp сессии"""
        if self.session:
            await self.session.close()
