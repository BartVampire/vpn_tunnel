from datetime import datetime, timedelta, timezone
from typing import List, Optional, Sequence

from models.base_abc import BaseORM
from models.key.key_model import Key, KeyStatus
# TODO Поправить
# from models.server import Server
from models.user import User
from schemas.key_schemas import (KeyCreateSchema, KeyStatsSchema,
                                 KeyUpdateSchema)
from sqlalchemy import and_, func, select, update


class KeyORM(BaseORM[Key]):
    """
    ORM модель VPN ключа
    """

    model = Key

    async def create_key(
        self,
        schema: KeyCreateSchema,
        *,
        check_duplicate: bool = True,
    ) -> Key:
        """
        Создание нового VPN ключа
        :param schema: Схема создания ключа.
        :param check_duplicate: Проверять дубликаты.
        :return: Созданный ключ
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

            # Проверяем дубликат
            if check_duplicate:
                existing = await self.exists(
                    telegram_id=schema.telegram_id,
                    key=schema.key,
                )
                if existing:
                    self.logger.warning(
                        "Ключ уже существует",
                        extra={
                            "telegram_id": schema.telegram_id,
                            "key": schema.key,
                        },
                    )
                    raise ValueError("Ключ уже существует")

            # Создаем ключ
            key = await self.create_object(schema)

            return key

        except Exception as exc:
            self.logger.error(
                "Ошибка при создании VPN ключа",
                exc_info=exc,
                extra={"telegram_id": schema.telegram_id},
            )
            raise

    async def get_user_keys(
        self,
        telegram_id: int,
        *,
        only_active: bool = False,
        include_expired: bool = True,
    ) -> Sequence[Key]:
        """
        Получение ключей пользователя
        :param telegram_id: ID пользователя.
        :param only_active: Только активные ключи.
        :param include_expired: Включать истекшие.
        :return: Список ключей
        """
        filters = {"telegram_id": telegram_id}
        complex_filters = []

        if only_active:
            filters["status"] = KeyStatus.ACTIVE
            current_time = datetime.now()
            complex_filters.append(Key.expiry_time > current_time)

        if not include_expired:
            current_time = datetime.now()
            complex_filters.append(Key.expiry_time > current_time)

        return await self.get_all_objects(
            filters=filters,
            complex_filters=complex_filters if complex_filters else None,
            order_by=Key.created_at.desc(),
            load_relationships=["user", "tariff"],
        )

    async def get_key_by_email(self, email: str) -> Optional[Key]:
        """
        Получение ключа по email.
        :param email: Email ключа
        :return: Ключ или None
        """
        keys = await self.get_all_objects(
            filters={"email": email.lower()},
            limit=1,
            load_relationships=["user", "tariff"],
        )
        return keys[0] if keys else None

    async def get_key_by_client_id(self, my_id: int) -> Optional[Key]:
        """
        Получение ключа по client_id
        :param my_id: ID клиента
        :return: Ключ или None
        """
        keys = await self.get_all_objects(
            filters={"id": my_id},
            limit=1,
            load_relationships=["user", "tariff"],
        )
        return keys[0] if keys else None

    # async def get_key_details(self, email: str) -> Optional[KeyDetailedResponseSchema]:
    #     """
    #     Получение детальной информации о ключе
    #     :param email: Email ключа
    #     :return: Детальная информация или None
    #     """
    #     try:
    #         # Запрос с джойнами
    #         query = (
    #             select(Key, User, Tariff, Server)
    #             .join(User, Key.telegram_id == User.telegram_id)
    #             .outerjoin(Tariff, Key.tariff_id == Tariff.id)
    #             .outerjoin(Server, Key.server_id == Server.server_name)
    #             .where(Key.email == email.lower())
    #         )
    #
    #         result = await self.session.execute(query)
    #         row = result.first()
    #
    #         if not row:
    #             return None
    #
    #         key, user, tariff, server = row
    #
    #         # Формируем детальный ответ
    #         response = KeyDetailedResponseSchema.model_validate(key)
    #
    #         # Добавляем информацию о пользователе
    #         response.user_balance = user.balance if user else None
    #
    #         # Информация о тарифе
    #         if tariff:
    #             response.tariff_name = tariff.name
    #             response.tariff_price = tariff.price_rub
    #
    #         # Информация о сервере
    #         if server:
    #             response.server_cluster = server.cluster_name
    #             response.server_location = (
    #                 server.cluster_name
    #             )  # Можно заменить на реальную локацию
    #
    #         # Дополнительная статистика
    #         created_date = datetime.fromtimestamp(key.created_at / 1000)
    #         response.days_used = (datetime.utcnow() - created_date).days
    #
    #         if key.frozen_at:
    #             frozen_date = datetime.fromtimestamp(key.frozen_at / 1000)
    #             response.days_frozen = (datetime.utcnow() - frozen_date).days
    #         else:
    #             response.days_frozen = 0
    #
    #         # TODO: Реализовать получение трафика за сегодня
    #         response.traffic_today_gb = 0.0
    #
    #         return response
    #
    #     except Exception as exc:
    #         self.logger.error(
    #             "Ошибка при получении детальной информации о ключе",
    #             exc_info=exc,
    #             extra={"email": email},
    #         )
    #         raise

    async def update_key_expiry(
        self,
        client_id: int,
        new_expiry_time: datetime,
        *,
        reset_notifications: bool = True,
    ) -> Key:
        """
        Обновление срока действия ключа
        :param client_id: ID клиента.
        :param new_expiry_time: Новое время истечения.
        :param reset_notifications: Сбросить флаги уведомлений.
        :return: Обновленный ключ
        """
        try:
            update_data = {"expiry_time": new_expiry_time}

            if reset_notifications:
                update_data.update(
                    {
                        "notified": False,
                        "notified_24h": False,
                    }
                )

            # Обновляем статус если ключ был истекшим
            key = await self.get_key_by_client_id(my_id=client_id)
            if key and key.status == KeyStatus.EXPIRED:
                update_data["status"] = KeyStatus.ACTIVE

            # Выполняем обновление
            await self.session.execute(
                update(Key).where(Key.id == client_id).values(**update_data)
            )
            await self.session.flush()

            # Получаем обновленный ключ
            updated_key = await self.get_key_by_client_id(my_id=client_id)

            return updated_key

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении срока действия ключа",
                exc_info=exc,
                extra={"id": client_id},
            )
            raise

    async def freeze_key(
        self,
        client_id: int,
        reason: Optional[str] = None,
    ) -> Key:
        """
        Заморозка ключа
        :param client_id: ID клиента
        :param reason: Причина заморозки
        :return: Замороженный ключ
        """
        try:
            key = await self.get_key_by_client_id(my_id=client_id)
            if not key:
                raise ValueError(f"Ключ с id {client_id} не найден")

            if key.is_frozen:
                raise ValueError("Ключ уже заморожен")

            # Замораживаем
            current_time = datetime.now()
            update_data = {
                "is_frozen": True,
                "frozen_at": current_time,
                "status": KeyStatus.FROZEN,
            }

            if reason and key.key_metadata:
                key_metadata = key.key_metadata.copy()
                key_metadata["freeze_reason"] = reason
                update_data["key_metadata"] = key_metadata

            updated = await self.update_object(
                key.id,
                KeyUpdateSchema.model_validate(update_data),
            )

            return updated

        except Exception as exc:
            self.logger.error(
                "Ошибка при заморозке ключа",
                exc_info=exc,
                extra={"id": client_id},
            )
            raise

    async def unfreeze_key(
        self,
        client_id: int,
        additional_days: int = 0,
    ) -> Key:
        """
        Разморозка ключа
        :param client_id: ID клиента
        :param additional_days: Дополнительные дни
        :return: Размороженный ключ
        """
        try:
            key = await self.get_key_by_client_id(client_id)
            if not key:
                raise ValueError(f"Ключ с client_id {client_id} не найден")

            if not key.is_frozen:
                raise ValueError("Ключ не заморожен")

            # Рассчитываем новое время истечения
            current_time = datetime.now()
            frozen_duration = 0

            if key.frozen_at:
                frozen_duration = current_time - key.frozen_at

            new_expiry = key.expiry_time + frozen_duration
            if additional_days > 0:
                new_expiry += additional_days * 24 * 60 * 60 * 1000

            # Размораживаем
            update_data = {
                "is_frozen": False,
                "frozen_at": None,
                "expiry_time": new_expiry,
                "status": (
                    KeyStatus.ACTIVE if new_expiry > current_time else KeyStatus.EXPIRED
                ),
            }

            updated = await self.update_object(
                key.id,
                KeyUpdateSchema.model_validate(update_data),
            )

            return updated

        except Exception as exc:
            self.logger.error(
                "Ошибка при разморозке ключа",
                exc_info=exc,
                extra={"id": client_id},
            )
            raise

    async def update_traffic(
        self,
        client_id: int,
        upload: int,
        download: int,
    ) -> None:
        """
        Обновление статистики трафика
        :param client_id: ID клиента
        :param upload: Загружено байт
        :param download: Скачано байт
        """
        try:
            current_time = datetime.now()

            await self.session.execute(
                update(Key)
                .where(Key.id == client_id)
                .values(
                    total_upload=Key.total_upload + upload,
                    total_download=Key.total_download + download,
                    last_activity=current_time,
                )
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении трафика",
                exc_info=exc,
                extra={"id": client_id},
            )
            raise

    async def get_expiring_keys(
        self,
        days: int = 1,
        *,
        not_notified: bool = True,
    ) -> Sequence[Key]:
        """
        Получение истекающих ключей
        :param days: За сколько дней
        :param not_notified: Только не уведомленные
        :return: Список ключей
        """
        current_time: datetime = datetime.now(timezone.utc)
        expire_time: datetime = current_time + timedelta(days=days)

        filters = {
            "status": KeyStatus.ACTIVE,
            "is_frozen": False,
        }

        complex_filters = [
            Key.expiry_time > current_time,
            Key.expiry_time <= expire_time,
        ]

        if not_notified:
            if days == 1:
                filters["notified_24h"] = False
            else:
                filters["notified"] = False

        return await self.get_all_objects(
            filters=filters,
            complex_filters=complex_filters,
            load_relationships=["user"],
        )

    async def mark_as_notified(
        self,
        client_id: int,
        notification_type: str = "expiry",
    ) -> None:
        """
        Пометить ключ как уведомленный
        :param client_id: ID клиента
        :param notification_type: Тип уведомления
        """
        try:
            update_data = {}

            if notification_type == "24h":
                update_data["notified_24h"] = True
            else:
                update_data["notified"] = True

            await self.session.execute(
                update(Key).where(Key.id == client_id).values(**update_data)
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении флага уведомления",
                exc_info=exc,
                extra={"client_id": client_id},
            )
            raise

    async def get_key_stats(
        self,
        *,
        telegram_id: Optional[int] = None,
        server_id: Optional[str] = None,
    ) -> KeyStatsSchema:
        """
        Получение статистики по ключам
        :param telegram_id: Фильтр по пользователю
        :param server_id: Фильтр по серверу
        :return: Статистика
        """
        try:
            # Базовый запрос
            base_query = select(Key)
            if telegram_id:
                base_query = base_query.where(Key.telegram_id == telegram_id)
            if server_id:
                base_query = base_query.where(Key.server_id == server_id)

            # Общее количество
            total_count = await self.session.execute(
                select(func.count()).select_from(base_query.subquery())
            )
            total = total_count.scalar_one()

            current_time = datetime.now()

            # По статусам
            status_counts = await self.session.execute(
                select(
                    func.count(
                        func.case(
                            (
                                and_(
                                    Key.status == KeyStatus.ACTIVE,
                                    Key.expiry_time > current_time,
                                ),
                                Key.id,
                            ),
                            else_=None,
                        )
                    ).label("active"),
                    func.count(
                        func.case((Key.is_frozen == True, Key.id), else_=None)
                    ).label("frozen"),
                    func.count(
                        func.case((Key.expiry_time <= current_time, Key.id), else_=None)
                    ).label("expired"),
                ).select_from(base_query.subquery())
            )
            active, frozen, expired = status_counts.one()

            # Трафик
            traffic_stats = await self.session.execute(
                select(
                    func.sum(Key.total_upload + Key.total_download),
                    func.avg(Key.total_upload + Key.total_download),
                ).select_from(base_query.subquery())
            )
            total_traffic, avg_traffic = traffic_stats.one()

            # По серверам
            server_stats = await self.session.execute(
                select(Key.server_id, func.count(Key.id))
                .select_from(base_query.subquery())
                .group_by(Key.server_id)
            )
            keys_by_server = dict(server_stats.all())

            # По типам
            type_stats = await self.session.execute(
                select(Key.key_type, func.count(Key.id))
                .select_from(base_query.subquery())
                .group_by(Key.key_type)
            )
            keys_by_type = dict(type_stats.all())

            return KeyStatsSchema(
                total_keys=total,
                active_keys=active or 0,
                frozen_keys=frozen or 0,
                expired_keys=expired or 0,
                total_traffic_gb=round((total_traffic or 0) / (1024**3), 2),
                average_traffic_per_key_gb=round((avg_traffic or 0) / (1024**3), 2),
                keys_by_server=keys_by_server,
                keys_by_type=keys_by_type,
            )

        except Exception as exc:
            self.logger.error("Ошибка при получении статистики ключей", exc_info=exc)
            raise

    async def bulk_delete_expired(
        self,
        days_expired: int = 30,
    ) -> int:
        """
        Массовое удаление истекших ключей.
        :param days_expired: Истекли более N дней назад.
        :return: Количество удаленных
        """
        try:
            # Вычисляем дату истечения
            expire_before: datetime = datetime.now(timezone.utc) - timedelta(
                days=days_expired
            )

            # Получаем ключи для удаления
            expired_keys: Sequence[Key] = await self.get_all_objects(
                complex_filters=[Key.expiry_time < expire_before],
            )

            # Удаляем
            for key in expired_keys:
                await self.delete_object(key.id)

            self.logger.info(
                f"Удалено {len(expired_keys)} истекших ключей",
                extra={"count": len(expired_keys), "days_expired": days_expired},
            )

            return len(expired_keys)

        except Exception as exc:
            self.logger.error(
                "Ошибка при массовом удалении истекших ключей",
                exc_info=exc,
            )
            raise

    async def get_keys_by_server(
        self,
        server_id: str,
        *,
        only_active: bool = True,
    ) -> Sequence[Key]:
        """
        Получение ключей сервера
        :param server_id: ID сервера
        :param only_active: Только активные
        :return: Список ключей
        """
        filters = {"server_id": server_id}
        complex_filters = []

        if only_active:
            filters["status"] = KeyStatus.ACTIVE
            now = datetime.now(timezone.utc)
            complex_filters.append(Key.expiry_time > now)

        return await self.get_all_objects(
            filters=filters,
            complex_filters=complex_filters or None,
            load_relationships=["user"],
        )

    async def migrate_keys_to_server(
        self,
        from_server: str,
        to_server: str,
        *,
        client_ids: Optional[List[int]] = None,
    ) -> int:
        """
        Миграция ключей на другой сервер
        :param from_server: С какого сервера
        :param to_server: На какой сервер
        :param client_ids: Конкретные ключи (если не указано - все)
        :return: Количество мигрированных
        """
        try:
            # Формируем запрос
            stmt = update(Key).where(Key.server_id == from_server)

            if client_ids:
                stmt = stmt.where(Key.id.in_(client_ids))

            stmt = stmt.values(server_id=to_server)

            # Выполняем миграцию
            result = await self.session.execute(stmt)
            count = result.rowcount

            self.logger.info(
                f"Мигрировано {count} ключей",
                extra={
                    "from_server": from_server,
                    "to_server": to_server,
                    "count": count,
                },
            )

            return count

        except Exception as exc:
            self.logger.error(
                "Ошибка при миграции ключей",
                exc_info=exc,
                extra={
                    "from_server": from_server,
                    "to_server": to_server,
                },
            )
            raise
