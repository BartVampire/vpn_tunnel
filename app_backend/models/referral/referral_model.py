from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base_abc import BaseExtendedModelABC


class Referral(BaseExtendedModelABC):
    """
    Модель реферальной связи между пользователями
    """

    __table_args__ = (UniqueConstraint("referred_tg_id", name="uq_referral_referred"),)

    # ID приглашенного пользователя (реферала)
    referred_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        primary_key=True,
        comment="ID приглашенного пользователя",
    )

    # ID пригласившего пользователя (реферера)
    referrer_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        primary_key=True,
        comment="ID пригласившего пользователя",
    )

    # Флаг выдачи награды
    reward_issued: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True,
        comment="Выдана ли награда",
    )

    # Дата выдачи награды
    reward_issued_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Время выдачи награды",
    )

    # Сумма бонуса реферера
    referrer_bonus: Mapped[Optional[float]] = mapped_column(
        Integer,
        nullable=True,
        comment="Сумма бонуса реферера",
    )

    # Уровень в реферальной системе
    level: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Уровень в реферальной системе",
    )

    # Источник привлечения
    source: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Источник привлечения (например, telegram_bot)",
    )

    # Реферальный код/ссылка
    referral_code: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        index=True,
        comment="Использованный реферальный код",
    )

    # IP адрес при регистрации
    registration_ip: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
        comment="IP адрес при регистрации реферала",
    )

    # Метаданные
    referral_metadata: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Дополнительные данные",
    )

    # Связи
    referred_user = relationship(
        "User",
        foreign_keys=[referred_tg_id],
        back_populates="referral_as_referred",
    )
    referrer_user = relationship(
        "User",
        foreign_keys=[referrer_tg_id],
        back_populates="referrals_as_referrer",
    )

    def __repr__(self) -> str:
        return (
            f"<Реферальная связь(referred={self.referred_tg_id}, referrer={self.referrer_tg_id}, "
            f"reward_issued={self.reward_issued}, level={self.level})>"
        )

    @property
    def days_since_registration(self) -> int:
        """Дней с момента регистрации реферала"""
        return (datetime.now() - self.created_at).days

    @property
    def days_until_reward(self) -> Optional[int]:
        """Дней до выдачи награды (если есть условие)"""
        if self.reward_issued:
            return None
        # Можно добавить логику расчета на основе условий
        return None

    def calculate_bonus(self, payment_amount: float, bonus_percentage: float) -> float:
        """
        Расчет бонуса реферера
        :param payment_amount: Сумма платежа реферала
        :param bonus_percentage: Процент бонуса
        :return: Сумма бонуса
        """
        return round(payment_amount * bonus_percentage, 2)
