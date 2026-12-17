"""Paths, URLs and callback payload names shared by both bots."""

import os

# Media paths (relative to project root)
WELCOME_VIDEO_PATH = "animation_logo.mp4"
MAIN_MENU_IMAGE_PATH = os.path.join("materials", "Ushool.png")
MATERIALS_MENU_IMAGE_PATH = os.path.join("materials", "материалы_фото_compressed.jpg")
# Names match the files on the server: Standart_schedule.png, Pro_schedule.png, VIP_schedule.png.
_SCHEDULE_FILENAMES = {
    "Стандарт": "Standart_schedule.png",
    "Про": "Pro_schedule.png",
    "VIP": "VIP_schedule.png",
    "Олимпиады: Базовый": "Olymp_Basic_schedule.jpg",
    "Олимпиады: Про": "Olymp_Pro_schedule.jpg",
}
# Olympiad tariff names. The admin sees them in the booking, so they say "Олимпиады".
OLYMP_TARIFF_BASIC = "Олимпиады: Базовый"
OLYMP_TARIFF_PRO = "Олимпиады: Про"
# Screen photos. Filenames match the files on the server.
PHOTO_MAIN_MENU = "Ushool.png"
PHOTO_CONSULTATION = "freelesson.png"
PHOTO_ABOUT = "boutus.png"
PHOTO_LESSONS = "lessons.png"

# constants.py lives in core/, the pictures live next to bot.py.
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = _PROJECT_ROOT


def screen_photo(filename: str) -> str:
    return _find_project_file(
        os.path.join("materials", filename),
        os.path.join("Materials", filename),
        filename,
    )


def _find_project_file(*relative_paths: str) -> str:
    """Return the first existing path next to the bot, otherwise the first candidate."""
    candidates = [os.path.join(_PROJECT_ROOT, relative) for relative in relative_paths]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return candidates[0]


def tariff_schedule_photo(tariff: str) -> str:
    """Find the schedule image next to the bot, not only in the current folder."""
    name = _SCHEDULE_FILENAMES[tariff]
    return _find_project_file(
        os.path.join("materials", name),
        name,
        os.path.join("materials", "reviews", name),
    )


def general_schedule_photo() -> str:
    return _find_project_file(
        os.path.join("materials", "General.png"),
        os.path.join("Materials", "General.png"),
        "General.png",
    )


def prepare_photo_jpeg(path: str) -> tuple[str, bytes | None]:
    """Shrink a PNG so Telegram accepts it as a photo.

    A raw screenshot is often rejected: width + height must stay under 10000,
    otherwise the bot falls back to a text message with no picture.
    """
    if not os.path.isfile(path):
        return path, None
    import io

    from PIL import Image

    with Image.open(path) as img:
        img = img.convert("RGB")
        width, height = img.size
        limit = 9000
        if width + height > limit:
            scale = limit / (width + height)
            img = img.resize(
                (max(1, int(width * scale)), max(1, int(height * scale))),
                Image.Resampling.LANCZOS,
            )
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        return path, buffer.getvalue()


def tariff_schedule_jpeg(tariff: str) -> tuple[str, bytes | None]:
    return prepare_photo_jpeg(tariff_schedule_photo(tariff))
PHRASES_COVER_PATH = os.path.join("materials", "Обложка_словарь.png")
TOP25_COVER_PATH = os.path.join("materials", "Обложка_вуз.png")

# External links
SITE_URL = "https://uschoolacademy.ru"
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

# Olympiad tariffs: same flow as ЕГЭ, own buttons so «Назад» returns to olympiads
CB_OLYMP_CHOOSE_TARIFF = "olymp_choose_tariff"
CB_OLYMP_TARIFF_BACK = "olymp_tariff_back"
CB_OLYMP_TARIFF_BASIC = "olymp_tariff_basic"
CB_OLYMP_TARIFF_PRO = "olymp_tariff_pro"
CB_OLYMP_TARIFF_DETAIL_BACK = "olymp_tariff_detail_back"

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
BTN_OLYMP_TARIFF_BASIC = "БАЗОВЫЙ 🍏"
BTN_OLYMP_TARIFF_PRO = "ПРО 🫐"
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
