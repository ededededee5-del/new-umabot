"""Tell game screens apart with templates. Rules are checked in order, most specific first."""
from __future__ import annotations

import numpy as np

from umabot.screens.ids import ScreenId
from umabot.vision.templates import TemplateLibrary

# (screen, templates that must all match, templates that must not match)
RULES: list[tuple[ScreenId, tuple[str, ...], tuple[str, ...]]] = [
    (ScreenId.CARAT_DIALOG, ("carat_icon",), ()),  # always first: the carat guard depends on it
    (ScreenId.CONTINUE_CAREER, ("continue_career_title",), ()),
    (ScreenId.POPUP, ("close_button",), ()),
    (ScreenId.EVENT_CHOICE, ("hdr_career", "effects_button"), ()),
    (ScreenId.TRAINING_PREVIEW, ("hdr_training",), ()),
    (ScreenId.SKILL_LIST, ("hdr_learn",), ()),
    (ScreenId.LESSONS, ("hdr_lessons",), ()),
    (ScreenId.CAREER_TURN, ("hdr_career", "rest_button"), ()),
    (ScreenId.EVENT_DIALOGUE, ("hdr_career", "event_banner"), ("rest_button", "effects_button")),
    (ScreenId.HOME, ("home_team_rank",), ()),
    # the tab bar, as the new classifier has it (config/screens.yaml): the team-rank badge changes with the rank (live
    # 2026-11-22: a Team Rank A badge scored 0.48 against the template cut from a lower rank)
    (ScreenId.HOME, ("scout_tab", "home_tab"), ("setup_back",)),
]


def detect_screen(frame: np.ndarray, lib: TemplateLibrary) -> ScreenId:
    cache: dict[str, bool] = {}

    def seen(name: str) -> bool:
        if name not in cache:
            cache[name] = lib.find(frame, name) is not None
        return cache[name]

    for screen, need, forbid in RULES:
        if all(seen(n) for n in need) and not any(seen(n) for n in forbid):
            return screen
    return ScreenId.UNKNOWN
