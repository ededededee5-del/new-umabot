"""The concert result banner (M4.1 Task 12, R10b): SUCCESS or GREAT SUCCESS on the screen after a concert.

A measurement only (how many concerts were great successes); no decision reads it, so a refusal is logged by the
flow and never pauses. The banner is matched by templates, one per outcome:

- `concert_success`: "SUCCESS" with its microphone, cut from golden-c 2c571e23b288. Four dev frames show it
  (golden-c, golden-d, golden-e, golden-b), always the plain banner.
- `concert_great_success`: not cut yet. No recorded frame shows GREAT SUCCESS (plain concerts only), so the first
  great success seen live is the frame to cut it from. Until the template exists a great success can only come out
  as `Unsure`, or as `success` if the plain banner template also fits it: `tests/perception/test_career_rank.py`
  must be extended with that frame, and `concert_success` tightened if it matches there.
"""

from __future__ import annotations

from typing import Literal

from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.readers.base import Unsure

Result = Literal["great_success", "success"]
GREAT = "concert_great_success"
PLAIN = "concert_success"


def read_concert_result(frame: Frame, lib: TemplateLibrary) -> Result:
    img = to_reference(frame.image)
    if GREAT in lib.meta and lib.find(img, GREAT) is not None:
        return "great_success"
    if lib.find(img, PLAIN) is not None:
        return "success"
    raise Unsure("concert_result", f"neither the {PLAIN} nor the {GREAT} banner is on the screen")
