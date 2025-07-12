from sqladmin import ModelView
from models.ban import ManualBan


class ManualBanAdmin(ModelView, model=ManualBan):
    """Админ-панель для модели ManualBan"""

    # Основные настройки
    name = "Ручной бан"
    name_plural = "Ручные баны"
    icon = "fa-solid fa-ban"
    category = "Пользователи"
    category_icon = "fa-solid fa-users"

    # Права доступа
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True

    # Отображение в таблице
    column_list = ["id", "telegram_id", "reason", "banned_by", "until", "is_active"]

    column_labels = {
        "id": "Идентификатор",
        "telegram_id": "ID пользователя",
        "reason": "Причина",
        "banned_by": "Забанил",
        "until": "До",
        "is_active": "Активен",
        "unbanned_at": "Дата и время разблокировки",
        "unbanned_by": "ID администратора, снявшего бан",
        "unban_reason": "Причина разблокировки",
        "violation_category": "Категория нарушения",
        "warnings_count": "Количество предупреждений до бана",
        "ip_address": "IP адрес пользователя при бане",
        "created_at": "Создана запись",
        "updated_at": "Обновлена запись",
    }

    # Поиск и сортировка
    column_searchable_list = ["telegram_id", "reason"]
    column_sortable_list = ["id", "telegram_id", "until", "is_active"]
    column_default_sort = [("id", True)]

    # Пагинация
    page_size_options = [10, 25, 50, 100, 500]

    # Детальное отображение
    column_details_list = [
        "id",
        "telegram_id",
        "reason",
        "banned_by",
        "until",
        "is_active",
        "unbanned_at",
        "unbanned_by",
        "unban_reason",
        "violation_category",
        "warnings_count",
        "ip_address",
        "banned_user",
        "admin_who_banned",
        "admin_who_unbanned",
        "created_at",
        "updated_at",
    ]

    # Форма редактирования
    form_columns = [
        "telegram_id",
        "reason",
        "banned_by",
        "until",
        "is_active",
        "violation_category",
        "warnings_count",
        "ip_address",
    ]

    # AJAX связи
    form_ajax_refs = {
        "banned_user": {
            "fields": ("telegram_id", "username"),
            "order_by": "telegram_id",
        },
        "admin_who_banned": {
            "fields": ("telegram_id", "username"),
            "order_by": "telegram_id",
        },
        "admin_who_unbanned": {
            "fields": ("telegram_id", "username"),
            "order_by": "telegram_id",
        },
    }

    # Дополнительные настройки
    save_as = False

    # ----------- Плейсхолдер строки поиска -----------
    def search_placeholder(self) -> str:
        """Текст-индикатор, который отображается в поле поиска"""
        return "Поиск по ID или причине"
