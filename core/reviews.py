"""Reviews carousel slides shared by both bots.

Each slide is a photo or a video with a short caption. To add a real review,
drop the file into materials/reviews/ and append an entry here.
"""

from dataclasses import dataclass

REVIEWS_DIR = "materials/reviews"


@dataclass(frozen=True)
class ReviewSlide:
    kind: str  # "photo" or "video"
    path: str
    caption: str


# The first slide is Ksenia's review. The photo lives at materials/reviews/ksenia_review.png.
SLIDES: list[ReviewSlide] = [
    ReviewSlide(
        kind="photo",
        path="materials/reviews/ksenia_review.png",
        caption=(
            "Ксения\n"
            "- Призер ВсОШ по Английскому языку 🏆\n"
            "- Призер нескольких Перечневых Олимпиад за 2024/2025 и 2025/2026 годы 🥇"
        ),
    ),
    ReviewSlide(
        kind="photo",
        path="materials/free_lesson.png",
        caption=(
            "<b>Марк, 9 класс — ОГЭ на 5</b>\n\n"
            "<i>«Занятия в маленькой группе — это топ. Не спрячешься за спинами, "
            "говоришь каждый урок, и уровень растёт сам собой»</i> ⭐️"
        ),
    ),
    ReviewSlide(
        kind="video",
        path="animation_logo.mp4",
        caption=(
            "<b>Видеоотзыв: Кира, олимпиадница</b>\n\n"
            "<i>«Призёр Высшей пробы по английскому. Отдельное спасибо за разборы "
            "олимпиадных заданий и за то, что всегда на связи»</i> ⭐️"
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
