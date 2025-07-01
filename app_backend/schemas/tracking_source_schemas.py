from datetime import datetime
from typing import Optional

from pydantic import ConfigDict, Field, field_validator

from models.tracking_source.tracking_source_model import TrackingSourceType
from schemas.base_schemas import BaseModelSchema


class TrackingSourceBaseSchema(BaseModelSchema):
    """Базовая схема источника трафика"""

    name: str = Field(
        ...,
        description="Название источника трафика",
        min_length=3,
        max_length=255,
        examples=["Канал Telegram @example", "Instagram блогер Иван"],
    )
    code: str = Field(
        ...,
        description="Уникальный код источника (используется в ссылках)",
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$",
        examples=["telegram_channel", "instagram_ivan", "vk_ads_2024"],
    )
    source_type: TrackingSourceType = Field(
        TrackingSourceType.OTHER, description="Тип источника трафика"
    )
    description: Optional[str] = Field(
        None, description="Описание источника", max_length=500
    )

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        """Нормализация кода источника"""
        return v.lower().strip()


class TrackingSourceCreateSchema(TrackingSourceBaseSchema):
    """Схема для создания источника трафика"""

    created_by: int = Field(
        ..., description="ID пользователя, создавшего источник", gt=0
    )
    is_active: bool = Field(True, description="Активен ли источник")
    # UTM параметры
    utm_source: Optional[str] = Field(
        None, description="UTM Source параметр", max_length=100
    )
    utm_medium: Optional[str] = Field(
        None, description="UTM Medium параметр", max_length=100
    )
    utm_campaign: Optional[str] = Field(
        None, description="UTM Campaign параметр", max_length=100
    )


class TrackingSourceUpdateSchema(BaseModelSchema):
    """Схема для обновления источника трафика"""

    model_config = ConfigDict(validate_assignment=True)

    name: Optional[str] = Field(
        None, description="Название источника трафика", min_length=3, max_length=255
    )
    source_type: Optional[TrackingSourceType] = Field(
        None, description="Тип источника трафика"
    )
    description: Optional[str] = Field(
        None, description="Описание источника", max_length=500
    )
    is_active: Optional[bool] = Field(None, description="Активен ли источник")
    utm_source: Optional[str] = Field(
        None, description="UTM Source параметр", max_length=100
    )
    utm_medium: Optional[str] = Field(
        None, description="UTM Medium параметр", max_length=100
    )
    utm_campaign: Optional[str] = Field(
        None, description="UTM Campaign параметр", max_length=100
    )


class TrackingSourceResponseSchema(TrackingSourceBaseSchema):
    """Схема ответа с данными источника трафика"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID источника в базе данных")
    created_by: int = Field(..., description="ID создателя источника")
    created_at: datetime = Field(..., description="Дата создания")
    updated_at: datetime = Field(..., description="Дата последнего обновления")
    is_active: bool = Field(..., description="Активен ли источник")
    utm_source: Optional[str] = Field(None, description="UTM Source")
    utm_medium: Optional[str] = Field(None, description="UTM Medium")
    utm_campaign: Optional[str] = Field(None, description="UTM Campaign")


class TrackingSourceStatsSchema(BaseModelSchema):
    """Схема статистики источника"""

    registrations: int = Field(0, description="Количество регистраций")
    trials: int = Field(0, description="Количество активированных пробных периодов")
    payments: int = Field(0, description="Количество успешных платежей")
    conversion_rate: float = Field(0.0, description="Конверсия в платёж (%)")


class TrackingSourceWithStatsSchema(TrackingSourceResponseSchema):
    """Схема источника со статистикой"""

    registrations: int = Field(0, description="Количество регистраций")
    trials: int = Field(0, description="Количество пробных периодов")
    payments: int = Field(0, description="Количество платежей")
    conversion_rate: float = Field(0.0, description="Конверсия (%)")


class TrackingSourceDetailedStatsSchema(BaseModelSchema):
    """Детальная статистика источника"""

    registrations: int = Field(0, description="Общее количество регистраций")
    trials: int = Field(0, description="Количество активированных триалов")
    unique_payers: int = Field(0, description="Количество уникальных плательщиков")
    total_amount: float = Field(0.0, description="Общая сумма платежей")
    avg_payment: float = Field(0.0, description="Средний чек")
    trial_conversion: float = Field(0.0, description="Конверсия в триал (%)")
    payment_conversion: float = Field(0.0, description="Конверсия в платёж (%)")
    ltv: float = Field(0.0, description="Lifetime Value на пользователя")


class TrackingSourceDetailedResponseSchema(TrackingSourceResponseSchema):
    """Схема с детальной информацией и статистикой"""

    statistics: TrackingSourceDetailedStatsSchema = Field(
        ..., description="Детальная статистика источника"
    )


class TrackingSourceFilterSchema(BaseModelSchema):
    """Схема фильтрации источников"""

    source_type: Optional[TrackingSourceType] = Field(
        None, description="Фильтр по типу"
    )
    is_active: Optional[bool] = Field(None, description="Фильтр по активности")
    created_by: Optional[int] = Field(None, description="Фильтр по создателю")
    search: Optional[str] = Field(None, description="Поиск по названию или коду")
