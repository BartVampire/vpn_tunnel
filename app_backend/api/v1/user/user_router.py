import traceback
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from core import db_helper
from core import log as logger
from models.user import UserORM
from schemas import UserCreateSchema, UserResponseSchema, UserUpdateSchema

router = APIRouter(prefix="/user", tags=["Пользователи"])


@router.post(
    "/",
    summary="👤 Создать пользователя",
    response_model=UserResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Пользователь успешно создан"},
        400: {"description": "Неверные данные пользователя"},
        409: {
            "description": "Пользователь с таким телефоном или Telegram ID уже существует"
        },
        422: {
            "description": "Ошибка валидации данных. Проверьте правильность введенных данных."
        },
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def create_user(
    user_data: UserCreateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Создание пользователя"""
    try:
        # Инициализируем ORM
        user_orm = UserORM(session=db)
        # Проверяем, существует ли пользователь с таким telegram_id
        if await user_orm.check_exists(telegram_id=user_data.telegram_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Пользователь с Telegram ID {user_data.telegram_id} уже существует.",
            )
        # Создаем пользователя
        user = await user_orm.add_user(schema=user_data)

        return user
    except HTTPException:
        # Пробрасываем HTTPException дальше без изменений
        raise

    except IntegrityError as e:
        # Ошибки нарушения целостности (уникальные ограничения)
        logger.error(
            "Ошибка целостности при создании пользователя",
            exc_info=e,
            extra={"telegram_id": user_data.telegram_id},
        )

        if "telegram_id" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Пользователь с Telegram ID {user_data.telegram_id} уже существует.",
            ) from e
        if "phone_number" in str(e).lower() and user_data.phone_number:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Пользователь с номером телефона {user_data.phone_number} уже существует.",
            ) from e

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нарушение уникальности данных пользователя.",
        ) from e

    except SQLAlchemyError as e:
        # Другие ошибки базы данных
        logger.error(
            "Ошибка базы данных при создании пользователя",
            exc_info=e,
            extra={"telegram_id": user_data.telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка при сохранении данных пользователя в базе данных.",
        ) from e

    except ValidationError as e:
        # Ошибки валидации данных
        logger.error(
            "Ошибка валидации данных пользователя",
            exc_info=e,
            extra={"telegram_id": user_data.telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Неверные данные пользователя: {str(e)}",
        ) from e

    except Exception as e:
        # Все остальные непредвиденные ошибки
        trace = traceback.format_exc()
        logger.error(
            "Непредвиденная ошибка при создании пользователя",
            exc_info=e,
            extra={"traceback": trace, "telegram_id": user_data.telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера.",
        ) from e


@router.get(
    "/{user_id}",
    summary="🔍 Получить пользователя по ID",
    response_model=UserResponseSchema,
    responses={
        200: {"description": "Пользователь найден"},
        404: {"description": "Пользователь не найден"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение пользователя по ID"""
    user_orm = UserORM(session=db)

    try:
        user = await user_orm.get_by_id(user_id)
        return user
    except HTTPException:
        raise
    except Exception as e:
        # Все остальные непредвиденные ошибки
        trace = traceback.format_exc()
        logger.error(
            "Непредвиденная ошибка при получении пользователя",
            exc_info=e,
            extra={"traceback": trace, "id": user_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера.",
        ) from e


@router.get(
    "/telegram/{telegram_id}",
    summary="🔍 Получить пользователя по Telegram ID",
    response_model=UserResponseSchema,
    responses={
        200: {"description": "Пользователь найден"},
        404: {"description": "Пользователь не найден"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def get_user_by_telegram_id(
    telegram_id: int,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение пользователя по Telegram ID"""
    try:
        user_orm = UserORM(session=db)

        user = await user_orm.get_by_telegram_id(telegram_id=telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Пользователь с Telegram ID {telegram_id} не найден",
            )

        return user
    except Exception as e:
        # Все остальные непредвиденные ошибки
        trace = traceback.format_exc()
        logger.error(
            "Непредвиденная ошибка при получении пользователя по Telegram ID",
            exc_info=e,
            extra={"traceback": trace, "telegram_id": telegram_id},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера.",
        ) from e


@router.get(
    "/",
    summary="📋 Получить список пользователей",
    response_model=List[UserResponseSchema],
    responses={
        200: {"description": "Список пользователей"},
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def get_users(
    limit: int = Query(50, ge=1, le=100, description="Количество записей"),
    offset: int = Query(0, ge=0, description="Смещение"),
    is_admin: Optional[bool] = Query(None, description="Фильтр по админам"),
    is_bot: Optional[bool] = Query(None, description="Фильтр по ботам"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Получение списка пользователей с пагинацией"""
    try:
        user_orm = UserORM(session=db)

        # Формируем фильтры
        filters = {}
        if is_admin is not None:
            if is_admin:
                # Сложный фильтр для админов
                complex_filters = [
                    (user_orm.model.is_superuser is True)
                    | (user_orm.model.is_moderator is True)
                ]
                users = await user_orm.get_all_objects(
                    complex_filters=complex_filters, limit=limit, offset=offset
                )
            else:
                filters["is_superuser"] = False
                filters["is_moderator"] = False
                users = await user_orm.get_all_objects(
                    filters=filters, limit=limit, offset=offset
                )
        else:
            if is_bot is not None:
                filters["is_bot"] = is_bot

            users = await user_orm.get_all_objects(
                filters=filters, limit=limit, offset=offset
            )

        return users
    except Exception as e:
        # Все остальные непредвиденные ошибки
        trace = traceback.format_exc()
        logger.error(
            "Непредвиденная ошибка при получении списка пользователей",
            exc_info=e,
            extra={"traceback": trace, "limit": limit, "offset": offset},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера.",
        ) from e


@router.put(
    "/{user_id}",
    summary="✏️ Обновить пользователя",
    response_model=UserResponseSchema,
    responses={
        200: {"description": "Пользователь обновлен"},
        404: {"description": "Пользователь не найден"},
        409: {"description": "Конфликт данных"},
        422: {
            "description": "Ошибка валидации данных. Проверьте правильность введенных данных."
        },
        500: {"description": "Внутренняя ошибка сервера"},
    },
)
async def update_user(
    user_id: int,
    user_data: UserUpdateSchema,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Обновление данных пользователя"""
    user_orm = UserORM(session=db)

    try:
        user = await user_orm.update_object(
            object_id=user_id, schema=user_data, partial=True
        )
        return user

    except HTTPException:
        raise
    except IntegrityError as e:
        await db.rollback()
        logger.error(
            "Ошибка целостности при обновлении пользователя",
            exc_info=e,
            extra={"user_id": user_id},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Нарушение уникальности данных"
        ) from e
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при обновлении пользователя", exc_info=e, extra={"user_id": user_id}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.delete(
    "/{user_id}",
    summary="🗑️ Удалить пользователя",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Пользователь удален"},
        404: {"description": "Пользователь не найден"},
    },
)
async def delete_user(
    user_id: int,
    soft: bool = Query(True, description="Мягкое удаление"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Удаление пользователя (мягкое или полное)"""
    user_orm = UserORM(session=db)

    try:
        await user_orm.delete_object(user_id, soft=soft)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при удалении пользователя", exc_info=e, extra={"user_id": user_id}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.post(
    "/{user_id}/balance/add",
    summary="💰 Пополнить баланс",
    response_model=UserResponseSchema,
    responses={
        200: {"description": "Баланс пополнен"},
        404: {"description": "Пользователь не найден"},
        400: {"description": "Некорректная сумма"},
    },
)
async def add_balance(
    user_id: int,
    amount: float = Query(..., gt=0, description="Сумма пополнения"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Пополнение баланса пользователя"""
    user_orm = UserORM(session=db)

    try:
        # Получаем пользователя по ID
        user = await user_orm.get_by_id(user_id)

        # Обновляем баланс через telegram_id
        updated_user = await user_orm.update_balance(user.telegram_id, amount)  # type: ignore

        return updated_user

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)
        ) from e
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(
            "Ошибка при пополнении баланса",
            exc_info=e,
            extra={"user_id": user_id, "amount": amount},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Произошла внутренняя ошибка сервера",
        ) from e


@router.get(
    "/search/username/",
    summary="🔍 Поиск по username",
    response_model=List[UserResponseSchema],
    responses={
        200: {"description": "Результаты поиска"},
    },
)
async def search_users_by_username(
    username_part: str = Query(..., min_length=2, description="Часть username"),
    limit: int = Query(20, ge=1, le=50, description="Максимум результатов"),
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Поиск пользователей по части username"""
    user_orm = UserORM(session=db)

    users = await user_orm.search_by_username(username_part)
    return users[:limit]
