from datetime import datetime
from typing import List, Optional

from core import db_helper
from core import log as logger
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from models.notification.notification_model import NotificationType
from models.notification.notification_orm import NotificationORM
from schemas.notification_schemas import (NotificationBulkCheckSchema,
                                          NotificationCreateSchema,
                                          NotificationLogSchema,
                                          NotificationResponseSchema,
                                          NotificationStatsSchema,
                                          NotificationUpdateSchema,
                                          UserNotificationReadySchema)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/notifications", tags=["Уведомления"])


@router.post(
    "/",
    summary="📬 Создать запись уведомления",
    response_model=NotificationResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Запись уведомления создана"},
        400: {"description": "Некорректные данные"},
        409: {"description": "Конфликт данных"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_notification(
    notification_data: NotificationCreateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создание или обновление записи уведомления.

    Если запись для пользователя и типа уведомления уже существует,
    она будет обновлена.
    """
    notification_orm = NotificationORM(session=db)

    try:
        notification = await notification_orm.add_notification(notification_data)
        return NotificationResponseSchema.model_validate(notification)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Непредвиденная ошибка при создании уведомления",
            exc_info=e,
            extra={
                "telegram_id": notification_data.telegram_id,
                "type": notification_data.notification_type,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/user/{telegram_id}",
    summary="👤 Получить уведомления пользователя",
    response_model=List[NotificationResponseSchema],
    responses={
        200: {"description": "Список уведомлений пользователя"},
    },
)
async def get_user_notifications(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    only_active: bool = Query(False, description="Только активные уведомления"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение всех уведомлений конкретного пользователя.

    Возвращает историю уведомлений с информацией о времени отправки,
    статусе доставки и настройках частоты.
    """
    notification_orm = NotificationORM(session=db)

    try:
        filters = {"telegram_id": telegram_id}
        if only_active:
            filters["is_active"] = True

        notifications = await notification_orm.get_all_objects(
            filters=filters,
            order_by=notification_orm.model.last_notification_time.desc(),
        )

        return [NotificationResponseSchema.model_validate(n) for n in notifications]

    except Exception as e:
        logger.error(
            "Ошибка при получении уведомлений пользователя",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении уведомлений",
        ) from e


@router.get(
    "/user/{telegram_id}/type/{notification_type}",
    summary="📋 Получить конкретное уведомление",
    response_model=Optional[NotificationResponseSchema],
    responses={
        200: {"description": "Данные уведомления"},
        404: {"description": "Уведомление не найдено"},
    },
)
async def get_user_notification_by_type(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    notification_type: NotificationType = Path(..., description="Тип уведомления"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение информации о конкретном типе уведомления пользователя.
    """
    notification_orm = NotificationORM(session=db)

    try:
        notification = await notification_orm.get_notification(
            telegram_id, notification_type
        )

        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Уведомление типа '{notification_type}' для пользователя {telegram_id} не найдено",
            )

        return NotificationResponseSchema.model_validate(notification)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении уведомления",
            exc_info=e,
            extra={
                "telegram_id": telegram_id,
                "type": notification_type,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении уведомления",
        ) from e


@router.get(
    "/check/{telegram_id}/type/{notification_type}",
    summary="✅ Проверить возможность отправки",
    response_model=dict,
    responses={
        200: {"description": "Результат проверки"},
    },
)
async def check_notification_time(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    notification_type: NotificationType = Path(..., description="Тип уведомления"),
    hours: Optional[int] = Query(None, ge=1, le=720, description="Интервал в часах"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Проверка, можно ли отправить уведомление пользователю.

    Учитывает настройки частоты и время последней отправки.
    """
    notification_orm = NotificationORM(session=db)

    try:
        can_send = await notification_orm.check_notification_time(
            telegram_id, notification_type, hours
        )

        notification = await notification_orm.get_notification(
            telegram_id, notification_type
        )

        return {
            "can_send": can_send,
            "last_notification_time": (
                notification.last_notification_time.isoformat()
                if notification
                else None
            ),
            "hours_since_last": (
                notification.hours_since_last if notification else None
            ),
            "frequency_hours": (
                notification.frequency_hours if notification else hours or 24
            ),
        }

    except Exception as e:
        logger.error(
            "Ошибка при проверке времени уведомления",
            exc_info=e,
            extra={
                "telegram_id": telegram_id,
                "type": notification_type,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при проверке",
        ) from e


@router.post(
    "/bulk-check",
    summary="👥 Массовая проверка пользователей",
    response_model=List[UserNotificationReadySchema],
    responses={
        200: {"description": "Список пользователей готовых к уведомлению"},
        400: {"description": "Некорректные параметры"},
    },
)
async def check_notifications_bulk(
    check_data: NotificationBulkCheckSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Массовая проверка пользователей для отправки уведомлений.

    Возвращает список пользователей, которым можно отправить
    уведомление указанного типа с учетом интервалов.
    """
    notification_orm = NotificationORM(session=db)

    try:
        users = await notification_orm.check_notifications_bulk(check_data)
        return users

    except Exception as e:
        logger.error(
            "Ошибка при массовой проверке уведомлений",
            exc_info=e,
            extra={"type": check_data.notification_type},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при проверке",
        ) from e


@router.patch(
    "/user/{telegram_id}/type/{notification_type}/status",
    summary="📝 Обновить статус доставки",
    response_model=NotificationResponseSchema,
    responses={
        200: {"description": "Статус обновлён"},
        404: {"description": "Уведомление не найдено"},
    },
)
async def update_notification_status(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    notification_type: NotificationType = Path(..., description="Тип уведомления"),
    success: bool = Query(..., description="Успешность доставки"),
    error_message: Optional[str] = Query(None, description="Сообщение об ошибке"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление статуса доставки уведомления.

    Вызывается после попытки отправки уведомления для
    фиксации результата.
    """
    notification_orm = NotificationORM(session=db)

    try:
        updated = await notification_orm.update_notification_status(
            telegram_id, notification_type, success, error_message
        )

        if not updated:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Уведомление типа '{notification_type}' для пользователя {telegram_id} не найдено",
            )
        return NotificationResponseSchema.model_validate(updated)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении статуса уведомления",
            exc_info=e,
            extra={
                "telegram_id": telegram_id,
                "type": notification_type,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при обновлении статуса",
        ) from e


@router.put(
    "/user/{telegram_id}/type/{notification_type}",
    summary="✏️ Обновить настройки уведомления",
    response_model=NotificationResponseSchema,
    responses={
        200: {"description": "Настройки обновлены"},
        404: {"description": "Уведомление не найдено"},
        400: {"description": "Некорректные данные"},
    },
)
async def update_notification_settings(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    notification_type: NotificationType = Path(..., description="Тип уведомления"),
    update_data: NotificationUpdateSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление настроек уведомления.

    Позволяет изменить частоту, язык, канал доставки и другие параметры.
    """
    notification_orm = NotificationORM(session=db)

    try:
        notification = await notification_orm.get_notification(
            telegram_id, notification_type
        )

        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Уведомление типа '{notification_type}' для пользователя {telegram_id} не найдено",
            )

        updated = await notification_orm.update_object(notification.id, update_data)
        return NotificationResponseSchema.model_validate(updated)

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
            "Ошибка при обновлении настроек уведомления",
            exc_info=e,
            extra={
                "telegram_id": telegram_id,
                "type": notification_type,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при обновлении",
        ) from e


@router.post(
    "/schedule",
    summary="⏰ Запланировать уведомление",
    response_model=NotificationResponseSchema,
    responses={
        200: {"description": "Уведомление запланировано"},
        400: {"description": "Некорректные данные"},
    },
)
async def schedule_notification(
    telegram_id: int = Query(..., description="ID пользователя в Telegram"),
    notification_type: NotificationType = Query(..., description="Тип уведомления"),
    scheduled_time: datetime = Query(..., description="Время отправки"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Планирование уведомления на конкретное время.

    Создает или обновляет запись с указанным временем следующей отправки.
    """
    notification_orm = NotificationORM(session=db)

    try:
        if scheduled_time <= datetime.now():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Время планирования должно быть в будущем",
            )

        notification = await notification_orm.schedule_notification(
            telegram_id, notification_type, scheduled_time
        )
        return NotificationResponseSchema.model_validate(notification)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при планировании уведомления",
            exc_info=e,
            extra={
                "telegram_id": telegram_id,
                "type": notification_type,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при планировании",
        ) from e


@router.get(
    "/scheduled",
    summary="📅 Получить запланированные уведомления",
    response_model=List[NotificationResponseSchema],
    responses={
        200: {"description": "Список запланированных уведомлений"},
    },
)
async def get_scheduled_notifications(
    notification_type: Optional[NotificationType] = Query(
        None, description="Фильтр по типу"
    ),
    limit: int = Query(100, ge=1, le=1000, description="Лимит записей"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка запланированных уведомлений.

    Возвращает уведомления, время отправки которых уже наступило.
    """
    notification_orm = NotificationORM(session=db)

    try:
        notifications = await notification_orm.get_scheduled_notifications(
            notification_type
        )

        # Ограничиваем количество
        if limit:
            notifications = notifications[:limit]

        return [NotificationResponseSchema.model_validate(n) for n in notifications]

    except Exception as e:
        logger.error(
            "Ошибка при получении запланированных уведомлений",
            exc_info=e,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка",
        ) from e


@router.get(
    "/stats",
    summary="📊 Статистика уведомлений",
    response_model=NotificationStatsSchema,
    responses={
        200: {"description": "Статистика"},
    },
)
async def get_notification_stats(
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение общей статистики по уведомлениям.

    Включает количество по типам, успешность доставки,
    частоту отправки и топ ошибок.
    """
    notification_orm = NotificationORM(session=db)

    try:
        stats = await notification_orm.get_notification_stats()
        return stats

    except Exception as e:
        logger.error("Ошибка при получении статистики уведомлений", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.delete(
    "/user/{telegram_id}/type/{notification_type}",
    summary="🗑️ Удалить уведомление",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Уведомление удалено"},
        404: {"description": "Уведомление не найдено"},
    },
)
async def delete_notification(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    notification_type: NotificationType = Path(..., description="Тип уведомления"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление записи уведомления.

    Полностью удаляет историю уведомлений указанного типа для пользователя.
    """
    notification_orm = NotificationORM(session=db)

    try:
        notification = await notification_orm.get_notification(
            telegram_id, notification_type
        )

        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Уведомление типа '{notification_type}' для пользователя {telegram_id} не найдено",
            )

        await notification_orm.delete_object(notification.id)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при удалении уведомления",
            exc_info=e,
            extra={
                "telegram_id": telegram_id,
                "type": notification_type,
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при удалении",
        ) from e


@router.post(
    "/cleanup",
    summary="🧹 Очистка старых уведомлений",
    responses={
        200: {"description": "Старые уведомления удалены"},
    },
)
async def cleanup_old_notifications(
    days: int = Query(90, ge=7, le=365, description="Старше скольких дней"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Удаление старых неактивных уведомлений.

    Очищает базу данных от записей старше указанного количества дней.
    """
    notification_orm = NotificationORM(session=db)

    try:
        count = await notification_orm.cleanup_old_notifications(days)

        return {
            "message": f"Удалено {count} старых уведомлений",
            "count": count,
            "days": days,
        }

    except Exception as e:
        await db.rollback()
        logger.error("Ошибка при очистке старых уведомлений", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при очистке",
        ) from e


@router.post(
    "/log",
    summary="📝 Записать лог уведомления",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Лог записан"},
    },
)
async def log_notification(
    log_data: NotificationLogSchema,
):
    """
    Логирование отправки уведомления.

    Используется для аудита и анализа доставки уведомлений.
    """
    try:
        # Здесь можно сохранить лог в отдельную таблицу
        # или отправить в систему мониторинга
        logger.info(
            "Лог уведомления",
            extra={
                "telegram_id": log_data.telegram_id,
                "type": log_data.notification_type,
                "success": log_data.success,
                "channel": log_data.delivery_channel,
                "delivery_time_ms": log_data.delivery_time_ms,
            },
        )

    except Exception as e:
        logger.error(
            "Ошибка при записи лога уведомления",
            exc_info=e,
            extra={"telegram_id": log_data.telegram_id},
        )
        # Не прерываем работу из-за ошибки логирования
        pass
