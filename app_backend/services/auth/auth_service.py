from typing import Optional

from core import db_helper
from core import log as logger
from core import settings
from fastapi import HTTPException, Request, status
from models.token.token_orm import RefreshTokenORM
from models.user.user_orm import UserORM
from schemas.token_schemas import RefreshTokenCreateSchema, TokenResponseSchema
from services.auth.jwt_service import jwt_service
from services.cache.redis_cache import redis_cache_manager
from sqlalchemy.ext.asyncio import AsyncSession


class AuthService:
    """
    Сервис аутентификации для работы с токенами
    """

    def __init__(self):
        self.jwt_service = jwt_service
        self.redis_cache = redis_cache_manager
        self.access_token_redis_ttl = settings.jwt.access_token_expire_minutes * 60

    async def authenticate_user(
        self,
        telegram_id: int,
        device_fingerprint: Optional[str] = None,
        request: Optional[Request] = None,
        db: AsyncSession = None,
    ) -> TokenResponseSchema:
        """
        Аутентификация пользователя и выдача токенов

        :param telegram_id: ID пользователя в Telegram
        :param device_fingerprint: Отпечаток устройства
        :param request: FastAPI Request объект
        :param db: Сессия БД
        :return: Токены
        """
        async with db or db_helper.session_getter() as session:
            try:
                # Проверяем существование пользователя
                user_orm = UserORM(session=session)
                user = await user_orm.get_by_telegram_id(telegram_id)

                if not user:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Пользователь не найден",
                    )

                # Создаем access токен
                access_token, expires_in = self.jwt_service.create_access_token(
                    telegram_id=telegram_id
                )

                # Создаем refresh токен
                refresh_token, expires_at = self.jwt_service.create_refresh_token(
                    telegram_id=telegram_id, device_fingerprint=device_fingerprint
                )

                # Сохраняем refresh токен в БД
                token_orm = RefreshTokenORM(session=session)
                await token_orm.create_token(
                    RefreshTokenCreateSchema(
                        telegram_id=telegram_id,
                        token=refresh_token,
                        device_fingerprint=device_fingerprint,
                        ip_address=request.client.host if request else None,
                        user_agent=(
                            request.headers.get("user-agent") if request else None
                        ),
                        expires_at=expires_at,
                    )
                )

                # Сохраняем access токен в Redis
                await self._save_access_token_to_redis(
                    telegram_id=telegram_id,
                    access_token=access_token,
                    expires_in=expires_in,
                )

                return TokenResponseSchema(
                    access_token=access_token,
                    refresh_token=refresh_token,
                    expires_in=expires_in,
                )

            except HTTPException:
                await session.rollback()
                raise
            except Exception as exc:
                await session.rollback()
                logger.error(
                    "Ошибка при аутентификации пользователя",
                    exc_info=exc,
                    extra={"telegram_id": telegram_id},
                )
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Ошибка аутентификации",
                )

    async def refresh_access_token(
        self,
        refresh_token: str,
        device_fingerprint: Optional[str] = None,
        request: Optional[Request] = None,
        db: AsyncSession = None,
    ) -> TokenResponseSchema:
        """
        Обновление access токена по refresh токену

        :param refresh_token: Refresh токен
        :param device_fingerprint: Отпечаток устройства
        :param request: FastAPI Request объект
        :param db: Сессия БД
        :return: Новые токены
        """
        async with db or db_helper.session_getter() as session:
            try:
                # Проверяем refresh токен
                payload = self.jwt_service.verify_refresh_token(refresh_token)
                telegram_id = int(payload.sub)

                # Проверяем токен в БД
                token_orm = RefreshTokenORM(session=session)
                db_token = await token_orm.get_by_token(refresh_token)

                if not db_token:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Refresh токен не найден",
                    )

                # Проверяем fingerprint если указан
                if (
                    device_fingerprint
                    and db_token.device_fingerprint != device_fingerprint
                ):
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Неверный отпечаток устройства",
                    )

                # Проверяем пользователя
                user_orm = UserORM(session=session)
                user = await user_orm.get_by_telegram_id(telegram_id)

                if not user:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Пользователь не найден",
                    )

                # Создаем новый access токен
                access_token, expires_in = self.jwt_service.create_access_token(
                    telegram_id=telegram_id
                )

                # Обновляем время последнего использования refresh токена
                await token_orm.update_last_used(db_token.id)

                # Сохраняем access токен в Redis
                await self._save_access_token_to_redis(
                    telegram_id=telegram_id,
                    access_token=access_token,
                    expires_in=expires_in,
                )

                # Возвращаем тот же refresh токен и новый access
                return TokenResponseSchema(
                    access_token=access_token,
                    refresh_token=refresh_token,
                    expires_in=expires_in,
                )

            except HTTPException:
                await session.rollback()
                raise
            except Exception as exc:
                await session.rollback()
                logger.error("Ошибка при обновлении токена", exc_info=exc)
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Ошибка обновления токена",
                )

    async def revoke_token(self, refresh_token: str, db: AsyncSession = None) -> bool:
        """
        Отзыв refresh токена

        :param refresh_token: Refresh токен
        :param db: Сессия БД
        :return: True если успешно
        """
        async with db or db_helper.session_getter() as session:
            try:
                # Проверяем токен
                payload = self.jwt_service.verify_refresh_token(refresh_token)
                telegram_id = int(payload.sub)

                # Удаляем токен из БД
                token_orm = RefreshTokenORM(session=session)
                success = await token_orm.revoke_token(refresh_token)

                if success:
                    # Удаляем access токен из Redis
                    await self._remove_access_token_from_redis(telegram_id)

                return success

            except Exception as exc:
                await session.rollback()
                logger.error("Ошибка при отзыве токена", exc_info=exc)
                raise

    async def get_access_token_from_redis(self, telegram_id: int) -> Optional[str]:
        """
        Получение access токена из Redis

        :param telegram_id: ID пользователя
        :return: Access токен или None
        """
        try:
            key = f"access_token:{telegram_id}"
            return await self.redis_cache.get(key)
        except Exception as exc:
            logger.error(
                "Ошибка при получении токена из Redis",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            return None

    async def _save_access_token_to_redis(
        self, telegram_id: int, access_token: str, expires_in: int
    ) -> None:
        """
        Сохранение access токена в Redis

        :param telegram_id: ID пользователя
        :param access_token: Access токен
        :param expires_in: Время жизни в секундах
        """
        try:
            key = f"access_token:{telegram_id}"
            # Сохраняем с небольшим запасом времени
            ttl = min(expires_in, self.access_token_redis_ttl)
            await self.redis_cache.set(key, access_token, ttl=ttl)

            logger.info(
                "Access токен сохранен в Redis",
                extra={"telegram_id": telegram_id, "ttl": ttl},
            )
        except Exception as exc:
            logger.error(
                "Ошибка при сохранении токена в Redis",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )

    async def _remove_access_token_from_redis(self, telegram_id: int) -> None:
        """
        Удаление access токена из Redis

        :param telegram_id: ID пользователя
        """
        try:
            key = f"access_token:{telegram_id}"
            await self.redis_cache.delete(key)

            logger.info(
                "Access токен удален из Redis", extra={"telegram_id": telegram_id}
            )
        except Exception as exc:
            logger.error(
                "Ошибка при удалении токена из Redis",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )


# Глобальный экземпляр сервиса
auth_service = AuthService()
