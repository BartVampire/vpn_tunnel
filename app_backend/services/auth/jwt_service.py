import secrets
import uuid
from datetime import datetime, timedelta
from typing import Optional, Tuple

import jwt
from core import log as logger
from core import settings
from fastapi import HTTPException, status
from schemas.token_schemas import AccessTokenPayload, RefreshTokenPayload


class JWTService:
    """
    Сервис для работы с JWT токенами используя RS256
    """

    def __init__(
        self,
        access_token_expire_minutes: int = settings.jwt.access_token_expire_minutes,
        refresh_token_expire_days: int = settings.jwt.refresh_token_expire_days,
        algorithm: str = settings.jwt.algorithm,
    ):
        """
        Инициализация JWT сервиса

        :param access_token_expire_minutes: Время жизни access токена в минутах
        :param refresh_token_expire_days: Время жизни refresh токена в днях
        :param algorithm: Алгоритм подписи (RS256)
        """
        self.algorithm = algorithm
        self.access_token_expire = timedelta(minutes=access_token_expire_minutes)
        self.refresh_token_expire = timedelta(days=refresh_token_expire_days)

        # Пути к ключам
        self.public_key_path = settings.jwt.public_key_path.read_text()
        self.private_key_path = settings.jwt.private_key_path.read_text()

    def create_access_token(
        self, telegram_id: int, expires_delta: Optional[timedelta] = None
    ) -> Tuple[str, int]:
        """
        Создание access токена

        :param telegram_id: ID пользователя в Telegram
        :param expires_delta: Время жизни токена
        :return: Кортеж (токен, время жизни в секундах)
        """
        try:
            expire = datetime.now() + (expires_delta or self.access_token_expire)

            payload = AccessTokenPayload(
                sub=str(telegram_id),
                exp=int(expire.timestamp()),
                iat=int(datetime.now().timestamp()),
                jti=str(uuid.uuid4()),
                type="access",
            )

            token = jwt.encode(
                payload.model_dump(), self.private_key_path, algorithm=self.algorithm
            )

            expires_in = int(
                (expires_delta or self.access_token_expire).total_seconds()
            )

            return token, expires_in

        except Exception as exc:
            logger.error(
                "Ошибка при создании access токена",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            raise

    def create_refresh_token(
        self,
        telegram_id: int,
        device_fingerprint: Optional[str] = None,
        expires_delta: Optional[timedelta] = None,
    ) -> Tuple[str, datetime]:
        """
        Создание refresh токена

        :param telegram_id: ID пользователя в Telegram
        :param device_fingerprint: Отпечаток устройства
        :param expires_delta: Время жизни токена
        :return: Кортеж (токен, время истечения)
        """
        try:
            expire = datetime.now() + (expires_delta or self.refresh_token_expire)

            payload = RefreshTokenPayload(
                sub=str(telegram_id),
                exp=int(expire.timestamp()),
                iat=int(datetime.now().timestamp()),
                jti=str(uuid.uuid4()),
                type="refresh",
                device_fingerprint=device_fingerprint,
            )

            # Добавляем случайную соль для уникальности
            token_data = payload.model_dump()
            token_data["salt"] = secrets.token_urlsafe(16)

            token = jwt.encode(
                token_data, self.private_key_path, algorithm=self.algorithm
            )

            return token, expire

        except Exception as exc:
            logger.error(
                "Ошибка при создании refresh токена",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            raise

    def verify_access_token(self, token: str) -> AccessTokenPayload:
        """
        Проверка и декодирование access токена

        :param token: Access токен
        :return: Payload токена
        :raises: HTTPException если токен невалидный
        """
        try:
            payload = jwt.decode(
                token, self.public_key_path, algorithms=[self.algorithm]
            )

            # Проверяем тип токена
            if payload.get("type") != "access":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Неверный тип токена",
                )

            return AccessTokenPayload(**payload)

        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Токен истек"
            )
        except jwt.InvalidTokenError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Невалидный токен"
            )
        except Exception as exc:
            logger.error("Ошибка при проверке access токена", exc_info=exc)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Ошибка проверки токена",
            )

    def verify_refresh_token(self, token: str) -> RefreshTokenPayload:
        """
        Проверка и декодирование refresh токена

        :param token: Refresh токен
        :return: Payload токена
        :raises: HTTPException если токен невалидный
        """
        try:
            payload = jwt.decode(
                token, self.public_key_path, algorithms=[self.algorithm]
            )

            # Проверяем тип токена
            if payload.get("type") != "refresh":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Неверный тип токена",
                )

            # Удаляем salt из payload
            payload.pop("salt", None)

            return RefreshTokenPayload(**payload)

        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh токен истек"
            )
        except jwt.InvalidTokenError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Невалидный refresh токен",
            )
        except Exception as exc:
            logger.error("Ошибка при проверке refresh токена", exc_info=exc)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Ошибка проверки токена",
            )

    def get_telegram_id_from_token(self, token: str) -> int:
        """
        Извлечение telegram_id из токена без полной валидации

        :param token: JWT токен
        :return: telegram_id
        """
        try:
            # Декодируем без проверки подписи для быстрого извлечения
            payload = jwt.decode(token, options={"verify_signature": False})
            return int(payload.get("sub", 0))
        except Exception:
            return 0


# Глобальный экземпляр сервиса
jwt_service = JWTService()
