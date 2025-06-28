import datetime

from sqlalchemy import Boolean, DateTime, MetaData, func
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import (DeclarativeBase, Mapped, declared_attr,
                            mapped_column)

from core import settings
from utils import camel_case_to_snake_case


class BaseModelABC(AsyncAttrs, DeclarativeBase):
    """
    Базовый класс для всех моделей базы данных
    Поля:
        id: Идентификатор записи в базе данных
    """

    __abstract__ = (
        True  # Указываем, что класс является абстрактным (не создается в базе данных)
    )

    # Идентификатор записи в базе данных
    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
        nullable=False,
        unique=True,
        comment="Уникальный идентификатор записи",
    )

    metadata = MetaData(
        naming_convention=settings.db.naming_convention
    )  # Настройки названий колонок

    @declared_attr.directive
    def __tablename__(self) -> str:
        """
        Имя таблицы в базе данных по названию класса модели
        """
        # Преобразует имя класса в нижнее подчеркивание (snake_case)
        return f"{camel_case_to_snake_case(self.__name__)}s"


class BaseExtendedModelABC(BaseModelABC):
    """
    Расширенный базовый класс для всех моделей базы данных
    Поля:
        id: Идентификатор записи в базе данных
        created_at: Дата и время создания записи в базе данных
        updated_at: Дата и время обновления записи в базе данных
    """

    __abstract__ = (
        True  # Указываем, что класс является абстрактным (не создается в базе данных)
    )

    # Дата и время создания записи в базе данных
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),  # pylint: disable=E1102
        nullable=False,
        comment="Дата и время создания записи",
    )

    # Дата и время обновления записи в базе данных
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),  # pylint: disable=E1102
        onupdate=func.now(),  # pylint: disable=E1102
        nullable=False,
        comment="Дата и время последнего обновления",
    )


class BaseSoftDeleteModelABC(BaseExtendedModelABC):
    """
    Базовый класс с поддержкой soft delete (мягкого удаления)
    Поля:
        is_deleted: Флаг мягкого удаления
        deleted_at: Дата и время удаления
    """

    __abstract__ = True

    # Флаг soft delete (мягкое удаление)
    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True,
        comment="Флаг мягкого удаления",
    )

    # Время удаления
    deleted_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True, comment="Дата и время удаления"
    )

    def soft_delete(self) -> None:
        """Выполнить soft delete объекта (поставить is_deleted в True)"""
        self.is_deleted = True
        self.deleted_at = datetime.datetime.now()

    def restore(self) -> None:
        """Восстановить soft deleted объект"""
        self.is_deleted = False
        self.deleted_at = None
