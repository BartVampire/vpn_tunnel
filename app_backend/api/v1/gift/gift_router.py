from datetime import datetime
from typing import List, Optional

from core import db_helper
from core import log as logger
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from models.gift.gift_orm import GiftORM
from schemas.base_schemas import (PaginationRequestSchema,
                                  PaginationResponseSchema)
from schemas.gift_schemas import (GiftActivateSchema, GiftCreateSchema,
                                  GiftDetailedResponseSchema, GiftFilterSchema,
                                  GiftResponseSchema, GiftStatsSchema)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/gifts", tags=["Подарки"])


@router.post(
    "/",
    summary="🎁 Создать подарок",
    response_model=GiftResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Подарок создан"},
        400: {"description": "Некорректные данные"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_gift(
    gift_data: GiftCreateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создание подарка VPN доступа.

    Генерирует уникальную ссылку для передачи подарка другому пользователю.
    Срок действия ссылки ограничен.
    """
    gift_orm = GiftORM(session=db)

    try:
        gift = await gift_orm.create_gift(gift_data)
        return GiftResponseSchema.model_validate(gift)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Непредвиденная ошибка при создании подарка",
            exc_info=e,
            extra={"sender_id": gift_data.sender_tg_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/activate",
    summary="🎉 Активировать подарок",
    response_model=GiftResponseSchema,
    responses={
        200: {"description": "Подарок активирован"},
        400: {"description": "Подарок недействителен"},
        404: {"description": "Подарок не найден"},
    },
)
async def activate_gift(
    activate_data: GiftActivateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Активация подарка получателем.

    После активации подарок становится недействительным для повторного использования.
    """
    gift_orm = GiftORM(session=db)

    try:
        gift = await gift_orm.activate_gift(activate_data)
        return GiftResponseSchema.model_validate(gift)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при активации подарка",
            exc_info=e,
            extra={
                "gift_id": activate_data.gift_id,
                "recipient_id": activate_data.recipient_tg_id,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при активации подарка",
        ) from e


@router.get(
    "/gift/{gift_id}",
    summary="🔍 Получить подарок по ID",
    response_model=GiftResponseSchema,
    responses={
        200: {"description": "Данные подарка"},
        404: {"description": "Подарок не найден"},
    },
)
async def get_gift_by_id(
    gift_id: str = Path(..., description="ID подарка"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение информации о подарке по его ID.
    """
    gift_orm = GiftORM(session=db)

    try:
        gift = await gift_orm.get_gift_by_id(gift_id)

        if not gift:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Подарок с ID '{gift_id}' не найден",
            )

        return GiftResponseSchema.model_validate(gift)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении подарка",
            exc_info=e,
            extra={"gift_id": gift_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении подарка",
        ) from e


@router.get(
    "/gift/{gift_id}/details",
    summary="📊 Детальная информация о подарке",
    response_model=GiftDetailedResponseSchema,
    responses={
        200: {"description": "Детальная информация"},
        404: {"description": "Подарок не найден"},
    },
)
async def get_gift_details(
    gift_id: str = Path(..., description="ID подарка"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение детальной информации о подарке.

    Включает информацию об отправителе, получателе и тарифе.
    """
    gift_orm = GiftORM(session=db)

    try:
        details = await gift_orm.get_gift_details(gift_id)

        if not details:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Подарок с ID '{gift_id}' не найден",
            )

        return details

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении деталей подарка",
            exc_info=e,
            extra={"gift_id": gift_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении информации",
        ) from e


@router.get(
    "/link/{gift_link:path}",
    summary="🔗 Получить подарок по ссылке",
    response_model=GiftResponseSchema,
    responses={
        200: {"description": "Данные подарка"},
        404: {"description": "Подарок не найден"},
    },
)
async def get_gift_by_link(
    gift_link: str = Path(..., description="Ссылка на подарок"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение информации о подарке по ссылке.

    Используется при переходе по подарочной ссылке.
    """
    gift_orm = GiftORM(session=db)

    try:
        gift = await gift_orm.get_gift_by_link(gift_link)

        if not gift:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Подарок не найден или ссылка недействительна",
            )

        return GiftResponseSchema.model_validate(gift)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении подарка по ссылке",
            exc_info=e,
            extra={"gift_link": gift_link},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении подарка",
        ) from e


@router.get(
    "/user/{telegram_id}/sent",
    summary="📤 Отправленные подарки",
    response_model=List[GiftResponseSchema],
    responses={
        200: {"description": "Список отправленных подарков"},
    },
)
async def get_user_sent_gifts(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    only_active: bool = Query(False, description="Только активные подарки"),
    pagination: PaginationRequestSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка подарков, отправленных пользователем.
    """
    gift_orm = GiftORM(session=db)

    try:
        gifts = await gift_orm.get_user_sent_gifts(
            sender_tg_id=telegram_id,
            only_active=only_active,
        )

        # Применяем пагинацию
        start = pagination.offset
        end = start + pagination.limit
        paginated_gifts = gifts[start:end]

        return [GiftResponseSchema.model_validate(g) for g in paginated_gifts]

    except Exception as e:
        logger.error(
            "Ошибка при получении отправленных подарков",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении подарков",
        ) from e


@router.get(
    "/user/{telegram_id}/received",
    summary="📥 Полученные подарки",
    response_model=List[GiftResponseSchema],
    responses={
        200: {"description": "Список полученных подарков"},
    },
)
async def get_user_received_gifts(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    pagination: PaginationRequestSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка подарков, полученных пользователем.
    """
    gift_orm = GiftORM(session=db)

    try:
        gifts = await gift_orm.get_user_received_gifts(telegram_id)

        # Применяем пагинацию
        start = pagination.offset
        end = start + pagination.limit
        paginated_gifts = gifts[start:end]

        return [GiftResponseSchema.model_validate(g) for g in paginated_gifts]

    except Exception as e:
        logger.error(
            "Ошибка при получении полученных подарков",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении подарков",
        ) from e


@router.get(
    "/expiring",
    summary="⏰ Истекающие подарки",
    response_model=List[GiftResponseSchema],
    responses={
        200: {"description": "Список истекающих подарков"},
    },
)
async def get_expiring_gifts(
    hours: int = Query(24, ge=1, le=168, description="За сколько часов"),
    limit: int = Query(100, ge=1, le=1000, description="Лимит записей"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение подарков, срок действия которых истекает в ближайшее время.

    Используется для отправки напоминаний.
    """
    gift_orm = GiftORM(session=db)

    try:
        gifts = await gift_orm.get_expiring_gifts(hours)

        # Ограничиваем количество
        limited_gifts = gifts[:limit]

        return [GiftResponseSchema.model_validate(g) for g in limited_gifts]

    except Exception as e:
        logger.error("Ошибка при получении истекающих подарков", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении подарков",
        ) from e


@router.get(
    "/stats",
    summary="📊 Статистика подарков",
    response_model=GiftStatsSchema,
    responses={
        200: {"description": "Статистика"},
    },
)
async def get_gift_stats(
    sender_tg_id: Optional[int] = Query(None, description="ID отправителя"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение статистики по подаркам.

    Если указан sender_tg_id - статистика для конкретного пользователя,
    иначе - общая статистика.
    """
    gift_orm = GiftORM(session=db)

    try:
        stats = await gift_orm.get_gift_stats(sender_tg_id)
        return stats

    except Exception as e:
        logger.error("Ошибка при получении статистики подарков", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.get(
    "/",
    summary="📋 Список всех подарков",
    response_model=PaginationResponseSchema[GiftResponseSchema],
    responses={
        200: {"description": "Список подарков"},
    },
)
async def get_all_gifts(
    pagination: PaginationRequestSchema = Depends(),
    filters: GiftFilterSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка всех подарков с фильтрацией и пагинацией.

    Используется для административных целей.
    """
    gift_orm = GiftORM(session=db)

    try:
        # Формируем фильтры
        query_filters = {}
        complex_filters = []

        if filters.sender_tg_id:
            query_filters["sender_tg_id"] = filters.sender_tg_id
        if filters.recipient_tg_id:
            query_filters["recipient_tg_id"] = filters.recipient_tg_id
        if filters.is_used is not None:
            query_filters["is_used"] = filters.is_used
        if filters.tariff_id:
            query_filters["tariff_id"] = filters.tariff_id

        # Фильтр по истечению
        if filters.is_expired is not None:
            from models.gift import Gift

            if filters.is_expired:
                complex_filters.append(Gift.expiry_time <= datetime.now())
            else:
                complex_filters.append(Gift.expiry_time > datetime.now())

        # Фильтры по датам
        if filters.created_after:
            from models.gift import Gift

            complex_filters.append(Gift.created_at >= filters.created_after)
        if filters.created_before:
            from models.gift import Gift

            complex_filters.append(Gift.created_at <= filters.created_before)

        # Фильтры по месяцам
        if filters.min_months:
            from models.gift import Gift

            complex_filters.append(Gift.selected_months >= filters.min_months)
        if filters.max_months:
            from models.gift import Gift

            complex_filters.append(Gift.selected_months <= filters.max_months)

        # Получаем подарки
        gifts = await gift_orm.get_all_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
            limit=pagination.limit,
            offset=pagination.offset,
            load_relationships=["sender", "recipient", "tariff"],
        )

        # Общее количество
        total = await gift_orm.count_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
        )

        return PaginationResponseSchema[GiftResponseSchema](
            items=[GiftResponseSchema.model_validate(g) for g in gifts],
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    except Exception as e:
        logger.error("Ошибка при получении списка подарков", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка",
        ) from e


@router.post(
    "/cleanup/expired",
    summary="🧹 Очистка истекших подарков",
    responses={
        200: {"description": "Истекшие подарки удалены"},
    },
)
async def cleanup_expired_gifts(
    days: int = Query(30, ge=7, le=365, description="Истекли более N дней назад"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление неиспользованных подарков, срок действия которых истёк.

    Используется для очистки базы данных.
    """
    gift_orm = GiftORM(session=db)

    try:
        count = await gift_orm.cleanup_expired_gifts(days)

        return {
            "message": f"Удалено {count} истекших подарков",
            "count": count,
            "days": days,
        }

    except Exception as e:
        await db.rollback()
        logger.error("Ошибка при очистке истекших подарков", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при очистке",
        ) from e
