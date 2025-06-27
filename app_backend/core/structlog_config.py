import logging
import sys
from typing import Any

import structlog
from structlog import BoundLogger
from structlog.processors import (CallsiteParameter, CallsiteParameterAdder,
                                  TimeStamper, add_log_level)
from structlog.stdlib import LoggerFactory, add_logger_name

from .config import settings

# # Задаем директорию проекта
# BASE_DIR = Path(__file__).resolve().parent.parent
# # Задаем директорию для хранения лог файлов
# log_dir = BASE_DIR / "logs"
# # Создаем директорию, если она не существует. parents=True создает промежуточные директории
# try:
#     Path(log_dir).mkdir(parents=True, exist_ok=True)
#     print(f"✅ Директория {log_dir} успешно создана или уже существует.")
# except Exception as e:
#     print(f"❌ Ошибка при создании директории {log_dir}: {e}")  # noqa
#
# # Путь к лог файлу
# LOG_PATH = log_dir / settings.structlog.filename

SHARED_PROCESSORS: list[Any] = [
    structlog.contextvars.merge_contextvars,  # 🔗 request-scope ctx
    add_logger_name,  # 📛 имя логгера
    add_log_level,  # 🏷️ level=info|…
    TimeStamper(fmt="iso", utc=True, key="ts"),  # ⏰ ISO UTC
    CallsiteParameterAdder(  # 🏠 файл/функция/строка
        {
            CallsiteParameter.FILENAME,
            CallsiteParameter.MODULE,
            CallsiteParameter.PATHNAME,
            CallsiteParameter.FUNC_NAME,
            CallsiteParameter.LINENO,
            CallsiteParameter.PROCESS,
            CallsiteParameter.PROCESS_NAME,
            CallsiteParameter.THREAD,
            CallsiteParameter.THREAD_NAME,
        }
    ),
]


def configure_logging() -> None:
    """Конфигурация structlog"""
    # Стандартная библиотека → stdout (Promtail подхватит)
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=settings.structlog.level,
    )

    # structlog → stdout.  WriteLoggerFactory пишет атомарно,
    # поэтому строки двух воркеров не перемешиваются.
    structlog.configure(
        processors=SHARED_PROCESSORS
        + [
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(ensure_ascii=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(settings.structlog.level),
        logger_factory=LoggerFactory(),  # ← атомарно
        cache_logger_on_first_use=False,  # безопаснее после fork
    )


configure_logging()  # ✅ автозапуск
log: BoundLogger = structlog.get_logger()  # 🎯 экспорт
