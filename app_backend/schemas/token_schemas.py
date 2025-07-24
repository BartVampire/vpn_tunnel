from datetime import datetime
from typing import Optional

from pydantic import Field, field_validator
from schemas import BaseModelSchema


class TokenRequestSchema(BaseModelSchema):
    """Схема запроса токена"""

    telegram_id: int = Field(..., description="Telegram ID пользователя")
    device_fingerprint: Optional[str] = Field(
        None, max_length=255, description="Отпечаток устройства"
    )

    @field_validator("telegram_id")
    @classmethod
    def validate_telegram_id(cls, v):
        if v <= 0:
            raise ValueError("Telegram ID должен быть положительным числом")
        return v


class RefreshTokenRequestSchema(BaseModelSchema):
    """Схема запроса обновления токена"""

    refresh_token: str = Field(..., description="Refresh токен")
    device_fingerprint: Optional[str] = Field(
        None, max_length=255, description="Отпечаток устройства"
    )


class TokenResponseSchema(BaseModelSchema):
    """Схема ответа с токенами"""

    access_token: str = Field(..., description="Access токен")
    refresh_token: str = Field(..., description="Refresh токен")
    token_type: str = Field(default="Bearer", description="Тип токена")
    expires_in: int = Field(..., description="Время жизни access токена в секундах")


class RefreshTokenCreateSchema(BaseModelSchema):
    """Схема создания refresh токена в БД"""

    telegram_id: int
    token: str
    device_fingerprint: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    expires_at: datetime


class RefreshTokenResponseSchema(BaseModelSchema):
    """Схема ответа refresh токена"""

    id: int
    telegram_id: int
    device_fingerprint: Optional[str]
    expires_at: datetime
    created_at: datetime
    last_used_at: Optional[datetime]


class AccessTokenPayload(BaseModelSchema):
    """Payload для access токена"""

    sub: str  # telegram_id as string
    exp: int  # expiration timestamp
    iat: int  # issued at timestamp
    jti: str  # JWT ID
    type: str = "access"


class RefreshTokenPayload(BaseModelSchema):
    """Payload для refresh токена"""

    sub: str  # telegram_id as string
    exp: int  # expiration timestamp
    iat: int  # issued at timestamp
    jti: str  # JWT ID
    type: str = "refresh"
    device_fingerprint: Optional[str] = None


class TelegramAuthSchema(BaseModelSchema):
    """Схема для Telegram аутентификации"""

    init_data: str = Field(..., description="Строка с данными от Telegram Web App")
    device_fingerprint: Optional[str] = Field(
        None, max_length=255, description="Отпечаток устройства"
    )


class TelegramWebAppUser(BaseModelSchema):
    """Данные пользователя из Telegram Web App"""

    id: int
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    username: Optional[str] = None
    language_code: Optional[str] = None
    is_bot: bool = False
    is_premium: Optional[bool] = None
    photo_url: Optional[str] = None


class TelegramAuthData(BaseModelSchema):
    """Проверенные данные от Telegram"""

    auth_date: int
    user: Optional[TelegramWebAppUser] = None
    query_id: Optional[str] = None
    start_param: Optional[str] = None
    raw_data: dict = Field(default_factory=dict)
