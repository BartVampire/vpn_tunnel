from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import ConfigDict, Field, model_validator

from models.notification.notification_model import NotificationType
from schemas.base_schemas import BaseModelSchema


class NotificationBaseSchema(BaseModelSchema):
    """Базовая схема уведомления"""

    telegram_id: int = Field(
        ...,
        description="ID пользователя в Telegram",
        gt=0,
        examples=[123456789],
    )
    notification_type: NotificationType = Field(
        ...,
        description="Тип уведомления",
    )


class NotificationCreateSchema(NotificationBaseSchema):
    """Схема для создания уведомления"""

    frequency_hours: int = Field(
        24,
        description="Интервал между уведомлениями (часы)",
        ge=1,
        le=720,  # Максимум 30 дней
    )
    is_active: bool = Field(
        True,
        description="Активно ли уведомление",
    )
    language: Optional[str] = Field(
        "ru",
        description="Язык уведомления",
        max_length=10,
        examples=["ru", "en", "es"],
    )
    delivery_channel: Optional[str] = Field(
        "telegram",
        description="Канал доставки",
        max_length=50,
        examples=["telegram", "email", "push"],
    )
    notification_data: Optional[Dict[str, Any]] = Field(
        None,
        description="Данные уведомления",
        examples=[{"template": "subscription_expiring", "days_left": 3}],
    )
    next_notification_time: Optional[datetime] = Field(
        None,
        description="Время следующего уведомления",
    )


class NotificationUpdateSchema(BaseModelSchema):
    """Схема для обновления уведомления"""

    model_config = ConfigDict(validate_assignment=True)

    is_active: Optional[bool] = Field(None, description="Активность")
    frequency_hours: Optional[int] = Field(
        None,
        description="Интервал (часы)",
        ge=1,
        le=720,
    )
    language: Optional[str] = Field(None, description="Язык", max_length=10)
    delivery_channel: Optional[str] = Field(
        None,
        description="Канал доставки",
        max_length=50,
    )
    notification_data: Optional[Dict[str, Any]] = Field(
        None,
        description="Данные",
    )
    next_notification_time: Optional[datetime] = Field(
        None,
        description="Следующее время",
    )


class NotificationResponseSchema(NotificationBaseSchema):
    """Схема ответа с данными уведомления"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID записи")
    last_notification_time: datetime = Field(..., description="Последнее уведомление")
    notification_count: int = Field(..., description="Количество уведомлений")
    last_delivery_success: bool = Field(..., description="Успешность доставки")
    next_notification_time: Optional[datetime] = Field(
        None, description="Следующее время"
    )
    is_active: bool = Field(..., description="Активность")
    frequency_hours: int = Field(..., description="Интервал (часы)")
    notification_data: Optional[Dict[str, Any]] = Field(None, description="Данные")
    language: Optional[str] = Field(None, description="Язык")
    delivery_channel: Optional[str] = Field(None, description="Канал")
    error_count: int = Field(..., description="Количество ошибок")
    last_error_message: Optional[str] = Field(None, description="Последняя ошибка")

    # Вычисляемые поля
    hours_since_last: float = Field(None, description="Часов с последнего")
    can_send_now: bool = Field(None, description="Можно ли отправить сейчас")
    time_until_next: Optional[float] = Field(None, description="Часов до следующего")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        delta = datetime.now() - self.last_notification_time
        self.hours_since_last = round(delta.total_seconds() / 3600, 2)

        self.can_send_now = (
            self.is_active and self.hours_since_last >= self.frequency_hours
        )

        if self.next_notification_time:
            delta_next = self.next_notification_time - datetime.now()
            if delta_next.total_seconds() > 0:
                self.time_until_next = round(delta_next.total_seconds() / 3600, 2)
            else:
                self.time_until_next = 0.0
        else:
            remaining = self.frequency_hours - self.hours_since_last
            self.time_until_next = max(0, round(remaining, 2))

        return self


class NotificationBulkCheckSchema(BaseModelSchema):
    """Схема для массовой проверки уведомлений"""

    notification_type: NotificationType = Field(
        ...,
        description="Тип уведомления",
    )
    hours: int = Field(
        24,
        description="Минимальный интервал",
        ge=1,
        le=720,
    )
    tg_ids: Optional[List[int]] = Field(
        None,
        description="Список ID пользователей",
        max_length=1000,
    )
    emails: Optional[List[str]] = Field(
        None,
        description="Список email",
        max_length=1000,
    )

    # Дополнительные фильтры
    only_active: bool = Field(
        True,
        description="Только активные подписки",
    )
    exclude_blocked: bool = Field(
        True,
        description="Исключить заблокированных",
    )


class UserNotificationReadySchema(BaseModelSchema):
    """Схема пользователя готового к уведомлению"""

    tg_id: int = Field(..., description="ID пользователя")
    email: Optional[str] = Field(None, description="Email")
    username: Optional[str] = Field(None, description="Username")
    first_name: Optional[str] = Field(None, description="Имя")
    last_name: Optional[str] = Field(None, description="Фамилия")
    last_notification_time: Optional[int] = Field(
        None,
        description="Время последнего уведомления (timestamp)",
    )

    # Дополнительная информация
    language: Optional[str] = Field("ru", description="Язык")
    timezone: Optional[str] = Field(None, description="Часовой пояс")


class NotificationStatsSchema(BaseModelSchema):
    """Схема статистики уведомлений"""

    total_notifications: int = Field(0, description="Всего уведомлений")
    active_notifications: int = Field(0, description="Активных")
    notifications_by_type: Dict[str, int] = Field(
        default_factory=dict,
        description="По типам",
    )
    total_sent: int = Field(0, description="Всего отправлено")
    success_rate: float = Field(0.0, description="Успешность %")
    average_frequency: float = Field(0.0, description="Средняя частота (часы)")

    # По каналам доставки
    by_channel: Dict[str, int] = Field(
        default_factory=dict,
        description="По каналам",
    )

    # Топ ошибок
    top_errors: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Частые ошибки",
    )


class NotificationLogSchema(BaseModelSchema):
    """Схема записи лога уведомления"""

    telegram_id: int = Field(..., description="ID пользователя")
    notification_type: NotificationType = Field(..., description="Тип")
    sent_at: datetime = Field(..., description="Время отправки")
    success: bool = Field(..., description="Успешность")
    error_message: Optional[str] = Field(None, description="Ошибка")
    delivery_channel: str = Field(..., description="Канал")

    # Метрики доставки
    delivery_time_ms: Optional[int] = Field(None, description="Время доставки (мс)")
    retry_count: int = Field(0, description="Количество попыток")
