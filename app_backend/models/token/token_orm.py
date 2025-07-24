from datetime import datetime
from typing import Optional

from models import RefreshToken
from models.base_abc import BaseORM
from schemas.token_schemas import RefreshTokenCreateSchema
from sqlalchemy import delete, select


class RefreshTokenORM(BaseORM[RefreshToken]):
    """ORM для работы с refresh токенами"""

    model = RefreshToken

    async def get_active_token(
        self, telegram_id: int, device_fingerprint: Optional[str] = None
    ) -> RefreshToken | None:
        """
        Получение активного refresh токена пользователя

        :param telegram_id: ID пользователя в Telegram
        :param device_fingerprint: Отпечаток устройства
        :return: Активный refresh токен или None
        """
        try:
            query = select(self.model).where(
                self.model.telegram_id == telegram_id,
                self.model.expires_at > datetime.now(),
            )

            if device_fingerprint:
                query = query.where(self.model.device_fingerprint == device_fingerprint)

            query = query.order_by(self.model.created_at.desc())

            result = await self.session.execute(query)
            return result.scalars().first()

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении активного токена",
                exc_info=exc,
                extra={
                    "telegram_id": telegram_id,
                    "device_fingerprint": device_fingerprint,
                },
            )
            raise

    async def get_by_token(self, token: str) -> RefreshToken | None:
        """
        Получение refresh токена по значению

        :param token: Значение refresh токена
        :return: RefreshToken или None
        """
        try:
            query = select(self.model).where(
                self.model.token == token, self.model.expires_at > datetime.now()
            )

            result = await self.session.execute(query)
            return result.scalars().one_or_none()

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении токена",
                exc_info=exc,
                extra={"token": token[:10] + "..."},  # Логируем только начало токена
            )
            raise

    async def create_token(self, schema: RefreshTokenCreateSchema) -> RefreshToken:
        """
        Создание нового refresh токена

        :param schema: Схема для создания токена
        :return: Созданный refresh токен
        """
        try:
            # Удаляем старые токены для этого устройства
            if schema.device_fingerprint:
                await self.revoke_device_tokens(
                    schema.telegram_id, schema.device_fingerprint
                )

            # Создаем новый токен
            token = await self.create_object(schema)
            return token

        except Exception as exc:
            self.logger.error(
                "Ошибка при создании refresh токена",
                exc_info=exc,
                extra={"telegram_id": schema.telegram_id},
            )
            raise

    async def update_last_used(self, token_id: int) -> None:
        """
        Обновление времени последнего использования токена

        :param token_id: ID токена
        """
        try:
            token = await self.get_by_id(token_id)
            if token:
                token.update_last_used()
                await self.session.flush()

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении last_used_at",
                exc_info=exc,
                extra={"token_id": token_id},
            )
            raise

    async def revoke_token(self, token: str) -> bool:
        """
        Отзыв (удаление) refresh токена

        :param token: Значение токена
        :return: True если токен был удален
        """
        try:
            stmt = delete(self.model).where(self.model.token == token)
            result = await self.session.execute(stmt)
            await self.session.flush()

            return result.rowcount > 0

        except Exception as exc:
            self.logger.error(
                "Ошибка при отзыве токена",
                exc_info=exc,
                extra={"token": token[:10] + "..."},
            )
            raise

    async def revoke_all_user_tokens(self, telegram_id: int) -> int:
        """
        Отзыв всех токенов пользователя

        :param telegram_id: ID пользователя
        :return: Количество удаленных токенов
        """
        try:
            stmt = delete(self.model).where(self.model.telegram_id == telegram_id)
            result = await self.session.execute(stmt)
            await self.session.flush()

            return result.rowcount

        except Exception as exc:
            self.logger.error(
                "Ошибка при отзыве всех токенов пользователя",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            raise

    async def revoke_device_tokens(
        self, telegram_id: int, device_fingerprint: str
    ) -> int:
        """
        Отзыв токенов для конкретного устройства

        :param telegram_id: ID пользователя
        :param device_fingerprint: Отпечаток устройства
        :return: Количество удаленных токенов
        """
        try:
            stmt = delete(self.model).where(
                self.model.telegram_id == telegram_id,
                self.model.device_fingerprint == device_fingerprint,
            )
            result = await self.session.execute(stmt)
            await self.session.flush()

            return result.rowcount

        except Exception as exc:
            self.logger.error(
                "Ошибка при отзыве токенов устройства",
                exc_info=exc,
                extra={
                    "telegram_id": telegram_id,
                    "device_fingerprint": device_fingerprint,
                },
            )
            raise

    async def cleanup_expired_tokens(self) -> int:
        """
        Очистка истекших токенов

        :return: Количество удаленных токенов
        """
        try:
            stmt = delete(self.model).where(self.model.expires_at <= datetime.now())
            result = await self.session.execute(stmt)
            await self.session.flush()

            self.logger.info(f"Удалено {result.rowcount} истекших токенов")

            return result.rowcount

        except Exception as exc:
            self.logger.error("Ошибка при очистке истекших токенов", exc_info=exc)
            raise
