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


# Real reviews live in materials/reviews/. The files themselves are not in git:
# ksenia_review.png, danya.png, malikafin.mp4.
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
        path="materials/reviews/danya.png",
        caption=(
            "Даниил\n"
            "- Подготовка к ЕГЭ\n"
            "- Поступил в РУДН 🥇"
        ),
    ),
    ReviewSlide(
        kind="video",
        path="materials/reviews/malikafin.mp4",
        caption="Малика\nОГЭ 67/68 за 4 месяца 🥇",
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
