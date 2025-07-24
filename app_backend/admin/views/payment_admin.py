from models import Payment
from sqladmin import ModelView


class PaymentAdmin(ModelView, model=Payment):
    # Название модели в меню (единственное число)
    name = "Платеж"

    # Название модели во множественном числе
    name_plural = "Платежи"

    # CSS‑класс иконки FontAwesome для пункта меню
    icon = "fa-solid fa-credit-card"

    # Категория (группа) в боковом меню
    category = "Финансы"

    # Иконка категории (SQLAdmin ≥ 0.21.0)
    category_icon = "fa-solid fa-money-bill"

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
        "amount",
        "currency",
        "payment_system",
        "status",
        "external_payment_id",
        "tariff_id",
        "created_at",
        "updated_at",
    ]

    # Переименование колонок {Column|str: "Новая метка"}
    column_labels = {
        "id": "Идентификатор",
        "telegram_id": "ID пользователя в Telegram",
        "amount": "Сумма платежа",
        "currency": "Валюта платежа (по умолчанию RUB)",
        "payment_system": "Платежная система",
        "status": "Статус платежа",
        "external_payment_id": "ID платежа во внешней системе",
        "tariff_id": "ID тарифа (если платеж за тариф)",
        "description": "Описание платежа",
        "payment_metadata": "Метаданные платежа (дополнительная информация в JSON)",
        "ip_address": "IP адрес плательщика",
        "is_test": "Флаг тестового платежа",
        "created_at": "Дата создания",
        "updated_at": "Дата обновления",
    }
    # Колонки, по которым можно искать
    column_searchable_list = ["telegram_id", "external_payment_id"]
    # Колонки, по которым разрешена сортировка
    column_sortable_list = ["id", "created_at", "telegram_id", "amount", "status"]
    # Сортировка по умолчанию (Column|str или (Column, bool_desc))
    column_default_sort = [("created_at", True)]

    # ----------- Пагинация -----------
    # Доступные варианты размера страницы
    page_size_options = [10, 25, 50, 100, 1000]

    # ----------- Детальная страница -----------

    # Колонки, показываемые в деталях
    column_details_list = [
        "id",
        "telegram_id",
        "amount",
        "currency",
        "payment_system",
        "status",
        "external_payment_id",
        "tariff_id",
        "description",
        "payment_metadata",
        "ip_address",
        "is_test",
        "created_at",
        "updated_at",
    ]

    # ----------- Экспорт -----------

    # Колонки, включённые в экспорт
    column_export_list = [
        "id",
        "telegram_id",
        "amount",
        "currency",
        "payment_system",
        "status",
        "external_payment_id",
        "tariff_id",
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
        return "Поиск по платежам"
