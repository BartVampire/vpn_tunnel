# pylint: disable=E1136
from enum import Enum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base_abc import BaseExtendedModelABC

if TYPE_CHECKING:
    from models.user import User


class TrackingSourceType(str, Enum):
    """Типы источников трафика"""

    ORGANIC = "organic"  # Органический трафик
    REFERRAL = "referral"  # Реферальная программа
    SOCIAL = "social"  # Социальные сети
    PAID = "paid"  # Платная реклама
    INFLUENCER = "influencer"  # Инфлюенсеры
    PARTNERSHIP = "partnership"  # Партнёрства
    OTHER = "other"  # Другое


class TrackingSource(BaseExtendedModelABC):
    """
    Модель источника трафика для отслеживания откуда приходят пользователи
    """

    name: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="Название источника трафика"
    )
    code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        comment="Уникальный код источника (используется в ссылках)",
    )
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=TrackingSourceType.OTHER,
        comment="Тип источника трафика",
    )
    created_by: Mapped[int] = mapped_column(
        BigInteger, nullable=False, comment="ID пользователя, создавшего источник"
    )
    description: Mapped[Optional[str]] = mapped_column(
        String(500), nullable=True, comment="Описание источника"
    )
    is_active: Mapped[bool] = mapped_column(default=True, comment="Активен ли источник")

    utm_source: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True, comment="UTM Source параметр"
    )
    utm_medium: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True, comment="UTM Medium параметр"
    )
    utm_campaign: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True, comment="UTM Campaign параметр"
    )

    # Связи
    users: Mapped[list["User"]] = relationship(
        "User",
        back_populates="tracking_source",
        foreign_keys="User.source_code",
        primaryjoin="TrackingSource.code == User.source_code",
        viewonly=True,
    )
