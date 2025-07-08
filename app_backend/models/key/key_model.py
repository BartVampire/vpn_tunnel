from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    ForeignKey,
    Integer,
    String,
    Text,
    DateTime,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base_abc import BaseExtendedModelABC


class KeyStatus(str, Enum):
    """Статусы VPN ключа"""

    ACTIVE = "active"  # Активный ключ
    EXPIRED = "expired"  # Истекший
    FROZEN = "frozen"  # Заморожен пользователем
    DISABLED = "disabled"  # Отключен администратором
    PENDING = "pending"  # Ожидает активации
    TRIAL = "trial"  # Пробный период
    GRACE_PERIOD = "grace_period"  # Льготный период перед блокировкой
    SUSPENDED = "suspended"  # Приостановлен системой
    REVOKED = "revoked"  # Отозван/аннулирован
    COMPROMISED = "compromised"  # Скомпрометирован
    PENDING_DELETE = "pending_delete"  # Запланированное удаление
    ERROR = "error"  # Неисправен


class KeyType(str, Enum):
    """Типы VPN ключей"""

    VLESS = "vless"  # VLESS-XTLS
    VMESS = "vmess"  # VMESS-XTLS
    TROJAN = "trojan"  # Trojan-XTLS
    SHADOWSOCKS = "shadowsocks"  # Shadowsocks-XTLS
    WIREGUARD = "wireguard"  # WireGuard
    REALITY = "reality"  # VLESS-Reality/XTLS
    HYSTERIA = "hysteria"  # QUIC-based UDP transport
    NAIVE = "naive"  # NaiveProxy (HTTP/2)

    OPENVPN = "openvpn"
    IKEV2 = "ikev2"  # IKEv2 + IPsec
    L2TP = "l2tp"  # L2TP
    SSTP = "sstp"  # SSTP

    # Прокси-транспорты
    SOCKS5 = "socks5"  # SOCKS5


class Key(BaseExtendedModelABC):
    """
    Модель VPN ключа
    """

    # ID пользователя в Telegram
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        unique=False,
        nullable=False,
        index=True,
        comment="ID пользователя в Telegram",
    )
    # Email для идентификации ключа
    email: Mapped[Optional[str]] = mapped_column(
        String(255),
        unique=False,
        nullable=True,
        index=True,
        comment="Email для идентификации ключа",
    )

    # Псевдоним ключа (пользовательское название)
    alias: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Пользовательское название ключа",
    )

    # Время истечения
    expiry_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        index=True,
        nullable=False,
        comment="Время истечения ключа",
    )

    # Последняя активность
    last_activity: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Последняя активность",
    )

    # Конфигурация ключа
    key: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Полная конфигурация ключа (vless://...)",
    )

    # Тип ключа
    key_type: Mapped[KeyType] = mapped_column(
        String(25),
        nullable=False,
        default=KeyType.VLESS,
        comment="Тип VPN протокола",
    )

    # ID сервера
    server_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        comment="ID или имя сервера",
    )

    # Ссылка для Remnawave (если используется)
    remnawave_link: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Ссылка для подключения через Remnawave",
    )

    # ID тарифа
    tariff_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("tariffs.id", ondelete="SET NULL"),
        nullable=True,
        comment="ID тарифа",
    )

    # Статус ключа
    status: Mapped[KeyStatus] = mapped_column(
        String(25),
        nullable=False,
        default=KeyStatus.ACTIVE,
        index=True,
        comment="Статус ключа",
    )

    # Флаг заморозки
    is_frozen: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Заморожен ли ключ пользователем",
    )

    # Время заморозки (для расчета продления)
    frozen_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Время заморозки",
    )

    # Флаги уведомлений
    notified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Отправлено ли уведомление об истечении",
    )

    notified_24h: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Отправлено ли уведомление за 24 часа",
    )

    # Статистика использования
    total_upload: Mapped[int] = mapped_column(
        BigInteger,
        default=0,
        nullable=False,
        comment="Общий объем загруженных данных (байты)",
    )

    total_download: Mapped[int] = mapped_column(
        BigInteger,
        default=0,
        nullable=False,
        comment="Общий объем скачанных данных (байты)",
    )

    # Дополнительные данные
    key_metadata: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Дополнительные данные ключа",
    )

    # IP адрес при создании
    created_ip: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
        comment="IP адрес при создании ключа",
    )

    # Связи
    user = relationship("User", back_populates="keys", lazy="joined")
    tariff = relationship("Tariff", back_populates="keys", lazy="joined")

    def __repr__(self) -> str:
        return (
            f"<Key(TelegramID={self.telegram_id}, email={self.email}, "
            f"status={self.status}, server={self.server_id})>"
        )

    @property
    def is_active(self) -> bool:
        """Проверка активности ключа"""
        if self.status != KeyStatus.ACTIVE:
            return False
        return self.expiry_time > datetime.now(tz=timezone.utc)

    @property
    def is_expired(self) -> bool:
        """Проверка истечения срока"""
        return self.expiry_time <= datetime.now(tz=timezone.utc)

    @property
    def days_left(self) -> int:
        """Количество дней до истечения"""
        if self.is_expired:
            return 0
        delta: timedelta = self.expiry_time - datetime.now(tz=timezone.utc)
        return max(0, delta.days)

    @property
    def hours_left(self) -> int:
        """Количество часов до истечения"""
        if self.is_expired:
            return 0
        delta: timedelta = self.expiry_time - datetime.now(tz=timezone.utc)
        return max(0, int(delta.total_seconds() // 3600))

    @property
    def total_traffic_gb(self) -> float:
        """Общий трафик в ГБ"""
        total = self.total_upload + self.total_download
        return round(total / (1024**3), 2)

    def freeze(self) -> None:
        """Заморозить ключ"""
        now = datetime.now(tz=timezone.utc)
        self.is_frozen = True
        self.frozen_at = now
        self.status = KeyStatus.FROZEN

    def unfreeze(self, additional_days: int = 0) -> None:
        """
        Разморозить ключ
        :param additional_days: Дополнительные дни к сроку действия
        """
        now = datetime.now(timezone.utc)

        if self.is_frozen and self.frozen_at:
            frozen_duration: timedelta = now - self.frozen_at
            self.expiry_time += frozen_duration

        if additional_days > 0:
            self.expiry_time += timedelta(days=additional_days)

        self.is_frozen = False
        self.frozen_at = None
        self.status = KeyStatus.ACTIVE if not self.is_expired else KeyStatus.EXPIRED

    def update_traffic(self, upload: int, download: int) -> None:
        """Добавить свежие показатели трафика и зафиксировать активность."""
        self.total_upload += upload
        self.total_download += download
        self.last_activity = datetime.now(timezone.utc)
