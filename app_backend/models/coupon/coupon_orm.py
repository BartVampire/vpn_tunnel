import secrets
import string
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

from models.base_abc import BaseORM
from models.coupon.coupon_model import (Coupon, CouponStatus, CouponType,
                                        CouponUsage)
from models.tariff import Tariff
from schemas.coupon_schemas import (BulkCouponCreateSchema, CouponApplySchema,
                                    CouponCreateSchema, CouponStatsSchema,
                                    CouponValidationResultSchema)
from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.orm import selectinload


class CouponORM(BaseORM[Coupon]):
    """
    ORM модель купона
    """

    model = Coupon

    async def create_coupon(
        self,
        schema: CouponCreateSchema,
        *,
        check_exists: bool = True,
    ) -> Coupon:
        """
        Создание нового купона
        :param schema: Схема создания купона.
        :param check_exists: Проверять существование.
        :return: Созданный купон
        """
        try:
            # Проверяем существование
            if check_exists:
                existing = await self.exists(code=schema.code)
                if existing:
                    self.logger.warning(f"Купон с кодом {schema.code} уже существует")
                    raise ValueError(f"Купон с кодом '{schema.code}' уже существует")

            # Создаем купон
            coupon = await self.create_object(schema)

            return coupon

        except Exception as exc:
            self.logger.error(
                "Ошибка при создании купона",
                exc_info=exc,
                extra={"code": schema.code},
            )
            raise

    async def get_coupon_by_code(self, code: str) -> Optional[Coupon]:
        """
        Получение купона по коду
        :param code: Код купона
        :return: Купон или None
        """
        coupons = await self.get_all_objects(
            filters={"code": code.upper()},
            limit=1,
            load_relationships=["usages"],
        )
        return coupons[0] if coupons else None

    async def validate_coupon(
        self,
        code: str,
        user_id: int,
        *,
        tariff_id: Optional[int] = None,
        amount: Optional[int] = None,
    ) -> CouponValidationResultSchema:
        """
        Валидация купона
        :param code: Код купона
        :param user_id: ID пользователя
        :param tariff_id: ID тарифа
        :param amount: Сумма заказа
        :return: Результат валидации
        """
        try:
            # Получаем купон
            coupon = await self.get_coupon_by_code(code)

            if not coupon:
                return CouponValidationResultSchema.model_validate(
                    {
                        "is_valid": False,
                        "error_message": "Купон не найден",
                    }
                )

            # Проверяем активность
            if not coupon.is_active:
                if coupon.status != CouponStatus.ACTIVE:
                    return CouponValidationResultSchema.model_validate(
                        {
                            "is_valid": False,
                            "error_message": "Купон не активен",
                        }
                    )
                elif coupon.is_expired:
                    return CouponValidationResultSchema.model_validate(
                        {
                            "is_valid": False,
                            "error_message": "Срок действия купона истек",
                        }
                    )
                elif coupon.is_depleted:
                    return CouponValidationResultSchema.model_validate(
                        {
                            "is_valid": False,
                            "error_message": "Купон исчерпан лимитом использований",
                        }
                    )

            # Проверяем даты действия
            now = datetime.now()
            if coupon.valid_from and now < coupon.valid_from:
                return CouponValidationResultSchema.model_validate(
                    {
                        "is_valid": False,
                        "error_message": "Срок действия купона ещё не начался",
                    }
                )

            # Проверяем использование пользователем
            user_uses = await self._get_user_usage_count(coupon.id, user_id)
            if user_uses >= coupon.usage_limit_per_user:
                return CouponValidationResultSchema.model_validate(
                    {
                        "is_valid": False,
                        "error_message": "Вы превысили лимит использований купона.",
                    }
                )

            # Проверяем минимальную сумму
            if coupon.min_amount and amount and amount < coupon.min_amount:
                return CouponValidationResultSchema.model_validate(
                    {
                        "is_valid": False,
                        "error_message": f"Минимальная сумма заказа: {coupon.min_amount} не достигнута",
                    }
                )
            # Проверяем применимость к тарифу
            if tariff_id and (
                coupon.allowed_tariff_ids or coupon.allowed_tariff_groups
            ):
                # Получаем информацию о тарифе
                tariff_query = select(Tariff.group_code).where(Tariff.id == tariff_id)
                tariff_group = await self.session.scalar(tariff_query)

                if not coupon.is_valid_for_tariff(tariff_id, tariff_group):
                    return CouponValidationResultSchema.model_validate(
                        {
                            "is_valid": False,
                            "error_message": "Купон не применим к данному тарифу",
                        }
                    )

            # Рассчитываем скидку
            discount_amount = None
            final_amount = None
            days_to_add = None

            if amount and coupon.coupon_type in [
                CouponType.FIXED_AMOUNT,
                CouponType.PERCENTAGE,
            ]:
                discount_amount = coupon.calculate_discount(amount)
                final_amount = max(0, amount - discount_amount)
            elif coupon.coupon_type == CouponType.DAYS:
                days_to_add = coupon.days

            return CouponValidationResultSchema.model_validate(
                {
                    "is_valid": True,
                    "coupon": coupon,
                    "discount_amount": discount_amount,
                    "final_amount": final_amount,
                    "days_to_add": days_to_add,
                }
            )

        except Exception as exc:
            self.logger.error(
                "Ошибка при валидации купона",
                exc_info=exc,
                extra={"code": code, "user_id": user_id},
            )
            return CouponValidationResultSchema.model_validate(
                {
                    "is_valid": False,
                    "error_message": "Произошла ошибка при валидации купона",
                }
            )

    async def apply_coupon(
        self,
        apply_data: CouponApplySchema,
    ) -> CouponUsage:
        """
        Применение купона
        :param apply_data: Данные применения
        :return: Запись использования
        """
        try:
            # Валидируем купон
            validation = await self.validate_coupon(
                apply_data.code,
                apply_data.user_id,
                tariff_id=apply_data.tariff_id,
                amount=apply_data.original_amount,
            )

            if not validation.is_valid or not validation.coupon:
                raise ValueError(validation.error_message or "Купон недействителен")

            coupon = validation.coupon

            # Создаем запись использования
            usage = CouponUsage(
                coupon_id=coupon.id,
                user_id=apply_data.user_id,
                payment_id=apply_data.payment_id,
                discount_amount=validation.discount_amount,
                original_amount=apply_data.original_amount,
                tariff_id=apply_data.tariff_id,
                coupon_usage_metadata=apply_data.metadata,
                ip_address=apply_data.ip_address,
            )

            self.session.add(usage)
            await self.session.flush()

            # Обновляем счетчик использований
            await self._update_usage_count(coupon.id)

            return usage

        except Exception as exc:
            self.logger.error(
                "Ошибка при применении купона",
                exc_info=exc,
                extra={"code": apply_data.code},
            )
            raise

    async def get_user_usages(
        self,
        user_id: int,
    ) -> Sequence[CouponUsage]:
        """
        Получение использований купонов пользователем
        :param user_id: ID пользователя
        :return: Список использований
        """
        query = (
            select(CouponUsage)
            .where(CouponUsage.user_id == user_id)
            .options(selectinload(CouponUsage.coupon))
            .order_by(CouponUsage.used_at.desc())
        )

        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_coupon_stats(self) -> CouponStatsSchema:
        """
        Получение общей статистики по купонам
        :return: Статистика
        """
        try:
            # Общее количество купонов
            total_query = select(func.count(Coupon.id))
            total = await self.session.scalar(total_query) or 0

            # Активные купоны
            active_query = select(func.count(Coupon.id)).where(
                and_(
                    Coupon.status == CouponStatus.ACTIVE,
                    Coupon.usage_count < Coupon.usage_limit,
                    or_(
                        Coupon.valid_until.is_(None),
                        Coupon.valid_until > datetime.now(),
                    ),
                )
            )
            active = await self.session.scalar(active_query) or 0

            # Статистика использований
            usage_stats = await self.session.execute(
                select(
                    func.count(CouponUsage.user_id).label("total_uses"),
                    func.count(func.distinct(CouponUsage.user_id)).label(
                        "unique_users"
                    ),
                    func.sum(CouponUsage.discount_amount).label("total_discount"),
                    func.avg(CouponUsage.discount_amount).label("avg_discount"),
                )
            )
            stats_row = usage_stats.one()

            # По типам
            type_stats = await self.session.execute(
                select(Coupon.coupon_type, func.count(Coupon.id)).group_by(
                    Coupon.coupon_type
                )
            )
            coupons_by_type = dict(type_stats.all())

            # По статусам
            status_stats = await self.session.execute(
                select(Coupon.status, func.count(Coupon.id)).group_by(Coupon.status)
            )
            coupons_by_status = dict(status_stats.all())

            # Топ купонов
            top_coupons_query = (
                select(
                    Coupon.code,
                    Coupon.coupon_type,
                    Coupon.usage_count,
                    func.sum(CouponUsage.discount_amount).label("total_discount"),
                )
                .join(CouponUsage, Coupon.id == CouponUsage.coupon_id)
                .group_by(Coupon.id)
                .order_by(Coupon.usage_count.desc())
                .limit(10)
            )
            top_result = await self.session.execute(top_coupons_query)
            top_coupons = [
                {
                    "code": row.code,
                    "type": row.coupon_type,
                    "uses": row.usage_count,
                    "total_discount": row.total_discount or 0,
                }
                for row in top_result
            ]

            return CouponStatsSchema(
                total_coupons=total,
                active_coupons=active,
                total_uses=stats_row.total_uses or 0,
                unique_users=stats_row.unique_users or 0,
                total_discount=int(stats_row.total_discount or 0),
                average_discount=float(stats_row.avg_discount or 0),
                coupons_by_type=coupons_by_type,
                coupons_by_status=coupons_by_status,
                top_coupons=top_coupons,
            )

        except Exception as exc:
            self.logger.error("Ошибка при получении статистики купонов", exc_info=exc)
            raise

    async def bulk_create_coupons(
        self,
        bulk_data: BulkCouponCreateSchema,
    ) -> List[Coupon]:
        """
        Массовое создание купонов
        :param bulk_data: Данные для создания
        :return: Список созданных купонов
        """
        try:
            created_coupons = []

            for i in range(bulk_data.count):
                # Генерируем уникальный суффикс
                suffix = self._generate_code_suffix(bulk_data.suffix_length)
                code = f"{bulk_data.prefix}_{suffix}"

                # Проверяем уникальность
                attempts = 0
                while await self.exists(code=code) and attempts < 10:
                    suffix = self._generate_code_suffix(bulk_data.suffix_length)
                    code = f"{bulk_data.prefix}_{suffix}"
                    attempts += 1

                if attempts >= 10:
                    self.logger.warning(
                        f"Не удалось сгенерировать уникальный код после 10 попыток"
                    )
                    continue

                # Создаем купон
                coupon_data = bulk_data.coupon_data.model_copy()
                coupon_data.code = code

                coupon = await self.create_object(coupon_data)
                created_coupons.append(coupon)

            return created_coupons

        except Exception as exc:
            self.logger.error(
                "Ошибка при массовом создании купонов",
                exc_info=exc,
            )
            raise

    async def deactivate_expired_coupons(self) -> int:
        """
        Деактивация истекших купонов
        :return: Количество деактивированных
        """
        try:
            # Обновляем статус истекших купонов
            stmt = (
                update(Coupon)
                .where(
                    and_(
                        Coupon.status == CouponStatus.ACTIVE,
                        Coupon.valid_until.isnot(None),
                        Coupon.valid_until <= datetime.utcnow(),
                    )
                )
                .values(status=CouponStatus.EXPIRED)
            )

            result = await self.session.execute(stmt)
            count = result.rowcount

            # Обновляем исчерпанные купоны
            stmt_depleted = (
                update(Coupon)
                .where(
                    and_(
                        Coupon.status == CouponStatus.ACTIVE,
                        Coupon.usage_count >= Coupon.usage_limit,
                    )
                )
                .values(
                    status=CouponStatus.DEPLETED,
                    is_used=True,
                )
            )

            result_depleted = await self.session.execute(stmt_depleted)
            count += result_depleted.rowcount

            if count > 0:
                self.logger.info(f"Деактивировано {count} купонов")

            return count

        except Exception as exc:
            self.logger.error(
                "Ошибка при деактивации истекших купонов",
                exc_info=exc,
            )
            raise

    async def get_partner_stats(
        self,
        partner_id: int,
    ) -> Dict[str, Any]:
        """
        Получение статистики партнера
        :param partner_id: ID партнера
        :return: Статистика
        """
        try:
            # Купоны партнера
            partner_coupons = await self.get_all_objects(
                filters={"partner_id": partner_id}
            )

            if not partner_coupons:
                return {
                    "total_coupons": 0,
                    "total_uses": 0,
                    "total_revenue": 0,
                    "total_commission": 0,
                }

            coupon_ids = [c.id for c in partner_coupons]

            # Статистика использований
            usage_stats = await self.session.execute(
                select(
                    func.count(CouponUsage.user_id).label("total_uses"),
                    func.sum(CouponUsage.original_amount).label("total_revenue"),
                ).where(CouponUsage.coupon_id.in_(coupon_ids))
            )
            stats = usage_stats.one()

            # Рассчитываем комиссию
            total_commission = 0
            if stats.total_revenue:
                for coupon in partner_coupons:
                    if coupon.partner_commission:
                        # Получаем выручку по купону
                        coupon_revenue = await self.session.scalar(
                            select(func.sum(CouponUsage.original_amount)).where(
                                CouponUsage.coupon_id == coupon.id
                            )
                        )
                        if coupon_revenue:
                            total_commission += int(
                                coupon_revenue * coupon.partner_commission / 100
                            )

            return {
                "total_coupons": len(partner_coupons),
                "total_uses": stats.total_uses or 0,
                "total_revenue": int(stats.total_revenue or 0),
                "total_commission": total_commission,
                "coupons": [
                    {
                        "code": c.code,
                        "uses": c.usage_count,
                        "status": c.status,
                    }
                    for c in partner_coupons
                ],
            }

        except Exception as exc:
            self.logger.error(
                "Ошибка при получении статистики партнера",
                exc_info=exc,
                extra={"partner_id": partner_id},
            )
            raise

    async def _get_user_usage_count(
        self,
        coupon_id: int,
        user_id: int,
    ) -> int:
        """
        Получение количества использований купона пользователем
        :param coupon_id: ID купона
        :param user_id: ID пользователя
        :return: Количество использований
        """
        count_query = select(func.count(CouponUsage.user_id)).where(
            and_(
                CouponUsage.coupon_id == coupon_id,
                CouponUsage.user_id == user_id,
            )
        )
        return await self.session.scalar(count_query) or 0

    async def _update_usage_count(self, coupon_id: int) -> None:
        """
        Обновление счетчика использований
        :param coupon_id: ID купона
        """
        stmt = (
            update(Coupon)
            .where(Coupon.id == coupon_id)
            .values(
                usage_count=Coupon.usage_count + 1,
                is_used=case(
                    (Coupon.usage_count + 1 >= Coupon.usage_limit, True),
                    else_=False,
                ),
            )
        )
        await self.session.execute(stmt)

    def _generate_code_suffix(self, length: int) -> str:
        """
        Генерация суффикса для кода
        :param length: Длина суффикса
        :return: Суффикс
        """
        alphabet = string.ascii_uppercase + string.digits
        return "".join(secrets.choice(alphabet) for _ in range(length))

    async def delete_coupon_with_usages(self, code: str) -> bool:
        """
        Удаление купона вместе с использованиями
        :param code: Код купона
        :return: True если удален
        """
        try:
            coupon = await self.get_coupon_by_code(code)
            if not coupon:
                return False

            # Удаляем использования (каскадно удалятся)
            await self.delete_object(coupon.id)

            self.logger.info(
                f"Купон {code} удален вместе с использованиями",
                extra={"coupon_id": coupon.id, "code": code},
            )

            return True

        except Exception as exc:
            self.logger.error(
                "Ошибка при удалении купона",
                exc_info=exc,
                extra={"code": code},
            )
            raise
