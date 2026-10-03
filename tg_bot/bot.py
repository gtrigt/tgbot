"""
Telegram Bot for Online School
Main bot file with basic command handlers
"""

import asyncio
import logging
import os
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton, InputFile, InputMediaPhoto, InputMediaVideo
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, Defaults, MessageHandler, filters
from telegram.constants import ChatAction, ChatMemberStatus, ParseMode
from telegram.error import TelegramError, BadRequest, Forbidden
from config import BOT_TOKEN, ADMIN_ID, CHANNEL_ENGLISH, MANAGER_CONTACT, ENV_FILE
from core import constants as C
from core import reviews as R
from core import texts as T

# Thread pool executor for file I/O operations
_executor = ThreadPoolExecutor(max_workers=4)

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

WELCOME_VIDEO_PATH = C.WELCOME_VIDEO_PATH
MAIN_MENU_IMAGE_PATH = C.MAIN_MENU_IMAGE_PATH

# Предзагруженные file_id для МГНОВЕННОЙ отправки (заполнится после preload_files.py)
PRELOADED_FILES = {}

async def safe_edit_or_reply(query, text: str, reply_markup=None) -> None:
    """Try to edit the current message, fallback to sending a new one."""
    try:
        await query.edit_message_text(text, reply_markup=reply_markup)
    except Exception as e:
        logger.warning(f"Could not edit message, sending new one: {e}")
        await query.message.reply_text(text, reply_markup=reply_markup)

async def safe_answer(query, toast: str | None = None) -> None:
    """Answer callback queries safely (ignore 'too old' errors)."""
    try:
        await query.answer(text=toast)
    except BadRequest as e:
        # Happens if callback is too old; don't crash the handler
        logger.warning(f"Callback answer failed: {e}")
    except Exception as e:
        logger.warning(f"Callback answer error: {e}")


async def show_typing(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show the 'typing...' indicator so long screens feel alive."""
    try:
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)
    except Exception as e:
        logger.warning(f"Could not send typing action: {e}")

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
            read_timeout=120,
            write_timeout=120,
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
                read_timeout=120,
                write_timeout=120,
            )
        context.user_data[key] = msg.message_id
        if msg.photo:
            context.bot_data[f"file_id:{photo_path}"] = msg.photo[-1].file_id
        return msg.message_id

    logger.error(f"Menu image NOT FOUND: {photo_path}")
    msg = await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=caption,
        reply_markup=reply_markup,
    )
    context.user_data[key] = msg.message_id
    return msg.message_id


async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, from_callback: bool = False) -> None:
    """Show main menu after successful subscription check with photo (optimized)."""
    user = update.effective_user
    user_first_name = user.first_name if user.first_name else "друг"
    message_text = T.main_menu(user_first_name)
    
    # Create inline keyboard with buttons
    keyboard = [
        [InlineKeyboardButton(C.BTN_COURSE, callback_data=C.CB_COURSE)],
        [InlineKeyboardButton("Отзывы ⭐️", callback_data=C.CB_REVIEWS)],
        [InlineKeyboardButton("Наши уроки ✍️", callback_data=C.CB_LESSONS)],
        [InlineKeyboardButton("Полезные материалы 📝", callback_data=C.CB_MATERIALS)],
        [InlineKeyboardButton(C.BTN_FREE_LESSON, callback_data=C.CB_FREE_LESSON)],
        [InlineKeyboardButton("Задать вопрос ✏️", callback_data=C.CB_ASK_QUESTION)],
        [InlineKeyboardButton(C.BTN_ABOUT, callback_data=C.CB_ABOUT)]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    chat_id = update.effective_chat.id
    bot = context.bot
    user_id = update.effective_user.id
    
    # Delete current screen if navigating from callback (keep chat clean)
    if from_callback:
        await delete_all_menus(update, context)
        await clear_current_screen(update, context)

    context.user_data.pop(f'consult_origin_{user_id}', None)
    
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
    await show_typing(update, context)
    await show_main_menu(update, context, from_callback=False)


async def check_subscription(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Check if user is subscribed to USCHOOL English channel.

    Dormant: no button leads here and the handler is not registered in main().
    Kept so the subscription gate can be switched back on.
    """
    query = update.callback_query
    await safe_answer(query)
    
    user_id = query.from_user.id
    bot = context.bot
    
    error_message = None
    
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
            error_msg = T.subscription_bot_not_admin(channel_name)
            return False, error_msg
        except Exception as e:
            logger.error(f"Unexpected error checking {channel_name}: {e}", exc_info=True)
            return False, f"Ошибка при проверке {channel_name}: {str(e)}"
    
    is_subscribed_english, error_english = await check_channel(CHANNEL_ENGLISH)
    
    if error_english:
        error_message = error_english
    
    # If there was an error, show error message
    if error_message:
        await safe_edit_or_reply(query, error_message)
        return
    
    # Check subscription status
    if is_subscribed_english:
        context.user_data[f'verified_{user_id}'] = True
        await show_main_menu(update, context, from_callback=True)
    else:
        message_text = T.subscription_failed()
        
        keyboard = [
            [InlineKeyboardButton("📚 USCHOOL English", url=f"https://t.me/{CHANNEL_ENGLISH[1:]}")],
            [InlineKeyboardButton("✅ Я подписан!", callback_data=C.CB_CHECK_SUBSCRIPTION)]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await safe_edit_or_reply(query, message_text, reply_markup=reply_markup)


def reviews_keyboard(index: int) -> InlineKeyboardMarkup:
    """Carousel controls plus the call-to-action buttons under every slide."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(C.BTN_REVIEW_PREV, callback_data=C.CB_REVIEW_PREV),
            InlineKeyboardButton(R.counter_label(index), callback_data=C.CB_REVIEW_COUNTER),
            InlineKeyboardButton(C.BTN_REVIEW_NEXT, callback_data=C.CB_REVIEW_NEXT),
        ],
        [InlineKeyboardButton(C.BTN_ALL_REVIEWS, url=C.REVIEWS_URL)],
        [InlineKeyboardButton(C.BTN_COURSE, callback_data=C.CB_COURSE)],
        [InlineKeyboardButton(C.BTN_FREE_LESSON, callback_data=C.CB_JOIN)],
        [InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)],
    ])


# A review video is uploaded from disk the first time. 30s is not enough for that.
_REVIEW_VIDEO_TIMEOUT = {
    "read_timeout": 180,
    "write_timeout": 180,
    "connect_timeout": 20,
    "pool_timeout": 10,
}


def cache_slide_file_id(context: ContextTypes.DEFAULT_TYPE, slide: R.ReviewSlide, msg) -> None:
    """Remember Telegram's file_id so the next slide flip is instant."""
    if slide.kind == "video" and msg.video:
        context.bot_data[f"file_id:{slide.path}"] = msg.video.file_id
    elif slide.kind == "photo" and msg.photo:
        context.bot_data[f"file_id:{slide.path}"] = msg.photo[-1].file_id


async def send_review_slide(update: Update, context: ContextTypes.DEFAULT_TYPE, index: int) -> None:
    """Send a carousel slide as a new message."""
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    bot = context.bot

    index = R.normalize(index)
    slide = R.get(index)
    reply_markup = reviews_keyboard(index)
    cached_file_id = context.bot_data.get(f"file_id:{slide.path}")
    msg = None

    try:
        if cached_file_id:
            if slide.kind == "video":
                msg = await bot.send_video(
                    chat_id=chat_id, video=cached_file_id,
                    caption=slide.caption, reply_markup=reply_markup,
                )
            else:
                msg = await bot.send_photo(
                    chat_id=chat_id, photo=cached_file_id,
                    caption=slide.caption, reply_markup=reply_markup,
                )
        elif os.path.exists(slide.path):
            with open(slide.path, "rb") as media_file:
                if slide.kind == "video":
                    size = os.path.getsize(slide.path)
                    logger.info("Uploading review video %s (%s bytes)", slide.path, size)
                    msg = await bot.send_video(
                        chat_id=chat_id,
                        video=InputFile(media_file, filename=os.path.basename(slide.path)),
                        caption=slide.caption,
                        reply_markup=reply_markup,
                        supports_streaming=True,
                        **_REVIEW_VIDEO_TIMEOUT,
                    )
                else:
                    msg = await bot.send_photo(
                        chat_id=chat_id, photo=media_file,
                        caption=slide.caption, reply_markup=reply_markup,
                    )
            cache_slide_file_id(context, slide, msg)
        else:
            logger.warning(
                "Review media not found: %s (looked in %s)",
                slide.path,
                os.path.abspath(slide.path),
            )
            msg = await bot.send_message(chat_id=chat_id, text=slide.caption, reply_markup=reply_markup)
    except Exception as e:
        logger.error(f"Error sending review slide {index}: {e}", exc_info=True)
        msg = await bot.send_message(chat_id=chat_id, text=slide.caption, reply_markup=reply_markup)

    if msg:
        context.user_data[f'reviews_menu_{user_id}'] = msg.message_id
        context.user_data[f'review_index_{user_id}'] = index


async def show_reviews(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Open the reviews carousel on the first slide."""
    query = update.callback_query
    await safe_answer(query, C.TOAST_REVIEWS)

    await delete_all_menus(update, context)
    await clear_current_screen(update, context)

    remember_section(context, update.effective_user.id, C.CB_REVIEWS)
    await send_review_slide(update, context, 0)


async def flip_review(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Swap the media in place so the carousel does not spam the chat."""
    query = update.callback_query
    await safe_answer(query, C.TOAST_REVIEWS)

    user_id = update.effective_user.id
    step = 1 if query.data == C.CB_REVIEW_NEXT else -1
    index = R.normalize(context.user_data.get(f'review_index_{user_id}', 0) + step)
    slide = R.get(index)
    reply_markup = reviews_keyboard(index)

    cached_file_id = context.bot_data.get(f"file_id:{slide.path}")
    media_source = cached_file_id
    media_file = None
    if media_source is None:
        if not os.path.exists(slide.path):
            logger.warning(
                "Review media not found: %s (looked in %s)",
                slide.path,
                os.path.abspath(slide.path),
            )
            await send_review_slide(update, context, index)
            return
        media_file = open(slide.path, "rb")
        media_source = (
            InputFile(media_file, filename=os.path.basename(slide.path))
            if slide.kind == "video"
            else media_file
        )

    try:
        if slide.kind == "video":
            if not cached_file_id:
                logger.info(
                    "Uploading review video %s (%s bytes)",
                    slide.path,
                    os.path.getsize(slide.path),
                )
            media = InputMediaVideo(
                media=media_source,
                caption=slide.caption,
                supports_streaming=True,
            )
            edit_timeout = _REVIEW_VIDEO_TIMEOUT
        else:
            media = InputMediaPhoto(media=media_source, caption=slide.caption)
            edit_timeout = {}
        msg = await query.edit_message_media(
            media=media,
            reply_markup=reply_markup,
            **edit_timeout,
        )
        if not cached_file_id and hasattr(msg, "message_id"):
            cache_slide_file_id(context, slide, msg)
        context.user_data[f'review_index_{user_id}'] = index
    except Exception as e:
        logger.warning(f"Could not edit review media, resending: {e}")
        await safe_delete_message(context.bot, update.effective_chat.id, query.message.message_id)
        await send_review_slide(update, context, index)
    finally:
        if media_file:
            media_file.close()


async def handle_review_counter(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """The counter in the middle of the row is a label, not a real button."""
    query = update.callback_query
    user_id = update.effective_user.id
    index = context.user_data.get(f'review_index_{user_id}', 0)
    await safe_answer(query, f"Отзыв {R.counter_label(index)} ⭐️")


async def reset_screens(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Wipe whatever is on screen: plain screens, photo menus and carousel slides."""
    await delete_all_menus(update, context)
    await clear_current_screen(update, context)


async def show_ask_question(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show FAQ prompt and allow writing a question to manager."""
    query = update.callback_query
    await safe_answer(query)

    await reset_screens(update, context)

    user_id = update.effective_user.id

    message_text = (
        "Мы разместили ответы на самые частые вопросы на нашем сайте 👈\n\n"
        "Если же вы не смогли найти свой вопрос, <b>нажмите на кнопку ниже</b> и напишите свой вопрос!\n"
        "<i>Мы свяжемся с вами в течение получаса ✏️</i>"
    )

    keyboard = [
        [InlineKeyboardButton("Задать свой вопрос!", callback_data=C.CB_ASK_QUESTION_WRITE)],
        [InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)],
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
    keyboard = [[InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)]]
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
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)]]),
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


def remember_section(context: ContextTypes.DEFAULT_TYPE, user_id: int, section: str) -> None:
    """Remember the screen the user came from so 'Назад' can walk back to it."""
    context.user_data[f'consult_origin_{user_id}'] = section


def remember_schedule_origin(context: ContextTypes.DEFAULT_TYPE, user_id: int, section: str) -> None:
    """Remember which screen opened the schedule, so its 'Назад' returns there."""
    context.user_data[f'schedule_origin_{user_id}'] = section


def course_ege_keyboard() -> InlineKeyboardMarkup:
    """Buttons under the ЕГЭ tariff text. Emoji on these two sits after the words."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(C.BTN_CHOOSE_TARIFF, callback_data=C.CB_CHOOSE_TARIFF)],
            [InlineKeyboardButton(C.BTN_SCHEDULE, callback_data=C.CB_SCHEDULE)],
            [InlineKeyboardButton(C.BTN_FREE_LESSON, callback_data=C.CB_FREE_LESSON)],
            [
                InlineKeyboardButton(C.BTN_BACK, callback_data=C.CB_COURSE),
                InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME),
            ],
        ]
    )


def tariff_choice_keyboard(*, custom_emoji: bool = True) -> InlineKeyboardMarkup:
    """Replaces the ЕГЭ buttons in place. The message text stays as it is."""
    if custom_emoji:
        standard = InlineKeyboardButton(
            "Стандарт",
            callback_data=C.CB_TARIFF_STANDARD,
            icon_custom_emoji_id=C.EMOJI_BTN_TARIFF_STANDARD,
        )
        pro = InlineKeyboardButton(
            "Про",
            callback_data=C.CB_TARIFF_PRO,
            icon_custom_emoji_id=C.EMOJI_BTN_TARIFF_PRO,
        )
        vip = InlineKeyboardButton(
            "VIP",
            callback_data=C.CB_TARIFF_VIP,
            icon_custom_emoji_id=C.EMOJI_BTN_TARIFF_VIP,
        )
    else:
        standard = InlineKeyboardButton(C.BTN_TARIFF_STANDARD, callback_data=C.CB_TARIFF_STANDARD)
        pro = InlineKeyboardButton(C.BTN_TARIFF_PRO, callback_data=C.CB_TARIFF_PRO)
        vip = InlineKeyboardButton(C.BTN_TARIFF_VIP, callback_data=C.CB_TARIFF_VIP)
    return InlineKeyboardMarkup(
        [
            [standard],
            [pro],
            [vip],
            [InlineKeyboardButton(C.BTN_BACK, callback_data=C.CB_TARIFF_BACK)],
        ]
    )


async def show_course_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Ask which exam the user is preparing for before signing up for a course."""
    query = update.callback_query
    await safe_answer(query, C.TOAST_COURSE)

    await reset_screens(update, context)

    user_id = update.effective_user.id
    keyboard = [
        [
            InlineKeyboardButton(C.BTN_EGE, callback_data=C.CB_COURSE_EGE),
            InlineKeyboardButton(C.BTN_OGE, callback_data=C.CB_COURSE_OGE),
            InlineKeyboardButton(C.BTN_OLYMP, callback_data=C.CB_COURSE_OLYMP),
        ],
        [InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)],
    ]

    msg = await query.message.reply_text(T.course_menu(), reply_markup=InlineKeyboardMarkup(keyboard))
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def show_stub(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    section: str,
    back_callback: str,
) -> None:
    """Placeholder screen for sections whose content is not written yet."""
    query = update.callback_query
    await safe_answer(query, C.TOAST_SOON)

    await reset_screens(update, context)
    await show_typing(update, context)

    user_id = update.effective_user.id
    keyboard = [
        [InlineKeyboardButton(C.BTN_FREE_LESSON, callback_data=C.CB_FREE_LESSON)],
        [
            InlineKeyboardButton(C.BTN_BACK, callback_data=back_callback),
            InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME),
        ],
    ]

    msg = await query.message.reply_text(T.coming_soon(section), reply_markup=InlineKeyboardMarkup(keyboard))
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def show_course_ege(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """ЕГЭ tariff page. Custom emoji need Premium on the bot owner's account."""
    query = update.callback_query
    await safe_answer(query, C.TOAST_COURSE)

    await reset_screens(update, context)
    await show_typing(update, context)

    user_id = update.effective_user.id
    remember_section(context, user_id, C.CB_COURSE_EGE)
    remember_schedule_origin(context, user_id, C.CB_COURSE_EGE)
    try:
        msg = await query.message.reply_text(
            T.course_ege_page(),
            reply_markup=course_ege_keyboard(),
        )
    except BadRequest as e:
        # Without Premium Telegram rejects the whole message, custom emoji included.
        logger.warning("ЕГЭ page with custom emoji was rejected, sending fallback: %s", e)
        msg = await query.message.reply_text(
            T.course_ege_page(for_max=True),
            reply_markup=course_ege_keyboard(),
        )
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def show_course_oge(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await show_stub(update, context, "Подготовка к ОГЭ", C.CB_COURSE)


async def show_course_olymp(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await show_stub(update, context, "Подготовка к олимпиадам", C.CB_COURSE)


async def show_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await safe_answer(query)

    await reset_screens(update, context)
    await show_typing(update, context)

    user_id = update.effective_user.id
    back = context.user_data.get(f'schedule_origin_{user_id}', C.CB_LESSONS)
    remember_section(context, user_id, C.CB_SCHEDULE)
    keyboard = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(C.BTN_FREE_LESSON, callback_data=C.CB_FREE_LESSON)],
            [
                InlineKeyboardButton(C.BTN_BACK, callback_data=back),
                InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME),
            ],
        ]
    )
    caption = T.schedule_page()
    photo_path, photo_bytes = C.prepare_photo_jpeg(C.general_schedule_photo())
    logger.info(
        "Showing general schedule from %s (%s bytes prepared)",
        photo_path,
        len(photo_bytes) if photo_bytes else 0,
    )
    chat_id = update.effective_chat.id
    try:
        if not photo_bytes:
            raise FileNotFoundError(photo_path)
        msg = await context.bot.send_photo(
            chat_id=chat_id,
            photo=InputFile(photo_bytes, filename=os.path.basename(photo_path) + ".jpg"),
            caption=caption,
            reply_markup=keyboard,
            read_timeout=120,
            write_timeout=120,
        )
    except Exception:
        logger.exception("Could not send general schedule photo %s", photo_path)
        msg = await context.bot.send_message(
            chat_id=chat_id,
            text=caption,
            reply_markup=keyboard,
        )
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def _swap_reply_markup(query, reply_markup: InlineKeyboardMarkup, fallback: InlineKeyboardMarkup) -> None:
    """Change only the buttons on the current message."""
    try:
        await query.edit_message_reply_markup(reply_markup=reply_markup)
    except BadRequest as e:
        logger.warning("Custom button emoji was rejected, swapping plain buttons: %s", e)
        try:
            await query.edit_message_reply_markup(reply_markup=fallback)
        except BadRequest as fallback_error:
            logger.warning("Could not swap buttons: %s", fallback_error)


async def show_choose_tariff(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Keep the tariff text and show Standard / Pro / VIP instead."""
    query = update.callback_query
    await safe_answer(query)
    await _swap_reply_markup(
        query,
        tariff_choice_keyboard(custom_emoji=True),
        tariff_choice_keyboard(custom_emoji=False),
    )


async def hide_tariff_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Return the original buttons under the same tariff message."""
    query = update.callback_query
    await safe_answer(query)
    await _swap_reply_markup(query, course_ege_keyboard(), course_ege_keyboard())


def tariff_detail_keyboard() -> InlineKeyboardMarkup:
    """Under the schedule: sign up, then back to the tariff list and home."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(C.BTN_TARIFF_SIGNUP, callback_data=C.CB_TARIFF_SIGNUP)],
            [
                InlineKeyboardButton(C.BTN_BACK, callback_data=C.CB_TARIFF_DETAIL_BACK),
                InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME),
            ],
        ]
    )


async def _send_ege_tariff_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show the ЕГЭ text again with Стандарт / Про / VIP buttons."""
    query = update.callback_query
    user_id = update.effective_user.id
    await clear_current_screen(update, context)
    chat_id = update.effective_chat.id
    try:
        msg = await context.bot.send_message(
            chat_id=chat_id,
            text=T.course_ege_page(),
            reply_markup=tariff_choice_keyboard(custom_emoji=True),
        )
    except BadRequest as e:
        logger.warning("ЕГЭ tariff list with custom emoji was rejected: %s", e)
        msg = await context.bot.send_message(
            chat_id=chat_id,
            text=T.course_ege_page(for_max=True),
            reply_markup=tariff_choice_keyboard(custom_emoji=False),
        )
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def handle_tariff_option(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show the tariff schedule. Signing up happens on the next button."""
    query = update.callback_query
    await safe_answer(query)

    user_id = update.effective_user.id
    tariff = {
        C.CB_TARIFF_STANDARD: "Стандарт",
        C.CB_TARIFF_PRO: "Про",
        C.CB_TARIFF_VIP: "VIP",
    }.get(query.data, "Стандарт")
    context.user_data[f'chosen_tariff_{user_id}'] = tariff
    photo_path, photo_bytes = C.tariff_schedule_jpeg(tariff)
    caption = T.tariff_schedule_caption(tariff)
    logger.info(
        "Showing tariff schedule %s from %s (%s bytes prepared)",
        tariff,
        photo_path,
        len(photo_bytes) if photo_bytes else 0,
    )

    await clear_current_screen(update, context)
    keyboard = tariff_detail_keyboard()
    chat_id = update.effective_chat.id
    try:
        if not photo_bytes:
            raise FileNotFoundError(photo_path)
        msg = await context.bot.send_photo(
            chat_id=chat_id,
            photo=InputFile(photo_bytes, filename=os.path.basename(photo_path) + ".jpg"),
            caption=caption,
            reply_markup=keyboard,
            read_timeout=120,
            write_timeout=120,
        )
    except Exception:
        logger.exception("Could not send tariff schedule photo %s", photo_path)
        msg = await context.bot.send_message(
            chat_id=chat_id,
            text=caption,
            reply_markup=keyboard,
        )
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def handle_tariff_detail_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Leave the schedule and return to Стандарт / Про / VIP."""
    query = update.callback_query
    await safe_answer(query)
    await _send_ege_tariff_list(update, context)


async def handle_tariff_signup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """The schedule's sign-up button is what notifies the admin."""
    query = update.callback_query
    await safe_answer(query)

    user = update.effective_user
    user_id = user.id
    tariff = context.user_data.get(f'chosen_tariff_{user_id}', "Не указан")
    username = f"@{user.username}" if user.username else "Нет username"
    await notify_telegram_admin(
        context,
        T.admin_course_booking_message(
            user_id=user_id,
            username=username,
            first_name=user.first_name or "Не указано",
            last_name=user.last_name or "Не указано",
            language=user.language_code or "Не указан",
            profile_hint=f"tg://user?id={user_id}",
            tariff=tariff,
        ),
    )

    await clear_current_screen(update, context)
    msg = await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=T.course_booking_thanks(MANAGER_CONTACT),
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)]]
        ),
    )
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


async def show_lessons(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show lessons/classes information."""
    query = update.callback_query
    await safe_answer(query)
    
    await reset_screens(update, context)
    await show_typing(update, context)
    
    user_id = update.effective_user.id
    remember_section(context, user_id, C.CB_LESSONS)
    remember_schedule_origin(context, user_id, C.CB_LESSONS)
    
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
        [InlineKeyboardButton(C.BTN_COURSE, callback_data=C.CB_COURSE)],
        [InlineKeyboardButton(C.BTN_SCHEDULE, callback_data=C.CB_SCHEDULE)],
        [InlineKeyboardButton(C.BTN_FREE_LESSON, callback_data=C.CB_FREE_LESSON)],
        [InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)]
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
    
    await reset_screens(update, context)
    await show_typing(update, context)
    
    user_id = update.effective_user.id
    back_callback = context.user_data.get(f'consult_origin_{user_id}', C.CB_HOME)
    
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
        [InlineKeyboardButton("Выбрать время ✏️", callback_data=C.CB_BOOK_CONSULTATION)],
        [InlineKeyboardButton(C.BTN_BACK, callback_data=back_callback)],
        [InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)]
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
    
    await reset_screens(update, context)
    await show_typing(update, context)
    
    user_id = update.effective_user.id
    remember_section(context, user_id, C.CB_ABOUT)
    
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
        [InlineKeyboardButton(C.BTN_FREE_LESSON, callback_data=C.CB_FREE_LESSON)],
        [InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send message and save to current screen
    msg = await query.message.reply_text(message_text, reply_markup=reply_markup)
    context.user_data[f'current_screen_{user_id}'] = msg.message_id
    logger.info("✅ About page sent")


async def show_materials(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Ask for the exam profile before showing the actual materials."""
    query = update.callback_query
    await safe_answer(query, C.TOAST_MATERIALS)

    await reset_screens(update, context)

    user_id = update.effective_user.id
    keyboard = [
        [
            InlineKeyboardButton(C.BTN_EGE, callback_data=C.CB_MATERIALS_EGE),
            InlineKeyboardButton(C.BTN_OGE, callback_data=C.CB_MATERIALS_OGE),
            InlineKeyboardButton(C.BTN_OLYMP, callback_data=C.CB_MATERIALS_OLYMP),
        ],
        [InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)],
    ]

    await upsert_photo_menu(
        update,
        context,
        key=f'current_screen_{user_id}',
        photo_path=C.MATERIALS_MENU_IMAGE_PATH,
        caption=T.materials_profile_menu(),
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def show_materials_oge(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await show_stub(update, context, "Материалы для ОГЭ", C.CB_MATERIALS)


async def show_materials_olymp(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await show_stub(update, context, "Материалы для олимпиад", C.CB_MATERIALS)


async def show_materials_ege(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show materials page with photo (optimized). Clean up previous materials first."""
    query = update.callback_query
    await safe_answer(query, C.TOAST_MATERIALS)
    
    # Delete ALL previous menus/materials
    await delete_all_menus(update, context)
    await clear_current_screen(update, context)
    
    message_text = (
        "У нас для тебя есть множество авторских материалов, которые мы создавали с душой ❤️\n\n"
        "Выбери подходящий 👇"
    )
    
    # Create inline keyboard with buttons
    keyboard = [
        [InlineKeyboardButton("Сборник разговорных фраз 🗣️", callback_data=C.CB_PHRASES)],
        [InlineKeyboardButton("ТОП-25 Вузов РФ 🏫", callback_data=C.CB_TOP25)],
        [InlineKeyboardButton("Writing books📚", callback_data=C.CB_WRITING)],
        [InlineKeyboardButton("Magazines 📰", callback_data=C.CB_MAGAZINES)],
        [
            InlineKeyboardButton(C.BTN_BACK, callback_data=C.CB_MATERIALS),
            InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME),
        ]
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
    await safe_answer(query, C.TOAST_MATERIALS)
    
    # Delete previous materials if they exist
    await delete_previous_materials(update, context)

    user_id = update.effective_user.id
    
    # Path to cover image
    image_path = os.path.join("materials", "Обложка_словарь.png")

    # Create keyboard with download and back buttons
    keyboard = [
        [InlineKeyboardButton("Скачать 📥", url="https://disk.yandex.ru/d/WDh3HMzOMipruQ")],
        [InlineKeyboardButton(C.BTN_BACK, callback_data=C.CB_MATERIALS_EGE)]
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
    await safe_answer(query, C.TOAST_MATERIALS)
    
    # Delete previous materials if they exist
    await delete_previous_materials(update, context)

    user_id = update.effective_user.id
    
    # Paths to materials
    image_path = os.path.join("materials", "Обложка_вуз.png")
    pdf_path = os.path.join("materials", "ТОП 25 университетов России by USCHOOL.pdf")

    # Create keyboard with "Back" button
    back_keyboard = [[InlineKeyboardButton(C.BTN_BACK, callback_data=C.CB_MATERIALS_EGE)]]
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
        [InlineKeyboardButton(C.BTN_BACK, callback_data=C.CB_MATERIALS_EGE)]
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
    await safe_answer(query, C.TOAST_MATERIALS)
    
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
        [InlineKeyboardButton(C.BTN_BACK, callback_data=C.CB_MATERIALS_EGE)]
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
    await safe_answer(query, C.TOAST_MATERIALS)
    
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
        [InlineKeyboardButton(C.BTN_BACK, callback_data=C.CB_MATERIALS_EGE)]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Send message with buttons
    magazines_msg = await query.message.reply_text(
        message_text,
        reply_markup=reply_markup
    )
    
    # Store message ID for future deletion
    context.user_data[f'material_writing_{user_id}'] = magazines_msg.message_id


async def notify_telegram_admin(context: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    """Tell the school admin about a booking. Independent of the user's screen."""
    if not ADMIN_ID:
        logger.warning("ADMIN_ID is empty, so the booking was not sent to an admin")
        return
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text=text)
        logger.info("Admin %s notified", ADMIN_ID)
    except Forbidden:
        logger.error(
            "Admin %s has not opened this bot and pressed Start, or has blocked it. "
            "The booking was not delivered.",
            ADMIN_ID,
        )
    except Exception:
        logger.exception("Failed to notify admin %s", ADMIN_ID)


async def handle_book_consultation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle consultation booking: thank user and notify admin."""
    query = update.callback_query
    await safe_answer(query)

    user = update.effective_user
    user_id = user.id
    username = f"@{user.username}" if user.username else "Нет username"
    await notify_telegram_admin(
        context,
        T.admin_booking_message(
            user_id=user_id,
            username=username,
            first_name=user.first_name or "Не указано",
            last_name=user.last_name or "Не указано",
            language=user.language_code or "Не указан",
            profile_hint=f"tg://user?id={user_id}",
        ),
    )

    await clear_current_screen(update, context)
    msg = await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=T.booking_thanks(MANAGER_CONTACT),
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton(C.BTN_HOME, callback_data=C.CB_HOME)]]
        ),
    )
    context.user_data[f'current_screen_{user_id}'] = msg.message_id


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
    from config import require_telegram_config
    require_telegram_config()
    if ADMIN_ID:
        logger.info("Bookings will be sent to Telegram admin %s", ADMIN_ID)
    else:
        logger.warning(
            "ADMIN_ID is empty. Add a line ADMIN_ID=<your numeric Telegram id> to %s and restart.",
            ENV_FILE,
        )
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
    application.add_handler(CallbackQueryHandler(show_reviews, pattern=f"^{C.CB_REVIEWS}$"))
    application.add_handler(CallbackQueryHandler(flip_review, pattern=f"^({C.CB_REVIEW_PREV}|{C.CB_REVIEW_NEXT})$"))
    application.add_handler(CallbackQueryHandler(handle_review_counter, pattern=f"^{C.CB_REVIEW_COUNTER}$"))
    application.add_handler(CallbackQueryHandler(show_ask_question, pattern=f"^{C.CB_ASK_QUESTION}$"))
    application.add_handler(CallbackQueryHandler(start_ask_question_write, pattern=f"^{C.CB_ASK_QUESTION_WRITE}$"))
    application.add_handler(CallbackQueryHandler(show_lessons, pattern=f"^{C.CB_LESSONS}$"))
    application.add_handler(CallbackQueryHandler(show_schedule, pattern=f"^{C.CB_SCHEDULE}$"))
    application.add_handler(CallbackQueryHandler(show_choose_tariff, pattern=f"^{C.CB_CHOOSE_TARIFF}$"))
    application.add_handler(CallbackQueryHandler(hide_tariff_choice, pattern=f"^{C.CB_TARIFF_BACK}$"))
    application.add_handler(
        CallbackQueryHandler(
            handle_tariff_option,
            pattern=f"^({C.CB_TARIFF_STANDARD}|{C.CB_TARIFF_PRO}|{C.CB_TARIFF_VIP})$",
        )
    )
    application.add_handler(CallbackQueryHandler(handle_tariff_detail_back, pattern=f"^{C.CB_TARIFF_DETAIL_BACK}$"))
    application.add_handler(CallbackQueryHandler(handle_tariff_signup, pattern=f"^{C.CB_TARIFF_SIGNUP}$"))
    application.add_handler(CallbackQueryHandler(show_about, pattern=f"^{C.CB_ABOUT}$"))
    application.add_handler(CallbackQueryHandler(show_free_consultation, pattern=f"^{C.CB_FREE_LESSON}$"))
    application.add_handler(CallbackQueryHandler(handle_book_consultation, pattern=f"^{C.CB_BOOK_CONSULTATION}$"))
    application.add_handler(CallbackQueryHandler(handle_home, pattern=f"^{C.CB_HOME}$"))
    application.add_handler(CallbackQueryHandler(handle_join, pattern=f"^{C.CB_JOIN}$"))
    application.add_handler(CallbackQueryHandler(show_course_menu, pattern=f"^{C.CB_COURSE}$"))
    application.add_handler(CallbackQueryHandler(show_course_ege, pattern=f"^{C.CB_COURSE_EGE}$"))
    application.add_handler(CallbackQueryHandler(show_course_oge, pattern=f"^{C.CB_COURSE_OGE}$"))
    application.add_handler(CallbackQueryHandler(show_course_olymp, pattern=f"^{C.CB_COURSE_OLYMP}$"))
    application.add_handler(CallbackQueryHandler(show_materials, pattern=f"^{C.CB_MATERIALS}$"))
    application.add_handler(CallbackQueryHandler(show_materials_ege, pattern=f"^{C.CB_MATERIALS_EGE}$"))
    application.add_handler(CallbackQueryHandler(show_materials_oge, pattern=f"^{C.CB_MATERIALS_OGE}$"))
    application.add_handler(CallbackQueryHandler(show_materials_olymp, pattern=f"^{C.CB_MATERIALS_OLYMP}$"))
    application.add_handler(CallbackQueryHandler(handle_phrases, pattern=f"^{C.CB_PHRASES}$"))
    application.add_handler(CallbackQueryHandler(handle_top25, pattern=f"^{C.CB_TOP25}$"))
    application.add_handler(CallbackQueryHandler(handle_writing, pattern=f"^{C.CB_WRITING}$"))
    application.add_handler(CallbackQueryHandler(handle_magazines, pattern=f"^{C.CB_MAGAZINES}$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_user_question_message))

    # Run the bot until the user presses Ctrl-C
    logger.info("Bot is starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == '__main__':
    main()
