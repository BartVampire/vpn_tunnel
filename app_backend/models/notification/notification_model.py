from datetime import datetime, timedelta
from enum import Enum
from typing import Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base_abc import BaseModelABC


class NotificationType(str, Enum):
    """Типы уведомлений"""

    # Уведомления о подписке
    SUBSCRIPTION_EXPIRING = "subscription_expiring"  # Скоро истекает подписка
    SUBSCRIPTION_EXPIRED = "subscription_expired"  # Подписка истекла
    SUBSCRIPTION_RENEWED = "subscription_renewed"  # Подписка продлена
    SUBSCRIPTION_ACTIVATED = "subscription_activated"  # Подписка активирована
    SUBSCRIPTION_CANCELED = "subscription_canceled"  # Подписка отменена
    AUTO_RENEW_ENABLED = "auto_renew_enabled"  # Автопродление включено
    AUTO_RENEW_DISABLED = "auto_renew_disabled"  # Автопродление отключено

    # Уведомления о триале
    TRIAL_AVAILABLE = "trial_available"  # Доступен триал
    TRIAL_ENDING = "trial_ending"  # Триал заканчивается
    TRIAL_EXPIRED = "trial_expired"  # Триал истек
    INACTIVE_TRIAL = "inactive_trial"  # Неактивный триал
    TRIAL_CONVERTED = "trial_converted"  # Триал преобразован

    # Платежи
    PAYMENT_SUCCESS = "payment_success"  # Успешный платеж
    PAYMENT_FAILED = "payment_failed"  # Неудачный платеж
    PAYMENT_PENDING = "payment_pending"  # Платеж в ожидании
    PAYMENT_REFUNDED = "payment_refunded"  # Платеж возвращен
    PAYMENT_DISPUTED = "payment_disputed"  # Платеж спорный (выплачен)
    PAYMENT_CANCELED = "payment_canceled"  # Платеж отменен

    # --- лимиты/квоты ---
    DATA_USAGE_WARNING = "data_usage_warning"  # Предупреждение о превышении лимита
    DATA_USAGE_EXCEEDED = "data_usage_exceeded"  # Превышение лимита

    # Реферальная программа
    REFERRAL_BONUS = "referral_bonus"  # Реферальный бонус
    REFERRAL_JOINED = "referral_joined"  # Новый реферал
    REFERRAL_WITHDRAWN = "referral_withdrawn"  # Вывод реферального бонуса

    # Купоны/Маркетинг
    PROMO_OFFER = "promo_offer"  # Промо предложение
    NEWS = "news"  # Новости
    FEATURE_UPDATE = "feature_update"  # Обновление функций
    COUPON_REDEEMED = "coupon_redeemed"  # Купон использован
    COUPON_EXPIRED = "coupon_expired"  # Купон истек
    SURVEY_INVITATION = "survey_invitation"  # Приглашение в опрос

    # Системные
    MAINTENANCE = "maintenance"  # Техобслуживание
    MAINTENANCE_SCHEDULED = "maintenance_scheduled"  # объявлено заранее обслуживание
    MAINTENANCE_COMPLETED = "maintenance_completed"  # завершено обслуживание
    SERVER_DOWN = "server_down"  # Сервер выключен (приостановлен)
    SERVER_UP = "server_up"  # Сервер включен
    SERVER_RECOVERED = "server_recovered"  # Сервер восстановлен
    UPDATE_DEPLOYED = "update_deployed"  # Обновление развернуто (деплои)
    SECURITY = "security"  # Безопасность
    PASSWORD_CHANGED = "password_changed"  # Пароль изменен
    PASSWORD_RESET_REQUEST = "password_reset_request"  # Запрос на сброс пароля
    TWO_FACTOR_ENABLED = (
        "two_factor_enabled"  # 2FA включен (двухфакторная аутентификация)
    )
    TWO_FACTOR_DISABLED = "two_factor_disabled"  # 2FA отключен
    ACCOUNT_LOCKED = "account_locked"  # Аккаунт заблокирован
    ACCOUNT_UNLOCKED = "account_unlocked"  # Аккаунт разблокирован


class Notification(BaseModelABC):
    """
    Модель уведомления пользователя
    """

    __table_args__ = (
        UniqueConstraint(
            "telegram_id", "notification_type", name="uq_notification_user_type"
        ),
    )

    # ID пользователя в Telegram
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
        comment="ID пользователя в Telegram",
    )

    # Тип уведомления
    notification_type: Mapped[NotificationType] = mapped_column(
        String(50),
        primary_key=True,
        nullable=False,
        comment="Тип уведомления",
    )

    # Время последнего уведомления
    last_notification_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
        server_default=func.now(),
        comment="Время последнего уведомления",
    )

    # Количество отправленных уведомлений
    notification_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Количество отправленных уведомлений",
    )

    # Флаг успешной доставки последнего уведомления
    last_delivery_success: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Успешно ли доставлено последнее уведомление",
    )

    # Следующее запланированное время уведомления
    next_notification_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
        comment="Время следующего уведомления",
    )

    # Флаг активности уведомлений
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Активны ли уведомления данного типа",
    )

    # Настройки частоты (часы между уведомлениями)
    frequency_hours: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=24,
        comment="Минимальный интервал между уведомлениями (часы)",
    )

    # Дополнительные данные уведомления
    notification_data: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Данные последнего уведомления",
    )

    # Язык уведомления
    language: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
        default="ru",
        comment="Язык уведомления",
    )

    # Канал доставки
    delivery_channel: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        default="telegram",
        comment="Канал доставки (telegram, email, push)",
    )

    # История ошибок
    error_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Количество ошибок доставки",
    )

    last_error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Последняя ошибка доставки",
    )

    # Связи
    user = relationship("User", back_populates="notifications")

    def __repr__(self) -> str:
        return (
            f"<Notification(telegram_id={self.telegram_id}, type={self.notification_type}, "
            f"last_time={self.last_notification_time})>"
        )

    @property
    def hours_since_last(self) -> float:
        """Часов с последнего уведомления"""
        delta = datetime.now() - self.last_notification_time
        return delta.total_seconds() / 3600

    @property
    def can_send_now(self) -> bool:
        """Можно ли отправить уведомление сейчас"""
        if not self.is_active:
            return False
        return self.hours_since_last >= self.frequency_hours

    @property
    def time_until_next(self) -> Optional[float]:
        """Часов до следующего возможного уведомления"""
        if self.next_notification_time:
            delta = self.next_notification_time - datetime.now()
            if delta.total_seconds() > 0:
                return delta.total_seconds() / 3600

        remaining = self.frequency_hours - self.hours_since_last
        return max(0, remaining)

    def update_notification_time(
        self, success: bool = True, error_message: Optional[str] = None
    ):
        """
        Обновить время и статус уведомления
        :param success: Успешно ли доставлено
        :param error_message: Сообщение об ошибке
        """
        self.last_notification_time = datetime.now()
        self.notification_count += 1
        self.last_delivery_success = success

        if success:
            self.error_count = 0
            self.last_error_message = None
        else:
            self.error_count += 1
            self.last_error_message = error_message

            # Деактивируем после 5 ошибок подряд
            if self.error_count >= 5:
                self.is_active = False

    def schedule_next(self, hours: Optional[int] = None):
        """
        Запланировать следующее уведомление
        :param hours: Через сколько часов (если не указано - используется frequency_hours)
        """
        hours = hours or self.frequency_hours
        self.next_notification_time = datetime.now() + timedelta(hours=hours)
