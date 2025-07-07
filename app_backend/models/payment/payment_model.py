from enum import Enum
from typing import Optional

from sqlalchemy import (
    DECIMAL,
    JSON,
    BigInteger,
    Boolean,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base_abc import BaseExtendedModelABC


class PaymentStatus(str, Enum):
    """Статусы платежа"""

    PENDING = "pending"  # Ожидает обработки
    SUCCESS = "success"  # Успешно завершен
    FAILED = "failed"  # Неудачная попытка
    CANCELLED = "cancelled"  # Отменен пользователем
    REFUNDED = "refunded"  # Возврат средств
    EXPIRED = "expired"  # Истек срок оплаты


class PaymentSystem(str, Enum):
    """Платежные системы"""

    YOOKASSA = "yookassa"  # ЮKassa (Яндекс.Касса)
    STRIPE = "stripe"  # Stripe (платежи через Stripe)
    PAYPAL = "paypal"  # PayPal (платежи через PayPal)
    QIWI = "qiwi"  # QIWI Wallet (платежи через QIWI Wallet)
    CLOUDPAYMENTS = "cloudpayments"  # CloudPayments (платежи через CloudPayments)
    ROBOKASSA = "robokassa"  # Robokassa (платежи через Robokassa)
    UNITPAY = "unitpay"  # UnitPay (платежи через UnitPay)
    TINKOFF = "tinkoff"  # Тинькофф (платежи через Тинькофф)
    SBERBANK_PAY = "sberbank_pay"  # Сбербанк Пей (платежи через Сбербанк Пей)э
    COINBASE_COMMERCE = "coinbase_commerce"  # Coinbase Commerce
    BINANCE_PAY = "binancepay"  # Binance Pay
    CRYPTOBOT = "cryptobot"  # Крипто платежи через бота
    TG_PAYMENTS = "telegram_pay"  # Платежи через Telegram Payments
    STARS = "stars"  # Telegram Stars
    COUPON = "coupon"  # Купон/промокод
    REFERRAL = "referral"  # Реферальная программа
    ADMIN = "admin"  # Ручное начисление администратором
    TEST = "test"  # Тестовый платеж
    OTHER = "other"  # Другое


class Payment(BaseExtendedModelABC):
    """
    Модель платежа
    """

    # ID пользователя в Telegram
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="ID пользователя в Telegram",
    )

    # Сумма платежа
    amount: Mapped[float] = mapped_column(
        DECIMAL(10, 2),
        nullable=False,
        comment="Сумма платежа",
    )

    # Валюта платежа (по умолчанию RUB)
    currency: Mapped[str] = mapped_column(
        String(6),
        nullable=False,
        default="RUB",
        comment="Валюта платежа (ISO 4217)",
    )

    # Платежная система
    payment_system: Mapped[PaymentSystem] = mapped_column(
        String(50),
        nullable=False,
        comment="Платежная система",
    )

    # Статус платежа
    status: Mapped[PaymentStatus] = mapped_column(
        String(20),
        nullable=False,
        default=PaymentStatus.PENDING,
        index=True,
        comment="Статус платежа",
    )

    # ID платежа во внешней системе
    external_payment_id: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        unique=True,
        index=True,
        comment="ID платежа во внешней платежной системе",
    )

    # ID тарифа (если платеж за тариф)
    tariff_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("tariffs.id", ondelete="SET NULL"),
        nullable=True,
        comment="ID тарифа",
    )

    # Описание платежа
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Описание платежа",
    )

    # Метаданные платежа (дополнительная информация в JSON)
    payment_metadata: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Дополнительные данные платежа",
    )

    # IP адрес плательщика
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),  # Поддержка IPv6
        nullable=True,
        comment="IP адрес плательщика",
    )

    # Флаг тестового платежа
    is_test: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Тестовый платеж",
    )

    # Связи моделей с платежами
    user = relationship("User", back_populates="payments", lazy="joined")
    tariff = relationship("Tariff", back_populates="payments", lazy="joined")

    @property
    def is_successful(self) -> bool:
        """Проверка успешности платежа"""
        return self.status == PaymentStatus.SUCCESS

    @property
    def is_pending(self) -> bool:
        """Проверка находится ли платеж в обработке"""
        return self.status == PaymentStatus.PENDING

    @property
    def can_be_refunded(self) -> bool:
        """Проверка возможности возврата"""
        return self.status == PaymentStatus.SUCCESS and self.payment_system not in [
            PaymentSystem.COUPON,
            PaymentSystem.REFERRAL,
            PaymentSystem.ADMIN,
        ]
