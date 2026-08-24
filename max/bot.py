"""
USCHOOL bot for MAX messenger.
Run: python -m max.bot
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

from maxapi import Bot, CallbackData, Command, Dispatcher, InlineKeyboardBuilder, Text
from maxapi.types import TextFormat, UpdateType

from config import (
    MAX_ADMIN_ID,
    MAX_BOT_TOKEN,
    MAX_CHANNEL_ID,
    MAX_CHANNEL_LINK,
    MAX_MANAGER_CONTACT,
    WEBHOOK_HOST,
    WEBHOOK_PATH,
    WEBHOOK_PORT,
    WEBHOOK_SECRET,
    WEBHOOK_URL,
    MAX_USE_POLLING,
    require_max_config,
)
from core import constants as C
from core import texts as T
from max.subscription import is_user_subscribed

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

HTML = TextFormat.HTML
user_data: dict[int, dict[str, Any]] = {}


def _state(user_id: int) -> dict[str, Any]:
    return user_data.setdefault(user_id, {})


def _profile_hint(user_id: int) -> str:
    return f"MAX user id: {user_id}"


def _from_update(update) -> tuple[int | None, int | None, str | None]:
    """Pull chat/user out of any MAX update. bot_started carries user in extra fields."""
    chat_id = update.chat_id
    user_id = update.user_id
    first_name = None

    extra = getattr(update, "model_extra", None) or {}
    user = getattr(update, "user", None) or extra.get("user")
    if isinstance(user, dict):
        user_id = user_id or user.get("user_id")
        first_name = user.get("first_name") or user.get("name")
    elif user is not None:
        user_id = user_id or getattr(user, "user_id", None)
        first_name = getattr(user, "first_name", None) or getattr(user, "name", None)

    callback = getattr(update, "callback", None)
    if callback is not None:
        cb_user = getattr(callback, "user", None)
        if cb_user is not None:
            user_id = user_id or getattr(cb_user, "user_id", None)
            first_name = first_name or getattr(cb_user, "first_name", None)

    message = getattr(update, "message", None)
    if message is None and callback is not None:
        message = getattr(callback, "message", None)

    sender = getattr(message, "sender", None) if message is not None else None
    if sender is not None:
        user_id = user_id or getattr(sender, "user_id", None)
        first_name = first_name or getattr(sender, "first_name", None)

    if message is not None:
        if chat_id is None:
            chat_id = getattr(message, "chat_id", None)
        recipient = getattr(message, "recipient", None)
        if chat_id is None and recipient is not None:
            chat_id = getattr(recipient, "chat_id", None)

    if chat_id is None:
        chat_id = user_id
    if user_id is None:
        user_id = chat_id
    return chat_id, user_id, first_name


def _from_event(event) -> tuple[int | None, int | None, str | None]:
    """Never read event.message here: the SDK raises when a message is absent."""
    return _from_update(event.update)


def _channel_button_text() -> str:
    return "📚 USCHOOL English"


def _subscription_keyboard() -> dict[str, Any]:
    builder = InlineKeyboardBuilder()
    if MAX_CHANNEL_LINK:
        builder.link(_channel_button_text(), MAX_CHANNEL_LINK)
    builder.callback("✅ Я подписан!", C.CB_CHECK_SUBSCRIPTION)
    builder.adjust(1, 1)
    return builder.as_markup()


def _main_menu_keyboard() -> dict[str, Any]:
    builder = (
        InlineKeyboardBuilder()
        .callback("Отзывы ⭐️", C.CB_REVIEWS)
        .callback("Наши уроки ✍️", C.CB_LESSONS)
        .callback("Преподаватели 🧑‍🏫", C.CB_TEACHERS)
        .callback("Полезные материалы 📝", C.CB_MATERIALS)
        .callback("🫶 Бесплатная консультация 🫶", C.CB_FREE_LESSON)
        .callback("Задать вопрос ✏️", C.CB_ASK_QUESTION)
        .callback("О нас 🛋️", C.CB_ABOUT)
        .adjust(1, 2, 1, 1, 1, 1)
    )
    return builder.as_markup()


def _home_keyboard() -> dict[str, Any]:
    return InlineKeyboardBuilder().callback("Домой 🏠", C.CB_HOME).as_markup()


async def _send_text(
    bot: Bot,
    *,
    chat_id: int | None = None,
    user_id: int | None = None,
    text: str,
    keyboard: dict[str, Any] | None = None,
) -> None:
    await bot.send_message(
        chat_id=chat_id,
        user_id=None if chat_id is not None else user_id,
        text=text,
        keyboard=keyboard,
        format=HTML,
    )


async def _send_photo(
    bot: Bot,
    *,
    chat_id: int | None = None,
    user_id: int | None = None,
    photo_path: str,
    caption: str,
    keyboard: dict[str, Any] | None = None,
) -> None:
    attachments = None
    if os.path.exists(photo_path):
        attachments = [await bot.upload_image(path=photo_path)]
    await bot.send_message(
        chat_id=chat_id,
        user_id=None if chat_id is not None else user_id,
        text=caption,
        attachments=attachments,
        keyboard=keyboard,
        format=HTML,
    )


async def _send_video(
    bot: Bot,
    *,
    chat_id: int | None = None,
    user_id: int | None = None,
    video_path: str,
    caption: str,
    keyboard: dict[str, Any] | None = None,
) -> None:
    attachments = None
    if os.path.exists(video_path):
        attachments = [await bot.upload_video(path=video_path)]
    await bot.send_message(
        chat_id=chat_id,
        user_id=None if chat_id is not None else user_id,
        text=caption,
        attachments=attachments,
        keyboard=keyboard,
        format=HTML,
    )


async def show_main_menu(bot: Bot, *, chat_id: int, user_id: int) -> None:
    await _send_photo(
        bot,
        chat_id=chat_id,
        photo_path=C.MAIN_MENU_IMAGE_PATH,
        caption=T.main_menu(_first_name_from_id(user_id)),
        keyboard=_main_menu_keyboard(),
    )


def _first_name_from_id(user_id: int) -> str:
    return _state(user_id).get("first_name", "друг")


async def show_start_screen(
    bot: Bot,
    *,
    chat_id: int,
    user_id: int,
    first_name: str | None = None,
) -> None:
    if first_name:
        _state(user_id)["first_name"] = first_name
    if _state(user_id).get("verified"):
        await show_main_menu(bot, chat_id=chat_id, user_id=user_id)
        return

    caption = T.start_unverified()
    keyboard = _subscription_keyboard()
    if os.path.exists(C.WELCOME_VIDEO_PATH):
        try:
            await _send_video(
                bot,
                chat_id=chat_id,
                video_path=C.WELCOME_VIDEO_PATH,
                caption=caption,
                keyboard=keyboard,
            )
            return
        except Exception:
            logger.exception("Welcome video failed, falling back to text")
    await _send_text(bot, chat_id=chat_id, text=caption, keyboard=keyboard)


async def setup_webhook(bot: Bot) -> None:
    if not WEBHOOK_URL:
        logger.warning("WEBHOOK_URL not set — register webhook manually in MAX console")
        return
    await bot.set_webhook(WEBHOOK_URL, secret=WEBHOOK_SECRET)
    logger.info("Webhook registered: %s", WEBHOOK_URL)


async def handle_bot_started(bot: Bot, update) -> None:
    """The Start button sends bot_started without a message, so it bypasses the Dispatcher."""
    chat_id, user_id, first_name = _from_update(update)
    logger.info("bot_started chat_id=%s user_id=%s name=%s", chat_id, user_id, first_name)
    if chat_id is None:
        logger.error("bot_started without chat/user id: %s", update)
        return
    await show_start_screen(
        bot,
        chat_id=chat_id,
        user_id=user_id or chat_id,
        first_name=first_name,
    )


async def _ack(event) -> tuple[int | None, int | None]:
    """Confirm the tap and return the chat to answer in."""
    chat_id, user_id, first_name = _from_event(event)
    if user_id is not None and first_name:
        _state(user_id)["first_name"] = first_name
    payload = getattr(getattr(event.update, "callback", None), "payload", None)
    logger.info("callback payload=%s chat_id=%s user_id=%s", payload, chat_id, user_id)
    try:
        await event.answer()
    except Exception:
        logger.warning("Could not acknowledge callback %s", payload, exc_info=True)
    return chat_id, user_id


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()

    async def show_lessons(bot: Bot, chat_id: int) -> None:
        kb = (
            InlineKeyboardBuilder()
            .callback("🫶 Бесплатная консультация 🫶", C.CB_FREE_LESSON)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(bot, chat_id=chat_id, text=T.lessons_page(), keyboard=kb)

    async def show_free_lesson(bot: Bot, chat_id: int) -> None:
        kb = (
            InlineKeyboardBuilder()
            .callback("Выбрать время ✏️", C.CB_BOOK_CONSULTATION)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(bot, chat_id=chat_id, text=T.free_consultation_page(), keyboard=kb)

    async def show_materials(bot: Bot, chat_id: int) -> None:
        kb = (
            InlineKeyboardBuilder()
            .callback("Сборник разговорных фраз 🗣️", C.CB_PHRASES)
            .callback("ТОП-25 Вузов РФ 🏫", C.CB_TOP25)
            .callback("Writing books📚", C.CB_WRITING)
            .callback("Magazines 📰", C.CB_MAGAZINES)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1, 1, 1, 1)
            .as_markup()
        )
        await _send_photo(
            bot,
            chat_id=chat_id,
            photo_path=C.MATERIALS_MENU_IMAGE_PATH,
            caption=T.materials_menu(),
            keyboard=kb,
        )

    @dp.message_created(Command("start"))
    @dp.message_created(Text("Начать"))
    async def on_start(event):
        chat_id, user_id, first_name = _from_event(event)
        if chat_id is None:
            return
        await show_start_screen(
            event.bot,
            chat_id=chat_id,
            user_id=user_id or chat_id,
            first_name=first_name,
        )

    @dp.message_created(Command("help"))
    async def on_help(event):
        chat_id, _, _ = _from_event(event)
        if chat_id is None:
            return
        await _send_text(event.bot, chat_id=chat_id, text=T.help_text())

    @dp.message_callback(CallbackData(C.CB_CHECK_SUBSCRIPTION))
    async def on_check_subscription(event):
        bot = event.bot
        chat_id, user_id = await _ack(event)
        if chat_id is None or user_id is None or MAX_CHANNEL_ID is None:
            logger.error("Cannot check subscription: chat=%s user=%s channel=%s", chat_id, user_id, MAX_CHANNEL_ID)
            return

        subscribed, error = await is_user_subscribed(bot, MAX_CHANNEL_ID, user_id)
        logger.info("Subscription check user=%s subscribed=%s error=%s", user_id, subscribed, bool(error))

        if error:
            await _send_text(bot, chat_id=chat_id, text=error, keyboard=_subscription_keyboard())
            return
        if subscribed:
            _state(user_id)["verified"] = True
            await show_main_menu(bot, chat_id=chat_id, user_id=user_id)
        else:
            await _send_text(bot, chat_id=chat_id, text=T.subscription_failed(), keyboard=_subscription_keyboard())

    @dp.message_callback(CallbackData(C.CB_HOME))
    async def on_home(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await show_main_menu(event.bot, chat_id=chat_id, user_id=user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_REVIEWS))
    async def on_reviews(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        kb = (
            InlineKeyboardBuilder()
            .link("Читать отзывы 📝", C.REVIEWS_URL)
            .callback("🫶 Бесплатная консультация 🫶", C.CB_JOIN)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1, 1)
            .as_markup()
        )
        await _send_text(event.bot, chat_id=chat_id, text=T.reviews_page(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_JOIN))
    async def on_join(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        await show_free_lesson(event.bot, chat_id)

    @dp.message_callback(CallbackData(C.CB_LESSONS))
    async def on_lessons(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        await show_lessons(event.bot, chat_id)

    @dp.message_callback(CallbackData(C.CB_TEACHERS))
    async def on_teachers(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        await show_lessons(event.bot, chat_id)

    @dp.message_callback(CallbackData(C.CB_FREE_LESSON))
    async def on_free_lesson(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        await show_free_lesson(event.bot, chat_id)

    @dp.message_callback(CallbackData(C.CB_ABOUT))
    async def on_about(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        kb = (
            InlineKeyboardBuilder()
            .callback("🫶 Бесплатная консультация 🫶", C.CB_FREE_LESSON)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, chat_id=chat_id, text=T.about_page(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_ASK_QUESTION))
    async def on_ask_question(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        kb = (
            InlineKeyboardBuilder()
            .callback("Задать свой вопрос!", C.CB_ASK_QUESTION_WRITE)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, chat_id=chat_id, text=T.ask_question_page(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_ASK_QUESTION_WRITE))
    async def on_ask_question_write(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        _state(user_id or chat_id)["awaiting_question"] = True
        await _send_text(event.bot, chat_id=chat_id, text=T.ask_question_prompt(), keyboard=_home_keyboard())

    @dp.message_callback(CallbackData(C.CB_BOOK_CONSULTATION))
    async def on_book_consultation(event):
        bot = event.bot
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await _send_text(
            bot,
            chat_id=chat_id,
            text=T.booking_thanks(MAX_MANAGER_CONTACT),
            keyboard=_home_keyboard(),
        )

        if MAX_ADMIN_ID:
            user = event.update.callback.user if event.update.callback else None
            admin_text = T.admin_booking_message(
                user_id=user_id or chat_id,
                username=getattr(user, "username", None) or "Нет username",
                first_name=getattr(user, "first_name", None) or "Не указано",
                last_name=getattr(user, "last_name", None) or "Не указано",
                language="Не указан",
                profile_hint=_profile_hint(user_id or chat_id),
            )
            try:
                await bot.send_message(user_id=MAX_ADMIN_ID, text=admin_text, format=HTML)
            except Exception:
                logger.exception("Failed to notify MAX admin")

    @dp.message_callback(CallbackData(C.CB_MATERIALS))
    async def on_materials(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        await show_materials(event.bot, chat_id)

    @dp.message_callback(CallbackData(C.CB_PHRASES))
    async def on_phrases(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        kb = (
            InlineKeyboardBuilder()
            .link("Скачать 📥", C.YANDEX_PHRASES_URL)
            .callback("Назад ⏪", C.CB_MATERIALS)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_photo(
            event.bot,
            chat_id=chat_id,
            photo_path=C.PHRASES_COVER_PATH,
            caption=T.phrases_material(),
            keyboard=kb,
        )

    @dp.message_callback(CallbackData(C.CB_TOP25))
    async def on_top25(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        kb = (
            InlineKeyboardBuilder()
            .link("Скачать 📥", C.YANDEX_TOP25_URL)
            .callback("Назад ⏪", C.CB_MATERIALS)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_photo(
            event.bot,
            chat_id=chat_id,
            photo_path=C.TOP25_COVER_PATH,
            caption=T.top25_material(),
            keyboard=kb,
        )

    @dp.message_callback(CallbackData(C.CB_WRITING))
    async def on_writing(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        kb = (
            InlineKeyboardBuilder()
            .link("Забрать 📥", C.YANDEX_WRITING_URL)
            .callback("Назад ⏪", C.CB_MATERIALS)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, chat_id=chat_id, text=T.writing_material(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_MAGAZINES))
    async def on_magazines(event):
        chat_id, _ = await _ack(event)
        if chat_id is None:
            return
        kb = (
            InlineKeyboardBuilder()
            .link("Забрать 📥", C.YANDEX_MAGAZINES_URL)
            .callback("Назад ⏪", C.CB_MATERIALS)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, chat_id=chat_id, text=T.magazines_material(), keyboard=kb)

    @dp.message_created()
    async def on_text_message(event):
        chat_id, user_id, first_name = _from_event(event)
        state_key = user_id or chat_id
        if state_key is None or not _state(state_key).get("awaiting_question"):
            return

        message = event.update.message
        text = ((message.body.text if message and message.body else "") or "").strip()
        if not text or text.startswith("/"):
            return

        _state(state_key).pop("awaiting_question", None)
        sender = getattr(message, "sender", None)

        if MAX_ADMIN_ID:
            admin_text = T.admin_question_message(
                user_id=state_key,
                username=getattr(sender, "username", None) or "Нет username",
                first_name=getattr(sender, "first_name", None) or first_name or "Не указано",
                last_name=getattr(sender, "last_name", None) or "Не указано",
                language="Не указан",
                question_text=text,
                profile_hint=_profile_hint(state_key),
            )
            try:
                await event.bot.send_message(user_id=MAX_ADMIN_ID, text=admin_text, format=HTML)
            except Exception:
                logger.exception("Failed to send question to MAX admin")

        await _send_text(
            event.bot,
            chat_id=chat_id,
            text=T.ask_question_thanks(),
            keyboard=_home_keyboard(),
        )

    return dp


async def _clear_webhooks(bot: Bot) -> None:
    try:
        page = await bot.get_subscriptions()
        urls = [item.url for item in (page.subscriptions or [])]
        logger.info("MAX webhooks before polling: %s", urls or "none")
        for url in urls:
            try:
                await bot.delete_webhook(url)
                logger.info("Deleted MAX webhook %s", url)
            except Exception:
                logger.exception("Failed to delete MAX webhook %s", url)
    except Exception:
        logger.exception("Failed to list MAX webhooks")


async def _dispatch_update(bot: Bot, dp: Dispatcher, update) -> None:
    update_type = getattr(update.update_type, "value", update.update_type)
    if update_type == UpdateType.BOT_STARTED.value:
        await handle_bot_started(bot, update)
        return
    await dp.process_update(update, bot=bot)


async def _poll_updates(bot: Bot, dp: Dispatcher) -> None:
    logger.info("Polling loop started")
    # bot_started arrives once per user, so a failed batch is retried before moving on.
    retry_marker: int | None = None
    retries = 0
    while True:
        try:
            page = await bot.get_updates(
                marker=bot.marker_updates,
                limit=100,
                timeout=30,
                types=[
                    UpdateType.BOT_STARTED,
                    UpdateType.MESSAGE_CREATED,
                    UpdateType.MESSAGE_CALLBACK,
                ],
            )
            updates = page.updates or []
            if updates:
                logger.info("Received %s MAX update(s), marker=%s", len(updates), page.marker)

            failed = False
            for update in updates:
                update_type = getattr(update.update_type, "value", update.update_type)
                logger.info(
                    "Update type=%s chat_id=%s user_id=%s",
                    update_type,
                    update.chat_id,
                    update.user_id,
                )
                try:
                    await _dispatch_update(bot, dp, update)
                except Exception:
                    failed = True
                    logger.exception("Failed to process MAX update %s", update_type)

            if failed:
                if retry_marker == bot.marker_updates:
                    retries += 1
                else:
                    retry_marker = bot.marker_updates
                    retries = 1
                if retries < 3:
                    logger.warning("Retrying batch (attempt %s) without advancing marker", retries)
                    await asyncio.sleep(2)
                    continue
                logger.error("Skipping batch after %s failed attempts", retries)

            retry_marker = None
            retries = 0
            bot.marker_updates = page.marker
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("MAX get_updates failed")
            await asyncio.sleep(3)


async def main() -> None:
    require_max_config()
    bot = Bot(token=MAX_BOT_TOKEN, auto_check_subscriptions=False)
    dp = build_dispatcher()

    me = await bot.get_me()
    logger.info("MAX bot identity: id=%s username=%s", me.user_id, me.username)

    if MAX_ADMIN_ID:
        try:
            await bot.send_message(
                user_id=MAX_ADMIN_ID,
                text="✅ MAX-бот запущен. Нажмите «Начать» в этом чате, чтобы проверить ответ.",
            )
            logger.info("Startup ping sent to admin %s", MAX_ADMIN_ID)
        except Exception:
            logger.exception("Could not send startup ping to admin %s", MAX_ADMIN_ID)

    if MAX_USE_POLLING or not WEBHOOK_URL:
        await _clear_webhooks(bot)
        logger.info("MAX bot starting in polling mode (no domain needed)")
        await _poll_updates(bot, dp)
        return

    await setup_webhook(bot)
    logger.info("MAX bot starting webhook on %s:%s%s", WEBHOOK_HOST, WEBHOOK_PORT, WEBHOOK_PATH)
    await dp.handle_webhook(
        bot=bot,
        host=WEBHOOK_HOST,
        port=WEBHOOK_PORT,
        path=WEBHOOK_PATH,
        secret=WEBHOOK_SECRET,
    )


if __name__ == "__main__":
    asyncio.run(main())
