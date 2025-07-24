from datetime import datetime, timedelta
from typing import List, Optional

from core import db_helper
from core import log as logger
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from models.key.key_orm import KeyORM
from schemas.base_schemas import (PaginationRequestSchema,
                                  PaginationResponseSchema)
from schemas.key_schemas import (BulkKeyOperationSchema, KeyCreateSchema,
                                 KeyDetailedResponseSchema, KeyFilterSchema,
                                 KeyFreezeSchema, KeyRenewSchema,
                                 KeyResponseSchema, KeyStatsSchema, KeyStatus,
                                 KeyTrafficUpdateSchema, KeyUpdateSchema)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/keys", tags=["VPN ключи"])


@router.post(
    "/",
    summary="🔑 Создать VPN ключ",
    response_model=KeyResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Ключ успешно создан"},
        400: {"description": "Некорректные данные"},
        404: {"description": "Пользователь не найден"},
        409: {"description": "Ключ с таким ID уже существует"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_key(
    key_data: KeyCreateSchema,
    check_duplicate: bool = Query(True, description="Проверять дубликаты"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создание нового VPN ключа.

    Email и client_id должны быть уникальными.
    """
    key_orm = KeyORM(session=db)

    try:
        key = await key_orm.create_key(
            key_data,
            check_duplicate=check_duplicate,
        )
        return KeyResponseSchema.model_validate(key)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Непредвиденная ошибка при создании ключа",
            exc_info=e,
            extra={"telegram_id": key_data.telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/",
    summary="📋 Получить список ключей",
    response_model=PaginationResponseSchema[KeyResponseSchema],
    responses={
        200: {"description": "Список ключей"},
    },
)
async def get_keys(
    pagination: PaginationRequestSchema = Depends(),
    filters: KeyFilterSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка VPN ключей с фильтрацией и пагинацией.

    Поддерживается фильтрация по пользователю, серверу, статусу,
    типу протокола и другим параметрам.
    """
    key_orm = KeyORM(session=db)

    try:
        # Формируем фильтры
        query_filters = {}
        complex_filters = []

        if filters.telegram_id:
            query_filters["telegram_id"] = filters.telegram_id
        if filters.server_id:
            query_filters["server_id"] = filters.server_id
        if filters.status:
            query_filters["status"] = filters.status
        if filters.key_type:
            query_filters["key_type"] = filters.key_type
        if filters.is_frozen is not None:
            query_filters["is_frozen"] = filters.is_frozen
        if filters.tariff_id:
            query_filters["tariff_id"] = filters.tariff_id

        # Фильтр по истечению
        if filters.expires_in_days:
            from models.key import Key

            current_time = datetime.now()
            expire_time = current_time + timedelta(days=filters.expires_in_days)
            complex_filters.extend(
                [
                    Key.expiry_time > current_time,
                    Key.expiry_time <= expire_time,
                ]
            )

        # Фильтр по трафику
        if filters.has_traffic:
            from models.key import Key

            complex_filters.append((Key.total_upload + Key.total_download) > 0)

        # Поиск по email
        if filters.search:
            from models.key import Key

            complex_filters.append(Key.email.ilike(f"%{filters.search}%"))

        # Получаем ключи
        keys = await key_orm.get_all_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
            limit=pagination.limit,
            offset=pagination.offset,
            load_relationships=["user", "tariff"],
        )

        # Общее количество
        total = await key_orm.count_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
        )

        return PaginationResponseSchema[KeyResponseSchema](
            items=[KeyResponseSchema.model_validate(k) for k in keys],
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    except Exception as e:
        logger.error("Ошибка при получении списка ключей", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка ключей",
        ) from e


@router.get(
    "/user/{telegram_id}",
    summary="👤 Получить ключи пользователя",
    response_model=List[KeyResponseSchema],
    responses={
        200: {"description": "Список ключей пользователя"},
    },
)
async def get_user_keys(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    only_active: bool = Query(False, description="Только активные ключи"),
    include_expired: bool = Query(True, description="Включать истекшие"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение VPN ключей конкретного пользователя.

    Ключи возвращаются в обратном хронологическом порядке.
    """
    key_orm = KeyORM(session=db)

    try:
        keys = await key_orm.get_user_keys(
            telegram_id=telegram_id,
            only_active=only_active,
            include_expired=include_expired,
        )

        return [KeyResponseSchema.model_validate(k) for k in keys]

    except Exception as e:
        logger.error(
            "Ошибка при получении ключей пользователя",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении ключей",
        ) from e


@router.get(
    "/email/{email}",
    summary="📧 Получить ключ по email",
    response_model=KeyResponseSchema,
    responses={
        200: {"description": "Данные ключа"},
        404: {"description": "Ключ не найден"},
    },
)
async def get_key_by_email(
    email: str = Path(..., description="Email ключа"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение ключа по email"""
    key_orm = KeyORM(session=db)

    try:
        key = await key_orm.get_key_by_email(email)

        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ключ с email '{email}' не найден",
            )

        return KeyResponseSchema.model_validate(key)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении ключа по email",
            exc_info=e,
            extra={"email": email},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении ключа",
        ) from e


@router.get(
    "/email/{email}/details",
    summary="📊 Детальная информация о ключе",
    response_model=KeyDetailedResponseSchema,
    responses={
        200: {"description": "Детальная информация"},
        404: {"description": "Ключ не найден"},
    },
)
async def get_key_details(
    email: str = Path(..., description="Email ключа"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение детальной информации о ключе.

    Включает информацию о пользователе, тарифе и сервере.
    """
    key_orm = KeyORM(session=db)

    try:
        details = await key_orm.get_key_details(email)

        if not details:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ключ с email '{email}' не найден",
            )

        return details

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении детальной информации о ключе",
            exc_info=e,
            extra={"email": email},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении информации",
        ) from e


@router.get(
    "/client/{client_id}",
    summary="🔍 Получить ключ по id",
    response_model=KeyResponseSchema,
    responses={
        200: {"description": "Данные ключа"},
        404: {"description": "Ключ не найден"},
    },
)
async def get_key_by_client_id(
    client_id: int = Path(..., description="ID клиента"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение ключа по client_id"""
    key_orm = KeyORM(session=db)

    try:
        key = await key_orm.get_key_by_client_id(client_id)

        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ключ с client_id '{client_id}' не найден",
            )

        return KeyResponseSchema.model_validate(key)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении ключа по client_id",
            exc_info=e,
            extra={"client_id": client_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении ключа",
        ) from e


@router.get(
    "/stats",
    summary="📊 Статистика ключей",
    response_model=KeyStatsSchema,
    responses={
        200: {"description": "Статистика"},
    },
)
async def get_key_stats(
    telegram_id: Optional[int] = Query(None, description="Фильтр по пользователю"),
    server_id: Optional[str] = Query(None, description="Фильтр по серверу"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение статистики по VPN ключам.

    Включает количество ключей по статусам, трафик,
    распределение по серверам и типам.
    """
    key_orm = KeyORM(session=db)

    try:
        stats = await key_orm.get_key_stats(
            telegram_id=telegram_id,
            server_id=server_id,
        )

        return stats

    except Exception as e:
        logger.error("Ошибка при получении статистики ключей", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.get(
    "/expiring",
    summary="⏰ Истекающие ключи",
    response_model=List[KeyResponseSchema],
    responses={
        200: {"description": "Список истекающих ключей"},
    },
)
async def get_expiring_keys(
    days: int = Query(1, ge=1, le=30, description="За сколько дней"),
    not_notified: bool = Query(True, description="Только не уведомленные"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение ключей, истекающих в ближайшие дни.

    Используется для отправки уведомлений пользователям.
    """
    key_orm = KeyORM(session=db)

    try:
        keys = await key_orm.get_expiring_keys(
            days=days,
            not_notified=not_notified,
        )

        return [KeyResponseSchema.model_validate(k) for k in keys]

    except Exception as e:
        logger.error("Ошибка при получении истекающих ключей", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении ключей",
        ) from e


@router.put(
    "/{client_id}",
    summary="✏️ Обновить ключ",
    response_model=KeyResponseSchema,
    responses={
        200: {"description": "Ключ обновлён"},
        404: {"description": "Ключ не найден"},
        400: {"description": "Некорректные данные"},
    },
)
async def update_key(
    client_id: int = Path(..., description="ID клиента"),
    key_data: KeyUpdateSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление данных VPN ключа.
    """
    key_orm = KeyORM(session=db)

    try:
        key = await key_orm.get_key_by_client_id(client_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ключ с client_id '{client_id}' не найден",
            )

        updated = await key_orm.update_object(key.id, key_data)
        return KeyResponseSchema.model_validate(updated)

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
            "Ошибка при обновлении ключа",
            exc_info=e,
            extra={"client_id": client_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/{client_id}/renew",
    summary="🔄 Продлить ключ",
    response_model=KeyResponseSchema,
    responses={
        200: {"description": "Ключ продлён"},
        404: {"description": "Ключ не найден"},
    },
)
async def renew_key(
    client_id: int = Path(..., description="ID клиента"),
    renew_data: KeyRenewSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Продление срока действия ключа.

    Обычно вызывается после успешной оплаты.
    """
    key_orm = KeyORM(session=db)

    try:
        key = await key_orm.get_key_by_client_id(client_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ключ с client_id '{client_id}' не найден",
            )

        # Рассчитываем новое время истечения
        current_time = datetime.now()
        base_time = max(key.expiry_time, current_time)
        new_expiry = base_time + timedelta(days=renew_data.days)

        # Обновляем
        updated = await key_orm.update_key_expiry(
            client_id=client_id,
            new_expiry_time=new_expiry,
            reset_notifications=True,
        )

        # Обновляем тариф если указан
        if renew_data.tariff_id:
            updated = await key_orm.update_object(
                updated.id,
                KeyUpdateSchema.model_validate({"tariff_id": renew_data.tariff_id}),
            )

        return KeyResponseSchema.model_validate(updated)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при продлении ключа",
            exc_info=e,
            extra={"client_id": client_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/{client_id}/freeze",
    summary="❄️ Заморозить/разморозить ключ",
    response_model=KeyResponseSchema,
    responses={
        200: {"description": "Операция выполнена"},
        404: {"description": "Ключ не найден"},
        400: {"description": "Недопустимая операция"},
    },
)
async def freeze_unfreeze_key(
    client_id: int = Path(..., description="ID клиента"),
    freeze_data: KeyFreezeSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Заморозка или разморозка VPN ключа.

    При разморозке срок действия автоматически продлевается
    на время заморозки.
    """
    key_orm = KeyORM(session=db)

    try:
        if freeze_data.action == "freeze":
            key = await key_orm.freeze_key(
                client_id=client_id,
                reason=freeze_data.reason,
            )
        else:
            key = await key_orm.unfreeze_key(
                client_id=client_id,
                additional_days=freeze_data.additional_days or 0,
            )

        return KeyResponseSchema.model_validate(key)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при заморозке/разморозке ключа",
            exc_info=e,
            extra={"client_id": client_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/{client_id}/traffic",
    summary="📊 Обновить статистику трафика",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Трафик обновлён"},
        404: {"description": "Ключ не найден"},
    },
)
async def update_key_traffic(
    client_id: int = Path(..., description="ID клиента"),
    traffic_data: KeyTrafficUpdateSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление статистики трафика ключа.

    Обычно вызывается VPN сервером периодически.
    """
    key_orm = KeyORM(session=db)

    try:
        key = await key_orm.get_key_by_client_id(client_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ключ с client_id '{client_id}' не найден",
            )

        await key_orm.update_traffic(
            client_id=client_id,
            upload=traffic_data.upload,
            download=traffic_data.download,
        )

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении трафика",
            exc_info=e,
            extra={"client_id": client_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.patch(
    "/{client_id}/notify",
    summary="📬 Пометить как уведомленный",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Статус уведомления обновлён"},
        404: {"description": "Ключ не найден"},
    },
)
async def mark_key_notified(
    client_id: int = Path(..., description="ID клиента"),
    notification_type: str = Query(
        "expiry",
        description="Тип уведомления",
        pattern="^(expiry|24h)$",
    ),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Пометить ключ как уведомленный.

    Используется после успешной отправки уведомления.
    """
    key_orm = KeyORM(session=db)

    try:
        key = await key_orm.get_key_by_client_id(client_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ключ с client_id '{client_id}' не найден",
            )

        await key_orm.mark_as_notified(
            client_id=client_id,
            notification_type=notification_type,
        )
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении статуса уведомления",
            exc_info=e,
            extra={"client_id": client_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/bulk",
    summary="⚡ Массовые операции",
    responses={
        200: {"description": "Операция выполнена"},
        400: {"description": "Некорректные данные"},
    },
)
async def bulk_key_operation(
    operation_data: BulkKeyOperationSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Массовые операции с ключами.

    Поддерживаемые операции:
    - activate: активировать ключи
    - disable: отключить ключи
    - delete: удалить ключи
    - extend: продлить срок действия
    - notify: отправить уведомления
    """
    key_orm = KeyORM(session=db)

    try:
        results = {
            "success": [],
            "failed": [],
            "total": len(operation_data.client_ids),
        }

        for client_id in operation_data.client_ids:
            try:
                key = await key_orm.get_key_by_client_id(client_id)
                if not key:
                    results["failed"].append(
                        {
                            "client_id": client_id,
                            "error": "Ключ не найден",
                        }
                    )
                    continue

                if operation_data.operation == "activate":
                    await key_orm.update_object(
                        key.id,
                        KeyUpdateSchema.model_validate({"status": KeyStatus.ACTIVE}),
                    )

                elif operation_data.operation == "disable":
                    await key_orm.update_object(
                        key.id,
                        KeyUpdateSchema.model_validate({"status": KeyStatus.DISABLED}),
                    )

                elif operation_data.operation == "delete":
                    await key_orm.delete_object(key.id)

                elif operation_data.operation == "extend":
                    days = (
                        operation_data.params.get("days", 30)
                        if operation_data.params
                        else 30
                    )
                    new_expiry = key.expiry_time + timedelta(days=days)
                    await key_orm.update_key_expiry(client_id, new_expiry)

                elif operation_data.operation == "notify":
                    # TODO: Реализовать отправку уведомлений
                    pass

                results["success"].append(client_id)

            except Exception as e:
                results["failed"].append(
                    {
                        "client_id": client_id,
                        "error": str(e),
                    }
                )

        return results

    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при массовой операции с ключами",
            exc_info=e,
            extra={"operation": operation_data.operation},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.delete(
    "/{client_id}",
    summary="🗑️ Удалить ключ",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Ключ удалён"},
        404: {"description": "Ключ не найден"},
    },
)
async def delete_key(
    client_id: int = Path(..., description="ID клиента"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Удаление VPN ключа"""
    key_orm = KeyORM(session=db)

    try:
        key = await key_orm.get_key_by_client_id(client_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ключ с client_id '{client_id}' не найден",
            )

        await key_orm.delete_object(key.id)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при удалении ключа",
            exc_info=e,
            extra={"client_id": client_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/cleanup/expired",
    summary="🧹 Очистка истекших ключей",
    responses={
        200: {"description": "Истекшие ключи удалены"},
    },
)
async def cleanup_expired_keys(
    days_expired: int = Query(
        30, ge=1, le=365, description="Истекли более N дней назад"
    ),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление ключей, истекших более указанного количества дней назад.

    Используется для очистки базы данных от старых ключей.
    """
    key_orm = KeyORM(session=db)

    try:
        count = await key_orm.bulk_delete_expired(days_expired)

        return {
            "message": f"Удалено {count} истекших ключей",
            "count": count,
            "days_expired": days_expired,
        }

    except Exception as e:
        await db.rollback()
        logger.error("Ошибка при очистке истекших ключей", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при очистке",
        ) from e
