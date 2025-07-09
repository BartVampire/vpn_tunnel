from sqladmin import ModelView
from models import Tariff


class TariffAdmin(ModelView, model=Tariff):
    # Название модели в меню (единственное число)
    name = "Тариф"

    # Название модели во множественном числе
    name_plural = "Тарифы"

    # CSS‑класс иконки FontAwesome для пункта меню
    icon = "fa-solid fa-money-bill"

    # Категория (группа) в боковом меню
    category = "Тарифы"

    # Иконка категории (SQLAdmin ≥ 0.21.0)
    category_icon = "fa-solid fa-credit-card"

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
        "name",
        "group_code",
        "period",
        "duration_days",
        "price_rub",
        "prices",
        "traffic_limit",
        "device_limit",
        "speed_limit_mbps",
        "description",
        "features",
        "is_active",
        "is_visible",
        "is_trial",
        "sort_order",
        "discount_percent",
        "old_price_rub",
        "tariff_metadata",
        "created_at",
        "updated_at",
    ]

    # Переименование колонок {Column|str: "Новая метка"}
    column_labels = {
        "id": "Идентификатор",
        "name": "Название",
        "group_code": "Код группы",
        "period": "Период",
        "duration_days": "Количество дней",
        "price_rub": "Цена (руб.)",
        "prices": "Цены",
        "traffic_limit": "Лимит трафика",
        "device_limit": "Лимит устройств",
        "speed_limit_mbps": "Лимит скорости (Мбит/с)",
        "description": "Описание",
        "features": "Особенности",
        "is_active": "Активен",
        "is_visible": "Видим",
        "is_trial": "Пробный",
        "sort_order": "Порядок сортировки",
        "discount_percent": "Процент скидки",
        "old_price_rub": "Старая цена (руб.)",
        "tariff_metadata": "Метаданные тарифа",
        "created_at": "Дата создания",
        "updated_at": "Дата обновления",
    }
    # Колонки, по которым можно искать
    column_searchable_list = ["id", "name", "group_code"]
    # Колонки, по которым разрешена сортировка
    column_sortable_list = ["id", "name", "group_code", "price_rub", "sort_order"]
    # Сортировка по умолчанию (Column|str или (Column, bool_desc))
    column_default_sort = [("id", True)]
    # ----------- Пагинация -----------

    page_size_options = [10, 25, 50, 100]

    # ----------- Детальная страница -----------

    # Колонки, показываемые в деталях
    column_details_list = [
        "id",
        "name",
        "group_code",
        "period",
        "duration_days",
        "price_rub",
        "prices",
        "traffic_limit",
        "device_limit",
        "speed_limit_mbps",
        "description",
        "features",
        "is_active",
        "is_visible",
        "is_trial",
        "sort_order",
        "discount_percent",
        "old_price_rub",
        "tariff_metadata",
        "created_at",
        "updated_at",
    ]

    # ----------- Экспорт -----------

    # Колонки, включённые в экспорт
    column_export_list = [
        "name",
        "group_code",
        "period",
        "duration_days",
        "price_rub",
        "is_active",
        "is_visible",
        "is_trial",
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
        return "Поиск по тарифам"
