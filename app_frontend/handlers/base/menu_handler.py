from aiogram import types, Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

router = Router(name="menu_handler")


@router.message(Command("menu"))
async def menu_command(
    message: types.Message,
    auth_required: bool = False,
    auth_button: InlineKeyboardMarkup = None,
):
    """Главное меню"""
    if auth_required and auth_button:
        await message.answer(
            "🔒 Для доступа к меню необходима авторизация.", reply_markup=auth_button
        )
        return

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

    await message.answer(
        "📱 Главное меню\n\nВыберите нужный раздел:", reply_markup=keyboard
    )
