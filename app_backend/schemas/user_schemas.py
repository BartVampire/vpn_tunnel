import uuid as uuid_pkg
from datetime import datetime
from typing import Optional

from pydantic import Field, field_validator

from schemas.base_schemas import BaseModelSchema


class UserBaseSchema(BaseModelSchema):
    """Базовая схема пользователя телеграм бота"""

    telegram_id: int = Field(..., description="ID пользователя в Telegram", gt=0)
    username: Optional[str] = Field(
        None,
        description="Имя пользователя (ник @username)",
    )
    first_name: Optional[str] = Field(None, description="Имя пользователя")
    last_name: Optional[str] = Field(None, description="Фамилия пользователя")
    language_code: Optional[str] = Field(None, description="Код языка пользователя")
    is_bot: bool = Field(False, description="Является ли пользователь ботом")
    source_code: Optional[str] = Field(None, description="Код источника")


class UserCreateSchema(UserBaseSchema):
    """Схема для создания пользователя"""

    balance: float = Field(
        0.0,
        description="Баланс пользователя",
        ge=0.0,
    )
    trial: int = Field(0, description="Использованные пробные дни")
    phone_number: Optional[str] = Field(
        None,
        description="Номер телефона пользователя",
        max_length=25,
    )


class UserUpdateSchema(BaseModelSchema):
    """Схема для обновления пользователя"""

    username: Optional[str] = Field(
        None, description="Имя пользователя (ник @username)"
    )
    first_name: Optional[str] = Field(None, description="Имя пользователя")
    last_name: Optional[str] = Field(None, description="Фамилия пользователя")
    language_code: Optional[str] = Field(None, description="Код языка пользователя")
    balance: Optional[float] = Field(None, description="Баланс пользователя")
    trial: Optional[int] = Field(None, description="Использованные пробные дни")
    phone_number: Optional[str] = Field(None, description="Номер телефона пользователя")
    source_code: Optional[str] = Field(None, description="Код источника")

    @field_validator("balance")
    @classmethod
    def validate_balance(cls, v):
        """Проверка баланса пользователя на отрицательность"""
        if v is not None and v < 0:
            raise ValueError("Баланс не может быть отрицательным")
        return v


class UserResponseSchema(UserBaseSchema):
    """Схема ответа с данными пользователя"""

    id: int = Field(..., description="ID пользователя в базе данных")
    uuid: uuid_pkg.UUID = Field(..., description="UUID пользователя")
    is_superuser: bool = Field(..., description="Является ли администратором")
    is_moderator: bool = Field(..., description="Является ли модератором")
    balance: float = Field(..., description="Баланс пользователя")
    trial: int = Field(..., description="Использованные пробные дни")
    phone_number: Optional[str] = Field(None, description="Номер телефона")
    created_at: datetime = Field(..., description="Дата создания")
    updated_at: datetime = Field(..., description="Дата последнего обновления")
    is_deleted: bool = Field(..., description="Удален ли пользователь")
    deleted_at: Optional[datetime] = Field(None, description="Дата удаления")

    last_activity_at: Optional[datetime] = Field(
        None, description="Время последней активности"
    )
    total_spent: float = Field(0.0, description="Общая потраченная сумма")


class UserBalanceUpdateSchema(BaseModelSchema):
    """Схема для обновления баланса"""

    amount: float = Field(
        ...,
        description="Сумма изменения (может быть отрицательной)",
    )
    description: Optional[str] = Field(
        None, description="Описание операции", max_length=500
    )


class UserSearchSchema(BaseModelSchema):
    """Схема для поиска пользователей"""

    query: Optional[str] = Field(None, description="Поисковый запрос")
    is_admin: Optional[bool] = Field(None, description="Фильтр по админам")
    is_bot: Optional[bool] = Field(None, description="Фильтр по ботам")
    has_balance: Optional[bool] = Field(
        None, description="Только с положительным балансом"
    )
    limit: int = Field(50, ge=1, le=100, description="Количество результатов")
    offset: int = Field(0, ge=0, description="Смещение")
