"""Paths, URLs and callback payload names shared by both bots."""

import os

# Media paths (relative to project root)
WELCOME_VIDEO_PATH = "animation_logo.mp4"
MAIN_MENU_IMAGE_PATH = "materials/main_page_compressed.jpg"
MATERIALS_MENU_IMAGE_PATH = os.path.join("materials", "материалы_фото_compressed.jpg")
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
CB_TEACHERS = "teachers"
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
