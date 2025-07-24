from datetime import datetime, timedelta
from typing import Optional, Sequence

from models.ban import BlockedUser, ManualBan
from models.base_abc import BaseORM
from models.user import User
from schemas.ban_schemas import (BanStatsSchema, BlockedUserCreateSchema,
                                 ManualBanCreateSchema,
                                 ManualBanDetailedResponseSchema,
                                 ManualBanUnbanSchema)
from sqlalchemy import desc, func, select


class ManualBanORM(BaseORM[ManualBan]):
    """
    ORM модель для работы с ручными банами
    """

    model = ManualBan

    async def create_ban(
        self,
        schema: ManualBanCreateSchema,
    ) -> ManualBan:
        """
        Создание бана
        :param schema: Схема создания
        :return: Созданный бан
        """
        try:
            # Проверяем существующий активный бан
            existing = await self.get_active_ban(schema.telegram_id)
            if existing:
                raise ValueError(f"Пользователь {schema.telegram_id} уже заблокирован")

            # Создаем бан
            ban = await self.create_object(schema)

            return ban

        except Exception as exc:
            self.logger.error(
                "Ошибка при создании бана",
                exc_info=exc,
                extra={
                    "telegram_id": schema.telegram_id,
                    "banned_by": schema.banned_by,
                },
            )
            raise

    async def get_active_ban(
        self,
        telegram_id: int,
    ) -> Optional[ManualBan]:
        """
        Получение активного бана пользователя
        :param telegram_id: ID пользователя
        :return: Активный бан или None
        """
        bans = await self.get_all_objects(
            filters={
                "telegram_id": telegram_id,
                "is_active": True,
            },
            limit=1,
        )

        if bans:
            ban = bans[0]
            # Проверяем не истёк ли бан
            if ban.is_expired:
                ban.is_active = False
                await self.session.flush()
                return None
            return ban

        return None

    async def unban_user(
        self,
        telegram_id: int,
        schema: ManualBanUnbanSchema,
    ) -> ManualBan:
        """
        Разблокировка пользователя
        :param telegram_id: ID пользователя
        :param schema: Схема разблокировки
        :return: Обновленный бан
        """
        try:
            ban = await self.get_active_ban(telegram_id)
            if not ban:
                raise ValueError(
                    f"Активный бан для пользователя {telegram_id} не найден"
                )

            # Разблокируем
            ban.unban(schema.unbanned_by, schema.unban_reason)
            await self.session.flush()

            return ban

        except Exception as exc:
            self.logger.error(
                "Ошибка при разблокировке пользователя",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            raise

    async def get_ban_details(
        self,
        telegram_id: int,
    ) -> Optional[ManualBanDetailedResponseSchema]:
        """
        Получение детальной информации о бане
        :param telegram_id: ID пользователя
        :return: Детальная информация или None
        """
        try:
            query = (
                select(
                    ManualBan,
                    User.username.label("user_username"),
                    User.first_name.label("user_first_name"),
                )
                .join(User, User.telegram_id == ManualBan.telegram_id)
                .where(ManualBan.telegram_id == telegram_id)
                .order_by(ManualBan.created_at.desc())
                .limit(1)
            )

            # Добавляем информацию об администраторе
            admin_subq = (
                select(User.username)
                .where(User.telegram_id == ManualBan.banned_by)
                .scalar_subquery()
            )
            query = query.add_columns(admin_subq.label("admin_username"))

            result = await self.session.execute(query)
            row = result.first()

            if not row:
                return None

            ban = row.ManualBan
            return ManualBanDetailedResponseSchema.model_validate(
                {
                    **ban.__dict__,
                    "user_username": row.user_username,
                    "user_first_name": row.user_first_name,
                    "admin_username": row.admin_username,
                }
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении деталей бана",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            raise

    async def get_ban_history(
        self,
        telegram_id: int,
    ) -> Sequence[ManualBan]:
        """
        Получение истории банов пользователя
        :param telegram_id: ID пользователя
        :return: История банов
        """
        return await self.get_all_objects(
            filters={"telegram_id": telegram_id},
            order_by=ManualBan.created_at.desc(),
        )

    async def get_expiring_bans(
        self,
        hours: int = 24,
    ) -> Sequence[ManualBan]:
        """
        Получение истекающих банов
        :param hours: За сколько часов
        :return: Список банов
        """
        expire_time = datetime.now() + timedelta(hours=hours)

        return await self.get_all_objects(
            filters={"is_active": True},
            complex_filters=[
                ManualBan.until.isnot(None),
                ManualBan.until > datetime.now(),
                ManualBan.until <= expire_time,
            ],
            order_by=ManualBan.until.asc(),
        )

    async def process_expired_bans(self) -> int:
        """
        Обработка истекших банов
        :return: Количество обработанных
        """
        try:
            # Находим истекшие активные баны
            expired_bans = await self.get_all_objects(
                filters={"is_active": True},
                complex_filters=[
                    ManualBan.until.isnot(None),
                    ManualBan.until <= datetime.now(),
                ],
            )

            # Деактивируем их
            for ban in expired_bans:
                ban.is_active = False
                self.logger.info(
                    "Бан истёк и деактивирован",
                    extra={"telegram_id": ban.telegram_id},
                )

            await self.session.flush()

            return len(expired_bans)

        except Exception as exc:
            self.logger.error(
                "Ошибка при обработке истекших банов",
                exc_info=exc,
            )
            raise


class BlockedUserORM(BaseORM[BlockedUser]):
    """
    ORM модель для работы с пользователями, заблокировавшими бота
    """

    model = BlockedUser

    async def create_or_update_block(
        self,
        telegram_id: int,
        last_activity: Optional[datetime] = None,
    ) -> BlockedUser:
        """
        Создание или обновление записи о блокировке
        :param telegram_id: ID пользователя
        :param last_activity: Последняя активность
        :return: Запись о блокировке
        """
        try:
            # Проверяем существование
            existing = await self.get_by_telegram_id(telegram_id)

            if existing:
                # Обновляем существующую запись
                existing.mark_blocked_again()
                await self.session.flush()

                return existing
            else:
                # Создаем новую запись
                schema = BlockedUserCreateSchema(
                    telegram_id=telegram_id,
                    last_activity_before_block=last_activity,
                )
                blocked = await self.create_object(schema)

                return blocked

        except Exception as exc:
            self.logger.error(
                "Ошибка при создании/обновлении блокировки",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            raise

    async def get_by_telegram_id(
        self,
        telegram_id: int,
    ) -> Optional[BlockedUser]:
        """
        Получение записи по ID пользователя
        :param telegram_id: ID пользователя
        :return: Запись или None
        """
        blocks = await self.get_all_objects(
            filters={"telegram_id": telegram_id},
            limit=1,
        )
        return blocks[0] if blocks else None

    async def mark_unblocked(
        self,
        telegram_id: int,
    ) -> Optional[BlockedUser]:
        """
        Отметить пользователя как разблокировавшего бота
        :param telegram_id: ID пользователя
        :return: Обновленная запись или None
        """
        try:
            blocked = await self.get_by_telegram_id(telegram_id)

            if blocked and blocked.is_blocked:
                blocked.mark_unblocked()
                await self.session.flush()
                return blocked

            return None

        except Exception as exc:
            self.logger.error(
                "Ошибка при отметке разблокировки",
                exc_info=exc,
                extra={"telegram_id": telegram_id},
            )
            raise

    async def get_blocked_users(
        self,
        only_active: bool = True,
    ) -> Sequence[BlockedUser]:
        """
        Получение заблокированных пользователей
        :param only_active: Только активные блокировки
        :return: Список пользователей
        """
        filters = {}
        if only_active:
            filters["is_blocked"] = True

        return await self.get_all_objects(
            filters=filters,
            order_by=BlockedUser.blocked_at.desc(),
        )

    async def get_ban_stats(self) -> BanStatsSchema:
        """
        Получение статистики банов и блокировок
        :return: Статистика
        """
        try:
            # Статистика ручных банов
            manual_orm = ManualBanORM(self.session)

            total_manual = await manual_orm.count_objects()
            active_manual = await manual_orm.count_objects(filters={"is_active": True})
            permanent = await manual_orm.count_objects(
                filters={"is_active": True},
                complex_filters=[ManualBan.until.is_(None)],
            )

            # По категориям
            category_query = (
                select(
                    ManualBan.violation_category,
                    func.count(ManualBan.telegram_id).label("count"),
                )
                .where(ManualBan.violation_category.isnot(None))
                .group_by(ManualBan.violation_category)
            )
            category_result = await self.session.execute(category_query)
            bans_by_category = {
                row.violation_category: row.count for row in category_result
            }

            # Топ администраторов
            admin_query = (
                select(
                    ManualBan.banned_by,
                    func.count(ManualBan.telegram_id).label("ban_count"),
                    User.username,
                    User.first_name,
                )
                .join(User, User.telegram_id == ManualBan.banned_by)
                .group_by(ManualBan.banned_by, User.username, User.first_name)
                .order_by(desc("ban_count"))
                .limit(10)
            )
            admin_result = await self.session.execute(admin_query)
            bans_by_admin = [
                {
                    "admin_id": row.banned_by,
                    "ban_count": row.ban_count,
                    "username": row.username,
                    "first_name": row.first_name,
                }
                for row in admin_result
            ]

            # Статистика блокировок бота
            total_blocks = await self.count_objects()
            active_blocks = await self.count_objects(filters={"is_blocked": True})

            # Средние показатели
            avg_duration_query = select(
                func.avg(
                    func.extract(
                        "epoch",
                        func.coalesce(ManualBan.until, func.now())
                        - ManualBan.created_at,
                    )
                    / 86400
                )
            ).where(ManualBan.is_active == False)
            avg_duration = await self.session.scalar(avg_duration_query) or 0

            avg_warnings_query = select(func.avg(ManualBan.warnings_count))
            avg_warnings = await self.session.scalar(avg_warnings_query) or 0

            # Тренды за 30 дней
            cutoff_date = datetime.now() - timedelta(days=30)
            bans_30d = await manual_orm.count_objects(
                complex_filters=[ManualBan.created_at >= cutoff_date]
            )
            unbans_30d = await manual_orm.count_objects(
                complex_filters=[
                    ManualBan.unbanned_at.isnot(None),
                    ManualBan.unbanned_at >= cutoff_date,
                ]
            )

            return BanStatsSchema(
                total_manual_bans=total_manual,
                active_manual_bans=active_manual,
                permanent_bans=permanent,
                expired_bans=total_manual - active_manual,
                bans_by_category=bans_by_category,
                bans_by_admin=bans_by_admin,
                total_bot_blocks=total_blocks,
                currently_blocked=active_blocks,
                average_ban_duration_days=round(float(avg_duration), 1),
                average_warnings_before_ban=round(float(avg_warnings), 1),
                bans_last_30_days=bans_30d,
                unbans_last_30_days=unbans_30d,
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении статистики банов",
                exc_info=exc,
            )
            raise
