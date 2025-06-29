from typing import Any, Generic, Sequence, Type, TypeVar

from fastapi import HTTPException, status
from sqlalchemy import Executable, Result, and_, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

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
        except IntegrityError as exc:
            await self.session.rollback()
            self.logger.error("Нарушение целостности данных", exc_info=exc)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Нарушение целостности данных",
            ) from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            self.logger.error("Commit не удался, выполнен rollback", exc_info=exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Ошибка при коммите транзакции",
            ) from exc

    async def exists(self, **filters: Any) -> bool:
        """
        Проверяет существование объекта в базе данных по заданным критериям.
        :param filters: Критерии фильтрации, передаваемые в виде именованных аргументов.
                    Например, можно передать {'name': 'example', 'age': 30}.
        :return: Возвращает True, если объект с заданными критериями существует,
             иначе возвращает False.
        """
        query = select(func.count()).select_from(self.model).filter_by(**filters)
        count = (await self.session.execute(query)).scalar_one()
        return count > 0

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

    async def get_by_ids(self, object_ids: list[int]) -> Sequence[M]:
        """
        Получает несколько объектов из базы данных по списку идентификаторов (ID).

        Эта функция выполняет выборку объектов, соответствующих переданным идентификаторам.
        Если список идентификаторов пуст, возвращается пустой список.

        :param object_ids:
            Список идентификаторов (ID) объектов, которые необходимо получить.
            Должен содержать целые числа. Если список пуст, функция вернет пустой список.

        :return:
            Возвращает последовательность объектов, соответствующих переданным идентификаторам.
            Если идентификаторы не найдены, возвращается пустой список.

        """
        if not object_ids:
            return []

        query = select(self.model).where(self.model.id.in_(object_ids))
        result = await self.session.execute(query)
        objects = result.scalars().all()

        return objects

    async def create_object(self, schema: S) -> M:
        """
        Базовый метод для создания объекта в базе данных
        :param schema: Схема объекта для создания в базе данных
        :return: Объект модели
        """
        try:
            new_object: M = self.model(**schema.model_dump())
            self.session.add(new_object)
            await self.session.flush()
            await self.session.refresh(new_object)
            return new_object
        except IntegrityError as exc:
            self.logger.error(
                f"Ошибка уникальности при создании {self.model.__name__}",
                exc_info=exc,
                extra={"data": schema.model_dump()},
            )
            raise
        except Exception as exc:
            self.logger.error(
                f"Неожиданная ошибка при создании {self.model.__name__}", exc_info=exc
            )
            raise

    async def update_object(self, object_id: int, schema: S, partial: bool = True) -> M:
        """
        Базовый метод для обновления объекта в базе данных.
        :param object_id: Идентификатор объекта в базе данных.
        :param schema: Схема объекта для обновления в базе данных.
        :param partial: Разрешить частичное обновление (только переданные поля).
        :return: Обновленный объект модели
        """
        try:
            model = await self.get_by_id(object_id)
            if model:
                # Определяем какие поля обновлять
                update_data = schema.model_dump(
                    exclude_unset=partial, exclude={"id"}  # ID не должен обновляться
                )
                for key, value in update_data.items():
                    setattr(model, key, value)
            await self.session.flush()
            await self.session.refresh(model)
            return model
        except Exception as exc:
            self.logger.error(
                f"Ошибка при обновлении {self.model.__name__}",
                exc_info=exc,
                extra={"object_id": object_id},
            )
            raise

    async def delete_object(
        self,
        object_id: int,
        *,
        soft: bool = False,
    ) -> None:
        """
        Базовый метод для удаления объекта в базе данных.
        :param object_id: Идентификатор объекта в базе данных.
        :param soft: Использовать soft delete (если модель поддерживает поле is_deleted).
        :return: None
        """
        try:
            model = await self.get_by_id(object_id)
            if model is not None:
                if soft and hasattr(model, "is_deleted"):
                    # Удаление через soft delete (установка is_deleted в True)
                    model.is_deleted = True
                else:
                    # Удаление через hard delete (удаление без восстановления)
                    await self.session.delete(model)
            await self.session.flush()
        except Exception as exc:
            self.logger.error(
                f"Ошибка при удалении {self.model.__name__}",
                exc_info=exc,
                extra={"object_id": object_id},
            )
            raise

    async def get_all_objects(
        self,
        *,
        filters: dict[str, Any] | None = None,
        complex_filters: list | None = None,
        limit: int = 50,
        offset: int = 0,
        order_by: Any | None = None,
        load_relationships: list[str] | None = None,
    ) -> Sequence[M]:
        """
        Получает все объекты из базы данных с возможностью фильтрации,
        пагинации и сортировки.

        :param filters: Словарь с условиями фильтрации для выборки объектов.
                    Ключи представляют собой названия полей, а значения —
                    соответствующие значения для фильтрации.
                    Если None, фильтрация не применяется.
        :param complex_filters: Список сложных условий фильтрации, которые могут
                       включать более сложные логические операции.
                       Если None, сложная фильтрация не применяется.
        :param limit: Максимальное количество объектов, которые будут возвращены.
                   По умолчанию 50.
        :param offset: Количество объектов, которые будут пропущены перед
                   началом выборки. Используется для пагинации.
                   По умолчанию 0.
        :param order_by: Условие сортировки для выборки объектов.
                     Может быть None, если сортировка не требуется.
        :param load_relationships: Список названий связанных объектов, которые
                           должны быть загружены вместе с основными
                           объектами. Если None, связанные объекты не
                           загружаются.
        :return: Список объектов, соответствующих заданным условиям.
        """
        stmt = select(self.model)
        if filters:
            # Исключаем soft deleted по умолчанию
            if hasattr(self.model, "is_deleted") and "is_deleted" not in filters:
                filters["is_deleted"] = False
            stmt = stmt.filter_by(**filters)
        # Применяем сложные фильтры
        if complex_filters:
            stmt = stmt.filter(and_(*complex_filters))
        # Ленивая загрузка
        if load_relationships:
            for rel in load_relationships:
                stmt = stmt.options(selectinload(getattr(self.model, rel)))
        # Сортировка
        if order_by is not None:
            stmt = stmt.order_by(order_by)
        else:
            # По умолчанию сортируем по ID
            stmt = stmt.order_by(self.model.id.desc())
        # Пагинация
        stmt = stmt.limit(limit).offset(offset)

        result = await self.session.execute(stmt)
        objects = result.scalars().all()
        return objects

    async def count_objects(
        self,
        *,
        filters: dict[str, Any] | None = None,
        complex_filters: list | None = None,
    ) -> int:
        """
        Подсчитывает количество объектов в базе данных с поддержкой простых и сложных фильтров.

        :param filters:
            Словарь с простыми условиями фильтрации для подсчета объектов.
            Ключи представляют собой названия полей модели, а значения —
            соответствующие значения для фильтрации. Если None, фильтрация не применяется.
            Например, {'status': 'active'}.

        :param complex_filters:
            Список сложных условий фильтрации, которые могут включать более
            сложные логические операции (например, AND, OR). Если None, сложная
            фильтрация не применяется. Сложные фильтры должны быть представлены
            в виде объектов, совместимых с SQLAlchemy.

        :return:
            Возвращает количество объектов, соответствующих заданным условиям.
        """
        stmt = select(func.count()).select_from(self.model)

        if filters:
            if hasattr(self.model, "is_deleted") and "is_deleted" not in filters:
                filters["is_deleted"] = False
            stmt = stmt.filter_by(**filters)

        if complex_filters:
            stmt = stmt.filter(and_(*complex_filters))

        count = (await self.session.execute(stmt)).scalar_one()

        return count

    async def bulk_create(
        self, objects: list[S], return_objects: bool = False
    ) -> list[M] | None:
        """
        Создает несколько объектов в базе данных за один раз.

        Этот метод использует метод `add_all` для добавления списка объектов
        в сессию и выполняет `flush`, чтобы сохранить изменения в базе данных.

        :param objects: Список объектов, которые необходимо создать.
                        Каждый объект должен быть экземпляром класса,
                        который соответствует модели базы данных.
        :param return_objects: Вернуть созданные объекты или нет.
        :return: Список созданных объектов, если `return_objects=True`, иначе None.
        """
        if not objects:
            return [] if return_objects else None
        try:
            # Создаем объекты модели
            db_objects = [
                self.model(**obj.model_dump(exclude_unset=True)) for obj in objects
            ]

            # Используем bulk_save_objects для больших объемов
            if len(db_objects) > 100:
                # Для больших объемов используем bulk операцию
                await self.session.run_sync(
                    lambda sync_session: sync_session.bulk_save_objects(
                        db_objects, return_defaults=return_objects
                    )
                )
            else:
                # Для небольших объемов используем add_all
                self.session.add_all(db_objects)

            await self.session.flush()

            return db_objects if return_objects else None

        except Exception as exc:
            self.logger.error(
                f"Ошибка при массовом создании {self.model.__name__}",
                exc_info=exc,
                extra={"count": len(objects)},
            )
            raise

    async def bulk_update(
        self,
        updates: list[dict[str, Any]],
    ) -> None:
        """
        Массовое обновление объектов

        :param updates: Список словарей с 'id' и полями для обновления
        """
        if not updates:
            return

        try:
            # Получаем все объекты для обновления
            ids = [u["id"] for u in updates if "id" in u]
            objects = await self.get_by_ids(object_ids=ids)

            # Создаем словарь для быстрого доступа
            objects_map = {obj.id: obj for obj in objects}

            # Обновляем объекты
            updated_count = 0
            for update in updates:
                obj_id = update.get("id")
                if obj_id and obj_id in objects_map:
                    obj = objects_map[obj_id]
                    for key, value in update.items():
                        if key != "id" and hasattr(obj, key):
                            setattr(obj, key, value)
                    updated_count += 1

            await self.session.flush()

        except Exception as exc:
            self.logger.error(
                f"Ошибка при массовом обновлении {self.model.__name__}", exc_info=exc
            )
            raise

    async def upsert(
        self,
        schema: S,
        *,
        conflict_fields: list[str],
        update_fields: list[str] | None = None,
    ) -> M:
        """
        Выполняет операцию вставки или обновления (UPSERT) объекта в базе данных.

        Эта функция проверяет наличие существующего объекта по заданным полям конфликта.
        Если объект существует, он обновляется с использованием предоставленной схемы.
        Если объект не существует, создается новый.

        :param schema:
            Схема данных, представляющая объект, который необходимо вставить или обновить.
            Должна содержать все необходимые поля для создания или обновления объекта.

        :param conflict_fields:
            Список полей, которые используются для определения конфликта.
            Эти поля должны быть уникальными для объекта и позволяют определить,
            существует ли уже объект с такими значениями.

        :param update_fields:
            Список полей, которые будут обновлены в случае конфликта.
            Если None, обновляются все поля, присутствующие в схеме.
            Это позволяет контролировать, какие именно поля будут изменены
            при обновлении существующего объекта.

        :return:
            Возвращает созданный или обновленный объект, который был вставлен
            или изменен в базе данных. Объект будет иметь все поля, включая
            те, которые были обновлены или добавлены.

        :raises ValueError:
            Если ни одно из полей конфликта не найдено в схеме.
        """
        # Проверяем существование
        filters = {
            field: getattr(schema, field)
            for field in conflict_fields
            if hasattr(schema, field)
        }

        existing = await self.get_all_objects(filters=filters, limit=1)

        if existing:
            # Обновляем существующий
            return await self.update_object(
                existing[0].id,  # type: ignore
                schema,
                partial=True,
            )
        else:
            # Создаем новый
            return await self.create_object(
                schema,
            )
