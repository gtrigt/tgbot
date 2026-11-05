"""Reviews carousel slides shared by both bots.

Each slide is a photo or a video with a short caption. To add a real review,
drop the file into materials/reviews/ and append an entry here.
"""

from dataclasses import dataclass

REVIEWS_DIR = "materials/reviews"

# Premium (custom) emoji in front of the student's username.
# Leave empty to show the plain 🌟. To get the id, send the emoji to the bot from
# the ADMIN_ID account: the bot replies with the id. Paste it here and restart.
# "891101431" was rejected by Telegram (Document_invalid): real ids are ~19 digits.
REVIEW_STAR_EMOJI_ID = ""
REVIEW_STAR_FALLBACK = "🌟"
_STAR = "{star}"


@dataclass(frozen=True)
class ReviewSlide:
    kind: str  # "photo" or "video"
    path: str
    template: str  # HTML; "{star}" marks the premium emoji

    def _render(self, *, custom_emoji: bool, for_max: bool) -> str:
        star = REVIEW_STAR_FALLBACK
        if custom_emoji and REVIEW_STAR_EMOJI_ID:
            star = f'<tg-emoji emoji-id="{REVIEW_STAR_EMOJI_ID}">{REVIEW_STAR_FALLBACK}</tg-emoji>'
        text = self.template.replace(_STAR, star)
        if for_max:
            text = _max_quotes(text)
        return text

    @property
    def caption(self) -> str:
        """Telegram caption with the premium emoji."""
        return self._render(custom_emoji=True, for_max=False)

    @property
    def caption_plain(self) -> str:
        """Telegram caption with a regular emoji, used if Telegram rejects the premium one."""
        return self._render(custom_emoji=False, for_max=False)

    @property
    def caption_max(self) -> str:
        """MAX has no custom emoji and no quote block: regular emoji and a ▍ bar."""
        return self._render(custom_emoji=False, for_max=True)


def _max_quotes(text: str) -> str:
    """Swap <blockquote> for a ▍ prefix on every line, like the other MAX screens."""
    while "<blockquote>" in text:
        start = text.index("<blockquote>")
        end = text.index("</blockquote>", start)
        inner = text[start + len("<blockquote>"):end]
        barred = "\n".join(f"▍ {line}" if line else "▍" for line in inner.split("\n"))
        text = text[:start] + barred + text[end + len("</blockquote>"):]
    return text


# Real reviews live in materials/reviews/. The files themselves are not in git:
# ksenia_review.png, danya.png, malika_review.mp4.
# Layout follows the saved-message screenshots: name and headings bold,
# results italic, the personal review in a quote block.
SLIDES: list[ReviewSlide] = [
    ReviewSlide(
        kind="photo",
        path="materials/reviews/ksenia_review.png",
        template=(
            "<b>Ксения</b>\n"
            "\n"
            f"{_STAR} @kseniavyhuhol\n"
            "\n"
            "<b>Точка А (6 сентября, 2024)</b>\n"
            "\n"
            "<i>• Призер Регионального этапа ВсОШ, 9й класс\n"
            "• Не было дипломов Перечневых олимпиад\n"
            "• Уровень B2</i>\n"
            "\n"
            "<b>Точка Б (30 апреля, 2026)</b>\n"
            "<i>• Призер ВсОШ по Английскому языку (98/120 баллов), 11й класс\n"
            "• Стала Призером и Победителем 6+ Перечневых олимпиад (2024, 2025 ,2026)\n"
            "• Получила 100 баллов на ЕГЭ\n"
            "• Уровень С2</i>"
        ),
    ),
    ReviewSlide(
        kind="photo",
        path="materials/reviews/danya.png",
        template=(
            "<b>Даниил (ЕГЭ)</b>\n"
            "\n"
            f"{_STAR}anonymous\n"
            "\n"
            "<b>Точка А (13 мая, 2025)</b>\n"
            "\n"
            "<i>• Уровень A0\n"
            "• Пробники ЕГЭ на 0-20 баллов\n"
            "• Не умел использовать язык в речи и на бумаге\n"
            "• Отсутствовало желание готовиться к ЕГЭ</i>\n"
            "\n"
            "<b>Точка Б (31 марта, 2026)</b>\n"
            "\n"
            "<i>• Уровень B1\n"
            "• Последний пробник ЕГЭ - 77 баллов\n"
            "• Научился рассуждать на английском и использовать лексику\n"
            "• Понял всю грамматику ЕГЭ</i>\n"
            "\n"
            "<b>Личный отзыв</b>\n"
            "<blockquote>Хочу сказать большое спасибо Марату за занятия!\n"
            "Мне очень нравится, как проходят уроки. Объясняют всё очень понятно и простым языком. "
            "Я стал лучше говорить и понимать английскую речь на слух. Постоянно разбираем актуальные "
            "задания из ЕГЭ. Уроки проходят в комфортной атмосфере. Советую )\n"
            "Слова особенно запоминаются, когда материал преподносится не скучно, а в необычных форматах, "
            "например шутки и истории</blockquote>"
        ),
    ),
    ReviewSlide(
        kind="video",
        # 4.6 MB re-encode of malikafin_comp.mp4 (48.5 MB): same 398x402, ~400 kbit/s.
        path="materials/reviews/malika_review.mp4",
        template=(
            "<b>Малика (ОГЭ)</b>\n"
            "\n"
            f"{_STAR} @malekulalala\n"
            "\n"
            "<b>Точка А (17 декабря 2025)</b>\n"
            "<i>• Уровень А2\n"
            "• Пробник ОГЭ 40/68 баллов\n"
            "• Не знание 60% правил для ЕГЭ</i>\n"
            "\n"
            "<b>Точка Б (6 июня 2026)</b>\n"
            "<i>• Уровень B1\n"
            "• Экзамен ОГЭ на 67/68 баллов\n"
            "• Полное понимание всего формата экзамена\n"
            "• Знание грамматики и лексики на уровень B1\n"
            "• Отличное использование языка в речи</i>"
        ),
    ),
]


def total() -> int:
    return len(SLIDES)


def get(index: int) -> ReviewSlide:
    """Return the slide at index, wrapping around both ends."""
    return SLIDES[index % len(SLIDES)]


def normalize(index: int) -> int:
    """Clamp any index into the valid range, looping over the edges."""
    return index % len(SLIDES)


def counter_label(index: int) -> str:
    """Number in the middle of the carousel row: just the slide number, no total."""
    return str(normalize(index) + 1)
