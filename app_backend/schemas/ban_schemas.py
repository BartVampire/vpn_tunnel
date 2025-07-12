from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import ConfigDict, Field, field_validator, model_validator

from schemas.base_schemas import BaseModelSchema


class ViolationCategory(str, Enum):
    """Категории нарушений"""

    SPAM = "spam"  # Рассылка нежелательных сообщений (email, форумы, мессенджеры)
    FRAUD = "fraud"  # Мошеннические схемы, обман пользователей
    ABUSE = "abuse"  # Оскорбления, преследование, харассмент
    PAYMENT_FRAUD = "payment_fraud"  # Подделка платежных данных, чарджбэки
    TERMS_VIOLATION = "terms_violation"  # Нарушение пользовательского соглашения
    MULTIPLE_ACCOUNTS = (
        "multiple_accounts"  # Создание/использование нескольких аккаунтов
    )
    INAPPROPRIATE_CONTENT = "inappropriate_content"  # Нарушение насилие, шок-контент
    SECURITY_THREAT = (
        "security_threat"  # Попытки компрометации сервисной инфраструктуры
    )

    # ───── Новые категории ───────────────────────────────────────────────────────
    PHISHING = "phishing"  # Фишинг, поддельные страницы для сбора данных
    MALWARE_DISTRIBUTION = (
        "malware_distribution"  # Распространение вирусов и вредоносных скриптов
    )
    DDOS_ATTACK = "ddos_attack"  # Организация или координация DDoS-атак
    PORT_SCANNING = "port_scanning"  # Массовое сканирование портов/служб без разрешения
    UNAUTHORIZED_ACCESS = (
        "unauthorized_access"  # Попытки несанкционированного доступа к системам
    )

    OTHER = "other"  # Нарушение, не подпадающее под иные категории


class ManualBanBaseSchema(BaseModelSchema):
    """Базовая схема ручного бана"""

    telegram_id: int = Field(
        ...,
        description="ID заблокированного пользователя",
        gt=0,
        examples=[123456789],
    )
    reason: str = Field(
        ...,
        description="Причина блокировки",
        min_length=10,
        max_length=1000,
        examples=["Многократное нарушение правил сервиса"],
    )


class ManualBanCreateSchema(ManualBanBaseSchema):
    """Схема для создания бана"""

    banned_by: int = Field(
        ...,
        description="ID администратора",
        gt=0,
    )
    until: Optional[datetime] = Field(
        None,
        description="Дата окончания бана (None = перманентный)",
    )
    violation_category: Optional[ViolationCategory] = Field(
        None,
        description="Категория нарушения",
    )
    warnings_count: Optional[int] = Field(
        0,
        description="Количество предупреждений до бана",
        ge=0,
        le=10,
    )
    ip_address: Optional[str] = Field(
        None,
        description="IP адрес пользователя",
        max_length=45,
        pattern=r"^(?:[0-9]{1,3}\.){3}[0-9]{1,3}$|^(?:[A-Fa-f0-9]{1,4}:){7}[A-Fa-f0-9]{1,4}$",
    )

    # noinspection PyNestedDecorators
    @field_validator("until")
    @classmethod
    def validate_until_date(cls, v: Optional[datetime]) -> Optional[datetime]:
        """Валидация даты окончания бана"""
        if v and v <= datetime.now():
            raise ValueError("Дата окончания бана должна быть в будущем")
        return v

    # noinspection PyNestedDecorators
    @field_validator("reason")
    @classmethod
    def validate_reason(cls, v: str) -> str:
        """Валидация причины"""
        return v.strip()


class ManualBanUpdateSchema(BaseModelSchema):
    """Схема для обновления бана"""

    model_config = ConfigDict(validate_assignment=True)

    reason: Optional[str] = Field(None, description="Причина", min_length=10)
    until: Optional[datetime] = Field(None, description="Дата окончания")
    violation_category: Optional[ViolationCategory] = Field(
        None, description="Категория"
    )
    is_active: Optional[bool] = Field(None, description="Активность бана")


class ManualBanUnbanSchema(BaseModelSchema):
    """Схема для разблокировки"""

    unbanned_by: int = Field(
        ...,
        description="ID администратора, снимающего бан",
        gt=0,
    )
    unban_reason: str = Field(
        ...,
        description="Причина разблокировки",
        min_length=10,
        max_length=500,
    )


class ManualBanResponseSchema(ManualBanBaseSchema):
    """Схема ответа с данными бана"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID записи")
    banned_by: int = Field(..., description="ID администратора")
    until: Optional[datetime] = Field(None, description="Дата окончания")
    is_active: bool = Field(..., description="Активен ли бан")
    unbanned_at: Optional[datetime] = Field(None, description="Дата разблокировки")
    unbanned_by: Optional[int] = Field(None, description="Кто разблокировал")
    unban_reason: Optional[str] = Field(None, description="Причина разблокировки")
    violation_category: Optional[ViolationCategory] = Field(
        None, description="Категория"
    )
    warnings_count: Optional[int] = Field(..., description="Количество предупреждений")
    ip_address: Optional[str] = Field(None, description="IP адрес")
    created_at: datetime = Field(..., description="Дата создания")
    updated_at: datetime = Field(..., description="Дата обновления")

    # Вычисляемые поля
    is_expired: bool = Field(None, description="Истёк ли бан")
    is_permanent: bool = Field(None, description="Перманентный ли")
    remaining_days: Optional[int] = Field(None, description="Осталось дней")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        if self.until:
            self.is_expired = datetime.now() > self.until
            self.is_permanent = False
            if not self.is_expired:
                delta = self.until - datetime.now()
                self.remaining_days = max(0, delta.days)
            else:
                self.remaining_days = 0
        else:
            self.is_expired = False
            self.is_permanent = True
            self.remaining_days = None

        return self


class ManualBanDetailedResponseSchema(ManualBanResponseSchema):
    """Детальная информация о бане"""

    # Информация о заблокированном
    user_username: Optional[str] = Field(None, description="Username пользователя")
    user_first_name: Optional[str] = Field(None, description="Имя пользователя")

    # Информация об администраторе
    admin_username: Optional[str] = Field(None, description="Username администратора")
    admin_first_name: Optional[str] = Field(None, description="Имя администратора")

    # История предупреждений
    warnings_history: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="История предупреждений",
    )


class BlockedUserCreateSchema(BaseModelSchema):
    """Схема для создания записи о блокировке бота"""

    telegram_id: int = Field(
        ...,
        description="ID пользователя",
        gt=0,
    )
    last_activity_before_block: Optional[datetime] = Field(
        None,
        description="Последняя активность перед блокировкой",
    )


class BlockedUserResponseSchema(BaseModelSchema):
    """Схема ответа с данными о блокировке бота"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID записи")
    telegram_id: int = Field(..., description="ID пользователя")
    blocked_at: datetime = Field(..., description="Дата блокировки")
    is_blocked: bool = Field(..., description="Заблокирован ли сейчас")
    unblocked_at: Optional[datetime] = Field(None, description="Дата разблокировки")
    block_count: int = Field(..., description="Количество блокировок")
    last_activity_before_block: Optional[datetime] = Field(
        None, description="Последняя активность"
    )

    # Вычисляемые поля
    days_since_block: int = Field(None, description="Дней с блокировки")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        base_time = self.unblocked_at if not self.is_blocked else datetime.now()
        delta = base_time - self.blocked_at
        self.days_since_block = delta.days
        return self


class BanStatsSchema(BaseModelSchema):
    """Схема статистики банов"""

    # Ручные баны
    total_manual_bans: int = Field(0, description="Всего ручных банов")
    active_manual_bans: int = Field(0, description="Активных ручных банов")
    permanent_bans: int = Field(0, description="Перманентных банов")
    expired_bans: int = Field(0, description="Истекших банов")

    # По категориям
    bans_by_category: Dict[str, int] = Field(
        default_factory=dict,
        description="Баны по категориям",
    )

    # По администраторам
    bans_by_admin: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Топ администраторов по банам",
    )

    # Блокировки бота
    total_bot_blocks: int = Field(0, description="Всего блокировок бота")
    currently_blocked: int = Field(0, description="Заблокировано сейчас")

    # Средние показатели
    average_ban_duration_days: float = Field(
        0.0, description="Средняя длительность бана"
    )
    average_warnings_before_ban: float = Field(
        0.0, description="Среднее кол-во предупреждений"
    )

    # Тренды
    bans_last_30_days: int = Field(0, description="Банов за последние 30 дней")
    unbans_last_30_days: int = Field(0, description="Разбанов за последние 30 дней")


class BanFilterSchema(BaseModelSchema):
    """Схема фильтров для поиска банов"""

    telegram_id: Optional[int] = Field(None, description="ID пользователя")
    banned_by: Optional[int] = Field(None, description="ID администратора")
    is_active: Optional[bool] = Field(None, description="Только активные")
    is_permanent: Optional[bool] = Field(None, description="Только перманентные")
    violation_category: Optional[ViolationCategory] = Field(
        None, description="Категория"
    )
    created_after: Optional[datetime] = Field(None, description="Созданы после")
    created_before: Optional[datetime] = Field(None, description="Созданы до")
