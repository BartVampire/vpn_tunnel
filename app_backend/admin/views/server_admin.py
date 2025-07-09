from sqladmin import ModelView
from models import Server


class ServerAdmin(ModelView, model=Server):
    # Название модели в меню (единственное число)
    name = "Сервер"

    # Название модели во множественном числе
    name_plural = "Серверы"

    # CSS‑класс иконки FontAwesome для пункта меню
    icon = "fa-solid fa-server"

    # Категория (группа) в боковом меню
    category = "Серверы"

    # Иконка категории (SQLAdmin ≥ 0.21.0)
    category_icon = "fa-solid fa-server"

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
        "cluster_name",
        "server_name",
        "status",
        "enabled",
        "region",
        "country_code",
        "city",
        "load_percent",
        "ping_ms",
        "speed_mbps",
        "created_at",
    ]

    # Переименование колонок {Column|str: "Новая метка"}
    column_labels = {
        "id": "Идентификатор",
        "cluster_name": "Название кластера (группа серверов)",
        "server_name": "Уникальное имя сервера",
        "api_url": "URL API панели управления",
        "subscription_url": "URL для генерации подписок",
        "inbound_id": "ID входящего подключения",
        "panel_type": "Тип панели управления",
        "max_keys": "Максимальное количество ключей",
        "active_keys_count": "Текущее количество активных ключей",
        "tariff_group": "Группа тарифов",
        "status": "Статус сервера",
        "enabled": "Включен ли сервер",
        "region": "Регион сервера",
        "country_code": "Код страны (ISO)",
        "city": "Город",
        "ip_address": "IP адрес сервера",
        "port": "Порт для подключения",
        "priority": "Приоритет (для балансировки)",
        "load_percent": "Загрузка сервера (0-100%)",
        "ping_ms": "Пинг до сервера (мс)",
        "speed_mbps": "Скорость сервера (Мбит/с)",
        "description": "Описание сервера",
        "server_metadata": "Метаданные (дополнительная конфигурация)",
        "api_credentials": "Учетные данные для API",
        "tags": "Теги сервера",
        "last_health_check": "Последняя проверка здоровья",
        "last_failure": "Время последнего сбоя",
        "failure_count": "Счетчик сбоев",
        "supported_protocols": "Поддерживаемые протоколы",
        "is_premium": "Флаг премиум сервера",
        "min_user_level": "Минимальный уровень пользователя",
        "created_at": "Дата создания",
        "updated_at": "Дата обновления",
    }
    # Колонки, по которым можно искать
    column_searchable_list = ["cluster_name", "server_name", "city"]
    # Колонки, по которым разрешена сортировка
    column_sortable_list = [
        "id",
        "cluster_name",
        "server_name",
        "status",
        "load_percent",
        "ping_ms",
    ]
    # Сортировка по умолчанию (Column|str или (Column, bool_desc))
    column_default_sort = [("id", True)]

    # ----------- Пагинация -----------
    # Доступные варианты размера страницы
    page_size_options = [10, 25, 50, 100]

    # ----------- Детальная страница -----------

    # Колонки, показываемые в деталях
    column_details_list = [
        "cluster_name",
        "server_name",
        "api_url",
        "subscription_url",
        "inbound_id",
        "panel_type",
        "max_keys",
        "active_keys_count",
        "tariff_group",
        "status",
        "enabled",
        "region",
        "country_code",
        "city",
        "ip_address",
        "port",
        "priority",
        "load_percent",
        "ping_ms",
        "speed_mbps",
        "description",
        "server_metadata",
        "api_credentials",
        "tags",
        "last_health_check",
        "last_failure",
        "failure_count",
        "supported_protocols",
        "is_premium",
        "min_user_level",
        "created_at",
        "updated_at",
    ]

    # ----------- Экспорт -----------

    # Колонки, включённые в экспорт
    column_export_list = [
        "cluster_name",
        "server_name",
        "status",
        "enabled",
        "region",
        "country_code",
        "city",
        "load_percent",
        "ping_ms",
        "speed_mbps",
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
        return "Поиск по серверам"
