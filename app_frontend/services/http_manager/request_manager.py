import asyncio
from enum import Enum
from typing import Any, Dict, Optional, Type, TypeVar, Union

import aiohttp
from aiohttp import ClientTimeout
from core import settings
from core.structlog_config import log as logger
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class HTTPMethod(str, Enum):
    """HTTP методы"""

    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"


class HTTPError(Exception):
    """Базовое исключение для HTTP ошибок"""

    def __init__(
        self, status_code: int, message: str, details: Optional[Dict[str, Any]] = None
    ):
        self.status_code = status_code
        self.message = message
        self.details = details or {}
        super().__init__(f"HTTP {status_code}: {message}")


class HTTPClient:
    """
    Универсальный HTTP клиент для взаимодействия с backend
    """

    def __init__(self, base_url: Optional[str] = None, timeout: Optional[int] = None):
        self.settings = settings
        self.base_url = base_url or self.settings.backend.backend_api_url
        self.timeout = ClientTimeout(total=timeout or self.settings.backend.timeout)
        self._session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self) -> "HTTPClient":
        """Вход в контекстный менеджер"""
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Выход из контекстного менеджера"""
        await self.close()

    async def initialize(self) -> None:
        """Инициализация сессии"""
        if not self._session:
            connector = aiohttp.TCPConnector(
                limit=100, limit_per_host=30, ttl_dns_cache=300
            )
            self._session = aiohttp.ClientSession(
                connector=connector, timeout=self.timeout
            )
            logger.info("✅ HTTP клиент инициализирован успешно")

    async def close(self) -> None:
        """Закрытие сессии"""
        if self._session:
            await self._session.close()
            # Ждем закрытия всех соединений
            await asyncio.sleep(0.1)
            self._session = None
            logger.info("HTTP клиент закрыт успешно")

    async def _get_auth_header(self, user_id: Optional[int] = None) -> Dict[str, str]:
        """Получение заголовка авторизации"""
        if not user_id:
            return {}

        # Импортируем здесь чтобы избежать циклических импортов
        from services.token_service import token_service

        token = await token_service.get_valid_access_token(user_id)
        if token:
            return {"Authorization": f"Bearer {token}"}
        return {}

    async def request(
        self,
        method: Union[HTTPMethod, str],
        endpoint: str,
        *,
        user_id: Optional[int] = None,
        data: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        response_model: Optional[Type[T]] = None,
        raise_for_status: bool = True,
    ) -> Union[Dict[str, Any], T, None]:
        """
        Универсальный метод для выполнения HTTP запросов

        Args:
            method: HTTP метод
            endpoint: Эндпоинт (без base_url)
            user_id: ID пользователя для авторизации
            data: Form data
            json_data: JSON data
            params: Query параметры
            headers: Дополнительные заголовки
            response_model: Pydantic модель для валидации ответа
            raise_for_status: Поднимать исключение при ошибке

        Returns:
            Ответ сервера (dict, Pydantic model или None)
        """
        if not self._session:
            await self.initialize()

        # Формируем URL
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        # Формируем заголовки
        request_headers = await self._get_auth_header(user_id)
        if headers:
            request_headers.update(headers)

        # Логируем запрос
        logger.debug(
            f"HTTP запрос: {method} {url}",
            extra={"method": method, "url": url, "user_id": user_id, "params": params},
        )

        try:
            async with self._session.request(
                method=method,
                url=url,
                data=data,
                json=json_data,
                params=params,
                headers=request_headers,
            ) as response:
                # Логируем ответ
                logger.debug(
                    f"HTTP ответ: {response.status}",
                    extra={"status": response.status, "url": url, "user_id": user_id},
                )

                # Обработка ошибок
                if raise_for_status and response.status >= 400:
                    error_data = {}
                    try:
                        error_data = await response.json()
                    except Exception:
                        error_data = {"detail": await response.text()}

                    raise HTTPError(
                        status_code=response.status,
                        message=error_data.get("detail", "Unknown error"),
                        details=error_data,
                    )

                # Обработка пустого ответа
                if response.status == 204:
                    return None

                # Парсим JSON
                response_data = await response.json()

                # Валидация через Pydantic если указана модель
                if response_model:
                    try:
                        return response_model(**response_data)
                    except ValidationError as e:
                        logger.error(
                            f"Ошибка валидации ответа: {e}",
                            extra={"url": url, "errors": e.errors()},
                        )
                        raise

                return response_data

        except aiohttp.ClientError as e:
            logger.error(
                f"Ошибка HTTP клиента: {e}", extra={"url": url, "user_id": user_id}
            )
            raise HTTPError(status_code=0, message=f"Ошибка соединения: {str(e)}")
        except asyncio.TimeoutError:
            logger.error(f"Таймаут запроса", extra={"url": url, "user_id": user_id})
            raise HTTPError(status_code=0, message="Превышено время ожидания ответа")

    # Удобные методы для разных типов запросов
    async def get(self, endpoint: str, **kwargs) -> Any:
        """GET запрос"""
        return await self.request(HTTPMethod.GET, endpoint, **kwargs)

    async def post(self, endpoint: str, **kwargs) -> Any:
        """POST запрос"""
        return await self.request(HTTPMethod.POST, endpoint, **kwargs)

    async def put(self, endpoint: str, **kwargs) -> Any:
        """PUT запрос"""
        return await self.request(HTTPMethod.PUT, endpoint, **kwargs)

    async def patch(self, endpoint: str, **kwargs) -> Any:
        """PATCH запрос"""
        return await self.request(HTTPMethod.PATCH, endpoint, **kwargs)

    async def delete(self, endpoint: str, **kwargs) -> Any:
        """DELETE запрос"""
        return await self.request(HTTPMethod.DELETE, endpoint, **kwargs)


# Глобальный экземпляр для использования в приложении
http_client = HTTPClient()
