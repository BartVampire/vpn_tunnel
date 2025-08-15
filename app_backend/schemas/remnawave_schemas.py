from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field


class RemnawaveClientConfig(BaseModel):
    """Конфигурация опций для выдачи учётной записи Remnawave VPN."""

    email: str = Field(
        ...,
        description="Контактный адрес электронной почты, уникально идентифицирующий клиента.",
    )
    protocol: str = Field(
        default="vless",
        description="Сетевой протокол, который клиент будет использовать при подключении (например, «vless» или «vmess»).",
    )
    enable: bool = Field(
        default=True, description="Флаг, указывающий, активна ли учётная запись."
    )
    flow: str = Field(
        default="xtls-rprx-vision",
        description="Профиль XTLS‑flow (например, «xtls-rprx-vision» для Vision‑режима).",
    )
    limit_ip: int = Field(
        default=2,
        description="Максимальное количество уникальных IP‑адресов, которые могут подключаться одновременно.",
    )
    total_gb: int = Field(
        default=0,
        description="Месячный лимит трафика в гигабайтах; **0** означает безлимит.",
    )
    expiry_time: int = Field(
        ...,
        description="Unix‑метка времени (миллисекунды), когда учётная запись истекает.",
    )
    telegram_id: Optional[int] = Field(
        default=None,
        description="Необязательный Telegram‑ID для отправки уведомлений пользователю.",
    )
    subscription_id: Optional[int] = Field(
        default=None,
        description="Необязательный идентификатор записи подписки или биллинга.",
    )


class RemnawaveClient(BaseModel):
    """Текущее состояние клиента, которое возвращает API управления Remnawave."""

    id: str = Field(
        ..., description="Уникальный UUID, присвоенный сервером этой учётной записи."
    )
    email: str = Field(
        ...,
        description="Адрес электронной почты клиента (дублирует значение из конфигурации).",
    )
    enable: bool = Field(
        ..., description="True — учётная запись активна, False — заблокирована."
    )
    expiry_time: int = Field(
        ..., description="Unix‑метка (мс), до которой учётная запись действительна."
    )
    total: int = Field(
        ..., description="Суммарный объём переданного трафика (в байтах)."
    )
    up: int = Field(..., description="Исходящий трафик клиента (в байтах).")
    down: int = Field(..., description="Входящий трафик клиента (в байтах).")
    flow: str = Field(..., description="Используемый профиль XTLS‑flow.")
    limit_ip: int = Field(
        ...,
        description="Максимальное число одновременных IP‑подключений для этого клиента.",
    )


class RemnawaveStats(BaseModel):
    """Сводная статистика работы сервера Remnawave."""

    cpu: float = Field(..., description="Текущая загрузка CPU в процентах.")
    memory: float = Field(
        ..., description="Использование оперативной памяти в процентах."
    )
    disk: float = Field(
        ..., description="Заполненность дисковой подсистемы в процентах."
    )
    uptime: int = Field(..., description="Время непрерывной работы сервера в секундах.")
    load: List[float] = Field(
        ..., description="Скользящая средняя нагрузки за 1, 5 и 15 минут."
    )
    tcp_count: int = Field(..., description="Количество активных TCP‑соединений.")
    udp_count: int = Field(..., description="Количество активных UDP‑соединений.")
    network_io: Dict[str, Any] = Field(
        ...,
        description="Подробная статистика сетевого ввода‑вывода (байты, пакеты и т. д.).",
    )
