from models import CouponUsage
from sqladmin import ModelView


class CouponUsageAdmin(ModelView, model=CouponUsage):
    # Название модели в меню (единственное число)
    name = "Использование купона"

    # Название модели во множественном числе
    name_plural = "Использования купонов"

    # CSS‑класс иконки FontAwesome для пункта меню
    icon = "fa-solid fa-ticket"

    # Категория (группа) в боковом меню
    category = "Купоны"

    # Иконка категории (SQLAdmin ≥ 0.21.0)
    category_icon = "fa-solid fa-ticket"

    # ----------- Права и поведение CRUD -----------

    # Можно ли создавать новые записи
    can_create = False  # Обычно не создаются вручную
    # Можно ли редактировать существующие записи
    can_edit = False  # Редактирование может быть нежелательным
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
        "coupon_id",
        "user_id",
        "used_at",
        "payment_id",
        "discount_amount",
        "original_amount",
        "tariff_id",
        "created_at",
        "updated_at",
    ]

    # Переименование колонок {Column|str: "Новая метка"}
    column_labels = {
        "id": "Идентификатор",
        "coupon_id": "ID купона, который был использован",
        "user_id": "ID пользователя, который использовал купон",
        "used_at": "Время использования купона",
        "payment_id": "ID связанного платежа (если применимо)",
        "discount_amount": "Примененная скидка при использовании купона",
        "original_amount": "Оригинальная сумма до применения скидки",
        "tariff_id": "ID тарифа, к которому относится использование купона",
        "coupon_usage_metadata": "Дополнительные данные о использовании купона",
        "ip_address": "IP адрес пользователя при использовании купона",
        "coupon": "Связь с моделью купона",
        "created_at": "Время создания",
        "updated_at": "Время обновления",
    }
    # Колонки, по которым можно искать
    column_searchable_list = ["coupon_id", "user_id"]
    # Колонки, по которым разрешена сортировка
    column_sortable_list = ["id", "used_at", "discount_amount", "created_at"]
    # Сортировка по умолчанию (Column|str или (Column, bool_desc))
    column_default_sort = [("id", True)]

    # ----------- Пагинация -----------

    # Доступные варианты размера страницы
    page_size_options = [10, 25, 50, 100, 250, 500]

    # ----------- Детальная страница -----------

    # Колонки, показываемые в деталях
    column_details_list = [
        "id",
        "coupon_id",
        "user_id",
        "used_at",
        "payment_id",
        "discount_amount",
        "original_amount",
        "tariff_id",
        "coupon_usage_metadata",
        "ip_address",
        "created_at",
        "updated_at",
    ]
    # ----------- Экспорт -----------

    # Колонки, включённые в экспорт
    column_export_list = [
        "id",
        "coupon_id",
        "user_id",
        "used_at",
        "payment_id",
        "discount_amount",
        "original_amount",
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
        return "Поиск по использованиям купонов"
