import secrets
from datetime import datetime, timedelta
from typing import Optional, Sequence

from models.base_abc import BaseORM
from models.gift import Gift
from models.tariff import Tariff
from models.user import User
from schemas.gift_schemas import (GiftActivateSchema, GiftCreateSchema,
                                  GiftDetailedResponseSchema, GiftStatsSchema)
from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError


class GiftORM(BaseORM[Gift]):
    """
    ORM модель для работы с подарками
    """

    model = Gift

    async def create_gift(
        self,
        schema: GiftCreateSchema,
    ) -> Gift:
        """
        Создание подарка
        :param schema: Схема создания
        :return: Созданный подарок
        """
        try:
            # Генерируем уникальный ID подарка
            gift_id = self._generate_gift_id()

            # Генерируем уникальную ссылку
            gift_link = self._generate_gift_link(gift_id)

            # Рассчитываем срок действия
            expiry_time = datetime.now() + timedelta(days=schema.expiry_days)

            # Создаем данные для подарка
            gift_data = {
                "gift_id": gift_id,
                "sender_tg_id": schema.sender_tg_id,
                "selected_months": schema.selected_months,
                "expiry_time": expiry_time,
                "gift_link": gift_link,
                "tariff_id": schema.tariff_id,
                "amount": schema.amount,
                "promo_code": schema.promo_code,
                "metadata": schema.metadata,
            }

            # Создаем объект
            gift = self.model(**gift_data)
            self.session.add(gift)
            await self.session.flush()

            return gift

        except IntegrityError as exc:
            self.logger.error(
                "Ошибка уникальности при создании подарка",
                exc_info=exc,
                extra={"sender_id": schema.sender_tg_id},
            )
            # Пробуем еще раз с новым ID
            await self.session.rollback()
            return await self.create_gift(schema)
        except Exception as exc:
            self.logger.error(
                "Ошибка при создании подарка",
                exc_info=exc,
                extra={"sender_id": schema.sender_tg_id},
            )
            raise

    async def get_gift_by_id(
        self,
        gift_id: str,
    ) -> Optional[Gift]:
        """
        Получение подарка по ID.
        :param gift_id: ID подарка.
        :return: Подарок или None
        """
        query = select(self.model).where(self.model.gift_id == gift_id)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_gift_by_link(
        self,
        gift_link: str,
    ) -> Optional[Gift]:
        """
        Получение подарка по ссылке
        :param gift_link: Ссылка на подарок
        :return: Подарок или None
        """
        gifts = await self.get_all_objects(
            filters={"gift_link": gift_link},
            limit=1,
        )
        return gifts[0] if gifts else None

    async def activate_gift(
        self,
        schema: GiftActivateSchema,
    ) -> Gift:
        """
        Активация подарка
        :param schema: Схема активации
        :return: Активированный подарок
        """
        try:
            gift = await self.get_gift_by_id(schema.gift_id)

            if not gift:
                raise ValueError(f"Подарок {schema.gift_id} не найден")

            if gift.is_used:
                raise ValueError("Подарок уже использован")

            if gift.is_expired:
                raise ValueError("Срок действия подарка истёк")

            if gift.sender_tg_id == schema.recipient_tg_id:
                raise ValueError("Нельзя активировать свой собственный подарок")

            # Активируем подарок
            gift.activate(schema.recipient_tg_id)
            await self.session.flush()

            return gift

        except Exception as exc:
            self.logger.error(
                "Ошибка при активации подарка",
                exc_info=exc,
                extra={"gift_id": schema.gift_id},
            )
            raise

    async def get_user_sent_gifts(
        self,
        sender_tg_id: int,
        *,
        only_active: bool = False,
    ) -> Sequence[Gift]:
        """
        Получение отправленных подарков пользователя
        :param sender_tg_id: ID отправителя
        :param only_active: Только активные (не использованные и не истекшие)
        :return: Список подарков
        """
        filters = {"sender_tg_id": sender_tg_id}
        complex_filters = []

        if only_active:
            filters["is_used"] = False
            complex_filters.append(Gift.expiry_time > datetime.now())

        return await self.get_all_objects(
            filters=filters,
            complex_filters=complex_filters if complex_filters else None,
            order_by=Gift.created_at.desc(),
        )

    async def get_user_received_gifts(
        self,
        recipient_tg_id: int,
    ) -> Sequence[Gift]:
        """
        Получение полученных подарков пользователя
        :param recipient_tg_id: ID получателя
        :return: Список подарков
        """
        return await self.get_all_objects(
            filters={"recipient_tg_id": recipient_tg_id},
            order_by=Gift.used_at.desc(),
        )

    async def get_expiring_gifts(
        self,
        hours: int = 24,
    ) -> Sequence[Gift]:
        """
        Получение истекающих подарков
        :param hours: За сколько часов
        :return: Список подарков
        """
        expire_time = datetime.now() + timedelta(hours=hours)

        return await self.get_all_objects(
            filters={"is_used": False},
            complex_filters=[
                Gift.expiry_time > datetime.now(),
                Gift.expiry_time <= expire_time,
            ],
            order_by=Gift.expiry_time.asc(),
        )

    async def get_gift_details(
        self,
        gift_id: str,
    ) -> Optional[GiftDetailedResponseSchema]:
        """
        Получение детальной информации о подарке
        :param gift_id: ID подарка
        :return: Детальная информация или None
        """
        try:
            query = (
                select(
                    Gift,
                    User.username.label("sender_username"),
                    User.first_name.label("sender_first_name"),
                )
                .join(User, User.telegram_id == Gift.sender_tg_id)
                .where(Gift.gift_id == gift_id)
            )

            # Добавляем информацию о получателе если есть
            if await self.exists(gift_id=gift_id, is_used=True):
                query = query.add_columns(
                    select(User.username)
                    .where(User.telegram_id == Gift.recipient_tg_id)
                    .scalar_subquery()
                    .label("recipient_username"),
                    select(User.first_name)
                    .where(User.telegram_id == Gift.recipient_tg_id)
                    .scalar_subquery()
                    .label("recipient_first_name"),
                )

            # Добавляем информацию о тарифе если есть
            query = query.outerjoin(Tariff, Tariff.id == Gift.tariff_id).add_columns(
                Tariff.name.label("tariff_name"),
                Tariff.price_rub.label("tariff_price"),
            )

            result = await self.session.execute(query)
            row = result.first()

            if not row:
                return None

            gift = row.Gift
            return GiftDetailedResponseSchema.model_validate(
                {
                    **gift.__dict__,
                    "sender_username": row.sender_username,
                    "sender_first_name": row.sender_first_name,
                    "recipient_username": getattr(row, "recipient_username", None),
                    "recipient_first_name": getattr(row, "recipient_first_name", None),
                    "tariff_name": row.tariff_name,
                    "tariff_price": row.tariff_price,
                }
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении деталей подарка",
                exc_info=exc,
                extra={"gift_id": gift_id},
            )
            raise

    async def get_gift_stats(
        self,
        sender_tg_id: Optional[int] = None,
    ) -> GiftStatsSchema:
        """
        Получение статистики подарков
        :param sender_tg_id: ID отправителя (если None - общая статистика)
        :return: Статистика
        """
        try:
            base_filters = {}
            if sender_tg_id:
                base_filters["sender_tg_id"] = sender_tg_id

            # Общее количество
            total = await self.count_objects(filters=base_filters)

            # Использованные
            used_filters = {**base_filters, "is_used": True}
            used = await self.count_objects(filters=used_filters)

            # Истекшие
            expired = await self.count_objects(
                filters={**base_filters, "is_used": False},
                complex_filters=[Gift.expiry_time <= datetime.now()],
            )

            # Активные
            active = await self.count_objects(
                filters={**base_filters, "is_used": False},
                complex_filters=[Gift.expiry_time > datetime.now()],
            )

            # Общая сумма
            amount_query = select(func.sum(Gift.amount))
            if sender_tg_id:
                amount_query = amount_query.where(Gift.sender_tg_id == sender_tg_id)
            total_amount = await self.session.scalar(amount_query) or 0

            # Средние месяцы
            avg_months_query = select(func.avg(Gift.selected_months))
            if sender_tg_id:
                avg_months_query = avg_months_query.where(
                    Gift.sender_tg_id == sender_tg_id
                )
            avg_months = await self.session.scalar(avg_months_query) or 0

            # Распределение по месяцам
            months_query = select(
                Gift.selected_months,
                func.count(Gift.gift_id).label("count"),
            ).group_by(Gift.selected_months)
            if sender_tg_id:
                months_query = months_query.where(Gift.sender_tg_id == sender_tg_id)
            months_result = await self.session.execute(months_query)
            by_months = {row.selected_months: row.count for row in months_result}

            # Топ отправителей (если общая статистика)
            top_senders = []
            if not sender_tg_id:
                top_query = (
                    select(
                        Gift.sender_tg_id,
                        func.count(Gift.gift_id).label("gift_count"),
                        func.sum(Gift.amount).label("total_amount"),
                        User.username,
                        User.first_name,
                    )
                    .join(User, User.telegram_id == Gift.sender_tg_id)
                    .group_by(Gift.sender_tg_id, User.username, User.first_name)
                    .order_by(desc("gift_count"))
                    .limit(10)
                )
                top_result = await self.session.execute(top_query)
                top_senders = [
                    {
                        "sender_tg_id": row.sender_tg_id,
                        "gift_count": row.gift_count,
                        "total_amount": float(row.total_amount or 0),
                        "username": row.username,
                        "first_name": row.first_name,
                    }
                    for row in top_result
                ]

            return GiftStatsSchema(
                total_gifts=total,
                used_gifts=used,
                expired_gifts=expired,
                active_gifts=active,
                total_amount=float(total_amount),
                average_months=round(float(avg_months), 1),
                by_months=by_months,
                top_senders=top_senders,
                usage_rate=round(used / total * 100, 2) if total > 0 else 0,
                expiry_rate=round(expired / total * 100, 2) if total > 0 else 0,
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении статистики подарков",
                exc_info=exc,
            )
            raise

    async def cleanup_expired_gifts(
        self,
        days: int = 30,
    ) -> int:
        """
        Очистка истекших подарков
        :param days: Истекли более N дней назад
        :return: Количество удаленных
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=days)

            # Находим истекшие и неиспользованные
            expired_gifts = await self.get_all_objects(
                filters={"is_used": False},
                complex_filters=[Gift.expiry_time < cutoff_date],
            )

            # Удаляем
            for gift in expired_gifts:
                await self.session.delete(gift)

            count = len(expired_gifts)

            if count > 0:
                self.logger.info(
                    f"Удалено {count} истекших подарков",
                    extra={"count": count, "days": days},
                )

            return count

        except Exception as exc:
            self.logger.error(
                "Ошибка при очистке истекших подарков",
                exc_info=exc,
            )
            raise

    def _generate_gift_id(self) -> str:
        """Генерация уникального ID подарка"""
        return f"GIFT_{secrets.token_urlsafe(8).upper()}"

    def _generate_gift_link(self, gift_id: str) -> str:
        """Генерация уникальной ссылки на подарок"""
        token = secrets.token_urlsafe(16)
        return f"gift/{gift_id}/{token}"
