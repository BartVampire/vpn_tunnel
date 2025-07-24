from typing import List, Sequence

from models.base_abc import BaseORM
# from models.server import Server
from models.tariff.tariff_model import Tariff
from schemas.tariff_schemas import (TariffCreateSchema, TariffGroupSchema,
                                    TariffPriceUpdateSchema,
                                    TariffResponseSchema, TariffUpdateSchema)
from sqlalchemy import and_, func, select


class TariffORM(BaseORM[Tariff]):
    """
    ORM модель тарифа
    """

    model = Tariff

    async def get_by_group_code(
        self,
        group_code: str,
        *,
        only_active: bool = True,
        only_visible: bool = True,
    ) -> Sequence[Tariff]:
        """
        Получение тарифов по коду группы
        :param group_code: Код группы
        :param only_active: Только активные
        :param only_visible: Только видимые
        :return: Список тарифов
        """
        filters = {"group_code": group_code.lower()}
        if only_active:
            filters["is_active"] = True
        if only_visible:
            filters["is_visible"] = True

        return await self.get_all_objects(
            filters=filters,
            order_by=Tariff.sort_order.asc(),
        )

    # TODO реализовать
    # async def get_tariffs_for_cluster(self, cluster_name: str) -> Sequence[Tariff]:
    #     """
    #     Получение тарифов для кластера/сервера
    #     :param cluster_name: Название кластера или сервера
    #     :return: Список тарифов
    #     """
    #     try:
    #         # Ищем группу тарифов для кластера
    #         server_query = select(Server.tariff_group).where(
    #             and_(
    #                 Server.tariff_group.isnot(None),
    #                 Server.cluster_name == cluster_name,
    #             )
    #         )
    #         result = await self.session.execute(server_query)
    #         group_code = result.scalar_one_or_none()
    #
    #         # Если не нашли по cluster_name, ищем по server_name
    #         if not group_code:
    #             server_query = select(Server.tariff_group).where(
    #                 and_(
    #                     Server.tariff_group.isnot(None),
    #                     Server.server_name == cluster_name,
    #                 )
    #             )
    #             result = await self.session.execute(server_query)
    #             group_code = result.scalar_one_or_none()
    #
    #         if not group_code:
    #             self.logger.warning(
    #                 f"Группа тарифов не найдена для кластера {cluster_name}"
    #             )
    #             return []
    #
    #         # Получаем тарифы группы
    #         return await self.get_by_group_code(group_code)
    #
    #     except Exception as exc:
    #         self.logger.error(
    #             "Ошибка при получении тарифов для кластера",
    #             exc_info=exc,
    #             extra={"cluster_name": cluster_name},
    #         )
    #         raise

    async def create_tariff(self, schema: TariffCreateSchema) -> Tariff:
        """
        Создание нового тарифа
        :param schema: Схема создания
        :return: Созданный тариф
        """
        try:
            # Проверяем уникальность sort_order в группе
            existing = await self.get_all_objects(
                filters={
                    "group_code": schema.group_code,
                    "sort_order": schema.sort_order,
                },
                limit=1,
            )

            if existing:
                # Сдвигаем sort_order для существующих
                await self._shift_sort_orders(schema.group_code, schema.sort_order)

            tariff = await self.create_object(schema)

            return tariff

        except Exception as exc:
            self.logger.error(
                "Ошибка при создании тарифа",
                exc_info=exc,
                extra={"name": schema.name},
            )
            raise

    async def update_tariff_prices(
        self, update_schema: TariffPriceUpdateSchema
    ) -> List[Tariff]:
        """
        Массовое обновление цен тарифов
        :param update_schema: Схема обновления
        :return: Список обновленных тарифов
        """
        try:
            tariffs = await self.get_by_ids(update_schema.tariff_ids)
            updated_tariffs = []

            for tariff in tariffs:
                update_data = {}

                # Изменение цены в процентах
                if update_schema.price_change_percent is not None:
                    new_price = int(
                        tariff.price_rub
                        * (1 + update_schema.price_change_percent / 100)
                    )

                    # Округление
                    if update_schema.round_to:
                        new_price = (
                            round(new_price / update_schema.round_to)
                            * update_schema.round_to
                        )

                    update_data["price_rub"] = max(new_price, 0)

                    # Обновляем старую цену для отображения скидки
                    if update_schema.price_change_percent < 0:
                        update_data["old_price_rub"] = tariff.price_rub

                # Обновление скидки
                if update_schema.new_discount_percent is not None:
                    update_data["discount_percent"] = update_schema.new_discount_percent

                if update_data:
                    updated = await self.update_object(
                        tariff.id,
                        TariffUpdateSchema.model_validate(update_data),
                    )
                    updated_tariffs.append(updated)

            return updated_tariffs

        except Exception as exc:
            self.logger.error("Ошибка при массовом обновлении цен", exc_info=exc)
            raise

    async def get_tariff_groups(self) -> List[TariffGroupSchema]:
        """
        Получение всех групп тарифов со статистикой
        :return: Список групп
        """
        try:
            # Получаем уникальные группы
            groups_query = (
                select(
                    Tariff.group_code,
                    func.count(Tariff.id).label("total"),
                    func.count(
                        func.case(
                            (Tariff.is_active == True, Tariff.id),
                            else_=None,
                        )
                    ).label("active"),
                )
                .group_by(Tariff.group_code)
                .order_by(Tariff.group_code)
            )

            result = await self.session.execute(groups_query)
            groups_data = result.all()

            groups = []
            for group_code, total, active in groups_data:
                # Получаем тарифы группы
                tariffs = await self.get_by_group_code(
                    group_code,
                    only_active=False,
                    only_visible=False,
                )

                # Название группы (берем из первого тарифа)
                group_name = group_code
                if tariffs:
                    # Можно добавить отдельную таблицу для групп
                    # или использовать метаданные
                    group_name = f"Группа {group_code}"

                groups.append(
                    TariffGroupSchema(
                        group_code=group_code,
                        name=group_name,
                        tariffs=[
                            TariffResponseSchema.model_validate(t) for t in tariffs
                        ],
                        total_tariffs=total,
                        active_tariffs=active,
                    )
                )

            return groups

        except Exception as exc:
            self.logger.error("Ошибка при получении групп тарифов", exc_info=exc)
            raise

    async def deactivate_tariff(self, tariff_id: int) -> Tariff:
        """
        Деактивация тарифа
        :param tariff_id: ID тарифа
        :return: Обновленный тариф
        """
        return await self.update_object(
            tariff_id,
            TariffUpdateSchema.model_validate({"is_active": False}),
        )

    async def check_tariff_exists(
        self, tariff_id: int, *, only_active: bool = True
    ) -> bool:
        """
        Проверка существования тарифа
        :param tariff_id: ID тарифа
        :param only_active: Проверять только активные
        :return: True если существует
        """
        filters = {"id": tariff_id}
        if only_active:
            filters["is_active"] = True

        return await self.exists(**filters)

    async def get_trial_tariffs(self) -> Sequence[Tariff]:
        """
        Получение пробных тарифов
        :return: Список пробных тарифов
        """
        return await self.get_all_objects(
            filters={
                "is_trial": True,
                "is_active": True,
                "is_visible": True,
            },
            order_by=Tariff.sort_order.asc(),
        )

    async def _shift_sort_orders(self, group_code: str, from_order: int) -> None:
        """
        Сдвиг порядка сортировки в группе
        :param group_code: Код группы
        :param from_order: С какого порядка сдвигать
        """
        try:
            # Получаем тарифы для сдвига
            tariffs = await self.get_all_objects(
                filters={"group_code": group_code},
                complex_filters=[Tariff.sort_order >= from_order],
                order_by=Tariff.sort_order.desc(),
            )

            # Сдвигаем порядок
            for tariff in tariffs:
                await self.update_object(
                    tariff.id,
                    TariffUpdateSchema.model_validate(
                        {"sort_order": tariff.sort_order + 1}
                    ),
                )

        except Exception as exc:
            self.logger.error(
                "Ошибка при сдвиге порядка сортировки",
                exc_info=exc,
                extra={"group_code": group_code},
            )
            raise

    async def get_popular_tariffs(self, limit: int = 3) -> Sequence[Tariff]:
        """
        Получение популярных тарифов (на основе количества платежей)
        :param limit: Количество тарифов
        :return: Список популярных тарифов
        """
        try:
            # Подзапрос для подсчета платежей
            from models.payment.payment_model import Payment, PaymentStatus

            payment_count_subq = (
                select(
                    Payment.tariff_id,
                    func.count(Payment.id).label("payment_count"),
                )
                .where(Payment.status == PaymentStatus.SUCCESS)
                .group_by(Payment.tariff_id)
                .subquery()
            )

            # Запрос тарифов с количеством платежей
            query = (
                select(Tariff)
                .outerjoin(
                    payment_count_subq,
                    Tariff.id == payment_count_subq.c.tariff_id,
                )
                .where(
                    and_(
                        Tariff.is_active == True,
                        Tariff.is_visible == True,
                        Tariff.is_trial == False,
                    )
                )
                .order_by(func.coalesce(payment_count_subq.c.payment_count, 0).desc())
                .limit(limit)
            )

            result = await self.session.execute(query)
            return result.scalars().all()

        except Exception as exc:
            self.logger.error("Ошибка при получении популярных тарифов", exc_info=exc)
            raise
