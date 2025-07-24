from models import RefreshToken
from sqladmin import ModelView


class RefreshTokensAdminView(ModelView, model=RefreshToken):
    """
    Модель для администрирования refresh токенов в админке
    """

    # Название модели в меню (единственное число)
    name = "Refresh Token"
    # Название модели во множественном числе
    name_plural = "Refresh Tokens"
    # CSS‑класс иконки FontAwesome для пункта меню
    icon = "fa-solid fa-key"
    # Категория (группа) в боковом меню
    category = "Пользователи"
    # Иконка категории (SQLAdmin ≥ 0.21.0)
    category_icon = "fa-solid fa-users"

    # Можно ли создавать новые записи
    can_create = False
    # Можно ли редактировать существующие записи
    can_edit = False
    # Можно ли удалять записи
    can_delete = True
    # Можно ли просматривать детальную карточку
    can_view_details = True
    # Можно ли экспортировать список
    can_export = True

    # Колонки, показываемые в списке
    column_list = [
        RefreshToken.id,
        RefreshToken.telegram_id,
        "user.username",
        RefreshToken.expires_at,
        RefreshToken.last_used_at,
    ]

    # Переименование колонок
    column_labels = {
        "id": "ID",
        "telegram_id": "Telegram ID",
        "user.username": "Пользователь",
        "expires_at": "Истекает",
        "last_used_at": "Последнее использование",
        "token": "Токен",
        "device_fingerprint": "Отпечаток устройства",
        "ip_address": "IP адрес",
        "user_agent": "User Agent",
        "user": "Пользователь",
    }

    # Колонки, по которым можно искать
    column_searchable_list = [
        RefreshToken.telegram_id,
        "user.username",
    ]

    # Колонки, по которым разрешена сортировка
    column_sortable_list = [
        RefreshToken.id,
        RefreshToken.expires_at,
        RefreshToken.last_used_at,
    ]

    # Сортировка по умолчанию
    column_default_sort = [("id", True)]

    # Колонки, показываемые в деталях
    column_details_list = [
        "id",
        "telegram_id",
        "token",
        "device_fingerprint",
        "ip_address",
        "user_agent",
        "expires_at",
        "last_used_at",
        "user",
    ]

    # Типы экспорта
    export_types = ["csv", "json"]

    # ----------- Плейсхолдер строки поиска -----------
    def search_placeholder(self) -> str:
        """Текст-индикатор, который отображается в поле поиска"""
        return "Поиск по refresh токенам"
