"""Добавление таблицы Tracking_Source

Revision ID: 5def92dbde21
Revises: 6f5ec42c0ee0
Create Date: 2025-07-01 10:57:21.106954

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "5def92dbde21"
down_revision: Union[str, Sequence[str], None] = "6f5ec42c0ee0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "tracking_sources",
        sa.Column(
            "name",
            sa.String(length=255),
            nullable=False,
            comment="Название источника трафика",
        ),
        sa.Column(
            "code",
            sa.String(length=50),
            nullable=False,
            comment="Уникальный код источника (используется в ссылках)",
        ),
        sa.Column(
            "source_type",
            sa.String(length=50),
            nullable=False,
            comment="Тип источника трафика",
        ),
        sa.Column(
            "created_by",
            sa.BigInteger(),
            nullable=False,
            comment="ID пользователя, создавшего источник",
        ),
        sa.Column(
            "description",
            sa.String(length=500),
            nullable=True,
            comment="Описание источника",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            comment="Активен ли источник",
        ),
        sa.Column(
            "utm_source",
            sa.String(length=100),
            nullable=True,
            comment="UTM Source параметр",
        ),
        sa.Column(
            "utm_medium",
            sa.String(length=100),
            nullable=True,
            comment="UTM Medium параметр",
        ),
        sa.Column(
            "utm_campaign",
            sa.String(length=100),
            nullable=True,
            comment="UTM Campaign параметр",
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tracking_sources")),
    )
    op.create_index(
        op.f("ix_tracking_sources_code"),
        "tracking_sources",
        ["code"],
        unique=True,
    )
    op.create_index(
        op.f("ix_tracking_sources_id"), "tracking_sources", ["id"], unique=True
    )
    op.add_column(
        "users",
        sa.Column(
            "source_code",
            sa.String(),
            nullable=True,
            comment="Источник трафика (код)",
        ),
    )
    op.create_foreign_key(
        op.f("fk_users_source_code_tracking_sources"),
        "users",
        "tracking_sources",
        ["source_code"],
        ["code"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        op.f("fk_users_source_code_tracking_sources"),
        "users",
        type_="foreignkey",
    )
    op.drop_column("users", "source_code")
    op.drop_index(op.f("ix_tracking_sources_id"), table_name="tracking_sources")
    op.drop_index(op.f("ix_tracking_sources_code"), table_name="tracking_sources")
    op.drop_table("tracking_sources")
