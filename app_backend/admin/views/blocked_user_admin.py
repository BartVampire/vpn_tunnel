from sqladmin import ModelView

from models import BlockedUser


class BlockedUserAdmin(ModelView, model=BlockedUser):
    """Админ-панель для модели BlockedUser"""

    # Основные настройки
    name = "Заблокировавший бота"
    name_plural = "Заблокировавшие бота"
    icon = "fa-solid fa-user-slash"
    category = "Пользователи"
    category_icon = "fa-solid fa-users"

    # Права доступа
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True

    # Отображение в таблице
    column_list = ["id", "telegram_id", "blocked_at", "is_blocked", "block_count"]

    column_labels = {
        "id": "Идентификатор",
        "telegram_id": "ID пользователя, заблокировавшего бота",
        "blocked_at": "Дата и время блокировки бота",
        "is_blocked": "Заблокирован ли бот в данный момент",
        "unblocked_at": "Дата и время разблокировки бота",
        "block_count": "Количество блокировок бота",
        "last_activity_before_block": "Последняя активность перед блокировкой",
    }

    # Поиск и сортировка
    column_searchable_list = ["telegram_id"]
    column_sortable_list = ["id", "telegram_id", "blocked_at", "is_blocked"]
    column_default_sort = [("id", True)]

    # Пагинация
    page_size_options = [10, 25, 50, 100]

    # Детальное отображение
    column_details_list = [
        "id",
        "telegram_id",
        "blocked_at",
        "is_blocked",
        "unblocked_at",
        "block_count",
        "last_activity_before_block",
        "user",
    ]

    # Форма редактирования
    form_columns = [
        "telegram_id",
        "blocked_at",
        "is_blocked",
        "block_count",
        "last_activity_before_block",
    ]

    # AJAX связи
    form_ajax_refs = {
        "user": {
            "fields": ("telegram_id", "username"),
            "order_by": "telegram_id",
        }
    }

    # Дополнительные настройки
    save_as = False

    # ----------- Плейсхолдер строки поиска -----------
    def search_placeholder(self) -> str:
        """Текст-индикатор, который отображается в поле поиска"""
        return "Поиск по ID пользователя"
