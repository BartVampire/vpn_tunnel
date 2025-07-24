from datetime import datetime
from typing import TYPE_CHECKING

from models import BaseExtendedModelABC
from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models import User


class RefreshToken(BaseExtendedModelABC):
    """
    Модель для хранения refresh токенов пользователей
    """

    # ID пользователя в Telegram
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="ID пользователя в Telegram",
    )

    # Сам refresh токен (хранится в зашифрованном виде)
    token: Mapped[str] = mapped_column(
        Text, nullable=False, unique=True, index=True, comment="Refresh токен"
    )

    # Fingerprint устройства/браузера для дополнительной безопасности
    device_fingerprint: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="Отпечаток устройства"
    )

    # IP адрес при создании токена
    ip_address: Mapped[str | None] = mapped_column(
        String(45), nullable=True, comment="IP адрес"  # IPv6 max length
    )

    # User agent
    user_agent: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="User Agent"
    )

    # Время истечения токена
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
        index=True,
        comment="Время истечения токена",
    )

    # Время последнего использования
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Время последнего использования",
    )

    # Связь с пользователем
    user: Mapped["User"] = relationship(
        "User",
        back_populates="refresh_tokens",
        foreign_keys=[telegram_id],
        primaryjoin="RefreshToken.telegram_id == User.telegram_id",
    )

    def is_expired(self) -> bool:
        """Проверка истечения токена"""
        return datetime.now() > self.expires_at

    def update_last_used(self) -> None:
        """Обновление времени последнего использования"""
        self.last_used_at = datetime.now()

    def __repr__(self):
        return f"RefreshToken(telegram_id={self.telegram_id}, expires_at={self.expires_at})"
