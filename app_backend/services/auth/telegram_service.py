import hashlib
import hmac
import json
import time
from typing import Dict, Optional
from urllib.parse import parse_qs, unquote

from fastapi import HTTPException, status

from core import log as logger
from core import settings


class TelegramAuthService:
    """
    Сервис для проверки аутентификации Telegram
    """

    def __init__(self, bot_token: str = None):
        """
        Инициализация сервиса

        :param bot_token: Токен бота для проверки подписи
        """
        self.bot_token = bot_token or settings.telegram.bot_token
        self.auth_date_threshold = 86400  # 24 часа

    def verify_telegram_webapp_data(self, init_data: str) -> Dict[str, any]:
        """
        Проверка подписи данных от Telegram Web App

        :param init_data: Строка с данными от Telegram
        :return: Распарсенные и проверенные данные
        :raises: HTTPException если подпись невалидна
        """
        try:
            # Парсим данные
            parsed_data = parse_qs(init_data)

            # Проверяем наличие обязательных полей
            if "hash" not in parsed_data:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Отсутствует hash в данных",
                )

            # Извлекаем hash
            received_hash = parsed_data["hash"][0]

            # Проверяем auth_date
            auth_date = parsed_data.get("auth_date", ["0"])[0]
            if not auth_date or not auth_date.isdigit():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, detail="Неверный auth_date"
                )

            # Проверяем срок действия
            auth_timestamp = int(auth_date)
            current_timestamp = int(time.time())

            if current_timestamp - auth_timestamp > self.auth_date_threshold:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Данные аутентификации устарели",
                )

            # Создаем data-check-string
            data_check_string = "\n".join(
                f"{k}={unquote(v[0])}"
                for k, v in sorted(parsed_data.items())
                if k != "hash"
            )

            # Создаем secret key
            secret_key = hmac.new(
                b"WebAppData", self.bot_token.encode(), hashlib.sha256
            ).digest()

            # Вычисляем hash
            calculated_hash = hmac.new(
                secret_key, data_check_string.encode(), hashlib.sha256
            ).hexdigest()

            # Сравниваем хеши
            if not hmac.compare_digest(calculated_hash, received_hash):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Невалидная подпись данных",
                )

            # Парсим user данные
            user_data = {}
            if "user" in parsed_data:
                try:
                    user_data = json.loads(unquote(parsed_data["user"][0]))
                except json.JSONDecodeError:
                    logger.error("Ошибка парсинга user данных")

            # Возвращаем проверенные данные
            return {
                "auth_date": auth_timestamp,
                "user": user_data,
                "query_id": parsed_data.get("query_id", [None])[0],
                "start_param": parsed_data.get("start_param", [None])[0],
                "raw_data": {k: v[0] for k, v in parsed_data.items() if k != "hash"},
            }

        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Ошибка при проверке Telegram данных", exc_info=exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Ошибка проверки данных"
            )

    def verify_login_widget_data(self, auth_data: Dict[str, str]) -> Dict[str, any]:
        """
        Проверка данных от Telegram Login Widget

        :param auth_data: Словарь с данными авторизации
        :return: Проверенные данные
        :raises: HTTPException если подпись невалидна
        """
        try:
            # Проверяем наличие обязательных полей
            required_fields = ["id", "auth_date", "hash"]
            for field in required_fields:
                if field not in auth_data:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Отсутствует обязательное поле: {field}",
                    )

            # Извлекаем hash
            received_hash = auth_data.pop("hash")

            # Проверяем срок действия
            auth_timestamp = int(auth_data["auth_date"])
            current_timestamp = int(time.time())

            if current_timestamp - auth_timestamp > self.auth_date_threshold:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Данные аутентификации устарели",
                )

            # Создаем data-check-string
            data_check_string = "\n".join(
                f"{k}={v}" for k, v in sorted(auth_data.items())
            )

            # Вычисляем hash используя токен бота как ключ
            secret_key = hashlib.sha256(self.bot_token.encode()).digest()
            calculated_hash = hmac.new(
                secret_key, data_check_string.encode(), hashlib.sha256
            ).hexdigest()

            # Сравниваем хеши
            if not hmac.compare_digest(calculated_hash, received_hash):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Невалидная подпись данных",
                )

            # Возвращаем проверенные данные
            return {
                "telegram_id": int(auth_data["id"]),
                "first_name": auth_data.get("first_name"),
                "last_name": auth_data.get("last_name"),
                "username": auth_data.get("username"),
                "photo_url": auth_data.get("photo_url"),
                "auth_date": auth_timestamp,
            }

        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Ошибка при проверке данных Login Widget", exc_info=exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Ошибка проверки данных"
            )

    def generate_deep_link(
        self, start_param: str, base_url: Optional[str] = None
    ) -> str:
        """
        Генерация deep link для авторизации

        :param start_param: Параметр для передачи в бота
        :param base_url: Базовый URL Web App
        :return: Deep link URL
        """
        bot_username = settings.telegram.bot_username

        if base_url:
            # Web App link
            return f"https://t.me/{bot_username}?startapp={start_param}"
        else:
            # Обычный deep link
            return f"https://t.me/{bot_username}?start={start_param}"


# Глобальный экземпляр сервиса
telegram_auth_service = TelegramAuthService()
