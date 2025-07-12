from sqladmin import ModelView

from models.gift import Gift


class GiftAdmin(ModelView, model=Gift):
    """Админ-панель для модели Gift"""

    # Основные настройки
    name = "Подарок"
    name_plural = "Подарки"
    icon = "fa-solid fa-gift"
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
        "gift_id",
        "sender_tg_id",
        "recipient_tg_id",
        "selected_months",
        "expiry_time",
        "is_used",
        "created_at",
        "updated_at",
    ]

    column_labels = {
        "id": "Идентификатор",
        "gift_id": "Уникальный идентификатор подарка",
        "sender_tg_id": "ID отправителя в Telegram",
        "recipient_tg_id": "ID получателя в Telegram (NULL пока не активирован)",
        "selected_months": "Количество месяцев подписки",
        "expiry_time": "Срок действия подарочной ссылки",
        "gift_link": "Уникальная ссылка на подарок",
        "is_used": "Использован ли подарок",
        "used_at": "Дата и время активации подарка",
        "tariff_id": "ID тарифа (опционально)",
        "amount": "Стоимость подарка",
        "promo_code": "Использованный промокод",
        "gift_metadata": "Дополнительные данные в JSON",
        "created_at": "Дата и время создания",
        "updated_at": "Дата и время последнего обновления",
    }

    # Поиск и сортировка
    column_searchable_list = ["gift_id", "sender_tg_id", "recipient_tg_id"]
    column_sortable_list = ["id", "gift_id", "expiry_time", "is_used"]
    column_default_sort = [("id", True)]

    # Пагинация
    page_size_options = [10, 25, 50, 100, 200]

    # Детальное отображение
    column_details_list = [
        "id",
        "gift_id",
        "sender_tg_id",
        "recipient_tg_id",
        "selected_months",
        "expiry_time",
        "gift_link",
        "is_used",
        "used_at",
        "tariff_id",
        "amount",
        "promo_code",
        "gift_metadata",
        "sender",
        "recipient",
        "tariff",
        "created_at",
        "updated_at",
    ]

    # Форма редактирования
    form_columns = [
        "gift_id",
        "sender_tg_id",
        "recipient_tg_id",
        "selected_months",
        "expiry_time",
        "gift_link",
        "is_used",
        "tariff_id",
        "amount",
        "promo_code",
        "gift_metadata",
    ]

    # AJAX связи
    form_ajax_refs = {
        "sender": {
            "fields": ("telegram_id", "username"),
            "order_by": "telegram_id",
        },
        "recipient": {
            "fields": ("telegram_id", "username"),
            "order_by": "telegram_id",
        },
        "tariff": {
            "fields": ("id", "name"),
            "order_by": "id",
        },
    }

    # Дополнительные настройки
    save_as = False

    # ----------- Плейсхолдер строки поиска -----------
    def search_placeholder(self) -> str:
        """Текст-индикатор, который отображается в поле поиска"""
        return "Поиск по ID подарка или пользователям"
