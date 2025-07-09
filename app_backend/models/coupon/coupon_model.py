from datetime import datetime
from enum import Enum
from typing import List, Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base_abc import BaseExtendedModelABC, BaseModelABC


class CouponType(str, Enum):
    """Типы купонов"""

    # Денежные и процентные
    FIXED_AMOUNT = "fixed_amount"  # Фиксированная сумма
    PERCENTAGE = "percentage"  # Скидка в процентах
    CASHBACK = "cashback"  # Возврат части суммы
    STORE_CREDIT = "credit"  # Баланс/кредит на счёте

    # Временные и подписочные
    DAYS = "days"  # Продление на N дней
    TRIAL = "trial"  # Бесплатный пробный период
    UPGRADE_PLAN = "upgrade"  # Переход на более дорогой тариф

    # Для VPN-сервиса
    TRAFFIC_GB = "traffic_gb"  # Дополнительный трафик (ГБ)
    DEVICE_SLOT = "device_slot"  # +1 подключаемое устройство
    SERVER_ACCESS = "server_access"  # Доступ к премиум-серверу

    # Партнёрские/реферальные
    PARTNER = "partner"  # Партнёрский купон
    REFERRAL = "referral"  # Реферальный купон

    # Маркетинговые кампании
    FREE_SHIPPING = "free_shipping"  # «Бесплатная доставка / подключение»
    BOGO = "bogo"  # Buy-One-Get-One (2 по цене 1)
    LOYALTY = "loyalty"  # Награда за лояльность
    SEASONAL = "seasonal"  # Сезонная/праздничная акция
    CUSTOM = "custom"  # Произвольная бизнес-логика (скриптовый купон Stripe)


class CouponStatus(str, Enum):
    """Статусы купона"""

    ACTIVE = "active"  # Доступен к применению
    SCHEDULED = (
        "scheduled"  # Уже создан, но ещё не вступил в силу (будущая дата начала)
    )
    REDEEMED = "redeemed"  # Использован хотя бы 1 раз / активен у клиента
    DEPLETED = "depleted"  # Исчерпан лимит применений
    EXPIRED = "expired"  # Истёк срок действия
    DISABLED = "disabled"  # Выключен вручную админом
    ARCHIVED = "archived"  # Перемещён в архив (нельзя применить, но виден в отчётах)
    CANCELED = "canceled"  # Аннулирован до использования (ошибка/отзыв)


class Coupon(BaseExtendedModelABC):
    """
    Модель купона/промокода
    """

    # Уникальный код купона
    code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        comment="Уникальный код купона",
    )

    # Тип купона
    coupon_type: Mapped[CouponType] = mapped_column(
        String(20),
        nullable=False,
        default=CouponType.PERCENTAGE,
        comment="Тип купона",
    )

    # Значение купона (сумма или процент)
    amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Значение купона (рубли или проценты)",
    )

    # Количество дней (для типа DAYS)
    days: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Количество дней для продления",
    )

    # Лимиты использования
    usage_limit: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Общий лимит использований",
    )

    usage_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Количество использований",
    )

    usage_limit_per_user: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Лимит использований на пользователя",
    )

    # Статус купона
    status: Mapped[CouponStatus] = mapped_column(
        String(20),
        nullable=False,
        default=CouponStatus.ACTIVE,
        index=True,
        comment="Статус купона",
    )

    # Флаг полного использования
    is_used: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Полностью использован",
    )

    # Срок действия купона (дата начала)
    valid_from: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Начало действия купона",
    )
    # Окончание действия купона (дата окончания)
    valid_until: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        index=True,
        comment="Окончание действия купона",
    )

    # Ограничения на сумму заказа
    min_amount: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Минимальная сумма заказа",
    )
    # Ограничения на скидку
    max_discount: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Максимальная скидка (для процентных купонов)",
    )

    # Связь с тарифами (JSON массив ID тарифов)
    allowed_tariff_ids: Mapped[Optional[List[int]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Разрешенные тарифы (null = все)",
    )

    # Связь с группами тарифов
    allowed_tariff_groups: Mapped[Optional[List[str]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Разрешенные группы тарифов",
    )

    # Описание купона
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Описание купона",
    )

    # Создатель купона
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="ID создателя купона",
    )

    # Партнерская информация
    partner_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="ID партнера (для партнерских купонов)",
    )
    # Комиссия партнера в процентах (для партнерских купонов)
    partner_commission: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Комиссия партнера в процентах",
    )

    # Метаданные купона
    coupon_metadata: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Дополнительные данные",
    )

    # Флаг публичности
    is_public: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Публичный купон",
    )

    # Связи
    usages: Mapped[List["CouponUsage"]] = relationship(
        "CouponUsage",
        back_populates="coupon",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def __repr__(self) -> str:
        return (
            f"<Coupon(код={self.code}, тип={self.coupon_type}, "
            f"сумма={self.amount}, usage={self.usage_count}/{self.usage_limit})>"
        )

    @property
    def is_active(self) -> bool:
        """Проверка активности купона"""
        if self.status != CouponStatus.ACTIVE:
            return False

        now = datetime.now()

        # Проверка срока действия
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_until and now > self.valid_until:
            return False

        # Проверка лимита использований
        if self.usage_count >= self.usage_limit:
            return False

        return True

    @property
    def is_expired(self) -> bool:
        """Проверка истечения срока"""
        if self.valid_until:
            return datetime.now() > self.valid_until
        return False

    @property
    def is_depleted(self) -> bool:
        """Проверка исчерпания лимита"""
        return self.usage_count >= self.usage_limit

    @property
    def remaining_uses(self) -> int:
        """Оставшиеся использования"""
        return max(0, self.usage_limit - self.usage_count)

    def calculate_discount(self, base_amount: int) -> int:
        """
        Расчет скидки
        :param base_amount: Базовая сумма.
        :return: Сумма скидки.
        """
        if self.coupon_type == CouponType.FIXED_AMOUNT:
            return min(self.amount, base_amount)
        elif self.coupon_type == CouponType.PERCENTAGE:
            discount = int(base_amount * self.amount / 100)
            if self.max_discount:
                discount = min(discount, self.max_discount)
            return discount
        return 0

    def is_valid_for_tariff(
        self, tariff_id: int, tariff_group: Optional[str] = None
    ) -> bool:
        """
        Проверка применимости к тарифу
        :param tariff_id: ID тарифа
        :param tariff_group: Группа тарифа
        :return: True если применим
        """
        # Если нет ограничений - применим ко всем
        if not self.allowed_tariff_ids and not self.allowed_tariff_groups:
            return True

        # Проверка по ID тарифа
        if self.allowed_tariff_ids and tariff_id in self.allowed_tariff_ids:
            return True

        # Проверка по группе тарифа
        if (
            self.allowed_tariff_groups
            and tariff_group
            and tariff_group in self.allowed_tariff_groups
        ):
            return True

        return False


class CouponUsage(BaseModelABC):
    """
    Модель использования купона
    """

    # Добавляем уникальное ограничение по купону и пользователю (для предотвращения повторного использования)
    __table_args__ = (UniqueConstraint("coupon_id", "user_id", name="uq_coupon_user"),)

    # ID купона
    coupon_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("coupons.id", ondelete="CASCADE"),
        primary_key=True,
        comment="ID купона",
    )

    # ID пользователя
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        comment="ID пользователя",
    )

    # Время использования
    used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
        server_default=func.now(),  # pylint: disable=E1102
        comment="Время использования",
    )

    # ID платежа (если связано с платежом)
    payment_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("payments.id", ondelete="SET NULL"),
        nullable=True,
        comment="ID связанного платежа",
    )

    # Примененная скидка
    discount_amount: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Примененная скидка",
    )

    # Оригинальная сумма
    original_amount: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Оригинальная сумма до скидки",
    )

    # ID тарифа
    tariff_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("tariffs.id", ondelete="SET NULL"),
        nullable=True,
        comment="ID тарифа при использовании",
    )

    # Метаданные использования
    coupon_usage_metadata: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Дополнительные данные использования купона",
    )

    # IP адрес при использовании
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
        comment="IP адрес при использовании",
    )

    # Связи
    coupon: Mapped["Coupon"] = relationship(
        "Coupon",
        back_populates="usages",
        lazy="joined",
    )

    def __repr__(self) -> str:
        return (
            f"<Использование купона(coupon_id={self.coupon_id}, user_id={self.user_id}, "
            f"used_at={self.used_at})>"
        )

    @property
    def days_since_use(self) -> int:
        """Дней с момента использования"""
        return (datetime.now() - self.used_at).days
