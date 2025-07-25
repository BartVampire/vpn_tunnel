from aiogram import Router, types
from aiogram.filters import CommandStart, CommandObject
from aiogram.types import InlineKeyboardMarkup

router = Router(name="start_handler")


@router.message(CommandStart())
async def start_command(
    message: types.Message,
    command: CommandObject,
    auth_required: bool = False,
    auth_button: InlineKeyboardMarkup = None,
    auth_headers: dict = None,
):
    """
    Обработчик команды /start

    Показывает приветствие и статус аутентификации
    """
    user = message.from_user
    start_param = command.args  # Параметр из deep link

    # Проверяем, это возврат после аутентификации
    if start_param and start_param.startswith("auth_success_"):
        await message.answer(
            f"✅ Отлично, {user.username}!\n\n"
            "Вы успешно авторизованы. Теперь вам доступен весь функционал бота.\n\n"
            "Используйте /menu для просмотра доступных команд."
        )
        return

    # Обычное приветствие
    welcome_text = (
        f"👋 Добро пожаловать, {user.first_name}!\n\n"
        "Я бот для управления VPN сервисом.\n"
    )

    if auth_required and auth_button:
        welcome_text += (
            "\n🔒 Для доступа к функциям бота необходима авторизация.\n"
            "Это разовая процедура для обеспечения безопасности ваших данных."
        )
        await message.answer(welcome_text, reply_markup=auth_button)
    else:
        welcome_text += "\n✅ Вы авторизованы. Используйте /menu для начала работы."
        await message.answer(welcome_text)
