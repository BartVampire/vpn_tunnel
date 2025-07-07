from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import ConfigDict, Field, field_validator, model_validator

from models.tariff.tariff_model import TariffPeriod
from schemas.base_schemas import BaseModelSchema, FilterSchema


class TariffBaseSchema(BaseModelSchema):
    """Базовая схема тарифа"""

    name: str = Field(
        ...,
        description="Название тарифа",
        min_length=3,
        max_length=255,
        examples=["Базовый", "Премиум", "VIP", "Профессионал"],
    )
    group_code: str = Field(
        ...,
        description="Код группы тарифов",
        min_length=2,
        max_length=100,
        pattern=r"^[a-zA-Z0-9_-]+$",
        examples=["moscow_cluster", "premium_servers", "default"],
    )
    period: TariffPeriod = Field(
        TariffPeriod.MONTH,
        description="Период тарифа",
        examples=["month", "year", "lifetime", "half_year"],
    )
    duration_days: int = Field(
        ...,
        description="Длительность в днях",
        gt=0,
        le=3650,  # Максимум 10 лет
        examples=[30, 90, 365],
    )
    price_rub: int = Field(
        ...,
        description="Цена в рублях",
        ge=0,
        examples=[299, 599, 999, 1999],
    )

    @field_validator("group_code")
    @classmethod
    def normalize_group_code(cls, v: str) -> str:
        """Нормализация кода группы"""
        return v.lower().strip()

    @model_validator(mode="after")
    def validate_period_duration(self):
        """
        Проверяем, что выбранный период согласуется с фактической длительностью
        тарифа. Используем секунды как «золотую» единицу измерения, чтобы
        одинаково валидировать как минутные, так и годовые планы.
        """
        # Базовое соответствие «период → секунд»
        period_seconds: dict[TariffPeriod, int | float] = {
            # Микро-шаг
            TariffPeriod.SECOND: 1,
            TariffPeriod.MINUTE: 60,
            TariffPeriod.HOUR: 60 * 60,
            # Календарные интервалы
            TariffPeriod.DAY: 86_400,
            TariffPeriod.WEEK: 7 * 86_400,
            TariffPeriod.FORTNIGHT: 14 * 86_400,
            TariffPeriod.MONTH: 30
            * 86_400,  # Stripe считает «месяц» = 30 дн. :contentReference[oaicite:3]{index=3}
            TariffPeriod.QUARTER: 90 * 86_400,
            TariffPeriod.HALF_YEAR: 180 * 86_400,
            TariffPeriod.YEAR: 365 * 86_400,
            TariffPeriod.TWO_YEAR: 730 * 86_400,
            TariffPeriod.THREE_YEAR: 1_095
            * 86_400,  # пример трёхлетних SaaS-планов :contentReference[oaicite:4]{index=4}
            TariffPeriod.DECADE: 3_650 * 86_400,
            # Конвенция: lifetime ≈ десятилетие (можно настроить иначе)
            TariffPeriod.LIFETIME: 3_650 * 86_400,
        }

        # Периоды, для которых проверка неприменима
        service_periods = {TariffPeriod.ONE_TIME}
        if self.period in service_periods:
            return self

        expected = period_seconds.get(self.period)
        if not expected:
            return self  # неизвестный период – пропускаем

        # Фактическая длина тарифа: поддерживаем и секунды, и дни
        actual_seconds: int | float
        if hasattr(self, "duration_seconds") and self.duration_seconds:
            actual_seconds = self.duration_seconds
        else:
            actual_seconds = getattr(self, "duration_days", 0) * 86_400

        # Допустим разброс ±5 %
        tolerance = 0.05
        if not (
            expected * (1 - tolerance) <= actual_seconds <= expected * (1 + tolerance)
        ):
            self.logger.warning(
                f"Период {self.period} ожидает ~{expected} секунд, "
                f"но получено {actual_seconds} сек."
            )
        return self


class TariffCreateSchema(TariffBaseSchema):
    """Схема для создания тарифа"""

    prices: Optional[Dict[str, float]] = Field(
        None,
        description="Цены в других валютах",
        examples=[{"USD": 9.99, "EUR": 8.99}],
    )
    traffic_limit: Optional[int] = Field(
        None,
        description="Лимит трафика в байтах",
        ge=0,
        examples=[53687091200, 107374182400],  # 50GB, 100GB
    )
    device_limit: Optional[int] = Field(
        None,
        description="Лимит устройств",
        ge=1,
        le=100,
        examples=[1, 5, 10],
    )
    speed_limit_mbps: Optional[int] = Field(
        None,
        description="Лимит скорости в Мбит/с",
        ge=1,
        le=10000,
        examples=[100, 500, 1000],
    )
    description: Optional[str] = Field(
        None,
        description="Описание тарифа",
        max_length=1000,
        examples=["Идеально для личного использования"],
    )
    features: Optional[List[str]] = Field(
        None,
        description="Особенности тарифа",
        max_length=20,  # Максимум 20 особенностей
        examples=[
            [
                "Безлимитный трафик",
                "До 5 устройств",
                "Поддержка 24/7",
                "Премиум серверы",
            ]
        ],
    )
    is_active: bool = Field(True, description="Активен ли тариф")
    is_visible: bool = Field(True, description="Видим ли тариф")
    is_trial: bool = Field(False, description="Пробный тариф")
    sort_order: int = Field(
        0,
        description="Порядок сортировки",
        ge=0,
        le=1000,
    )
    discount_percent: Optional[int] = Field(
        None,
        description="Скидка в процентах",
        ge=0,
        le=100,
        examples=[10, 25, 50],
    )
    old_price_rub: Optional[int] = Field(
        None,
        description="Старая цена для отображения скидки",
        ge=0,
        examples=[399, 799, 1299],
    )
    metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Дополнительные данные",
        examples=[{"promo": "black_friday", "target": "new_users"}],
    )

    @field_validator("features")
    @classmethod
    def validate_features(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        """Валидация особенностей"""
        if v:
            # Убираем дубликаты и пустые строки
            return list(filter(None, dict.fromkeys(v)))
        return v

    @model_validator(mode="after")
    def validate_prices(self):
        """Валидация цен и скидок"""
        # Проверка старой цены при скидке
        if self.discount_percent and self.discount_percent > 0:
            if not self.old_price_rub or self.old_price_rub <= self.price_rub:
                raise ValueError(
                    "При указании скидки старая цена должна быть больше текущей"
                )

        # Проверка цен в других валютах
        if self.prices:
            for currency, price in self.prices.items():
                if price <= 0:
                    raise ValueError(f"Цена в валюте {currency} должна быть больше 0")

        return self


class TariffUpdateSchema(BaseModelSchema):
    """Схема для обновления тарифа"""

    model_config = ConfigDict(validate_assignment=True)

    name: Optional[str] = Field(
        None, description="Название тарифа", min_length=3, max_length=255
    )
    price_rub: Optional[int] = Field(None, description="Цена в рублях", ge=0)
    prices: Optional[Dict[str, float]] = Field(
        None, description="Цены в других валютах"
    )
    traffic_limit: Optional[int] = Field(
        None, description="Лимит трафика в байтах", ge=0
    )
    device_limit: Optional[int] = Field(
        None, description="Лимит устройств", ge=1, le=100
    )
    speed_limit_mbps: Optional[int] = Field(
        None, description="Лимит скорости", ge=1, le=10000
    )
    description: Optional[str] = Field(None, description="Описание", max_length=1000)
    features: Optional[List[str]] = Field(
        None, description="Особенности", max_length=20
    )
    is_active: Optional[bool] = Field(None, description="Активность")
    is_visible: Optional[bool] = Field(None, description="Видимость")
    sort_order: Optional[int] = Field(
        None, description="Порядок сортировки", ge=0, le=1000
    )
    discount_percent: Optional[int] = Field(None, description="Скидка", ge=0, le=100)
    old_price_rub: Optional[int] = Field(None, description="Старая цена", ge=0)
    metadata: Optional[Dict[str, Any]] = Field(None, description="Метаданные")


class TariffResponseSchema(TariffBaseSchema):
    """Схема ответа с данными тарифа"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID тарифа")
    prices: Optional[Dict[str, float]] = Field(None, description="Цены в валютах")
    traffic_limit: Optional[int] = Field(None, description="Лимит трафика")
    traffic_limit_gb: Optional[float] = Field(None, description="Лимит в ГБ")
    device_limit: Optional[int] = Field(None, description="Лимит устройств")
    speed_limit_mbps: Optional[int] = Field(None, description="Лимит скорости")
    description: Optional[str] = Field(None, description="Описание")
    features: Optional[List[str]] = Field(None, description="Особенности")
    is_active: bool = Field(..., description="Активен")
    is_visible: bool = Field(..., description="Видим")
    is_trial: bool = Field(..., description="Пробный")
    sort_order: int = Field(..., description="Порядок сортировки")
    discount_percent: Optional[int] = Field(None, description="Скидка %")
    old_price_rub: Optional[int] = Field(None, description="Старая цена")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Метаданные")
    created_at: datetime = Field(..., description="Дата создания")
    updated_at: datetime = Field(..., description="Дата обновления")

    # Вычисляемые поля
    daily_price: float = Field(None, description="Цена за день")
    has_discount: bool = Field(None, description="Есть скидка")
    savings_amount: Optional[int] = Field(None, description="Сумма экономии")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        # Цена за день
        if self.duration_days > 0:
            self.daily_price = round(self.price_rub / self.duration_days, 2)
        else:
            self.daily_price = 0

        # Скидка
        self.has_discount = bool(self.discount_percent and self.discount_percent > 0)

        # Экономия
        if self.old_price_rub and self.old_price_rub > self.price_rub:
            self.savings_amount = self.old_price_rub - self.price_rub
        else:
            self.savings_amount = None

        # Лимит в ГБ
        if self.traffic_limit:
            self.traffic_limit_gb = round(self.traffic_limit / (1024**3), 2)

        return self


class TariffFilterSchema(FilterSchema):
    """Схема фильтрации тарифов"""

    group_code: Optional[str] = Field(None, description="Фильтр по группе")
    period: Optional[TariffPeriod] = Field(None, description="Фильтр по периоду")
    is_active: Optional[bool] = Field(None, description="Только активные")
    is_visible: Optional[bool] = Field(None, description="Только видимые")
    is_trial: Optional[bool] = Field(None, description="Только пробные")
    price_min: Optional[int] = Field(None, description="Минимальная цена", ge=0)
    price_max: Optional[int] = Field(None, description="Максимальная цена", ge=0)
    has_discount: Optional[bool] = Field(None, description="Только со скидкой")

    @model_validator(mode="after")
    def validate_price_range(self):
        """Валидация диапазона цен"""
        if (
            self.price_min is not None
            and self.price_max is not None
            and self.price_min > self.price_max
        ):
            raise ValueError("price_min не может быть больше price_max")
        return self


class TariffGroupSchema(BaseModelSchema):
    """Схема группы тарифов"""

    group_code: str = Field(..., description="Код группы")
    name: str = Field(..., description="Название группы")
    tariffs: List[TariffResponseSchema] = Field(..., description="Тарифы в группе")
    total_tariffs: int = Field(..., description="Всего тарифов")
    active_tariffs: int = Field(..., description="Активных тарифов")


class TariffPriceUpdateSchema(BaseModelSchema):
    """Схема для массового обновления цен"""

    tariff_ids: List[int] = Field(
        ..., description="ID тарифов для обновления", min_length=1
    )
    price_change_percent: Optional[float] = Field(
        None,
        description="Изменение цены в процентах",
        ge=-100,
        le=1000,
        examples=[10, -5, 25],
    )
    new_discount_percent: Optional[int] = Field(
        None, description="Новая скидка для всех", ge=0, le=100
    )
    round_to: Optional[int] = Field(
        None,
        description="Округлить цены до",
        examples=[10, 100],
    )

    @model_validator(mode="after")
    def validate_price_update(self):
        """Валидация обновления цен"""
        if not self.price_change_percent and not self.new_discount_percent:
            raise ValueError(
                "Необходимо указать price_change_percent или new_discount_percent"
            )
        return self
