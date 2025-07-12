from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Integer,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base_abc import BaseExtendedModelABC, BaseModelABC


class ManualBan(BaseExtendedModelABC):
    """
    Модель ручной блокировки пользователя администратором
    """

    __table_args__ = (
        UniqueConstraint("telegram_id", name="uq_manual_ban_telegram_id"),
    )

    # ID заблокированного пользователя
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
        comment="ID заблокированного пользователя в Telegram",
    )

    # Причина блокировки
    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Причина блокировки",
    )

    # ID администратора, который заблокировал
    banned_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="SET NULL"),
        nullable=False,
        index=True,
        comment="ID администратора, выдавшего бан",
    )

    # Дата окончания блокировки (NULL = перманентная)
    until: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        index=True,
        comment="Дата и время окончания блокировки",
    )

    # Флаг активности бана
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
        comment="Активен ли бан",
    )

    # Дата разблокировки
    unbanned_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Дата и время разблокировки",
    )

    # ID администратора, который разблокировал
    unbanned_by: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="SET NULL"),
        nullable=True,
        comment="ID администратора, снявшего бан",
    )

    # Причина разблокировки
    unban_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Причина разблокировки",
    )

    # Категория нарушения
    violation_category: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        index=True,
        comment="Категория нарушения",
    )

    # Количество предупреждений до бана
    warnings_count: Mapped[Optional[int]] = mapped_column(
        Integer,
        default=0,
        nullable=True,
        comment="Количество предупреждений до бана",
    )

    # IP адрес при бане (для анализа)
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
        comment="IP адрес пользователя при бане",
    )

    # Связи
    banned_user = relationship(
        "User",
        foreign_keys=[telegram_id],
        back_populates="manual_bans",
    )
    admin_who_banned = relationship(
        "User",
        foreign_keys=[banned_by],
        back_populates="issued_bans",
    )
    admin_who_unbanned = relationship(
        "User",
        foreign_keys=[unbanned_by],
        back_populates="removed_bans",
    )

    def __repr__(self) -> str:
        return (
            f"<Ручной бан(telegram_id={self.telegram_id}, reason='{self.reason[:50]}...', "
            f"active={self.is_active}, until={self.until})>"
        )

    @property
    def is_expired(self) -> bool:
        """Проверка истечения срока бана"""
        if not self.until:
            return False  # Перманентный бан
        return datetime.now() > self.until

    @property
    def is_permanent(self) -> bool:
        """Проверка на перманентный бан"""
        return self.until is None

    @property
    def remaining_days(self) -> Optional[int]:
        """Оставшиеся дни бана"""
        if not self.until or self.is_expired:
            return 0
        delta = self.until - datetime.now()
        return max(0, delta.days)

    @property
    def remaining_hours(self) -> Optional[float]:
        """Оставшиеся часы бана"""
        if not self.until or self.is_expired:
            return 0.0
        delta = self.until - datetime.now()
        return max(0, delta.total_seconds() / 3600)

    def unban(self, admin_id: int, reason: str) -> None:
        """
        Разблокировка пользователя
        :param admin_id: ID администратора
        :param reason: Причина разблокировки
        """
        self.is_active = False
        self.unbanned_at = datetime.now()
        self.unbanned_by = admin_id
        self.unban_reason = reason


class BlockedUser(BaseModelABC):
    """
    Модель пользователя, заблокировавшего бота

    Простая модель для отслеживания пользователей,
    которые заблокировали бота в Telegram
    """

    # ID пользователя
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
        comment="ID пользователя, заблокировавшего бота",
    )

    # Дата блокировки
    blocked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
        server_default=func.now(),
        comment="Дата и время блокировки бота",
    )

    # Флаг активности (разблокировал ли пользователь бота)
    is_blocked: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
        comment="Заблокирован ли бот в данный момент",
    )

    # Дата разблокировки
    unblocked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Дата и время разблокировки бота",
    )

    # Количество блокировок (для статистики)
    block_count: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
        comment="Количество блокировок бота",
    )

    # Последняя известная активность перед блокировкой
    last_activity_before_block: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Последняя активность перед блокировкой",
    )

    # Связи
    user = relationship("User", back_populates="bot_blocks")

    def __repr__(self) -> str:
        return (
            f"<Заблокировавший бота(telegram_id={self.telegram_id}, "
            f"is_blocked={self.is_blocked}, count={self.block_count})>"
        )

    @property
    def days_since_block(self) -> int:
        """Дней с момента блокировки"""
        base_time = self.unblocked_at if not self.is_blocked else datetime.now()
        delta = base_time - self.blocked_at
        return delta.days

    def mark_unblocked(self) -> None:
        """Отметить как разблокированного"""
        self.is_blocked = False
        self.unblocked_at = datetime.now()

    def mark_blocked_again(self) -> None:
        """Отметить как заблокированного снова"""
        self.is_blocked = True
        self.blocked_at = datetime.now()
        self.unblocked_at = None
        self.block_count += 1
