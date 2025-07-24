from typing import Optional

from core import db_helper
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from models.user import UserORM
from schemas.token_schemas import AccessTokenPayload
from schemas.user_schemas import UserResponseSchema
from services.auth.jwt_service import jwt_service
from sqlalchemy.ext.asyncio import AsyncSession

# Схема безопасности для Bearer токенов
security = HTTPBearer(auto_error=False)


async def get_current_token_payload(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> AccessTokenPayload:
    """
    Получение и проверка payload из access токена

    :param credentials: Bearer токен из заголовка Authorization
    :return: Payload токена
    :raises: HTTPException 401 если токен отсутствует или невалидный
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется аутентификация",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        # Проверяем и декодируем токен
        payload = jwt_service.verify_access_token(credentials.credentials)
        return payload
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невалидный токен",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(
    payload: AccessTokenPayload = Depends(get_current_token_payload),
    db: AsyncSession = Depends(db_helper.session_getter),
) -> UserResponseSchema:
    """
    Получение текущего пользователя по токену

    :param payload: Payload из access токена
    :param db: Сессия БД
    :return: Пользователь
    :raises: HTTPException 404 если пользователь не найден
    """
    try:
        telegram_id = int(payload.sub)

        user_orm = UserORM(session=db)
        user = await user_orm.get_by_telegram_id(telegram_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден"
            )

        return UserResponseSchema.model_validate(user)

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка при получении пользователя",
        )


async def get_current_active_user(
    current_user: UserResponseSchema = Depends(get_current_user),
) -> UserResponseSchema:
    """
    Получение текущего активного пользователя

    :param current_user: Текущий пользователь
    :return: Активный пользователь
    :raises: HTTPException 403 если пользователь заблокирован
    """
    if current_user.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Пользователь заблокирован"
        )

    return current_user


async def get_current_admin_user(
    current_user: UserResponseSchema = Depends(get_current_active_user),
) -> UserResponseSchema:
    """
    Получение текущего пользователя-администратора

    :param current_user: Текущий активный пользователь
    :return: Пользователь-администратор
    :raises: HTTPException 403 если пользователь не администратор
    """
    if not (current_user.is_superuser or current_user.is_moderator):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Недостаточно прав"
        )

    return current_user


async def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: AsyncSession = Depends(db_helper.session_getter),
) -> Optional[UserResponseSchema]:
    """
    Получение текущего пользователя если токен предоставлен

    Не выбрасывает исключение если токен отсутствует,
    просто возвращает None

    :param credentials: Bearer токен из заголовка Authorization
    :param db: Сессия БД
    :return: Пользователь или None
    """
    if not credentials:
        return None

    try:
        payload = jwt_service.verify_access_token(credentials.credentials)
        telegram_id = int(payload.sub)

        user_orm = UserORM(session=db)
        user = await user_orm.get_by_telegram_id(telegram_id)

        if user and not user.is_deleted:
            return UserResponseSchema.model_validate(user)

    except Exception:
        # Игнорируем ошибки, просто возвращаем None
        pass

    return None
