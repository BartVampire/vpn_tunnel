from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from core import db_helper, log as logger
from models.server.server_model import PanelType
from models.key.key_model import Key, KeyStatus
from schemas.key_schemas import KeyUpdateSchema
from services.remnawave.remnawave_integration import VPNIntegrationService


class VPNBackgroundTasks:
    """Background задачи для VPN сервиса"""

    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self.is_running = False

    async def start(self):
        """Запустить background задачи"""
        if self.is_running:
            return

        # Проверка здоровья серверов каждые 10 минут
        self.scheduler.add_job(
            self.check_servers_health,
            IntervalTrigger(minutes=10),
            id="check_servers_health",
            replace_existing=True,
        )

        # Синхронизация трафика каждые 16 минут
        self.scheduler.add_job(
            self.sync_traffic_stats,
            IntervalTrigger(minutes=16),
            id="sync_traffic_stats",
            replace_existing=True,
        )

        # Проверка истекших ключей каждый час
        self.scheduler.add_job(
            self.check_expired_keys,
            IntervalTrigger(hours=1),
            id="check_expired_keys",
            replace_existing=True,
        )

        # Балансировка нагрузки каждые 30 минут
        self.scheduler.add_job(
            self.balance_server_load,
            IntervalTrigger(minutes=30),
            id="balance_server_load",
            replace_existing=True,
        )

        # Очистка старых ключей раз в день
        self.scheduler.add_job(
            self.cleanup_old_keys,
            IntervalTrigger(days=1),
            id="cleanup_old_keys",
            replace_existing=True,
        )

        self.scheduler.start()
        self.is_running = True
        logger.info("VPN background задачи запущены")

    async def stop(self):
        """Остановить background задачи"""
        if self.is_running:
            self.scheduler.shutdown(wait=True)
            self.is_running = False
            logger.info("VPN background задачи остановлены")

    async def check_servers_health(self):
        """Проверка здоровья всех серверов"""
        async with db_helper.session_getter() as db:
            try:
                from models.server.server_orm import ServerORM

                server_orm = ServerORM(session=db)
                servers = await server_orm.get_all_objects(
                    filters={"panel_type": PanelType.REMNAWAVE, "enabled": True}
                )

                vpn_service = VPNIntegrationService(db)
                await vpn_service.initialize()

                for server in servers:
                    try:
                        health_data = await vpn_service.check_server_health(server)
                        logger.info(
                            f"Проверка здоровья сервера {server.server_name}: "
                            f"{'OK' if health_data.get('is_healthy') else 'FAIL'}"
                        )
                    except Exception as e:
                        logger.error(
                            f"Ошибка проверки сервера {server.server_name}", exc_info=e
                        )

                await db.commit()

            except Exception as e:
                logger.error("Ошибка в задаче проверки серверов", exc_info=e)
                await db.rollback()

    async def sync_traffic_stats(self):
        """Синхронизация статистики трафика"""
        async with db_helper.session_getter() as db:
            try:
                from models.key.key_orm import KeyORM

                key_orm = KeyORM(session=db)
                # Получаем активные ключи
                keys = await key_orm.get_all_objects(
                    filters={"status": KeyStatus.ACTIVE},
                    limit=100,  # Обрабатываем батчами
                )

                vpn_service = VPNIntegrationService(db)
                await vpn_service.initialize()

                synced_count = 0
                for key in keys:
                    try:
                        # Проверяем что ключ на Remnawave сервере
                        if (
                            not key.key_metadata
                            or key.key_metadata.get("panel_type") != "remnawave"
                        ):
                            continue

                        traffic = await vpn_service.sync_traffic_stats(key)
                        if traffic["total"] > 0:
                            synced_count += 1

                    except Exception as e:
                        logger.error(
                            f"Ошибка синхронизации трафика для ключа {key.id}",
                            exc_info=e,
                        )

                await db.commit()
                logger.info(f"Синхронизирован трафик для {synced_count} ключей")

            except Exception as e:
                logger.error("Ошибка в задаче синхронизации трафика", exc_info=e)
                await db.rollback()

    async def check_expired_keys(self):
        """Проверка и обработка истекших ключей"""
        async with db_helper.session_getter() as db:
            try:
                from models.key.key_orm import KeyORM

                key_orm = KeyORM(session=db)

                # Получаем истекшие активные ключи
                current_time = datetime.now()
                expired_keys = await key_orm.get_all_objects(
                    filters={"status": KeyStatus.ACTIVE},
                    complex_filters=[Key.expiry_time <= current_time],
                )

                vpn_service = VPNIntegrationService(db)
                await vpn_service.initialize()

                disabled_count = 0
                for key in expired_keys:
                    try:
                        # Отключаем ключ
                        success = await vpn_service.disable_key(key)
                        if success:
                            # Обновляем статус
                            await key_orm.update_object(
                                object_id=key.id,
                                schema=KeyUpdateSchema.model_validate(
                                    {"status": KeyStatus.EXPIRED}
                                ),
                                partial=True,
                            )

                            disabled_count += 1

                    except Exception as e:
                        logger.error(
                            f"Ошибка отключения истекшего ключа {key.id}", exc_info=e
                        )

                await db.commit()

                if disabled_count > 0:
                    logger.info(f"Отключено {disabled_count} истекших ключей")

            except Exception as e:
                logger.error("Ошибка в задаче проверки истекших ключей", exc_info=e)
                await db.rollback()

    async def balance_server_load(self):
        """Балансировка нагрузки между серверами"""
        async with db_helper.session_getter() as db:
            try:
                from models.server.server_orm import ServerORM

                server_orm = ServerORM(session=db)

                # Получаем все кластеры
                clusters = await server_orm.get_clusters()

                for cluster_name in clusters:
                    try:
                        # Получаем план миграций
                        migrations = await server_orm.balance_cluster_load(cluster_name)

                        if migrations:
                            logger.info(
                                f"Запланировано {len(migrations)} миграций "
                                f"для кластера {cluster_name}"
                            )

                            # TODO: Выполнить миграции через VPNIntegrationService
                            # Это требует дополнительной логики для безопасной миграции

                    except Exception as e:
                        logger.error(
                            f"Ошибка балансировки кластера {cluster_name}", exc_info=e
                        )

                # Отключаем перегруженные серверы
                disabled_servers = await server_orm.disable_overloaded_servers(
                    threshold=95
                )
                if disabled_servers:
                    logger.warning(
                        f"Отключены перегруженные серверы: {disabled_servers}"
                    )

                await db.commit()

            except Exception as e:
                logger.error("Ошибка в задаче балансировки нагрузки", exc_info=e)
                await db.rollback()

    async def cleanup_old_keys(self):
        """Очистка старых истекших ключей"""
        async with db_helper.session_getter() as db:
            try:
                from models.key.key_orm import KeyORM

                key_orm = KeyORM(session=db)
                vpn_service = VPNIntegrationService(db)
                await vpn_service.initialize()

                # Получаем ключи истекшие более 30 дней назад
                expire_before = datetime.now() - timedelta(days=30)
                old_keys = await key_orm.get_all_objects(
                    complex_filters=[
                        Key.expiry_time < expire_before,
                        Key.status.in_([KeyStatus.EXPIRED, KeyStatus.DISABLED]),
                    ]
                )

                deleted_count = 0
                for key in old_keys:
                    try:
                        # Удаляем из Remnawave и БД
                        if (
                            key.key_metadata
                            and key.key_metadata.get("panel_type") == "remnawave"
                        ):
                            success = await vpn_service.delete_key(key)
                            if success:
                                deleted_count += 1
                        else:
                            # Просто удаляем из БД
                            await key_orm.delete_object(key.id)
                            deleted_count += 1

                    except Exception as e:
                        logger.error(
                            f"Ошибка удаления старого ключа {key.id}", exc_info=e
                        )

                await db.commit()

                if deleted_count > 0:
                    logger.info(f"Удалено {deleted_count} старых ключей")

            except Exception as e:
                logger.error("Ошибка в задаче очистки старых ключей", exc_info=e)
                await db.rollback()


# Глобальный экземпляр для использования в приложении
vpn_tasks = VPNBackgroundTasks()


# Функции для интеграции с FastAPI
async def start_vpn_background_tasks():
    """Запустить background задачи при старте приложения"""
    await vpn_tasks.start()


async def stop_vpn_background_tasks():
    """Остановить background задачи при остановке приложения"""
    await vpn_tasks.stop()
