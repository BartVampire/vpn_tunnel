import asyncio
from typing import Any, Awaitable, Callable, Dict, Set

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from core import log as logger


class AuthRequiredMiddleware(BaseMiddleware):
    """
    Middleware для обязательной проверки аутентификации
    """

    # Кеш обработанных сообщений чтобы не спамить пользователю
    _shown_auth_messages: Set[int] = set()
    _cache_size_limit = 1000  # Ограничение размера кеша

    def __init__(self, auth_message: str = None):
        """
        Инициализация middleware

        :param auth_message: Кастомное сообщение об аутентификации
        """
        self.auth_message = auth_message or (
            "🔒 Для использования этой функции необходима авторизация.\n\n"
            "Мы заботимся о безопасности ваших данных, поэтому "
            "просим пройти быструю авторизацию через Telegram.\n\n"
            "Нажмите кнопку ниже для продолжения:"
        )

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        """Проверка обязательной аутентификации"""
        # Быстрая проверка наличия токена
        if data.get("access_token"):
            # Токен есть, пропускаем дальше
            return await handler(event, data)

        # Токена нет - обрабатываем в зависимости от типа события
        user = data.get("event_from_user")
        if not user:
            return  # Не можем определить пользователя

        # Обработка сообщений
        if isinstance(event, Message):
            await self._handle_unauthorized_message(event, data, user.id)
            return

        # Обработка callback запросов
        if isinstance(event, CallbackQuery):
            await self._handle_unauthorized_callback(event, data, user.id)
            return

        # Для других типов событий просто логируем
        logger.debug(
            f"Неавторизованный доступ к {type(event).__name__}",
            extra={"user_id": user.id},
        )
        return

    async def _handle_unauthorized_message(
        self, message: Message, data: Dict[str, Any], user_id: int
    ) -> None:
        """Обработка неавторизованного сообщения"""
        # Проверяем, показывали ли уже сообщение этому пользователю недавно
        if user_id in self._shown_auth_messages:
            # Просто игнорируем, чтобы не спамить
            return

        # Добавляем в кеш
        self._shown_auth_messages.add(user_id)

        # Очищаем кеш если он слишком большой
        if len(self._shown_auth_messages) > self._cache_size_limit:
            self._shown_auth_messages.clear()

        # Отправляем сообщение с кнопкой
        auth_button = data.get("auth_button")
        if auth_button:
            await message.answer(
                self.auth_message,
                reply_markup=auth_button,
            )
        else:
            await message.answer(
                "❌ Ошибка аутентификации. Попробуйте позже или обратитесь в поддержку."
            )

        # Удаляем из кеша через 5 минут
        import asyncio

        asyncio.create_task(self._remove_from_cache_after(user_id, 300))

    async def _handle_unauthorized_callback(
        self, callback: CallbackQuery, data: Dict[str, Any], user_id: int
    ) -> None:
        """Обработка неавторизованного callback"""
        # Показываем alert
        await callback.answer(
            "🔒 Необходима авторизация для выполнения этого действия",
            show_alert=True,
            cache_time=60,  # Кешируем ответ на 60 секунд
        )

        # Если есть кнопка авторизации и пользователь не видел сообщение
        if user_id not in self._shown_auth_messages:
            auth_button = data.get("auth_button")
            if auth_button and callback.message:
                self._shown_auth_messages.add(user_id)

                await callback.message.answer(
                    self.auth_message,
                    reply_markup=auth_button,
                )

                # Удаляем из кеша через 5 минут
                import asyncio

                asyncio.create_task(self._remove_from_cache_after(user_id, 300))

    async def _remove_from_cache_after(self, user_id: int, delay: int):
        """Удаление пользователя из кеша после задержки"""
        await asyncio.sleep(delay)
        self._shown_auth_messages.discard(user_id)
