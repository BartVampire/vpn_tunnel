from enum import Enum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base_abc import BaseExtendedModelABC

if TYPE_CHECKING:
    from models.payment.payment_model import Payment
    from models.key.key_model import Key


class TariffPeriod(str, Enum):
    """Периоды тарифов"""

    # Микро-шаг
    SECOND = "second"  # Секунды
    MINUTE = "minute"  # Минуты
    HOUR = "hour"  # Часы
    # Календарные периоды
    DAY = "day"  # День
    WEEK = "week"  # Неделя
    FORTNIGHT = "fortnight"  # 2 недели
    MONTH = "month"  # Месяц
    QUARTER = "quarter"  # 3 месяца
    HALF_YEAR = "half_year"  # 6 месяцев
    YEAR = "year"  # Год
    TWO_YEAR = "two_year"  # 2 года
    THREE_YEAR = "three_year"  # 3 года
    ONE_TIME = "one_time"  # Разовая покупка
    LIFETIME = "lifetime"  # Пожизненный
    DECADE = "decade"  # Десятилетие


class Tariff(BaseExtendedModelABC):
    """
    Модель тарифа
    """

    __table_args__ = (
        UniqueConstraint("group_code", "sort_order", name="uq_tariff_group_sort"),
    )

    # Название тарифа
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Название тарифа",
    )

    # Код группы тарифов (для группировки по серверам/кластерам)
    group_code: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Код группы тарифов",
    )

    # Период тарифа
    period: Mapped[TariffPeriod] = mapped_column(
        String(20),
        nullable=False,
        default=TariffPeriod.MONTH,
        comment="Период тарифа",
    )

    # Длительность в днях
    duration_days: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Длительность в днях",
    )

    # Цена в рублях
    price_rub: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Цена в рублях",
    )

    # Цена в других валютах (JSON)
    prices: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Цены в других валютах",
    )

    # Лимит трафика в байтах (null = безлимит)
    traffic_limit: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="Лимит трафика в байтах",
    )

    # Лимит устройств (null = безлимит)
    device_limit: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Лимит устройств",
    )

    # Скоростной лимит в Мбит/с (null = без ограничений)
    speed_limit_mbps: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Лимит скорости в Мбит/с",
    )

    # Описание тарифа
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Описание тарифа",
    )

    # Особенности тарифа (JSON массив)
    features: Mapped[Optional[List[str]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Особенности тарифа",
    )

    # Активность тарифа
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
        comment="Активен ли тариф",
    )

    # Видимость тарифа (может быть активен, но не видим)
    is_visible: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Видим ли тариф пользователям",
    )

    # Пробный тариф
    is_trial: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Пробный тариф",
    )

    # Порядок сортировки
    sort_order: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Порядок сортировки",
    )

    # Скидка в процентах
    discount_percent: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Скидка в процентах",
    )

    # Старая цена (для отображения скидки)
    old_price_rub: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Старая цена в рублях",
    )

    # Метаданные (дополнительная информация)
    tariff_metadata: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Дополнительные данные",
    )

    # Связи
    payments: Mapped[List["Payment"]] = relationship(
        "Payment",
        back_populates="tariff",
        lazy="dynamic",
    )
    keys: Mapped[List["Key"]] = relationship(
        "Key",
        back_populates="tariff",
        lazy="dynamic",
    )
    gifts = relationship(
        "Gift",
        back_populates="tariff",
    )

    def __repr__(self) -> str:
        return (
            f"<Тариф(id={self.id}, Название={self.name}, "
            f"Группа={self.group_code}, Цена={self.price_rub})>"
        )

    @property
    def traffic_limit_gb(self) -> Optional[float]:
        """Лимит трафика в ГБ"""
        if self.traffic_limit:
            return round(self.traffic_limit / (1024**3), 2)
        return None

    @property
    def daily_price(self) -> float:
        """Цена за день"""
        if self.duration_days > 0:
            return round(self.price_rub / self.duration_days, 2)
        return 0

    @property
    def has_discount(self) -> bool:
        """Есть ли скидка"""
        return bool(self.discount_percent and self.discount_percent > 0)

    @property
    def savings_amount(self) -> Optional[int]:
        """Сумма экономии при скидке"""
        if self.old_price_rub and self.old_price_rub > self.price_rub:
            return self.old_price_rub - self.price_rub
        return None

    def get_price_in_currency(self, currency: str) -> Optional[float]:
        """
        Получить цену в указанной валюте
        :param currency: Код валюты (USD, EUR и т.д.)
        :return: Цена или None
        """
        if currency == "RUB":
            return float(self.price_rub)
        if self.prices and currency in self.prices:
            return float(self.prices[currency])
        return None
