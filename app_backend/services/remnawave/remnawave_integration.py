from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any

from sqlalchemy.ext.asyncio import AsyncSession
from models.key.key_model import Key, KeyStatus, KeyType
from models.server.server_model import Server, PanelType
from models.user import User
from schemas.key_schemas import KeyCreateSchema, KeyUpdateSchema
from schemas.remnawave_schemas import (
    RemnawaveClientConfig,
)
from services.remnawave.remnawave_service import RemnawaveManager
from core import log as logger


class VPNIntegrationService:
    """
    Сервис интеграции между БД и VPN серверами (Remnawave)
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.remnawave_manager = RemnawaveManager()
        self._initialized = False

    async def initialize(self):
        """Инициализация сервиса - загрузка серверов из БД"""
        if self._initialized:
            return

        from models.server.server_orm import ServerORM

        server_orm = ServerORM(session=self.db)
        servers = await server_orm.get_all_objects(
            filters={"panel_type": PanelType.REMNAWAVE, "enabled": True}
        )

        for server in servers:
            if server.api_credentials:
                try:
                    creds = server.api_credentials

                    self.remnawave_manager.add_server(
                        server_name=server.server_name,
                        base_url=server.api_url,
                        username=creds.get("username"),
                        password=creds.get("password"),
                        inbound_id=int(server.inbound_id or 1),
                    )

                    logger.info(f"Инициализирован сервер {server.server_name}")

                except Exception as e:
                    logger.error(
                        f"Ошибка инициализации сервера {server.server_name}", exc_info=e
                    )

        self._initialized = True

    async def create_vpn_key(
        self,
        user: User,
        server: Server,
        expiry_days: int = 30,
        tariff_id: Optional[int] = None,
    ) -> Key:
        """
        Создать VPN ключ для пользователя
        """
        from models.key.key_orm import KeyORM

        # Проверяем что сервер поддерживает Remnawave
        if server.panel_type != PanelType.REMNAWAVE:
            raise ValueError(f"Сервер {server.server_name} не использует Remnawave")

        # Инициализируем если нужно
        await self.initialize()

        # Получаем сервис для работы с сервером
        remnawave = self.remnawave_manager.get_server(server.server_name)

        # Подготавливаем данные для создания клиента
        email = f"user_{user.telegram_id}_{int(datetime.now().timestamp())}"
        expiry_time = int(
            (datetime.now(timezone.utc).timestamp() + expiry_days * 86400) * 1000
        )

        config = RemnawaveClientConfig(
            email=email,
            expiry_time=expiry_time,
            telegram_id=user.telegram_id,
            enable=True,
        )

        try:
            # Создаем клиента в Remnawave
            client_uuid = await remnawave.add_client(config)

            # Получаем конфигурационную ссылку
            config_link = await remnawave.get_config_link(client_uuid)

            # Создаем запись в БД
            key_orm = KeyORM(session=self.db)
            key = await key_orm.create_key(
                KeyCreateSchema.model_validate(
                    {
                        "telegram_id": user.telegram_id,
                        "email": email,
                        "server_id": server.server_name,
                        "key_type": KeyType.VLESS,
                        "expiry_time": datetime.fromtimestamp(
                            expiry_time / 1000, tz=timezone.utc
                        ),
                        "key": config_link,
                        "remnawave_link": (
                            f"{server.subscription_url}/sub/{client_uuid}"
                            if server.subscription_url
                            else None
                        ),
                        "tariff_id": tariff_id,
                        "status": KeyStatus.ACTIVE,
                        "key_metadata": {
                            "client_uuid": client_uuid,
                            "panel_type": "remnawave",
                        },
                    }
                )
            )

            # Обновляем счетчик ключей на сервере
            from models.server.server_orm import ServerORM

            server_orm = ServerORM(session=self.db)
            await server_orm.update_server_keys_count(server.server_name)

            logger.info(
                f"Создан VPN ключ для пользователя {user.telegram_id} на сервере {server.server_name}"
            )

            return key

        except Exception as e:
            logger.error(
                f"Ошибка создания VPN ключа",
                exc_info=e,
                extra={"user_id": user.telegram_id, "server": server.server_name},
            )
            raise

    async def disable_key(self, key: Key) -> bool:
        """Отключить VPN ключ"""
        await self.initialize()

        try:
            # Получаем UUID клиента из метаданных
            client_uuid = (
                key.key_metadata.get("client_uuid") if key.key_metadata else None
            )
            if not client_uuid:
                logger.error(f"Не найден client_uuid для ключа {key.id}")
                return False

            # Получаем сервис
            remnawave = self.remnawave_manager.get_server(key.server_id)

            # Отключаем клиента
            success = await remnawave.update_client(
                client_uuid=client_uuid, email=key.email, enable=False
            )

            if success:
                # Обновляем статус в БД
                from models.key.key_orm import KeyORM

                key_orm = KeyORM(session=self.db)
                await key_orm.update_object(
                    object_id=key.id,
                    schema=KeyUpdateSchema.model_validate(
                        {"status": KeyStatus.DISABLED}
                    ),
                    partial=True,
                )

            return success

        except Exception as e:
            logger.error(f"Ошибка отключения ключа", exc_info=e)
            return False

    async def delete_key(self, key: Key) -> bool:
        """Удалить VPN ключ"""
        await self.initialize()

        try:
            # Получаем UUID клиента
            client_uuid = (
                key.key_metadata.get("client_uuid") if key.key_metadata else None
            )
            if not client_uuid:
                logger.error(f"Не найден client_uuid для ключа {key.id}")
                return False

            # Получаем сервис
            remnawave = self.remnawave_manager.get_server(key.server_id)

            # Удаляем клиента
            success = await remnawave.delete_client(client_uuid)

            if success:
                # Удаляем из БД
                from models.key.key_orm import KeyORM

                key_orm = KeyORM(session=self.db)
                await key_orm.delete_object(key.id)

                # Обновляем счетчик
                from models.server.server_orm import ServerORM

                server_orm = ServerORM(session=self.db)
                await server_orm.update_server_keys_count(key.server_id)

            return success

        except Exception as e:
            logger.error(f"Ошибка удаления ключа", exc_info=e)
            return False

    async def sync_traffic_stats(self, key: Key) -> Dict[str, int]:
        """Синхронизировать статистику трафика"""
        await self.initialize()

        try:
            # Получаем сервис
            remnawave = self.remnawave_manager.get_server(key.server_id)

            # Получаем статистику
            traffic = await remnawave.get_client_traffic(key.email)

            # Обновляем в БД
            from models.key.key_orm import KeyORM

            key_orm = KeyORM(session=self.db)

            # Вычисляем дельту (новый трафик)
            delta_upload = traffic["upload"] - key.total_upload
            delta_download = traffic["download"] - key.total_download

            if delta_upload > 0 or delta_download > 0:
                await key_orm.update_traffic(
                    client_id=key.id, upload=delta_upload, download=delta_download
                )

            return traffic

        except Exception as e:
            logger.error(f"Ошибка синхронизации трафика", exc_info=e)
            return {"upload": 0, "download": 0, "total": 0}

    async def check_server_health(self, server: Server) -> Dict[str, Any]:
        """Проверить здоровье сервера"""
        await self.initialize()

        try:
            remnawave = self.remnawave_manager.get_server(server.server_name)

            # Получаем статус
            stats = await remnawave.get_server_status()

            # Проверяем здоровье
            is_healthy = await remnawave.check_health()

            # Подготавливаем результат
            health_data = {
                "is_healthy": is_healthy,
                "cpu": stats.cpu,
                "memory": stats.memory,
                "disk": stats.disk,
                "load": stats.load,
                "uptime": stats.uptime,
            }

            # Обновляем статус в БД
            from models.server.server_orm import ServerORM
            from schemas.server_schemas import ServerHealthCheckSchema

            server_orm = ServerORM(session=self.db)
            await server_orm.update_health_check(
                server.id,
                ServerHealthCheckSchema.model_validate(
                    {
                        "is_healthy": is_healthy,
                        "load_percent": int(stats.cpu),
                        "ping_ms": None,
                        "error_message": None if is_healthy else "Server overloaded",
                    }
                ),
            )

            return health_data

        except Exception as e:
            logger.error(
                f"Ошибка проверки здоровья сервера {server.server_name}", exc_info=e
            )

            # Помечаем сервер как недоступный
            from models.server.server_orm import ServerORM
            from schemas.server_schemas import ServerHealthCheckSchema

            server_orm = ServerORM(session=self.db)
            await server_orm.update_health_check(
                server.id,
                ServerHealthCheckSchema.model_validate(
                    {"is_healthy": False, "error_message": str(e)}
                ),
            )

            return {"is_healthy": False, "error": str(e)}

    async def extend_key(self, key: Key, additional_days: int) -> bool:
        """Продлить срок действия ключа"""
        await self.initialize()

        try:
            # Получаем UUID клиента
            client_uuid = (
                key.key_metadata.get("client_uuid") if key.key_metadata else None
            )
            if not client_uuid:
                return False

            # Новое время истечения
            new_expiry = key.expiry_time + timedelta(days=additional_days)

            # Обновляем в Remnawave
            remnawave = self.remnawave_manager.get_server(key.server_id)
            success = await remnawave.update_client(
                client_uuid=client_uuid,
                email=key.email,
                expiryTime=int(new_expiry.timestamp() * 1000),
            )

            if success:
                # Обновляем в БД
                from models.key.key_orm import KeyORM

                key_orm = KeyORM(session=self.db)
                await key_orm.update_key_expiry(
                    client_id=key.id, new_expiry_time=new_expiry
                )

            return success

        except Exception as e:
            logger.error(f"Ошибка продления ключа", exc_info=e)
            return False

    async def migrate_key(self, key: Key, target_server: Server) -> Optional[Key]:
        """
        Мигрировать ключ на другой сервер
        """
        await self.initialize()

        try:
            # Сохраняем старые данные
            old_traffic = {"upload": key.total_upload, "download": key.total_download}

            # Создаем новый ключ на целевом сервере
            from models.user.user_orm import UserORM

            user_orm = UserORM(session=self.db)
            user = await user_orm.get_by_telegram_id(key.telegram_id)

            # Вычисляем оставшиеся дни
            remaining_days = key.days_left

            # Создаем новый ключ
            new_key = await self.create_vpn_key(
                user=user,
                server=target_server,
                expiry_days=remaining_days,
                tariff_id=key.tariff_id,
            )

            # Переносим трафик
            from models.key.key_orm import KeyORM

            key_orm = KeyORM(session=self.db)
            await key_orm.update_traffic(
                client_id=new_key.id,
                upload=old_traffic["upload"],
                download=old_traffic["download"],
            )

            # Удаляем старый ключ
            await self.delete_key(key)

            logger.info(
                f"Ключ {key.id} мигрирован с {key.server_id} на {target_server.server_name}"
            )

            return new_key

        except Exception as e:
            logger.error(f"Ошибка миграции ключа", exc_info=e)
            return None
