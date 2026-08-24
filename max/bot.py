"""
USCHOOL bot for MAX messenger.
Run: python -m max.bot
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

from maxapi import Bot, CallbackData, Command, Dispatcher, InlineKeyboardBuilder
from maxapi.types import TextFormat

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
    user_id: int,
    text: str,
    keyboard: dict[str, Any] | None = None,
) -> None:
    await bot.send_message(
        user_id=user_id,
        text=text,
        keyboard=keyboard,
        format=HTML,
    )


async def _send_photo(
    bot: Bot,
    *,
    user_id: int,
    photo_path: str,
    caption: str,
    keyboard: dict[str, Any] | None = None,
) -> None:
    attachments = None
    if os.path.exists(photo_path):
        attachments = [await bot.upload_image(path=photo_path)]
    await bot.send_message(
        user_id=user_id,
        text=caption,
        attachments=attachments,
        keyboard=keyboard,
        format=HTML,
    )


async def _send_video(
    bot: Bot,
    *,
    user_id: int,
    video_path: str,
    caption: str,
    keyboard: dict[str, Any] | None = None,
) -> None:
    attachments = None
    if os.path.exists(video_path):
        attachments = [await bot.upload_video(path=video_path)]
    await bot.send_message(
        user_id=user_id,
        text=caption,
        attachments=attachments,
        keyboard=keyboard,
        format=HTML,
    )


async def show_main_menu(bot: Bot, user_id: int) -> None:
    await _send_photo(
        bot,
        user_id=user_id,
        photo_path=C.MAIN_MENU_IMAGE_PATH,
        caption=T.main_menu(_first_name_from_id(user_id)),
        keyboard=_main_menu_keyboard(),
    )


def _first_name_from_id(user_id: int) -> str:
    return _state(user_id).get("first_name", "друг")


async def show_start_screen(bot: Bot, user_id: int, first_name: str | None = None) -> None:
    if first_name:
        _state(user_id)["first_name"] = first_name
    if _state(user_id).get("verified"):
        await show_main_menu(bot, user_id)
        return

    caption = T.start_unverified()
    keyboard = _subscription_keyboard()
    if os.path.exists(C.WELCOME_VIDEO_PATH):
        await _send_video(bot, user_id=user_id, video_path=C.WELCOME_VIDEO_PATH, caption=caption, keyboard=keyboard)
    else:
        await _send_text(bot, user_id=user_id, text=caption, keyboard=keyboard)


async def setup_webhook(bot: Bot) -> None:
    if not WEBHOOK_URL:
        logger.warning("WEBHOOK_URL not set — register webhook manually in MAX console")
        return
    await bot.set_webhook(WEBHOOK_URL, secret=WEBHOOK_SECRET)
    logger.info("Webhook registered: %s", WEBHOOK_URL)


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()

    @dp.bot_started()
    async def on_bot_started(event):
        user_id = event.user_id
        if user_id is None:
            return
        await show_start_screen(event.bot, user_id)

    @dp.message_created(Command("start"))
    async def on_start(event):
        user_id = event.user_id
        if user_id is None:
            return
        first_name = event.message.sender.first_name if event.message.sender else None
        await show_start_screen(event.bot, user_id, first_name=first_name)

    @dp.message_created(Command("help"))
    async def on_help(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.message.answer(T.help_text(), format=HTML)

    @dp.message_callback(CallbackData(C.CB_CHECK_SUBSCRIPTION))
    async def on_check_subscription(event):
        user_id = event.user_id
        bot = event.bot
        if user_id is None or MAX_CHANNEL_ID is None:
            return
        await event.answer(notification="Проверяем подписку...")
        subscribed, error = await is_user_subscribed(bot, MAX_CHANNEL_ID, user_id)
        if error:
            await _send_text(bot, user_id=user_id, text=error, keyboard=_subscription_keyboard())
            return
        if subscribed:
            _state(user_id)["verified"] = True
            await show_main_menu(bot, user_id)
        else:
            await _send_text(bot, user_id=user_id, text=T.subscription_failed(), keyboard=_subscription_keyboard())

    @dp.message_callback(CallbackData(C.CB_HOME))
    async def on_home(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        await show_main_menu(event.bot, user_id)

    @dp.message_callback(CallbackData(C.CB_REVIEWS))
    async def on_reviews(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        kb = (
            InlineKeyboardBuilder()
            .link("Читать отзывы 📝", C.REVIEWS_URL)
            .callback("🫶 Бесплатная консультация 🫶", C.CB_JOIN)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1, 1)
            .as_markup()
        )
        await _send_text(event.bot, user_id=user_id, text=T.reviews_page(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_JOIN))
    async def on_join(event):
        await on_free_lesson(event)

    @dp.message_callback(CallbackData(C.CB_LESSONS))
    async def on_lessons(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        kb = (
            InlineKeyboardBuilder()
            .callback("🫶 Бесплатная консультация 🫶", C.CB_FREE_LESSON)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, user_id=user_id, text=T.lessons_page(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_TEACHERS))
    async def on_teachers(event):
        await on_lessons(event)

    @dp.message_callback(CallbackData(C.CB_FREE_LESSON))
    async def on_free_lesson(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        kb = (
            InlineKeyboardBuilder()
            .callback("Выбрать время ✏️", C.CB_BOOK_CONSULTATION)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, user_id=user_id, text=T.free_consultation_page(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_ABOUT))
    async def on_about(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        kb = (
            InlineKeyboardBuilder()
            .callback("🫶 Бесплатная консультация 🫶", C.CB_FREE_LESSON)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, user_id=user_id, text=T.about_page(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_ASK_QUESTION))
    async def on_ask_question(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        kb = (
            InlineKeyboardBuilder()
            .callback("Задать свой вопрос!", C.CB_ASK_QUESTION_WRITE)
            .callback("Домой 🏠", C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, user_id=user_id, text=T.ask_question_page(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_ASK_QUESTION_WRITE))
    async def on_ask_question_write(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        _state(user_id)["awaiting_question"] = True
        await _send_text(event.bot, user_id=user_id, text=T.ask_question_prompt(), keyboard=_home_keyboard())

    @dp.message_callback(CallbackData(C.CB_BOOK_CONSULTATION))
    async def on_book_consultation(event):
        user_id = event.user_id
        bot = event.bot
        if user_id is None:
            return
        await event.answer()
        await _send_text(
            bot,
            user_id=user_id,
            text=T.booking_thanks(MAX_MANAGER_CONTACT),
            keyboard=_home_keyboard(),
        )

        if MAX_ADMIN_ID:
            user = event.update.callback.user if event.update.callback else None
            username = getattr(user, "username", None) or "Нет username"
            first_name = getattr(user, "first_name", None) or "Не указано"
            last_name = getattr(user, "last_name", None) or "Не указано"
            admin_text = T.admin_booking_message(
                user_id=user_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
                language="Не указан",
                profile_hint=_profile_hint(user_id),
            )
            try:
                await bot.send_message(user_id=MAX_ADMIN_ID, text=admin_text, format=HTML)
            except Exception as exc:
                logger.error("Failed to notify MAX admin: %s", exc, exc_info=True)

    @dp.message_callback(CallbackData(C.CB_MATERIALS))
    async def on_materials(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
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
            event.bot,
            user_id=user_id,
            photo_path=C.MATERIALS_MENU_IMAGE_PATH,
            caption=T.materials_menu(),
            keyboard=kb,
        )

    @dp.message_callback(CallbackData(C.CB_PHRASES))
    async def on_phrases(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        kb = (
            InlineKeyboardBuilder()
            .link("Скачать 📥", C.YANDEX_PHRASES_URL)
            .callback("Назад ⏪", C.CB_MATERIALS)
            .adjust(1, 1)
            .as_markup()
        )
        if os.path.exists(C.PHRASES_COVER_PATH):
            await _send_photo(event.bot, user_id=user_id, photo_path=C.PHRASES_COVER_PATH, caption="", keyboard=kb)
        await _send_text(event.bot, user_id=user_id, text=T.phrases_material(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_TOP25))
    async def on_top25(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        kb = (
            InlineKeyboardBuilder()
            .link("Скачать 📥", C.YANDEX_TOP25_URL)
            .callback("Назад ⏪", C.CB_MATERIALS)
            .adjust(1, 1)
            .as_markup()
        )
        if os.path.exists(C.TOP25_COVER_PATH):
            await _send_photo(event.bot, user_id=user_id, photo_path=C.TOP25_COVER_PATH, caption="", keyboard=kb)
        await _send_text(event.bot, user_id=user_id, text=T.top25_material(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_WRITING))
    async def on_writing(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        kb = (
            InlineKeyboardBuilder()
            .link("Забрать 📥", C.YANDEX_WRITING_URL)
            .callback("Назад ⏪", C.CB_MATERIALS)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, user_id=user_id, text=T.writing_material(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_MAGAZINES))
    async def on_magazines(event):
        user_id = event.user_id
        if user_id is None:
            return
        await event.answer()
        kb = (
            InlineKeyboardBuilder()
            .link("Забрать 📥", C.YANDEX_MAGAZINES_URL)
            .callback("Назад ⏪", C.CB_MATERIALS)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, user_id=user_id, text=T.magazines_material(), keyboard=kb)

    @dp.message_created()
    async def on_text_message(event):
        user_id = event.user_id
        if user_id is None or not _state(user_id).get("awaiting_question"):
            return
        text = (event.message.body.text if event.message.body else "") or ""
        text = text.strip()
        if not text or text.startswith("/"):
            return

        _state(user_id).pop("awaiting_question", None)
        user = event.message.sender
        username = getattr(user, "username", None) or "Нет username"
        first_name = getattr(user, "first_name", None) or "Не указано"
        last_name = getattr(user, "last_name", None) or "Не указано"

        if MAX_ADMIN_ID:
            admin_text = T.admin_question_message(
                user_id=user_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
                language="Не указан",
                question_text=text,
                profile_hint=_profile_hint(user_id),
            )
            try:
                await event.bot.send_message(user_id=MAX_ADMIN_ID, text=admin_text, format=HTML)
            except Exception as exc:
                logger.error("Failed to send question to MAX admin: %s", exc, exc_info=True)

        await _send_text(
            event.bot,
            user_id=user_id,
            text=T.ask_question_thanks(),
            keyboard=_home_keyboard(),
        )

    return dp


async def main() -> None:
    require_max_config()
    bot = Bot(token=MAX_BOT_TOKEN)
    dp = build_dispatcher()

    await bot.get_me()

    if MAX_USE_POLLING or not WEBHOOK_URL:
        try:
            await bot.delete_webhook()
        except Exception as exc:
            logger.warning("Could not clear MAX webhook before polling: %s", exc)
        logger.info("MAX bot starting in polling mode (no domain needed)")
        await dp.start_polling(bot)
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
