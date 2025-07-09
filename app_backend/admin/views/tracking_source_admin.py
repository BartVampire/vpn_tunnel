from sqladmin import ModelView
from models.tracking_source import TrackingSource


class TrackingSourceAdmin(ModelView, model=TrackingSource):
    # Название модели в меню (единственное число)
    name = "Источник трафика"

    # Название модели во множественном числе
    name_plural = "Источники трафика"

    # CSS‑класс иконки FontAwesome для пункта меню
    icon = "fa-solid fa-chart-line"

    # Категория (группа) в боковом меню
    category = "Трафик"

    # Иконка категории (SQLAdmin ≥ 0.21.0)
    category_icon = "fa-solid fa-chart-bar"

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
        "code",
        "source_type",
        "description",
        "created_by",
        "is_active",
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "created_at",
        "updated_at",
    ]
    # Переименование колонок {Column|str: "Новая метка"}
    column_labels = {
        "id": "ID",
        "name": "Название",
        "code": "Код",
        "source_type": "Тип источника",
        "created_by": "Создатель",
        "is_active": "Активен",
        "description": "Описание",
        "utm_source": "UTM Source",
        "utm_medium": "UTM Medium",
        "utm_campaign": "UTM Campaign",
        "created_at": "Дата создания",
        "updated_at": "Дата обновления",
    }
    # Колонки, по которым можно искать
    column_searchable_list = ["name", "code"]
    # Колонки, по которым разрешена сортировка
    column_sortable_list = [
        "id",
        "name",
        "code",
        "source_type",
        "created_at",
        "updated_at",
    ]
    # Сортировка по умолчанию (Column|str или (Column, bool_desc))
    column_default_sort = [("id", True)]

    # ----------- Пагинация -----------

    # Доступные варианты размера страницы
    page_size_options = [10, 25, 50, 100]

    # ----------- Детальная страница -----------

    # Колонки, показываемые в деталях
    column_details_list = [
        "name",
        "code",
        "source_type",
        "created_by",
        "description",
        "is_active",
        "utm_source",
        "utm_medium",
        "utm_campaign",
    ]

    # ----------- Экспорт -----------
    # Форматы экспорта
    export_types = ["csv", "json"]

    # ----------- Плейсхолдер строки поиска -----------

    def search_placeholder(self) -> str:
        """Текст-индикатор, который отображается в поле поиска"""
        return "Поиск по источникам трафика"
