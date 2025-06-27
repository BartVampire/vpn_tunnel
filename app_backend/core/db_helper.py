from typing import AsyncGenerator

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (AsyncEngine, AsyncSession,
                                    async_sessionmaker, create_async_engine)

from core.structlog_config import log as logger

from .config import settings


class DatabaseHelper:
    """
    Класс для работы с базой данных SQLAlchemy
    """

    def __init__(
        self,
        url: str,  # URL для подключения к базе данных
        echo: bool = False,  # Логирование SQL-запросов в консоль
        echo_pool: bool = False,  # Выводить логирование пула соединений
        pool_size: int = 5,  # Размер количества соединений в пуле
        max_overflow: int = 10,  # Количество превышения пула соединений
    ):
        self.engine: AsyncEngine = create_async_engine(
            url=url,
            echo=echo,
            echo_pool=echo_pool,
            pool_size=pool_size,
            max_overflow=max_overflow,
        )

        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self.engine,  # Привязка к создаваемым сессиям к базе данных
            autoflush=False,
            autocommit=False,  # Автоматически коммитить изменения в БД при закрытии сессии
            expire_on_commit=False,  # Сами следим за изменениями в БД
        )  # Создание фабрики сессий для асинхронной работы с БД

    async def dispose(self) -> None:  # Закрытие соединения с базой данных
        """
        Закрывает соединение с базой данных.

        Этот метод завершает все активные подключения к базе данных, освобождая
        ресурсы, связанные с соединением. Рекомендуется вызывать этот метод
        при завершении работы приложения или при необходимости закрыть соединение.

        :return: None
        """
        await self.engine.dispose()  # Закрытие подключения к БД

    async def session_getter(
        self,
    ) -> AsyncGenerator[AsyncSession, None]:  # Асинхронный генератор сессий
        """
        Асинхронный генератор для получения сессий базы данных.

        Этот метод создает новую сессию базы данных и управляет ее жизненным циклом.
        Он автоматически начинает транзакцию и обеспечивает откат в случае ошибки.
        Сессия будет закрыта после завершения работы с ней.

        :yield: AsyncSession — асинхронная сессия базы данных для выполнения операций.
        :raises SQLAlchemyError: Если возникает ошибка при работе с базой данных,
                                 транзакция будет откатана, и ошибка будет повторно вызвана.
        :return: AsyncGenerator — асинхронный генератор сессий
        """
        async with self.session_factory() as session:  # Создание сессии
            try:
                async with session.begin():  # BEGIN … COMMIT/ROLLBACK
                    yield session
            except SQLAlchemyError as exc:
                logger.error("Ошибка БД, откатываю транзакцию", exc_info=exc)
                await session.rollback()  # явный rollback, даже если begin уже откатил
                raise exc
            finally:
                await session.close()


db_helper = DatabaseHelper(
    url=str(settings.db.url),  # URL для подключения к базе данных
    echo=settings.db.echo,  # Логирование SQL-запросов в консоль
    echo_pool=settings.db.echo_pool,  # Выводить логирование пула соединений
    pool_size=settings.db.pool_size,  # Размер количества соединений в пуле
    max_overflow=settings.db.max_overflow,  # Количество превышения пула соединений
)
