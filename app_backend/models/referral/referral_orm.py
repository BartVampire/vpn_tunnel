from datetime import datetime
from typing import Dict, List, Optional, Sequence

from models.base_abc import BaseORM
from models.referral import Referral
from models.user import User
from schemas.referral_schemas import (ReferralCreateSchema,
                                      ReferralStatsSchema,
                                      ReferralTreeNodeSchema,
                                      ReferralUpdateSchema, TopReferrerSchema)
from sqlalchemy import case, desc, func, select, text


class ReferralORM(BaseORM[Referral]):
    """
    ORM модель реферальной системы
    """

    model = Referral

    async def add_referral(
        self,
        schema: ReferralCreateSchema,
    ) -> Referral:
        """
        Добавление реферальной связи
        :param schema: Схема создания
        :return: Созданная связь
        """
        try:
            # Проверяем что реферал еще не привязан
            existing = await self.exists(referred_tg_id=schema.referred_tg_id)
            if existing:
                raise ValueError(
                    f"Пользователь {schema.referred_tg_id} уже является чьим-то рефералом"
                )

            # Создаем связь
            referral = await self.create_object(schema)

            return referral

        except Exception as exc:
            self.logger.error(
                "Ошибка при создании реферальной связи",
                exc_info=exc,
                extra={
                    "referred_id": schema.referred_tg_id,
                    "referrer_id": schema.referrer_tg_id,
                },
            )
            raise

    async def get_referral_by_referred(
        self,
        referred_tg_id: int,
    ) -> Optional[Referral]:
        """
        Получение реферальной связи по ID реферала
        :param referred_tg_id: ID реферала
        :return: Реферальная связь или None
        """
        referrals = await self.get_all_objects(
            filters={"referred_tg_id": referred_tg_id},
            limit=1,
        )
        return referrals[0] if referrals else None

    async def get_user_referrals(
        self,
        referrer_tg_id: int,
        *,
        only_active: bool = False,
    ) -> Sequence[Referral]:
        """
        Получение рефералов пользователя
        :param referrer_tg_id: ID реферера
        :param only_active: Только с выданной наградой
        :return: Список рефералов
        """
        filters = {"referrer_tg_id": referrer_tg_id}
        if only_active:
            filters["reward_issued"] = True

        return await self.get_all_objects(
            filters=filters,
            order_by=Referral.created_at.desc(),
            load_relationships=["referred_user"],
        )

    async def mark_reward_issued(
        self,
        referred_tg_id: int,
        bonus_amount: Optional[float] = None,
    ) -> Referral:
        """
        Пометить награду как выданную
        :param referred_tg_id: ID реферала
        :param bonus_amount: Сумма бонуса
        :return: Обновленная связь
        """
        try:
            referral = await self.get_referral_by_referred(referred_tg_id)
            if not referral:
                raise ValueError(f"Реферальная связь для {referred_tg_id} не найдена")

            update_data = {
                "reward_issued": True,
                "reward_issued_at": datetime.now(),
            }
            if bonus_amount is not None:
                update_data["referrer_bonus"] = bonus_amount

            updated = await self.update_object(
                referral.id,
                ReferralUpdateSchema.model_validate(update_data),
            )

            return updated

        except Exception as exc:
            self.logger.error(
                "Ошибка при отметке выдачи награды",
                exc_info=exc,
                extra={"referred_id": referred_tg_id},
            )
            raise

    async def get_referral_stats(
        self,
        referrer_tg_id: int,
        max_levels: int = 3,
        bonus_percentages: Dict[int, float] = None,
    ) -> ReferralStatsSchema:
        """
        Получение статистики рефералов
        :param referrer_tg_id: ID реферера
        :param max_levels: Максимальная глубина
        :param bonus_percentages: Проценты бонусов по уровням
        :return: Статистика
        """
        try:
            # Общее количество рефералов
            total = await self.count_objects(filters={"referrer_tg_id": referrer_tg_id})

            # Активные рефералы
            active = await self.count_objects(
                filters={
                    "referrer_tg_id": referrer_tg_id,
                    "reward_issued": True,
                }
            )

            # Рефералы по уровням
            referrals_by_level = await self._get_referrals_by_level(
                referrer_tg_id, max_levels
            )

            # Общий бонус
            total_bonus = await self._get_total_referral_bonus(
                referrer_tg_id, max_levels, bonus_percentages
            )

            return ReferralStatsSchema.model_validate(
                {
                    "total": total,
                    "active": active,
                    "referrals_by_level": referrals_by_level,
                    "total_bonus": total_bonus,
                }
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении статистики рефералов",
                exc_info=exc,
                extra={"referrer_id": referrer_tg_id},
            )
            raise

    async def get_top_referrers(
        self,
        limit: int = 10,
        include_user_info: bool = True,
    ) -> List[TopReferrerSchema]:
        """
        Получение топ рефереров
        :param limit: Количество.
        :param include_user_info: Включить информацию о пользователе.
        :return: Список топ рефереров
        """
        try:
            # Запрос топа
            query = (
                select(
                    Referral.referrer_tg_id,
                    func.count(Referral.referred_tg_id).label("referral_count"),
                    func.count(
                        case((Referral.reward_issued == True, 1), else_=None)
                    ).label("active_count"),
                    func.sum(Referral.referrer_bonus).label("total_bonus"),
                )
                .group_by(Referral.referrer_tg_id)
                .order_by(desc("referral_count"))
                .limit(limit)
            )

            if include_user_info:
                query = query.add_columns(
                    User.username,
                    User.first_name,
                ).join(User, User.telegram_id == Referral.referrer_tg_id)

            result = await self.session.execute(query)
            rows = result.all()

            top_referrers = []
            for idx, row in enumerate(rows):
                data = {
                    "referrer_tg_id": row.referrer_tg_id,
                    "referral_count": row.referral_count,
                    "active_count": row.active_count or 0,
                    "total_bonus": float(row.total_bonus or 0),
                    "position": idx + 1,
                }
                if include_user_info:
                    data["username"] = row.username
                    data["first_name"] = row.first_name

                top_referrers.append(TopReferrerSchema(**data))

            return top_referrers

        except Exception as exc:
            self.logger.error("Ошибка при получении топ рефереров", exc_info=exc)
            raise

    async def get_referral_position(
        self,
        referrer_tg_id: int,
    ) -> int:
        """
        Получение позиции пользователя в рейтинге
        :param referrer_tg_id: ID реферера
        :return: Позиция (1-based)
        """
        try:
            # Считаем количество рефералов пользователя
            user_count = await self.count_objects(
                filters={"referrer_tg_id": referrer_tg_id}
            )

            # Считаем сколько пользователей имеют больше рефералов
            subq = (
                select(
                    Referral.referrer_tg_id,
                    func.count(Referral.referred_tg_id).label("count"),
                )
                .group_by(Referral.referrer_tg_id)
                .having(func.count(Referral.referred_tg_id) > user_count)
                .subquery()
            )

            count_query = select(func.count()).select_from(subq)
            result = await self.session.execute(count_query)
            position = (result.scalar() or 0) + 1

            return position

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении позиции в рейтинге",
                exc_info=exc,
                extra={"referrer_id": referrer_tg_id},
            )
            raise

    async def build_referral_tree(
        self,
        referrer_tg_id: int,
        max_depth: int = 3,
    ) -> ReferralTreeNodeSchema:
        """
        Построение дерева рефералов
        :param referrer_tg_id: ID корневого реферера
        :param max_depth: Максимальная глубина
        :return: Дерево рефералов
        """
        try:
            # Получаем информацию о пользователе
            user_query = select(User).where(User.telegram_id == referrer_tg_id)
            user_result = await self.session.execute(user_query)
            user = user_result.scalar_one_or_none()

            if not user:
                raise ValueError(f"Пользователь {referrer_tg_id} не найден")

            # Создаем корневой узел
            root = ReferralTreeNodeSchema.model_validate(
                {
                    "telegram_id": referrer_tg_id,
                    "level": 0,
                    "reward_issued": True,
                    "registration_date": user.created_at or datetime.now(),
                    "username": user.username,
                    "children": [],
                }
            )

            # Рекурсивно строим дерево
            await self._build_tree_recursive(root, max_depth, 1)

            return root

        except Exception as exc:
            self.logger.error(
                "Ошибка при построении дерева рефералов",
                exc_info=exc,
                extra={"referrer_id": referrer_tg_id},
            )
            raise

    async def _build_tree_recursive(
        self,
        node: ReferralTreeNodeSchema,
        max_depth: int,
        current_depth: int,
    ) -> None:
        """Рекурсивное построение дерева"""
        if current_depth > max_depth:
            return

        # Получаем рефералов текущего узла
        referrals = await self.get_user_referrals(node.telegram_id)

        for referral in referrals:
            # Получаем информацию о реферале
            user_query = select(User).where(User.telegram_id == referral.referred_tg_id)
            user_result = await self.session.execute(user_query)
            user = user_result.scalar_one_or_none()

            if user:
                child = ReferralTreeNodeSchema.model_validate(
                    {
                        "telegram_id": referral.referred_tg_id,
                        "level": current_depth,
                        "reward_issued": referral.reward_issued,
                        "registration_date": referral.created_at,
                        "username": user.username,
                        "children": [],
                    }
                )

                # Рекурсивно строим поддерево
                await self._build_tree_recursive(child, max_depth, current_depth + 1)

                node.children.append(child)

    # noinspection SqlNoDataSourceInspection
    async def _get_referrals_by_level(
        self,
        referrer_tg_id: int,
        max_levels: int,
    ) -> Dict[int, Dict[str, int]]:
        """Получение рефералов по уровням"""
        # Используем raw SQL для рекурсивного запроса
        query = """
            WITH RECURSIVE referral_levels AS (
                SELECT 
                    referred_tg_id, 
                    referrer_tg_id, 
                    1 AS level, 
                    reward_issued
                FROM referrals
                WHERE referrer_tg_id = :referrer_tg_id

                UNION ALL

                SELECT 
                    r.referred_tg_id, 
                    r.referrer_tg_id, 
                    rl.level + 1, 
                    r.reward_issued
                FROM referrals r
                INNER JOIN referral_levels rl ON r.referrer_tg_id = rl.referred_tg_id
                WHERE rl.level < :max_levels
            )
            SELECT
                level,
                COUNT(*) AS total_count,
                COUNT(CASE WHEN reward_issued = true THEN 1 END) AS active_count
            FROM referral_levels
            GROUP BY level
            ORDER BY level
        """

        result = await self.session.execute(
            text(query),
            {"referrer_tg_id": referrer_tg_id, "max_levels": max_levels},
        )

        return {
            row["level"]: {
                "total": row["total_count"],
                "active": row["active_count"],
            }
            for row in result.mappings()
        }

    async def _get_total_referral_bonus(
        self,
        referrer_tg_id: int,
        max_levels: int,
        bonus_percentages: Optional[Dict[int, float]] = None,
    ) -> float:
        """Получение общего бонуса от рефералов"""
        if not bonus_percentages:
            # Используем простой подсчет из таблицы
            query = select(func.sum(Referral.referrer_bonus)).where(
                Referral.referrer_tg_id == referrer_tg_id
            )
            result = await self.session.execute(query)
            return float(result.scalar() or 0)

        # Для сложного подсчета используем упрощенный вариант
        # без join с платежами, так как таблица payments не определена
        query = select(func.sum(Referral.referrer_bonus)).where(
            Referral.referrer_tg_id == referrer_tg_id
        )
        result = await self.session.execute(query)
        total_bonus = float(result.scalar() or 0)

        return round(total_bonus, 2)
