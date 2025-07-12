from datetime import datetime
from typing import Any, Dict, Optional, List

from pydantic import ConfigDict, Field, field_validator, model_validator

from schemas.base_schemas import BaseModelSchema


class GiftBaseSchema(BaseModelSchema):
    """Базовая схема подарка"""

    gift_id: str = Field(
        ...,
        description="Уникальный идентификатор подарка",
        min_length=10,
        max_length=50,
        examples=["GIFT_ABC123XYZ"],
    )
    sender_tg_id: int = Field(
        ...,
        description="ID отправителя в Telegram",
        gt=0,
        examples=[123456789],
    )
    selected_months: int = Field(
        ...,
        description="Количество месяцев подписки",
        ge=1,
        le=24,
        examples=[1, 3, 6, 12],
    )


class GiftCreateSchema(BaseModelSchema):
    """Схема для создания подарка"""

    sender_tg_id: int = Field(
        ...,
        description="ID отправителя в Telegram",
        gt=0,
    )
    selected_months: int = Field(
        ...,
        description="Количество месяцев подписки",
        ge=1,
        le=24,
    )
    expiry_days: int = Field(
        7,
        description="Срок действия подарка в днях",
        ge=1,
        le=30,
    )
    tariff_id: Optional[int] = Field(
        None,
        description="ID тарифа",
        gt=0,
    )
    amount: Optional[float] = Field(
        None,
        description="Стоимость подарка",
        ge=0,
    )
    promo_code: Optional[str] = Field(
        None,
        description="Использованный промокод",
        max_length=50,
    )
    gift_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Дополнительные данные",
        examples=[{"source": "telegram_bot", "campaign": "new_year"}],
    )

    @field_validator("promo_code")
    @classmethod
    def validate_promo_code(cls, v: Optional[str]) -> Optional[str]:
        """Валидация промокода"""
        if v:
            return v.upper().strip()
        return v


class GiftActivateSchema(BaseModelSchema):
    """Схема для активации подарка"""

    gift_id: str = Field(
        ...,
        description="ID подарка",
        min_length=10,
        max_length=50,
    )
    recipient_tg_id: int = Field(
        ...,
        description="ID получателя в Telegram",
        gt=0,
    )

    @model_validator(mode="after")
    def validate_not_self_gift(self):
        """Проверка что не активирует свой подарок"""
        # Эта проверка будет в ORM, т.к. здесь нет sender_tg_id
        return self


class GiftResponseSchema(GiftBaseSchema):
    """Схема ответа с данными подарка"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID записи")
    recipient_tg_id: Optional[int] = Field(None, description="ID получателя")
    expiry_time: datetime = Field(..., description="Срок действия")
    gift_link: str = Field(..., description="Ссылка на подарок")
    is_used: bool = Field(..., description="Использован ли")
    used_at: Optional[datetime] = Field(None, description="Дата использования")
    tariff_id: Optional[int] = Field(None, description="ID тарифа")
    amount: Optional[float] = Field(None, description="Стоимость")
    promo_code: Optional[str] = Field(None, description="Промокод")
    created_at: datetime = Field(..., description="Дата создания")
    updated_at: datetime = Field(..., description="Дата обновления")

    # Вычисляемые поля
    is_expired: bool = Field(None, description="Истёк ли срок")
    is_valid: bool = Field(None, description="Валиден ли")
    days_until_expiry: int = Field(None, description="Дней до истечения")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        now = datetime.now()
        self.is_expired = now > self.expiry_time
        self.is_valid = not self.is_used and not self.is_expired

        if self.is_expired:
            self.days_until_expiry = 0
        else:
            delta = self.expiry_time - now
            self.days_until_expiry = delta.days

        return self


class GiftDetailedResponseSchema(GiftResponseSchema):
    """Детальная информация о подарке"""

    # Информация об отправителе
    sender_username: Optional[str] = Field(None, description="Username отправителя")
    sender_first_name: Optional[str] = Field(None, description="Имя отправителя")

    # Информация о получателе
    recipient_username: Optional[str] = Field(None, description="Username получателя")
    recipient_first_name: Optional[str] = Field(None, description="Имя получателя")

    # Информация о тарифе
    tariff_name: Optional[str] = Field(None, description="Название тарифа")
    tariff_price: Optional[float] = Field(None, description="Цена тарифа")


class GiftStatsSchema(BaseModelSchema):
    """Схема статистики подарков"""

    total_gifts: int = Field(0, description="Всего подарков")
    used_gifts: int = Field(0, description="Использовано")
    expired_gifts: int = Field(0, description="Истекло")
    active_gifts: int = Field(0, description="Активных")

    total_amount: float = Field(0.0, description="Общая сумма")
    average_months: float = Field(0.0, description="Среднее кол-во месяцев")

    by_months: Dict[int, int] = Field(
        default_factory=dict,
        description="Распределение по месяцам",
        examples=[{1: 50, 3: 30, 6: 15, 12: 5}],
    )

    by_tariff: Dict[str, int] = Field(
        default_factory=dict,
        description="Распределение по тарифам",
    )

    top_senders: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Топ отправителей",
    )

    usage_rate: float = Field(0.0, description="Процент использования")
    expiry_rate: float = Field(0.0, description="Процент истечения")


class GiftFilterSchema(BaseModelSchema):
    """Схема фильтров для поиска подарков"""

    sender_tg_id: Optional[int] = Field(None, description="ID отправителя")
    recipient_tg_id: Optional[int] = Field(None, description="ID получателя")
    is_used: Optional[bool] = Field(None, description="Использован ли")
    is_expired: Optional[bool] = Field(None, description="Истёк ли")
    tariff_id: Optional[int] = Field(None, description="ID тарифа")
    created_after: Optional[datetime] = Field(None, description="Создан после")
    created_before: Optional[datetime] = Field(None, description="Создан до")
    min_months: Optional[int] = Field(None, ge=1, description="Минимум месяцев")
    max_months: Optional[int] = Field(None, le=24, description="Максимум месяцев")
