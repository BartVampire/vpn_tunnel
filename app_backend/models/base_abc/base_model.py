import datetime

from sqlalchemy import DateTime, MetaData, func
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
    )

    # Дата и время обновления записи в базе данных
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),  # pylint: disable=E1102
        onupdate=func.now(),  # pylint: disable=E1102
        nullable=False,
    )
