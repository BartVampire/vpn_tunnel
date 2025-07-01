from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core import db_helper
from core import log as logger
from models.tracking_source.tracking_source_orm import TrackingSourceORM
from schemas.tracking_source_schemas import (
    TrackingSourceCreateSchema,
    TrackingSourceDetailedResponseSchema,
    TrackingSourceResponseSchema,
    TrackingSourceType,
    TrackingSourceUpdateSchema,
    TrackingSourceWithStatsSchema,
)

router = APIRouter(prefix="/tracking-sources", tags=["Источники трафика"])


@router.post(
    "/",
    summary="🔗 Создать источник трафика",
    response_model=TrackingSourceResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Источник успешно создан"},
        409: {"description": "Источник с таким кодом уже существует"},
        400: {"description": "Некорректные данные"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_tracking_source(
    source_data: TrackingSourceCreateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создание нового источника трафика.

    Код источника будет автоматически приведён к нижнему регистру.
    """
    source_orm = TrackingSourceORM(session=db)

    try:
        # Проверяем существование по коду
        if await source_orm.exists(code=source_data.code):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Источник с кодом '{source_data.code}' уже существует",
            )

        # Создаем источник
        source = await source_orm.create_object(schema=source_data)
        await db.commit()

        logger.info(
            "Источник трафика успешно создан",
            extra={
                "code": source.code,
                "name": source.name,
                "created_by": source_data.created_by,
            },
        )

        return source

    except HTTPException:
        raise
    except IntegrityError as e:
        await db.rollback()
        logger.error(
            "Ошибка целостности при создании источника",
            exc_info=e,
            extra={"code": source_data.code},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Источник с таким кодом уже существует",
        ) from e
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Непредвиденная ошибка при создании источника",
            exc_info=e,
            extra={"code": source_data.code},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/",
    summary="📋 Получить список источников",
    response_model=List[TrackingSourceWithStatsSchema],
    responses={
        200: {"description": "Список источников со статистикой"},
    },
)
async def get_tracking_sources(
    source_type: Optional[TrackingSourceType] = Query(
        None, description="Фильтр по типу"
    ),
    is_active: Optional[bool] = Query(None, description="Фильтр по активности"),
    with_stats: bool = Query(True, description="Включить статистику"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка всех источников трафика.

    По умолчанию возвращается со статистикой регистраций, триалов и платежей.
    """
    source_orm = TrackingSourceORM(session=db)

    try:
        if with_stats:
            # Получаем со статистикой
            sources = await source_orm.get_all_with_stats()

            # Фильтруем если нужно
            if source_type:
                sources = [s for s in sources if s["source_type"] == source_type]
            if is_active is not None:
                sources = [s for s in sources if s["is_active"] == is_active]

            return sources

        filters = {}
        if source_type:
            filters["source_type"] = source_type
        if is_active is not None:
            filters["is_active"] = is_active

        sources = await source_orm.get_all_objects(filters=filters)
        return sources

    except Exception as e:
        logger.error("Ошибка при получении списка источников", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка источников",
        ) from e


@router.get(
    "/code/{code}",
    summary="🔍 Получить источник по коду",
    response_model=TrackingSourceDetailedResponseSchema,
    responses={
        200: {"description": "Источник с детальной статистикой"},
        404: {"description": "Источник не найден"},
    },
)
async def get_tracking_source_by_code(
    code: str = Path(..., description="Код источника", min_length=3, max_length=50),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение источника по коду с детальной статистикой.

    Возвращает полную информацию включая LTV, средний чек и конверсии.
    """
    source_orm = TrackingSourceORM(session=db)

    try:
        # Получаем детальную статистику
        source_data = await source_orm.get_detailed_stats(code)

        if not source_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Источник с кодом '{code}' не найден",
            )

        return source_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Ошибка при получении источника", exc_info=e, extra={"code": code})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении источника",
        ) from e


@router.get(
    "/{source_id}",
    summary="🔍 Получить источник по ID",
    response_model=TrackingSourceResponseSchema,
    responses={
        200: {"description": "Источник найден"},
        404: {"description": "Источник не найден"},
    },
)
async def get_tracking_source(
    source_id: int,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение источника по ID"""
    source_orm = TrackingSourceORM(session=db)

    try:
        source = await source_orm.get_by_id(source_id)
        return source
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении источника", exc_info=e, extra={"id": source_id}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении источника",
        ) from e


@router.put(
    "/{source_id}",
    summary="✏️ Обновить источник",
    response_model=TrackingSourceResponseSchema,
    responses={
        200: {"description": "Источник обновлён"},
        404: {"description": "Источник не найден"},
        400: {"description": "Некорректные данные"},
    },
)
async def update_tracking_source(
    source_id: int,
    source_data: TrackingSourceUpdateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление данных источника трафика.

    Код источника изменить нельзя.
    """
    source_orm = TrackingSourceORM(session=db)

    try:
        source = await source_orm.update_object(source_id, source_data)
        await db.commit()

        return source

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении источника",
            exc_info=e,
            extra={"source_id": source_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/code/{code}/deactivate",
    summary="🚫 Деактивировать источник",
    response_model=TrackingSourceResponseSchema,
    responses={
        200: {"description": "Источник деактивирован"},
        404: {"description": "Источник не найден"},
    },
)
async def deactivate_tracking_source(
    code: str = Path(..., description="Код источника"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Деактивация источника трафика по коду.

    Деактивированные источники не удаляются, но перестают учитываться в новых регистрациях.
    """
    source_orm = TrackingSourceORM(session=db)

    try:
        source = await source_orm.deactivate(code)
        await db.commit()

        return source

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при деактивации источника", exc_info=e, extra={"code": code}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/code/{code}/activate",
    summary="✅ Активировать источник",
    response_model=TrackingSourceResponseSchema,
    responses={
        200: {"description": "Источник активирован"},
        404: {"description": "Источник не найден"},
    },
)
async def activate_tracking_source(
    code: str = Path(..., description="Код источника"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Активация источника трафика по коду"""
    source_orm = TrackingSourceORM(session=db)

    try:
        source = await source_orm.get_by_code(code)
        if not source:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Источник с кодом '{code}' не найден",
            )

        updated = await source_orm.update_object(
            source.id, TrackingSourceUpdateSchema.model_validate({"is_active": True})
        )
        await db.commit()

        return updated

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Ошибка при активации источника", exc_info=e, extra={"code": code})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.delete(
    "/{source_id}",
    summary="🗑️ Удалить источник",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Источник удалён"},
        404: {"description": "Источник не найден"},
        409: {"description": "Источник используется и не может быть удалён"},
    },
)
async def delete_tracking_source(
    source_id: int,
    force: bool = Query(False, description="Принудительное удаление"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление источника трафика.

    По умолчанию источник нельзя удалить, если есть связанные пользователи.
    Используйте force=true для принудительного удаления.
    """
    source_orm = TrackingSourceORM(session=db)

    try:
        # Проверяем наличие связанных пользователей
        if not force:
            source = await source_orm.get_by_id(source_id)
            stats = await source_orm.get_detailed_stats(source.code)  # type: ignore

            if stats and stats["statistics"]["registrations"] > 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Источник используется ({stats['statistics']['registrations']} регистраций). "
                    "Используйте force=true для принудительного удаления",
                )

        await source_orm.delete_object(source_id)
        await db.commit()

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при удалении источника", exc_info=e, extra={"source_id": source_id}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e
