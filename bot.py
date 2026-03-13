"""
Telegram Bot for Online School
Main bot file with basic command handlers
"""

import asyncio
import logging
import os
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton, InputMediaPhoto
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, Defaults, MessageHandler, filters
from telegram.constants import ChatMemberStatus, ParseMode
from telegram.error import TelegramError, BadRequest, Forbidden
from config import BOT_TOKEN, ADMIN_ID

# Thread pool executor for file I/O operations
_executor = ThreadPoolExecutor(max_workers=4)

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

# Main menu image path (COMPRESSED for speed!)
MAIN_MENU_IMAGE_PATH = "materials/main_page_compressed.jpg"

# Предзагруженные file_id для МГНОВЕННОЙ отправки (заполнится после preload_files.py)
PRELOADED_FILES = {}

async def safe_edit_or_reply(query, text: str, reply_markup=None) -> None:
    """Try to edit the current message, fallback to sending a new one."""
    try:
        await query.edit_message_text(text, reply_markup=reply_markup)
    except Exception as e:
        logger.warning(f"Could not edit message, sending new one: {e}")
        await query.message.reply_text(text, reply_markup=reply_markup)

async def safe_answer(query) -> None:
    """Answer callback queries safely (ignore 'too old' errors)."""
    try:
        await query.answer()
    except BadRequest as e:
        # Happens if callback is too old; don't crash the handler
        logger.warning(f"Callback answer failed: {e}")
    except Exception as e:
        logger.warning(f"Callback answer error: {e}")

async def safe_delete_message(bot, chat_id: int, message_id: int | None) -> None:
    """Delete message if it exists; ignore errors."""
    if not message_id:
        return
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception as e:
        logger.warning(f"Could not delete message {message_id}: {e}")

async def clear_current_screen(update: Update, context: ContextTypes.DEFAULT_TYPE, keep_message_id: int | None = None) -> None:
    """Delete current screen message unless it should be kept."""
    user_id = update.effective_user.id
    current_id = context.user_data.get(f'current_screen_{user_id}')
    if current_id and current_id != keep_message_id:
        await safe_delete_message(context.bot, update.effective_chat.id, current_id)
    if keep_message_id:
        context.user_data[f'current_screen_{user_id}'] = keep_message_id
    else:
        context.user_data.pop(f'current_screen_{user_id}', None)

async def send_new_screen_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> int:
    """Delete current screen and send a new text screen."""
    user_id = update.effective_user.id
    await clear_current_screen(update, context)
    msg = await update.effective_message.reply_text(text, reply_markup=reply_markup)
    context.user_data[f'current_screen_{user_id}'] = msg.message_id
    return msg.message_id

async def upsert_photo_menu(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    key: str,
    photo_path: str,
    caption: str,
    reply_markup: InlineKeyboardMarkup,
) -> int | None:
    """Edit existing photo menu caption/buttons or send a new photo message."""
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    message_id = context.user_data.get(key)
    bot = context.bot

    if message_id:
        try:
            await bot.edit_message_caption(
                chat_id=chat_id,
                message_id=message_id,
                caption=caption,
                reply_markup=reply_markup,
            )
            return message_id
        except Exception as e:
            logger.warning(f"Could not edit menu message {message_id}: {e}")
            await safe_delete_message(bot, chat_id, message_id)
            context.user_data.pop(key, None)

    cached_file_id = context.bot_data.get(f"file_id:{photo_path}")
    if cached_file_id:
        msg = await bot.send_photo(
            chat_id=chat_id,
            photo=cached_file_id,
            caption=caption,
            reply_markup=reply_markup,
        )
        context.user_data[key] = msg.message_id
        return msg.message_id

    if os.path.exists(photo_path):
        with open(photo_path, "rb") as img_file:
            msg = await bot.send_photo(
                chat_id=chat_id,
                photo=img_file,
                caption=caption,
                reply_markup=reply_markup,
            )
        context.user_data[key] = msg.message_id
        if msg.photo:
            context.bot_data[f"file_id:{photo_path}"] = msg.photo[-1].file_id
        return msg.message_id

    logger.error(f"Menu image NOT FOUND: {photo_path}")
    msg = await update.effective_message.reply_text(caption, reply_markup=reply_markup)
    context.user_data[key] = msg.message_id
    return msg.message_id


async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, from_callback: bool = False) -> None:
    """Show main menu after successful subscription check with photo (optimized)."""
    user = update.effective_user
    user_first_name = user.first_name if user.first_name else "друг"
    
    message_text = (
        f"What's up, {user_first_name}? \n\n"
        "Здесь ты можешь:\n"
        "<i>👉🏻 посмотреть отзывы о нашей ответственной и качественной работе 🫶</i>\n\n"
        "<i>👉🏻 ознакомиться с нашими преподавателями 🧑‍🏫</i>\n\n"
        "<i>👉🏻 получить качественные материалы для изучения языка 📝</i>\n\n"
        "<i>👉🏻 записаться на занятия и начать свой путь в лучшие вузы РФ 🏆</i>\n\n"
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
        [InlineKeyboardButton("🫶 Бесплатная консультация 🫶", callback_data="free_lesson")],
        [InlineKeyboardButton("Задать вопрос ✏️", callback_data="ask_question")],
        [InlineKeyboardButton("О нас 🛋️", callback_data="about")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    chat_id = update.effective_chat.id
    bot = context.bot
    user_id = update.effective_user.id
    
    # Delete current screen if navigating from callback (keep chat clean)
    if from_callback:
        await clear_current_screen(update, context)
    
    # OPTIMIZED: Check preloaded file_id first, then cached
    cached_file_id = PRELOADED_FILES.get('main_menu') or context.bot_data.get(f"file_id:{MAIN_MENU_IMAGE_PATH}")
    
    try:
        sent_msg = None
        if cached_file_id:
            # Use cached file_id (INSTANT! < 0.5s)
            if from_callback:
                sent_msg = await bot.send_photo(
                    chat_id=chat_id,
                    photo=cached_file_id,
                    caption=message_text,
                    reply_markup=reply_markup
                )
            else:
                sent_msg = await update.message.reply_photo(
                    photo=cached_file_id,
                    caption=message_text,
                    reply_markup=reply_markup
                )
        elif os.path.exists(MAIN_MENU_IMAGE_PATH):
            # First time - upload photo and cache file_id
            logger.info(f"Uploading main menu photo for first time: {MAIN_MENU_IMAGE_PATH}")
            with open(MAIN_MENU_IMAGE_PATH, "rb") as img_file:
                if from_callback:
                    sent_msg = await bot.send_photo(
                        chat_id=chat_id,
                        photo=img_file,
                        caption=message_text,
                        reply_markup=reply_markup
                    )
                else:
                    sent_msg = await update.message.reply_photo(
                        photo=img_file,
                        caption=message_text,
                        reply_markup=reply_markup
                    )
            # Cache the file_id for instant future use
            if sent_msg and sent_msg.photo:
                context.bot_data[f"file_id:{MAIN_MENU_IMAGE_PATH}"] = sent_msg.photo[-1].file_id
                logger.info(f"Cached file_id for {MAIN_MENU_IMAGE_PATH}")
        else:
            # Fallback to text if photo not found
            logger.warning(f"Main menu photo not found: {MAIN_MENU_IMAGE_PATH}")
            if from_callback:
                sent_msg = await bot.send_message(chat_id=chat_id, text=message_text, reply_markup=reply_markup)
            else:
                sent_msg = await update.message.reply_text(message_text, reply_markup=reply_markup)
        
        # Save the main menu message to current screen
        if sent_msg:
            context.user_data[f'current_screen_{user_id}'] = sent_msg.message_id
    except Exception as e:
        logger.error(f"Error sending main menu: {e}", exc_info=True)
        # Emergency fallback to text
        if from_callback:
            await bot.send_message(chat_id=chat_id, text=message_text, reply_markup=reply_markup)
        else:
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
            # Send file directly without reading into memory (more efficient)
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
    await safe_answer(query)
    
    user_id = query.from_user.id
    bot = context.bot
    
    is_subscribed_english = False
    is_subscribed_academy = False
    error_message = None
    
    # Check subscriptions to both channels in parallel
    async def check_channel(channel_name):
        try:
            member = await bot.get_chat_member(channel_name, user_id)
            return member.status in [
                ChatMemberStatus.MEMBER,
                ChatMemberStatus.ADMINISTRATOR,
                ChatMemberStatus.OWNER
            ], None
        except (BadRequest, Forbidden) as e:
            logger.error(f"Error checking {channel_name}: {e}", exc_info=True)
            error_msg = (
                f"❌ Ошибка: Бот не является администратором канала {channel_name}\n\n"
                "Пожалуйста, добавьте бота в администраторы канала для проверки подписки.\n\n"
                "Как добавить бота в администраторы:\n"
                "1. Откройте канал\n"
                "2. Настройки → Администраторы\n"
                "3. Добавить администратора → выберите бота"
            )
            return False, error_msg
        except Exception as e:
            logger.error(f"Unexpected error checking {channel_name}: {e}", exc_info=True)
            return False, f"Ошибка при проверке {channel_name}: {str(e)}"
    
    # Run both checks in parallel
    results = await asyncio.gather(
        check_channel(CHANNEL_ENGLISH),
        check_channel(CHANNEL_ACADEMY)
    )
    
    is_subscribed_english, error_english = results[0]
    is_subscribed_academy, error_academy = results[1]
    
    # Check for errors
    if error_english:
        error_message = error_english
    elif error_academy:
        error_message = error_academy
    
    # If there was an error, show error message
    if error_message:
        await safe_edit_or_reply(query, error_message)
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

        await safe_edit_or_reply(query, message_text, reply_markup=reply_markup)


async def show_reviews(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show reviews page with buttons."""
    query = update.callback_query
    await safe_answer(query)

    # Delete current screen to keep chat clean
    await clear_current_screen(update, context)
    
    message_text = (
        "Здесь ты можешь прочитать отзывы о нашей работе👇\n\n"
        "И сразу, вдохновившись ими, записаться на бесплатное занятие! ❤️"
    )
    
    # Create inline keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("Читать отзывы 📝", url="https://telegra.ph/Samye-chestnye-otzyvy-ot-samyh-luchshih-uchenikov-01-12")],
        [InlineKeyboardButton("🫶 Бесплатная консультация 🫶", callback_data="join")],
        [InlineKeyboardButton("Домой 🏠", callback_data="home")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send reviews message and save to current screen
    user_id = update.effective_user.id
    msg = await query.message.reply_text(message_text, reply_markup=reply_markup)
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def show_ask_question(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show FAQ prompt and allow writing a question to manager."""
    query = update.callback_query
    await safe_answer(query)

    await clear_current_screen(update, context)

    user_id = update.effective_user.id

    message_text = (
        "Мы разместили ответы на самые частые вопросы на нашем сайте 👈\n\n"
        "Если же вы не смогли найти свой вопрос, <b>нажмите на кнопку ниже</b> и напишите свой вопрос!\n"
        "<i>Мы свяжемся с вами в течение получаса ✏️</i>"
    )

    keyboard = [
        [InlineKeyboardButton("Задать свой вопрос!", callback_data="ask_question_write")],
        [InlineKeyboardButton("Домой 🏠", callback_data="home")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    msg = await query.message.reply_text(message_text, reply_markup=reply_markup)
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def start_ask_question_write(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Ask user to type their question (next message)."""
    query = update.callback_query
    await safe_answer(query)

    await clear_current_screen(update, context)

    user_id = update.effective_user.id
    context.user_data[f'awaiting_question_{user_id}'] = True

    message_text = (
        "Напишите ваш вопрос одним сообщением в этот чат.\n\n"
        "<i>Мы свяжемся с вами в течение получаса ✏️</i>"
    )
    keyboard = [[InlineKeyboardButton("Домой 🏠", callback_data="home")]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    msg = await query.message.reply_text(message_text, reply_markup=reply_markup)
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def handle_user_question_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Forward user's typed question to admin with user details."""
    if not update.message or not update.effective_user:
        return

    user = update.effective_user
    user_id = user.id

    if not context.user_data.get(f'awaiting_question_{user_id}'):
        return

    question_text = (update.message.text or "").strip()
    if not question_text:
        return

    context.user_data.pop(f'awaiting_question_{user_id}', None)

    username = f"@{user.username}" if user.username else "Нет username"
    first_name = user.first_name if user.first_name else "Не указано"
    last_name = user.last_name if user.last_name else "Не указано"
    language = user.language_code if user.language_code else "Не указан"

    admin_message = (
        "❓ <b>НОВЫЙ ВОПРОС ОТ ПОЛЬЗОВАТЕЛЯ</b>\n\n"
        f"<b>User ID:</b> <code>{user_id}</code>\n"
        f"<b>Username:</b> {username}\n"
        f"<b>Имя:</b> {first_name}\n"
        f"<b>Фамилия:</b> {last_name}\n"
        f"<b>Язык:</b> {language}\n\n"
        f"<b>Вопрос:</b>\n{question_text}\n\n"
        f"<i>Профиль:</i> tg://user?id={user_id}"
    )

    if ADMIN_ID:
        try:
            await context.bot.send_message(chat_id=ADMIN_ID, text=admin_message)
        except Exception as e:
            logger.error(f"❌ Failed to send question to admin: {e}", exc_info=True)

    await send_new_screen_text(
        update,
        context,
        "Спасибо! Мы получили ваш вопрос и свяжемся с вами в течение получаса ✏️",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Домой 🏠", callback_data="home")]]),
    )


async def handle_home(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Return to main menu and clean up previous messages."""
    query = update.callback_query
    await safe_answer(query)
    
    # show_main_menu will handle screen clearing
    await show_main_menu(update, context, from_callback=True)


async def handle_join(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle join button - redirect to free consultation page."""
    # Simply call the free consultation page
    await show_free_consultation(update, context)


async def show_lessons(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show lessons/classes information."""
    query = update.callback_query
    await safe_answer(query)
    
    # Delete current screen to keep chat clean
    await clear_current_screen(update, context)
    
    user_id = update.effective_user.id
    
    message_text = (
        "<b>Наши уроки создаются с упором на лучший результат 🚀</b>\n\n"
        "Забудь про нудные занятия, ощущение неэффективности и скуку. "
        "<i>Ты привык к тому, что подготовка к экзаменам - это лишь нарешивание заданий,</i> "
        "но в <b><i>USCHOOL</i></b> мы:\n\n"
        "- проводим интерактивные занятия, где каждый имеет шанс проявить себя  🙌🏻\n\n"
        "- готовим интересные материалы по которым НЕ скучно заниматься 📝\n\n"
        "- предоставляем доступ к авторской теории, составленной до мельчайших подробностей 📚\n\n"
        "- 24/7 отвечаем на твои вопросы и помогаем наверстать и лучше понять темы 🧑‍🏫\n\n"
        "<b>Кстати, это все мы показываем и рассказываем на бесплатной консультации </b>👇"
    )
    
    # Create keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("🫶 Бесплатная консультация 🫶", callback_data="free_lesson")],
        [InlineKeyboardButton("Домой 🏠", callback_data="home")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send message and save to current screen
    msg = await query.message.reply_text(message_text, reply_markup=reply_markup)
    context.user_data[f'current_screen_{user_id}'] = msg.message_id
    logger.info("✅ Lessons page sent")


async def show_free_consultation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show free consultation information."""
    query = update.callback_query
    await safe_answer(query)
    
    # Delete current screen to keep chat clean
    await clear_current_screen(update, context)
    
    user_id = update.effective_user.id
    
    message_text = (
        "<b>Сколько стоят занятия? Как записаться? В какое время и как часто проходят уроки?</b>\n\n"
        "Мы понимаем - <i>у вас много вопросов</i>. Специально для этого у нас доступна <b>бесплатная консультация</b>, где:\n\n"
        "<i>→ мы пообщаемся в дружеской атмосфере и обсудим все ваши вопросы 🤔\n\n"
        "→ порешаем интересные задания и оценим ваш уровень 😉\n\n"
        "→ расскажем о всех плюшках и бонусах 🌟\n\n"
        "→ распределим в группу с нашими самыми лучшими учениками 🥇</i>\n\n"
        "И, еще раз, мы с тобой ради результата, не денег\n"
        "Никаких продаж, помни это!\n\n"
        "<b>Выбирай свободное время 👇</b>"
    )
    
    # Create keyboard with time selection buttons (placeholder for now)
    keyboard = [
        [InlineKeyboardButton("Выбрать время ✏️", callback_data="book_consultation")],
        [InlineKeyboardButton("Домой 🏠", callback_data="home")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send message and save to current screen
    msg = await query.message.reply_text(message_text, reply_markup=reply_markup)
    context.user_data[f'current_screen_{user_id}'] = msg.message_id
    logger.info("✅ Free consultation page sent")


async def show_about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show about us information."""
    query = update.callback_query
    await safe_answer(query)
    
    # Delete current screen to keep chat clean
    await clear_current_screen(update, context)
    
    user_id = update.effective_user.id
    
    message_text = (
        "<b>НЕ ОЧЕРЕДНАЯ ОНЛАЙН-ШКОЛА</b> ❌\n\n"
        "Об этом трубит каждый, кому не лень, но мы не будем говорить, мы покажем:\n\n"
        "- никаких групп по 50 человек, <i>мы фокусируемся на результате</i>, поэтому в самом начале нашего пути вы проходите <b>тестирование</b>, после которого мы определяем вас в <i>персональную группу от 3 до 7 человек под ваш уровень!</i> 🏠\n\n"
        "- у нас нет <i>неопытных кураторов и долгих ответов в течение нескольких дней</i>. Для разбора вашего вопроса с вами <b>ЛИЧНО</b> связывается учитель и, основываясь на ваших знаниях, объясняет темы, с которыми у вас возникают трудности 🧑‍🏫\n\n"
        "- вы не стоите на месте и <b>САМИ</b> видите прогресс. Каждый месяц вы имеете право написать тест и перейти на уровень выше в <i>более сильную группу</i> 😉\n\n"
        "<b>Как проходят наши занятия? 😲</b>\n\n"
        "Мы работаем онлайн, в группах от <b>3 до 7 человек</b>. Группы формируем по уровню - можешь прийти как с А1, так и с В1📚\n\n"
        "Занятие длится 1-1.5 часа и проходит на интерактивной доске — мы создаем материалы так, чтобы <b>максимально разнообразить процесс обучения</b> 😇\n\n"
        "После каждого занятия вы получаете <b>конспект</b>, а также <b>домашнее задание</b>, специально подготовленное под ваши нужды 📝\n\n"
        "<b>БОЛЕЕ ТОГО</b> 👇\n\n"
        "Мы практикуем все части экзамена. Но не по шаблону <i>\"сегодня аудирование, завтра чтение\"</i>. Мы смотрим, где у тебя проблемы, и фокусируемся на них. Если западает грамматика — больше времени на неё. Если writing — разбираем структуру и типичные ошибки 📝\n\n"
        "Раз в месяц проводим <i>memory training</i> - отдельное занятие, где учим запоминать слова и конструкции быстрее. Мнемоника, техники повторения, всё что работает. Потому что мы понимаем, что учить по 50 слов в неделю - это <b>ад</b>, если делать это в лоб 😔"
    )
    
    # Create keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("🫶 Бесплатная консультация 🫶", callback_data="free_lesson")],
        [InlineKeyboardButton("Домой 🏠", callback_data="home")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send message and save to current screen
    msg = await query.message.reply_text(message_text, reply_markup=reply_markup)
    context.user_data[f'current_screen_{user_id}'] = msg.message_id
    logger.info("✅ About page sent")


async def show_materials(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show materials page with photo (optimized). Clean up previous materials first."""
    query = update.callback_query
    await safe_answer(query)
    
    # Delete ALL previous menus/materials
    await delete_all_menus(update, context)
    
    message_text = (
        "У нас для тебя есть множество авторских материалов, которые мы создавали с душой ❤️\n\n"
        "Выбери подходящий 👇"
    )
    
    # Create inline keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("Сборник разговорных фраз 🗣️", callback_data="phrases")],
        [InlineKeyboardButton("ТОП-25 Вузов РФ 🏫", callback_data="top25")],
        [InlineKeyboardButton("Writing books📚", callback_data="writing")],
        [InlineKeyboardButton("Magazines 📰", callback_data="magazines")],
        [InlineKeyboardButton("Домой 🏠", callback_data="home")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    bot = context.bot
    
    # COMPRESSED PHOTO PATH for SPEED!
    materials_photo_path = os.path.join("materials", "материалы_фото_compressed.jpg")
    
    # OPTIMIZED: Check preloaded file_id first, then cached
    cached_file_id = PRELOADED_FILES.get('materials_menu') or context.bot_data.get(f"file_id:{materials_photo_path}")
    
    try:
        if cached_file_id:
            # Use cached file_id (INSTANT!)
            logger.info("Using cached file_id for materials photo")
            msg = await bot.send_photo(
                chat_id=chat_id,
                photo=cached_file_id,
                caption=message_text,
                reply_markup=reply_markup
            )
            logger.info(f"Materials menu sent successfully (cached), msg_id: {msg.message_id}")
        elif os.path.exists(materials_photo_path):
            # First time - upload photo and cache file_id
            file_size = os.path.getsize(materials_photo_path) / (1024 * 1024)  # MB
            logger.info(f"Uploading materials photo for first time: {materials_photo_path} ({file_size:.2f} MB)")
            
            with open(materials_photo_path, "rb") as img_file:
                msg = await bot.send_photo(
                    chat_id=chat_id,
                    photo=img_file,
                    caption=message_text,
                    reply_markup=reply_markup,
                    read_timeout=60,  # Extra timeout for large file
                    write_timeout=60
                )
            
            # Cache the file_id for instant future use
            if msg.photo:
                context.bot_data[f"file_id:{materials_photo_path}"] = msg.photo[-1].file_id
                logger.info(f"✅ Cached file_id for {materials_photo_path}, msg_id: {msg.message_id}")
        else:
            # Fallback to text if photo not found
            logger.error(f"❌ Materials photo NOT FOUND: {materials_photo_path}")
            logger.info(f"Current directory: {os.getcwd()}")
            logger.info(f"Materials directory exists: {os.path.exists('materials')}")
            msg = await bot.send_message(
                chat_id=chat_id,
                text=message_text + "\n\n<i>(Фото временно недоступно)</i>",
                reply_markup=reply_markup
            )
        
        # Store message ID to delete later
        context.user_data[f'materials_menu_{user_id}'] = msg.message_id
        logger.info(f"✅ Materials menu displayed successfully")
        
    except Exception as e:
        logger.error(f"❌ ERROR sending materials menu: {e}", exc_info=True)
        # Emergency fallback - ALWAYS send something
        try:
            msg = await bot.send_message(
                chat_id=chat_id,
                text=message_text + "\n\n<i>(Загружаем изображение...)</i>",
                reply_markup=reply_markup
            )
            context.user_data[f'materials_menu_{user_id}'] = msg.message_id
            logger.info("Emergency fallback message sent")
        except Exception as fallback_error:
            logger.error(f"CRITICAL: Even fallback failed: {fallback_error}")


async def delete_previous_materials(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Delete previous material messages (photo, document, writing text) if they exist."""
    user_id = update.effective_user.id
    bot = context.bot
    
    # Get stored message IDs for previous materials
    prev_photo_id = context.user_data.get(f'material_photo_{user_id}')
    prev_doc_id = context.user_data.get(f'material_doc_{user_id}')
    prev_writing_id = context.user_data.get(f'material_writing_{user_id}')
    
    # Delete messages in parallel
    async def delete_message(msg_id):
        if msg_id:
            try:
                await bot.delete_message(chat_id=update.effective_chat.id, message_id=msg_id)
            except Exception as e:
                logger.warning(f"Could not delete message {msg_id}: {e}")
    
    # Delete all messages in parallel
    await asyncio.gather(
        delete_message(prev_photo_id),
        delete_message(prev_doc_id),
        delete_message(prev_writing_id),
        return_exceptions=True
    )
    
    # Clear stored IDs
    context.user_data.pop(f'material_photo_{user_id}', None)
    context.user_data.pop(f'material_doc_{user_id}', None)
    context.user_data.pop(f'material_writing_{user_id}', None)


async def delete_all_menus(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Delete ALL menu messages (materials menu, reviews, etc.) to keep chat clean."""
    user_id = update.effective_user.id
    bot = context.bot
    chat_id = update.effective_chat.id
    
    # All possible menu message IDs
    materials_menu_id = context.user_data.get(f'materials_menu_{user_id}')
    reviews_menu_id = context.user_data.get(f'reviews_menu_{user_id}')
    lessons_menu_id = context.user_data.get(f'lessons_menu_{user_id}')
    about_menu_id = context.user_data.get(f'about_menu_{user_id}')
    consultation_menu_id = context.user_data.get(f'consultation_menu_{user_id}')
    
    # Material files (phrases, top25, writing, magazines)
    material_photo_id = context.user_data.get(f'material_photo_{user_id}')
    material_doc_id = context.user_data.get(f'material_doc_{user_id}')
    material_text_id = context.user_data.get(f'material_text_{user_id}')
    material_writing_id = context.user_data.get(f'material_writing_{user_id}')
    
    # Delete all messages in parallel
    async def delete_msg(msg_id):
        if msg_id:
            try:
                await bot.delete_message(chat_id=chat_id, message_id=msg_id)
            except Exception as e:
                logger.warning(f"Could not delete message {msg_id}: {e}")
    
    await asyncio.gather(
        delete_msg(materials_menu_id),
        delete_msg(reviews_menu_id),
        delete_msg(lessons_menu_id),
        delete_msg(about_menu_id),
        delete_msg(consultation_menu_id),
        delete_msg(material_photo_id),
        delete_msg(material_doc_id),
        delete_msg(material_text_id),
        delete_msg(material_writing_id),
        return_exceptions=True
    )
    
    # Clear all stored IDs
    context.user_data.pop(f'materials_menu_{user_id}', None)
    context.user_data.pop(f'reviews_menu_{user_id}', None)
    context.user_data.pop(f'lessons_menu_{user_id}', None)
    context.user_data.pop(f'about_menu_{user_id}', None)
    context.user_data.pop(f'consultation_menu_{user_id}', None)
    context.user_data.pop(f'material_photo_{user_id}', None)
    context.user_data.pop(f'material_doc_{user_id}', None)
    context.user_data.pop(f'material_text_{user_id}', None)
    context.user_data.pop(f'material_writing_{user_id}', None)


async def handle_phrases(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send phrases collection: cover image and Yandex.Disk link (FAST!)."""
    query = update.callback_query
    await safe_answer(query)
    
    # Delete previous materials if they exist
    await delete_previous_materials(update, context)

    user_id = update.effective_user.id
    
    # Path to cover image
    image_path = os.path.join("materials", "Обложка_словарь.png")

    # Create keyboard with download and back buttons
    keyboard = [
        [InlineKeyboardButton("Скачать 📥", url="https://disk.yandex.ru/d/WDh3HMzOMipruQ")],
        [InlineKeyboardButton("Назад ⏪", callback_data="materials")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Send photo first (cached file_id for speed)
    if os.path.exists(image_path):
        cached_file_id = PRELOADED_FILES.get('phrases_cover') or context.bot_data.get(f"file_id:{image_path}")
        if cached_file_id:
            photo_msg = await context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=cached_file_id,
                reply_markup=reply_markup,
            )
        else:
            with open(image_path, "rb") as img_file:
                photo_msg = await context.bot.send_photo(
                    chat_id=update.effective_chat.id,
                    photo=img_file,
                    reply_markup=reply_markup,
                )
            if photo_msg.photo:
                context.bot_data[f"file_id:{image_path}"] = photo_msg.photo[-1].file_id
        context.user_data[f'material_photo_{user_id}'] = photo_msg.message_id
    else:
        logger.warning(f"Image file not found: {image_path}")
    
    # Send text message with caption and link
    message_text = (
        "<b>Собрали для вас лучшие разговорные фразы, которые всегда используют носители! 😲</b>\n\n"
        "Он поможет тебе не говорить yes/no на каждый вопрос, а отвечать как коренной иностранец))"
    )
    
    text_msg = await query.message.reply_text(
        message_text,
        reply_markup=reply_markup
    )
    context.user_data[f'material_text_{user_id}'] = text_msg.message_id
    logger.info("✅ Phrases sent with Yandex.Disk link (instant!)")


async def handle_top25(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send TOP-25 universities: cover image and PDF file."""
    query = update.callback_query
    await safe_answer(query)
    
    # Delete previous materials if they exist
    await delete_previous_materials(update, context)

    user_id = update.effective_user.id
    
    # Paths to materials
    image_path = os.path.join("materials", "Обложка_вуз.png")
    pdf_path = os.path.join("materials", "ТОП 25 университетов России by USCHOOL.pdf")

    # Create keyboard with "Back" button
    back_keyboard = [[InlineKeyboardButton("Назад ⏪", callback_data="materials")]]
    back_reply_markup = InlineKeyboardMarkup(back_keyboard)

    # Send photo first (cached file_id for speed)
    if os.path.exists(image_path):
        cached_file_id = context.bot_data.get(f"file_id:{image_path}")
        if cached_file_id:
            photo_msg = await context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=cached_file_id,
                reply_markup=back_reply_markup,
            )
        else:
            with open(image_path, "rb") as img_file:
                photo_msg = await context.bot.send_photo(
                    chat_id=update.effective_chat.id,
                    photo=img_file,
                    reply_markup=back_reply_markup,
                )
            if photo_msg.photo:
                context.bot_data[f"file_id:{image_path}"] = photo_msg.photo[-1].file_id
        context.user_data[f'material_photo_{user_id}'] = photo_msg.message_id
    else:
        logger.warning(f"Image file not found: {image_path}")

    # Send text message with caption and Yandex.Disk link
    message_text = (
        "<b>Мы знаем, как тяжело определиться с вузом для поступления..</b> "
        "<i>Постоянный стресс и неопределенность</i> не только отвлекают от подготовки к экзамену, "
        "но и пагубно влияют на <b>ВАШЕ</b> состояние 😢\n\n"
        "Именно поэтому мы составили для вас файл с <b>лучшими университетами России</b> "
        "со всеми главными критериями, которые могут вам понадобиться! 😉"
    )
    
    # Update keyboard to include download link
    keyboard = [
        [InlineKeyboardButton("Скачать 📥", url="https://disk.yandex.ru/d/a4R1HUh5FFatsA")],
        [InlineKeyboardButton("Назад ⏪", callback_data="materials")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text_msg = await query.message.reply_text(
        message_text,
        reply_markup=reply_markup
    )
    context.user_data[f'material_text_{user_id}'] = text_msg.message_id
    logger.info("✅ TOP-25 sent with Yandex.Disk link (instant!)")


async def handle_writing(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send Writing books message with Yandex Disk link."""
    query = update.callback_query
    await safe_answer(query)
    
    # Delete previous materials if they exist
    await delete_previous_materials(update, context)

    user_id = update.effective_user.id
    
    # Message text with formatting
    message_text = (
        "Для кого то <b>Writing</b> - сущий пустяк, для кого-то <b>самая сложная часть</b> 😖\n\n"
        "<i>В любом случае, эти книги помогут вам научиться писать различные форматы Writing и проведут вас \"за ручку\" <b>с нуля до С1</b></i> 🚀"
    )
    
    # Create keyboard with "Забрать" button (link to Yandex Disk) and "Back" button
    keyboard = [
        [InlineKeyboardButton("Забрать 📥", url="https://disk.yandex.ru/d/vCxji0GO3gLfPQ")],
        [InlineKeyboardButton("Назад ⏪", callback_data="materials")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send message with buttons
    writing_msg = await query.message.reply_text(
        message_text,
        reply_markup=reply_markup
    )
    
    # Store message ID for future deletion
    context.user_data[f'material_writing_{user_id}'] = writing_msg.message_id


async def handle_magazines(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send Magazines message with Yandex Disk link."""
    query = update.callback_query
    await safe_answer(query)
    
    # Delete previous materials if they exist
    await delete_previous_materials(update, context)

    user_id = update.effective_user.id
    
    # Message text with formatting
    message_text = (
        "Статьи и журналы <b>всегда</b> были лучшим способом практики и изучения языка 🧑‍🏫\n\n"
        "<i>Именно поэтому собрали для вас более 7 журналов, которые можно читать и совершенствовать свой язык🎙️</i>"
    )
    
    # Create keyboard with "Забрать" button (link to Yandex Disk) and "Back" button
    keyboard = [
        [InlineKeyboardButton("Забрать 📥", url="https://disk.yandex.ru/d/wpBxAvwL2gEqvA")],
        [InlineKeyboardButton("Назад ⏪", callback_data="materials")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send message with buttons
    magazines_msg = await query.message.reply_text(
        message_text,
        reply_markup=reply_markup
    )
    
    # Store message ID for future deletion
    context.user_data[f'material_writing_{user_id}'] = magazines_msg.message_id


async def handle_book_consultation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle consultation booking: thank user and notify admin."""
    query = update.callback_query
    await safe_answer(query)
    
    user = update.effective_user
    user_id = user.id
    
    # Delete current screen to keep chat clean
    await clear_current_screen(update, context)
    
    # 1. Send thank you message to the user with contact info
    thank_you_message = (
        "Благодарим за выбор 🌟\n"
        "В ближайшее время мы с Вами свяжемся для назначения времени! ❤️\n\n"
        "Также, вы можете сами написать нам в <b>личные сообщения</b> на случай, если у вас стоит скрытый <i>никнейм профиля</i>: @uschool_manager ✏️"
    )
    
    keyboard = [
        [InlineKeyboardButton("Домой 🏠", callback_data="home")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send thank you message to user
    msg = await query.message.reply_text(thank_you_message, reply_markup=reply_markup)
    context.user_data[f'current_screen_{user_id}'] = msg.message_id
    
    # 2. Send notification to admin (if ADMIN_ID is set)
    if ADMIN_ID:
        # Gather all available user information
        username = f"@{user.username}" if user.username else "Нет username"
        first_name = user.first_name if user.first_name else "Не указано"
        last_name = user.last_name if user.last_name else "Не указано"
        language = user.language_code if user.language_code else "Не указан"
        
        # Create admin notification message
        admin_message = (
            "🔔 <b>НОВАЯ ЗАПИСЬ НА КОНСУЛЬТАЦИЮ!</b>\n\n"
            f"<b>User ID:</b> <code>{user_id}</code>\n"
            f"<b>Username:</b> {username}\n"
            f"<b>Имя:</b> {first_name}\n"
            f"<b>Фамилия:</b> {last_name}\n"
            f"<b>Язык:</b> {language}\n\n"
            f"<i>Профиль:</i> tg://user?id={user_id}"
        )
        
        try:
            # Send notification to admin
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=admin_message
            )
            logger.info(f"✅ Admin notified about booking from user {user_id}")
        except Exception as e:
            logger.error(f"❌ Failed to send notification to admin: {e}", exc_info=True)
    else:
        logger.warning("⚠️ ADMIN_ID not set - admin notification skipped")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /help is issued."""
    help_text = (
        "Available commands:\n"
        "/start - Start the bot\n"
        "/help - Show this help message\n"
    )
    await update.message.reply_text(help_text)


def main() -> None:
    """Start the bot with optimized settings."""
    from telegram.request import HTTPXRequest
    
    # OPTIMIZED: Custom request with larger connection pool and better timeouts
    request = HTTPXRequest(
        connection_pool_size=8,  # More parallel connections
        read_timeout=30.0,       # Enough for large files
        write_timeout=30.0,      # Faster uploads
        connect_timeout=10.0,    # Quick connection
        pool_timeout=5.0         # Fast pool access
    )
    
    defaults = Defaults(parse_mode=ParseMode.HTML)
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .defaults(defaults)
        .request(request)  # Use optimized request
        .build()
    )

    # Register handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(check_subscription, pattern="^check_subscription$"))
    application.add_handler(CallbackQueryHandler(show_reviews, pattern="^reviews$"))
    application.add_handler(CallbackQueryHandler(show_ask_question, pattern="^ask_question$"))
    application.add_handler(CallbackQueryHandler(start_ask_question_write, pattern="^ask_question_write$"))
    application.add_handler(CallbackQueryHandler(show_lessons, pattern="^lessons$"))
    application.add_handler(CallbackQueryHandler(show_about, pattern="^about$"))
    application.add_handler(CallbackQueryHandler(show_free_consultation, pattern="^free_lesson$"))
    application.add_handler(CallbackQueryHandler(handle_book_consultation, pattern="^book_consultation$"))
    application.add_handler(CallbackQueryHandler(handle_home, pattern="^home$"))
    application.add_handler(CallbackQueryHandler(handle_join, pattern="^join$"))
    application.add_handler(CallbackQueryHandler(show_materials, pattern="^materials$"))
    application.add_handler(CallbackQueryHandler(handle_phrases, pattern="^phrases$"))
    application.add_handler(CallbackQueryHandler(handle_top25, pattern="^top25$"))
    application.add_handler(CallbackQueryHandler(handle_writing, pattern="^writing$"))
    application.add_handler(CallbackQueryHandler(handle_magazines, pattern="^magazines$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_user_question_message))

    # Run the bot until the user presses Ctrl-C
    logger.info("Bot is starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == '__main__':
    main()
