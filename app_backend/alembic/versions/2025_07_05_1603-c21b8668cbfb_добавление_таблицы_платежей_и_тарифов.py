"""Добавление таблицы Платежей и Тарифов

Revision ID: c21b8668cbfb
Revises: 5def92dbde21
Create Date: 2025-07-05 16:03:50.371407

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c21b8668cbfb"
down_revision: Union[str, Sequence[str], None] = "5def92dbde21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "tariffs",
        sa.Column(
            "name",
            sa.String(length=255),
            nullable=False,
            comment="Название тарифа",
        ),
        sa.Column(
            "group_code",
            sa.String(length=100),
            nullable=False,
            comment="Код группы тарифов",
        ),
        sa.Column(
            "period",
            sa.String(length=20),
            nullable=False,
            comment="Период тарифа",
        ),
        sa.Column(
            "duration_days",
            sa.Integer(),
            nullable=False,
            comment="Длительность в днях",
        ),
        sa.Column("price_rub", sa.Integer(), nullable=False, comment="Цена в рублях"),
        sa.Column("prices", sa.JSON(), nullable=True, comment="Цены в других валютах"),
        sa.Column(
            "traffic_limit",
            sa.BigInteger(),
            nullable=True,
            comment="Лимит трафика в байтах",
        ),
        sa.Column(
            "device_limit",
            sa.Integer(),
            nullable=True,
            comment="Лимит устройств",
        ),
        sa.Column(
            "speed_limit_mbps",
            sa.Integer(),
            nullable=True,
            comment="Лимит скорости в Мбит/с",
        ),
        sa.Column("description", sa.Text(), nullable=True, comment="Описание тарифа"),
        sa.Column("features", sa.JSON(), nullable=True, comment="Особенности тарифа"),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            comment="Активен ли тариф",
        ),
        sa.Column(
            "is_visible",
            sa.Boolean(),
            nullable=False,
            comment="Видим ли тариф пользователям",
        ),
        sa.Column("is_trial", sa.Boolean(), nullable=False, comment="Пробный тариф"),
        sa.Column(
            "sort_order",
            sa.Integer(),
            nullable=False,
            comment="Порядок сортировки",
        ),
        sa.Column(
            "discount_percent",
            sa.Integer(),
            nullable=True,
            comment="Скидка в процентах",
        ),
        sa.Column(
            "old_price_rub",
            sa.Integer(),
            nullable=True,
            comment="Старая цена в рублях",
        ),
        sa.Column(
            "tariff_metadata",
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tariffs")),
        sa.UniqueConstraint("group_code", "sort_order", name="uq_tariff_group_sort"),
    )
    op.create_index(
        op.f("ix_tariffs_group_code"), "tariffs", ["group_code"], unique=False
    )
    op.create_index(op.f("ix_tariffs_id"), "tariffs", ["id"], unique=True)
    op.create_index(
        op.f("ix_tariffs_is_active"), "tariffs", ["is_active"], unique=False
    )
    op.create_table(
        "payments",
        sa.Column(
            "telegram_id",
            sa.BigInteger(),
            nullable=False,
            comment="ID пользователя в Telegram",
        ),
        sa.Column(
            "amount",
            sa.DECIMAL(precision=10, scale=2),
            nullable=False,
            comment="Сумма платежа",
        ),
        sa.Column(
            "currency",
            sa.String(length=6),
            nullable=False,
            comment="Валюта платежа (ISO 4217)",
        ),
        sa.Column(
            "payment_system",
            sa.String(length=50),
            nullable=False,
            comment="Платежная система",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            comment="Статус платежа",
        ),
        sa.Column(
            "external_payment_id",
            sa.String(length=255),
            nullable=True,
            comment="ID платежа во внешней платежной системе",
        ),
        sa.Column("tariff_id", sa.Integer(), nullable=True, comment="ID тарифа"),
        sa.Column("description", sa.Text(), nullable=True, comment="Описание платежа"),
        sa.Column(
            "payment_metadata",
            sa.JSON(),
            nullable=True,
            comment="Дополнительные данные платежа",
        ),
        sa.Column(
            "ip_address",
            sa.String(length=45),
            nullable=True,
            comment="IP адрес плательщика",
        ),
        sa.Column("is_test", sa.Boolean(), nullable=False, comment="Тестовый платеж"),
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
            ["tariff_id"],
            ["tariffs.id"],
            name=op.f("fk_payments_tariff_id_tariffs"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["telegram_id"],
            ["users.telegram_id"],
            name=op.f("fk_payments_telegram_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payments")),
    )
    op.create_index(
        op.f("ix_payments_external_payment_id"),
        "payments",
        ["external_payment_id"],
        unique=True,
    )
    op.create_index(op.f("ix_payments_id"), "payments", ["id"], unique=True)
    op.create_index(op.f("ix_payments_status"), "payments", ["status"], unique=False)
    op.create_index(
        op.f("ix_payments_telegram_id"),
        "payments",
        ["telegram_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_payments_telegram_id"), table_name="payments")
    op.drop_index(op.f("ix_payments_status"), table_name="payments")
    op.drop_index(op.f("ix_payments_id"), table_name="payments")
    op.drop_index(op.f("ix_payments_external_payment_id"), table_name="payments")
    op.drop_table("payments")
    op.drop_index(op.f("ix_tariffs_is_active"), table_name="tariffs")
    op.drop_index(op.f("ix_tariffs_id"), table_name="tariffs")
    op.drop_index(op.f("ix_tariffs_group_code"), table_name="tariffs")
    op.drop_table("tariffs")
