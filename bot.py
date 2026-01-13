"""
Telegram Bot for Online School
Main bot file with basic command handlers
"""

import asyncio
import logging
import os
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.constants import ChatMemberStatus, ParseMode
from telegram.error import TelegramError, BadRequest, Forbidden
from config import BOT_TOKEN

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Channel usernames
CHANNEL_ENGLISH = "@uschool_english"
CHANNEL_ACADEMY = "@uschool_academy"

# Video file path
WELCOME_VIDEO_PATH = "animation_logo.mp4"


async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, from_callback: bool = False) -> None:
    """Show main menu after successful subscription check."""
    user = update.effective_user
    user_first_name = user.first_name if user.first_name else "друг"
    
    message_text = (
        f"What's up, {user_first_name}? \n\n"
        "Здесь ты можешь:\n"
        "👉🏻 посмотреть отзывы о нашей ответственной и качественной работе 🫶\n\n"
        "👉🏻 ознакомиться с нашими преподавателями 🧑‍🏫\n\n"
        "👉🏻 получить качественные материалы для изучения языка 📝\n\n"
        "👉🏻 записаться на занятия и начать свой путь в лучшие вузы РФ 🏆\n\n"
        "Ну чего же ты ждешь? Выбирай 👇"
    )
    
    # Create inline keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("Отзывы ⭐️", callback_data="reviews")],
        [
            InlineKeyboardButton("Наши уроки ✍️", callback_data="lessons"),
            InlineKeyboardButton("Преподаватели 🧑‍🏫", callback_data="teachers")
        ],
        [InlineKeyboardButton("Полезные материалы 📝", callback_data="materials")],
        [InlineKeyboardButton("❗️Бесплатное занятие❗️", callback_data="free_lesson")],
        [InlineKeyboardButton("О нас 🛋️", callback_data="about")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if from_callback:
        # When called from callback, send new message (can't edit video message)
        query = update.callback_query
        await query.message.reply_text(message_text, reply_markup=reply_markup)
    else:
        # When called from start command
        await update.message.reply_text(message_text, reply_markup=reply_markup)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /start is issued."""
    user_id = update.effective_user.id
    
    # Check if user has already passed subscription check
    if context.user_data.get(f'verified_{user_id}', False):
        # User already verified, show main menu
        await show_main_menu(update, context, from_callback=False)
        return
    
    # User hasn't been verified yet, show subscription check
    message_text = (
        "Привет, друг! 😁\n\n"
        "<b>USCHOOL - школа, где ты можешь найти все необходимое для успешного написания ОГЭ, ЕГЭ, Олимпиад</b>\n\n"
        "<i>Для получения материалов (ой как много материалов) и продолжения работы с ботом подпишись на наши основные каналы 👇</i>"
    )
    
    # Create inline keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("📚 USCHOOL English", url=f"https://t.me/{CHANNEL_ENGLISH[1:]}")],
        [InlineKeyboardButton("🎓 USCHOOL Academy", url=f"https://t.me/{CHANNEL_ACADEMY[1:]}")],
        [InlineKeyboardButton("✅ Я подписан!", callback_data="check_subscription")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send video with caption and buttons
    try:
        if os.path.exists(WELCOME_VIDEO_PATH):
            with open(WELCOME_VIDEO_PATH, 'rb') as video_file:
                await update.message.reply_video(
                    video=video_file,
                    caption=message_text,
                    reply_markup=reply_markup
                )
        else:
            # Fallback to text if video not found
            logger.warning(f"Video file not found: {WELCOME_VIDEO_PATH}")
            await update.message.reply_text(
                message_text,
                reply_markup=reply_markup
            )
    except Exception as e:
        logger.error(f"Error sending video: {e}", exc_info=True)
        # Fallback to text message if video fails
        await update.message.reply_text(
            message_text,
            reply_markup=reply_markup
        )


async def check_subscription(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Check if user is subscribed to both channels."""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    bot = context.bot
    
    is_subscribed_english = False
    is_subscribed_academy = False
    error_message = None
    
    # Check subscription to English channel
    try:
        member_english = await bot.get_chat_member(CHANNEL_ENGLISH, user_id)
        is_subscribed_english = member_english.status in [
            ChatMemberStatus.MEMBER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.OWNER
        ]
    except (BadRequest, Forbidden) as e:
        logger.error(f"Error checking {CHANNEL_ENGLISH}: {e}", exc_info=True)
        error_message = (
            f"❌ Ошибка: Бот не является администратором канала {CHANNEL_ENGLISH}\n\n"
            "Пожалуйста, добавьте бота в администраторы канала для проверки подписки.\n\n"
            "Как добавить бота в администраторы:\n"
            "1. Откройте канал\n"
            "2. Настройки → Администраторы\n"
            "3. Добавить администратора → выберите бота"
        )
    except Exception as e:
        logger.error(f"Unexpected error checking {CHANNEL_ENGLISH}: {e}", exc_info=True)
        error_message = f"Ошибка при проверке {CHANNEL_ENGLISH}: {str(e)}"
    
    # Check subscription to Academy channel
    if not error_message:
        try:
            member_academy = await bot.get_chat_member(CHANNEL_ACADEMY, user_id)
            is_subscribed_academy = member_academy.status in [
                ChatMemberStatus.MEMBER,
                ChatMemberStatus.ADMINISTRATOR,
                ChatMemberStatus.OWNER
            ]
        except (BadRequest, Forbidden) as e:
            logger.error(f"Error checking {CHANNEL_ACADEMY}: {e}", exc_info=True)
            error_message = (
                f"❌ Ошибка: Бот не является администратором канала {CHANNEL_ACADEMY}\n\n"
                "Пожалуйста, добавьте бота в администраторы канала для проверки подписки.\n\n"
                "Как добавить бота в администраторы:\n"
                "1. Откройте канал\n"
                "2. Настройки → Администраторы\n"
                "3. Добавить администратора → выберите бота"
            )
        except Exception as e:
            logger.error(f"Unexpected error checking {CHANNEL_ACADEMY}: {e}", exc_info=True)
            error_message = f"Ошибка при проверке {CHANNEL_ACADEMY}: {str(e)}"
    
    # If there was an error, show error message
    if error_message:
        await query.edit_message_text(error_message)
        return
    
    # Check subscription status
    if is_subscribed_english and is_subscribed_academy:
        # User is subscribed to both channels - save status and show main menu
        context.user_data[f'verified_{user_id}'] = True
        # Send new message with main menu (can't edit video message, so send new one)
        await show_main_menu(update, context, from_callback=True)
    else:
        # User is not subscribed to one or both channels
        missing_channels = []
        if not is_subscribed_english:
            missing_channels.append("USCHOOL English")
        if not is_subscribed_academy:
            missing_channels.append("USCHOOL Academy")
        
        message_text = (
            "❌ Ты ещё не подписан на все каналы!\n\n"
            f"Пожалуйста, подпишись на: {', '.join(missing_channels)}\n\n"
            "После подписки нажми кнопку 'Я подписан!' ещё раз."
        )
        
        # Recreate keyboard
        keyboard = [
            [InlineKeyboardButton("📚 USCHOOL English", url=f"https://t.me/{CHANNEL_ENGLISH[1:]}")],
            [InlineKeyboardButton("🎓 USCHOOL Academy", url=f"https://t.me/{CHANNEL_ACADEMY[1:]}")],
            [InlineKeyboardButton("✅ Я подписан!", callback_data="check_subscription")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(message_text, reply_markup=reply_markup)


async def show_reviews(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show reviews page with buttons."""
    query = update.callback_query
    await query.answer()
    
    message_text = (
        "Здесь ты можешь прочитать отзывы о нашей работе👇\n\n"
        "И сразу, вдохновившись ими, записаться на бесплатное занятие! ❤️"
    )
    
    # Create inline keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("Читать отзывы 📝", url="https://telegra.ph/Samye-chestnye-otzyvy-ot-samyh-luchshih-uchenikov-01-12")],
        [InlineKeyboardButton("Присоединиться 😉", callback_data="join")],
        [InlineKeyboardButton("Домой 🏠", callback_data="home")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(message_text, reply_markup=reply_markup)


async def handle_home(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Return to main menu."""
    query = update.callback_query
    await query.answer()
    
    # Show main menu by editing current message
    user = update.effective_user
    user_first_name = user.first_name if user.first_name else "друг"
    
    message_text = (
        f"What's up, {user_first_name}? \n\n"
        "Здесь ты можешь:\n"
        "👉🏻 посмотреть отзывы о нашей ответственной и качественной работе 🫶\n\n"
        "👉🏻 ознакомиться с нашими преподавателями 🧑‍🏫\n\n"
        "👉🏻 получить качественные материалы для изучения языка 📝\n\n"
        "👉🏻 записаться на занятия и начать свой путь в лучшие вузы РФ 🏆\n\n"
        "Ну чего же ты ждешь? Выбирай 👇"
    )
    
    # Create inline keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("Отзывы ⭐️", callback_data="reviews")],
        [
            InlineKeyboardButton("Наши уроки ✍️", callback_data="lessons"),
            InlineKeyboardButton("Преподаватели 🧑‍🏫", callback_data="teachers")
        ],
        [InlineKeyboardButton("Полезные материалы 📝", callback_data="materials")],
        [InlineKeyboardButton("❗️Бесплатное занятие❗️", callback_data="free_lesson")],
        [InlineKeyboardButton("О нас 🛋️", callback_data="about")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(message_text, reply_markup=reply_markup)


async def handle_join(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle join button (placeholder for now)."""
    query = update.callback_query
    await query.answer("Функция в разработке! Скоро будет доступна 😉")


async def show_materials(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show materials page with buttons."""
    query = update.callback_query
    await query.answer()
    
    message_text = (
        "У нас для тебя есть множество авторских материалов, которые мы создавали с душой ❤️\n\n"
        "Выбери подходящий 👇"
    )
    
    # Create inline keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("Сборник разговорных фраз 🗣️", callback_data="phrases")],
        [InlineKeyboardButton("ТОП-25 Вузов РФ", callback_data="top25")],
        [InlineKeyboardButton("Домой 🏠", callback_data="home")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(message_text, reply_markup=reply_markup)


async def handle_phrases(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle phrases collection button (placeholder for now)."""
    query = update.callback_query
    await query.answer("Функция в разработке! Скоро будет доступна 😉")


async def handle_top25(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle TOP-25 universities button (placeholder for now)."""
    query = update.callback_query
    await query.answer("Функция в разработке! Скоро будет доступна 😉")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /help is issued."""
    help_text = (
        "Available commands:\n"
        "/start - Start the bot\n"
        "/help - Show this help message\n"
    )
    await update.message.reply_text(help_text)


def main() -> None:
    """Start the bot."""
    # Create the Application
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .parse_mode(ParseMode.HTML)
        .build()
    )

    # Register handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(check_subscription, pattern="^check_subscription$"))
    application.add_handler(CallbackQueryHandler(show_reviews, pattern="^reviews$"))
    application.add_handler(CallbackQueryHandler(handle_home, pattern="^home$"))
    application.add_handler(CallbackQueryHandler(handle_join, pattern="^join$"))
    application.add_handler(CallbackQueryHandler(show_materials, pattern="^materials$"))
    application.add_handler(CallbackQueryHandler(handle_phrases, pattern="^phrases$"))
    application.add_handler(CallbackQueryHandler(handle_top25, pattern="^top25$"))

    # Run the bot until the user presses Ctrl-C
    logger.info("Bot is starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()

