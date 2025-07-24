from typing import List

from core import db_helper
from core import log as logger
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from models.tariff.tariff_orm import TariffORM
from schemas.base_schemas import (PaginationRequestSchema,
                                  PaginationResponseSchema)
from schemas.tariff_schemas import (TariffCreateSchema, TariffFilterSchema,
                                    TariffGroupSchema, TariffPriceUpdateSchema,
                                    TariffResponseSchema, TariffUpdateSchema)
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/tariffs", tags=["Тарифы"])


@router.post(
    "/",
    summary="💎 Создать тариф",
    response_model=TariffResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Тариф успешно создан"},
        400: {"description": "Некорректные данные"},
        409: {"description": "Конфликт данных"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_tariff(
    tariff_data: TariffCreateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создание нового тарифа.

    При совпадении sort_order в группе, существующие тарифы
    автоматически сдвигаются вниз.
    """
    tariff_orm = TariffORM(session=db)

    try:
        tariff = await tariff_orm.create_tariff(tariff_data)

        return TariffResponseSchema.model_validate(tariff)

    except IntegrityError as e:
        await db.rollback()
        logger.error(
            "Ошибка целостности при создании тарифа",
            exc_info=e,
            extra={"name": tariff_data.name},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Конфликт данных при создании тарифа",
        ) from e
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Непредвиденная ошибка при создании тарифа",
            exc_info=e,
            extra={"name": tariff_data.name},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/",
    summary="📋 Получить список тарифов",
    response_model=PaginationResponseSchema[TariffResponseSchema],
    responses={
        200: {"description": "Список тарифов"},
    },
)
async def get_tariffs(
    pagination: PaginationRequestSchema = Depends(),
    filters: TariffFilterSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка тарифов с фильтрацией и пагинацией.

    Поддерживается фильтрация по группе, периоду, активности,
    видимости, диапазону цен и другим параметрам.
    """
    tariff_orm = TariffORM(session=db)

    try:
        # Формируем фильтры
        query_filters = {}
        complex_filters = []

        if filters.group_code:
            query_filters["group_code"] = filters.group_code.lower()
        if filters.period:
            query_filters["period"] = filters.period
        if filters.is_active is not None:
            query_filters["is_active"] = filters.is_active
        if filters.is_visible is not None:
            query_filters["is_visible"] = filters.is_visible
        if filters.is_trial is not None:
            query_filters["is_trial"] = filters.is_trial

        # Диапазон цен
        if filters.price_min is not None:
            from models.tariff import Tariff

            complex_filters.append(Tariff.price_rub >= filters.price_min)
        if filters.price_max is not None:
            from models.tariff import Tariff

            complex_filters.append(Tariff.price_rub <= filters.price_max)

        # Фильтр по скидке
        if filters.has_discount is not None:
            from models.tariff import Tariff

            if filters.has_discount:
                complex_filters.append(Tariff.discount_percent > 0)
            else:
                complex_filters.append(
                    (Tariff.discount_percent == 0) | (Tariff.discount_percent == None)
                )

        # Поиск по названию
        if filters.search:
            from models.tariff import Tariff

            complex_filters.append(Tariff.name.ilike(f"%{filters.search}%"))

        # Определяем сортировку
        order_by = None
        if pagination.order_by:
            from models.tariff import Tariff

            order_column = getattr(Tariff, pagination.order_by, None)
            if order_column:
                order_by = (
                    order_column.asc()
                    if pagination.order_dir == "asc"
                    else order_column.desc()
                )
        else:
            from models.tariff import Tariff

            order_by = Tariff.sort_order.asc()

        # Получаем тарифы
        tariffs = await tariff_orm.get_all_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
            limit=pagination.limit,
            offset=pagination.offset,
            order_by=order_by,
        )

        # Общее количество
        total = await tariff_orm.count_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
        )

        return PaginationResponseSchema[TariffResponseSchema](
            items=[TariffResponseSchema.model_validate(t) for t in tariffs],
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    except Exception as e:
        logger.error("Ошибка при получении списка тарифов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка тарифов",
        ) from e


@router.get(
    "/groups",
    summary="📁 Получить группы тарифов",
    response_model=List[TariffGroupSchema],
    responses={
        200: {"description": "Список групп со статистикой"},
    },
)
async def get_tariff_groups(
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение всех групп тарифов со статистикой.

    Возвращает группы с количеством активных и общим
    количеством тарифов в каждой группе.
    """
    tariff_orm = TariffORM(session=db)

    try:
        groups = await tariff_orm.get_tariff_groups()
        return groups

    except Exception as e:
        logger.error("Ошибка при получении групп тарифов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении групп",
        ) from e


@router.get(
    "/group/{group_code}",
    summary="📁 Получить тарифы группы",
    response_model=List[TariffResponseSchema],
    responses={
        200: {"description": "Список тарифов группы"},
    },
)
async def get_tariffs_by_group(
    group_code: str = Path(..., description="Код группы тарифов"),
    only_active: bool = Query(True, description="Только активные"),
    only_visible: bool = Query(True, description="Только видимые"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение тарифов конкретной группы.

    Тарифы возвращаются отсортированными по sort_order.
    """
    tariff_orm = TariffORM(session=db)

    try:
        tariffs = await tariff_orm.get_by_group_code(
            group_code=group_code,
            only_active=only_active,
            only_visible=only_visible,
        )

        return [TariffResponseSchema.model_validate(t) for t in tariffs]

    except Exception as e:
        logger.error(
            "Ошибка при получении тарифов группы",
            exc_info=e,
            extra={"group_code": group_code},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении тарифов",
        ) from e


# TODO Доделать
# @router.get(
#     "/cluster/{cluster_name}",
#     summary="🖥️ Получить тарифы для кластера",
#     response_model=List[TariffResponseSchema],
#     responses={
#         200: {"description": "Список тарифов кластера"},
#         404: {"description": "Кластер не найден или не имеет тарифов"},
#     },
# )
# async def get_tariffs_for_cluster(
#     cluster_name: str = Path(..., description="Название кластера/сервера"),
#     db: AsyncSession = Depends(db_helper.session_getter),
# ):
#     """
#     Получение тарифов для конкретного кластера или сервера.
#
#     Автоматически определяет группу тарифов по настройкам сервера.
#     """
#     tariff_orm = TariffORM(session=db)
#
#     try:
#         tariffs = await tariff_orm.get_tariffs_for_cluster(cluster_name)
#
#         if not tariffs:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail=f"Тарифы для кластера '{cluster_name}' не найдены",
#             )
#
#         return [TariffResponseSchema.model_validate(t) for t in tariffs]
#
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(
#             "Ошибка при получении тарифов кластера",
#             exc_info=e,
#             extra={"cluster_name": cluster_name},
#         )
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Произошла ошибка при получении тарифов",
#         ) from e


@router.get(
    "/trial",
    summary="🆓 Получить пробные тарифы",
    response_model=List[TariffResponseSchema],
    responses={
        200: {"description": "Список пробных тарифов"},
    },
)
async def get_trial_tariffs(
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение всех активных пробных тарифов"""
    tariff_orm = TariffORM(session=db)

    try:
        tariffs = await tariff_orm.get_trial_tariffs()
        return [TariffResponseSchema.model_validate(t) for t in tariffs]

    except Exception as e:
        logger.error("Ошибка при получении пробных тарифов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении тарифов",
        ) from e


@router.get(
    "/popular",
    summary="🔥 Получить популярные тарифы",
    response_model=List[TariffResponseSchema],
    responses={
        200: {"description": "Список популярных тарифов"},
    },
)
async def get_popular_tariffs(
    limit: int = Query(3, ge=1, le=10, description="Количество тарифов"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение популярных тарифов на основе количества платежей.

    Исключаются пробные тарифы.
    """
    tariff_orm = TariffORM(session=db)

    try:
        tariffs = await tariff_orm.get_popular_tariffs(limit=limit)
        return [TariffResponseSchema.model_validate(t) for t in tariffs]

    except Exception as e:
        logger.error("Ошибка при получении популярных тарифов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении тарифов",
        ) from e


@router.get(
    "/{tariff_id}",
    summary="🔍 Получить тариф по ID",
    response_model=TariffResponseSchema,
    responses={
        200: {"description": "Данные тарифа"},
        404: {"description": "Тариф не найден"},
    },
)
async def get_tariff(
    tariff_id: int = Path(..., description="ID тарифа"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение тарифа по ID"""
    tariff_orm = TariffORM(session=db)

    try:
        tariff = await tariff_orm.get_by_id(tariff_id)
        return TariffResponseSchema.model_validate(tariff)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении тарифа",
            exc_info=e,
            extra={"tariff_id": tariff_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении тарифа",
        ) from e


@router.put(
    "/{tariff_id}",
    summary="✏️ Обновить тариф",
    response_model=TariffResponseSchema,
    responses={
        200: {"description": "Тариф обновлён"},
        404: {"description": "Тариф не найден"},
        400: {"description": "Некорректные данные"},
    },
)
async def update_tariff(
    tariff_id: int = Path(..., description="ID тарифа"),
    tariff_data: TariffUpdateSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление данных тарифа.

    Код группы и период изменить нельзя.
    """
    tariff_orm = TariffORM(session=db)

    try:
        tariff = await tariff_orm.update_object(tariff_id, tariff_data)

        return TariffResponseSchema.model_validate(tariff)

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении тарифа",
            exc_info=e,
            extra={"tariff_id": tariff_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/update-prices",
    summary="💰 Массовое обновление цен",
    response_model=List[TariffResponseSchema],
    responses={
        200: {"description": "Цены обновлены"},
        400: {"description": "Некорректные данные"},
    },
)
async def update_tariff_prices(
    update_data: TariffPriceUpdateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Массовое обновление цен тарифов.

    Позволяет изменить цены на указанный процент
    или установить единую скидку для группы тарифов.
    """
    tariff_orm = TariffORM(session=db)

    try:
        tariffs = await tariff_orm.update_tariff_prices(update_data)

        return [TariffResponseSchema.model_validate(t) for t in tariffs]

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error("Ошибка при массовом обновлении цен", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/{tariff_id}/deactivate",
    summary="🚫 Деактивировать тариф",
    response_model=TariffResponseSchema,
    responses={
        200: {"description": "Тариф деактивирован"},
        404: {"description": "Тариф не найден"},
    },
)
async def deactivate_tariff(
    tariff_id: int = Path(..., description="ID тарифа"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Деактивация тарифа.

    Деактивированные тарифы не отображаются пользователям,
    но остаются в базе для истории.
    """
    tariff_orm = TariffORM(session=db)

    try:
        tariff = await tariff_orm.deactivate_tariff(tariff_id)

        return TariffResponseSchema.model_validate(tariff)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при деактивации тарифа",
            exc_info=e,
            extra={"tariff_id": tariff_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/{tariff_id}/activate",
    summary="✅ Активировать тариф",
    response_model=TariffResponseSchema,
    responses={
        200: {"description": "Тариф активирован"},
        404: {"description": "Тариф не найден"},
    },
)
async def activate_tariff(
    tariff_id: int = Path(..., description="ID тарифа"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Активация тарифа"""
    tariff_orm = TariffORM(session=db)

    try:
        tariff = await tariff_orm.update_object(
            tariff_id,
            TariffUpdateSchema.model_validate({"is_active": True}),
        )

        return TariffResponseSchema.model_validate(tariff)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при активации тарифа",
            exc_info=e,
            extra={"tariff_id": tariff_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/{tariff_id}/check",
    summary="✔️ Проверить существование",
    response_model=bool,
    responses={
        200: {"description": "Результат проверки"},
    },
)
async def check_tariff_exists(
    tariff_id: int = Path(..., description="ID тарифа"),
    only_active: bool = Query(True, description="Проверять только активные"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Проверка существования тарифа.

    Используется для валидации при создании платежей.
    """
    tariff_orm = TariffORM(session=db)

    try:
        exists = await tariff_orm.check_tariff_exists(
            tariff_id=tariff_id,
            only_active=only_active,
        )
        return exists

    except Exception as e:
        logger.error(
            "Ошибка при проверке существования тарифа",
            exc_info=e,
            extra={"tariff_id": tariff_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при проверке",
        ) from e


@router.delete(
    "/{tariff_id}",
    summary="🗑️ Удалить тариф",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Тариф удалён"},
        404: {"description": "Тариф не найден"},
        409: {"description": "Тариф используется и не может быть удалён"},
    },
)
async def delete_tariff(
    tariff_id: int = Path(..., description="ID тарифа"),
    force: bool = Query(False, description="Принудительное удаление"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление тарифа.

    По умолчанию тариф нельзя удалить, если есть связанные платежи.
    Используйте force=true для принудительного удаления.
    Рекомендуется использовать деактивацию вместо удаления.
    """
    tariff_orm = TariffORM(session=db)

    try:
        # Проверяем наличие связанных платежей
        if not force:
            from models.payment import Payment

            payment_count = await tariff_orm.session.execute(
                select(func.count(Payment.id)).where(Payment.tariff_id == tariff_id)
            )
            count = payment_count.scalar_one()

            if count > 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Тариф используется в {count} платеж(ах). "
                    "Используйте force=true для принудительного удаления "
                    "или деактивируйте тариф",
                )

        await tariff_orm.delete_object(tariff_id)

        logger.warning(
            "Тариф удален",
            extra={"tariff_id": tariff_id, "force": force},
        )

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при удалении тарифа",
            exc_info=e,
            extra={"tariff_id": tariff_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e
