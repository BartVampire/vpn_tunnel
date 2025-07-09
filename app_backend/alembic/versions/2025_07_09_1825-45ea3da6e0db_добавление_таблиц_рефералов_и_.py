"""Добавление Таблиц Рефералов и Уведомления

Revision ID: 45ea3da6e0db
Revises: dc5ba089aaec
Create Date: 2025-07-09 18:25:01.660943

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "45ea3da6e0db"
down_revision: Union[str, Sequence[str], None] = "dc5ba089aaec"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "notifications",
        sa.Column(
            "telegram_id",
            sa.BigInteger(),
            nullable=False,
            comment="ID пользователя в Telegram",
        ),
        sa.Column(
            "notification_type",
            sa.String(length=50),
            nullable=False,
            comment="Тип уведомления",
        ),
        sa.Column(
            "last_notification_time",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Время последнего уведомления",
        ),
        sa.Column(
            "notification_count",
            sa.Integer(),
            nullable=False,
            comment="Количество отправленных уведомлений",
        ),
        sa.Column(
            "last_delivery_success",
            sa.Boolean(),
            nullable=False,
            comment="Успешно ли доставлено последнее уведомление",
        ),
        sa.Column(
            "next_notification_time",
            sa.DateTime(),
            nullable=True,
            comment="Время следующего уведомления",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            comment="Активны ли уведомления данного типа",
        ),
        sa.Column(
            "frequency_hours",
            sa.Integer(),
            nullable=False,
            comment="Минимальный интервал между уведомлениями (часы)",
        ),
        sa.Column(
            "notification_data",
            sa.JSON(),
            nullable=True,
            comment="Данные последнего уведомления",
        ),
        sa.Column(
            "language",
            sa.String(length=10),
            nullable=True,
            comment="Язык уведомления",
        ),
        sa.Column(
            "delivery_channel",
            sa.String(length=50),
            nullable=True,
            comment="Канал доставки (telegram, email, push)",
        ),
        sa.Column(
            "error_count",
            sa.Integer(),
            nullable=False,
            comment="Количество ошибок доставки",
        ),
        sa.Column(
            "last_error_message",
            sa.Text(),
            nullable=True,
            comment="Последняя ошибка доставки",
        ),
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
            comment="Уникальный идентификатор записи",
        ),
        sa.ForeignKeyConstraint(
            ["telegram_id"],
            ["users.telegram_id"],
            name=op.f("fk_notifications_telegram_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "telegram_id",
            "notification_type",
            "id",
            name=op.f("pk_notifications"),
        ),
        sa.UniqueConstraint(
            "telegram_id",
            "notification_type",
            name="uq_notification_user_type",
        ),
    )
    op.create_index(op.f("ix_notifications_id"), "notifications", ["id"], unique=True)
    op.create_table(
        "referrals",
        sa.Column(
            "referred_tg_id",
            sa.BigInteger(),
            nullable=False,
            comment="ID приглашенного пользователя",
        ),
        sa.Column(
            "referrer_tg_id",
            sa.BigInteger(),
            nullable=False,
            comment="ID пригласившего пользователя",
        ),
        sa.Column(
            "reward_issued",
            sa.Boolean(),
            nullable=False,
            comment="Выдана ли награда",
        ),
        sa.Column(
            "reward_issued_at",
            sa.DateTime(),
            nullable=True,
            comment="Время выдачи награды",
        ),
        sa.Column(
            "referrer_bonus",
            sa.Integer(),
            nullable=True,
            comment="Сумма бонуса реферера",
        ),
        sa.Column(
            "level",
            sa.Integer(),
            nullable=False,
            comment="Уровень в реферальной системе",
        ),
        sa.Column(
            "source",
            sa.String(length=100),
            nullable=True,
            comment="Источник привлечения (например, telegram_bot)",
        ),
        sa.Column(
            "referral_code",
            sa.String(length=50),
            nullable=True,
            comment="Использованный реферальный код",
        ),
        sa.Column(
            "registration_ip",
            sa.String(length=45),
            nullable=True,
            comment="IP адрес при регистрации реферала",
        ),
        sa.Column(
            "referral_metadata",
            sa.JSON(),
            nullable=True,
            comment="Дополнительные данные",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Дата и время создания записи",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Дата и время последнего обновления",
        ),
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
            comment="Уникальный идентификатор записи",
        ),
        sa.ForeignKeyConstraint(
            ["referred_tg_id"],
            ["users.telegram_id"],
            name=op.f("fk_referrals_referred_tg_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["referrer_tg_id"],
            ["users.telegram_id"],
            name=op.f("fk_referrals_referrer_tg_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "referred_tg_id", "referrer_tg_id", "id", name=op.f("pk_referrals")
        ),
        sa.UniqueConstraint("referred_tg_id", name="uq_referral_referred"),
    )
    op.create_index(op.f("ix_referrals_id"), "referrals", ["id"], unique=True)
    op.create_index(
        op.f("ix_referrals_referral_code"),
        "referrals",
        ["referral_code"],
        unique=False,
    )
    op.create_index(
        op.f("ix_referrals_reward_issued"),
        "referrals",
        ["reward_issued"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_referrals_reward_issued"), table_name="referrals")
    op.drop_index(op.f("ix_referrals_referral_code"), table_name="referrals")
    op.drop_index(op.f("ix_referrals_id"), table_name="referrals")
    op.drop_table("referrals")
    op.drop_index(op.f("ix_notifications_id"), table_name="notifications")
    op.drop_table("notifications")
