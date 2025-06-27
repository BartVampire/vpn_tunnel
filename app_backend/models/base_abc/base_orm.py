from typing import Any, Generic, Sequence, Type, TypeVar

from fastapi import HTTPException, status
from sqlalchemy import Executable, Result, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from core import log as logger
from models.base_abc import BaseModelABC
from schemas import BaseModelSchema

# Определяем переменную типа M, которая может быть любым классом, наследующим от BaseModelABC
M = TypeVar("M", bound=BaseModelABC)
# Определяем переменную типа S, которая может быть любым классом, наследующим от BaseModelSchema
S = TypeVar("S", bound=BaseModelSchema)


class BaseORM(Generic[M]):
    """
    Базовый класс для CRUD операций.
    Классы, определенные для CRUD операций, должны наследоваться от этого класса.
    В model (M) передается модель, которая будет использоваться для операций CRUD.
    В schema (S) передается схема, которая будет использоваться для сериализации и десериализации данных.
    """

    model: Type[M]

    def __init__(self, session: AsyncSession):

        if self.model is BaseModelABC:
            message = f"Вам необходимо переопределить класс {self.__class__.__name__} для работы с моделями"
            raise TypeError(message)
        if not issubclass(self.model, BaseModelABC):
            message = f"Переданный класс должен наследоваться от {BaseModelABC.__name__}, но он наследует от {self.model.__name__}"
            raise TypeError(message)
        # Сохраняем сессию
        self.session = session
        # Сохраняем логгер
        self.logger = logger

    async def _commit(self) -> None:
        """
        Фиксирует текущую транзакцию в базе данных.

        Этот метод пытается зафиксировать текущую сессию. Если фиксация не удалась из-за
        ошибки SQLAlchemy, сессия откатывается для поддержания целостности данных.
        Сообщение об ошибке записывается в журнал, и возникает исключение HTTPException
        с кодом 500, чтобы указать на внутреннюю ошибку сервера.

        Исключения:
            HTTPException: Если операция фиксации не удалась, указывая на ошибку
            в процессе фиксации транзакции.
        """
        try:
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            self.logger.error("Commit не удался, выполнен rollback", exc_info=exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Ошибка при коммите транзакции",
            ) from exc

    async def get_by_id(self, object_id: int) -> M | None:
        """
        Базовый метод для получения объекта по его id в базе данных
        :param object_id: Идентификатор объекта в базе данных
        :return: Объект модели или None
        """
        query: Executable = select(self.model).where(self.model.id == object_id)
        result: Result = await self.session.execute(query)
        db_object: M | None = result.scalars().one_or_none()
        if not db_object:
            self.logger.warning(
                "Объект не найден в базе данных",
                extra={
                    "object_id": object_id,
                    "model": self.model.__name__,
                },
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Объект с ID {object_id} не найден в модели {self.model.__name__}.",
            )
        return db_object

    async def create_object(self, schema: S) -> M:
        """
        Базовый метод для создания объекта в базе данных
        :param schema: Схема объекта для создания в базе данных
        :return: Объект модели
        """
        new_object: M = self.model(**schema.model_dump())
        self.session.add(new_object)
        await self.session.flush()
        await self.session.refresh(new_object)
        return new_object

    async def update_object(self, object_id: int, schema: S) -> M:
        """
        Базовый метод для обновления объекта в базе данных
        :param object_id: Идентификатор объекта в базе данных
        :param schema: Схема объекта для обновления в базе данных
        :return: Обновленный объект модели
        """
        model = await self.get_by_id(object_id)
        if model:
            for key, value in schema.model_dump().items():
                setattr(model, key, value)
        await self.session.flush()
        return model

    async def delete_object(self, object_id: int) -> None:
        """
        Базовый метод для удаления объекта в базе данных
        :param object_id: Идентификатор объекта в базе данных
        :return: None
        """
        model = await self.get_by_id(object_id)
        if model:
            await self.session.delete(model)
        await self.session.flush()

    async def get_all_objects(
        self,
        *,
        filters: dict[str, Any] | None = None,
        limit: int = 50,
        offset: int = 0,
        order_by: Any | None = None,
    ) -> Sequence[M]:
        """
        Получает все объекты из базы данных с возможностью фильтрации,
        пагинации и сортировки.

        :param filters: Словарь с условиями фильтрации для выборки объектов.
                    Ключи представляют собой названия полей, а значения —
                    соответствующие значения для фильтрации.
                    Если None, фильтрация не применяется.
        :param limit: Максимальное количество объектов, которые будут возвращены.
                   По умолчанию 50.
        :param offset: Количество объектов, которые будут пропущены перед
                   началом выборки. Используется для пагинации.
                   По умолчанию 0.
        :param order_by: Условие сортировки для выборки объектов.
                     Может быть None, если сортировка не требуется.
        :return: Список объектов, соответствующих заданным условиям.
        """
        stmt = select(self.model)
        if filters:
            stmt = stmt.filter_by(**filters)
        if order_by is not None:
            stmt = stmt.order_by(order_by)
        stmt = stmt.limit(limit).offset(offset)
        return (await self.session.execute(stmt)).scalars().all()

    async def count_objects(self, **criteria) -> int:
        """
        Подсчитывает количество объектов в базе данных, соответствующих заданным критериям.

        :param criteria: Условия фильтрации для подсчета объектов.
                         Ключи представляют собой названия полей, а значения —
                         соответствующие значения для фильтрации.
        :return: Общее количество объектов, соответствующих заданным критериям.
        """
        stmt = select(func.count()).select_from(self.model).filter_by(**criteria)

        return (await self.session.execute(stmt)).scalar_one()

    async def bulk_create(self, objects: list[S]) -> None:
        """
        Создает несколько объектов в базе данных за один раз.

        Этот метод использует метод `add_all` для добавления списка объектов
        в сессию и выполняет `flush`, чтобы сохранить изменения в базе данных.

        :param objects: Список объектов, которые необходимо создать.
                        Каждый объект должен быть экземпляром класса,
                        который соответствует модели базы данных.
        """
        # bulk_save_objects нет в async, используем add_all + flush
        self.session.add_all(self.model(**o.model_dump()) for o in objects)
        await self.session.flush()
