from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Integer,
    String,
    Text,
    UniqueConstraint,
    BigInteger,
    DateTime,
)
from sqlalchemy.orm import Mapped, mapped_column

from models.base_abc import BaseExtendedModelABC

if TYPE_CHECKING:
    from models.key import Key


class PanelType(str, Enum):
    """Типы панелей управления VPN"""

    XRAY = "xray"  # Xray
    V2RAY = "v2ray"  # V2ray
    SHADOWSOCKS = "shadowsocks"  # Shadowsocks
    WIREGUARD = "wireguard"  # Wireguard
    OPENVPN = "openvpn"  # OpenVPN
    OUTLINE = "outline"  # Outline
    CUSTOM = "custom"  # Другое
    THREE_X_UI = "3x-ui"  # Web-панель 3X-UI
    REMNAWAVE = "remnawave"  # Remnawave Panel
    NEKORAY = "nekoray"  # sing-box GUI
    HYSTERIA = "hysteria"  # Hysteria Panel/CLI
    NAIVEPROXY = "naiveproxy"  # NaïveProxy Manager
    STASH = "stash"  # Stash (Clash-premium client)


class ServerStatus(str, Enum):
    """Статусы сервера"""

    ONLINE = "online"  # Доступен
    OFFLINE = "offline"  # Недоступен
    MAINTENANCE = "maintenance"  # На обслуживании
    OVERLOADED = "overloaded"  # Перегружен
    RESTRICTED = "restricted"  # Ограничен (например, заблокирован)
    DEGRADED = "degraded"  # Частичная деградация
    UPDATING = "updating"  # Идёт обновление ПО
    REBOOTING = "rebooting"  # Перезагрузка


class ServerRegion(str, Enum):
    """Регионы серверов"""

    EUROPE = "europe"  # Европа
    ASIA = "asia"  # Азия
    NORTH_AMERICA = "north_america"  # Северная Америка
    SOUTH_AMERICA = "south_america"  # Южная Америка
    AMERICA = "america"  # Америка
    OCEANIA = "oceania"
    AFRICA = "africa"  # Африка
    RUSSIA = "russia"  # Россия
    CIS = "cis"  # СНГ


class Server(BaseExtendedModelABC):
    """
    Модель VPN сервера
    """

    # Уникальное имя сервера и его кластера
    __table_args__ = (
        UniqueConstraint("cluster_name", "server_name", name="uq_server_cluster_name"),
    )

    # Название кластера (группа серверов)
    cluster_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Название кластера серверов",
    )

    # Уникальное имя сервера
    server_name: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
        comment="Уникальное имя сервера",
    )

    # API настройки
    api_url: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="URL API панели управления",
    )

    # URL для подписок
    subscription_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="URL для генерации подписок",
    )

    # ID входящего подключения
    inbound_id: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="ID входящего подключения в панели",
    )

    # Тип панели управления
    panel_type: Mapped[PanelType] = mapped_column(
        String(50),
        nullable=False,
        default=PanelType.XRAY,
        comment="Тип панели управления",
    )

    # Максимальное количество ключей
    max_keys: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1000,
        comment="Максимальное количество ключей",
    )

    # Текущее количество активных ключей
    active_keys_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Текущее количество активных ключей",
    )

    # Группа тарифов
    tariff_group: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True,
        comment="Группа тарифов для сервера",
    )

    # Статус сервера
    status: Mapped[ServerStatus] = mapped_column(
        String(20),
        nullable=False,
        default=ServerStatus.ONLINE,
        index=True,
        comment="Текущий статус сервера",
    )

    # Включен ли сервер
    enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
        comment="Включен ли сервер",
    )

    # Регион сервера
    region: Mapped[ServerRegion] = mapped_column(
        String(20),
        nullable=False,
        default=ServerRegion.EUROPE,
        index=True,
        comment="Регион расположения сервера",
    )

    # Страна (ISO код)
    country_code: Mapped[Optional[str]] = mapped_column(
        String(5),
        nullable=True,
        comment="Код страны ISO 3166-1 alpha-2",
    )

    # Город
    city: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Город расположения сервера",
    )

    # IP адрес сервера
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
        comment="IP адрес сервера",
    )

    # Порт для подключения
    port: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Порт для подключения",
    )

    # Приоритет (для балансировки)
    priority: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=100,
        comment="Приоритет сервера (больше = выше)",
    )

    # Загрузка сервера (0-100%)
    load_percent: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Текущая загрузка сервера в процентах",
    )

    # Пинг до сервера (мс)
    ping_ms: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Средний пинг до сервера в миллисекундах",
    )

    # Скорость сервера (Мбит/с)
    speed_mbps: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Скорость подключения в Мбит/с",
    )

    # Описание сервера
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Описание сервера",
    )

    # Метаданные (дополнительная конфигурация)
    server_metadata: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Дополнительные настройки сервера",
    )

    # Учетные данные для API
    api_credentials: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Зашифрованные учетные данные для API",
    )

    # Теги сервера
    tags: Mapped[Optional[List[str]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Теги сервера для фильтрации",
    )

    # Последняя проверка здоровья
    last_health_check: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Время последней проверки",
    )

    # Время последнего сбоя
    last_failure: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Время последнего сбоя",
    )

    # Счетчик сбоев
    failure_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Количество последовательных сбоев",
    )

    # Поддерживаемые протоколы
    supported_protocols: Mapped[Optional[List[str]]] = mapped_column(
        JSON,
        nullable=True,
        default=list,
        comment="Список поддерживаемых протоколов",
    )

    # Флаг премиум сервера
    is_premium: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Премиум сервер",
    )

    # Минимальный уровень пользователя
    min_user_level: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Минимальный уровень пользователя для доступа",
    )

    def __repr__(self) -> str:
        return (
            f"<Server(Имя={self.server_name}, Кластер={self.cluster_name}, "
            f"Статус={self.status}, Загрузка={self.load_percent}%)>"
        )

    @property
    def is_available(self) -> bool:
        """Доступен ли сервер для новых подключений"""
        return (
            self.enabled
            and self.status == ServerStatus.ONLINE
            and self.active_keys_count < self.max_keys
            and self.load_percent < 90
        )

    @property
    def is_overloaded(self) -> bool:
        """Перегружен ли сервер"""
        return self.load_percent >= 80 or self.active_keys_count >= self.max_keys * 0.9

    @property
    def available_slots(self) -> int:
        """Количество доступных слотов"""
        return max(0, self.max_keys - self.active_keys_count)

    @property
    def location_display(self) -> str:
        """Отображаемое местоположение"""
        parts = []
        if self.city:
            parts.append(self.city)
        if self.country_code:
            parts.append(self.country_code.upper())
        return ", ".join(parts) if parts else self.cluster_name

    def update_health_status(
        self, is_healthy: bool, ping: Optional[int] = None
    ) -> None:
        """
        Обновить статус здоровья сервера
        :param is_healthy: Здоров ли сервер
        :param ping: Пинг в миллисекундах
        """
        from datetime import datetime

        current_time = datetime.now()
        self.last_health_check = current_time

        if is_healthy:
            self.status = ServerStatus.ONLINE
            self.failure_count = 0
            if ping:
                self.ping_ms = ping
        else:
            self.failure_count += 1
            self.last_failure = current_time

            # После 3 неудачных проверок помечаем как offline
            if self.failure_count >= 3:
                self.status = ServerStatus.OFFLINE

    def calculate_priority_score(self) -> float:
        """
        Рассчитать приоритетный балл для выбора сервера
        :return: Балл приоритета (больше = лучше)
        """
        score = float(self.priority)

        # Учитываем загрузку
        score *= (100 - self.load_percent) / 100

        # Учитываем количество свободных слотов
        if self.max_keys > 0:
            score *= self.available_slots / self.max_keys

        # Учитываем пинг
        if self.ping_ms:
            # Нормализуем пинг (0-500ms -> 1.0-0.5)
            ping_factor = max(0.5, 1.0 - (self.ping_ms / 1000))
            score *= ping_factor

        # Премиум серверы получают бонус
        if self.is_premium:
            score *= 1.2

        # Штраф за недавние сбои
        if self.failure_count > 0:
            score *= 0.8**self.failure_count

        return score
