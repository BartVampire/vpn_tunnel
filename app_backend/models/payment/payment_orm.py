from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, Optional, Sequence

from models.base_abc import BaseORM
from models.payment.payment_model import Payment, PaymentStatus, PaymentSystem
from models.user import User
from schemas.payment_schemas import (PaymentCreateSchema, PaymentStatsSchema,
                                     PaymentUpdateSchema,
                                     UserPaymentStatsSchema)
from sqlalchemy import and_, func, select


class PaymentORM(BaseORM[Payment]):
    """
    ORM модель платежа
    """

    model = Payment

    async def create_payment(
        self,
        schema: PaymentCreateSchema,
        *,
        auto_success: bool = False,
    ) -> Payment:
        """
        Создание нового платежа
        :param schema: Схема создания платежа
        :param auto_success: Автоматически установить статус SUCCESS
        :return: Созданный платеж
        """
        try:
            # Проверяем существование пользователя
            user_exists = await self.session.execute(
                select(func.count())
                .select_from(User)
                .where(User.telegram_id == schema.telegram_id)
            )
            if not user_exists.scalar_one():
                raise ValueError(
                    f"Пользователь с telegram_id {schema.telegram_id} не найден"
                )

            # Создаем платеж
            payment_data = schema.model_dump()
            if auto_success:
                payment_data["status"] = PaymentStatus.SUCCESS

            payment = await self.create_object(
                PaymentCreateSchema.model_validate(payment_data)
            )

            return payment

        except Exception as exc:
            self.logger.error(
                "Ошибка при создании платежа",
                exc_info=exc,
                extra={"telegram_id": schema.telegram_id},
            )
            raise

    async def get_user_payments(
        self,
        telegram_id: int,
        *,
        limit: int = 50,
        offset: int = 0,
        only_successful: bool = False,
    ) -> Sequence[Payment]:
        """
        Получение платежей пользователя
        :param telegram_id: ID пользователя в Telegram
        :param limit: Лимит записей
        :param offset: Смещение
        :param only_successful: Только успешные платежи
        :return: Список платежей
        """
        filters = {"telegram_id": telegram_id}
        if only_successful:
            filters["status"] = PaymentStatus.SUCCESS

        return await self.get_all_objects(
            filters=filters,
            limit=limit,
            offset=offset,
            order_by=Payment.created_at.desc(),
            load_relationships=["tariff"],
        )

    async def get_last_payment(
        self, telegram_id: int, *, only_successful: bool = True
    ) -> Optional[Payment]:
        """
        Получение последнего платежа пользователя
        :param telegram_id: ID пользователя
        :param only_successful: Только успешный платеж
        :return: Последний платеж или None
        """
        payments = await self.get_user_payments(
            telegram_id, limit=1, only_successful=only_successful
        )
        return payments[0] if payments else None

    async def update_payment_status(
        self,
        payment_id: int,
        status: PaymentStatus,
        *,
        external_payment_id: Optional[str | PaymentStatus] = None,
        metadata_update: Optional[Dict[str, Any]] = None,
    ) -> Payment:
        """
        Обновление статуса платежа
        :param payment_id: ID платежа
        :param status: Новый статус
        :param external_payment_id: ID во внешней системе
        :param metadata_update: Обновление метаданных
        :return: Обновленный платеж
        """
        try:
            payment = await self.get_by_id(payment_id)

            update_data = {"status": status}
            if external_payment_id:
                update_data["external_payment_id"] = external_payment_id

            # Обновляем метаданные если нужно
            if metadata_update and payment.metadata:
                current_metadata = payment.metadata.copy()
                current_metadata.update(metadata_update)
                update_data["payment_metadata"] = current_metadata
            elif metadata_update:
                update_data["payment_metadata"] = metadata_update

            updated = await self.update_object(
                payment_id,
                PaymentUpdateSchema.model_validate(update_data),
            )

            return updated

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении статуса платежа",
                exc_info=exc,
                extra={"payment_id": payment_id},
            )
            raise

    async def get_payment_stats(
        self,
        *,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        payment_system: Optional[PaymentSystem] = None,
        exclude_test: bool = True,
    ) -> PaymentStatsSchema:
        """
        Получение статистики по платежам
        :param start_date: Начальная дата
        :param end_date: Конечная дата
        :param payment_system: Фильтр по платежной системе
        :param exclude_test: Исключить тестовые платежи
        :return: Статистика платежей
        """
        try:
            # Базовый запрос
            base_query = select(Payment)

            # Фильтры
            conditions = []
            if start_date:
                conditions.append(Payment.created_at >= start_date)
            if end_date:
                conditions.append(Payment.created_at <= end_date)
            if payment_system:
                conditions.append(Payment.payment_system == payment_system)
            if exclude_test:
                conditions.append(Payment.is_test == False)

            if conditions:
                base_query = base_query.where(and_(*conditions))

            # Общее количество
            total_count = await self.session.execute(
                select(func.count()).select_from(base_query.subquery())
            )
            total = total_count.scalar_one()

            # По статусам
            status_counts = await self.session.execute(
                select(Payment.status, func.count(Payment.id))
                .select_from(base_query.subquery())
                .group_by(Payment.status)
            )
            status_dict = dict(status_counts.all())

            # Суммы
            amount_stats = await self.session.execute(
                select(
                    func.sum(Payment.amount),
                    func.avg(Payment.amount),
                )
                .select_from(base_query.subquery())
                .where(Payment.status == PaymentStatus.SUCCESS)
            )
            total_amount, avg_amount = amount_stats.one()

            # Уникальные плательщики
            unique_payers = await self.session.execute(
                select(func.count(func.distinct(Payment.telegram_id))).select_from(
                    base_query.subquery()
                )
            )
            unique_count = unique_payers.scalar_one()

            return PaymentStatsSchema(
                total_count=total,
                successful_count=status_dict.get(PaymentStatus.SUCCESS, 0),
                failed_count=status_dict.get(PaymentStatus.FAILED, 0),
                pending_count=status_dict.get(PaymentStatus.PENDING, 0),
                total_amount=Decimal(str(total_amount or 0)),
                average_amount=Decimal(str(round(avg_amount or 0, 2))),
                unique_payers=unique_count,
            )

        except Exception as exc:
            self.logger.error("Ошибка при получении статистики платежей", exc_info=exc)
            raise

    async def get_user_payment_stats(self, telegram_id: int) -> UserPaymentStatsSchema:
        """
        Получение статистики платежей пользователя
        :param telegram_id: ID пользователя
        :return: Статистика пользователя
        """
        try:
            # Все платежи пользователя
            all_payments = await self.get_all_objects(
                filters={"telegram_id": telegram_id}
            )

            if not all_payments:
                return UserPaymentStatsSchema.model_validate(
                    {"telegram_id": telegram_id}
                )

            # Успешные платежи
            successful = [p for p in all_payments if p.status == PaymentStatus.SUCCESS]

            # Общая сумма
            total_spent = sum(p.amount for p in successful)

            # Последний платеж
            last_payment = max(all_payments, key=lambda p: p.created_at)

            # Предпочитаемая платежная система
            if successful:
                payment_systems = [p.payment_system for p in successful]
                preferred_system = max(set(payment_systems), key=payment_systems.count)
            else:
                preferred_system = None

            return UserPaymentStatsSchema(
                telegram_id=telegram_id,
                total_payments=len(all_payments),
                successful_payments=len(successful),
                total_spent=Decimal(str(total_spent)),
                last_payment_date=last_payment.created_at,
                preferred_payment_system=preferred_system,
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении статистики пользователя",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            raise

    async def get_expired_pending_payments(
        self, expire_hours: int = 24
    ) -> Sequence[Payment]:
        """
        Получение истекших pending платежей
        :param expire_hours: Количество часов до истечения
        :return: Список истекших платежей
        """
        expire_date = datetime.now() - timedelta(hours=expire_hours)

        return await self.get_all_objects(
            filters={"status": PaymentStatus.PENDING},
            complex_filters=[Payment.created_at < expire_date],
        )

    async def mark_expired_payments(self, expire_hours: int = 24) -> int:
        """
        Пометить истекшие платежи
        :param expire_hours: Количество часов до истечения
        :return: Количество помеченных платежей
        """
        try:
            expired_payments = await self.get_expired_pending_payments(expire_hours)

            for payment in expired_payments:
                await self.update_payment_status(payment.id, PaymentStatus.EXPIRED)

            await self._commit()

            return len(expired_payments)

        except Exception as exc:
            self.logger.error("Ошибка при пометке истекших платежей", exc_info=exc)
            raise

    async def check_duplicate_payment(
        self,
        telegram_id: int,
        amount: Decimal,
        payment_system: PaymentSystem,
        *,
        time_window_minutes: int = 5,
    ) -> bool:
        """
        Проверка на дублирующий платеж
        :param telegram_id: ID пользователя
        :param amount: Сумма
        :param payment_system: Платежная система
        :param time_window_minutes: Временное окно в минутах
        :return: True если найден дубликат
        """
        time_threshold = datetime.now() - timedelta(minutes=time_window_minutes)

        duplicate = await self.get_all_objects(
            filters={
                "telegram_id": telegram_id,
                "amount": amount,
                "payment_system": payment_system,
                "status": PaymentStatus.SUCCESS,
            },
            complex_filters=[Payment.created_at > time_threshold],
            limit=1,
        )

        return len(duplicate) > 0

    async def get_payments_by_external_id(
        self, external_payment_id: str
    ) -> Optional[Payment]:
        """
        Получение платежа по внешнему ID
        :param external_payment_id: ID во внешней системе
        :return: Платеж или None
        """
        payments = await self.get_all_objects(
            filters={"external_payment_id": external_payment_id}, limit=1
        )
        return payments[0] if payments else None
