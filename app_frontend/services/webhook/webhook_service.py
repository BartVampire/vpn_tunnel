from aiogram import Bot, Dispatcher

from core import settings
from core import log as logger


class WebhookService:
    """
    Сервис для обработки вебхуков Telegram
    """

    def __init__(self, bot: Bot, dp: Dispatcher):
        self.bot = bot
        self.dp = dp
        self.webhook_path = f"/telegram/webhook/{settings.telegram.webhook_secret}"
        self.webhook_url = f"{settings.telegram.webhook_base_url}{self.webhook_path}"

    async def setup_webhook(self) -> None:
        """Установка вебхука"""
        try:
            # Проверяем текущий вебхук
            webhook_info = await self.bot.get_webhook_info()

            if webhook_info.url != self.webhook_url:
                # Устанавливаем новый вебхук
                await self.bot.set_webhook(
                    url=self.webhook_url,
                    allowed_updates=["message", "callback_query", "inline_query"],
                    drop_pending_updates=True,
                    secret_token=settings.telegram.webhook_secret_token,
                )
                logger.info(f"✅ Вебхук установлен: {self.webhook_url}")
            else:
                logger.info("✅ Вебхук уже установлен")

        except Exception as exc:
            logger.error("Ошибка при установке вебхука", exc_info=exc)
            raise

    async def remove_webhook(self) -> None:
        """Удаление вебхука"""
        try:
            await self.bot.delete_webhook(drop_pending_updates=True)
            logger.info("✅ Вебхук удален")
        except Exception as exc:
            logger.error("Ошибка при удалении вебхука", exc_info=exc)
