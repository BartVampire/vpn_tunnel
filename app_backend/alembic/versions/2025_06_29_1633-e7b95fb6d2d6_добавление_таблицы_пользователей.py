"""Добавление таблицы пользователей

Revision ID: e7b95fb6d2d6
Revises:
Create Date: 2025-06-29 16:33:27.312915

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e7b95fb6d2d6"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "users",
        sa.Column(
            "uuid",
            sa.Uuid(),
            nullable=False,
            comment="Уникальный идентификатор пользователя",
        ),
        sa.Column(
            "telegram_id",
            sa.BigInteger(),
            nullable=False,
            comment="ID пользователя в Telegram",
        ),
        sa.Column(
            "username",
            sa.String(length=255),
            nullable=True,
            comment="Имя пользователя (ник @username)",
        ),
        sa.Column("last_name", sa.String(), nullable=True, comment="Фамилия"),
        sa.Column("first_name", sa.String(), nullable=True, comment="Имя"),
        sa.Column(
            "language_code",
            sa.String(length=32),
            nullable=True,
            comment="Код языка",
        ),
        sa.Column("is_bot", sa.Boolean(), nullable=False, comment="Является ботом"),
        sa.Column(
            "is_superuser",
            sa.Boolean(),
            nullable=False,
            comment="Является ли админом",
        ),
        sa.Column(
            "is_moderator",
            sa.Boolean(),
            nullable=False,
            comment="Является ли модератором",
        ),
        sa.Column("balance", sa.Float(), nullable=False, comment="Баланс"),
        sa.Column(
            "trial",
            sa.Integer(),
            nullable=False,
            comment="Использованные пробные дни",
        ),
        sa.Column(
            "phone_number",
            sa.String(length=25),
            nullable=True,
            comment="Номер телефона",
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            comment="Флаг мягкого удаления",
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(),
            nullable=True,
            comment="Дата и время удаления",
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("uuid", name=op.f("uq_users_uuid")),
    )
    op.create_index(op.f("ix_users_id"), "users", ["id"], unique=True)
    op.create_index(op.f("ix_users_is_deleted"), "users", ["is_deleted"], unique=False)
    op.create_index(
        op.f("ix_users_phone_number"), "users", ["phone_number"], unique=True
    )
    op.create_index(op.f("ix_users_telegram_id"), "users", ["telegram_id"], unique=True)
    op.create_index(op.f("ix_users_username"), "users", ["username"], unique=False)
    # ### end Alembic commands ###


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_users_username"), table_name="users")
    op.drop_index(op.f("ix_users_telegram_id"), table_name="users")
    op.drop_index(op.f("ix_users_phone_number"), table_name="users")
    op.drop_index(op.f("ix_users_is_deleted"), table_name="users")
    op.drop_index(op.f("ix_users_id"), table_name="users")
    op.drop_table("users")
