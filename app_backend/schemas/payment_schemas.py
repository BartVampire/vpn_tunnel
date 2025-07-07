from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional

from pydantic import ConfigDict, Field, field_validator, model_validator

from models.payment.payment_model import PaymentStatus, PaymentSystem
from schemas.base_schemas import BaseModelSchema, FilterSchema


class PaymentBaseSchema(BaseModelSchema):
    """Базовая схема платежа"""

    telegram_id: int = Field(
        ...,
        description="ID пользователя в Telegram",
        gt=0,
        examples=[123456789],
    )
    amount: Decimal = Field(
        ...,
        description="Сумма платежа",
        gt=0,
        decimal_places=2,
        examples=[299.00, 599.00, 999.00],
    )
    currency: str = Field(
        "RUB",
        description="Валюта платежа (ISO 4217)",
        min_length=3,
        max_length=6,
        examples=["RUB", "USD", "EUR"],
    )
    payment_system: PaymentSystem = Field(
        ..., description="Платежная система", examples=["yookassa", "stripe", "stars"]
    )

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: Decimal) -> Decimal:
        """Валидация суммы платежа"""
        if v <= 0:
            raise ValueError("Сумма платежа должна быть больше 0")
        # Округляем до 2 знаков после запятой
        return round(v, 2)


class PaymentCreateSchema(PaymentBaseSchema):
    """Схема для создания платежа"""

    tariff_id: Optional[int] = Field(
        None, description="ID тарифа", gt=0, examples=[1, 2, 3]
    )
    description: Optional[str] = Field(
        None,
        description="Описание платежа",
        max_length=500,
        examples=["Оплата тарифа Premium на 30 дней"],
    )
    external_payment_id: Optional[str] = Field(
        None,
        description="ID платежа во внешней системе",
        max_length=255,
        examples=["pay_29NXWpOqA9R2I1lFVJwPqH"],
    )
    ip_address: Optional[str] = Field(
        None,
        description="IP адрес плательщика",
        max_length=50,
        examples=["192.168.1.1", "2001:0db8:85a3:0000:0000:8a2e:0370:7334"],
    )
    metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Дополнительные данные",
        examples=[{"source": "telegram_bot", "campaign": "black_friday"}],
    )
    is_test: bool = Field(False, description="Тестовый платеж")


class PaymentUpdateSchema(BaseModelSchema):
    """Схема для обновления платежа"""

    model_config = ConfigDict(validate_assignment=True)

    status: Optional[PaymentStatus] = Field(None, description="Статус платежа")
    external_payment_id: Optional[str] = Field(
        None, description="ID платежа во внешней системе", max_length=255
    )
    description: Optional[str] = Field(
        None, description="Описание платежа", max_length=500
    )
    metadata: Optional[Dict[str, Any]] = Field(
        None, description="Дополнительные данные"
    )

    @model_validator(mode="after")
    def validate_update(self):
        """Проверка что хотя бы одно поле передано"""
        if not any(
            getattr(self, field) is not None
            for field in ["status", "external_payment_id", "description", "metadata"]
        ):
            raise ValueError("Необходимо указать хотя бы одно поле для обновления")
        return self


class PaymentResponseSchema(PaymentBaseSchema):
    """Схема ответа с данными платежа"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID платежа")
    status: PaymentStatus = Field(..., description="Статус платежа")
    tariff_id: Optional[int] = Field(None, description="ID тарифа")
    external_payment_id: Optional[str] = Field(
        None, description="ID во внешней системе"
    )
    description: Optional[str] = Field(None, description="Описание")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Метаданные")
    ip_address: Optional[str] = Field(None, description="IP адрес")
    is_test: bool = Field(..., description="Тестовый платеж")
    created_at: datetime = Field(..., description="Дата создания")
    updated_at: datetime = Field(..., description="Дата обновления")

    # Вычисляемые поля
    is_successful: bool = Field(None, description="Успешный платеж")
    is_pending: bool = Field(None, description="Платеж в обработке")
    can_be_refunded: bool = Field(None, description="Возможен возврат")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        self.is_successful = self.status == PaymentStatus.SUCCESS
        self.is_pending = self.status == PaymentStatus.PENDING
        self.can_be_refunded = (
            self.status == PaymentStatus.SUCCESS
            and self.payment_system
            not in [
                PaymentSystem.COUPON,
                PaymentSystem.REFERRAL,
                PaymentSystem.ADMIN,
            ]
        )
        return self


class PaymentFilterSchema(FilterSchema):
    """Схема фильтрации платежей"""

    telegram_id: Optional[int] = Field(None, description="Фильтр по пользователю")
    status: Optional[PaymentStatus] = Field(None, description="Фильтр по статусу")
    payment_system: Optional[PaymentSystem] = Field(
        None, description="Фильтр по платежной системе"
    )
    tariff_id: Optional[int] = Field(None, description="Фильтр по тарифу")
    amount_min: Optional[Decimal] = Field(None, description="Минимальная сумма", ge=0)
    amount_max: Optional[Decimal] = Field(None, description="Максимальная сумма", ge=0)
    currency: Optional[str] = Field(None, description="Фильтр по валюте")
    is_test: Optional[bool] = Field(None, description="Только тестовые платежи")

    @model_validator(mode="after")
    def validate_amount_range(self):
        """Валидация диапазона сумм"""
        if (
            self.amount_min is not None
            and self.amount_max is not None
            and self.amount_min > self.amount_max
        ):
            raise ValueError("amount_min не может быть больше amount_max")
        return self


class PaymentStatsSchema(BaseModelSchema):
    """Схема статистики платежей"""

    total_count: int = Field(0, description="Общее количество платежей")
    successful_count: int = Field(0, description="Количество успешных платежей")
    failed_count: int = Field(0, description="Количество неудачных платежей")
    pending_count: int = Field(0, description="Количество платежей в обработке")
    total_amount: Decimal = Field(Decimal("0.00"), description="Общая сумма платежей")
    average_amount: Decimal = Field(Decimal("0.00"), description="Средний чек")
    unique_payers: int = Field(0, description="Количество уникальных плательщиков")


class UserPaymentStatsSchema(BaseModelSchema):
    """Схема статистики платежей пользователя"""

    telegram_id: int = Field(..., description="ID пользователя")
    total_payments: int = Field(0, description="Всего платежей")
    successful_payments: int = Field(0, description="Успешных платежей")
    total_spent: Decimal = Field(Decimal("0.00"), description="Общая сумма")
    last_payment_date: Optional[datetime] = Field(
        None, description="Дата последнего платежа"
    )
    preferred_payment_system: Optional[PaymentSystem] = Field(
        None, description="Предпочитаемая платежная система"
    )


class PaymentRefundSchema(BaseModelSchema):
    """Схема для возврата платежа"""

    reason: str = Field(
        ...,
        description="Причина возврата",
        min_length=10,
        max_length=500,
        examples=["Техническая ошибка", "Отказ от услуги"],
    )
    amount: Optional[Decimal] = Field(
        None,
        description="Сумма возврата (если частичный)",
        gt=0,
        decimal_places=2,
    )
    notify_user: bool = Field(True, description="Уведомить пользователя о возврате")
