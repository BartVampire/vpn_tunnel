from sqladmin import ModelView

from models import User


class UsersAdminView(ModelView, model=User):
    """
    Модель для администрирования пользователей в админке
    """

    # Название модели в меню (единственное число)
    name = "Пользователь"
    # Название модели во множественном числе
    name_plural = "Пользователи"
    # CSS‑класс иконки FontAwesome для пункта меню
    icon = "fa-solid fa-user"
    # Категория (группа) в боковом меню
    category = "Пользователи"
    # Иконка категории (SQLAdmin ≥ 0.21.0)
    category_icon = "fa-solid fa-users"

    # Можно ли создавать новые записи
    can_create = True
    # Можно ли редактировать существующие записи
    can_edit = True
    # Можно ли удалять записи
    can_delete = False
    # Можно ли просматривать детальную карточку
    can_view_details = True
    # Можно ли экспортировать список
    can_export = True

    # Колонки, показываемые в списке (по умолчанию только PK)
    column_list = [
        User.id,
        User.telegram_id,
        User.username,
        User.balance,
        User.first_name,
        User.last_name,
        User.trial,
        User.is_bot,
        User.phone_number,
        User.language_code,
        User.last_activity_at,
        User.is_moderator,
        User.is_deleted,
        User.created_at,
    ]
    # Переименование колонок {Column|str: "Новая метка"}
    column_labels = {
        "id": "ID",
        "telegram_id": "Telegram ID",
        "username": "Имя пользователя",
        "first_name": "Имя",
        "last_name": "Фамилия",
        "is_superuser": "Админ",
        "is_moderator": "Модератор",
        "balance": "Баланс",
        "trial": "Пробные дни",
        "last_activity_at": "Последняя активность",
        "is_bot": "Бот",
        "phone_number": "Номер телефона",
        "language_code": "Язык",
        "is_deleted": "Удалён",
        "created_at": "Дата создания",
        "updated_at": "Дата обновления",
    }
    # Колонки, по которым можно искать
    column_searchable_list = [
        User.id,
        User.telegram_id,
        User.username,
        User.first_name,
        User.last_name,
    ]
    # Колонки, по которым разрешена сортировка
    column_sortable_list = [
        User.id,
        User.balance,
        User.created_at,
        User.last_activity_at,
    ]
    # Сортировка по умолчанию (Column|str или (Column, bool_desc))
    column_default_sort = [("id", True)]

    # Колонки, показываемые в деталях
    column_details_list = [
        "id",
        "uuid",
        "telegram_id",
        "username",
        "first_name",
        "last_name",
        "language_code",
        "is_bot",
        "is_superuser",
        "is_moderator",
        "balance",
        "trial",
        "phone_number",
        "last_activity_at",
        "total_spent",
        "source_code",
        "created_at",
        "updated_at",
    ]
    # Типы экспорта
    export_types = ["csv", "json"]

    # ----------- Плейсхолдер строки поиска -----------

    def search_placeholder(self) -> str:
        """Текст-индикатор, который отображается в поле поиска"""
        return "Поиск по пользователям"
