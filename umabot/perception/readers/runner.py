"""The daily race's Runner Selection (M7 dailies Task 2): the selected veteran's name under the big portrait.

Boxes are reference pixels (1920x1080), measured on datasets/dailies-20261121 (live 2026-11-21, Global 1.35.5): the
game's first-visit default (a G-rank Gold Ship, 08bd79ad0826) and the owner's pick (Kitasan Black, 550c0cf9b93c).
The name line starts at x 276; a box wider than 186 px catches the rank badge right of the name ("Kitasan BlackD",
"Gold ShipRANK"), and "Make Debut" above it stays out of the box. The "Runner Selection" header (a template) says it
is this screen. The bot never changes the pick: the daily-race flow only compares this name with
`dailies.daily_races.runner`, so an unclear read is `Unsure("runner_name")` (a pause), never a guess.
"""

from __future__ import annotations

import re

from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure

Box = tuple[int, int, int, int]
HEADER = "hdr_runner_select"
NAME_BOX: Box = (276, 416, 186, 26)  # read 'Gold Ship' 0.997, 'Kitasan Black' 0.974 and 0.9998 on the three frames
MIN_SCORE = 0.9


def read_runner_name(frame: Frame, ocr: Ocr, lib: TemplateLibrary) -> str:
    img = to_reference(frame.image)
    if lib.find(img, HEADER) is None:
        raise Unsure("runner_name", f"no {HEADER} on the screen")
    text, score = ocr.read_scored(img, NAME_BOX)
    name = re.sub(r"\s+", " ", text).strip()
    if score < MIN_SCORE or not re.fullmatch(r"[A-Za-z][A-Za-z.' -]*[A-Za-z.]", name):
        raise Unsure("runner_name", f"read {text!r} with score {score:.2f}")
    return name
