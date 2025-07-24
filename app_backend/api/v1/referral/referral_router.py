from typing import Dict, List, Optional

from core import db_helper
from core import log as logger
from fastapi import (APIRouter, Body, Depends, HTTPException, Path, Query,
                     status)
from models.referral.referral_orm import ReferralORM
from schemas.base_schemas import (PaginationRequestSchema,
                                  PaginationResponseSchema)
from schemas.referral_schemas import (ReferralCreateSchema,
                                      ReferralResponseSchema,
                                      ReferralStatsSchema,
                                      ReferralTreeNodeSchema,
                                      ReferralUpdateSchema, TopReferrerSchema)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/referrals", tags=["Реферальная система"])


@router.post(
    "/",
    summary="🤝 Создать реферальную связь",
    response_model=ReferralResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Реферальная связь создана"},
        400: {"description": "Некорректные данные"},
        409: {"description": "Пользователь уже является рефералом"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_referral(
    referral_data: ReferralCreateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создание реферальной связи между пользователями.

    Один пользователь может быть рефералом только у одного реферера.
    """
    referral_orm = ReferralORM(session=db)

    try:
        referral = await referral_orm.add_referral(referral_data)
        return ReferralResponseSchema.model_validate(referral)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Непредвиденная ошибка при создании реферальной связи",
            exc_info=e,
            extra={
                "referred_id": referral_data.referred_tg_id,
                "referrer_id": referral_data.referrer_tg_id,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/user/{referrer_tg_id}",
    summary="👥 Получить рефералов пользователя",
    response_model=List[ReferralResponseSchema],
    responses={
        200: {"description": "Список рефералов"},
    },
)
async def get_user_referrals(
    referrer_tg_id: int = Path(..., description="ID реферера в Telegram"),
    only_active: bool = Query(False, description="Только с выданной наградой"),
    pagination: PaginationRequestSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка рефералов конкретного пользователя.

    Возвращает рефералов первого уровня с информацией о выданных наградах.
    """
    referral_orm = ReferralORM(session=db)

    try:
        referrals = await referral_orm.get_user_referrals(
            referrer_tg_id=referrer_tg_id,
            only_active=only_active,
        )

        # Применяем пагинацию
        start = pagination.offset
        end = start + pagination.limit
        paginated_referrals = referrals[start:end]

        return [ReferralResponseSchema.model_validate(r) for r in paginated_referrals]

    except Exception as e:
        logger.error(
            "Ошибка при получении рефералов пользователя",
            exc_info=e,
            extra={"referrer_id": referrer_tg_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении рефералов",
        ) from e


@router.get(
    "/referred/{referred_tg_id}",
    summary="🔍 Получить реферера пользователя",
    response_model=Optional[ReferralResponseSchema],
    responses={
        200: {"description": "Данные реферальной связи"},
        404: {"description": "Реферальная связь не найдена"},
    },
)
async def get_user_referrer(
    referred_tg_id: int = Path(..., description="ID реферала в Telegram"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение информации о том, кто пригласил пользователя.

    Возвращает данные реферальной связи, если пользователь является рефералом.
    """
    referral_orm = ReferralORM(session=db)

    try:
        referral = await referral_orm.get_referral_by_referred(referred_tg_id)

        if not referral:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Пользователь {referred_tg_id} не является чьим-либо рефералом",
            )

        return ReferralResponseSchema.model_validate(referral)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении реферера",
            exc_info=e,
            extra={"referred_id": referred_tg_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении данных",
        ) from e


@router.get(
    "/stats/{referrer_tg_id}",
    summary="📊 Статистика рефералов пользователя",
    response_model=ReferralStatsSchema,
    responses={
        200: {"description": "Статистика рефералов"},
    },
)
async def get_user_referral_stats(
    referrer_tg_id: int = Path(..., description="ID реферера в Telegram"),
    max_levels: int = Query(3, ge=1, le=5, description="Максимальная глубина"),
    include_bonus_details: bool = Query(True, description="Включить детали бонусов"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение статистики реферальной программы пользователя.

    Включает многоуровневую статистику до указанной глубины,
    общее количество рефералов, активных рефералов и сумму бонусов.
    """
    referral_orm = ReferralORM(session=db)

    try:
        # Проценты бонусов по уровням (можно вынести в конфиг)
        bonus_percentages = (
            {
                1: 0.10,  # 10% с первого уровня
                2: 0.05,  # 5% со второго уровня
                3: 0.02,  # 2% с третьего уровня
            }
            if include_bonus_details
            else None
        )

        stats = await referral_orm.get_referral_stats(
            referrer_tg_id=referrer_tg_id,
            max_levels=max_levels,
            bonus_percentages=bonus_percentages,
        )

        return stats

    except Exception as e:
        logger.error(
            "Ошибка при получении статистики рефералов",
            exc_info=e,
            extra={"referrer_id": referrer_tg_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.get(
    "/top",
    summary="🏆 Топ рефереров",
    response_model=List[TopReferrerSchema],
    responses={
        200: {"description": "Список топ рефереров"},
    },
)
async def get_top_referrers(
    limit: int = Query(10, ge=1, le=100, description="Количество позиций"),
    include_user_info: bool = Query(True, description="Включить данные пользователей"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение рейтинга лучших рефереров.

    Сортировка по количеству привлеченных рефералов.
    """
    referral_orm = ReferralORM(session=db)

    try:
        top_referrers = await referral_orm.get_top_referrers(
            limit=limit,
            include_user_info=include_user_info,
        )

        return top_referrers

    except Exception as e:
        logger.error("Ошибка при получении топ рефереров", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении рейтинга",
        ) from e


@router.get(
    "/position/{referrer_tg_id}",
    summary="📍 Позиция в рейтинге",
    response_model=dict,
    responses={
        200: {"description": "Позиция пользователя"},
    },
)
async def get_referral_position(
    referrer_tg_id: int = Path(..., description="ID реферера в Telegram"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение позиции пользователя в общем рейтинге рефереров.

    Позиция определяется по количеству привлеченных рефералов.
    """
    referral_orm = ReferralORM(session=db)

    try:
        position = await referral_orm.get_referral_position(referrer_tg_id)

        # Получаем также статистику для контекста
        stats = await referral_orm.get_referral_stats(referrer_tg_id, max_levels=1)

        return {
            "position": position,
            "referrer_tg_id": referrer_tg_id,
            "total_referrals": stats.total_referrals,
            "active_referrals": stats.active_referrals,
        }

    except Exception as e:
        logger.error(
            "Ошибка при получении позиции в рейтинге",
            exc_info=e,
            extra={"referrer_id": referrer_tg_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении позиции",
        ) from e


@router.get(
    "/tree/{referrer_tg_id}",
    summary="🌳 Дерево рефералов",
    response_model=ReferralTreeNodeSchema,
    responses={
        200: {"description": "Дерево рефералов"},
        404: {"description": "Пользователь не найден"},
    },
)
async def get_referral_tree(
    referrer_tg_id: int = Path(..., description="ID реферера в Telegram"),
    max_depth: int = Query(3, ge=1, le=5, description="Максимальная глубина дерева"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Построение дерева рефералов пользователя.

    Возвращает иерархическую структуру со всеми уровнями рефералов
    до указанной глубины.
    """
    referral_orm = ReferralORM(session=db)

    try:
        tree = await referral_orm.build_referral_tree(
            referrer_tg_id=referrer_tg_id,
            max_depth=max_depth,
        )

        return tree

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(
            "Ошибка при построении дерева рефералов",
            exc_info=e,
            extra={"referrer_id": referrer_tg_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при построении дерева",
        ) from e


@router.patch(
    "/reward/{referred_tg_id}",
    summary="💰 Отметить выдачу награды",
    response_model=ReferralResponseSchema,
    responses={
        200: {"description": "Награда отмечена как выданная"},
        404: {"description": "Реферальная связь не найдена"},
    },
)
async def mark_reward_issued(
    referred_tg_id: int = Path(..., description="ID реферала в Telegram"),
    bonus_amount: Optional[float] = Query(None, ge=0, description="Сумма бонуса"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Отметить награду как выданную.

    Вызывается после первой покупки реферала или выполнения
    других условий реферальной программы.
    """
    referral_orm = ReferralORM(session=db)

    try:
        updated = await referral_orm.mark_reward_issued(
            referred_tg_id=referred_tg_id,
            bonus_amount=bonus_amount,
        )
        return ReferralResponseSchema.model_validate(updated)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при отметке выдачи награды",
            exc_info=e,
            extra={"referred_id": referred_tg_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при обновлении",
        ) from e


@router.put(
    "/{referral_id}",
    summary="✏️ Обновить реферальную связь",
    response_model=ReferralResponseSchema,
    responses={
        200: {"description": "Реферальная связь обновлена"},
        404: {"description": "Реферальная связь не найдена"},
        400: {"description": "Некорректные данные"},
    },
)
async def update_referral(
    referral_id: int = Path(..., description="ID записи реферальной связи"),
    update_data: ReferralUpdateSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление данных реферальной связи.

    Позволяет изменить статус награды, сумму бонуса и метаданные.
    """
    referral_orm = ReferralORM(session=db)

    try:
        referral = await referral_orm.get_by_id(referral_id)
        if not referral:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Реферальная связь с ID {referral_id} не найдена",
            )

        updated = await referral_orm.update_object(referral_id, update_data)

        return ReferralResponseSchema.model_validate(updated)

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
            "Ошибка при обновлении реферальной связи",
            exc_info=e,
            extra={"referral_id": referral_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при обновлении",
        ) from e


@router.get(
    "/",
    summary="📋 Список всех реферальных связей",
    response_model=PaginationResponseSchema[ReferralResponseSchema],
    responses={
        200: {"description": "Список реферальных связей"},
    },
)
async def get_all_referrals(
    pagination: PaginationRequestSchema = Depends(),
    reward_issued: Optional[bool] = Query(None, description="Фильтр по выдаче награды"),
    level: Optional[int] = Query(None, ge=1, le=5, description="Фильтр по уровню"),
    source: Optional[str] = Query(None, description="Фильтр по источнику"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка всех реферальных связей с фильтрацией и пагинацией.

    Используется для административных целей и аналитики.
    """
    referral_orm = ReferralORM(session=db)

    try:
        # Формируем фильтры
        filters = {}
        if reward_issued is not None:
            filters["reward_issued"] = reward_issued
        if level is not None:
            filters["level"] = level
        if source is not None:
            filters["source"] = source

        # Получаем реферальные связи
        referrals = await referral_orm.get_all_objects(
            filters=filters,
            limit=pagination.limit,
            offset=pagination.offset,
            load_relationships=["referred_user", "referrer_user"],
        )

        # Общее количество
        total = await referral_orm.count_objects(filters=filters)

        return PaginationResponseSchema[ReferralResponseSchema](
            items=[ReferralResponseSchema.model_validate(r) for r in referrals],
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    except Exception as e:
        logger.error("Ошибка при получении списка реферальных связей", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка",
        ) from e


@router.post(
    "/calculate-bonus",
    summary="💸 Рассчитать бонус",
    response_model=dict,
    responses={
        200: {"description": "Расчёт бонуса"},
        400: {"description": "Некорректные данные"},
    },
)
async def calculate_referral_bonus(
    payment_amount: float = Query(..., gt=0, description="Сумма платежа"),
    bonus_percentage: float = Query(
        0.1, ge=0, le=1, description="Процент бонуса (0.1 = 10%)"
    ),
    levels: Optional[Dict[int, float]] = Body(
    None,
    embed=True,
    description="JSON-объект с процентами по уровням",
    example={1: 0.1, 2: 0.05, 3: 0.02},
    ),
):
    """
    Расчёт реферального бонуса.

    Вспомогательный эндпоинт для расчёта бонусов с учётом
    многоуровневой системы.
    """
    try:
        if levels:
            # Многоуровневый расчёт
            bonuses = {}
            total_bonus = 0

            for level, percentage in levels.items():
                bonus = round(payment_amount * percentage, 2)
                bonuses[f"level_{level}"] = bonus
                total_bonus += bonus

            return {
                "payment_amount": payment_amount,
                "bonuses_by_level": bonuses,
                "total_bonus": round(total_bonus, 2),
            }
        else:
            # Простой расчёт
            bonus = round(payment_amount * bonus_percentage, 2)
            return {
                "payment_amount": payment_amount,
                "bonus_percentage": bonus_percentage,
                "bonus_amount": bonus,
            }

    except Exception as e:
        logger.error(
            "Ошибка при расчёте бонуса",
            exc_info=e,
            extra={"payment_amount": payment_amount},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ошибка при расчёте бонуса",
        ) from e


@router.delete(
    "/{referral_id}",
    summary="🗑️ Удалить реферальную связь",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Реферальная связь удалена"},
        404: {"description": "Реферальная связь не найдена"},
    },
)
async def delete_referral(
    referral_id: int = Path(..., description="ID записи реферальной связи"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление реферальной связи.

    Используется в исключительных случаях для корректировки данных.
    """
    referral_orm = ReferralORM(session=db)

    try:
        referral = await referral_orm.get_by_id(referral_id)
        if not referral:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Реферальная связь с ID {referral_id} не найдена",
            )

        await referral_orm.delete_object(referral_id)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при удалении реферальной связи",
            exc_info=e,
            extra={"referral_id": referral_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при удалении",
        ) from e
