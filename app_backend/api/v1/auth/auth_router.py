from typing import Optional

from app_backend.services.auth import telegram_auth_service
from core import db_helper
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from models.token.token_orm import RefreshTokenORM
from models.user import UserORM
from schemas import UserCreateSchema
from schemas.base_schemas import SuccessSchema
from schemas.token_schemas import (
    RefreshTokenRequestSchema,
    TokenRequestSchema,
    TokenResponseSchema,
    TelegramAuthSchema,
)
from services.auth.auth_service import auth_service
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/auth", tags=["Аутентификация"])
security = HTTPBearer()


@router.post(
    "/token",
    summary="🔐 Получить токены",
    response_model=TokenResponseSchema,
    status_code=status.HTTP_200_OK,
    responses={
        200: {"description": "Токены успешно выданы"},
        404: {"description": "Пользователь не найден"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def get_tokens(
    data: TokenRequestSchema,
    request: Request,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение access и refresh токенов для пользователя.

    Этот эндпоинт используется при первичной аутентификации
    после проверки HMAC подписи Telegram.
    """
    return await auth_service.authenticate_user(
        telegram_id=data.telegram_id,
        device_fingerprint=data.device_fingerprint,
        request=request,
        db=db,
    )


@router.post(
    "/refresh",
    summary="🔄 Обновить access токен",
    response_model=TokenResponseSchema,
    status_code=status.HTTP_200_OK,
    responses={
        200: {"description": "Токен успешно обновлен"},
        401: {"description": "Невалидный refresh токен"},
        404: {"description": "Пользователь не найден"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def refresh_token(
    data: RefreshTokenRequestSchema,
    request: Request,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление access токена с помощью refresh токена.

    Возвращает новый access токен и тот же refresh токен.
    """
    return await auth_service.refresh_access_token(
        refresh_token=data.refresh_token,
        device_fingerprint=data.device_fingerprint,
        request=request,
        db=db,
    )


@router.post(
    "/revoke",
    summary="🚫 Отозвать токен",
    response_model=SuccessSchema,
    status_code=status.HTTP_200_OK,
    responses={
        200: {"description": "Токен успешно отозван"},
        401: {"description": "Невалидный токен"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def revoke_token(
    data: RefreshTokenRequestSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Отзыв refresh токена.

    После отзыва токен больше не может быть использован
    для получения новых access токенов.
    """
    success = await auth_service.revoke_token(refresh_token=data.refresh_token, db=db)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Токен не найден"
        )

    return SuccessSchema(message="Токен успешно отозван")


@router.get(
    "/check-redis-token/{telegram_id}",
    summary="🔍 Проверить токен в Redis",
    response_model=dict,
    status_code=status.HTTP_200_OK,
    responses={
        200: {"description": "Статус токена"},
        401: {"description": "Требуется аутентификация"},
    },
)
async def check_redis_token(
    telegram_id: int, credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Проверка наличия access токена в Redis.

    Этот эндпоинт используется frontend сервисом для проверки
    наличия валидного токена перед запросами к API.
    """
    # Проверяем токен администратора
    # В production здесь должна быть проверка специального сервисного токена
    token = await auth_service.get_access_token_from_redis(telegram_id)

    return {"has_token": token is not None, "telegram_id": telegram_id}


@router.post(
    "/verify",
    summary="✅ Проверить access токен",
    response_model=dict,
    status_code=status.HTTP_200_OK,
    responses={
        200: {"description": "Токен валидный"},
        401: {"description": "Невалидный токен"},
    },
)
async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """
    Проверка валидности access токена.

    Возвращает информацию из payload токена.
    """
    try:
        payload = auth_service.jwt_service.verify_access_token(credentials.credentials)

        return {
            "valid": True,
            "telegram_id": int(payload.sub),
            "type": payload.type,
            "exp": payload.exp,
            "jti": payload.jti,
        }
    except HTTPException as exc:
        raise exc
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Невалидный токен"
        )


@router.post(
    "/telegram/auth",
    summary="🔐 Telegram аутентификация",
    response_model=TokenResponseSchema,
    status_code=status.HTTP_200_OK,
    responses={
        200: {"description": "Успешная аутентификация"},
        401: {"description": "Невалидная подпись"},
        404: {"description": "Пользователь не найден"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def telegram_auth(
    data: TelegramAuthSchema,
    request: Request,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Аутентификация через Telegram Web App или Login Widget
    с проверкой HMAC подписи
    """
    # Проверяем HMAC подпись
    verified_data = telegram_auth_service.verify_telegram_webapp_data(data.init_data)

    # Извлекаем данные пользователя
    user_data = verified_data.get("user", {})
    telegram_id = user_data.get("id")

    if not telegram_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Отсутствует ID пользователя",
        )

    # Проверяем/создаем пользователя
    user_orm = UserORM(session=db)
    user = await user_orm.get_by_telegram_id(telegram_id)

    if not user:
        # Создаем нового пользователя
        user_create = UserCreateSchema.model_validate(
            {
                "telegram_id": telegram_id,
                "username": user_data.get("username"),
                "first_name": user_data.get("first_name"),
                "last_name": user_data.get("last_name"),
                "language_code": user_data.get("language_code"),
                "is_bot": False,
                "source_code": verified_data.get("start_param"),
            }
        )
        user = await user_orm.create_object(user_create)
    # Выдаем токены
    return await auth_service.authenticate_user(
        telegram_id=telegram_id,
        device_fingerprint=data.device_fingerprint,
        request=request,
        db=db,
    )


@router.post(
    "/telegram/refresh-or-auth",
    summary="🔄 Обновить токен или аутентифицировать",
    response_model=TokenResponseSchema,
    status_code=status.HTTP_200_OK,
    responses={
        200: {"description": "Токены получены"},
        401: {"description": "Требуется повторная аутентификация"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def refresh_or_authenticate(
    telegram_id: int,
    device_fingerprint: Optional[str] = None,
    request: Request = None,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Проверяет наличие активного refresh токена.
    Если есть - выдает новый access токен.
    Если нет - возвращает 401 для deep link аутентификации.

    Используется frontend сервисом для автоматического получения токенов.
    """
    try:
        # Проверяем существование пользователя
        user_orm = UserORM(session=db)
        user = await user_orm.get_by_telegram_id(telegram_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден"
            )

        # Проверяем наличие активного refresh токена
        token_orm = RefreshTokenORM(session=db)
        active_token = await token_orm.get_active_token(
            telegram_id=telegram_id, device_fingerprint=device_fingerprint
        )

        if not active_token:
            # Нет активного токена - требуется аутентификация
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Требуется аутентификация через Telegram",
                headers={
                    "X-Auth-Required": "telegram",
                    "X-Deep-Link": telegram_auth_service.generate_deep_link(
                        start_param=f"auth_{telegram_id}"
                    ),
                },
            )

        # Обновляем токены
        return await auth_service.refresh_access_token(
            refresh_token=active_token.token,
            device_fingerprint=device_fingerprint,
            request=request,
            db=db,
        )

    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "Ошибка при проверке/обновлении токена",
            exc_info=exc,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутренняя ошибка сервера",
        )
