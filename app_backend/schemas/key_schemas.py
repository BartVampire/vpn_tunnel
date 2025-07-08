from datetime import datetime, timezone
from typing import Any, Dict, Optional

from pydantic import ConfigDict, Field, field_validator, model_validator

from models.key.key_model import KeyStatus, KeyType
from schemas.base_schemas import BaseModelSchema, FilterSchema


class KeyBaseSchema(BaseModelSchema):
    """Базовая схема VPN ключа"""

    telegram_id: int = Field(
        ...,
        description="ID пользователя в Telegram",
        gt=0,
        examples=[123456789],
    )
    email: Optional[str] = Field(
        None,
        description="Email для идентификации ключа",
        min_length=3,
        max_length=255,
        pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$",
        examples=["user123@vpn.service", "client_001@example.com"],
    )
    server_id: str = Field(
        ...,
        description="ID или имя сервера",
        min_length=1,
        max_length=255,
        examples=["moscow-1", "premium-server-eu"],
    )
    key_type: KeyType = Field(
        KeyType.VLESS,
        description="Тип VPN протокола",
    )

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        """Валидация и нормализация email"""
        return v.lower().strip()


class KeyCreateSchema(KeyBaseSchema):
    """Схема для создания VPN ключа"""

    alias: Optional[str] = Field(
        None,
        description="Пользовательское название ключа",
        max_length=255,
        examples=["Мой телефон", "Домашний ПК"],
    )
    expiry_time: datetime = Field(
        ...,
        description="Время истечения ключа",
        examples=["2025-12-31T23:59:59Z"],
    )
    key: Optional[str] = Field(
        None,
        description="Полная конфигурация ключа",
        examples=["vless://uuid@server:port?params"],
    )
    remnawave_link: Optional[str] = Field(
        None,
        description="Ссылка для Remnawave",
        examples=["https://remnawave.com/sub/abc123"],
    )
    tariff_id: Optional[int] = Field(
        None,
        description="ID тарифа",
        gt=0,
    )
    created_ip: Optional[str] = Field(
        None,
        description="IP адрес создателя",
        max_length=45,
    )
    key_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Дополнительные данные",
        examples=[{"device": "iPhone 15", "app_version": "2.1.0"}],
    )

    @model_validator(mode="after")
    def validate_expiry(self):
        """Валидация времени истечения"""
        if self.expiry_time <= datetime.now(timezone.utc):
            raise ValueError("Время истечения должно быть в будущем")
        return self


class KeyUpdateSchema(BaseModelSchema):
    """Схема для обновления VPN ключа"""

    model_config = ConfigDict(validate_assignment=True)

    alias: Optional[str] = Field(
        None,
        description="Пользовательское название",
        max_length=255,
    )
    expiry_time: Optional[datetime] = Field(
        None,
        description="Новое время истечения",
        examples=["2025-12-31T23:59:59Z"],
    )
    status: Optional[KeyStatus] = Field(
        None,
        description="Статус ключа",
    )
    tariff_id: Optional[int] = Field(
        None,
        description="ID тарифа",
        gt=0,
    )
    key_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Дополнительные данные",
    )


class KeyResponseSchema(KeyBaseSchema):
    """Схема ответа с данными VPN ключа"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID ключа")
    alias: Optional[str] = Field(None, description="Псевдоним")
    created_at: datetime = Field(..., description="Время создания (мс)")
    expiry_time: datetime = Field(..., description="Время истечения (мс)")
    last_activity: Optional[datetime] = Field(None, description="Последняя активность")
    key: Optional[str] = Field(None, description="Конфигурация ключа")
    remnawave_link: Optional[str] = Field(None, description="Ссылка Remnawave")
    tariff_id: Optional[int] = Field(None, description="ID тарифа")
    status: KeyStatus = Field(..., description="Статус")
    is_frozen: bool = Field(..., description="Заморожен")
    frozen_at: Optional[datetime] = Field(None, description="Время заморозки")
    notified: bool = Field(..., description="Уведомление отправлено")
    notified_24h: bool = Field(..., description="Уведомление за 24ч")
    total_upload: int = Field(..., description="Загружено (байт)")
    total_download: int = Field(..., description="Скачано (байт)")
    key_metadata: Optional[Dict[str, Any]] = Field(None, description="Метаданные")

    # Вычисляемые поля
    is_active: bool | None = Field(None, description="Активен")
    is_expired: bool | None = Field(None, description="Истек")
    days_left: int | None = Field(None, description="Дней до истечения")
    hours_left: int | None = Field(None, description="Часов до истечения")
    total_traffic_gb: float | None = Field(None, description="Общий трафик (ГБ)")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        # Статусы
        now = datetime.now(timezone.utc)
        self.is_expired = self.expiry_time <= now
        self.is_active = self.status == KeyStatus.ACTIVE and not self.is_expired

        if self.is_expired:
            self.days_left = self.hours_left = 0
        else:
            delta = self.expiry_time - now
            self.days_left = delta.days
            self.hours_left = int(delta.total_seconds() // 3600)

        total = self.total_upload + self.total_download
        self.total_traffic_gb = round(total / (1 << 30), 2)
        return self


class KeyDetailedResponseSchema(KeyResponseSchema):
    """Схема с детальной информацией о ключе"""

    # Информация о пользователе
    user_balance: Optional[float] = Field(None, description="Баланс пользователя")

    # Информация о тарифе
    tariff_name: Optional[str] = Field(None, description="Название тарифа")
    tariff_price: Optional[int] = Field(None, description="Цена тарифа")

    # Информация о сервере
    server_cluster: Optional[str] = Field(None, description="Кластер сервера")
    server_location: Optional[str] = Field(None, description="Локация сервера")

    # Дополнительная статистика
    days_used: int = Field(None, description="Дней использовано")
    days_frozen: int = Field(None, description="Дней заморожено")
    traffic_today_gb: float = Field(None, description="Трафик сегодня (ГБ)")


class KeyFilterSchema(FilterSchema):
    """Схема фильтрации ключей"""

    telegram_id: Optional[int] = Field(None, description="Фильтр по пользователю")
    server_id: Optional[str] = Field(None, description="Фильтр по серверу")
    status: Optional[KeyStatus] = Field(None, description="Фильтр по статусу")
    key_type: Optional[KeyType] = Field(None, description="Фильтр по типу")
    is_frozen: Optional[bool] = Field(None, description="Только замороженные")
    tariff_id: Optional[int] = Field(None, description="Фильтр по тарифу")
    expires_in_days: Optional[int] = Field(
        None, description="Истекает в течение N дней"
    )
    has_traffic: Optional[bool] = Field(None, description="Только с трафиком")


class KeyStatsSchema(BaseModelSchema):
    """Схема статистики ключей"""

    total_keys: int = Field(0, description="Всего ключей")
    active_keys: int = Field(0, description="Активных ключей")
    frozen_keys: int = Field(0, description="Замороженных ключей")
    expired_keys: int = Field(0, description="Истекших ключей")
    total_traffic_gb: float = Field(0.0, description="Общий трафик (ГБ)")
    average_traffic_per_key_gb: float = Field(0.0, description="Средний трафик")
    keys_by_server: Dict[str, int] = Field(
        default_factory=dict, description="Ключи по серверам"
    )
    keys_by_type: Dict[str, int] = Field(
        default_factory=dict, description="Ключи по типам"
    )


class KeyFreezeSchema(BaseModelSchema):
    """Схема для заморозки/разморозки ключа"""

    action: str = Field(
        ...,
        description="Действие: freeze или unfreeze",
        pattern="^(freeze|unfreeze)$",
    )
    additional_days: Optional[int] = Field(
        0,
        description="Дополнительные дни при разморозке",
        ge=0,
        le=365,
    )
    reason: Optional[str] = Field(
        None,
        description="Причина заморозки/разморозки",
        max_length=500,
    )


class KeyRenewSchema(BaseModelSchema):
    """Схема для продления ключа"""

    days: int = Field(
        ...,
        description="Количество дней для продления",
        gt=0,
        le=365,
        examples=[30, 90, 365],
    )
    tariff_id: Optional[int] = Field(
        None,
        description="ID нового тарифа",
        gt=0,
    )
    payment_id: Optional[int] = Field(
        None,
        description="ID платежа за продление",
        gt=0,
    )


class KeyTrafficUpdateSchema(BaseModelSchema):
    """Схема для обновления трафика"""

    upload: int = Field(
        ...,
        description="Загружено байт",
        ge=0,
    )
    download: int = Field(
        ...,
        description="Скачано байт",
        ge=0,
    )
    your_time: Optional[datetime] = Field(
        None,
        description="Время обновления трафика",
    )


class BulkKeyOperationSchema(BaseModelSchema):
    """Схема для массовых операций с ключами"""

    client_ids: list[int] = Field(
        ...,
        description="Список ID клиентов",
        min_length=1,
        max_length=100,
    )
    operation: str = Field(
        ...,
        description="Операция",
        pattern="^(activate|disable|delete|extend|notify)$",
    )
    params: Optional[Dict[str, Any]] = Field(
        None,
        description="Параметры операции",
    )

    @field_validator("client_ids")
    @classmethod
    def validate_unique_ids(cls, v):
        """Проверка уникальности ID"""
        if len(v) != len(set(v)):
            raise ValueError("ID клиентов должны быть уникальными")
        return v
