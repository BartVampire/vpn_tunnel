import os
from pathlib import Path

from pydantic import BaseModel, Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class RunConfiguration(BaseModel):
    """
    🚀 Конфигурация запуска приложения
    """

    model_config = SettingsConfigDict(env_prefix="FASTAPI__RUN__")
    host: str = "0.0.0.0"
    port: int = 8000
    app_name: str = "VPN Bot Backend"  # Название приложения
    debug: bool = False  # Режим отладки
    environment: str = "production"  # Окружение (production, development, testing)
    version: str = "1.0.0"  # Версия приложения


class MetricsConfig(BaseModel):
    """📊 Настройки Prometheus‑инструментатора"""

    model_config = SettingsConfigDict(env_prefix="FASTAPI__METRICS__")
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


class ApiPrefix(BaseModel):
    """
    🌐 Префикс для API
    """

    model_config = SettingsConfigDict(env_prefix="FASTAPI__API__")
    prefix: str = "/api"


class StructlogConfiguration(BaseModel):
    """
    📦 Конфигурация structlog
    """

    # Название переменных окружения
    model_config = SettingsConfigDict(env_prefix="FASTAPI__STRUCTLOG__")
    level: str = "INFO"  # Уровень логирования
    filename: str = "app.log"  # Имя лог-файла
    max_size: int = 10 * 1024 * 1024  # 10 MB
    backup_count: int = 10  # Количество бэкапов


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


class PasswordWord(BaseModel):
    """
    📦 Конфигурация пароля
    """

    model_config = SettingsConfigDict(env_prefix="FASTAPI__PASSWORD__")
    first_pepper: str = Field(default=os.getenv("fastapi__password__first_pepper"))
    second_pepper: str = Field(default=os.getenv("fastapi__password__second_pepper"))


class JWTConfig(BaseModel):
    """
    Настройки для JWT
    """

    model_config = SettingsConfigDict(env_prefix="FASTAPI__JWT__")

    algorithm: str = "RS256"  # Алгоритм подписи JWT
    public_key_path: Path = Path(
        BASE_DIR / "certs/jwt-public.pem"
    )  # Путь к публичному ключу
    private_key_path: Path = Path(
        BASE_DIR / "certs/jwt-private.pem"
    )  # Путь к приватному ключу
    access_token_expire_minutes: int = (
        4320  # Время жизни access токена в минутах (3 дня)
    )
    refresh_token_expire_days: int = 40  # Время жизни refresh токена в днях

    def load_jwt_keys(self) -> tuple[bytes, bytes]:
        """Загрузить JWT ключи из файлов"""
        with open(self.jwt.public_key_path, "rb") as f:
            public_key = f.read()
        with open(self.jwt.private_key_path, "rb") as f:
            private_key = f.read()
        return public_key, private_key


class DatabaseConfig(BaseModel):
    """
    📦 Конфигурация базы данных
    """

    model_config = SettingsConfigDict(env_prefix="FASTAPI__DB__")
    url: PostgresDsn = Field(default=os.getenv("FASTAPI__DB__URL"))
    echo: bool = False  # Логирование SQL-запросов в консоль
    echo_pool: bool = False  # Выводить логирование пула соединений
    pool_size: int = 50  # Размер количества соединений в пуле
    max_overflow: int = 10  # Количество превышения пула соединений

    naming_convention: dict[str, str] = {
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }  # Правила именования таблиц в БД


class MonitoringConfig(BaseModel):
    """
    📈 Настройки мониторинга / Sentry
    """

    model_config = SettingsConfigDict(env_prefix="FASTAPI__MONITORING__")

    # DSN проекта в Sentry (https://<PUBLIC_KEY>@sentry.io/<PROJECT_ID>)
    sentry_dsn: str | None = Field(default=os.getenv("FASTAPI__MONITORING__SENTRY_DSN"))

    # Доля транзакций для Performance Monitoring (0.0 – 1.0)
    sentry_traces_sample_rate: float = Field(default=1.0, ge=0.0, le=1.0)

    # Доля транзакций, которые будут профилироваться (0.0 – 1.0)
    sentry_profiles_sample_rate: float = Field(default=0.2, ge=0.0, le=1.0)


class TelegramConfig(BaseModel):
    """
    Настройки для Telegram бота
    """

    model_config = SettingsConfigDict(env_prefix="FASTAPI__TELEGRAM__")

    bot_token: str = "BOT_TOKEN"  # Токен бота
    bot_username: str = "BOT_USERNAME"  # Имя бота


class Settings(BaseSettings):
    """
    ⚙️ Настройки приложения
    """

    model_config = SettingsConfigDict(
        env_file=".env",  # Имя файла с переменными окружения
        case_sensitive=False,  # Разрешить любой регистр в именах полей модели
        env_nested_delimiter="__",  # Разделитель для вложенных переменных окружения
        env_prefix="FASTAPI__",  # Префикс для переменных окружения
        extra="allow",  # Разрешить дополнительные поля
    )
    run: RunConfiguration = RunConfiguration()  # Конфигурация запуска приложения
    api: ApiPrefix = ApiPrefix()  # Конфигурация префикса для API
    db: DatabaseConfig = DatabaseConfig()  # Конфигурация базы данной
    password: PasswordWord = PasswordWord()  # Конфигурация для пароля
    structlog: StructlogConfiguration = (
        StructlogConfiguration()
    )  # Конфигурация для structlog
    redis: RedisConfiguration = RedisConfiguration()  # Конфигурация для Redis
    jwt: JWTConfig = JWTConfig()  # Конфигурация для JWT
    monitoring: MonitoringConfig = MonitoringConfig()  # Конфигурация для мониторинга
    metrics: MetricsConfig = MetricsConfig()  # Конфигурация для метрик
    telegram: TelegramConfig = TelegramConfig()


settings = Settings()
