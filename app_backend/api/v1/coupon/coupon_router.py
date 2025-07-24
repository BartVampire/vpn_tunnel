from typing import Any, Dict, List

from core import db_helper
from core import log as logger
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from models.coupon.coupon_orm import CouponORM
from schemas.base_schemas import (PaginationRequestSchema,
                                  PaginationResponseSchema)
from schemas.coupon_schemas import (BulkCouponCreateSchema, CouponApplySchema,
                                    CouponCreateSchema, CouponFilterSchema,
                                    CouponResponseSchema, CouponStatsSchema,
                                    CouponStatus, CouponUpdateSchema,
                                    CouponUsageResponseSchema,
                                    CouponValidateSchema,
                                    CouponValidationResultSchema)
from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/coupons", tags=["Купоны"])


@router.post(
    "/",
    summary="🎟️ Создать купон",
    response_model=CouponResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Купон успешно создан"},
        400: {"description": "Некорректные данные"},
        409: {"description": "Купон с таким кодом уже существует"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_coupon(
    coupon_data: CouponCreateSchema,
    check_exists: bool = Query(True, description="Проверять существование"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создание нового купона/промокода.

    Код купона автоматически приводится к верхнему регистру.
    """
    coupon_orm = CouponORM(session=db)

    try:
        coupon = await coupon_orm.create_coupon(
            coupon_data,
            check_exists=check_exists,
        )

        return CouponResponseSchema.model_validate(coupon)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Непредвиденная ошибка при создании купона",
            exc_info=e,
            extra={"code": coupon_data.code},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/bulk",
    summary="🎟️ Массовое создание купонов",
    response_model=List[CouponResponseSchema],
    responses={
        200: {"description": "Купоны созданы"},
        400: {"description": "Некорректные данные"},
    },
)
async def bulk_create_coupons(
    bulk_data: BulkCouponCreateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Массовое создание купонов с автогенерацией кодов.

    Генерирует коды вида PREFIX_XXXXXX, где X - случайные символы.
    """
    coupon_orm = CouponORM(session=db)

    try:
        coupons = await coupon_orm.bulk_create_coupons(bulk_data)

        return [CouponResponseSchema.model_validate(c) for c in coupons]

    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при массовом создании купонов",
            exc_info=e,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при создании купонов",
        ) from e


@router.get(
    "/",
    summary="📋 Получить список купонов",
    response_model=PaginationResponseSchema[CouponResponseSchema],
    responses={
        200: {"description": "Список купонов"},
    },
)
async def get_coupons(
    pagination: PaginationRequestSchema = Depends(),
    filters: CouponFilterSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка купонов с фильтрацией и пагинацией.

    Поддерживается фильтрация по типу, статусу, партнеру
    и другим параметрам.
    """
    coupon_orm = CouponORM(session=db)

    try:
        # Формируем фильтры
        query_filters = {}
        complex_filters = []

        if filters.coupon_type:
            query_filters["coupon_type"] = filters.coupon_type
        if filters.status:
            query_filters["status"] = filters.status
        if filters.is_public is not None:
            query_filters["is_public"] = filters.is_public
        if filters.partner_id:
            query_filters["partner_id"] = filters.partner_id

        # Фильтр по активности
        if filters.is_active:
            from datetime import datetime

            from models.coupon import Coupon

            query_filters["status"] = CouponStatus.ACTIVE
            complex_filters.extend(
                [
                    Coupon.usage_count < Coupon.usage_limit,
                    or_(
                        Coupon.valid_until.is_(None),
                        Coupon.valid_until > datetime.now(),
                    ),
                ]
            )

        # Фильтр по минимальной сумме
        if filters.min_amount_gte is not None:
            from models.coupon import Coupon

            complex_filters.append(
                or_(
                    Coupon.min_amount.is_(None),
                    Coupon.min_amount >= filters.min_amount_gte,
                )
            )
        if filters.min_amount_lte is not None:
            from models.coupon import Coupon

            complex_filters.append(
                or_(
                    Coupon.min_amount.is_(None),
                    Coupon.min_amount <= filters.min_amount_lte,
                )
            )

        # Поиск
        if filters.search:
            from models.coupon import Coupon

            complex_filters.append(
                or_(
                    Coupon.code.ilike(f"%{filters.search}%"),
                    Coupon.description.ilike(f"%{filters.search}%"),
                )
            )

        # Получаем купоны
        coupons = await coupon_orm.get_all_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
            limit=pagination.limit,
            offset=pagination.offset,
            order_by=Coupon.created_at.desc() if pagination.order_by is None else None,
        )

        # Общее количество
        total = await coupon_orm.count_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
        )

        return PaginationResponseSchema[CouponResponseSchema](
            items=[CouponResponseSchema.model_validate(c) for c in coupons],
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    except Exception as e:
        logger.error("Ошибка при получении списка купонов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении купонов",
        ) from e


@router.get(
    "/stats",
    summary="📊 Статистика купонов",
    response_model=CouponStatsSchema,
    responses={
        200: {"description": "Статистика"},
    },
)
async def get_coupon_stats(
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение общей статистики по купонам.

    Включает количество купонов, использований,
    сумму скидок и топ купонов.
    """
    coupon_orm = CouponORM(session=db)

    try:
        stats = await coupon_orm.get_coupon_stats()
        return stats

    except Exception as e:
        logger.error("Ошибка при получении статистики купонов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.get(
    "/code/{code}",
    summary="🔍 Получить купон по коду",
    response_model=CouponResponseSchema,
    responses={
        200: {"description": "Данные купона"},
        404: {"description": "Купон не найден"},
    },
)
async def get_coupon_by_code(
    code: str = Path(..., description="Код купона"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение купона по коду"""
    coupon_orm = CouponORM(session=db)

    try:
        coupon = await coupon_orm.get_coupon_by_code(code)

        if not coupon:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Купон с кодом '{code}' не найден",
            )

        return CouponResponseSchema.model_validate(coupon)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении купона по коду",
            exc_info=e,
            extra={"code": code},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении купона",
        ) from e


@router.get(
    "/{coupon_id}",
    summary="🔍 Получить купон по ID",
    response_model=CouponResponseSchema,
    responses={
        200: {"description": "Данные купона"},
        404: {"description": "Купон не найден"},
    },
)
async def get_coupon(
    coupon_id: int = Path(..., description="ID купона"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение купона по ID"""
    coupon_orm = CouponORM(session=db)

    try:
        coupon = await coupon_orm.get_by_id(coupon_id)
        return CouponResponseSchema.model_validate(coupon)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении купона",
            exc_info=e,
            extra={"coupon_id": coupon_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении купона",
        ) from e


@router.post(
    "/validate",
    summary="✅ Проверить купон",
    response_model=CouponValidationResultSchema,
    responses={
        200: {"description": "Результат валидации"},
    },
)
async def validate_coupon(
    validate_data: CouponValidateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Проверка валидности купона для пользователя.

    Проверяет все ограничения купона без его применения.
    """
    coupon_orm = CouponORM(session=db)

    try:
        result = await coupon_orm.validate_coupon(
            validate_data.code,
            validate_data.user_id,
            tariff_id=validate_data.tariff_id,
            amount=validate_data.amount,
        )

        return result

    except Exception as e:
        logger.error("Ошибка при валидации купона", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при проверке купона",
        ) from e


@router.post(
    "/apply",
    summary="💳 Применить купон",
    response_model=CouponUsageResponseSchema,
    responses={
        200: {"description": "Купон успешно применен"},
        400: {"description": "Купон недействителен"},
    },
)
async def apply_coupon(
    apply_data: CouponApplySchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Применение купона к заказу.

    Создает запись использования и обновляет счетчики.
    """
    coupon_orm = CouponORM(session=db)

    try:
        usage = await coupon_orm.apply_coupon(apply_data)

        return CouponUsageResponseSchema.model_validate(usage)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при применении купона",
            exc_info=e,
            extra={"code": apply_data.code},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при применении купона",
        ) from e


@router.get(
    "/user/{user_id}/usages",
    summary="👤 Использования купонов пользователем",
    response_model=List[CouponUsageResponseSchema],
    responses={
        200: {"description": "Список использований"},
    },
)
async def get_user_coupon_usages(
    user_id: int = Path(..., description="ID пользователя"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение истории использования купонов пользователем.

    Возвращается в обратном хронологическом порядке.
    """
    coupon_orm = CouponORM(session=db)

    try:
        usages = await coupon_orm.get_user_usages(user_id)
        return [CouponUsageResponseSchema.model_validate(u) for u in usages]

    except Exception as e:
        logger.error(
            "Ошибка при получении использований купонов",
            exc_info=e,
            extra={"user_id": user_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении данных",
        ) from e


@router.get(
    "/partner/{partner_id}/stats",
    summary="🤝 Статистика партнера",
    response_model=Dict[str, Any],
    responses={
        200: {"description": "Статистика партнера"},
    },
)
async def get_partner_stats(
    partner_id: int = Path(..., description="ID партнера"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение статистики по купонам партнера.

    Включает количество купонов, использований и комиссию.
    """
    coupon_orm = CouponORM(session=db)

    try:
        stats = await coupon_orm.get_partner_stats(partner_id)
        return stats

    except Exception as e:
        logger.error(
            "Ошибка при получении статистики партнера",
            exc_info=e,
            extra={"partner_id": partner_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.put(
    "/{coupon_id}",
    summary="✏️ Обновить купон",
    response_model=CouponResponseSchema,
    responses={
        200: {"description": "Купон обновлён"},
        404: {"description": "Купон не найден"},
        400: {"description": "Некорректные данные"},
    },
)
async def update_coupon(
    coupon_id: int = Path(..., description="ID купона"),
    coupon_data: CouponUpdateSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление данных купона.

    Код купона изменить нельзя.
    """
    coupon_orm = CouponORM(session=db)

    try:
        coupon = await coupon_orm.update_object(coupon_id, coupon_data)

        return CouponResponseSchema.model_validate(coupon)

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
            "Ошибка при обновлении купона",
            exc_info=e,
            extra={"coupon_id": coupon_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/{coupon_id}/deactivate",
    summary="🚫 Деактивировать купон",
    response_model=CouponResponseSchema,
    responses={
        200: {"description": "Купон деактивирован"},
        404: {"description": "Купон не найден"},
    },
)
async def deactivate_coupon(
    coupon_id: int = Path(..., description="ID купона"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Деактивация купона"""
    coupon_orm = CouponORM(session=db)

    try:
        coupon = await coupon_orm.update_object(
            coupon_id,
            CouponUpdateSchema.model_validate({"status": CouponStatus.DISABLED}),
        )

        return CouponResponseSchema.model_validate(coupon)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при деактивации купона",
            exc_info=e,
            extra={"coupon_id": coupon_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/cleanup/expired",
    summary="🧹 Очистка истекших купонов",
    responses={
        200: {"description": "Истекшие купоны обработаны"},
    },
)
async def cleanup_expired_coupons(
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Деактивация истекших и исчерпанных купонов.

    Обновляет статусы купонов на EXPIRED или DEPLETED.
    """
    coupon_orm = CouponORM(session=db)

    try:
        count = await coupon_orm.deactivate_expired_coupons()

        return {
            "message": f"Обработано {count} купонов",
            "count": count,
        }

    except Exception as e:
        await db.rollback()
        logger.error("Ошибка при очистке истекших купонов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при очистке",
        ) from e


@router.delete(
    "/{coupon_id}",
    summary="🗑️ Удалить купон",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Купон удалён"},
        404: {"description": "Купон не найден"},
    },
)
async def delete_coupon(
    coupon_id: int = Path(..., description="ID купона"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление купона.

    Также удаляются все записи использования (каскадно).
    """
    coupon_orm = CouponORM(session=db)

    try:
        await coupon_orm.delete_object(coupon_id)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при удалении купона",
            exc_info=e,
            extra={"coupon_id": coupon_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.delete(
    "/code/{code}",
    summary="🗑️ Удалить купон по коду",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Купон удалён"},
        404: {"description": "Купон не найден"},
    },
)
async def delete_coupon_by_code(
    code: str = Path(..., description="Код купона"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление купона по коду.

    Также удаляются все записи использования.
    """
    coupon_orm = CouponORM(session=db)

    try:
        deleted = await coupon_orm.delete_coupon_with_usages(code)

        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Купон с кодом '{code}' не найден",
            )

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при удалении купона по коду",
            exc_info=e,
            extra={"code": code},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e
