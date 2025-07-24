from datetime import datetime, timedelta
from typing import List, Optional, Sequence

from models.base_abc import BaseORM
from models.key import Key
from models.notification.notification_model import (Notification,
                                                    NotificationType)
from models.user import User
from schemas.notification_schemas import (NotificationBulkCheckSchema,
                                          NotificationCreateSchema,
                                          NotificationStatsSchema,
                                          NotificationUpdateSchema,
                                          UserNotificationReadySchema)
from sqlalchemy import and_, desc, func, select


class NotificationORM(BaseORM[Notification]):
    """
    ORM модель уведомлений
    """

    model = Notification

    async def add_notification(
        self,
        schema: NotificationCreateSchema,
    ) -> Notification:
        """
        Добавление записи уведомления
        :param schema: Схема создания
        :return: Созданная запись
        """
        try:
            # Проверяем существование
            existing = await self.get_notification(
                schema.telegram_id,
                schema.notification_type,
            )

            if existing:
                # Обновляем существующую запись
                update_data = {
                    "last_notification_time": datetime.now(),
                    "notification_count": existing.notification_count + 1,
                    "is_active": schema.is_active,
                    "frequency_hours": schema.frequency_hours,
                }

                updated = await self.update_object(
                    existing.id,
                    NotificationUpdateSchema.model_validate(update_data),
                )

                return updated
            else:
                # Создаем новую запись
                notification = await self.create_object(schema)

                self.logger.info(
                    "Создана запись уведомления",
                    extra={
                        "telegram_id": notification.telegram_id,
                        "type": notification.notification_type,
                    },
                )

                return notification

        except Exception as exc:
            self.logger.error(
                "Ошибка при добавлении уведомления",
                exc_info=exc,
                extra={
                    "telegram_id": schema.telegram_id,
                    "type": schema.notification_type,
                },
            )
            raise

    async def get_notification(
        self,
        telegram_id: int,
        notification_type: NotificationType,
    ) -> Optional[Notification]:
        """
        Получение записи уведомления
        :param telegram_id: ID пользователя
        :param notification_type: Тип уведомления
        :return: Запись или None
        """
        notifications = await self.get_all_objects(
            filters={
                "telegram_id": telegram_id,
                "notification_type": notification_type,
            },
            limit=1,
        )
        return notifications[0] if notifications else None

    async def check_notification_time(
        self,
        telegram_id: int,
        notification_type: NotificationType,
        hours: Optional[int] = None,
    ) -> bool:
        """
        Проверка можно ли отправить уведомление
        :param telegram_id: ID пользователя
        :param notification_type: Тип уведомления
        :param hours: Минимальный интервал (если не указан - из записи)
        :return: True если можно отправить
        """
        try:
            notification = await self.get_notification(telegram_id, notification_type)

            if not notification:
                return True  # Если записи нет - можно отправлять

            if not notification.is_active:
                return False  # Если деактивировано - нельзя

            # Проверяем интервал
            hours = hours or notification.frequency_hours
            delta = datetime.now() - notification.last_notification_time

            return delta > timedelta(hours=hours)

        except Exception as exc:
            self.logger.error(
                "Ошибка при проверке времени уведомления",
                exc_info=exc,
                extra={
                    "telegram_id": telegram_id,
                    "type": notification_type,
                },
            )
            return False

    async def update_notification_status(
        self,
        telegram_id: int,
        notification_type: NotificationType,
        success: bool,
        error_message: Optional[str] = None,
    ) -> Optional[Notification]:
        """
        Обновление статуса доставки уведомления
        :param telegram_id: ID пользователя
        :param notification_type: Тип уведомления
        :param success: Успешность доставки
        :param error_message: Сообщение об ошибке
        :return: Обновленная запись
        """
        try:
            notification = await self.get_notification(telegram_id, notification_type)
            if not notification:
                return None

            update_data = {
                "last_notification_time": datetime.now(),
                "notification_count": notification.notification_count + 1,
                "last_delivery_success": success,
            }

            if success:
                update_data["error_count"] = 0
                update_data["last_error_message"] = None
            else:
                update_data["error_count"] = notification.error_count + 1
                update_data["last_error_message"] = error_message

                # Деактивируем после 5 ошибок
                if notification.error_count >= 4:  # Будет 5 после обновления
                    update_data["is_active"] = False

            updated = await self.update_object(
                notification.id,
                NotificationUpdateSchema.model_validate(update_data),
            )

            return updated

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении статуса уведомления",
                exc_info=exc,
                extra={
                    "telegram_id": telegram_id,
                    "type": notification_type,
                },
            )
            raise

    async def check_notifications_bulk(
        self,
        check_data: NotificationBulkCheckSchema,
    ) -> List[UserNotificationReadySchema]:
        """
        Массовая проверка пользователей для уведомлений
        :param check_data: Параметры проверки
        :return: Список пользователей готовых к уведомлению
        """
        try:
            now = datetime.now()

            # Подзапрос для последних уведомлений
            last_notification_subq = (
                select(
                    Notification.telegram_id,
                    func.max(Notification.last_notification_time).label(
                        "last_notification_time"
                    ),
                )
                .where(
                    and_(
                        Notification.notification_type == check_data.notification_type,
                        Notification.is_active == True,
                    )
                )
                .group_by(Notification.telegram_id)
                .subquery()
            )

            # Основной запрос
            query = (
                select(
                    User.telegram_id,
                    Key.email,
                    User.username,
                    User.first_name,
                    User.last_name,
                    last_notification_subq.c.last_notification_time,
                )
                .outerjoin(Key, Key.telegram_id == User.telegram_id)
                .outerjoin(
                    last_notification_subq,
                    last_notification_subq.c.telegram_id == User.telegram_id,
                )
            )

            # Специальные условия для типов уведомлений
            if check_data.notification_type == NotificationType.INACTIVE_TRIAL:
                # Для неактивного триала
                query = query.where(
                    and_(
                        User.trial.in_([0, -1]),  # Использован или расширенный триал
                        ~User.telegram_id.in_(
                            select(Key.telegram_id.distinct())
                        ),  # Нет активных ключей
                    )
                )

            # Фильтры по пользователям
            if check_data.tg_ids:
                query = query.where(User.telegram_id.in_(check_data.tg_ids))
            if check_data.emails:
                query = query.where(Key.email.in_(check_data.emails))

            # TODO Исключить заблокированных (добавить)
            # # Исключаем заблокированных
            # if check_data.exclude_blocked:
            #     # Предполагаем наличие таблицы blocked_users
            #     from models.blocked_user import BlockedUser
            #
            #     query = query.where(
            #         ~User.telegram_id.in_(select(BlockedUser.telegram_id))
            #     )

            result = await self.session.execute(query)
            users = []

            for row in result:
                last_time = row.last_notification_time
                can_notify = not last_time or (
                    now - last_time > timedelta(hours=check_data.hours)
                )

                if can_notify:
                    users.append(
                        UserNotificationReadySchema.model_validate(
                            {
                                "tg_id": row.telegram_id,
                                "email": row.email,
                                "username": row.username,
                                "first_name": row.first_name,
                                "last_name": row.last_name,
                                "last_notification_time": (
                                    int(last_time.timestamp() * 1000)
                                    if last_time
                                    else None
                                ),
                            }
                        )
                    )

            return users

        except Exception as exc:
            self.logger.error(
                "Ошибка при массовой проверке уведомлений",
                exc_info=exc,
                extra={"type": check_data.notification_type},
            )
            raise

    async def get_notification_stats(self) -> NotificationStatsSchema:
        """
        Получение статистики уведомлений
        :return: Статистика
        """
        try:
            # Общее количество
            total = await self.count_objects()

            # Активные
            active = await self.count_objects(filters={"is_active": True})

            # По типам
            type_stats = await self.session.execute(
                select(
                    Notification.notification_type,
                    func.count(Notification.telegram_id),
                ).group_by(Notification.notification_type)
            )
            notifications_by_type = dict(type_stats.all())

            # Всего отправлено
            total_sent_query = select(func.sum(Notification.notification_count))
            total_sent = await self.session.scalar(total_sent_query) or 0

            # Успешность
            success_count = await self.count_objects(
                filters={"last_delivery_success": True}
            )
            success_rate = (success_count / total * 100) if total > 0 else 0

            # Средняя частота
            avg_freq_query = select(func.avg(Notification.frequency_hours))
            avg_frequency = await self.session.scalar(avg_freq_query) or 24

            # По каналам
            channel_stats = await self.session.execute(
                select(
                    Notification.delivery_channel,
                    func.count(Notification.telegram_id),
                ).group_by(Notification.delivery_channel)
            )
            by_channel = dict(channel_stats.all())

            # Топ ошибок
            error_query = (
                select(
                    Notification.last_error_message,
                    func.count(Notification.telegram_id).label("count"),
                )
                .where(
                    and_(
                        Notification.last_error_message.isnot(None),
                        Notification.error_count > 0,
                    )
                )
                .group_by(Notification.last_error_message)
                .order_by(desc("count"))
                .limit(10)
            )
            error_result = await self.session.execute(error_query)
            top_errors = [
                {"error": row.last_error_message, "count": row.count}
                for row in error_result
            ]

            return NotificationStatsSchema(
                total_notifications=total,
                active_notifications=active,
                notifications_by_type=notifications_by_type,
                total_sent=total_sent,
                success_rate=round(success_rate, 2),
                average_frequency=round(avg_frequency, 2),
                by_channel=by_channel,
                top_errors=top_errors,
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении статистики уведомлений", exc_info=exc
            )
            raise

    async def schedule_notification(
        self,
        telegram_id: int,
        notification_type: NotificationType,
        scheduled_time: datetime,
    ) -> Notification:
        """
        Запланировать уведомление
        :param telegram_id: ID пользователя
        :param notification_type: Тип уведомления
        :param scheduled_time: Время отправки
        :return: Обновленная запись
        """
        try:
            notification = await self.get_notification(telegram_id, notification_type)

            if not notification:
                # Создаем новую запись
                notification = await self.add_notification(
                    NotificationCreateSchema.model_validate(
                        {
                            "telegram_id": telegram_id,
                            "notification_type": notification_type,
                            "next_notification_time": scheduled_time,
                        }
                    )
                )
            else:
                # Обновляем существующую
                updated = await self.update_object(
                    notification.id,
                    NotificationUpdateSchema.model_validate(
                        {
                            "next_notification_time": scheduled_time,
                            "is_active": True,
                        }
                    ),
                )
                notification = updated

            return notification

        except Exception as exc:
            self.logger.error(
                "Ошибка при планировании уведомления",
                exc_info=exc,
                extra={
                    "telegram_id": telegram_id,
                    "type": notification_type,
                },
            )
            raise

    async def get_scheduled_notifications(
        self,
        notification_type: Optional[NotificationType] = None,
    ) -> Sequence[Notification]:
        """
        Получение запланированных уведомлений
        :param notification_type: Фильтр по типу
        :return: Список уведомлений
        """
        filters = {
            "is_active": True,
        }

        complex_filters = [
            Notification.next_notification_time.isnot(None),
            Notification.next_notification_time <= datetime.now(),
        ]

        if notification_type:
            filters["notification_type"] = notification_type

        return await self.get_all_objects(
            filters=filters,
            complex_filters=complex_filters,
            order_by=Notification.next_notification_time.asc(),
        )

    async def cleanup_old_notifications(
        self,
        days: int = 90,
    ) -> int:
        """
        Очистка старых неактивных уведомлений
        :param days: Старше скольких дней
        :return: Количество удаленных
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=days)

            # Находим старые неактивные записи
            old_notifications = await self.get_all_objects(
                filters={"is_active": False},
                complex_filters=[Notification.last_notification_time < cutoff_date],
            )

            # Удаляем
            for notification in old_notifications:
                await self.delete_object(notification.id)

            count = len(old_notifications)

            if count > 0:
                self.logger.info(
                    f"Удалено {count} старых уведомлений",
                    extra={"count": count, "days": days},
                )

            return count

        except Exception as exc:
            self.logger.error(
                "Ошибка при очистке старых уведомлений",
                exc_info=exc,
            )
            raise
