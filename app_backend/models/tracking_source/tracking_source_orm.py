from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import and_, func, not_, select
from sqlalchemy.orm import selectinload

from models.base_abc import BaseORM
from models.user import User
from schemas.tracking_source_schemas import TrackingSourceUpdateSchema

# TODO: Убрать комментарий когда будет готова полноценная модель Payment
# from models.payment import Payment
from .tracking_source_model import TrackingSource


class TrackingSourceORM(BaseORM["TrackingSource"]):
    """
    ORM модель источника трафика
    """

    model = TrackingSource

    async def get_by_code(self, code: str) -> Optional[TrackingSource]:
        """
        Получение источника по коду
        :param code: Уникальный код источника
        :return: Объект источника или None
        """
        sources = await self.get_all_objects(filters={"code": code.lower()}, limit=1)
        return sources[0] if sources else None

    async def get_all_with_stats(self) -> List[Dict[str, Any]]:
        """
        Получение всех источников со статистикой
        :return: Список словарей со статистикой по каждому источнику
        """
        try:
            # Подзапрос для подсчёта регистраций
            registrations_subq = (
                select(func.count(func.distinct(User.telegram_id)))
                .where(User.source_code == TrackingSource.code)
                .correlate(TrackingSource)
                .scalar_subquery()
            )

            # Подзапрос для подсчёта пробных периодов
            trials_subq = (
                select(func.count(func.distinct(User.telegram_id)))
                .where(
                    and_(
                        User.source_code == TrackingSource.code,
                        User.trial > 0,  # Учитываем и расширенный триал (-1)
                    )
                )
                .correlate(TrackingSource)
                .scalar_subquery()
            )

            # Подзапрос для подсчёта платежей
            # TODO: Раскомментировать когда будет готова модель Payment
            payments_subq = select(func.literal(0)).scalar_subquery()
            # payments_subq = (
            #     select(func.count(func.distinct(Payment.telegram_id)))
            #     .join(User, Payment.telegram_id == User.telegram_id)
            #     .where(
            #         and_(
            #             User.source_code == TrackingSource.code,
            #             Payment.status == "success"
            #         )
            #     )
            #     .correlate(TrackingSource)
            #     .scalar_subquery()
            # )

            # Основной запрос
            query = select(
                TrackingSource.id,
                TrackingSource.code,
                TrackingSource.name,
                TrackingSource.source_type,
                TrackingSource.created_at,
                TrackingSource.is_active,
                registrations_subq.label("registrations"),
                trials_subq.label("trials"),
                payments_subq.label("payments"),
            ).order_by(TrackingSource.created_at.desc())

            result = await self.session.execute(query)
            rows = result.all()

            return [
                {
                    "id": row.id,
                    "code": row.code,
                    "name": row.name,
                    "source_type": row.source_type,
                    "created_at": row.created_at,
                    "is_active": row.is_active,
                    "registrations": row.registrations or 0,
                    "trials": row.trials or 0,
                    "payments": row.payments or 0,
                    "conversion_rate": round(
                        (
                            (row.payments / row.registrations * 100)
                            if row.registrations > 0
                            else 0
                        ),
                        2,
                    ),
                }
                for row in rows
            ]

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении источников со статистикой", exc_info=exc
            )
            raise

    async def get_detailed_stats(self, code: str) -> Optional[Dict[str, Any]]:
        """
        Получение детальной статистики по конкретному источнику
        :param code: Код источника
        :return: Словарь с детальной статистикой или None
        """
        try:
            # Нормализуем код
            code = code.lower()

            # Подзапросы для статистики
            reg_subq = (
                select(func.count(func.distinct(User.telegram_id)))
                .where(User.source_code == code)
                .scalar_subquery()
            )

            trial_subq = (
                select(func.count(func.distinct(User.telegram_id)))
                .where(
                    and_(
                        User.source_code == code,
                        User.trial != 0,  # И обычный триал, и расширенный
                    )
                )
                .scalar_subquery()
            )

            # Уникальные плательщики
            # TODO: Раскомментировать когда будет готова модель Payment
            payments_subq = select(func.literal(0)).scalar_subquery()
            # payments_subq = (
            #     select(func.count(func.distinct(Payment.telegram_id)))
            #     .join(User, Payment.telegram_id == User.telegram_id)
            #     .where(
            #         and_(
            #             User.source_code == code,
            #             Payment.status == "success",
            #             not_(Payment.payment_system.in_(["coupon", "referral"]))
            #         )
            #     )
            #     .scalar_subquery()
            # )

            # Общая сумма платежей
            amount_subq = select(func.literal(0)).scalar_subquery()
            # amount_subq = (
            #     select(func.coalesce(func.sum(Payment.amount), 0))
            #     .join(User, Payment.telegram_id == User.telegram_id)
            #     .where(
            #         and_(
            #             User.source_code == code,
            #             Payment.status == "success",
            #             not_(Payment.payment_system.in_(["coupon", "referral"]))
            #         )
            #     )
            #     .scalar_subquery()
            # )

            # Средний чек
            avg_payment_subq = select(func.literal(0)).scalar_subquery()
            # avg_payment_subq = (
            #     select(func.coalesce(func.avg(Payment.amount), 0))
            #     .join(User, Payment.telegram_id == User.telegram_id)
            #     .where(
            #         and_(
            #             User.source_code == code,
            #             Payment.status == "success",
            #             not_(Payment.payment_system.in_(["coupon", "referral"]))
            #         )
            #     )
            #     .scalar_subquery()
            # )

            # Основной запрос
            query = select(
                TrackingSource.id,
                TrackingSource.name,
                TrackingSource.code,
                TrackingSource.source_type,
                TrackingSource.description,
                TrackingSource.created_at,
                TrackingSource.created_by,
                TrackingSource.is_active,
                reg_subq.label("registrations"),
                trial_subq.label("trials"),
                payments_subq.label("unique_payers"),
                amount_subq.label("total_amount"),
                avg_payment_subq.label("avg_payment"),
            ).where(TrackingSource.code == code)

            result = await self.session.execute(query)
            row = result.first()

            if not row:
                return None

            registrations = row.registrations or 0
            trials = row.trials or 0
            unique_payers = row.unique_payers or 0

            return {
                "id": row.id,
                "name": row.name,
                "code": row.code,
                "source_type": row.source_type,
                "description": row.description,
                "created_at": row.created_at,
                "created_by": row.created_by,
                "is_active": row.is_active,
                "statistics": {
                    "registrations": registrations,
                    "trials": trials,
                    "unique_payers": unique_payers,
                    "total_amount": float(row.total_amount or 0),
                    "avg_payment": float(row.avg_payment or 0),
                    "trial_conversion": round(
                        (trials / registrations * 100) if registrations > 0 else 0, 2
                    ),
                    "payment_conversion": round(
                        (
                            (unique_payers / registrations * 100)
                            if registrations > 0
                            else 0
                        ),
                        2,
                    ),
                    "ltv": round(
                        (
                            (float(row.total_amount) / registrations)
                            if registrations > 0
                            else 0
                        ),
                        2,
                    ),
                },
            }

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении детальной статистики источника",
                exc_info=exc,
                extra={"code": code},
            )
            raise

    async def deactivate(self, code: str) -> TrackingSource:
        """
        Деактивация источника
        :param code: Код источника
        :return: Обновлённый объект источника
        """
        try:
            source = await self.get_by_code(code)
            if not source:
                raise ValueError(f"Источник с кодом {code} не найден")

            updated = await self.update_object(
                source.id,
                TrackingSourceUpdateSchema.model_validate({"is_active": False}),
            )

            self.logger.info(
                "Источник трафика деактивирован", extra={"code": code, "id": source.id}
            )

            return updated

        except Exception as exc:
            self.logger.error(
                "Ошибка при деактивации источника", exc_info=exc, extra={"code": code}
            )
            raise

    async def get_active_sources(self) -> Sequence[TrackingSource]:
        """Получение всех активных источников"""
        return await self.get_all_objects(filters={"is_active": True})
