"""Reviews carousel slides shared by both bots.

Each slide is a photo or a video with a short caption. To add a real review,
drop the file into materials/reviews/ and append an entry here.
"""

from dataclasses import dataclass

from core.constants import EGE_REVIEW_PHOTO_PATH

REVIEWS_DIR = "materials/reviews"


@dataclass(frozen=True)
class ReviewSlide:
    kind: str  # "photo" or "video"
    path: str
    caption: str


# Real reviews live in materials/reviews/. The files themselves are not in git:
# ksenia_review.png, danya.png, malikafin_comp.mp4.
# Names are bold, achievement lines are italic. The review quote stays regular.
SLIDES: list[ReviewSlide] = [
    ReviewSlide(
        kind="photo",
        path="materials/reviews/ksenia_review.png",
        caption=(
            "<b>Ксения</b>\n"
            "<i>- Призер ВсОШ по Английскому языку 🏆\n"
            "- Призер нескольких Перечневых Олимпиад за 2024/2025 и 2025/2026 годы 🥇</i>"
        ),
    ),
    ReviewSlide(
        kind="photo",
        path=EGE_REVIEW_PHOTO_PATH,
        caption=(
            "<b>Даниил</b>\n"
            "<i>- Подготовка к ЕГЭ\n"
            "- Поступил в РУДН 🥇</i>\n"
            "\n"
            "Хочу сказать большое спасибо Марату за занятия!\n"
            "Мне очень нравится, как проходят уроки. Объясняют всё очень понятно и простым языком. "
            "Я стал лучше говорить и понимать английскую речь на слух. Постоянно разбираем актуальные "
            "задания из ЕГЭ. Уроки проходят в комфортной атмосфере. Советую )\n"
            "Слова особенно запоминаются, когда материал преподносится не скучно, а в необычных форматах, "
            "например шутки и истории"
        ),
    ),
    ReviewSlide(
        kind="video",
        path="materials/reviews/malikafin_comp.mp4",
        caption=(
            "<b>Малика</b>\n"
            "<i>ОГЭ 67/68 за 4 месяца 🥇</i>"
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
    return f"{normalize(index) + 1}/{total()}"
