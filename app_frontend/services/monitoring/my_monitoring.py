from typing import Optional, Literal

import sentry_sdk
from prometheus_fastapi_instrumentator import Instrumentator
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
from sentry_sdk.integrations.redis import RedisIntegration
from sentry_sdk.integrations.aiohttp import AioHttpIntegration
from sentry_sdk.integrations.logging import ignore_logger
from core import settings
from core import log as logger


class MonitoringService:
    """
    Сервис для настройки мониторинга (Prometheus + Sentry)
    """

    def __init__(self):
        self.instrumentator: Optional[Instrumentator] = None
        self.sentry_enabled = False

    def setup_sentry(
        self,
        dsn: Optional[str] = None,
        environment: Optional[str] = None,
        service_name: str = "vpn-service-backend",
    ) -> None:
        """
        Настройка Sentry для отслеживания ошибок

        :param dsn: DSN проекта в Sentry
        :param environment: Окружение (dev, staging, production)
        :param service_name: Имя сервиса
        """
        dsn = dsn or settings.monitoring.sentry_dsn
        environment = environment or settings.app.environment

        if not dsn:
            logger.warning("Sentry DSN не указан, мониторинг ошибок отключен")
            return

        try:
            sentry_sdk.init(
                dsn=dsn,
                environment=environment,
                # Интеграции
                integrations=[
                    FastApiIntegration(
                        transaction_style="endpoint",
                        failed_request_status_codes={400, 403, 404, 429, 500, 503},
                    ),
                    SqlalchemyIntegration(),
                    RedisIntegration(),
                    AioHttpIntegration(),
                ],
                # Настройки производительности
                traces_sample_rate=settings.monitoring.sentry_traces_sample_rate,
                profiles_sample_rate=settings.monitoring.sentry_profiles_sample_rate,
                # Фильтрация
                before_send=self._before_send_filter,
                # Настройки
                attach_stacktrace=True,
                send_default_pii=False,  # Не отправлять персональные данные
                max_request_body_size="medium",  # Максимальный размер тела запроса
                max_breadcrumbs=50,
                # Release версия
                release=f"{service_name}@{settings.app.version}",
            )

            self.sentry_enabled = True
            # Дополнительные теги
            sentry_sdk.set_tag("service", service_name)
            #  Дополнительные интеграции (для логов)
            ignore_logger("uvicorn.access")
            ignore_logger("uvicorn.error")
            ignore_logger("gunicorn.error")
            ignore_logger("gunicorn.access")
            logger.info(f"✅ Sentry инициализирован для {environment}")

        except Exception as exc:
            logger.error("Ошибка при инициализации Sentry", exc_info=exc)

    def setup_prometheus(
        self,
        app_name: str = "vpn_service_backend",
        exclude_paths: Optional[list] = None,  # Список путей для исключения
    ) -> Instrumentator:
        """
        Настройка Prometheus метрик для FastAPI

        :param app_name: Имя приложения для метрик
        :param exclude_paths: Пути для исключения из метрик
        :return: Настроенный Instrumentator
        """
        exclude_paths = exclude_paths or [
            "/healthz",
            "/healthz/liveness",
            "/healthz/readiness",
            "/metrics",
            "/docs",
            "/redoc",
            "/openapi.json",
            "/docsss",
        ]
        enabled_flag = settings.metrics.enabled  # True / False / None
        respect_env = (
            enabled_flag is None
        )  # читаем окружение, только если в конфиге None

        if enabled_flag is False:  # жёсткий запрет в конфиге
            logger.warning("❌ Метрики Prometheus отключены настройкой")
            return Instrumentator()  # «пустышка», чтобы не падал вызов .instrument()

        # Создаем instrumentator с настройками
        self.instrumentator = Instrumentator(
            should_group_status_codes=settings.metrics.group_status_codes,  # Группировка кодов статуса
            should_ignore_untemplated=settings.metrics.ignore_untemplated,  # Игнорирование нешаблонизированных метрик
            should_respect_env_var=respect_env,  # Использование переменных окружения (включение/выключение метрик)
            should_instrument_requests_inprogress=True,  # Инструментирование в процессе (запросов)
            excluded_handlers=exclude_paths,  # Пути для исключения
            inprogress_name=f"{app_name}_inprogress",  # Имя метрики
            inprogress_labels=True,  # Добавление метрики с метками
        )

        logger.info("✅ Prometheus метрики настроены")
        return self.instrumentator

    def _before_send_filter(self, event, hint):
        """
        Фильтр для Sentry перед отправкой события

        :param event: Событие Sentry
        :param hint: Дополнительная информация
        :return: Отфильтрованное событие или None
        """
        # Фильтруем чувствительные данные
        if "request" in event and "headers" in event["request"]:
            headers = event["request"]["headers"]
            # Удаляем токены авторизации
            headers.pop("authorization", None)
            headers.pop("cookie", None)
            headers.pop("access_token", None)
            headers.pop("auth_headers", None)

        # Фильтруем определенные ошибки
        if "exc_info" in hint:
            exc_type, exc_value, tb = hint["exc_info"]
            # Не отправляем ошибки валидации
            if exc_type.__name__ in ["ValidationError", "RequestValidationError"]:
                return None

        # Фильтруем по уровню ошибки
        if event.get("level") == "debug":
            return None

        return event

    def capture_exception(self, exception: Exception, **kwargs) -> Optional[str]:
        """
        Отправка исключения в Sentry

        :param exception: Исключение
        :param kwargs: Дополнительные параметры
        :return: ID события в Sentry
        """
        if not self.sentry_enabled:
            return None

        try:
            event_id = sentry_sdk.capture_exception(exception, **kwargs)
            return event_id
        except Exception as exc:
            logger.error("Ошибка при отправке в Sentry", exc_info=exc)
            return None

    def capture_message(
        self,
        message: str,
        level: Literal[
            "fatal", "critical", "error", "warning", "info", "debug"
        ] = "info",
        **kwargs,
    ) -> Optional[str]:
        """
        Отправка сообщения в Sentry

        :param message: Сообщение
        :param level: Уровень (debug, info, warning, error, fatal)
        :param kwargs: Дополнительные параметры
        :return: ID события в Sentry
        """
        if not self.sentry_enabled:
            return None

        try:
            event_id = sentry_sdk.capture_message(
                message=message, level=level, **kwargs
            )
            return event_id
        except Exception as exc:
            logger.error("Ошибка при отправке в Sentry", exc_info=exc)
            return None

    def set_user_context(
        self, telegram_id: int, username: Optional[str] = None, **kwargs
    ) -> None:
        """
        Установка контекста пользователя для Sentry

        :param telegram_id: ID пользователя в Telegram
        :param username: Username пользователя
        :param kwargs: Дополнительные данные
        """
        if not self.sentry_enabled:
            return

        sentry_sdk.set_user({"id": str(telegram_id), "username": username, **kwargs})

    def set_transaction_name(self, name: str) -> None:
        """Установка имени транзакции"""
        if not self.sentry_enabled:
            return

        with sentry_sdk.configure_scope() as scope:
            scope.transaction = name


# Глобальный экземпляр сервиса мониторинга
monitoring_service = MonitoringService()
