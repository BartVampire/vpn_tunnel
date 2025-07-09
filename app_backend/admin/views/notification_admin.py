from sqladmin import ModelView

from models import Notification


class NotificationAdmin(ModelView, model=Notification):
    """Админ-панель для модели Notification"""

    # Основные настройки
    name = "Уведомление"
    name_plural = "Уведомления"
    icon = "fa-solid fa-bell"
    category = "Пользователи"
    category_icon = "fa-solid fa-users"

    # Права доступа
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True

    # Отображение в таблице
    column_list = [
        "id",
        "telegram_id",
        "notification_type",
        "last_notification_time",
        "notification_count",
        "is_active",
    ]

    column_labels = {
        "id": "Идентификатор",
        "telegram_id": "ID пользователя в Telegram",
        "notification_type": "Тип уведомления (например, сообщение, напоминание и т.д.)",
        "last_notification_time": "Время последнего отправленного уведомления",
        "notification_count": "Количество отправленных уведомлений",
        "last_delivery_success": "Флаг, указывающий на успешность последней доставки уведомления",
        "next_notification_time": "Время следующего запланированного уведомления",
        "is_active": "Флаг активности уведомлений (активно/неактивно)",
        "frequency_hours": "Частота отправки уведомлений в часах",
        "notification_data": "Данные уведомления (например, текст, параметры и т.д.)",
        "language": "Язык уведомлений (например, русский, английский и т.д.)",
        "delivery_channel": "Канал доставки уведомлений (например, Telegram, Email и т.д.)",
        "error_count": "Количество ошибок при отправке уведомлений",
        "last_error_message": "Сообщение об ошибке при последней попытке отправки уведомления",
    }

    # Поиск и сортировка
    column_searchable_list = ["telegram_id", "notification_type"]
    column_sortable_list = [
        "id",
        "telegram_id",
        "notification_type",
        "last_notification_time",
    ]
    column_default_sort = [("id", True)]

    # Пагинация
    page_size_options = [10, 25, 50, 100, 500]

    # Детальное отображение
    column_details_list = [
        "telegram_id",
        "notification_type",
        "last_notification_time",
        "notification_count",
        "last_delivery_success",
        "next_notification_time",
        "is_active",
        "frequency_hours",
        "notification_data",
        "language",
        "delivery_channel",
        "error_count",
        "last_error_message",
    ]

    # Экспорт
    column_export_list = [
        "id",
        "telegram_id",
        "notification_type",
        "last_notification_time",
        "notification_count",
        "is_active",
    ]

    # Форма редактирования
    form_columns = [
        "telegram_id",
        "notification_type",
        "is_active",
        "frequency_hours",
        "language",
        "delivery_channel",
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
        return "Поиск по уведомлениям"
