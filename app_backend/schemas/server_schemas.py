from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import ConfigDict, Field, field_validator, model_validator

from models.server.server_model import PanelType, ServerRegion, ServerStatus
from schemas.base_schemas import BaseModelSchema, FilterSchema


class ServerBaseSchema(BaseModelSchema):
    """Базовая схема VPN сервера"""

    cluster_name: str = Field(
        ...,
        description="Название кластера",
        min_length=1,
        max_length=100,
        examples=["moscow", "europe-premium", "asia-standard"],
    )
    server_name: str = Field(
        ...,
        description="Уникальное имя сервера",
        min_length=1,
        max_length=255,
        pattern=r"^[a-zA-Z0-9\-_]+$",
        examples=["moscow-1", "eu-premium-01", "vpn-server-asia"],
    )
    api_url: str = Field(
        ...,
        description="URL API панели управления",
        min_length=10,
        max_length=500,
        examples=["https://panel.example.com:8443", "http://10.0.0.1:2053"],
    )
    panel_type: PanelType = Field(
        PanelType.XRAY,
        description="Тип панели управления",
    )

    @field_validator("server_name")
    @classmethod
    def validate_server_name(cls, v: str) -> str:
        """Валидация имени сервера"""
        return v.lower().strip()

    @field_validator("api_url")
    @classmethod
    def validate_api_url(cls, v: str) -> str:
        """Валидация URL API"""
        if not v.startswith(("http://", "https://")):
            raise ValueError("API URL должен начинаться с http:// или https://")
        return v.rstrip("/")


class ServerCreateSchema(ServerBaseSchema):
    """Схема для создания сервера"""

    subscription_url: Optional[str] = Field(
        None,
        description="URL для генерации подписок",
        max_length=500,
        examples=["https://sub.example.com/generate"],
    )
    inbound_id: Optional[str] = Field(
        None,
        description="ID входящего подключения",
        max_length=255,
        examples=["1", "main-inbound", "vless-tcp-xtls"],
    )
    max_keys: int = Field(
        1000,
        description="Максимальное количество ключей",
        ge=1,
        le=100000,
    )
    tariff_group: Optional[str] = Field(
        None,
        description="Группа тарифов",
        max_length=100,
        examples=["standard", "premium", "vip"],
    )
    enabled: bool = Field(
        True,
        description="Включен ли сервер",
    )
    region: ServerRegion = Field(
        ServerRegion.EUROPE,
        description="Регион сервера",
    )
    country_code: Optional[str] = Field(
        None,
        description="Код страны ISO",
        min_length=2,
        max_length=2,
        pattern=r"^[A-Z]{2}$",
        examples=["RU", "US", "DE"],
    )
    city: Optional[str] = Field(
        None,
        description="Город",
        max_length=100,
        examples=["Moscow", "Berlin", "Tokyo"],
    )
    ip_address: Optional[str] = Field(
        None,
        description="IP адрес сервера",
        max_length=45,
        examples=["192.168.1.1", "2001:0db8:85a3::8a2e:0370:7334"],
    )
    port: Optional[int] = Field(
        None,
        description="Порт подключения",
        ge=1,
        le=65535,
        examples=[443, 8443, 2053],
    )
    priority: int = Field(
        100,
        description="Приоритет сервера",
        ge=0,
        le=1000,
    )
    description: Optional[str] = Field(
        None,
        description="Описание сервера",
        max_length=1000,
    )
    server_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Дополнительные настройки",
        examples=[{"tls": "xtls", "network": "tcp", "security": "reality"}],
    )
    api_credentials: Optional[Dict[str, str]] = Field(
        None,
        description="Учетные данные для API",
        examples=[{"username": "admin", "password": "encrypted_pass"}],
    )
    tags: Optional[List[str]] = Field(
        None,
        description="Теги сервера",
        max_length=20,
        examples=[["fast", "stable", "netflix"]],
    )
    supported_protocols: Optional[List[str]] = Field(
        None,
        description="Поддерживаемые протоколы",
        examples=[["vless", "vmess", "trojan"]],
    )
    is_premium: bool = Field(
        False,
        description="Премиум сервер",
    )
    min_user_level: int = Field(
        0,
        description="Минимальный уровень пользователя",
        ge=0,
        le=100,
    )


class ServerUpdateSchema(BaseModelSchema):
    """Схема для обновления сервера"""

    model_config = ConfigDict(validate_assignment=True)

    api_url: Optional[str] = Field(None, description="URL API", max_length=500)
    subscription_url: Optional[str] = Field(
        None, description="URL подписок", max_length=500
    )
    inbound_id: Optional[str] = Field(None, description="ID входящего", max_length=255)
    max_keys: Optional[int] = Field(None, description="Макс. ключей", ge=1, le=100000)
    tariff_group: Optional[str] = Field(
        None, description="Группа тарифов", max_length=100
    )
    status: Optional[ServerStatus] = Field(None, description="Статус")
    enabled: Optional[bool] = Field(None, description="Включен")
    priority: Optional[int] = Field(None, description="Приоритет", ge=0, le=1000)
    description: Optional[str] = Field(None, description="Описание", max_length=1000)
    server_metadata: Optional[Dict[str, Any]] = Field(None, description="Метаданные")
    api_credentials: Optional[Dict[str, str]] = Field(
        None, description="Учетные данные"
    )
    tags: Optional[List[str]] = Field(None, description="Теги", max_length=20)
    is_premium: Optional[bool] = Field(None, description="Премиум")
    min_user_level: Optional[int] = Field(
        None, description="Мин. уровень", ge=0, le=100
    )


class ServerResponseSchema(ServerBaseSchema):
    """Схема ответа с данными сервера"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID сервера")
    subscription_url: Optional[str] = Field(None, description="URL подписок")
    inbound_id: Optional[str] = Field(None, description="ID входящего")
    max_keys: int = Field(..., description="Макс. ключей")
    active_keys_count: int = Field(..., description="Активных ключей")
    tariff_group: Optional[str] = Field(None, description="Группа тарифов")
    status: ServerStatus = Field(..., description="Статус")
    enabled: bool = Field(..., description="Включен")
    region: ServerRegion = Field(..., description="Регион")
    country_code: Optional[str] = Field(None, description="Код страны")
    city: Optional[str] = Field(None, description="Город")
    ip_address: Optional[str] = Field(None, description="IP адрес")
    port: Optional[int] = Field(None, description="Порт")
    priority: int = Field(..., description="Приоритет")
    load_percent: int = Field(..., description="Загрузка %")
    ping_ms: Optional[int] = Field(None, description="Пинг (мс)")
    speed_mbps: Optional[int] = Field(None, description="Скорость (Мбит/с)")
    description: Optional[str] = Field(None, description="Описание")
    server_metadata: Optional[Dict[str, Any]] = Field(None, description="Метаданные")
    tags: Optional[List[str]] = Field(None, description="Теги")
    last_health_check: Optional[int] = Field(None, description="Последняя проверка")
    failure_count: int = Field(..., description="Счетчик сбоев")
    supported_protocols: Optional[List[str]] = Field(None, description="Протоколы")
    is_premium: bool = Field(..., description="Премиум")
    min_user_level: int = Field(..., description="Мин. уровень")
    created_at: datetime = Field(..., description="Создан")
    updated_at: datetime = Field(..., description="Обновлен")

    # Вычисляемые поля
    is_available: bool = Field(None, description="Доступен")
    is_overloaded: bool = Field(None, description="Перегружен")
    available_slots: int = Field(None, description="Свободных слотов")
    location_display: str = Field(None, description="Отображение локации")
    priority_score: float = Field(None, description="Балл приоритета")
    last_health_check_datetime: Optional[str] = Field(
        None, description="Время последней проверки"
    )

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        # Доступность
        self.is_available = (
            self.enabled
            and self.status == ServerStatus.ONLINE
            and self.active_keys_count < self.max_keys
            and self.load_percent < 90
        )

        # Перегрузка
        self.is_overloaded = (
            self.load_percent >= 80 or self.active_keys_count >= self.max_keys * 0.9
        )

        # Свободные слоты
        self.available_slots = max(0, self.max_keys - self.active_keys_count)

        # Локация
        parts = []
        if self.city:
            parts.append(self.city)
        if self.country_code:
            parts.append(self.country_code.upper())
        self.location_display = ", ".join(parts) if parts else self.cluster_name

        # Приоритет
        self.priority_score = self._calculate_priority_score()

        # Время проверки
        if self.last_health_check:
            self.last_health_check_datetime = datetime.fromtimestamp(
                self.last_health_check / 1000
            ).strftime("%d.%m.%Y %H:%M:%S")

        return self

    def _calculate_priority_score(self) -> float:
        """Расчет приоритетного балла"""
        score = float(self.priority)

        # Загрузка
        score *= (100 - self.load_percent) / 100

        # Свободные слоты
        if self.max_keys > 0:
            score *= self.available_slots / self.max_keys

        # Пинг
        if self.ping_ms:
            ping_factor = max(0.5, 1.0 - (self.ping_ms / 1000))
            score *= ping_factor

        # Премиум бонус
        if self.is_premium:
            score *= 1.2

        # Штраф за сбои
        if self.failure_count > 0:
            score *= 0.8**self.failure_count

        return round(score, 2)


class ServerFilterSchema(FilterSchema):
    """Схема фильтрации серверов"""

    cluster_name: Optional[str] = Field(None, description="Фильтр по кластеру")
    panel_type: Optional[PanelType] = Field(None, description="Фильтр по типу панели")
    status: Optional[ServerStatus] = Field(None, description="Фильтр по статусу")
    enabled: Optional[bool] = Field(None, description="Только включенные")
    region: Optional[ServerRegion] = Field(None, description="Фильтр по региону")
    country_code: Optional[str] = Field(None, description="Фильтр по стране")
    is_premium: Optional[bool] = Field(None, description="Только премиум")
    has_free_slots: Optional[bool] = Field(None, description="Есть свободные слоты")
    max_load_percent: Optional[int] = Field(
        None, description="Макс. загрузка %", ge=0, le=100
    )
    min_priority: Optional[int] = Field(
        None, description="Мин. приоритет", ge=0, le=1000
    )
    tag: Optional[str] = Field(None, description="Фильтр по тегу")


class ServerStatsSchema(BaseModelSchema):
    """Схема статистики серверов"""

    total_servers: int = Field(0, description="Всего серверов")
    online_servers: int = Field(0, description="Онлайн серверов")
    offline_servers: int = Field(0, description="Оффлайн серверов")
    maintenance_servers: int = Field(0, description="На обслуживании")
    total_capacity: int = Field(0, description="Общая емкость")
    total_active_keys: int = Field(0, description="Всего активных ключей")
    average_load: float = Field(0.0, description="Средняя загрузка %")
    servers_by_region: Dict[str, int] = Field(
        default_factory=dict, description="Серверы по регионам"
    )
    servers_by_status: Dict[str, int] = Field(
        default_factory=dict, description="Серверы по статусам"
    )
    clusters: List[str] = Field(default_factory=list, description="Список кластеров")


class ClusterResponseSchema(BaseModelSchema):
    """Схема ответа для кластера"""

    cluster_name: str = Field(..., description="Название кластера")
    servers: List[ServerResponseSchema] = Field(..., description="Серверы в кластере")
    total_servers: int = Field(..., description="Всего серверов")
    online_servers: int = Field(..., description="Онлайн серверов")
    total_capacity: int = Field(..., description="Общая емкость")
    used_capacity: int = Field(..., description="Использовано")
    average_load: float = Field(..., description="Средняя загрузка")
    is_available: bool = Field(..., description="Доступен для подключений")


class ServerHealthCheckSchema(BaseModelSchema):
    """Схема для проверки здоровья сервера"""

    is_healthy: bool = Field(..., description="Здоров ли сервер")
    ping_ms: Optional[int] = Field(None, description="Пинг в мс", ge=0)
    load_percent: Optional[int] = Field(None, description="Загрузка %", ge=0, le=100)
    active_keys: Optional[int] = Field(None, description="Активных ключей", ge=0)
    error_message: Optional[str] = Field(None, description="Сообщение об ошибке")


class ServerSelectionSchema(BaseModelSchema):
    """Схема для выбора оптимального сервера"""

    cluster_name: Optional[str] = Field(None, description="Предпочтительный кластер")
    region: Optional[ServerRegion] = Field(None, description="Предпочтительный регион")
    require_premium: bool = Field(False, description="Требуется премиум")
    user_level: int = Field(0, description="Уровень пользователя", ge=0)
    preferred_protocols: Optional[List[str]] = Field(
        None, description="Предпочтительные протоколы"
    )
    max_load: int = Field(80, description="Макс. загрузка %", ge=0, le=100)
