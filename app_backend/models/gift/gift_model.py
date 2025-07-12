from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base_abc import BaseExtendedModelABC


class Gift(BaseExtendedModelABC):
    """
    Модель подарка VPN доступа
    """

    __table_args__ = (UniqueConstraint("gift_id", name="uq_gift_id"),)

    # Уникальный ID подарка
    gift_id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
        nullable=False,
        comment="Уникальный идентификатор подарка",
    )

    # ID отправителя подарка
    sender_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="ID отправителя в Telegram",
    )

    # ID получателя подарка (NULL пока не активирован)
    recipient_tg_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="ID получателя в Telegram",
    )

    # Количество месяцев подписки
    selected_months: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Количество месяцев подписки",
    )

    # Срок действия подарочной ссылки
    expiry_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
        index=True,
        comment="Срок действия подарочной ссылки",
    )

    # Ссылка на подарок
    gift_link: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        comment="Уникальная ссылка на подарок",
    )

    # Флаг использования
    is_used: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True,
        comment="Использован ли подарок",
    )

    # Дата использования
    used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Дата и время активации подарка",
    )

    # ID тарифа (опционально)
    tariff_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("tariffs.id", ondelete="SET NULL"),
        nullable=True,
        comment="ID тарифа",
    )

    # Сумма подарка (для статистики)
    amount: Mapped[Optional[float]] = mapped_column(
        Integer,
        nullable=True,
        comment="Стоимость подарка",
    )

    # Промокод (если был использован при создании)
    promo_code: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Использованный промокод",
    )

    # Дополнительные данные
    gift_metadata: Mapped[Optional[dict]] = mapped_column(
        Text,
        nullable=True,
        comment="Дополнительные данные в JSON",
    )

    # Связи
    sender = relationship(
        "User",
        foreign_keys=[sender_tg_id],
        back_populates="sent_gifts",
    )
    recipient = relationship(
        "User",
        foreign_keys=[recipient_tg_id],
        back_populates="received_gifts",
    )
    tariff = relationship("Tariff", back_populates="gifts")

    def __repr__(self) -> str:
        return (
            f"<Подарок(id={self.gift_id}, sender={self.sender_tg_id}, "
            f"recipient={self.recipient_tg_id}, used={self.is_used})>"
        )

    @property
    def is_expired(self) -> bool:
        """Проверка истечения срока действия"""
        return datetime.now() > self.expiry_time

    @property
    def is_valid(self) -> bool:
        """Проверка валидности подарка"""
        return not self.is_used and not self.is_expired

    @property
    def days_until_expiry(self) -> int:
        """Дней до истечения срока"""
        if self.is_expired:
            return 0
        delta = self.expiry_time - datetime.now()
        return delta.days

    @property
    def hours_until_expiry(self) -> float:
        """Часов до истечения срока"""
        if self.is_expired:
            return 0.0
        delta = self.expiry_time - datetime.now()
        return delta.total_seconds() / 3600

    def activate(self, recipient_tg_id: int) -> None:
        """
        Активация подарка
        :param recipient_tg_id: ID получателя
        """
        if not self.is_valid:
            raise ValueError("Подарок недействителен или уже использован")

        self.recipient_tg_id = recipient_tg_id
        self.is_used = True
        self.used_at = datetime.now()
