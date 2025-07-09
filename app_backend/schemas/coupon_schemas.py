from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import ConfigDict, Field, field_validator, model_validator

from models.coupon.coupon_model import CouponStatus, CouponType
from schemas.base_schemas import BaseModelSchema, FilterSchema


class CouponBaseSchema(BaseModelSchema):
    """Базовая схема купона"""

    code: str = Field(
        ...,
        description="Уникальный код купона",
        min_length=3,
        max_length=50,
        pattern=r"^[A-Z0-9_-]+$",
        examples=["WELCOME2025", "SUMMER50", "PARTNER_ABC"],
    )
    coupon_type: CouponType = Field(
        CouponType.PERCENTAGE,
        description="Тип купона",
    )
    amount: int = Field(
        ...,
        description="Значение купона (рубли или проценты)",
        gt=0,
        examples=[100, 500, 50, 10],
    )

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        """Нормализация кода купона"""
        return v.upper().strip()

    @model_validator(mode="after")
    def validate_amount_by_type(self):
        """Валидация значения в зависимости от типа"""
        if self.coupon_type == CouponType.PERCENTAGE and self.amount > 100:
            raise ValueError("Процент скидки не может быть больше 100")
        return self


class CouponCreateSchema(CouponBaseSchema):
    """Схема для создания купона"""

    days: Optional[int] = Field(
        None,
        description="Количество дней (для типа DAYS)",
        ge=1,
        le=365,
        examples=[7, 30, 90],
    )
    usage_limit: int = Field(
        1,
        description="Общий лимит использований",
        ge=1,
        le=100000,
        examples=[1, 100, 1000],
    )
    usage_limit_per_user: int = Field(
        1,
        description="Лимит на пользователя",
        ge=1,
        le=10,
    )
    valid_from: Optional[datetime] = Field(
        None,
        description="Начало действия купона",
    )
    valid_until: Optional[datetime] = Field(
        None,
        description="Окончание действия купона",
    )
    min_amount: Optional[int] = Field(
        None,
        description="Минимальная сумма заказа",
        ge=0,
        examples=[500, 1000],
    )
    max_discount: Optional[int] = Field(
        None,
        description="Максимальная скидка для процентных купонов",
        ge=0,
        examples=[500, 1000],
    )
    allowed_tariff_ids: Optional[List[int]] = Field(
        None,
        description="Разрешенные тарифы",
        examples=[[1, 2, 3]],
    )
    allowed_tariff_groups: Optional[List[str]] = Field(
        None,
        description="Разрешенные группы тарифов",
        examples=[["standard", "premium"]],
    )
    description: Optional[str] = Field(
        None,
        description="Описание купона",
        max_length=500,
        examples=["Приветственный купон для новых пользователей"],
    )
    created_by: Optional[int] = Field(
        None,
        description="ID создателя",
        gt=0,
    )
    partner_id: Optional[int] = Field(
        None,
        description="ID партнера",
        gt=0,
    )
    partner_commission: Optional[int] = Field(
        None,
        description="Комиссия партнера %",
        ge=0,
        le=100,
        examples=[10, 20, 30],
    )
    coupon_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Дополнительные данные",
        examples=[{"campaign": "summer2025", "source": "telegram"}],
    )
    is_public: bool = Field(
        True,
        description="Публичный купон",
    )

    @model_validator(mode="after")
    def validate_dates(self):
        """Валидация дат"""
        if self.valid_from and self.valid_until:
            if self.valid_from >= self.valid_until:
                raise ValueError("valid_from должно быть меньше valid_until")

        # Для купонов типа DAYS обязательно поле days
        if self.coupon_type == CouponType.DAYS and not self.days:
            raise ValueError("Для купонов типа DAYS необходимо указать количество дней")

        # Для процентных купонов рекомендуется max_discount
        if self.coupon_type == CouponType.PERCENTAGE and not self.max_discount:
            self.max_discount = self.amount * 10  # По умолчанию 10x от процента

        return self


class CouponUpdateSchema(BaseModelSchema):
    """Схема для обновления купона"""

    model_config = ConfigDict(validate_assignment=True)

    usage_limit: Optional[int] = Field(
        None,
        description="Новый лимит использований",
        ge=0,
    )
    valid_until: Optional[datetime] = Field(
        None,
        description="Новая дата окончания",
    )
    status: Optional[CouponStatus] = Field(
        None,
        description="Новый статус",
    )
    description: Optional[str] = Field(
        None,
        description="Новое описание",
        max_length=500,
    )
    min_amount: Optional[int] = Field(
        None,
        description="Новая минимальная сумма",
        ge=0,
    )
    max_discount: Optional[int] = Field(
        None,
        description="Новая максимальная скидка",
        ge=0,
    )
    allowed_tariff_ids: Optional[List[int]] = Field(
        None,
        description="Новые разрешенные тарифы",
    )
    allowed_tariff_groups: Optional[List[str]] = Field(
        None,
        description="Новые разрешенные группы",
    )
    coupon_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Новые метаданные",
    )


class CouponResponseSchema(CouponBaseSchema):
    """Схема ответа с данными купона"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID купона")
    days: Optional[int] = Field(None, description="Количество дней")
    usage_limit: int = Field(..., description="Лимит использований")
    usage_count: int = Field(..., description="Использовано раз")
    usage_limit_per_user: int = Field(..., description="Лимит на пользователя")
    status: CouponStatus = Field(..., description="Статус")
    is_used: bool = Field(..., description="Полностью использован")
    valid_from: Optional[datetime] = Field(None, description="Начало действия")
    valid_until: Optional[datetime] = Field(None, description="Окончание действия")
    min_amount: Optional[int] = Field(None, description="Мин. сумма")
    max_discount: Optional[int] = Field(None, description="Макс. скидка")
    allowed_tariff_ids: Optional[List[int]] = Field(
        None, description="Разрешенные тарифы"
    )
    allowed_tariff_groups: Optional[List[str]] = Field(
        None, description="Разрешенные группы"
    )
    description: Optional[str] = Field(None, description="Описание")
    created_by: Optional[int] = Field(None, description="Создатель")
    partner_id: Optional[int] = Field(None, description="ID партнера")
    partner_commission: Optional[int] = Field(None, description="Комиссия %")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Метаданные")
    is_public: bool = Field(..., description="Публичный")
    created_at: datetime = Field(..., description="Создан")
    updated_at: datetime = Field(..., description="Обновлен")

    # Вычисляемые поля
    is_active: bool = Field(None, description="Активен")
    is_expired: bool = Field(None, description="Истек")
    is_depleted: bool = Field(None, description="Исчерпан")
    remaining_uses: int = Field(None, description="Осталось использований")
    days_until_expiry: Optional[int] = Field(None, description="Дней до истечения")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        # Активность
        self.is_active = (
            self.status == CouponStatus.ACTIVE and self.usage_count < self.usage_limit
        )

        if self.valid_from and datetime.now() < self.valid_from:
            self.is_active = False
        if self.valid_until and datetime.now() > self.valid_until:
            self.is_active = False

        # Истечение
        self.is_expired = bool(self.valid_until and datetime.now() > self.valid_until)

        # Исчерпание
        self.is_depleted = self.usage_count >= self.usage_limit

        # Оставшиеся использования
        self.remaining_uses = max(0, self.usage_limit - self.usage_count)

        # Дней до истечения
        if self.valid_until:
            delta = self.valid_until - datetime.now()
            self.days_until_expiry = max(0, delta.days)

        return self


class CouponValidateSchema(BaseModelSchema):
    """Схема для валидации купона"""

    code: str = Field(
        ...,
        description="Код купона",
        min_length=3,
        max_length=50,
    )
    user_id: int = Field(
        ...,
        description="ID пользователя",
        gt=0,
    )
    tariff_id: Optional[int] = Field(
        None,
        description="ID тарифа",
        gt=0,
    )
    amount: Optional[int] = Field(
        None,
        description="Сумма заказа",
        ge=0,
    )

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        """Нормализация кода"""
        return v.upper().strip()


class CouponApplySchema(BaseModelSchema):
    """Схема для применения купона"""

    code: str = Field(
        ...,
        description="Код купона",
        min_length=3,
        max_length=50,
    )
    user_id: int = Field(
        ...,
        description="ID пользователя",
        gt=0,
    )
    payment_id: Optional[int] = Field(
        None,
        description="ID платежа",
        gt=0,
    )
    tariff_id: int = Field(
        ...,
        description="ID тарифа",
        gt=0,
    )
    original_amount: int = Field(
        ...,
        description="Оригинальная сумма",
        gt=0,
    )
    ip_address: Optional[str] = Field(
        None,
        description="IP адрес",
        max_length=45,
    )
    coupon_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Дополнительные данные",
    )


class CouponUsageResponseSchema(BaseModelSchema):
    """Схема ответа использования купона"""

    model_config = ConfigDict(from_attributes=True)

    coupon_id: int = Field(..., description="ID купона")
    user_id: int = Field(..., description="ID пользователя")
    used_at: datetime = Field(..., description="Время использования")
    payment_id: Optional[int] = Field(None, description="ID платежа")
    discount_amount: Optional[int] = Field(None, description="Скидка")
    original_amount: Optional[int] = Field(None, description="Оригинальная сумма")
    tariff_id: Optional[int] = Field(None, description="ID тарифа")
    coupon_usage_metadata: Optional[Dict[str, Any]] = Field(
        None, description="Метаданные"
    )
    ip_address: Optional[str] = Field(None, description="IP адрес")

    # Вычисляемые поля
    days_since_use: int = Field(None, description="Дней с использования")
    final_amount: Optional[int] = Field(None, description="Итоговая сумма")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        # Дней с использования
        self.days_since_use = (datetime.now() - self.used_at).days

        # Итоговая сумма
        if self.original_amount and self.discount_amount:
            self.final_amount = max(0, self.original_amount - self.discount_amount)

        return self


class CouponFilterSchema(FilterSchema):
    """Схема фильтрации купонов"""

    coupon_type: Optional[CouponType] = Field(None, description="Фильтр по типу")
    status: Optional[CouponStatus] = Field(None, description="Фильтр по статусу")
    is_public: Optional[bool] = Field(None, description="Только публичные")
    partner_id: Optional[int] = Field(None, description="Фильтр по партнеру")
    is_active: Optional[bool] = Field(None, description="Только активные")
    min_amount_gte: Optional[int] = Field(None, description="Мин. сумма от", ge=0)
    min_amount_lte: Optional[int] = Field(None, description="Мин. сумма до", ge=0)


class CouponStatsSchema(BaseModelSchema):
    """Схема статистики купонов"""

    total_coupons: int = Field(0, description="Всего купонов")
    active_coupons: int = Field(0, description="Активных купонов")
    total_uses: int = Field(0, description="Всего использований")
    unique_users: int = Field(0, description="Уникальных пользователей")
    total_discount: int = Field(0, description="Общая сумма скидок")
    average_discount: float = Field(0.0, description="Средняя скидка")
    coupons_by_type: Dict[str, int] = Field(
        default_factory=dict, description="Купоны по типам"
    )
    coupons_by_status: Dict[str, int] = Field(
        default_factory=dict, description="Купоны по статусам"
    )
    top_coupons: List[Dict[str, Any]] = Field(
        default_factory=list, description="Топ купонов по использованию"
    )


class CouponValidationResultSchema(BaseModelSchema):
    """Схема результата валидации купона"""

    is_valid: bool = Field(..., description="Валиден ли купон")
    error_message: Optional[str] = Field(None, description="Сообщение об ошибке")
    coupon: Optional[CouponResponseSchema] = Field(None, description="Данные купона")
    discount_amount: Optional[int] = Field(None, description="Сумма скидки")
    final_amount: Optional[int] = Field(None, description="Итоговая сумма")
    days_to_add: Optional[int] = Field(None, description="Дней к добавлению")


class BulkCouponCreateSchema(BaseModelSchema):
    """Схема для массового создания купонов"""

    prefix: str = Field(
        ...,
        description="Префикс купонов",
        min_length=3,
        max_length=20,
        pattern=r"^[A-Z0-9_-]+$",
        examples=["PROMO", "PARTNER"],
    )
    count: int = Field(
        ...,
        description="Количество купонов",
        ge=1,
        le=1000,
    )
    suffix_length: int = Field(
        6,
        description="Длина суффикса",
        ge=4,
        le=10,
    )
    coupon_data: CouponCreateSchema = Field(
        ...,
        description="Данные для всех купонов",
    )
