from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import ConfigDict, Field, model_validator
from schemas.base_schemas import BaseModelSchema


class ReferralBaseSchema(BaseModelSchema):
    """Базовая схема реферальной связи"""

    referred_tg_id: int = Field(
        ...,
        description="ID приглашенного пользователя",
        gt=0,
        examples=[123456789],
    )
    referrer_tg_id: int = Field(
        ...,
        description="ID пригласившего пользователя",
        gt=0,
        examples=[987654321],
    )

    @model_validator(mode="after")
    def validate_not_self_referral(self):
        """Проверка что пользователь не приглашает сам себя"""
        if self.referred_tg_id == self.referrer_tg_id:
            raise ValueError("Пользователь не может пригласить сам себя")
        return self


class ReferralCreateSchema(ReferralBaseSchema):
    """Схема для создания реферальной связи"""

    source: Optional[str] = Field(
        None,
        description="Источник привлечения",
        max_length=100,
        examples=["telegram_bot", "web_app", "landing"],
    )
    referral_code: Optional[str] = Field(
        None,
        description="Использованный реферальный код",
        max_length=50,
        examples=["FRIEND123", "PARTNER_ABC"],
    )
    registration_ip: Optional[str] = Field(
        None,
        description="IP адрес при регистрации",
        max_length=45,
        examples=["192.168.1.1"],
    )
    referral_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Дополнительные данные реферальной связи",
        examples=[{"utm_source": "telegram", "device": "mobile"}],
    )


class ReferralUpdateSchema(BaseModelSchema):
    """Схема для обновления реферальной связи"""

    model_config = ConfigDict(validate_assignment=True)

    reward_issued: Optional[bool] = Field(
        None,
        description="Выдана ли награда",
    )
    referrer_bonus: Optional[float] = Field(
        None,
        description="Сумма бонуса",
        ge=0,
    )
    referral_metadata: Optional[Dict[str, Any]] = Field(
        None,
        description="Метаданные реферальной связи",
    )


class ReferralResponseSchema(ReferralBaseSchema):
    """Схема ответа с данными реферальной связи"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="ID записи")
    reward_issued: bool = Field(..., description="Выдана ли награда")
    reward_issued_at: Optional[datetime] = Field(
        None, description="Время выдачи награды"
    )
    referrer_bonus: Optional[float] = Field(None, description="Сумма бонуса")
    level: int = Field(..., description="Уровень в системе")
    source: Optional[str] = Field(None, description="Источник")
    referral_code: Optional[str] = Field(None, description="Реферальный код")
    registration_ip: Optional[str] = Field(None, description="IP регистрации")
    referral_metadata: Optional[Dict[str, Any]] = Field(
        None, description="Метаданные реферальной связи"
    )
    created_at: datetime = Field(..., description="Дата создания")
    updated_at: datetime = Field(..., description="Дата обновления")

    # Вычисляемые поля
    days_since_registration: int = Field(None, description="Дней с регистрации")

    @model_validator(mode="after")
    def set_computed_fields(self):
        """Установка вычисляемых полей"""
        self.days_since_registration = (datetime.now() - self.created_at).days
        return self


class ReferralStatsSchema(BaseModelSchema):
    """Схема статистики рефералов"""

    total_referrals: int = Field(0, description="Всего рефералов")
    active_referrals: int = Field(0, description="Активных рефералов")
    referrals_by_level: Dict[int, Dict[str, int]] = Field(
        default_factory=dict,
        description="Рефералы по уровням",
        examples=[{1: {"total": 10, "active": 8}, 2: {"total": 50, "active": 30}}],
    )
    total_referral_bonus: float = Field(0.0, description="Общая сумма бонусов")

    # Дополнительная статистика
    conversion_rate: float = Field(0.0, description="Конверсия в активных")
    average_bonus_per_referral: float = Field(0.0, description="Средний бонус")
    top_level_reached: int = Field(0, description="Максимальный достигнутый уровень")

    @model_validator(mode="after")
    def calculate_rates(self):
        """Расчет показателей"""
        if self.total_referrals > 0:
            self.conversion_rate = round(
                self.active_referrals / self.total_referrals * 100, 2
            )
            self.average_bonus_per_referral = (
                round(self.total_referral_bonus / self.active_referrals, 2)
                if self.active_referrals > 0
                else 0.0
            )

        if self.referrals_by_level:
            self.top_level_reached = max(self.referrals_by_level.keys())

        return self


class TopReferrerSchema(BaseModelSchema):
    """Схема топ реферера"""

    referrer_tg_id: int = Field(..., description="ID реферера")
    referral_count: int = Field(..., description="Количество рефералов")
    active_count: int = Field(0, description="Активных рефералов")
    total_bonus: float = Field(0.0, description="Общий бонус")
    position: int = Field(..., description="Позиция в рейтинге")

    # Информация о пользователе (опционально)
    username: Optional[str] = Field(None, description="Username")
    first_name: Optional[str] = Field(None, description="Имя")


class ReferralTreeNodeSchema(BaseModelSchema):
    """Схема узла дерева рефералов"""

    telegram_id: int = Field(..., description="ID пользователя")
    level: int = Field(..., description="Уровень")
    reward_issued: bool = Field(..., description="Выдана ли награда")
    registration_date: datetime = Field(..., description="Дата регистрации")
    children: List["ReferralTreeNodeSchema"] = Field(
        default_factory=list,
        description="Дочерние рефералы",
    )

    # Информация о пользователе
    username: Optional[str] = Field(None, description="Username")
    total_payments: float = Field(0.0, description="Сумма платежей")
