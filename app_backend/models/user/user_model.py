import uuid as uuid_pkg
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from models.base_abc import BaseSoftDeleteModelABC
from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models import Key, Notification, Payment, RefreshToken, TrackingSource


class User(BaseSoftDeleteModelABC):
    """
    Модель пользователя телеграм бота
    """

    uuid: Mapped[uuid_pkg.UUID] = mapped_column(
        default=uuid_pkg.uuid4,
        primary_key=False,
        unique=True,
        comment="Уникальный идентификатор пользователя",
    )
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        unique=True,
        nullable=False,
        index=True,
        comment="ID пользователя в Telegram",
    )
    username: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
        comment="Имя пользователя (ник @username)",
    )
    last_name: Mapped[Optional[str]] = mapped_column(
        String, nullable=True, comment="Фамилия"
    )
    first_name: Mapped[Optional[str]] = mapped_column(
        String, nullable=True, comment="Имя"
    )
    language_code: Mapped[Optional[str]] = mapped_column(
        String(32), nullable=True, comment="Код языка"
    )
    is_bot: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="Является ботом"
    )
    is_superuser: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="Является ли админом"
    )
    is_moderator: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="Является ли модератором"
    )
    balance: Mapped[float] = mapped_column(Float, default=0.0, comment="Баланс")
    trial: Mapped[int] = mapped_column(
        Integer, default=0, comment="Использованные пробные дни"
    )
    phone_number: Mapped[str] = mapped_column(
        String(25), nullable=True, unique=True, index=True, comment="Номер телефона"
    )
    last_activity_at: Mapped[Optional[datetime]] = mapped_column(
        nullable=True, comment="Время последней активности"
    )
    total_spent: Mapped[float] = mapped_column(
        Float, default=0.0, comment="Общая потраченная сумма", server_default="0.0"
    )

    source_code: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("tracking_sources.code"), comment="Источник трафика (код)"
    )

    # Связи
    tracking_source: Mapped[Optional["TrackingSource"]] = relationship(
        "TrackingSource",
        back_populates="users",
        foreign_keys=[source_code],
        primaryjoin="User.source_code == TrackingSource.code",
        viewonly=True,
    )
    payments: Mapped[List["Payment"]] = relationship(
        "Payment",
        back_populates="user",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    keys: Mapped[List["Key"]] = relationship(
        "Key",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[List["Notification"]] = relationship(
        argument="Notification", back_populates="user", cascade="all, delete-orphan"
    )
    # ← этот пользователь - «приглашённый»
    referral_as_referred = relationship(
        "Referral",
        uselist=False,  # один-к-одному
        foreign_keys="[Referral.referred_tg_id]",
        back_populates="referred_user",
    )

    # ← этот пользователь - «реферер», у него может быть много приглашённых
    referrals_as_referrer = relationship(
        "Referral",
        foreign_keys="[Referral.referrer_tg_id]",
        back_populates="referrer_user",
    )

    manual_bans = relationship(
        "ManualBan",
        foreign_keys="ManualBan.telegram_id",
        back_populates="banned_user",
    )
    issued_bans = relationship(
        "ManualBan",
        foreign_keys="ManualBan.banned_by",
        back_populates="admin_who_banned",
    )
    removed_bans = relationship(
        "ManualBan",
        foreign_keys="ManualBan.unbanned_by",
        back_populates="admin_who_unbanned",
    )
    bot_blocks = relationship(
        "BlockedUser",
        foreign_keys="BlockedUser.telegram_id",
        back_populates="user",
    )
    sent_gifts = relationship(
        "Gift",
        foreign_keys="Gift.sender_tg_id",
        back_populates="sender",
        cascade="all, delete-orphan",
    )
    received_gifts = relationship(
        "Gift",
        foreign_keys="Gift.recipient_tg_id",
        back_populates="recipient",
        cascade="all, delete-orphan",
    )
    refresh_tokens: Mapped[List["RefreshToken"]] = relationship(
        "RefreshToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"Пользователь(telegram_id={self.telegram_id}, username={self.username})"
