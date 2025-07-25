import time
from typing import Any, Awaitable, Callable, Dict, Optional

from aiogram import BaseMiddleware
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    TelegramObject,
    User,
)

from core import log as logger
from core import settings
from services.auth import token_service


class AuthMiddleware(BaseMiddleware):
    """
    Middleware для аутентификации в Aiogram

    Проверяет наличие access токена через token_service
    и управляет показом кнопки авторизации
    """

    def __init__(self):
        """Инициализация middleware"""
        self.token_service = token_service
        self.bot_username = settings.telegram.bot_username
        self.webapp_url = settings.telegram.webapp_url

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        """Обработка события с проверкой аутентификации"""
        # Получаем пользователя из события
        user: Optional[User] = data.get("event_from_user")

        if not user:
            # Если нет пользователя, пропускаем
            return await handler(event, data)

        try:
            # Получаем токен через token_service
            access_token = await self.token_service.get_valid_access_token(user.id)

            if access_token:
                # Токен найден
                data["access_token"] = access_token
                data["auth_headers"] = {"Authorization": f"Bearer {access_token}"}
                data["auth_required"] = False
                data["auth_button"] = None
            else:
                # Пытаемся обновить токен
                auth_result = await self.token_service.refresh_or_authenticate(user.id)

                if auth_result.get("success"):
                    # Успешно обновили
                    data["access_token"] = auth_result["access_token"]
                    data["auth_headers"] = {
                        "Authorization": f"Bearer {auth_result['access_token']}"
                    }
                    data["auth_required"] = False
                    data["auth_button"] = None
                else:
                    # Требуется аутентификация
                    data["access_token"] = None
                    data["auth_headers"] = {}
                    data["auth_required"] = True
                    data["auth_button"] = self._create_auth_button(
                        user.id, auth_result.get("deep_link")
                    )

            # Вызываем обработчик
            return await handler(event, data)

        except Exception as exc:
            logger.error(
                "Ошибка в AuthMiddleware", exc_info=exc, extra={"user_id": user.id}
            )
            # В случае ошибки требуем аутентификацию
            data["access_token"] = None
            data["auth_headers"] = {}
            data["auth_required"] = True
            data["auth_button"] = self._create_auth_button(user.id)
            return await handler(event, data)

    def _create_auth_button(
        self, telegram_id: int, deep_link: Optional[str] = None
    ) -> InlineKeyboardMarkup:
        """
        Создание кнопки для авторизации

        :param telegram_id: ID пользователя
        :param deep_link: Готовый deep link от backend
        :return: Клавиатура с кнопкой авторизации
        """
        if deep_link:
            # Используем deep link от backend
            url = deep_link
        else:
            # Генерируем сами (fallback)
            auth_param = f"auth_{telegram_id}_{int(time.time())}"
            url = f"{self.webapp_url}?startapp={auth_param}"

        # Создаем кнопку
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🔐 Авторизоваться", url=url)]]
        )

        return keyboard
