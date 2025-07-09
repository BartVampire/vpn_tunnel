from sqladmin import ModelView
from models import Key


class KeyAdmin(ModelView, model=Key):
    # Название модели в меню (единственное число)
    name = "Ключ"

    # Название модели во множественном числе
    name_plural = "Ключи"

    # CSS‑класс иконки FontAwesome для пункта меню
    icon = "fa-solid fa-key"

    # Категория (группа) в боковом меню
    category = "Ключи"

    # Иконка категории (SQLAdmin ≥ 0.21.0)
    category_icon = "fa-solid fa-key"

    # ----------- Права и поведение CRUD -----------

    # Можно ли создавать новые записи
    can_create = True
    # Можно ли редактировать существующие записи
    can_edit = True
    # Можно ли удалять записи
    can_delete = True
    # Можно ли просматривать детальную карточку
    can_view_details = True
    # Можно ли экспортировать список
    can_export = True

    # ----------- Настройки отображения списка -----------

    # Колонки, показываемые в списке (по умолчанию только PK)
    column_list = [
        "id",
        "telegram_id",
        "email",
        "alias",
        "expiry_time",
        "last_activity",
        "key_type",
        "server_id",
        "status",
        "is_frozen",
        "created_at",
        "updated_at",
    ]

    # Переименование колонок {Column|str: "Новая метка"}
    column_labels = {
        "id": "Идентификатор",
        "telegram_id": "ID пользователя в Telegram",
        "email": "Email для идентификации ключа",
        "alias": "Псевдоним ключа (пользовательское название)",
        "expiry_time": "Время истечения",
        "last_activity": "Последняя активность",
        "key": "Конфигурация ключа",
        "key_type": "Тип ключа",
        "server_id": "ID сервера",
        "remnawave_link": "Ссылка для Remnawave (если используется)",
        "tariff_id": "ID тарифа",
        "status": "Статус ключа",
        "is_frozen": "Флаг заморозки",
        "frozen_at": "Время заморозки (для расчета продления)",
        "notified": "Флаг уведомления об истечении",
        "notified_24h": "Флаг уведомления за 24 часа",
        "total_upload": "Общий объем загруженных данных (байты)",
        "total_download": "Общий объем скачанных данных (байты)",
        "key_metadata": "Дополнительные данные",
        "created_ip": "IP адрес при создании",
        "created_at": "Время создания",
        "updated_at": "Время обновления",
    }
    # Колонки, по которым можно искать
    column_searchable_list = ["telegram_id", "email", "alias"]
    # Колонки, по которым разрешена сортировка
    column_sortable_list = [
        "id",
        "telegram_id",
        "expiry_time",
        "last_activity",
        "status",
        "created_at",
        "updated_at",
    ]
    # Сортировка по умолчанию (Column|str или (Column, bool_desc))
    column_default_sort = [("id", True)]

    # ----------- Пагинация -----------

    # Доступные варианты размера страницы
    page_size_options = [10, 25, 50, 100, 1000]

    # ----------- Детальная страница -----------

    # Колонки, показываемые в деталях
    column_details_list = [
        "id",
        "telegram_id",
        "email",
        "alias",
        "expiry_time",
        "last_activity",
        "key",
        "key_type",
        "server_id",
        "remnawave_link",
        "tariff_id",
        "status",
        "is_frozen",
        "frozen_at",
        "notified",
        "notified_24h",
        "total_upload",
        "total_download",
        "key_metadata",
        "created_ip",
        "created_at",
        "updated_at",
    ]

    # ----------- Экспорт -----------

    # Колонки, включённые в экспорт
    column_export_list = [
        "id",
        "telegram_id",
        "email",
        "alias",
        "expiry_time",
        "last_activity",
        "key_type",
        "server_id",
        "status",
        "is_frozen",
        "created_at",
        "updated_at",
    ]

    # Форматы экспорта
    export_types = ["csv", "json"]
    # Лимит строк экспорта (0 = без лимита)
    export_max_rows = 0

    # ----------- Кнопка «Сохранить как новый» -----------

    save_as = False
    save_as_continue = True

    # ----------- Плейсхолдер строки поиска -----------

    def search_placeholder(self) -> str:
        """Текст-индикатор, который отображается в поле поиска"""
        return "Поиск по ключам"
