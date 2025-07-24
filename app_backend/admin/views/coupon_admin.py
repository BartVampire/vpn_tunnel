from models import Coupon
from sqladmin import ModelView


class CouponAdmin(ModelView, model=Coupon):
    # Название модели в меню (единственное число)
    name = "Купон"

    # Название модели во множественном числе
    name_plural = "Купоны"

    # CSS‑класс иконки FontAwesome для пункта меню
    icon = "fa-solid fa-ticket"

    # Категория (группа) в боковом меню
    category = "Купоны"

    # Иконка категории (SQLAdmin ≥ 0.21.0)
    category_icon = "fa-solid fa-ticket"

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
        "code",
        "coupon_type",
        "amount",
        "days",
        "usage_limit",
        "usage_count",
        "status",
        "is_used",
        "valid_from",
        "valid_until",
        "created_by",
        "created_at",
    ]

    # Переименование колонок {Column|str: "Новая метка"}
    column_labels = {
        "id": "Идентификатор",
        "code": "Уникальный код купона",
        "coupon_type": "Тип купона (фиксированная сумма, процент, кэшбэк и т.д.)",
        "amount": "Значение купона (сумма или процент)",
        "days": "Количество дней для продления (если применимо)",
        "usage_limit": "Общий лимит использований купона",
        "usage_count": "Количество использований купона",
        "usage_limit_per_user": "Лимит использований на одного пользователя",
        "status": "Статус купона (активен, истек, использован и т.д.)",
        "is_used": "Флаг полного использования купона",
        "valid_from": "Дата начала действия купона",
        "valid_until": "Дата окончания действия купона",
        "min_amount": "Минимальная сумма заказа для применения купона",
        "max_discount": "Максимальная скидка (для процентных купонов)",
        "allowed_tariff_ids": "Разрешенные тарифы (null = все)",
        "allowed_tariff_groups": "Разрешенные группы тарифов",
        "description": "Описание купона",
        "created_by": "ID создателя купона",
        "partner_id": "ID партнера (для партнерских купонов)",
        "partner_commission": "Комиссия партнера в процентах (для партнерских купонов)",
        "coupon_metadata": "Дополнительные данные о купоне",
        "is_public": "Флаг публичности купона (публичный или нет)",
        "usages": "Связи с использованием купона",
        "created_at": "Дата создания купона",
        "updated_at": "Дата обновления купона",
    }
    # Колонки, по которым можно искать
    column_searchable_list = ["code"]
    # Колонки, по которым разрешена сортировка
    column_sortable_list = [
        "id",
        "code",
        "coupon_type",
        "status",
        "valid_until",
        "created_at",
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
        "code",
        "coupon_type",
        "amount",
        "days",
        "usage_limit",
        "usage_count",
        "usage_limit_per_user",
        "status",
        "is_used",
        "valid_from",
        "valid_until",
        "min_amount",
        "max_discount",
        "allowed_tariff_ids",
        "allowed_tariff_groups",
        "description",
        "created_by",
        "partner_id",
        "partner_commission",
        "coupon_metadata",
        "is_public",
        "created_at",
        "updated_at",
    ]

    # ----------- Экспорт -----------

    # Колонки, включённые в экспорт
    column_export_list = [
        "id",
        "code",
        "coupon_type",
        "amount",
        "days",
        "usage_limit",
        "usage_count",
        "status",
        "is_used",
        "valid_from",
        "valid_until",
        "created_by",
        "created_at",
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
        return "Поиск по купонам"
