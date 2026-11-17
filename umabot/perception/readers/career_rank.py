"""The Career Rank screen at the end of a career (M4.1 Task 12, E4): the rating and the rank badge.

Boxes are reference pixels (1920x1080), measured on dev-d 494168f9d1fc (Maruzensky: A, 11,416). The "CAREER RANK"
header (a template) says it is this screen and not a race result. The rating is the number right of "Rating", read
by single-line OCR; the big rank badge is read by OCR too, and must agree with the rank the rating falls in (the
owner's rank table). A badge that disagrees, or that OCR can't read, is `Unsure("rank")`: the measurement is the
point of the whole career, so a wrong value is worse than a pause. Only the "A" badge has been seen; the higher
grades draw their number small beside the letters, so a badge read without its trailing digits still matches
(`badge_matches`).

The screen is only classified `result` once its Next button is up, which comes after the intro animation, so a
reading never sees the rating still counting up (one frame, one read).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import cache

from umabot.core.state import CareerRank
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.rapid import Ocr, number_from
from umabot.perception.readers.base import Unsure

Box = tuple[int, int, int, int]
HEADER = "career_rank_header"
RATING_BOX: Box = (520, 528, 230, 58)  # "11,416", left aligned right of "Rating" (x 410-495); six digits end at ~700
BADGE_BOX: Box = (380, 200, 350, 230)  # the big laurel badge's letter(s)
MAX_RATING = 100000
MIN_BADGE_SCORE = 0.9  # RapidOCR's score for the badge: the A read 0.991
# A weaker read still counts when, with everything but letters, digits and "+" dropped, it says exactly the rating's
# rank: live 2026-11-16 the gold S on its gold laurel read "新S" at 0.63 (Mihono Bourbon, 15,360).
MIN_WEAK_BADGE_SCORE = 0.5


def badge_matches(read: str, expected: str) -> bool:
    """The badge as OCR read it against the rank the rating falls in: equal, or equal but for the grade's number
    (UG5 is drawn UG with a small 5)."""
    r = read.strip().upper().replace(" ", "")
    if not r:
        return False
    e = expected.upper()
    if r == e:
        return True
    bare = e.rstrip("0123456789")
    return bare != e and r == bare


@cache
def _rank_of() -> Callable[[int], str]:
    from umabot.policy.value.rating import RatingTables  # the owner's rank table; loaded once, only when a rank is read

    return RatingTables.load().rank


def read_career_rank(
    frame: Frame, ocr: Ocr, lib: TemplateLibrary, rank_of: Callable[[int], str] | None = None
) -> CareerRank:
    img = to_reference(frame.image)
    if lib.find(img, HEADER) is None:
        raise Unsure("career_rank", f"no {HEADER} on the screen")
    (rating_text, rating_score), (badge_text, badge_score) = ocr.read_texts_scored(img, [RATING_BOX, BADGE_BOX])
    rating = number_from(rating_text, rating_score, 0, MAX_RATING, "rating").value
    expected = (rank_of or _rank_of())(rating)
    if badge_score < MIN_BADGE_SCORE:
        letters = re.sub(r"[^A-Za-z0-9+]", "", badge_text)
        if badge_score < MIN_WEAK_BADGE_SCORE or not badge_matches(letters, expected):
            raise Unsure("rank", f"badge read {badge_text!r} with score {badge_score:.2f}")
        return CareerRank(rank=expected, rating=rating)
    if not badge_matches(badge_text, expected):
        raise Unsure("rank", f"badge {badge_text!r} but rating {rating} is {expected}")
    return CareerRank(rank=expected, rating=rating)
