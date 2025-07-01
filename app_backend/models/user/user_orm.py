from fastapi import HTTPException, status
from sqlalchemy import Executable, Result, select, update

from models.base_abc import BaseORM
from schemas import UserCreateSchema, UserUpdateSchema

from .user_model import User


class UserORM(BaseORM["User"]):
    """
    ORM модели User.
    """

    model = User

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        """
        Получение пользователя по Telegram ID.
        :param telegram_id: ID пользователя в Telegram.
        :return: Объект пользователя или None
        """
        try:
            query: Executable = select(self.model).where(
                self.model.telegram_id == telegram_id
            )
            result: Result = await self.session.execute(query)
            db_object: User | None = result.scalars().one_or_none()
            return db_object
        except Exception as e:
            self.logger.error(
                "Ошибка при получении пользователя по Telegram ID",
                exc_info=e,
                extra={"telegram_id": telegram_id},
            )
            raise

    async def get_by_username(self, username: str) -> User | None:
        """
        Получение пользователя по username.
        :param username: Username пользователя.
        :return: Объект пользователя или None
        """
        try:
            query: Executable = select(self.model).where(
                self.model.username == username
            )
            result: Result = await self.session.execute(query)
            db_object: User | None = result.scalars().one_or_none()
            return db_object
        except Exception as e:
            self.logger.error(
                "Ошибка при получении пользователя по username",
                exc_info=e,
                extra={"username": username},
            )
            raise

    async def check_exists(self, telegram_id: int) -> bool:
        """
        Проверка существования пользователя по Telegram ID
        :param telegram_id: ID пользователя в Telegram
        :return: True если пользователь существует, иначе False
        """
        return await self.exists(telegram_id=telegram_id)

    async def add_user(self, schema: UserCreateSchema) -> User:
        """
        Добавление пользователя в базу данных
        :param schema: Схема пользователя для добавления
        :return: Объект пользователя
        """
        try:
            # Создаем пользователя
            new_user = await self.create_object(schema=schema)
            return new_user
        except Exception as exc:
            self.logger.error(
                "Ошибка при добавлении пользователя",
                exc_info=exc,
                extra={
                    "telegram_id": schema.telegram_id,
                    "username": schema.username,
                },
            )
            await self.session.rollback()
            raise

    async def update_balance(self, telegram_id: int, amount: float) -> User:
        """
        Обновление баланса пользователя (добавление/вычитание суммы)
        :param telegram_id: ID пользователя в Telegram
        :param amount: Сумма для изменения (может быть отрицательной)
        :return: Обновленный объект пользователя
        """
        try:
            # Получаем пользователя
            user = await self.get_by_telegram_id(telegram_id=telegram_id)
            if not user:
                raise ValueError(f"Пользователь с telegram_id={telegram_id} не найден")

            # Обновляем баланс
            new_balance = user.balance + amount
            if new_balance < 0:
                raise ValueError("Баланс не может быть отрицательным")

            stmt = (
                update(self.model)
                .where(self.model.telegram_id == telegram_id)
                .values(balance=new_balance)
            )
            await self.session.execute(stmt)
            await self.session.flush()
            await self.session.refresh(user)

            return user

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении баланса пользователя",
                exc_info=exc,
                extra={"telegram_id": telegram_id, "amount": amount},
            )
            raise

    async def set_balance(self, telegram_id: int, balance: float) -> User:
        """
        Установка точного баланса пользователя
        :param telegram_id: ID пользователя в Telegram
        :param balance: Новый баланс
        :return: Обновленный объект пользователя
        """
        try:
            if balance < 0:
                raise ValueError("Баланс не может быть отрицательным")

            user = await self.get_by_telegram_id(telegram_id=telegram_id)
            if not user:
                raise ValueError(f"Пользователь с telegram_id={telegram_id} не найден")

            updated_user = await self.update_object(
                user.id, UserUpdateSchema.model_validate({"balance": balance})
            )

            self.logger.info(
                "Баланс пользователя установлен",
                extra={"telegram_id": telegram_id, "balance": balance},
            )

            return updated_user

        except Exception as exc:
            self.logger.error(
                "Ошибка при установке баланса пользователя",
                exc_info=exc,
                extra={"telegram_id": telegram_id, "balance": balance},
            )
            raise

    async def update_trial(self, telegram_id: int, trial_days: int) -> User:
        """
        Обновление количества использованных пробных дней
        :param telegram_id: ID пользователя в Telegram
        :param trial_days: Новое количество пробных дней
        :return: Обновленный объект пользователя
        """
        try:
            user = await self.get_by_telegram_id(telegram_id=telegram_id)
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Пользователь не найден",
                )

            updated_user = await self.update_object(
                user.id, UserUpdateSchema.model_validate({"trial": trial_days})
            )

            self.logger.info(
                "Пробный период пользователя обновлён",
                extra={"telegram_id": telegram_id, "trial": trial_days},
            )

            return updated_user

        except Exception as exc:
            self.logger.error(
                "Ошибка при обновлении пробного периода",
                exc_info=exc,
                extra={"telegram_id": telegram_id, "trial": trial_days},
            )
            raise

    async def search_by_username(self, username_part: str) -> list[User]:
        """
        Поиск пользователей по части username
        :param username_part: Часть username для поиска
        :return: Список найденных пользователей
        """
        try:
            stmt = select(self.model).where(
                self.model.username.ilike(f"%{username_part}%"),
                self.model.is_deleted is False,
            )
            result = await self.session.execute(stmt)
            return list(result.scalars().all())

        except Exception as exc:
            self.logger.error(
                "Ошибка при поиске пользователей по username",
                exc_info=exc,
                extra={"username_part": username_part},
            )
            raise
