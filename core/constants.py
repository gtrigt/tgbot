"""Paths, URLs and callback payload names shared by both bots."""

import os

# Media paths (relative to project root)
WELCOME_VIDEO_PATH = "animation_logo.mp4"
MAIN_MENU_IMAGE_PATH = "materials/main_page_compressed.jpg"
MATERIALS_MENU_IMAGE_PATH = os.path.join("materials", "материалы_фото_compressed.jpg")
# The Standard file was named both ways. Prefer the latest spelling, then the earlier one.
TARIFF_SCHEDULE_PHOTOS = {
    "Стандарт": [
        os.path.join("materials", "Stardart_schedule.png"),
        os.path.join("materials", "Standart_schedule.png"),
        "Stardart_schedule.png",
        "Standart_schedule.png",
    ],
    "Про": [
        os.path.join("materials", "Pro_schedule.png"),
        "Pro_schedule.png",
    ],
    "VIP": [
        os.path.join("materials", "VIP_schedule.png"),
        "VIP_schedule.png",
    ],
}


def tariff_schedule_photo(tariff: str) -> str:
    """Return the first schedule image that is actually on disk."""
    candidates = TARIFF_SCHEDULE_PHOTOS.get(tariff, [])
    for path in candidates:
        if os.path.exists(path):
            return path
    return candidates[0] if candidates else ""
PHRASES_COVER_PATH = os.path.join("materials", "Обложка_словарь.png")
TOP25_COVER_PATH = os.path.join("materials", "Обложка_вуз.png")

# External links
REVIEWS_URL = "https://telegra.ph/Samye-chestnye-otzyvy-ot-samyh-luchshih-uchenikov-01-12"
YANDEX_PHRASES_URL = "https://disk.yandex.ru/d/WDh3HMzOMipruQ"
YANDEX_TOP25_URL = "https://disk.yandex.ru/d/a4R1HUh5FFatsA"
YANDEX_WRITING_URL = "https://disk.yandex.ru/d/vCxji0GO3gLfPQ"
YANDEX_MAGAZINES_URL = "https://disk.yandex.ru/d/wpBxAvwL2gEqvA"

# Callback payload identifiers (same in TG and MAX)
CB_CHECK_SUBSCRIPTION = "check_subscription"
CB_REVIEWS = "reviews"
CB_LESSONS = "lessons"
CB_MATERIALS = "materials"
CB_FREE_LESSON = "free_lesson"
CB_ASK_QUESTION = "ask_question"
CB_ASK_QUESTION_WRITE = "ask_question_write"
CB_ABOUT = "about"
CB_HOME = "home"
CB_JOIN = "join"
CB_BOOK_CONSULTATION = "book_consultation"
CB_PHRASES = "phrases"
CB_TOP25 = "top25"
CB_WRITING = "writing"
CB_MAGAZINES = "magazines"

# Course signup
CB_COURSE = "course"
CB_COURSE_EGE = "course_ege"
CB_COURSE_OGE = "course_oge"
CB_COURSE_OLYMP = "course_olymp"

# Materials split by exam profile
CB_MATERIALS_EGE = "materials_ege"
CB_MATERIALS_OGE = "materials_oge"
CB_MATERIALS_OLYMP = "materials_olymp"

CB_SCHEDULE = "schedule"
CB_CHOOSE_TARIFF = "choose_tariff"
CB_TARIFF_STANDARD = "tariff_standard"
CB_TARIFF_PRO = "tariff_pro"
CB_TARIFF_VIP = "tariff_vip"
CB_TARIFF_BACK = "tariff_back"
CB_TARIFF_SIGNUP = "tariff_signup"
CB_TARIFF_DETAIL_BACK = "tariff_detail_back"

# Reviews carousel
CB_REVIEW_PREV = "review_prev"
CB_REVIEW_NEXT = "review_next"
CB_REVIEW_COUNTER = "review_counter"

# Button labels shared by both bots
BTN_COURSE = "Записаться на курс ⚡️"
BTN_FREE_LESSON = "🫶 Бесплатная консультация 🫶"
BTN_SCHEDULE = "Расписание 🗓"
BTN_CHOOSE_TARIFF = "Выбрать тариф ⬅️"
BTN_TARIFF_STANDARD = "Стандарт 🍏"
BTN_TARIFF_PRO = "Про 🫐"
BTN_TARIFF_VIP = "VIP 🎁"
BTN_TARIFF_SIGNUP = "Записаться ✅"
# Custom emoji icons on Стандарт / Про / VIP. Telegram draws this icon before the label.
EMOJI_BTN_TARIFF_STANDARD = "5235745573990054257"
EMOJI_BTN_TARIFF_PRO = "5237847848812298572"
EMOJI_BTN_TARIFF_VIP = "5429286352355091905"
BTN_HOME = "Домой 🏠"
BTN_BACK = "Назад ⏪"
BTN_EGE = "ЕГЭ"
BTN_OGE = "ОГЭ"
BTN_OLYMP = "Олимпиады"
BTN_ALL_REVIEWS = "Читать все отзывы 📖"
BTN_REVIEW_PREV = "◀️"
BTN_REVIEW_NEXT = "▶️"
BTN_ABOUT = "О нашей школе и формате занятий 🛋️"

# Toast notifications shown when a button is tapped
TOAST_COURSE = "Подбираем программу ⚡️"
TOAST_MATERIALS = "Загружаем материалы ⚡️"
TOAST_REVIEWS = "Листаем отзывы ⭐️"
TOAST_SOON = "Раздел скоро откроется 🚧"
