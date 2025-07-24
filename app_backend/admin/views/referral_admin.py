from models import Referral
from sqladmin import ModelView


class ReferralAdmin(ModelView, model=Referral):
    """Админ-панель для модели Referral"""

    # Основные настройки
    name = "Реферальная связь"
    name_plural = "Реферальные связи"
    icon = "fa-solid fa-link"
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
        "referred_tg_id",
        "referrer_tg_id",
        "reward_issued",
        "level",
        "source",
        "referral_code",
        "created_at",
        "updated_at",
    ]

    column_labels = {
        "id": "Идентификатор",
        "referred_tg_id": "ID приглашенного",
        "referrer_tg_id": "ID пригласившего",
        "reward_issued": "Флаг, указывающий, была ли выдана награда",
        "reward_issued_at": "Дата и время, когда была выдана награда",
        "referrer_bonus": "Бонус, выданный рефереру",
        "level": "Уровень реферала в системе",
        "source": "Источник",
        "referral_code": "Реферальный код",
        "registration_ip": "IP-адрес, с которого зарегистрировался пользователь",
        "referral_metadata": "Дополнительные метаданные о реферале",
        "created_at": "Дата создания",
        "updated_at": "Дата обновления",
    }

    # Поиск и сортировка
    column_searchable_list = ["referred_tg_id", "referrer_tg_id", "referral_code"]
    column_sortable_list = ["id", "referred_tg_id", "referrer_tg_id", "level"]
    column_default_sort = [("id", True)]

    # Пагинация
    page_size_options = [10, 25, 50, 100, 500]

    # Детальное отображение
    column_details_list = [
        "referred_tg_id",
        "referrer_tg_id",
        "reward_issued",
        "reward_issued_at",
        "referrer_bonus",
        "level",
        "source",
        "referral_code",
        "registration_ip",
        "referral_metadata",
    ]

    # Экспорт
    column_export_list = [
        "id",
        "referred_tg_id",
        "referrer_tg_id",
        "reward_issued",
        "level",
        "source",
        "referral_code",
        "created_at",
        "updated_at",
    ]

    # Форма редактирования
    form_columns = [
        "referred_tg_id",
        "referrer_tg_id",
        "reward_issued",
        "referrer_bonus",
        "level",
        "source",
        "referral_code",
        "registration_ip",
    ]

    # AJAX связи
    form_ajax_refs = {
        "referred_user": {
            "fields": ("telegram_id", "username"),
            "order_by": "telegram_id",
        },
        "referrer_user": {
            "fields": ("telegram_id", "username"),
            "order_by": "telegram_id",
        },
    }

    # Дополнительные настройки
    save_as = False

    # ----------- Плейсхолдер строки поиска -----------

    def search_placeholder(self) -> str:
        """Текст-индикатор, который отображается в поле поиска"""
        return "Поиск по реферальным связям"
