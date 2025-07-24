from datetime import datetime
from typing import List, Optional

from core import db_helper
from core import log as logger
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from models.ban.ban_orm import BlockedUserORM, ManualBanORM
from schemas.ban_schemas import (BanFilterSchema, BanStatsSchema,
                                 BlockedUserCreateSchema,
                                 BlockedUserResponseSchema,
                                 ManualBanCreateSchema,
                                 ManualBanDetailedResponseSchema,
                                 ManualBanResponseSchema, ManualBanUnbanSchema,
                                 ManualBanUpdateSchema)
from schemas.base_schemas import (PaginationRequestSchema,
                                  PaginationResponseSchema)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/bans", tags=["Блокировки"])


# ========================================
# Ручные баны (Manual Bans)
# ========================================


@router.post(
    "/manual",
    summary="🚫 Заблокировать пользователя",
    response_model=ManualBanResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Пользователь заблокирован"},
        400: {"description": "Некорректные данные"},
        409: {"description": "Пользователь уже заблокирован"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_manual_ban(
    ban_data: ManualBanCreateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Ручная блокировка пользователя администратором.

    Может быть временной или перманентной. При повторной попытке
    заблокировать уже заблокированного пользователя возвращается ошибка.
    """
    ban_orm = ManualBanORM(session=db)

    try:
        ban = await ban_orm.create_ban(ban_data)
        return ManualBanResponseSchema.model_validate(ban)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Непредвиденная ошибка при создании бана",
            exc_info=e,
            extra={
                "telegram_id": ban_data.telegram_id,
                "banned_by": ban_data.banned_by,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/manual/{telegram_id}",
    summary="🔍 Получить активный бан",
    response_model=Optional[ManualBanResponseSchema],
    responses={
        200: {"description": "Данные бана"},
        404: {"description": "Активный бан не найден"},
    },
)
async def get_active_ban(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение активного бана пользователя.

    Автоматически проверяет истечение срока временных банов.
    """
    ban_orm = ManualBanORM(session=db)

    try:
        ban = await ban_orm.get_active_ban(telegram_id)

        if not ban:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Активный бан для пользователя {telegram_id} не найден",
            )

        return ManualBanResponseSchema.model_validate(ban)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении активного бана",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении данных",
        ) from e


@router.get(
    "/manual/{telegram_id}/details",
    summary="📊 Детальная информация о бане",
    response_model=Optional[ManualBanDetailedResponseSchema],
    responses={
        200: {"description": "Детальная информация"},
        404: {"description": "Бан не найден"},
    },
)
async def get_ban_details(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение детальной информации о последнем бане пользователя.

    Включает информацию о пользователе и администраторе.
    """
    ban_orm = ManualBanORM(session=db)

    try:
        details = await ban_orm.get_ban_details(telegram_id)

        if not details:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Бан для пользователя {telegram_id} не найден",
            )

        return details

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении деталей бана",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении информации",
        ) from e


@router.get(
    "/manual/{telegram_id}/history",
    summary="📜 История банов пользователя",
    response_model=List[ManualBanResponseSchema],
    responses={
        200: {"description": "История банов"},
    },
)
async def get_ban_history(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    pagination: PaginationRequestSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение полной истории банов пользователя.

    Включает как активные, так и завершённые баны.
    """
    ban_orm = ManualBanORM(session=db)

    try:
        bans = await ban_orm.get_ban_history(telegram_id)

        # Применяем пагинацию
        start = pagination.offset
        end = start + pagination.limit
        paginated_bans = bans[start:end]

        return [ManualBanResponseSchema.model_validate(b) for b in paginated_bans]

    except Exception as e:
        logger.error(
            "Ошибка при получении истории банов",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении истории",
        ) from e


@router.patch(
    "/manual/{telegram_id}/unban",
    summary="✅ Разблокировать пользователя",
    response_model=ManualBanResponseSchema,
    responses={
        200: {"description": "Пользователь разблокирован"},
        404: {"description": "Активный бан не найден"},
    },
)
async def unban_user(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    unban_data: ManualBanUnbanSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Разблокировка пользователя администратором.

    Требует указания причины разблокировки.
    """
    ban_orm = ManualBanORM(session=db)

    try:
        ban = await ban_orm.unban_user(telegram_id, unban_data)
        return ManualBanResponseSchema.model_validate(ban)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при разблокировке пользователя",
            exc_info=e,
            extra={
                "telegram_id": telegram_id,
                "unbanned_by": unban_data.unbanned_by,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при разблокировке",
        ) from e


@router.put(
    "/manual/{ban_id}",
    summary="✏️ Обновить бан",
    response_model=ManualBanResponseSchema,
    responses={
        200: {"description": "Бан обновлён"},
        404: {"description": "Бан не найден"},
        400: {"description": "Некорректные данные"},
    },
)
async def update_manual_ban(
    ban_id: int = Path(..., description="ID записи бана"),
    update_data: ManualBanUpdateSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление параметров бана.

    Позволяет изменить причину, срок или категорию нарушения.
    """
    ban_orm = ManualBanORM(session=db)

    try:
        ban = await ban_orm.get_by_id(ban_id)
        if not ban:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Бан с ID {ban_id} не найден",
            )

        updated = await ban_orm.update_object(ban_id, update_data)
        return ManualBanResponseSchema.model_validate(updated)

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
            "Ошибка при обновлении бана",
            exc_info=e,
            extra={"ban_id": ban_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при обновлении",
        ) from e


@router.get(
    "/manual/expiring",
    summary="⏰ Истекающие баны",
    response_model=List[ManualBanResponseSchema],
    responses={
        200: {"description": "Список истекающих банов"},
    },
)
async def get_expiring_bans(
    hours: int = Query(24, ge=1, le=168, description="За сколько часов"),
    limit: int = Query(100, ge=1, le=1000, description="Лимит записей"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение временных банов, которые скоро истекут.

    Используется для уведомлений администраторов.
    """
    ban_orm = ManualBanORM(session=db)

    try:
        bans = await ban_orm.get_expiring_bans(hours)

        # Ограничиваем количество
        limited_bans = bans[:limit]

        return [ManualBanResponseSchema.model_validate(b) for b in limited_bans]

    except Exception as e:
        logger.error("Ошибка при получении истекающих банов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении банов",
        ) from e


@router.post(
    "/manual/process-expired",
    summary="♻️ Обработать истекшие баны",
    responses={
        200: {"description": "Истекшие баны обработаны"},
    },
)
async def process_expired_bans(
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Автоматическая деактивация истекших временных банов.

    Должен вызываться периодически (например, через cron).
    """
    ban_orm = ManualBanORM(session=db)

    try:
        count = await ban_orm.process_expired_bans()

        return {
            "message": f"Обработано {count} истекших банов",
            "count": count,
            "processed_at": datetime.now().isoformat(),
        }

    except Exception as e:
        await db.rollback()
        logger.error("Ошибка при обработке истекших банов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при обработке",
        ) from e


# ========================================
# Блокировки бота (Blocked Users)
# ========================================


@router.post(
    "/blocked",
    summary="🚷 Отметить блокировку бота",
    response_model=BlockedUserResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Блокировка зафиксирована"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_blocked_user(
    block_data: BlockedUserCreateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Фиксация блокировки бота пользователем.

    Вызывается когда бот получает ошибку "Forbidden: bot was blocked by the user".
    """
    blocked_orm = BlockedUserORM(session=db)

    try:
        blocked = await blocked_orm.create_or_update_block(
            telegram_id=block_data.telegram_id,
            last_activity=block_data.last_activity_before_block,
        )
        return BlockedUserResponseSchema.model_validate(blocked)

    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при создании записи о блокировке",
            exc_info=e,
            extra={"telegram_id": block_data.telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/blocked/{telegram_id}",
    summary="🔍 Проверить блокировку бота",
    response_model=Optional[BlockedUserResponseSchema],
    responses={
        200: {"description": "Данные о блокировке"},
        404: {"description": "Блокировка не найдена"},
    },
)
async def get_blocked_user(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Проверка, заблокировал ли пользователь бота.
    """
    blocked_orm = BlockedUserORM(session=db)

    try:
        blocked = await blocked_orm.get_by_telegram_id(telegram_id)

        if not blocked:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Информация о блокировке для пользователя {telegram_id} не найдена",
            )

        return BlockedUserResponseSchema.model_validate(blocked)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении информации о блокировке",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении данных",
        ) from e


@router.patch(
    "/blocked/{telegram_id}/unblock",
    summary="✅ Отметить разблокировку бота",
    response_model=BlockedUserResponseSchema,
    responses={
        200: {"description": "Разблокировка зафиксирована"},
        404: {"description": "Блокировка не найдена"},
    },
)
async def mark_user_unblocked(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Отметить, что пользователь разблокировал бота.

    Вызывается когда пользователь снова начинает взаимодействовать с ботом.
    """
    blocked_orm = BlockedUserORM(session=db)

    try:
        blocked = await blocked_orm.mark_unblocked(telegram_id)

        if not blocked:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Активная блокировка для пользователя {telegram_id} не найдена",
            )

        return BlockedUserResponseSchema.model_validate(blocked)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при отметке разблокировки",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при обновлении",
        ) from e


@router.get(
    "/blocked",
    summary="📋 Список заблокировавших бота",
    response_model=List[BlockedUserResponseSchema],
    responses={
        200: {"description": "Список пользователей"},
    },
)
async def get_blocked_users(
    only_active: bool = Query(True, description="Только активные блокировки"),
    pagination: PaginationRequestSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка пользователей, заблокировавших бота.
    """
    blocked_orm = BlockedUserORM(session=db)

    try:
        blocked_users = await blocked_orm.get_blocked_users(only_active)

        # Применяем пагинацию
        start = pagination.offset
        end = start + pagination.limit
        paginated_users = blocked_users[start:end]

        return [BlockedUserResponseSchema.model_validate(u) for u in paginated_users]

    except Exception as e:
        logger.error(
            "Ошибка при получении списка заблокировавших",
            exc_info=e,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка",
        ) from e


# ========================================
# Общая статистика
# ========================================


@router.get(
    "/stats",
    summary="📊 Статистика блокировок",
    response_model=BanStatsSchema,
    responses={
        200: {"description": "Статистика"},
    },
)
async def get_ban_stats(
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение общей статистики по всем видам блокировок.

    Включает статистику ручных банов и блокировок бота.
    """
    blocked_orm = BlockedUserORM(session=db)

    try:
        stats = await blocked_orm.get_ban_stats()
        return stats

    except Exception as e:
        logger.error("Ошибка при получении статистики блокировок", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.get(
    "/manual",
    summary="📋 Список всех банов",
    response_model=PaginationResponseSchema[ManualBanResponseSchema],
    responses={
        200: {"description": "Список банов"},
    },
)
async def get_all_manual_bans(
    pagination: PaginationRequestSchema = Depends(),
    filters: BanFilterSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка всех ручных банов с фильтрацией и пагинацией.

    Используется для административной панели.
    """
    ban_orm = ManualBanORM(session=db)

    try:
        # Формируем фильтры
        query_filters = {}
        complex_filters = []

        if filters.telegram_id:
            query_filters["telegram_id"] = filters.telegram_id
        if filters.banned_by:
            query_filters["banned_by"] = filters.banned_by
        if filters.is_active is not None:
            query_filters["is_active"] = filters.is_active
        if filters.violation_category:
            query_filters["violation_category"] = filters.violation_category

        # Фильтр по перманентности
        if filters.is_permanent is not None:
            from models.ban import ManualBan

            if filters.is_permanent:
                complex_filters.append(ManualBan.until.is_(None))
            else:
                complex_filters.append(ManualBan.until.isnot(None))

        # Фильтры по датам
        if filters.created_after:
            from models.ban import ManualBan

            complex_filters.append(ManualBan.created_at >= filters.created_after)
        if filters.created_before:
            from models.ban import ManualBan

            complex_filters.append(ManualBan.created_at <= filters.created_before)

        # Получаем баны
        bans = await ban_orm.get_all_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
            limit=pagination.limit,
            offset=pagination.offset,
            load_relationships=["banned_user", "admin_who_banned"],
        )

        # Общее количество
        total = await ban_orm.count_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
        )

        return PaginationResponseSchema[ManualBanResponseSchema](
            items=[ManualBanResponseSchema.model_validate(b) for b in bans],
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    except Exception as e:
        logger.error("Ошибка при получении списка банов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка",
        ) from e
