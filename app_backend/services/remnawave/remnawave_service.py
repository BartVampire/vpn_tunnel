import asyncio
from typing import Dict, List, Optional
from urllib.parse import urljoin

import httpx
from schemas.remnawave_schemas import (
    RemnawaveStats,
    RemnawaveClient,
    RemnawaveClientConfig,
)
from core import log as logger


class RemnawaveService:
    """
    Сервис для работы с Remnawave API
    """

    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        inbound_id: int = 1,
        timeout: int = 30,
    ):
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.inbound_id = inbound_id
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
        self._cookies: Optional[Dict[str, str]] = None
        self._lock = asyncio.Lock()

    async def __aenter__(self):
        await self._ensure_client()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def _ensure_client(self):
        """Убедиться что клиент инициализирован"""
        if not self._client:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                verify=False,  # Для самоподписанных сертификатов выключаем проверку
                follow_redirects=True,
            )

    async def close(self):
        """Закрыть HTTP клиент"""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def _make_request(
        self, method: str, endpoint: str, **kwargs
    ) -> httpx.Response:
        """Выполнить HTTP запрос с авторизацией"""
        await self._ensure_client()

        # Авторизуемся если нужно
        if not self._cookies:
            await self._login()

        url = urljoin(self.base_url, endpoint)

        # Добавляем cookies к запросу
        if self._cookies:
            kwargs.setdefault("cookies", {}).update(self._cookies)

        try:
            response = await self._client.request(method, url, **kwargs)

            # Если 401, пробуем переавторизоваться
            if response.status_code == 401:
                await self._login()
                kwargs.setdefault("cookies", {}).update(self._cookies)
                response = await self._client.request(method, url, **kwargs)

            response.raise_for_status()
            return response

        except httpx.HTTPStatusError as e:
            logger.error(
                f"HTTP error при запросе к Remnawave",
                exc_info=e,
                extra={
                    "url": url,
                    "status": e.response.status_code,
                    "response": e.response.text,
                },
            )
            raise
        except Exception as e:
            logger.error(
                f"Ошибка при запросе к Remnawave", exc_info=e, extra={"url": url}
            )
            raise

    async def _login(self):
        """Авторизация в Remnawave"""
        async with self._lock:
            await self._ensure_client()

            response = await self._client.post(
                urljoin(self.base_url, "/login"),
                data={"username": self.username, "password": self.password},
            )

            if response.status_code == 200:
                self._cookies = dict(response.cookies)
                logger.info("Успешная авторизация в Remnawave")
            else:
                raise Exception(f"Ошибка авторизации: {response.status_code}")

    async def get_server_status(self) -> RemnawaveStats:
        """Получить статус сервера"""
        response = await self._make_request("POST", "/server/status")
        data = response.json()

        if not data.get("success"):
            raise Exception(f"Ошибка получения статуса: {data.get('msg')}")

        return RemnawaveStats.model_validate(data["obj"])

    async def get_clients(self) -> List[RemnawaveClient]:
        """Получить список всех клиентов"""
        response = await self._make_request(
            "POST", f"/panel/api/inbounds/get/{self.inbound_id}"
        )
        data = response.json()

        if not data.get("success"):
            raise Exception(f"Ошибка получения клиентов: {data.get('msg')}")

        clients_data = data["obj"]["clientStats"]
        return [RemnawaveClient.model_validate(c) for c in clients_data]

    async def add_client(self, config: RemnawaveClientConfig) -> str:
        """
        Добавить нового клиента
        :param config: Конфигурация клиента
        :return: UUID созданного клиента
        """
        # Генерируем UUID для клиента
        import uuid

        client_id = str(uuid.uuid4())

        client_data = {
            "id": client_id,
            "alterId": 0,
            "email": config.email,
            "limitIp": config.limit_ip,
            "totalGB": config.total_gb * 1024 * 1024 * 1024,  # GB to bytes
            "expiryTime": config.expiry_time,
            "enable": config.enable,
            "tgId": config.telegram_id or "",
            "subId": config.subscription_id or "",
            "flow": config.flow,
        }

        response = await self._make_request(
            "POST",
            f"/panel/api/inbounds/addClient",
            json={"id": self.inbound_id, "settings": {"clients": [client_data]}},
        )

        data = response.json()
        if not data.get("success"):
            raise Exception(f"Ошибка добавления клиента: {data.get('msg')}")

        return client_id

    async def update_client(self, client_uuid: str, email: str, **updates) -> bool:
        """Обновить данные клиента"""
        # Получаем текущие данные клиента
        clients = await self.get_clients()
        client = next((c for c in clients if c.id == client_uuid), None)

        if not client:
            raise ValueError(f"Клиент {client_uuid} не найден")

        # Обновляем поля
        client_data = client.model_dump()
        client_data.update(updates)

        response = await self._make_request(
            "POST",
            f"/panel/api/inbounds/updateClient/{client_uuid}",
            json={"id": self.inbound_id, "settings": {"clients": [client_data]}},
        )

        data = response.json()
        return data.get("success", False)

    async def delete_client(self, client_uuid: str) -> bool:
        """Удалить клиента"""
        response = await self._make_request(
            "POST", f"/panel/api/inbounds/delClient/{self.inbound_id}/{client_uuid}"
        )

        data = response.json()
        return data.get("success", False)

    async def get_client_traffic(self, email: str) -> Dict[str, int]:
        """Получить статистику трафика клиента"""
        response = await self._make_request(
            "POST", f"/panel/api/inbounds/getClientTraffics/{email}"
        )

        data = response.json()
        if not data.get("success"):
            raise Exception(f"Ошибка получения трафика: {data.get('msg')}")

        traffic = data["obj"]
        return {
            "upload": traffic.get("up", 0),
            "download": traffic.get("down", 0),
            "total": traffic.get("up", 0) + traffic.get("down", 0),
        }

    async def reset_client_traffic(self, email: str) -> bool:
        """Сбросить статистику трафика клиента"""
        response = await self._make_request(
            "POST", f"/panel/api/inbounds/resetClientTraffic/{self.inbound_id}/{email}"
        )

        data = response.json()
        return data.get("success", False)

    async def get_config_link(self, client_uuid: str) -> str:
        """
        Получить ссылку конфигурации для клиента
        :param client_uuid: UUID клиента
        :return: vless:// ссылка
        """
        # Remnawave обычно генерирует ссылки в формате:
        # vless://uuid@server:port?params

        response = await self._make_request(
            "POST", f"/panel/api/inbounds/getConfigLink/{self.inbound_id}/{client_uuid}"
        )

        data = response.json()
        if not data.get("success"):
            raise Exception(f"Ошибка получения ссылки: {data.get('msg')}")

        return data["obj"]

    async def check_health(self) -> bool:
        """Проверка здоровья сервера"""
        try:
            stats = await self.get_server_status()
            # Проверяем основные метрики
            return stats.cpu < 90 and stats.memory < 90 and stats.disk < 90
        except Exception:
            return False


# Менеджер для управления несколькими серверами
class RemnawaveManager:
    """Менеджер для работы с несколькими Remnawave серверами"""

    def __init__(self):
        self.servers: Dict[str, RemnawaveService] = {}

    def add_server(
        self,
        server_name: str,
        base_url: str,
        username: str,
        password: str,
        inbound_id: int = 1,
    ):
        """Добавить сервер в менеджер"""
        self.servers[server_name] = RemnawaveService(
            base_url=base_url,
            username=username,
            password=password,
            inbound_id=inbound_id,
        )

    def get_server(self, server_name: str) -> RemnawaveService:
        """Получить сервис для работы с сервером"""
        if server_name not in self.servers:
            raise ValueError(f"Сервер {server_name} не найден")
        return self.servers[server_name]

    async def close_all(self):
        """Закрыть все соединения"""
        for service in self.servers.values():
            await service.close()
