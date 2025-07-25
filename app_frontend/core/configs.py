import os

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseModel):
    """
    Основные настройки приложения
    """

    model_config = SettingsConfigDict(env_prefix="AIOGRAM__APP__")

    app_name: str = "VPN Bot Frontend"  # Название приложения
    debug: bool = True  # Режим отладки
    environment: str = "production"  # Окружение (production, development, testing)
    version: str = "1.0.0"  # Версия приложения
    api_prefix: str = "/vpn/frontend"  # Префикс URL для API
    host: str = "0.0.0.0"  # Хост приложения
    port: int = 8000  # Порт приложения

    @property
    def backend_api_url(self) -> str:
        """Полный URL до API backend"""
        return f"{self.backend.url}{self.backend.api_prefix}"


class RedisConfiguration(BaseModel):
    """
    Конфигурация для Redis
    """

    model_config = SettingsConfigDict(env_prefix="AIOGRAM__REDIS__")
    host: str = "localhost"  # Хост Redis-сервера,
    port: int = 6379  # Порт Redis-сервера
    db: int = 0  # Номер базы данных Redis
    password: str | None = ""  # Пароль для подключения к Redis
    max_connections: int = 10  # Максимальное количество соединений с Redis
    socket_timeout: int = 5  # Время ожидания в секундах для операций с Redis
    socket_connection_timeout: int = (
        5  # Время ожидания в секундах для подключения к Redis
    )
    retry_on_timeout: bool = (
        True  # Флаг, указывающий, следует ли повторять попытки при таймауте
    )
    health_check_interval: int = 60  # Интервал проверки состояния соединения с Redis

    def get_redis_url(self) -> str:
        """Получить URL для подключения к Redis"""
        auth = f":{self.password}@" if self.password else ""
        return f"redis://{auth}{self.host}:{self.port}/{self.db}"


class TelegramConfig(BaseModel):
    """
    Настройки для Telegram бота
    """

    model_config = SettingsConfigDict(env_prefix="AIOGRAM__TELEGRAM__")

    bot_token: str = "BOT_TOKEN"  # Токен бота
    bot_username: str = "BOT_USERNAME"  # Имя бота

    # Webhook настройки
    use_webhook: bool = True
    webhook_base_url: str = "https://api.yourdomain.com"
    webhook_secret: str = "WEBHOOK_SECRET"  # Случайная строка для URL
    webhook_secret_token: str = "WEBHOOK_SECRET_TOKEN"  # Для проверки заголовка

    # Web App настройки
    webapp_url: str = "https://app.yourdomain.com"


class BackendConfig(BaseModel):
    """
    Настройки для Backend API
    """

    model_config = SettingsConfigDict(env_prefix="AIOGRAM__BACKEND__")

    url: str = "http://backend:8000"  # URL бэкенда
    api_prefix: str = "/api/v1"  # Префикс API
    timeout: int = 30  # Таймаут запросов к бэкенду

    @property
    def backend_api_url(self) -> str:
        """Полный URL до API backend"""
        return f"{self.url}{self.api_prefix}"


class SecurityConfig(BaseModel):
    """
    Настройки безопасности
    """

    model_config = SettingsConfigDict(env_prefix="AIOGRAM__SECURITY__")

    secret_key: str = ""  # Секретный ключ для подписи deep links
    allowed_origins: list[str] = ["*"]  # Разрешенные источники для CORS


class StructlogConfiguration(BaseModel):
    """
    📦 Конфигурация structlog
    """

    # Название переменных окружения
    model_config = SettingsConfigDict(env_prefix="AIOGRAM__STRUCTLOG__")
    level: str = "INFO"  # Уровень логирования
    filename: str = "app.log"  # Имя лог-файла
    max_size: int = 10 * 1024 * 1024  # 10 MB
    backup_count: int = 10  # Количество бэкапов


class MonitoringConfig(BaseModel):
    """
    📈 Настройки мониторинга / Sentry
    """

    model_config = SettingsConfigDict(env_prefix="AIOGRAM__MONITORING__")

    # DSN проекта в Sentry (https://<PUBLIC_KEY>@sentry.io/<PROJECT_ID>)
    sentry_dsn: str | None = Field(default=os.getenv("AIOGRAM__MONITORING__SENTRY_DSN"))

    # Доля транзакций для Performance Monitoring (0.0 – 1.0)
    sentry_traces_sample_rate: float = Field(default=1.0, ge=0.0, le=1.0)

    # Доля транзакций, которые будут профилироваться (0.0 – 1.0)
    sentry_profiles_sample_rate: float = Field(default=0.2, ge=0.0, le=1.0)


class MetricsConfig(BaseModel):
    """📊 Настройки Prometheus‑инструментатора"""

    model_config = SettingsConfigDict(env_prefix="AIOGRAM__METRICS__")
    # Включение метрик. Если None, состояние определяется переменной окружения.
    enabled: bool | None = Field(  # ← True / False / None
        default=None,
        description="Если None – смотрим на переменную окружения",
    )

    # URL для доступа к метрикам, по умолчанию "/metrics".
    endpoint: str = "/metrics"  # URL, по которому отдаём метрики
    # Указывает, следует ли группировать статус-коды HTTP.
    group_status_codes: bool = True  # should_group_status_codes
    # Указывает, следует ли игнорировать неразмеченные метрики.
    ignore_untemplated: bool = True  # should_ignore_untemplated
    # Указывает, следует ли отслеживать запросы, находящиеся в процессе выполнения.
    instrument_inprogress: bool = True  # should_instrument_requests_inprogress


class Settings(BaseSettings):
    """
    Основные настройки приложения
    """

    model_config = SettingsConfigDict(
        env_file=".env",  # Имя файла с переменными окружения
        case_sensitive=False,  # Разрешить любой регистр в именах полей модели
        env_nested_delimiter="__",  # Разделитель для вложенных переменных окружения
        env_prefix="AIOGRAM__",  # Префикс для переменных окружения
        extra="allow",  # Разрешить дополнительные поля
    )

    app: AppConfig = AppConfig()  # Основные настройки
    telegram: TelegramConfig = TelegramConfig()  # Настройки Telegram
    backend: BackendConfig = BackendConfig()  # Настройки бэкенда
    redis: RedisConfiguration = RedisConfiguration()  # Настройки Redis
    security: SecurityConfig = SecurityConfig()  # Настройки безопасности
    structlog: StructlogConfiguration = (
        StructlogConfiguration()
    )  # Настройки structlog (logging)
    monitoring: MonitoringConfig = MonitoringConfig()  # Конфигурация для мониторинга
    metrics: MetricsConfig = MetricsConfig()  # Конфигурация для метрик


settings = Settings()
