"""
USCHOOL bot for MAX messenger.
Run: python -m max.bot
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
from typing import Any

from maxapi import Bot, CallbackData, Command, Dispatcher, InlineKeyboardBuilder, Text
from maxapi.types import SenderAction, TextFormat, UpdateType

from config import (
    MAX_ADMIN_ID,
    MAX_BOT_TOKEN,
    MAX_CHANNEL_ID,
    MAX_CHANNEL_LINK,
    WEBHOOK_HOST,
    WEBHOOK_PATH,
    WEBHOOK_PORT,
    WEBHOOK_SECRET,
    WEBHOOK_URL,
    MAX_USE_POLLING,
    require_max_config,
)
from core import constants as C
from core import reviews as R
from core import texts as T
from max.subscription import is_user_subscribed

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

HTML = TextFormat.HTML
user_data: dict[int, dict[str, Any]] = {}

# MAX re-uploads a file on every send unless we keep its attachment token around
_attachment_cache: dict[str, dict[str, Any]] = {}


def _state(user_id: int) -> dict[str, Any]:
    return user_data.setdefault(user_id, {})


# User state survives restarts: chosen tariff, where «Назад» leads, the question mode.
STATE_FILE = os.path.join(C.PROJECT_ROOT, "data", "max_state.json")
_STATE_SAVE_EVERY = 30  # seconds


def _load_state() -> None:
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            raw = json.load(f)
    except FileNotFoundError:
        return
    except Exception:
        logger.exception("Could not read %s, starting with empty state", STATE_FILE)
        return
    for key, value in raw.items():
        try:
            user_data[int(key)] = value
        except (TypeError, ValueError):
            continue
    logger.info("Loaded state for %s MAX user(s)", len(user_data))


def _save_state() -> None:
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({str(k): v for k, v in user_data.items()}, f, ensure_ascii=False)
        os.replace(tmp, STATE_FILE)
    except Exception:
        logger.exception("Could not save %s", STATE_FILE)


async def _autosave_state() -> None:
    while True:
        await asyncio.sleep(_STATE_SAVE_EVERY)
        _save_state()


async def _upload(bot: Bot, path: str, kind: str) -> dict[str, Any] | None:
    """Upload media once and reuse the returned attachment token afterwards."""
    if not os.path.exists(path):
        logger.warning("Media not found: %s", path)
        return None
    cached = _attachment_cache.get(path)
    if cached is not None:
        return cached
    try:
        attachment = await (bot.upload_video(path=path) if kind == "video" else bot.upload_image(path=path))
    except Exception:
        logger.exception("Failed to upload %s", path)
        return None
    _attachment_cache[path] = attachment
    return attachment


async def _upload_jpeg(bot: Bot, path: str) -> tuple[str, dict[str, Any] | None]:
    """Shrink a PNG to JPEG and upload it once; later sends reuse the token."""
    key = f"jpeg:{path}"
    cached = _attachment_cache.get(key)
    if cached is not None:
        return path, cached
    path, photo_bytes = C.prepare_photo_jpeg(path)
    if not photo_bytes:
        logger.warning("Photo not found: %s", path)
        return path, None
    try:
        attachment = await bot.upload_image(
            buffer=photo_bytes,
            filename=os.path.basename(path) + ".jpg",
        )
    except Exception:
        logger.exception("Failed to upload photo %s", path)
        return path, None
    _attachment_cache[key] = attachment
    return path, attachment


async def _typing(bot: Bot, chat_id: int | None) -> None:
    """Show the 'typing...' indicator before a long screen."""
    if chat_id is None:
        return
    try:
        await bot.send_chat_action(chat_id, SenderAction.TYPING_ON)
    except Exception:
        logger.warning("Could not send typing action", exc_info=True)


async def _clear_screen(bot: Bot, user_id: int | None) -> None:
    """MAX has no 'edit in place' navigation, so drop the previous screen."""
    if user_id is None:
        return
    message_id = _state(user_id).pop("screen_message_id", None)
    if not message_id:
        return
    try:
        await bot.delete_message(message_id)
    except Exception:
        logger.warning("Could not delete MAX message %s", message_id, exc_info=True)


def _remember_screen(user_id: int | None, response) -> None:
    """Track the message that currently represents the user's screen."""
    if user_id is None or response is None:
        return
    message = getattr(response, "message", None)
    message_id = getattr(getattr(message, "body", None), "mid", None) or getattr(message, "message_id", None)
    if message_id:
        _state(user_id)["screen_message_id"] = message_id


def _remember_section(user_id: int | None, section: str) -> None:
    """Remember the screen the user came from so 'Назад' can walk back to it."""
    if user_id is not None:
        _state(user_id)["consult_origin"] = section


def _remember_schedule_origin(user_id: int | None, section: str) -> None:
    """Remember which screen opened the schedule, so its 'Назад' returns there."""
    if user_id is not None:
        _state(user_id)["schedule_origin"] = section


def _ege_keyboard() -> dict[str, Any]:
    return (
        InlineKeyboardBuilder()
        .callback(C.BTN_CHOOSE_TARIFF, C.CB_CHOOSE_TARIFF)
        .callback(C.BTN_SCHEDULE, C.CB_SCHEDULE)
        .callback(C.BTN_FREE_LESSON, C.CB_FREE_LESSON)
        .callback(C.BTN_BACK, C.CB_COURSE)
        .callback(C.BTN_HOME, C.CB_HOME)
        .adjust(1, 1, 1, 2)
        .as_markup()
    )


def _olymp_keyboard() -> dict[str, Any]:
    return (
        InlineKeyboardBuilder()
        .callback(C.BTN_CHOOSE_TARIFF, C.CB_OLYMP_CHOOSE_TARIFF)
        .callback(C.BTN_FREE_LESSON, C.CB_FREE_LESSON)
        .callback(C.BTN_BACK, C.CB_COURSE)
        .callback(C.BTN_HOME, C.CB_HOME)
        .adjust(1, 1, 2)
        .as_markup()
    )


def _olymp_tariff_choice_keyboard() -> dict[str, Any]:
    return (
        InlineKeyboardBuilder()
        .callback(C.BTN_OLYMP_TARIFF_BASIC, C.CB_OLYMP_TARIFF_BASIC)
        .callback(C.BTN_OLYMP_TARIFF_PRO, C.CB_OLYMP_TARIFF_PRO)
        .callback(C.BTN_BACK, C.CB_OLYMP_TARIFF_BACK)
        .adjust(1, 1, 1)
        .as_markup()
    )


def _tariff_detail_keyboard(back_callback: str = C.CB_TARIFF_DETAIL_BACK) -> dict[str, Any]:
    return (
        InlineKeyboardBuilder()
        .callback(C.BTN_TARIFF_SIGNUP, C.CB_TARIFF_SIGNUP)
        .callback(C.BTN_BACK, back_callback)
        .callback(C.BTN_HOME, C.CB_HOME)
        .adjust(1, 2)
        .as_markup()
    )


def _tariff_choice_keyboard() -> dict[str, Any]:
    return (
        InlineKeyboardBuilder()
        .callback(C.BTN_TARIFF_STANDARD, C.CB_TARIFF_STANDARD)
        .callback(C.BTN_TARIFF_PRO, C.CB_TARIFF_PRO)
        .callback(C.BTN_TARIFF_VIP, C.CB_TARIFF_VIP)
        .callback(C.BTN_BACK, C.CB_TARIFF_BACK)
        .adjust(1, 1, 1, 1)
        .as_markup()
    )


async def _swap_ege_keyboard(
    bot: Bot,
    user_id: int | None,
    keyboard: dict[str, Any],
    text: str | None = None,
) -> None:
    """Keep the tariff text and replace only its buttons."""
    if user_id is None:
        return
    message_id = _state(user_id).get("screen_message_id")
    if not message_id:
        logger.warning("No screen message to swap tariff buttons for user %s", user_id)
        return
    try:
        await bot.edit_message(
            message_id=str(message_id),
            text=text if text is not None else T.course_ege_page(for_max=True),
            keyboard=keyboard,
            format=HTML,
            notify=False,
        )
    except Exception:
        logger.warning("Could not swap MAX tariff buttons", exc_info=True)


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
    """Dormant: the subscription gate is off, kept so it can be switched back on."""
    builder = InlineKeyboardBuilder()
    if MAX_CHANNEL_LINK:
        builder.link(_channel_button_text(), MAX_CHANNEL_LINK)
    builder.callback("✅ Я подписан!", C.CB_CHECK_SUBSCRIPTION)
    builder.adjust(1, 1)
    return builder.as_markup()


def _main_menu_keyboard() -> dict[str, Any]:
    builder = (
        InlineKeyboardBuilder()
        .callback(C.BTN_COURSE, C.CB_COURSE)
        .callback("Отзывы ⭐️", C.CB_REVIEWS)
        .callback("Наши уроки ✍️", C.CB_LESSONS)
        .callback("Полезные материалы 📝", C.CB_MATERIALS)
        .callback(C.BTN_FREE_LESSON, C.CB_FREE_LESSON)
        .callback("Задать вопрос ✏️", C.CB_ASK_QUESTION)
        .callback(C.BTN_ABOUT, C.CB_ABOUT)
        .adjust(1, 1, 1, 1, 1, 1, 1)
    )
    return builder.as_markup()


def _home_keyboard() -> dict[str, Any]:
    return InlineKeyboardBuilder().callback(C.BTN_HOME, C.CB_HOME).as_markup()


def _profile_keyboard(ege: str, oge: str, olymp: str, *, olymp_first: bool = False) -> dict[str, Any]:
    """Three exam profiles in a row plus a way home."""
    profiles = [(C.BTN_EGE, ege), (C.BTN_OGE, oge), (C.BTN_OLYMP, olymp)]
    if olymp_first:
        profiles.insert(0, profiles.pop())
    builder = InlineKeyboardBuilder()
    for label, payload in profiles:
        builder.callback(label, payload)
    return builder.callback(C.BTN_HOME, C.CB_HOME).adjust(3, 1).as_markup()


def _stub_keyboard(back_callback: str) -> dict[str, Any]:
    return (
        InlineKeyboardBuilder()
        .callback(C.BTN_FREE_LESSON, C.CB_FREE_LESSON)
        .callback(C.BTN_BACK, back_callback)
        .callback(C.BTN_HOME, C.CB_HOME)
        .adjust(1, 2)
        .as_markup()
    )


def _reviews_keyboard(index: int) -> dict[str, Any]:
    return (
        InlineKeyboardBuilder()
        .callback(C.BTN_REVIEW_PREV, C.CB_REVIEW_PREV)
        .callback(R.counter_label(index), C.CB_REVIEW_COUNTER)
        .callback(C.BTN_REVIEW_NEXT, C.CB_REVIEW_NEXT)
        .link(C.BTN_ALL_REVIEWS, C.REVIEWS_URL)
        .callback(C.BTN_COURSE, C.CB_COURSE)
        .callback(C.BTN_FREE_LESSON, C.CB_JOIN)
        .callback(C.BTN_HOME, C.CB_HOME)
        .adjust(3, 1, 1, 1, 1)
        .as_markup()
    )


async def _send_text(
    bot: Bot,
    *,
    chat_id: int | None = None,
    user_id: int | None = None,
    text: str,
    keyboard: dict[str, Any] | None = None,
    track: bool = True,
):
    response = await bot.send_message(
        chat_id=chat_id,
        user_id=None if chat_id is not None else user_id,
        text=text,
        keyboard=keyboard,
        format=HTML,
    )
    if track:
        _remember_screen(user_id if user_id is not None else chat_id, response)
    return response


async def _send_media(
    bot: Bot,
    *,
    chat_id: int | None = None,
    user_id: int | None = None,
    path: str,
    kind: str,
    caption: str,
    keyboard: dict[str, Any] | None = None,
    track: bool = True,
):
    attachment = await _upload(bot, path, kind)
    response = await bot.send_message(
        chat_id=chat_id,
        user_id=None if chat_id is not None else user_id,
        text=caption,
        attachments=[attachment] if attachment else None,
        keyboard=keyboard,
        format=HTML,
    )
    if track:
        _remember_screen(user_id if user_id is not None else chat_id, response)
    return response


async def _send_photo(
    bot: Bot,
    *,
    chat_id: int | None = None,
    user_id: int | None = None,
    photo_path: str,
    caption: str,
    keyboard: dict[str, Any] | None = None,
    track: bool = True,
):
    _, attachment = await _upload_jpeg(bot, photo_path)
    response = await bot.send_message(
        chat_id=chat_id,
        user_id=None if chat_id is not None else user_id,
        text=caption,
        attachments=[attachment] if attachment else None,
        keyboard=keyboard,
        format=HTML,
    )
    if track:
        _remember_screen(user_id if user_id is not None else chat_id, response)
    return response


async def _send_video(
    bot: Bot,
    *,
    chat_id: int | None = None,
    user_id: int | None = None,
    video_path: str,
    caption: str,
    keyboard: dict[str, Any] | None = None,
    track: bool = True,
):
    return await _send_media(
        bot,
        chat_id=chat_id,
        user_id=user_id,
        path=video_path,
        kind="video",
        caption=caption,
        keyboard=keyboard,
        track=track,
    )


async def show_main_menu(bot: Bot, *, chat_id: int, user_id: int) -> None:
    await _clear_screen(bot, user_id)
    _state(user_id).pop("consult_origin", None)
    await _typing(bot, chat_id)
    await _send_photo(
        bot,
        chat_id=chat_id,
        user_id=user_id,
        photo_path=C.screen_photo(C.PHOTO_MAIN_MENU),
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
    """Every user lands straight on the main menu — no subscription gate."""
    if first_name:
        _state(user_id)["first_name"] = first_name
    await show_main_menu(bot, chat_id=chat_id, user_id=user_id)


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


async def _ack(event, toast: str | None = None) -> tuple[int | None, int | None]:
    """Confirm the tap (optionally with a toast) and return the chat to answer in."""
    chat_id, user_id, first_name = _from_event(event)
    if user_id is not None and first_name:
        _state(user_id)["first_name"] = first_name
    payload = getattr(getattr(event.update, "callback", None), "payload", None)
    logger.info("callback payload=%s chat_id=%s user_id=%s", payload, chat_id, user_id)
    state_key = user_id if user_id is not None else chat_id
    if state_key is not None and payload != C.CB_ASK_QUESTION_WRITE:
        # Any other button means the user moved on: the next message is not a question.
        _state(state_key).pop("awaiting_question", None)
    try:
        await event.answer(notification=toast)
    except Exception:
        logger.warning("Could not acknowledge callback %s", payload, exc_info=True)
    return chat_id, user_id


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()

    async def show_stub(bot: Bot, chat_id: int, user_id: int, section: str, back_callback: str) -> None:
        await _clear_screen(bot, user_id)
        await _typing(bot, chat_id)
        await _send_text(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.coming_soon(section),
            keyboard=_stub_keyboard(back_callback),
        )

    async def show_lessons(bot: Bot, chat_id: int, user_id: int) -> None:
        await _clear_screen(bot, user_id)
        _remember_section(user_id, C.CB_LESSONS)
        _remember_schedule_origin(user_id, C.CB_LESSONS)
        await _typing(bot, chat_id)
        kb = (
            InlineKeyboardBuilder()
            .callback(C.BTN_COURSE, C.CB_COURSE)
            .callback(C.BTN_SCHEDULE, C.CB_SCHEDULE)
            .callback(C.BTN_FREE_LESSON, C.CB_FREE_LESSON)
            .callback(C.BTN_HOME, C.CB_HOME)
            .adjust(1, 1, 1, 1)
            .as_markup()
        )
        await _send_photo(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            photo_path=C.screen_photo(C.PHOTO_LESSONS),
            caption=T.lessons_page(),
            keyboard=kb,
        )

    async def show_free_lesson(bot: Bot, chat_id: int, user_id: int) -> None:
        await _clear_screen(bot, user_id)
        await _typing(bot, chat_id)
        back_callback = _state(user_id).get("consult_origin", C.CB_HOME)
        kb = (
            InlineKeyboardBuilder()
            .callback("Выбрать время ✏️", C.CB_BOOK_CONSULTATION)
            .callback(C.BTN_BACK, back_callback)
            .callback(C.BTN_HOME, C.CB_HOME)
            .adjust(1, 1, 1)
            .as_markup()
        )
        await _send_photo(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            photo_path=C.screen_photo(C.PHOTO_CONSULTATION),
            caption=T.free_consultation_page(),
            keyboard=kb,
        )

    async def show_course_menu(bot: Bot, chat_id: int, user_id: int) -> None:
        await _clear_screen(bot, user_id)
        await _send_text(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.course_menu(),
            keyboard=_profile_keyboard(C.CB_COURSE_EGE, C.CB_COURSE_OGE, C.CB_COURSE_OLYMP, olymp_first=True),
        )

    async def show_course_ege(bot: Bot, chat_id: int, user_id: int) -> None:
        await _clear_screen(bot, user_id)
        _remember_section(user_id, C.CB_COURSE_EGE)
        _remember_schedule_origin(user_id, C.CB_COURSE_EGE)
        await _typing(bot, chat_id)
        await _send_text(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.course_ege_page(for_max=True),
            keyboard=_ege_keyboard(),
        )

    async def show_course_olymp(bot: Bot, chat_id: int, user_id: int) -> None:
        await _clear_screen(bot, user_id)
        _remember_section(user_id, C.CB_COURSE_OLYMP)
        await _typing(bot, chat_id)
        await _send_text(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.course_olymp_page(),
            keyboard=_olymp_keyboard(),
        )

    async def show_materials(bot: Bot, chat_id: int, user_id: int) -> None:
        await _clear_screen(bot, user_id)
        await _send_photo(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            photo_path=C.MATERIALS_MENU_IMAGE_PATH,
            caption=T.materials_profile_menu(),
            keyboard=_profile_keyboard(
                C.CB_MATERIALS_EGE, C.CB_MATERIALS_OGE, C.CB_MATERIALS_OLYMP, olymp_first=True
            ),
        )

    async def show_materials_ege(bot: Bot, chat_id: int, user_id: int) -> None:
        await _clear_screen(bot, user_id)
        kb = (
            InlineKeyboardBuilder()
            .callback("Сборник разговорных фраз 🗣️", C.CB_PHRASES)
            .callback("ТОП-25 Вузов РФ 🏫", C.CB_TOP25)
            .callback("Writing books📚", C.CB_WRITING)
            .callback("Magazines 📰", C.CB_MAGAZINES)
            .callback(C.BTN_BACK, C.CB_MATERIALS)
            .callback(C.BTN_HOME, C.CB_HOME)
            .adjust(1, 1, 1, 1, 2)
            .as_markup()
        )
        await _send_photo(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            photo_path=C.MATERIALS_MENU_IMAGE_PATH,
            caption=T.materials_menu(),
            keyboard=kb,
        )

    async def show_review_slide(bot: Bot, chat_id: int, user_id: int, index: int) -> None:
        """MAX cannot swap an attachment in place reliably, so replace the message."""
        await _clear_screen(bot, user_id)
        index = R.normalize(index)
        slide = R.get(index)
        await _send_media(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            path=slide.path,
            kind="video" if slide.kind == "video" else "image",
            caption=slide.caption_max,
            keyboard=_reviews_keyboard(index),
        )
        _state(user_id)["review_index"] = index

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
        await _send_text(event.bot, chat_id=chat_id, text=T.help_text(), track=False)

    @dp.message_callback(CallbackData(C.CB_HOME))
    async def on_home(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await show_main_menu(event.bot, chat_id=chat_id, user_id=user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_REVIEWS))
    async def on_reviews(event):
        chat_id, user_id = await _ack(event, C.TOAST_REVIEWS)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        _remember_section(user_id, C.CB_REVIEWS)
        await show_review_slide(event.bot, chat_id, user_id, 0)

    @dp.message_callback(CallbackData(C.CB_REVIEW_PREV))
    async def on_review_prev(event):
        chat_id, user_id = await _ack(event, C.TOAST_REVIEWS)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await show_review_slide(event.bot, chat_id, user_id, _state(user_id).get("review_index", 0) - 1)

    @dp.message_callback(CallbackData(C.CB_REVIEW_NEXT))
    async def on_review_next(event):
        chat_id, user_id = await _ack(event, C.TOAST_REVIEWS)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await show_review_slide(event.bot, chat_id, user_id, _state(user_id).get("review_index", 0) + 1)

    @dp.message_callback(CallbackData(C.CB_REVIEW_COUNTER))
    async def on_review_counter(event):
        """The counter in the middle of the row is a label, not a real button."""
        _, user_id, _ = _from_event(event)
        index = _state(user_id).get("review_index", 0) if user_id is not None else 0
        await _ack(event, f"Отзыв {R.counter_label(index)} ⭐️")

    @dp.message_callback(CallbackData(C.CB_JOIN))
    async def on_join(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await show_free_lesson(event.bot, chat_id, user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_LESSONS))
    async def on_lessons(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await show_lessons(event.bot, chat_id, user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_SCHEDULE))
    async def on_schedule(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        back = _state(user_id).get("schedule_origin", C.CB_LESSONS)
        _remember_section(user_id, C.CB_SCHEDULE)
        await _clear_screen(event.bot, user_id)
        await _typing(event.bot, chat_id)
        caption = T.schedule_page(for_max=True)
        keyboard = _stub_keyboard(back)
        _, attachment = await _upload_jpeg(event.bot, C.general_schedule_photo())
        response = await event.bot.send_message(
            chat_id=chat_id,
            text=caption,
            attachments=[attachment] if attachment else None,
            keyboard=keyboard,
            format=HTML,
        )
        _remember_screen(user_id, response)

    @dp.message_callback(CallbackData(C.CB_CHOOSE_TARIFF))
    async def on_choose_tariff(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await _swap_ege_keyboard(event.bot, user_id or chat_id, _tariff_choice_keyboard())

    @dp.message_callback(CallbackData(C.CB_TARIFF_BACK))
    async def on_tariff_back(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await _swap_ege_keyboard(event.bot, user_id or chat_id, _ege_keyboard())

    async def show_tariff_detail(event, tariff: str, back_callback: str = C.CB_TARIFF_DETAIL_BACK) -> None:
        """Schedule photo and text. The admin is notified only from «Записаться»."""
        bot = event.bot
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        _state(user_id)["chosen_tariff"] = tariff
        await _clear_screen(bot, user_id)
        caption = T.tariff_schedule_caption(tariff, for_max=True)
        keyboard = _tariff_detail_keyboard(back_callback)
        _, attachment = await _upload_jpeg(bot, C.tariff_schedule_photo(tariff))
        response = await bot.send_message(
            chat_id=chat_id,
            text=caption,
            attachments=[attachment] if attachment else None,
            keyboard=keyboard,
            format=HTML,
        )
        _remember_screen(user_id, response)

    async def book_course(event) -> None:
        bot = event.bot
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        tariff = _state(user_id).get("chosen_tariff", "Не указан")
        if not MAX_ADMIN_ID:
            logger.warning("MAX_ADMIN_ID is empty, so the course booking was not sent to an admin")
        else:
            user = event.update.callback.user if event.update.callback else None
            username = getattr(user, "username", None)
            admin_text = T.admin_course_booking_message(
                user_id=user_id,
                username=f"@{username}" if username else "Нет username",
                first_name=getattr(user, "first_name", None) or "Не указано",
                last_name=getattr(user, "last_name", None) or "Не указано",
                language=getattr(event.update, "user_locale", None) or "Не указан",
                profile_hint=_profile_hint(user_id),
                tariff=tariff,
            )
            try:
                await bot.send_message(user_id=MAX_ADMIN_ID, text=admin_text, format=HTML)
                logger.info("MAX admin %s notified about course tariff %s", MAX_ADMIN_ID, tariff)
            except Exception:
                logger.exception("Failed to notify MAX admin %s about a course booking", MAX_ADMIN_ID)
        await _clear_screen(bot, user_id)
        await _send_text(
            bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.max_booking_thanks(),
            keyboard=_home_keyboard(),
        )

    @dp.message_callback(CallbackData(C.CB_TARIFF_STANDARD))
    async def on_tariff_standard(event):
        await show_tariff_detail(event, "Стандарт")

    @dp.message_callback(CallbackData(C.CB_TARIFF_PRO))
    async def on_tariff_pro(event):
        await show_tariff_detail(event, "Про")

    @dp.message_callback(CallbackData(C.CB_TARIFF_VIP))
    async def on_tariff_vip(event):
        await show_tariff_detail(event, "VIP")

    @dp.message_callback(CallbackData(C.CB_TARIFF_DETAIL_BACK))
    async def on_tariff_detail_back(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await _clear_screen(event.bot, user_id)
        await _send_text(
            event.bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.course_ege_page(for_max=True),
            keyboard=_tariff_choice_keyboard(),
        )

    @dp.message_callback(CallbackData(C.CB_OLYMP_CHOOSE_TARIFF))
    async def on_olymp_choose_tariff(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await _swap_ege_keyboard(
            event.bot, user_id or chat_id, _olymp_tariff_choice_keyboard(), T.course_olymp_page()
        )

    @dp.message_callback(CallbackData(C.CB_OLYMP_TARIFF_BACK))
    async def on_olymp_tariff_back(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await _swap_ege_keyboard(event.bot, user_id or chat_id, _olymp_keyboard(), T.course_olymp_page())

    @dp.message_callback(CallbackData(C.CB_OLYMP_TARIFF_BASIC))
    async def on_olymp_tariff_basic(event):
        await show_tariff_detail(event, C.OLYMP_TARIFF_BASIC, C.CB_OLYMP_TARIFF_DETAIL_BACK)

    @dp.message_callback(CallbackData(C.CB_OLYMP_TARIFF_PRO))
    async def on_olymp_tariff_pro(event):
        await show_tariff_detail(event, C.OLYMP_TARIFF_PRO, C.CB_OLYMP_TARIFF_DETAIL_BACK)

    @dp.message_callback(CallbackData(C.CB_OLYMP_TARIFF_DETAIL_BACK))
    async def on_olymp_tariff_detail_back(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await _clear_screen(event.bot, user_id)
        await _send_text(
            event.bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.course_olymp_page(),
            keyboard=_olymp_tariff_choice_keyboard(),
        )

    @dp.message_callback(CallbackData(C.CB_TARIFF_SIGNUP))
    async def on_tariff_signup(event):
        await book_course(event)

    @dp.message_callback(CallbackData(C.CB_COURSE))
    async def on_course(event):
        chat_id, user_id = await _ack(event, C.TOAST_COURSE)
        if chat_id is None:
            return
        await show_course_menu(event.bot, chat_id, user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_COURSE_EGE))
    async def on_course_ege(event):
        chat_id, user_id = await _ack(event, C.TOAST_COURSE)
        if chat_id is None:
            return
        await show_course_ege(event.bot, chat_id, user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_COURSE_OGE))
    async def on_course_oge(event):
        chat_id, user_id = await _ack(event, C.TOAST_SOON)
        if chat_id is None:
            return
        await show_stub(event.bot, chat_id, user_id or chat_id, "Подготовка к ОГЭ", C.CB_COURSE)

    @dp.message_callback(CallbackData(C.CB_COURSE_OLYMP))
    async def on_course_olymp(event):
        chat_id, user_id = await _ack(event, C.TOAST_COURSE)
        if chat_id is None:
            return
        await show_course_olymp(event.bot, chat_id, user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_FREE_LESSON))
    async def on_free_lesson(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        await show_free_lesson(event.bot, chat_id, user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_ABOUT))
    async def on_about(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await _clear_screen(event.bot, user_id)
        _remember_section(user_id, C.CB_ABOUT)
        await _typing(event.bot, chat_id)
        kb = (
            InlineKeyboardBuilder()
            .callback(C.BTN_FREE_LESSON, C.CB_FREE_LESSON)
            .callback(C.BTN_HOME, C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_photo(
            event.bot,
            chat_id=chat_id,
            user_id=user_id,
            photo_path=C.screen_photo(C.PHOTO_ABOUT),
            caption=T.about_page(),
            keyboard=kb,
        )

    @dp.message_callback(CallbackData(C.CB_ASK_QUESTION))
    async def on_ask_question(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await _clear_screen(event.bot, user_id)
        kb = (
            InlineKeyboardBuilder()
            .callback("Задать свой вопрос!", C.CB_ASK_QUESTION_WRITE)
            .callback(C.BTN_HOME, C.CB_HOME)
            .adjust(1, 1)
            .as_markup()
        )
        await _send_text(event.bot, chat_id=chat_id, user_id=user_id, text=T.ask_question_page(), keyboard=kb)

    @dp.message_callback(CallbackData(C.CB_ASK_QUESTION_WRITE))
    async def on_ask_question_write(event):
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await _clear_screen(event.bot, user_id)
        _state(user_id)["awaiting_question"] = True
        await _send_text(
            event.bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.ask_question_prompt(),
            keyboard=_home_keyboard(),
        )

    @dp.message_callback(CallbackData(C.CB_BOOK_CONSULTATION))
    async def on_book_consultation(event):
        bot = event.bot
        chat_id, user_id = await _ack(event)
        if chat_id is None:
            return
        if not MAX_ADMIN_ID:
            logger.warning("MAX_ADMIN_ID is empty, so the consultation was not sent to an admin")
        else:
            user = event.update.callback.user if event.update.callback else None
            username = getattr(user, "username", None)
            admin_text = T.admin_booking_message(
                user_id=user_id or chat_id,
                username=f"@{username}" if username else "Нет username",
                first_name=getattr(user, "first_name", None) or "Не указано",
                last_name=getattr(user, "last_name", None) or "Не указано",
                language=getattr(event.update, "user_locale", None) or "Не указан",
                profile_hint=_profile_hint(user_id or chat_id),
            )
            try:
                await bot.send_message(user_id=MAX_ADMIN_ID, text=admin_text, format=HTML)
                logger.info("MAX admin %s notified about a consultation", MAX_ADMIN_ID)
            except Exception:
                logger.exception("Failed to notify MAX admin %s about a consultation", MAX_ADMIN_ID)

        await _clear_screen(bot, user_id or chat_id)
        await _send_text(
            bot,
            chat_id=chat_id,
            user_id=user_id or chat_id,
            text=T.max_booking_thanks(),
            keyboard=_home_keyboard(),
        )

    @dp.message_callback(CallbackData(C.CB_MATERIALS))
    async def on_materials(event):
        chat_id, user_id = await _ack(event, C.TOAST_MATERIALS)
        if chat_id is None:
            return
        await show_materials(event.bot, chat_id, user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_MATERIALS_EGE))
    async def on_materials_ege(event):
        chat_id, user_id = await _ack(event, C.TOAST_MATERIALS)
        if chat_id is None:
            return
        await show_materials_ege(event.bot, chat_id, user_id or chat_id)

    @dp.message_callback(CallbackData(C.CB_MATERIALS_OGE))
    async def on_materials_oge(event):
        chat_id, user_id = await _ack(event, C.TOAST_SOON)
        if chat_id is None:
            return
        await show_stub(event.bot, chat_id, user_id or chat_id, "Материалы для ОГЭ", C.CB_MATERIALS)

    @dp.message_callback(CallbackData(C.CB_MATERIALS_OLYMP))
    async def on_materials_olymp(event):
        chat_id, user_id = await _ack(event, C.TOAST_SOON)
        if chat_id is None:
            return
        await show_stub(event.bot, chat_id, user_id or chat_id, "Материалы для олимпиад", C.CB_MATERIALS)

    def _material_keyboard(download_label: str, url: str) -> dict[str, Any]:
        return (
            InlineKeyboardBuilder()
            .link(download_label, url)
            .callback(C.BTN_BACK, C.CB_MATERIALS_EGE)
            .callback(C.BTN_HOME, C.CB_HOME)
            .adjust(1, 2)
            .as_markup()
        )

    @dp.message_callback(CallbackData(C.CB_PHRASES))
    async def on_phrases(event):
        chat_id, user_id = await _ack(event, C.TOAST_MATERIALS)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await _clear_screen(event.bot, user_id)
        await _send_photo(
            event.bot,
            chat_id=chat_id,
            user_id=user_id,
            photo_path=C.PHRASES_COVER_PATH,
            caption=T.phrases_material(),
            keyboard=_material_keyboard("Скачать 📥", C.YANDEX_PHRASES_URL),
        )

    @dp.message_callback(CallbackData(C.CB_TOP25))
    async def on_top25(event):
        chat_id, user_id = await _ack(event, C.TOAST_MATERIALS)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await _clear_screen(event.bot, user_id)
        await _send_photo(
            event.bot,
            chat_id=chat_id,
            user_id=user_id,
            photo_path=C.TOP25_COVER_PATH,
            caption=T.top25_material(),
            keyboard=_material_keyboard("Скачать 📥", C.YANDEX_TOP25_URL),
        )

    @dp.message_callback(CallbackData(C.CB_WRITING))
    async def on_writing(event):
        chat_id, user_id = await _ack(event, C.TOAST_MATERIALS)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await _clear_screen(event.bot, user_id)
        await _send_text(
            event.bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.writing_material(),
            keyboard=_material_keyboard("Забрать 📥", C.YANDEX_WRITING_URL),
        )

    @dp.message_callback(CallbackData(C.CB_MAGAZINES))
    async def on_magazines(event):
        chat_id, user_id = await _ack(event, C.TOAST_MATERIALS)
        if chat_id is None:
            return
        user_id = user_id or chat_id
        await _clear_screen(event.bot, user_id)
        await _send_text(
            event.bot,
            chat_id=chat_id,
            user_id=user_id,
            text=T.magazines_material(),
            keyboard=_material_keyboard("Забрать 📥", C.YANDEX_MAGAZINES_URL),
        )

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

        await _clear_screen(event.bot, state_key)
        await _send_text(
            event.bot,
            chat_id=chat_id,
            user_id=state_key,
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
    _load_state()
    autosave = asyncio.create_task(_autosave_state())
    # systemd stops the service with SIGTERM: stop cleanly so the state is saved.
    main_task = asyncio.current_task()
    try:
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, main_task.cancel)
    except (NotImplementedError, RuntimeError):
        pass
    try:
        await _run(bot, dp)
    except asyncio.CancelledError:
        logger.info("MAX bot stopping")
    finally:
        autosave.cancel()
        _save_state()
        try:
            await bot.close_session()
        except Exception:
            logger.warning("Could not close MAX HTTP session", exc_info=True)


async def _run(bot: Bot, dp: Dispatcher) -> None:

    me = await bot.get_me()
    logger.info("MAX bot identity: id=%s username=%s", me.user_id, me.username)
    if MAX_ADMIN_ID:
        logger.info("Bookings will be sent to MAX admin %s", MAX_ADMIN_ID)
    else:
        logger.warning("MAX_ADMIN_ID is empty. Consultation and course bookings will not reach an admin.")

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
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("MAX bot stopped")
    except BaseException:
        logger.exception("MAX bot crashed, process is exiting")
        raise
