"""Добавление таблицы Купоны

Revision ID: dc5ba089aaec
Revises: 3753077f2b5a
Create Date: 2025-07-09 13:53:53.209974

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "dc5ba089aaec"
down_revision: Union[str, Sequence[str], None] = "3753077f2b5a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "coupons",
        sa.Column(
            "code",
            sa.String(length=50),
            nullable=False,
            comment="Уникальный код купона",
        ),
        sa.Column(
            "coupon_type",
            sa.String(length=20),
            nullable=False,
            comment="Тип купона",
        ),
        sa.Column(
            "amount",
            sa.Integer(),
            nullable=False,
            comment="Значение купона (рубли или проценты)",
        ),
        sa.Column(
            "days",
            sa.Integer(),
            nullable=True,
            comment="Количество дней для продления",
        ),
        sa.Column(
            "usage_limit",
            sa.Integer(),
            nullable=False,
            comment="Общий лимит использований",
        ),
        sa.Column(
            "usage_count",
            sa.Integer(),
            nullable=False,
            comment="Количество использований",
        ),
        sa.Column(
            "usage_limit_per_user",
            sa.Integer(),
            nullable=False,
            comment="Лимит использований на пользователя",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            comment="Статус купона",
        ),
        sa.Column(
            "is_used",
            sa.Boolean(),
            nullable=False,
            comment="Полностью использован",
        ),
        sa.Column(
            "valid_from",
            sa.DateTime(),
            nullable=True,
            comment="Начало действия купона",
        ),
        sa.Column(
            "valid_until",
            sa.DateTime(),
            nullable=True,
            comment="Окончание действия купона",
        ),
        sa.Column(
            "min_amount",
            sa.Integer(),
            nullable=True,
            comment="Минимальная сумма заказа",
        ),
        sa.Column(
            "max_discount",
            sa.Integer(),
            nullable=True,
            comment="Максимальная скидка (для процентных купонов)",
        ),
        sa.Column(
            "allowed_tariff_ids",
            sa.JSON(),
            nullable=True,
            comment="Разрешенные тарифы (null = все)",
        ),
        sa.Column(
            "allowed_tariff_groups",
            sa.JSON(),
            nullable=True,
            comment="Разрешенные группы тарифов",
        ),
        sa.Column("description", sa.Text(), nullable=True, comment="Описание купона"),
        sa.Column(
            "created_by",
            sa.BigInteger(),
            nullable=True,
            comment="ID создателя купона",
        ),
        sa.Column(
            "partner_id",
            sa.BigInteger(),
            nullable=True,
            comment="ID партнера (для партнерских купонов)",
        ),
        sa.Column(
            "partner_commission",
            sa.Integer(),
            nullable=True,
            comment="Комиссия партнера в процентах",
        ),
        sa.Column(
            "coupon_metadata",
            sa.JSON(),
            nullable=True,
            comment="Дополнительные данные",
        ),
        sa.Column(
            "is_public",
            sa.Boolean(),
            nullable=False,
            comment="Публичный купон",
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_coupons")),
    )
    op.create_index(op.f("ix_coupons_code"), "coupons", ["code"], unique=True)
    op.create_index(op.f("ix_coupons_id"), "coupons", ["id"], unique=True)
    op.create_index(op.f("ix_coupons_status"), "coupons", ["status"], unique=False)
    op.create_index(
        op.f("ix_coupons_valid_until"),
        "coupons",
        ["valid_until"],
        unique=False,
    )
    op.create_table(
        "coupon_usages",
        sa.Column("coupon_id", sa.Integer(), nullable=False, comment="ID купона"),
        sa.Column(
            "user_id",
            sa.BigInteger(),
            nullable=False,
            comment="ID пользователя",
        ),
        sa.Column(
            "used_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Время использования",
        ),
        sa.Column(
            "payment_id",
            sa.Integer(),
            nullable=True,
            comment="ID связанного платежа",
        ),
        sa.Column(
            "discount_amount",
            sa.Integer(),
            nullable=True,
            comment="Примененная скидка",
        ),
        sa.Column(
            "original_amount",
            sa.Integer(),
            nullable=True,
            comment="Оригинальная сумма до скидки",
        ),
        sa.Column(
            "tariff_id",
            sa.Integer(),
            nullable=True,
            comment="ID тарифа при использовании",
        ),
        sa.Column(
            "coupon_usage_metadata",
            sa.JSON(),
            nullable=True,
            comment="Дополнительные данные использования купона",
        ),
        sa.Column(
            "ip_address",
            sa.String(length=45),
            nullable=True,
            comment="IP адрес при использовании",
        ),
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
            comment="Уникальный идентификатор записи",
        ),
        sa.ForeignKeyConstraint(
            ["coupon_id"],
            ["coupons.id"],
            name=op.f("fk_coupon_usages_coupon_id_coupons"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["payments.id"],
            name=op.f("fk_coupon_usages_payment_id_payments"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["tariff_id"],
            ["tariffs.id"],
            name=op.f("fk_coupon_usages_tariff_id_tariffs"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint(
            "coupon_id", "user_id", "id", name=op.f("pk_coupon_usages")
        ),
        sa.UniqueConstraint("coupon_id", "user_id", name="uq_coupon_user"),
    )
    op.create_index(op.f("ix_coupon_usages_id"), "coupon_usages", ["id"], unique=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_coupon_usages_id"), table_name="coupon_usages")
    op.drop_table("coupon_usages")
    op.drop_index(op.f("ix_coupons_valid_until"), table_name="coupons")
    op.drop_index(op.f("ix_coupons_status"), table_name="coupons")
    op.drop_index(op.f("ix_coupons_id"), table_name="coupons")
    op.drop_index(op.f("ix_coupons_code"), table_name="coupons")
    op.drop_table("coupons")
