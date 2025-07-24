from datetime import datetime
from typing import Any, Generic, Optional, TypeVar

from pydantic import (BaseModel, ConfigDict, Field, field_validator,
                      model_validator)

# Типы для генериков
T = TypeVar("T")


class BaseModelSchema(BaseModel):
    """
    Базовый класс для всех схем.
    Все схемы должны наследоваться от этого класса.
    Атрибуты:
    - model_config: Конфигурация модели, определяющая поведение валидации и сериализации.
    """

    model_config = ConfigDict(
        # Позволяет создавать экземпляры модели из атрибутов (например, из словарей).
        from_attributes=True,
        # Позволяет заполнять поля модели по именам атрибутов, даже если они не совпадают с именами полей.
        populate_by_name=True,
        # Использует значения перечислений (Enum) вместо их имен при сериализации и десериализации.
        use_enum_values=True,
        # Разрешает использование произвольных типов (например, пользовательских классов) в модели.
        arbitrary_types_allowed=True,
    )

    def model_dump_json_safe(self, **kwargs) -> dict[str, Any]:
        """
        Безопасный дамп в JSON-совместимый словарь
        Преобразует datetime и другие не-JSON типы
        """
        data = self.model_dump(**kwargs)

        def convert_value(value):
            if isinstance(value, datetime):
                return value.isoformat()
            if isinstance(value, set):
                return list(value)
            if hasattr(value, "model_dump"):
                return value.model_dump()
            return value

        return {k: convert_value(v) for k, v in data.items()}


class PaginationRequestSchema(BaseModelSchema):
    """Схема для запросов с пагинацией"""

    limit: int = Field(default=50, ge=1, le=1000, description="Количество записей")
    offset: int = Field(default=0, ge=0, description="Смещение")
    order_by: Optional[str] = Field(default=None, description="Поле для сортировки")
    order_dir: str = Field(
        default="desc", pattern="^(asc|desc)$", description="Направление сортировки"
    )

    @model_validator(mode="after")
    def validate_pagination(self):
        """Валидация параметров пагинации"""
        if self.limit > 100 and not getattr(self, "_allow_large_limit", False):
            raise ValueError("Лимит не может превышать 100 записей")
        return self


class PaginationResponseSchema(BaseModelSchema, Generic[T]):
    """Схема для ответов с пагинацией"""

    items: list[T]
    total: int = Field(ge=0, description="Общее количество записей")
    limit: int = Field(ge=1, description="Лимит записей")
    offset: int = Field(ge=0, description="Смещение")

    pages: Optional[int] = Field(None, ge=0, description="Общее количество страниц")
    current_page: Optional[int] = Field(None, ge=1, description="Текущая страница")
    has_next: Optional[bool] = Field(None, description="Есть ли следующая страница")
    has_prev: Optional[bool] = Field(None, description="Есть ли предыдущая страница")

    @model_validator(mode="after")
    def calculate_pages(self):
        """Расчет дополнительных полей пагинации"""
        if self.limit > 0:
            self.pages = (self.total + self.limit - 1) // self.limit
            self.current_page = (self.offset // self.limit) + 1
            self.has_next = self.offset + self.limit < self.total
            self.has_prev = self.offset > 0
        return self


class BulkOperationSchema(BaseModelSchema):
    """Схема для массовых операций"""

    ids: list[int] = Field(..., min_length=1, max_length=1000)

    @field_validator("ids")
    @classmethod
    def validate_unique_ids(cls, v):
        """Проверка уникальности ID"""
        if len(v) != len(set(v)):
            raise ValueError("ID должны быть уникальными")
        return v


class FilterSchema(BaseModelSchema):
    """Базовая схема для фильтров"""

    search: Optional[str] = Field(None, min_length=1, max_length=255)
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None
    updated_after: Optional[datetime] = None
    updated_before: Optional[datetime] = None

    @model_validator(mode="after")
    def validate_date_ranges(self):
        """Валидация временных диапазонов"""
        if self.created_after and self.created_before:
            if self.created_after >= self.created_before:
                raise ValueError("created_after должно быть меньше created_before")

        if self.updated_after and self.updated_before:
            if self.updated_after >= self.updated_before:
                raise ValueError("updated_after должно быть меньше updated_before")

        return self


class ErrorSchema(BaseModelSchema):
    """Схема для ошибок API"""

    error: str = Field(..., description="Код ошибки")
    message: str = Field(..., description="Описание ошибки")
    details: Optional[dict[str, Any]] = Field(None, description="Дополнительные детали")
    timestamp: datetime = Field(
        default_factory=datetime.now, description="Время ошибки"
    )
    request_id: Optional[str] = Field(None, description="ID запроса для отладки")


class SuccessSchema(BaseModelSchema):
    """Схема для успешных операций"""

    success: bool = True
    message: Optional[str] = None
    data: Optional[dict[str, Any]] = None
