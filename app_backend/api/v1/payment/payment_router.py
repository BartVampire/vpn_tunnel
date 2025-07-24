from datetime import datetime
from typing import List, Optional

from core import db_helper
from core import log as logger
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from models.payment.payment_orm import PaymentORM
from schemas.base_schemas import (PaginationRequestSchema,
                                  PaginationResponseSchema)
from schemas.payment_schemas import (PaymentCreateSchema, PaymentFilterSchema,
                                     PaymentRefundSchema,
                                     PaymentResponseSchema, PaymentStatsSchema,
                                     PaymentStatus, PaymentSystem,
                                     UserPaymentStatsSchema)
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/payments", tags=["Платежи"])


@router.post(
    "/",
    summary="💳 Создать платеж",
    response_model=PaymentResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Платеж успешно создан"},
        400: {"description": "Некорректные данные"},
        404: {"description": "Пользователь не найден"},
        409: {"description": "Дублирующий платеж"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_payment(
    payment_data: PaymentCreateSchema,
    auto_success: bool = Query(
        False,
        description="Автоматически установить статус SUCCESS (для тестов)",
    ),
    check_duplicate: bool = Query(
        True,
        description="Проверять на дублирующие платежи",
    ),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создание нового платежа.

    При check_duplicate=true проверяется наличие успешного платежа
    с той же суммой и платежной системой за последние 5 минут.
    """
    payment_orm = PaymentORM(session=db)

    try:
        # Проверка на дубликат
        if check_duplicate and payment_data.payment_system != PaymentSystem.TEST:
            is_duplicate = await payment_orm.check_duplicate_payment(
                telegram_id=payment_data.telegram_id,
                amount=payment_data.amount,
                payment_system=payment_data.payment_system,
            )

            if is_duplicate:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Обнаружен дублирующий платеж. Подождите несколько минут.",
                )

        # Создаем платеж
        payment = await payment_orm.create_payment(
            payment_data,
            auto_success=auto_success,
        )

        return payment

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
            "Непредвиденная ошибка при создании платежа",
            exc_info=e,
            extra={"telegram_id": payment_data.telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/",
    summary="📋 Получить список платежей",
    response_model=PaginationResponseSchema[PaymentResponseSchema],
    responses={
        200: {"description": "Список платежей"},
    },
)
async def get_payments(
    pagination: PaginationRequestSchema = Depends(),
    filters: PaymentFilterSchema = Depends(),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение списка платежей с фильтрацией и пагинацией.

    Поддерживается фильтрация по пользователю, статусу, платежной системе,
    тарифу, диапазону сумм и датам.
    """
    payment_orm = PaymentORM(session=db)

    try:
        # Формируем фильтры
        query_filters = {}
        complex_filters = []

        if filters.telegram_id:
            query_filters["telegram_id"] = filters.telegram_id
        if filters.status:
            query_filters["status"] = filters.status
        if filters.payment_system:
            query_filters["payment_system"] = filters.payment_system
        if filters.tariff_id:
            query_filters["tariff_id"] = filters.tariff_id
        if filters.currency:
            query_filters["currency"] = filters.currency
        if filters.is_test is not None:
            query_filters["is_test"] = filters.is_test

        # Диапазон сумм
        if filters.amount_min is not None:
            from models.payment.payment_model import Payment

            complex_filters.append(Payment.amount >= filters.amount_min)
        if filters.amount_max is not None:
            from models.payment.payment_model import Payment

            complex_filters.append(Payment.amount <= filters.amount_max)

        # Даты
        if filters.created_after:
            from models.payment.payment_model import Payment

            complex_filters.append(Payment.created_at >= filters.created_after)
        if filters.created_before:
            from models.payment.payment_model import Payment

            complex_filters.append(Payment.created_at <= filters.created_before)

        # Получаем платежи
        payments = await payment_orm.get_all_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
            limit=pagination.limit,
            offset=pagination.offset,
            load_relationships=["user", "tariff"],
        )

        # Общее количество
        total = await payment_orm.count_objects(
            filters=query_filters,
            complex_filters=complex_filters if complex_filters else None,
        )

        return PaginationResponseSchema[PaymentResponseSchema](
            items=[PaymentResponseSchema.model_validate(p) for p in payments],
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
        )

    except Exception as e:
        logger.error("Ошибка при получении списка платежей", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении списка платежей",
        ) from e


@router.get(
    "/user/{telegram_id}",
    summary="👤 Получить платежи пользователя",
    response_model=List[PaymentResponseSchema],
    responses={
        200: {"description": "Список платежей пользователя"},
    },
)
async def get_user_payments(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    limit: int = Query(50, ge=1, le=100, description="Количество записей"),
    offset: int = Query(0, ge=0, description="Смещение"),
    only_successful: bool = Query(False, description="Только успешные платежи"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение платежей конкретного пользователя.

    Платежи возвращаются в обратном хронологическом порядке.
    """
    payment_orm = PaymentORM(session=db)

    try:
        payments = await payment_orm.get_user_payments(
            telegram_id=telegram_id,
            limit=limit,
            offset=offset,
            only_successful=only_successful,
        )

        return [PaymentResponseSchema.model_validate(p) for p in payments]

    except Exception as e:
        logger.error(
            "Ошибка при получении платежей пользователя",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении платежей",
        ) from e


@router.get(
    "/stats",
    summary="📊 Получить общую статистику",
    response_model=PaymentStatsSchema,
    responses={
        200: {"description": "Статистика платежей"},
    },
)
async def get_payment_stats(
    start_date: Optional[datetime] = Query(None, description="Начальная дата (UTC)"),
    end_date: Optional[datetime] = Query(None, description="Конечная дата (UTC)"),
    payment_system: Optional[PaymentSystem] = Query(
        None, description="Платежная система"
    ),
    exclude_test: bool = Query(True, description="Исключить тестовые платежи"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение общей статистики по платежам.

    Включает количество платежей по статусам, общую сумму,
    средний чек и количество уникальных плательщиков.
    """
    payment_orm = PaymentORM(session=db)

    try:
        stats = await payment_orm.get_payment_stats(
            start_date=start_date,
            end_date=end_date,
            payment_system=payment_system,
            exclude_test=exclude_test,
        )

        return stats

    except Exception as e:
        logger.error("Ошибка при получении статистики платежей", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.get(
    "/stats/user/{telegram_id}",
    summary="👤 Статистика пользователя",
    response_model=UserPaymentStatsSchema,
    responses={
        200: {"description": "Статистика платежей пользователя"},
    },
)
async def get_user_payment_stats(
    telegram_id: int = Path(..., description="ID пользователя в Telegram"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получение статистики платежей конкретного пользователя.

    Включает общее количество платежей, сумму трат,
    предпочитаемую платежную систему и другие метрики.
    """
    payment_orm = PaymentORM(session=db)

    try:
        stats = await payment_orm.get_user_payment_stats(telegram_id)
        return stats

    except Exception as e:
        logger.error(
            "Ошибка при получении статистики пользователя",
            exc_info=e,
            extra={"telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении статистики",
        ) from e


@router.get(
    "/{payment_id}",
    summary="🔍 Получить платеж по ID",
    response_model=PaymentResponseSchema,
    responses={
        200: {"description": "Данные платежа"},
        404: {"description": "Платеж не найден"},
    },
)
async def get_payment(
    payment_id: int = Path(..., description="ID платежа"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение платежа по ID"""
    payment_orm = PaymentORM(session=db)

    try:
        payment = await payment_orm.get_by_id(payment_id)
        return PaymentResponseSchema.model_validate(payment)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении платежа",
            exc_info=e,
            extra={"payment_id": payment_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении платежа",
        ) from e


@router.get(
    "/external/{external_payment_id}",
    summary="🔍 Получить платеж по внешнему ID",
    response_model=PaymentResponseSchema,
    responses={
        200: {"description": "Данные платежа"},
        404: {"description": "Платеж не найден"},
    },
)
async def get_payment_by_external_id(
    external_payment_id: str = Path(..., description="ID во внешней системе"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение платежа по ID во внешней платежной системе"""
    payment_orm = PaymentORM(session=db)

    try:
        payment = await payment_orm.get_payments_by_external_id(external_payment_id)

        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Платеж с внешним ID '{external_payment_id}' не найден",
            )

        return PaymentResponseSchema.model_validate(payment)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Ошибка при получении платежа по внешнему ID",
            exc_info=e,
            extra={"external_payment_id": external_payment_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при получении платежа",
        ) from e


@router.patch(
    "/{payment_id}/status",
    summary="✏️ Обновить статус платежа",
    response_model=PaymentResponseSchema,
    responses={
        200: {"description": "Статус обновлен"},
        404: {"description": "Платеж не найден"},
        400: {"description": "Недопустимое изменение статуса"},
    },
)
async def update_payment_status(
    payment_id: int = Path(..., description="ID платежа"),
    payment_status: PaymentStatus = Query(..., description="Новый статус"),
    external_payment_id: Optional[str] = Query(
        None, description="ID во внешней системе"
    ),
    metadata: Optional[dict] = None,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Обновление статуса платежа.

    Обычно используется платежными системами для подтверждения
    или отмены платежа через webhooks.
    """
    payment_orm = PaymentORM(session=db)

    try:
        # Проверяем текущий статус
        current_payment = await payment_orm.get_by_id(payment_id)

        # Валидация изменения статуса
        if current_payment.status in [
            PaymentStatus.SUCCESS,
            PaymentStatus.REFUNDED,
        ]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Нельзя изменить статус платежа в статусе {current_payment.status}",
            )

        # Обновляем статус
        payment = await payment_orm.update_payment_status(
            payment_id=payment_id,
            status=payment_status,
            external_payment_id=external_payment_id,
            metadata_update=metadata,
        )

        return PaymentResponseSchema.model_validate(payment)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении статуса платежа",
            exc_info=e,
            extra={"payment_id": payment_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/{payment_id}/refund",
    summary="💸 Возврат платежа",
    response_model=PaymentResponseSchema,
    responses={
        200: {"description": "Возврат инициирован"},
        404: {"description": "Платеж не найден"},
        400: {"description": "Возврат невозможен"},
    },
)
async def refund_payment(
    payment_id: int = Path(..., description="ID платежа"),
    refund_data: PaymentRefundSchema = ...,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Инициирование возврата платежа.

    Возврат возможен только для успешных платежей,
    выполненных через внешние платежные системы.
    """
    payment_orm = PaymentORM(session=db)

    try:
        payment = await payment_orm.get_by_id(payment_id)

        # Проверка возможности возврата
        if not payment.can_be_refunded:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Возврат для данного платежа невозможен",
            )

        # Обновляем статус на REFUNDED
        updated = await payment_orm.update_payment_status(
            payment_id=payment_id,
            status=PaymentStatus.REFUNDED,
            metadata_update={
                "refund_reason": refund_data.reason,
                "refund_amount": (
                    float(refund_data.amount)
                    if refund_data.amount
                    else float(payment.amount)
                ),
                "refund_date": datetime.now().isoformat(),
            },
        )
        await db.commit()

        logger.info(
            "Инициирован возврат платежа",
            extra={
                "payment_id": payment_id,
                "reason": refund_data.reason,
            },
        )

        # TODO: Здесь должна быть интеграция с платежной системой
        # для реального возврата средств

        if refund_data.notify_user:
            # TODO: Отправить уведомление пользователю
            pass

        return PaymentResponseSchema.model_validate(updated)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при возврате платежа",
            exc_info=e,
            extra={"payment_id": payment_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/cleanup/expired",
    summary="🧹 Очистка истекших платежей",
    responses={
        200: {"description": "Истекшие платежи обработаны"},
    },
)
async def cleanup_expired_payments(
    expire_hours: int = Query(24, ge=1, le=168, description="Часов до истечения"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Пометка истекших pending платежей.

    Платежи в статусе PENDING, созданные более указанного
    количества часов назад, помечаются как EXPIRED.
    """
    payment_orm = PaymentORM(session=db)

    try:
        count = await payment_orm.mark_expired_payments(expire_hours)
        await db.commit()

        return {
            "message": f"Обработано {count} истекших платежей",
            "count": count,
            "expire_hours": expire_hours,
        }

    except Exception as e:
        await db.rollback()
        logger.error("Ошибка при очистке истекших платежей", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла ошибка при очистке",
        ) from e
