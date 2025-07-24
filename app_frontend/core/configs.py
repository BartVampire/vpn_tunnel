from typing import Optional

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseModel):
    """
    Основные настройки приложения
    """

    model_config = SettingsConfigDict(env_prefix="AIOGRAM__APP__")

    app_name: str = "VPN Bot Frontend"  # Название приложения
    debug: bool = False  # Режим отладки
    environment: str = "production"  # Окружение (production, development, testing)

    @property
    def backend_api_url(self) -> str:
        """Полный URL до API backend"""
        return f"{self.backend.url}{self.backend.api_prefix}"


class RedisConfiguration(BaseModel):
    """
    Конфигурация для Redis
    """

    model_config = SettingsConfigDict(env_prefix="FASTAPI__REDIS__")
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

    bot_token: str = ""  # Токен Telegram бота
    webhook_url: Optional[str] = None  # URL для вебхука
    webhook_path: str = "/webhook"  # Путь для вебхука
    use_webhook: bool = True  # Использовать ли вебхук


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
        return f"{self.backend.url}{self.backend.api_prefix}"


class SecurityConfig(BaseModel):
    """
    Настройки безопасности
    """

    model_config = SettingsConfigDict(env_prefix="AIOGRAM__SECURITY__")

    secret_key: str = ""  # Секретный ключ для подписи deep links
    allowed_origins: list[str] = ["*"]  # Разрешенные источники для CORS


class Settings(BaseSettings):
    """
    Основные настройки приложения
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    app: AppConfig = AppConfig()  # Основные настройки
    telegram: TelegramConfig = TelegramConfig()  # Настройки Telegram
    backend: BackendConfig = BackendConfig()  # Настройки бэкенда
    redis: RedisConfiguration = RedisConfiguration()  # Настройки Redis
    security: SecurityConfig = SecurityConfig()  # Настройки безопасности


settings = Settings()
