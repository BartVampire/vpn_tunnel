from datetime import datetime
from typing import Dict, List, Optional, Tuple

from models.base_abc import BaseORM
from models.key import Key
from models.server.server_model import Server, ServerStatus
from schemas.server_schemas import (ClusterResponseSchema, ServerCreateSchema,
                                    ServerHealthCheckSchema,
                                    ServerResponseSchema,
                                    ServerSelectionSchema, ServerStatsSchema,
                                    ServerUpdateSchema)
from sqlalchemy import and_, func, or_, select


class ServerORM(BaseORM[Server]):
    """
    ORM модель VPN сервера
    """

    model = Server

    async def create_server(
        self,
        schema: ServerCreateSchema,
        *,
        check_unique: bool = True,
    ) -> Server:
        """
        Создание нового сервера
        :param schema: Схема создания.
        :param check_unique: Проверять уникальность.
        :return: Созданный сервер
        """
        try:
            # Проверяем уникальность имени
            if check_unique:
                existing = await self.exists(server_name=schema.server_name)
                if existing:
                    raise ValueError(
                        f"Сервер с именем '{schema.server_name}' уже существует"
                    )

            # Создаем сервер
            server = await self.create_object(schema)

            return server

        except Exception as exc:
            self.logger.error(
                "Ошибка при создании сервера",
                exc_info=exc,
                extra={"server_name": schema.server_name},
            )
            raise

    async def get_servers_by_cluster(
        self,
        *,
        include_disabled: bool = False,
    ) -> Dict[str, List[ServerResponseSchema]]:
        """
        Получение серверов сгруппированных по кластерам.
        :param include_disabled: Включать отключенные
        :return: Словарь кластер -> список серверов
        """
        try:
            filters = {}
            if not include_disabled:
                filters["enabled"] = True

            servers = await self.get_all_objects(
                filters=filters,
                order_by=Server.cluster_name.asc(),
            )

            # Группируем по кластерам
            grouped = {}
            for server in servers:
                cluster = server.cluster_name
                if cluster not in grouped:
                    grouped[cluster] = []
                grouped[cluster].append(ServerResponseSchema.model_validate(server))

            return grouped

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении серверов по кластерам", exc_info=exc
            )
            raise

    async def get_clusters(self) -> List[str]:
        """
        Получение списка всех кластеров
        :return: Список названий кластеров
        """
        try:
            query = select(Server.cluster_name).distinct().order_by(Server.cluster_name)
            result = await self.session.execute(query)
            return [row[0] for row in result.all()]

        except Exception as exc:
            self.logger.error("Ошибка при получении списка кластеров", exc_info=exc)
            raise

    async def get_cluster_info(
        self,
        cluster_name: str,
    ) -> ClusterResponseSchema:
        """
        Получение информации о кластере
        :param cluster_name: Название кластера
        :return: Информация о кластере
        """
        try:
            # Получаем серверы кластера
            servers = await self.get_all_objects(
                filters={"cluster_name": cluster_name},
                order_by=Server.priority.desc(),
            )

            if not servers:
                raise ValueError(f"Кластер '{cluster_name}' не найден")

            # Считаем статистику
            online_count = sum(1 for s in servers if s.status == ServerStatus.ONLINE)
            total_capacity = sum(s.max_keys for s in servers)
            used_capacity = sum(s.active_keys_count for s in servers)

            # Средняя загрузка только по онлайн серверам
            online_servers = [s for s in servers if s.status == ServerStatus.ONLINE]
            average_load = (
                sum(s.load_percent for s in online_servers) / len(online_servers)
                if online_servers
                else 0
            )

            # Доступен ли кластер
            is_available = any(s.is_available for s in servers)

            return ClusterResponseSchema(
                cluster_name=cluster_name,
                servers=[ServerResponseSchema.model_validate(s) for s in servers],
                total_servers=len(servers),
                online_servers=online_count,
                total_capacity=total_capacity,
                used_capacity=used_capacity,
                average_load=round(average_load, 2),
                is_available=is_available,
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении информации о кластере",
                exc_info=exc,
                extra={"cluster_name": cluster_name},
            )
            raise

    async def get_server_by_name(
        self,
        server_name: str,
    ) -> Optional[Server]:
        """
        Получение сервера по имени
        :param server_name: Имя сервера
        :return: Сервер или None
        """
        servers = await self.get_all_objects(
            filters={"server_name": server_name},
            limit=1,
        )
        return servers[0] if servers else None

    async def check_unique_server_name(
        self,
        server_name: str,
        cluster_name: Optional[str] = None,
    ) -> bool:
        """
        Проверка уникальности имени сервера
        :param server_name: Имя сервера
        :param cluster_name: Кластер (опционально)
        :return: True если уникально
        """
        filters = {"server_name": server_name}
        if cluster_name:
            filters["cluster_name"] = cluster_name

        return not await self.exists(**filters)

    async def update_server_status(
        self,
        server_id: int,
        status: ServerStatus,
        *,
        load_percent: Optional[int] = None,
        active_keys_count: Optional[int] = None,
    ) -> Server:
        """
        Обновление статуса сервера
        :param server_id: ID сервера
        :param status: Новый статус
        :param load_percent: Процент загрузки
        :param active_keys_count: Количество активных ключей
        :return: Обновленный сервер
        """
        try:
            update_data = {"status": status}

            if load_percent is not None:
                update_data["load_percent"] = load_percent

            if active_keys_count is not None:
                update_data["active_keys_count"] = active_keys_count

            server = await self.update_object(
                server_id,
                ServerUpdateSchema.model_validate(update_data),
            )

            return server

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении статуса сервера",
                exc_info=exc,
                extra={"server_id": server_id},
            )
            raise

    async def update_health_check(
        self,
        server_id: int,
        health_check: ServerHealthCheckSchema,
    ) -> Server:
        """
        Обновление результатов проверки здоровья
        :param server_id: ID сервера
        :param health_check: Результаты проверки
        :return: Обновленный сервер
        """
        try:
            server = await self.get_by_id(server_id)
            current_time = datetime.now()

            update_data = {
                "last_health_check": current_time,
            }

            if health_check.is_healthy:
                update_data.update(
                    {
                        "status": ServerStatus.ONLINE,
                        "failure_count": 0,
                    }
                )

                if health_check.ping_ms is not None:
                    update_data["ping_ms"] = health_check.ping_ms

                if health_check.load_percent is not None:
                    update_data["load_percent"] = health_check.load_percent

                if health_check.active_keys is not None:
                    update_data["active_keys_count"] = health_check.active_keys
            else:
                # Увеличиваем счетчик сбоев
                failure_count = server.failure_count + 1
                update_data.update(
                    {
                        "failure_count": failure_count,
                        "last_failure": current_time,
                    }
                )

                # После 3 сбоев помечаем как offline
                if failure_count >= 3:
                    update_data["status"] = ServerStatus.OFFLINE

                # Сохраняем ошибку в метаданных
                if health_check.error_message and server.server_metadata:
                    server_metadata = server.server_metadata.copy()
                    server_metadata["last_error"] = health_check.error_message
                    update_data["server_metadata"] = server_metadata

            updated = await self.update_object(
                server_id,
                ServerUpdateSchema.model_validate(update_data),
            )

            return updated

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении проверки здоровья",
                exc_info=exc,
                extra={"server_id": server_id},
            )
            raise

    async def get_optimal_server(
        self,
        selection: ServerSelectionSchema,
    ) -> Optional[Server]:
        """
        Выбор оптимального сервера для подключения
        :param selection: Критерии выбора
        :return: Оптимальный сервер или None
        """
        try:
            # Базовые фильтры
            filters = {
                "enabled": True,
                "status": ServerStatus.ONLINE,
            }

            complex_filters = [
                Server.load_percent < selection.max_load,
                Server.active_keys_count < Server.max_keys,
                Server.min_user_level <= selection.user_level,
            ]

            # Фильтр по кластеру
            if selection.cluster_name:
                filters["cluster_name"] = selection.cluster_name

            # Фильтр по региону
            if selection.region:
                filters["region"] = selection.region

            # Фильтр по премиум
            if selection.require_premium:
                filters["is_premium"] = True

            # Получаем подходящие серверы
            servers = await self.get_all_objects(
                filters=filters,
                complex_filters=complex_filters,
            )

            if not servers:
                return None

            # Фильтруем по протоколам если указаны
            if selection.preferred_protocols:
                servers = [
                    s
                    for s in servers
                    if s.supported_protocols
                    and any(
                        p in s.supported_protocols
                        for p in selection.preferred_protocols
                    )
                ]

            if not servers:
                return None

            # Выбираем сервер с лучшим приоритетом
            best_server = max(servers, key=lambda s: s.calculate_priority_score())

            return best_server

        except Exception as exc:
            self.logger.error(
                "Ошибка при выборе оптимального сервера",
                exc_info=exc,
            )
            raise

    async def get_server_stats(self) -> ServerStatsSchema:
        """
        Получение общей статистики по серверам
        :return: Статистика
        """
        try:
            # Все серверы
            all_servers = await self.get_all_objects()

            if not all_servers:
                return ServerStatsSchema.model_validate({})

            # Считаем статистику
            stats = ServerStatsSchema(
                total_servers=len(all_servers),
                online_servers=sum(
                    1 for s in all_servers if s.status == ServerStatus.ONLINE
                ),
                offline_servers=sum(
                    1 for s in all_servers if s.status == ServerStatus.OFFLINE
                ),
                maintenance_servers=sum(
                    1 for s in all_servers if s.status == ServerStatus.MAINTENANCE
                ),
                total_capacity=sum(s.max_keys for s in all_servers),
                total_active_keys=sum(s.active_keys_count for s in all_servers),
                average_load=round(
                    sum(s.load_percent for s in all_servers) / len(all_servers), 2
                ),
            )

            # Средняя загрузка (только онлайн серверы)
            online_servers = [s for s in all_servers if s.status == ServerStatus.ONLINE]
            if online_servers:
                stats.average_load = round(
                    sum(s.load_percent for s in online_servers) / len(online_servers), 2
                )

            # По регионам
            region_counts = {}
            for server in all_servers:
                region = server.region.value
                region_counts[region] = region_counts.get(region, 0) + 1
            stats.servers_by_region = region_counts

            # По статусам
            status_counts = {}
            for server in all_servers:
                status = server.status.value
                status_counts[status] = status_counts.get(status, 0) + 1
            stats.servers_by_status = status_counts

            # Список кластеров
            stats.clusters = await self.get_clusters()

            return stats

        except Exception as exc:
            self.logger.error("Ошибка при получении статистики серверов", exc_info=exc)
            raise

    async def balance_cluster_load(
        self,
        cluster_name: str,
    ) -> List[Tuple[str, str, int]]:
        """
        Балансировка нагрузки в кластере
        :param cluster_name: Название кластера
        :return: Список миграций (client_id, to_server, count)
        """
        try:
            # Получаем серверы кластера
            servers = await self.get_all_objects(
                filters={
                    "cluster_name": cluster_name,
                    "enabled": True,
                    "status": ServerStatus.ONLINE,
                },
                order_by=Server.load_percent.desc(),
            )

            if len(servers) < 2:
                return []

            # Считаем среднюю загрузку
            total_keys = sum(s.active_keys_count for s in servers)
            avg_keys = total_keys // len(servers)

            migrations = []

            # Ищем перегруженные и недогруженные серверы
            overloaded = [s for s in servers if s.active_keys_count > avg_keys * 1.2]
            underloaded = [s for s in servers if s.active_keys_count < avg_keys * 0.8]

            if not overloaded or not underloaded:
                return migrations

            # Планируем миграции
            for over_server in overloaded:
                excess = over_server.active_keys_count - avg_keys

                for under_server in underloaded:
                    if excess <= 0:
                        break

                    capacity = avg_keys - under_server.active_keys_count
                    if capacity <= 0:
                        continue

                    migrate_count = min(excess, capacity)

                    migrations.append(
                        (
                            over_server.server_name,
                            under_server.server_name,
                            migrate_count,
                        )
                    )

                    excess -= migrate_count
                    under_server.active_keys_count += migrate_count

            self.logger.info(
                f"Запланировано {len(migrations)} миграций для балансировки кластера",
                extra={
                    "cluster_name": cluster_name,
                    "migrations_count": len(migrations),
                },
            )

            return migrations

        except Exception as exc:
            self.logger.error(
                "Ошибка при балансировке нагрузки кластера",
                exc_info=exc,
                extra={"cluster_name": cluster_name},
            )
            raise

    async def update_server_keys_count(
        self,
        server_name: str,
    ) -> None:
        """
        Обновление количества активных ключей на сервере
        :param server_name: Имя сервера
        """
        try:
            # Считаем активные ключи
            from models.key.key_model import KeyStatus

            count_query = select(func.count(Key.id)).where(
                and_(
                    Key.server_id == server_name,
                    Key.status == KeyStatus.ACTIVE,
                )
            )
            result = await self.session.execute(count_query)
            active_count = result.scalar_one()

            # Обновляем сервер
            server = await self.get_server_by_name(server_name)
            if server:
                await self.update_object(
                    server.id,
                    ServerUpdateSchema.model_validate(
                        {"active_keys_count": active_count}
                    ),
                )

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении количества ключей",
                exc_info=exc,
                extra={"server_name": server_name},
            )
            raise

    async def disable_overloaded_servers(
        self,
        threshold: int = 95,
    ) -> List[str]:
        """
        Отключение перегруженных серверов
        :param threshold: Порог загрузки в процентах
        :return: Список отключенных серверов
        """
        try:
            # Находим перегруженные серверы
            overloaded = await self.get_all_objects(
                filters={
                    "enabled": True,
                    "status": ServerStatus.ONLINE,
                },
                complex_filters=[
                    or_(
                        Server.load_percent >= threshold,
                        Server.active_keys_count >= Server.max_keys * 0.95,
                    )
                ],
            )

            disabled = []

            for server in overloaded:
                await self.update_object(
                    server.id,
                    ServerUpdateSchema.model_validate(
                        {
                            "status": ServerStatus.OVERLOADED,
                            "enabled": False,
                        }
                    ),
                )
                disabled.append(server.server_name)

            if disabled:
                self.logger.warning(
                    f"Отключено {len(disabled)} перегруженных серверов",
                    extra={
                        "disabled_servers": disabled,
                        "threshold": threshold,
                    },
                )

            return disabled

        except Exception as exc:
            self.logger.error(
                "Ошибка при отключении перегруженных серверов",
                exc_info=exc,
            )
            raise
