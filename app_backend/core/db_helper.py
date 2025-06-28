from typing import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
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
        pool_timeout: float = 30.0,
        pool_recycle: int = 3600,
        pool_pre_ping: bool = True,
        retry_attempts: int = 3,
        retry_delay: float = 1.0,
    ):
        """
         Инициализация помощника БД:
        :param url: URL подключения к БД
        :param echo: Логирование SQL запросов
        :param echo_pool: Логирование пула соединений
        :param pool_size: Размер пула соединений
        :param max_overflow: Максимальное превышение пула
        :param pool_timeout: Таймаут получения соединения из пула
        :param pool_recycle: Время жизни соединения в секундах
        :param pool_pre_ping: Проверка соединения перед использованием
        :param retry_attempts: Количество попыток при ошибках
        :param retry_delay: Задержка между попытками
        """
        self.url = url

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
            except IntegrityError as exc:
                logger.error("Нарушение целостности данных", exc_info=exc)
                if session:
                    await session.rollback()
                raise exc
            except SQLAlchemyError as exc:
                logger.error("Ошибка БД, откатываю транзакцию", exc_info=exc)
                await session.rollback()  # явный rollback, даже если begin уже откатил
                raise exc
            except Exception as exc:
                # Неожиданные ошибки
                logger.error("Неожиданная ошибка при работе с БД", exc_info=exc)
                if session:
                    await session.rollback()
                raise
            finally:
                await session.close()

    # noinspection SqlNoDataSourceInspection
    async def get_table_sizes(self) -> dict[str, int]:
        """
        Получение размеров таблиц в БД (для PostgreSQL)

        :return: Словарь {имя_таблицы: размер_в_байтах}
        """
        if "postgresql" not in self.url:
            return {}

        query = """
                SELECT
                schemaname || '.' || tablename AS table_name,
                pg_total_relation_size(schemaname||'.'||tablename) AS size_bytes
                FROM pg_tables
                WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
                ORDER BY size_bytes DESC; \
                """

        async with self.session_getter() as session:
            result = await session.execute(text(query))
            return {row[0]: row[1] for row in result}


db_helper = DatabaseHelper(
    url=str(settings.db.url),  # URL для подключения к базе данных
    echo=settings.db.echo,  # Логирование SQL-запросов в консоль
    echo_pool=settings.db.echo_pool,  # Выводить логирование пула соединений
    pool_size=settings.db.pool_size,  # Размер количества соединений в пуле
    max_overflow=settings.db.max_overflow,  # Количество превышения пула соединений
)
