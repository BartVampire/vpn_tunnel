import base64
import hashlib
import pickle
from functools import wraps
from typing import Any, Callable, Optional

import redis.asyncio as redis
from redis.exceptions import ConnectionError, RedisError, TimeoutError

from core import log, settings


class RedisCacheManager:
    """
    Менеджер кеширования для ORM операций.

    Этот класс управляет подключением к Redis и предоставляет методы для
    кеширования данных, включая получение, сохранение и удаление значений
    из кеша. Он также включает декоратор для кеширования результатов
    методов ORM.
    """

    def __init__(
        self,
        redis_url: str | None = None,
        *,
        default_ttl: int = 300,
        namespace: str = "orm",
        logger=log,
    ):
        """
        Инициализация RedisCacheManager.

        :param redis_url: URL для подключения к Redis. Если не указан,
        используется значение из настроек.
        :param default_ttl: По умолчанию время жизни кеша в секундах.
        :param namespace: Пространство имён для кеша. (например ``"orm"`` или ``"app"``).
        :param logger: Объект логгера.
        """
        self.redis_url = redis_url or settings.redis.get_redis_url()
        self.default_ttl = default_ttl
        self.namespace = namespace
        self.logger = logger
        self._redis: redis.Redis | None = None

    async def __aenter__(self) -> "RedisCacheManager":
        """
        Входит в контекст ``async with`` и открывает соединение.

        Returns
        -------
        RedisCacheManager
            Сам объект менеджера, что удобно для «as cache».
        """
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        """
        Выходит из контекста ``async with`` и закрывает соединение.

        Даже если внутри контекста произошло исключение, соединение будет
        закрыто, а исключение проброшено наружу.
        """
        await self.disconnect()

    async def connect(self) -> None:
        """
        Устанавливает соединение с Redis, если оно ещё не открыто.

        Raises
        ------
        ConnectionError | TimeoutError
            Если подключиться не удалось. Исключение пробрасывается дальше,
            чтобы вызывающая сторона могла решить, что делать без кэша.
        """
        # если соединение уже установлено
        if self._redis:
            self.logger.info("✅ Подключение к Redis уже установлено.")
            return

        try:
            self._redis = await redis.from_url(
                self.redis_url,
                decode_responses=False,  # храним bytes, не str
                health_check_interval=30,  # ping каждые 30 с
                socket_timeout=5,  # fail-fast при сетевых проблемах
            )
            self.logger.info("✅ Подключение к Redis успешно установлено.")
        except (ConnectionError, TimeoutError) as exc:
            self.logger.exception("‼️ Не удалось подключиться к Redis %s", exc)
            raise  # пробрасываем выше, чтобы сервис знал, что кэша нет

    async def disconnect(self) -> None:
        """
        Закрывает соединение с Redis, если оно было открыто.
        """
        if self._redis:
            await self._redis.close()
            self.logger.info("✅ Соединение с Redis закрыто")

    def _make_key(self, prefix: str, *args, **kwargs) -> str:
        """Генерация ключа кеша.

        Создает уникальный ключ для кеша на основе заданного префикса,
        аргументов и именованных параметров. Ключ хешируется с использованием
        алгоритма MD5 для обеспечения уникальности.

        :param prefix: Префикс для ключа кеша.
        :param args: Позиционные аргументы для формирования ключа.
        :param kwargs: Именованные аргументы для формирования ключа.
        :return: Сформированный ключ кеша."""
        raw = f"{prefix}:{args}:{sorted(kwargs.items())}"
        digest = hashlib.sha256(raw.encode()).digest()[:12]
        key_hash = base64.urlsafe_b64encode(digest).decode()
        return f"{self.namespace}:{prefix}:{key_hash}"

    async def get(self, key: str) -> Optional[Any]:
        """Получение значения из кеша.

        Пытается получить значение по заданному ключу из кеша. Если значение
        найдено, оно десериализуется и возвращается. В случае ошибки
        выводится сообщение об ошибке.

        :param key: Ключ для получения значения из кеша.
        :return: Значение из кеша или None, если ключ не найден.
        """
        if not self._redis:
            self.logger.warning("❌ Запрос к кэшу без подключения: %s", key)
            return None

        try:
            if data := await self._redis.get(key):
                return pickle.loads(data)
        except (pickle.PickleError, ValueError):
            self.logger.exception("‼️ Повреждённые данные в кэше: %s", key)
            await self._redis.delete(key)
        except RedisError:
            self.logger.exception("‼️ Ошибка Redis при запросе (GET): %s", key)
        return None

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        """Сохранение значения в кеш.

        Сохраняет заданное значение в кеш по указанному ключу с заданным
        временем жизни (TTL). В случае ошибки выводится сообщение об ошибке.

        :param key: Ключ для сохранения значения в кеш.
        :param value: Значение, которое нужно сохранить.
        :param ttl: Время жизни кеша в секундах (по умолчанию 300 секунд).
        """
        if not self._redis:
            self.logger.warning(
                "❌ Попытка сохранить значение в кеш без подключения к Redis."
            )
            return

        try:
            data = pickle.dumps(value)
            expire = ttl if ttl is not None else self.default_ttl
            await self._redis.setex(key, expire, data)
        except Exception:  # pylint: disable=W0718
            self.logger.exception("Ошибка записи в кэш: %s", key)

    async def delete(self, pattern: str) -> None:
        """Удаление ключей по паттерну.

        Удаляет все ключи из кеша, соответствующие заданному паттерну.
        В случае ошибки выводится сообщение об ошибке.

        Полезно, например, чтобы сбросить кэш всей модели:
        ``await cache.delete("orm:user:*")``.

        :param pattern: Паттерн для поиска ключей, которые нужно удалить.
        """
        if not self._redis:
            self.logger.warning(
                "❌ Попытка удаления значение в кеше без подключения к Redis."
            )
            return

        try:
            keys = await self._redis.keys(pattern)
            if keys:
                await self._redis.delete(*keys)
        except RedisError:
            self.logger.exception("Ошибка удаления из кэша по паттерну: %s", pattern)

    def cached(
        self,
        prefix: str,
        ttl: int = 300,
        key_func: Optional[Callable] = None,
        cache_none: bool = False,
    ):
        """
        Декоратор для кеширования результатов методов ORM

        :param prefix: Префикс ключа кеша (например "user")
        :param ttl: Время жизни кеша в секундах (``None`` → ``default_ttl``; отрицательное — бессрочно.)
        :param key_func: Функция для генерации ключа
        :param cache_none: хранить ли None-результат
        """

        def decorator(func: Callable) -> Callable:
            @wraps(func)
            async def wrapper(inner_self, *args, **kwargs):
                # --- генерируем ключ ---
                key = (
                    key_func(inner_self, *args, **kwargs)
                    if key_func
                    else self._make_key(prefix, *args, **kwargs)
                )
                # --- пробуем достать из кэша ---
                cached_value = await self.get(key)
                if cached_value is not None or (cached_value is None and cache_none):
                    return cached_value
                # --- вызываем оригинальную функцию ---
                try:
                    result = await func(inner_self, *args, **kwargs)
                except Exception:  # pylint: disable=W0706
                    # Исключения не кэшируются, просто пробрасываем выше
                    raise
                # Кладем в кэш если не None
                if result is not None or cache_none:
                    await self.set(key, result, ttl)

                return result

            return wrapper

        return decorator


# Глобальный экземпляр кеш-менеджера
redis_cache_manager = RedisCacheManager()
