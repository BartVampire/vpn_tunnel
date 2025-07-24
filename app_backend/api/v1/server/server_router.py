from typing import Dict, List, Optional

from core import db_helper
from core import log as logger
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from models.server.server_orm import ServerORM
from schemas.base_schemas import (PaginationRequestSchema,
                                  PaginationResponseSchema)
from schemas.server_schemas import (ClusterResponseSchema, ServerCreateSchema,
                                    ServerFilterSchema,
                                    ServerHealthCheckSchema, ServerRegion,
                                    ServerResponseSchema,
                                    ServerSelectionSchema, ServerStatsSchema,
                                    ServerStatus, ServerUpdateSchema)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/servers", tags=["VPN серверы"])


@router.post(
    "/",
    summary="🖥️ Создать сервер",
    response_model=ServerResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Сервер успешно создан"},
        400: {"description": "Некорректные данные"},
        409: {"description": "Сервер с таким именем уже существует"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_server(
    server_data: ServerCreateSchema,
    check_unique: bool = Query(True, description="Проверять уникальность имени"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создание нового VPN сервера.

    Имя сервера должно быть уникальным.
    """
    server_orm = ServerORM(session=db)

    try:
        server = await server_orm.create_server(
            server_data,
            check_unique=check_unique,
        )

        return ServerResponseSchema.model_validate(server)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except IntegrityError as e:
        await db.rollback()
        logger.error(
            "Ошибка целостности при создании сервера",
            exc_info=e,
            extra={"server_name": server_data.server_name},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Сервер с таким именем уже существует",
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Непредвиденная ошибка при создании сервера",
            exc_info=e,
            extra={"server_name": server_data.server_name},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/",
    summary="📋 Получить список серверов",
    response_model=PaginationResponseSchema[ServerResponseSchema],
    responses={
        200: {"description": "Список серверов"},
    },
)
async def get_servers(
    pagination: PaginationRequestSchema = Depends(),
    filters: ServerFilterSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка VPN серверов с фильтрацией и пагинацией.

    Поддерживается фильтрация по кластеру, региону, статусу,
    типу панели и другим параметрам.
    """
    server_orm = ServerORM(session=db)

    try:
        # Формируем фильтры
        query_filters = {}
        complex_filters = []

        if filters.cluster_name:
            query_filters["cluster_name"] = filters.cluster_name
        if filters.panel_type:
            query_filters["panel_type"] = filters.panel_type
        if filters.status:
            query_filters["status"] = filters.status
        if filters.enabled is not None:
            query_filters["enabled"] = filters.enabled
        if filters.region:
            query_filters["region"] = filters.region
        if filters.country_code:
            query_filters["country_code"] = filters.country_code.upper()
        if filters.is_premium is not None:
            query_filters["is_premium"] = filters.is_premium

        # Фильтр по свободным слотам
        if filters.has_free_slots:
            from models.server import Server

            complex_filters.append(Server.active_keys_count < Server.max_keys)

        # Фильтр по загрузке
        if filters.max_load_percent is not None:
            from models.server import Server

            complex_filters.append(Server.load_percent <= filters.max_load_percent)

        # Фильтр по приоритету
        if filters.min_priority is not None:
            from models.server import Server

            complex_filters.append(Server.priority >= filters.min_priority)

        # Фильтр по тегу
        if filters.tag:
            from models.server import Server

            complex_filters.append(Server.tags.contains([filters.tag]))

        # Поиск
        if filters.search:
            from models.server import Server

            complex_filters.append(Server.server_name.ilike(f"%{filters.search}%"))

        # Получаем серверы
        servers = await server_orm.get_all_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
            limit=pagination.limit,
            offset=pagination.offset,
        )

        # Общее количество
        total = await server_orm.count_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
        )

        return PaginationResponseSchema[ServerResponseSchema](
            items=[ServerResponseSchema.model_validate(s) for s in servers],
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    except Exception as e:
        logger.error("Ошибка при получении списка серверов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка серверов",
        ) from e


@router.get(
    "/grouped",
    summary="📁 Получить серверы по кластерам",
    response_model=Dict[str, List[ServerResponseSchema]],
    responses={
        200: {"description": "Серверы сгруппированные по кластерам"},
    },
)
async def get_servers_grouped(
    include_disabled: bool = Query(False, description="Включать отключенные"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение серверов, сгруппированных по кластерам.

    Удобно для отображения в UI с группировкой.
    """
    server_orm = ServerORM(session=db)

    try:
        grouped = await server_orm.get_servers_by_cluster(
            include_disabled=include_disabled,
        )

        return grouped

    except Exception as e:
        logger.error("Ошибка при получении серверов по кластерам", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении серверов",
        ) from e


@router.get(
    "/clusters",
    summary="📍 Получить список кластеров",
    response_model=List[str],
    responses={
        200: {"description": "Список кластеров"},
    },
)
async def get_clusters(
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение списка всех кластеров"""
    server_orm = ServerORM(session=db)

    try:
        clusters = await server_orm.get_clusters()
        return clusters

    except Exception as e:
        logger.error("Ошибка при получении списка кластеров", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении кластеров",
        ) from e


@router.get(
    "/cluster/{cluster_name}",
    summary="📊 Информация о кластере",
    response_model=ClusterResponseSchema,
    responses={
        200: {"description": "Информация о кластере"},
        404: {"description": "Кластер не найден"},
    },
)
async def get_cluster_info(
    cluster_name: str = Path(..., description="Название кластера"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение детальной информации о кластере.

    Включает список серверов, статистику загрузки и доступность.
    """
    server_orm = ServerORM(session=db)

    try:
        cluster_info = await server_orm.get_cluster_info(cluster_name)
        return cluster_info

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(
            "Ошибка при получении информации о кластере",
            exc_info=e,
            extra={"cluster_name": cluster_name},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении информации",
        ) from e


@router.get(
    "/stats",
    summary="📊 Статистика серверов",
    response_model=ServerStatsSchema,
    responses={
        200: {"description": "Статистика"},
    },
)
async def get_server_stats(
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение общей статистики по всем серверам.

    Включает количество серверов по статусам, регионам,
    общую емкость и среднюю загрузку.
    """
    server_orm = ServerORM(session=db)

    try:
        stats = await server_orm.get_server_stats()
        return stats

    except Exception as e:
        logger.error("Ошибка при получении статистики серверов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.get(
    "/optimal",
    summary="🎯 Выбрать оптимальный сервер",
    response_model=ServerResponseSchema,
    responses={
        200: {"description": "Оптимальный сервер"},
        404: {"description": "Подходящий сервер не найден"},
    },
)
async def get_optimal_server(
    cluster_name: Optional[str] = Query(None, description="Предпочтительный кластер"),
    region: Optional[ServerRegion] = Query(None, description="Предпочтительный регион"),
    require_premium: bool = Query(False, description="Требуется премиум"),
    user_level: int = Query(0, ge=0, le=100, description="Уровень пользователя"),
    max_load: int = Query(80, ge=0, le=100, description="Макс. загрузка %"),
    preferred_protocols: Optional[List[str]] = Query(
        None, description="Предпочтительные протоколы"
    ),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Выбор оптимального сервера для подключения.

    Учитывает загрузку, приоритет, пинг и другие факторы.
    """
    server_orm = ServerORM(session=db)

    try:
        selection = ServerSelectionSchema(
            cluster_name=cluster_name,
            region=region,
            require_premium=require_premium,
            user_level=user_level,
            max_load=max_load,
            preferred_protocols=preferred_protocols,
        )

        server = await server_orm.get_optimal_server(selection)

        if not server:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Не найдено подходящих серверов с указанными критериями",
            )

        return ServerResponseSchema.model_validate(server)

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Ошибка при выборе оптимального сервера", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при выборе сервера",
        ) from e


@router.get(
    "/{server_id}",
    summary="🔍 Получить сервер по ID",
    response_model=ServerResponseSchema,
    responses={
        200: {"description": "Данные сервера"},
        404: {"description": "Сервер не найден"},
    },
)
async def get_server(
    server_id: int = Path(..., description="ID сервера"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение сервера по ID"""
    server_orm = ServerORM(session=db)

    try:
        server = await server_orm.get_by_id(server_id)
        return ServerResponseSchema.model_validate(server)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении сервера",
            exc_info=e,
            extra={"server_id": server_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении сервера",
        ) from e


@router.get(
    "/name/{server_name}",
    summary="🔍 Получить сервер по имени",
    response_model=ServerResponseSchema,
    responses={
        200: {"description": "Данные сервера"},
        404: {"description": "Сервер не найден"},
    },
)
async def get_server_by_name(
    server_name: str = Path(..., description="Имя сервера"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение сервера по имени"""
    server_orm = ServerORM(session=db)

    try:
        server = await server_orm.get_server_by_name(server_name)

        if not server:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Сервер с именем '{server_name}' не найден",
            )

        return ServerResponseSchema.model_validate(server)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении сервера по имени",
            exc_info=e,
            extra={"server_name": server_name},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении сервера",
        ) from e


@router.put(
    "/{server_id}",
    summary="✏️ Обновить сервер",
    response_model=ServerResponseSchema,
    responses={
        200: {"description": "Сервер обновлён"},
        404: {"description": "Сервер не найден"},
        400: {"description": "Некорректные данные"},
    },
)
async def update_server(
    server_id: int = Path(..., description="ID сервера"),
    server_data: ServerUpdateSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление данных VPN сервера.

    Имя сервера и кластер изменить нельзя.
    """
    server_orm = ServerORM(session=db)

    try:
        server = await server_orm.update_object(server_id, server_data)
        await db.commit()

        logger.info(
            "Сервер успешно обновлен",
            extra={"server_id": server_id},
        )

        return ServerResponseSchema.model_validate(server)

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
            "Ошибка при обновлении сервера",
            exc_info=e,
            extra={"server_id": server_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/{server_id}/status",
    summary="🔄 Обновить статус сервера",
    response_model=ServerResponseSchema,
    responses={
        200: {"description": "Статус обновлен"},
        404: {"description": "Сервер не найден"},
    },
)
async def update_server_status(
    server_id: int = Path(..., description="ID сервера"),
    server_status: ServerStatus = Query(..., description="Новый статус"),
    load_percent: Optional[int] = Query(None, ge=0, le=100, description="Загрузка %"),
    active_keys_count: Optional[int] = Query(None, ge=0, description="Активных ключей"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Быстрое обновление статуса сервера.

    Используется для обновления состояния после мониторинга.
    """
    server_orm = ServerORM(session=db)

    try:
        server = await server_orm.update_server_status(
            server_id=server_id,
            status=server_status,
            load_percent=load_percent,
            active_keys_count=active_keys_count,
        )
        return ServerResponseSchema.model_validate(server)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении статуса сервера",
            exc_info=e,
            extra={"server_id": server_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/{server_id}/health-check",
    summary="🏥 Проверка здоровья сервера",
    response_model=ServerResponseSchema,
    responses={
        200: {"description": "Результаты проверки обработаны"},
        404: {"description": "Сервер не найден"},
    },
)
async def update_health_check(
    server_id: int = Path(..., description="ID сервера"),
    health_data: ServerHealthCheckSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление результатов проверки здоровья сервера.

    После 3 неудачных проверок сервер помечается как offline.
    """
    server_orm = ServerORM(session=db)

    try:
        server = await server_orm.update_health_check(
            server_id=server_id,
            health_check=health_data,
        )
        return ServerResponseSchema.model_validate(server)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении проверки здоровья",
            exc_info=e,
            extra={"server_id": server_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/{server_id}/enable",
    summary="✅ Включить сервер",
    response_model=ServerResponseSchema,
    responses={
        200: {"description": "Сервер включен"},
        404: {"description": "Сервер не найден"},
    },
)
async def enable_server(
    server_id: int = Path(..., description="ID сервера"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Включение сервера"""
    server_orm = ServerORM(session=db)

    try:
        server = await server_orm.update_object(
            server_id,
            ServerUpdateSchema.model_validate({"enabled": True}),
        )

        return ServerResponseSchema.model_validate(server)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при включении сервера",
            exc_info=e,
            extra={"server_id": server_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/{server_id}/disable",
    summary="🚫 Отключить сервер",
    response_model=ServerResponseSchema,
    responses={
        200: {"description": "Сервер отключен"},
        404: {"description": "Сервер не найден"},
    },
)
async def disable_server(
    server_id: int = Path(..., description="ID сервера"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Отключение сервера"""
    server_orm = ServerORM(session=db)

    try:
        server = await server_orm.update_object(
            server_id,
            ServerUpdateSchema.model_validate({"enabled": False}),
        )

        return ServerResponseSchema.model_validate(server)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при отключении сервера",
            exc_info=e,
            extra={"server_id": server_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/cluster/{cluster_name}/balance",
    summary="⚖️ Балансировка нагрузки кластера",
    responses={
        200: {"description": "План миграций"},
    },
)
async def balance_cluster_load(
    cluster_name: str = Path(..., description="Название кластера"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Расчет плана балансировки нагрузки в кластере.

    Возвращает список рекомендуемых миграций ключей
    между серверами для равномерного распределения нагрузки.
    """
    server_orm = ServerORM(session=db)

    try:
        migrations = await server_orm.balance_cluster_load(cluster_name)

        return {
            "cluster_name": cluster_name,
            "migrations": [
                {
                    "from_server": m[0],
                    "to_server": m[1],
                    "keys_count": m[2],
                }
                for m in migrations
            ],
            "total_migrations": len(migrations),
        }

    except Exception as e:
        logger.error(
            "Ошибка при балансировке нагрузки кластера",
            exc_info=e,
            extra={"cluster_name": cluster_name},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при балансировке",
        ) from e


@router.post(
    "/disable-overloaded",
    summary="🔥 Отключить перегруженные серверы",
    responses={
        200: {"description": "Список отключенных серверов"},
    },
)
async def disable_overloaded_servers(
    threshold: int = Query(95, ge=50, le=100, description="Порог загрузки %"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Автоматическое отключение перегруженных серверов.

    Серверы с загрузкой выше порога помечаются как OVERLOADED
    и отключаются от приема новых подключений.
    """
    server_orm = ServerORM(session=db)

    try:
        disabled = await server_orm.disable_overloaded_servers(threshold)

        return {
            "message": f"Отключено {len(disabled)} перегруженных серверов",
            "disabled_servers": disabled,
            "threshold": threshold,
        }

    except Exception as e:
        await db.rollback()
        logger.error("Ошибка при отключении перегруженных серверов", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при отключении",
        ) from e


@router.patch(
    "/name/{server_name}/update-keys-count",
    summary="🔢 Обновить количество ключей",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Количество обновлено"},
    },
)
async def update_server_keys_count(
    server_name: str = Path(..., description="Имя сервера"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Пересчет количества активных ключей на сервере.

    Синхронизирует счетчик с реальным количеством ключей в БД.
    """
    server_orm = ServerORM(session=db)

    try:
        await server_orm.update_server_keys_count(server_name)

    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении количества ключей",
            exc_info=e,
            extra={"server_name": server_name},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при обновлении",
        ) from e


@router.get(
    "/check-name/{server_name}",
    summary="✔️ Проверить уникальность имени",
    response_model=bool,
    responses={
        200: {"description": "Результат проверки"},
    },
)
async def check_unique_server_name(
    server_name: str = Path(..., description="Имя сервера"),
    cluster_name: Optional[str] = Query(None, description="Кластер"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Проверка уникальности имени сервера.

    Возвращает true если имя уникально.
    """
    server_orm = ServerORM(session=db)

    try:
        is_unique = await server_orm.check_unique_server_name(
            server_name=server_name,
            cluster_name=cluster_name,
        )
        return is_unique

    except Exception as e:
        logger.error(
            "Ошибка при проверке уникальности имени",
            exc_info=e,
            extra={"server_name": server_name},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при проверке",
        ) from e


@router.delete(
    "/{server_id}",
    summary="🗑️ Удалить сервер",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Сервер удалён"},
        404: {"description": "Сервер не найден"},
        409: {"description": "Сервер имеет активные ключи"},
    },
)
async def delete_server(
    server_id: int = Path(..., description="ID сервера"),
    force: bool = Query(False, description="Принудительное удаление"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление VPN сервера.

    По умолчанию сервер нельзя удалить, если на нем есть активные ключи.
    Используйте force=true для принудительного удаления.
    """
    server_orm = ServerORM(session=db)

    try:
        server = await server_orm.get_by_id(server_id)

        # Проверяем наличие активных ключей
        if not force and server.active_keys_count > 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Сервер имеет {server.active_keys_count} активных ключей. "
                "Используйте force=true для принудительного удаления",
            )

        await server_orm.delete_object(server_id)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при удалении сервера",
            exc_info=e,
            extra={"server_id": server_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e
