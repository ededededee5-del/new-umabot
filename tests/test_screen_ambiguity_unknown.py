"""A frame that two unrelated screen rules both match is unsure: the navigator never acts on it (CLAUDE.md: when the bot
is unsure it stops, it never guesses). Overnight fix mission 2026-11-26.

The classifier halves the winner's confidence on an undeclared collision (screens.py), and the navigator's only gate is
`confidence >= min_confidence` (0.3). A full-margin match halved is 0.5, so before the fix an ambiguous frame passed as
known; a weak match halved (tt_result, base 0.52 -> 0.26) failed it even when the collision was a declared design.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from umabot.core.config import NavConfig
from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.navigation.navigator import Navigator
from umabot.perception.classify import screens as scr
from umabot.perception.classify.screens import Screen, ScreenRule, classify, load_feature_thresholds, load_rules
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[1]
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
NAV = SimpleNamespace(cfg=NavConfig())  # Navigator._known reads only self.cfg


def known(guess: scr.ScreenGuess) -> bool:
    return Navigator._known(NAV, guess)  # type: ignore[arg-type]


@pytest.fixture
def two_features(monkeypatch: pytest.MonkeyPatch) -> dict[str, float]:
    """Two colour features that score 1.0 on any frame: rules built on them both match, at full margin."""
    monkeypatch.setitem(scr.FEATURES, "always_a", lambda img: 1.0)
    monkeypatch.setitem(scr.FEATURES, "always_b", lambda img: 1.0)
    return {"always_a": 0.65, "always_b": 0.65}


def blank() -> Frame:
    return Frame(image=np.zeros((1080, 1920, 3), np.uint8), t=1.0, viewport=VP)


def test_two_unrelated_rules_matching_one_frame_is_not_known(two_features: dict[str, float]) -> None:
    rules = [ScreenRule(Screen.HOME, need=("always_a",)), ScreenRule(Screen.CAREER_TURN, need=("always_b",))]
    g = classify(blank(), TemplateLibrary(ROOT / "assets" / "templates"), rules, two_features)
    assert g.screen is Screen.HOME and "ambiguous_with:career_turn" in g.scores  # the collision is seen ...
    assert not known(g)  # ... and the navigator must treat the frame as unsure, whatever the anchors' margin


def test_a_declared_overlap_stays_known(two_features: dict[str, float]) -> None:
    rules = [
        ScreenRule(Screen.HOME, need=("always_a",), overlaps=(Screen.CAREER_TURN,)),
        ScreenRule(Screen.CAREER_TURN, need=("always_b",)),
    ]
    g = classify(blank(), TemplateLibrary(ROOT / "assets" / "templates"), rules, two_features)
    assert g.screen is Screen.HOME and g.confidence == 1.0 and known(g)


def test_an_ambiguous_carat_dialog_is_still_a_carat_dialog(two_features: dict[str, float]) -> None:
    """Safety: ambiguity must never turn the carat guard's screen into UNKNOWN (the navigator Escapes on the screen,
    whatever the confidence)."""
    rules = [ScreenRule(Screen.CARAT_DIALOG, need=("always_a",)), ScreenRule(Screen.HOME, need=("always_b",))]
    g = classify(blank(), TemplateLibrary(ROOT / "assets" / "templates"), rules, two_features)
    assert g.screen is Screen.CARAT_DIALOG


# --- the real rules on the real fixtures: every collision found on tests/fixtures (446 frames, 2026-11-26) ---

LIB = TemplateLibrary(ROOT / "assets" / "templates")
RULES = load_rules(ROOT / "config" / "screens.yaml")
FEATS = load_feature_thresholds(ROOT / "config" / "screens.yaml")
FX = ROOT / "tests" / "fixtures"

# A specific screen with a Next button over the generic `result` rule, or Cancel's `dialog` over the page it opens on:
# rule-order designs, handled today; they must stay known (tt_result is unsure today: base 0.52 halved to 0.26).
DESIGN = {
    "screens/daily_lineup/live-20261121-e89b1cc5e78a.png": Screen.DAILY_LINEUP,
    "screens/daily_lineup/live-20261121-feed24f5ef86.png": Screen.DAILY_LINEUP,
    "screens/daily_rewards/live-20261121-449034831075.png": Screen.DAILY_REWARDS,
    "screens/daily_rewards/live-20261121-52bdbee9bca0.png": Screen.DAILY_REWARDS,
    "screens/tt_class_promotion/live-20261121-2d571d5d5db6.png": Screen.TT_CLASS_PROMOTION,
    "screens/tt_class_promotion/live-20261121-cda7820b4c01.png": Screen.TT_CLASS_PROMOTION,
    "screens/tt_finished/live-20261121-25c19be1bfbf.png": Screen.TT_FINISHED,
    "screens/tt_finished/live-20261121-f09bb935a189.png": Screen.TT_FINISHED,
    "screens/tt_result/live-20261121-76415df4265f.png": Screen.TT_RESULT,
    "screens/tt_result/live-20261121-c61ec4de78ea.png": Screen.TT_RESULT,
    "screens/tt_winnings/live-20261121-ae6bb6b44eed.png": Screen.TT_WINNINGS,
    "screens/tt_winnings/live-20261121-f49bcb67a94b.png": Screen.TT_WINNINGS,
    "dialogs/career_start_confirm/golden-d-11aff0307f5a.png": Screen.DIALOG,  # Start Career over Support Formation
}
# Real ambiguity: mid-fade frames that look like a dialog and the page under it. Unsure is right (never still anyway).
FADING = {
    "race_watch/dev-m4a-dd25db042860.png": Screen.DIALOG,  # race playback dialog fading out over the paddock
    "readers/lesson_confirm/dev-a-ee5b9c3abc43.png": Screen.DIALOG,  # lesson confirm fading in over Lessons
}


def guess_of(rel: str) -> scr.ScreenGuess:
    return classify(Frame(image=cv2.imread(str(FX / rel)), t=1.0, viewport=VP), LIB, RULES, FEATS)


@pytest.mark.parametrize(("rel", "screen"), DESIGN.items(), ids=[Path(r).parent.name for r in DESIGN])
def test_rule_order_designs_stay_known(rel: str, screen: Screen) -> None:
    g = guess_of(rel)
    assert g.screen is screen and known(g)


@pytest.mark.parametrize(("rel", "screen"), FADING.items(), ids=[Path(r).parent.name for r in FADING])
def test_fading_frames_matching_two_screens_are_unsure(rel: str, screen: Screen) -> None:
    g = guess_of(rel)
    assert g.screen is screen and not known(g)
