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
        User.trial,
        User.created_at,
    ]
    # Переименование колонок {Column|str: "Новая метка"}
    column_labels = {User.id: "ID", User.telegram_id: "ID в Телеграм"}
    # Колонки, по которым можно искать
    column_searchable_list = [User.id, User.telegram_id, User.username]
    # Колонки, по которым разрешена сортировка
    column_sortable_list = [User.id, User.created_at]
