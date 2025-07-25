from aiogram import Router, types, F
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from middlewares.auth_required_middleware import AuthRequiredMiddleware
from services.http_manager import http_client
from core import log as logger

# Защищенный роутер - требует аутентификации
protected_router = Router()
protected_router.message.middleware(AuthRequiredMiddleware())
protected_router.callback_query.middleware(AuthRequiredMiddleware())


@protected_router.callback_query(F.data == "profile")
async def profile_callback(callback: types.CallbackQuery, auth_headers: dict):
    """Показать профиль пользователя"""
    try:
        # Запрашиваем данные пользователя
        user_data = await http_client.get(
            f"/user/telegram/{callback.from_user.id}", user_id=callback.from_user.id
        )

        profile_text = (
            f"👤 <b>Ваш профиль</b>\n\n"
            f"ID: <code>{user_data['telegram_id']}</code>\n"
            f"Имя: {user_data.get('first_name', '-')}\n"
            f"Username: @{user_data.get('username', '-')}\n"
            f"Баланс: {user_data.get('balance', 0)} ₽\n"
            f"Статус: {'Администратор' if user_data.get('is_admin') else 'Пользователь'}\n"
            f"Дата регистрации: {user_data.get('created_at', '-')[:10]}"
        )

        await callback.message.edit_text(
            profile_text,
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="◀️ Назад", callback_data="back_menu")]
                ]
            ),
        )
    except Exception as exc:
        logger.error("Ошибка при получении профиля", exc_info=exc)
        await callback.answer(
            "❌ Ошибка при загрузке профиля. Попробуйте позже.", show_alert=True
        )


@protected_router.callback_query(F.data == "balance")
async def balance_callback(callback: types.CallbackQuery, auth_headers: dict):
    """Показать баланс и историю"""
    try:
        # Запрашиваем баланс
        user_data = await http_client.get(
            f"/user/telegram/{callback.from_user.id}", user_id=callback.from_user.id
        )

        balance = user_data.get("balance", 0)
        total_spent = user_data.get("total_spent", 0)

        balance_text = (
            f"💰 <b>Ваш баланс</b>\n\n"
            f"Текущий баланс: <b>{balance} ₽</b>\n"
            f"Всего потрачено: {total_spent} ₽\n\n"
            f"Для пополнения баланса нажмите кнопку ниже."
        )

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="💳 Пополнить баланс", callback_data="top_up"
                    )
                ],
                [
                    InlineKeyboardButton(
                        text="📜 История операций", callback_data="history"
                    )
                ],
                [InlineKeyboardButton(text="◀️ Назад", callback_data="back_menu")],
            ]
        )

        await callback.message.edit_text(
            balance_text, parse_mode="HTML", reply_markup=keyboard
        )

    except Exception as exc:
        logger.error("Ошибка при получении баланса", exc_info=exc)
        await callback.answer("❌ Ошибка при загрузке баланса.", show_alert=True)


@protected_router.callback_query(F.data == "my_keys")
async def my_keys_callback(callback: types.CallbackQuery, auth_headers: dict):
    """Показать активные VPN ключи"""
    try:
        # Запрашиваем ключи пользователя
        keys = await http_client.get(
            f"/keys/user/{callback.from_user.id}", user_id=callback.from_user.id
        )

        if not keys:
            text = (
                "🔑 <b>Мои VPN ключи</b>\n\n"
                "У вас пока нет активных ключей.\n"
                "Нажмите 'Купить VPN' для приобретения."
            )
        else:
            text = "🔑 <b>Мои VPN ключи</b>\n\n"
            for i, key in enumerate(keys[:5], 1):  # Показываем до 5 ключей
                status = "✅ Активен" if key["is_active"] else "❌ Неактивен"
                expires = key.get("expires_at", "Бессрочно")
                text += (
                    f"{i}. {key['name']}\n"
                    f"   Статус: {status}\n"
                    f"   Истекает: {expires}\n\n"
                )

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="➕ Купить VPN", callback_data="buy_vpn")],
                [InlineKeyboardButton(text="◀️ Назад", callback_data="back_menu")],
            ]
        )

        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)

    except Exception as exc:
        logger.error("Ошибка при получении ключей", exc_info=exc)
        await callback.answer("❌ Ошибка при загрузке ключей.", show_alert=True)


@protected_router.callback_query(F.data == "back_menu")
async def back_to_menu(callback: types.CallbackQuery):
    """Вернуться в главное меню"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="👤 Профиль", callback_data="profile"),
                InlineKeyboardButton(text="💰 Баланс", callback_data="balance"),
            ],
            [
                InlineKeyboardButton(text="🔑 Мои ключи", callback_data="my_keys"),
                InlineKeyboardButton(text="➕ Купить VPN", callback_data="buy_vpn"),
            ],
            [
                InlineKeyboardButton(text="💬 Поддержка", callback_data="support"),
                InlineKeyboardButton(text="ℹ️ О сервисе", callback_data="about"),
            ],
        ]
    )

    await callback.message.edit_text(
        "📱 Главное меню\n\nВыберите нужный раздел:", reply_markup=keyboard
    )
