"""Shared by the dailies flow tests: real fixture frames, the real template library, readers that can be faked."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from umabot.core.config import DailiesConfig
from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.meta.dailies.base import DailyContext
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.missions import collect_all_enabled, mission_tab
from umabot.supervisor.bot import BotContext

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
BLANK = np.zeros((1080, 1920, 3), np.uint8)


def image(rel: str) -> np.ndarray:
    img = cv2.imread(str(FIX / rel))
    assert img is not None, rel
    return img


def first(folder: str) -> str:
    """The first fixture of a screens/ or dialogs/ folder, as a path under tests/fixtures."""
    return str(sorted((FIX / folder).glob("*.png"))[0].relative_to(FIX))


def obs(screen: Screen, rel: str | None = None, dialog: str | None = None) -> Observation:
    img = BLANK if rel is None else image(rel)
    spec: DialogSpec | None = None if dialog is None else REG.get(dialog)
    return Observation(Frame(img, 1.0, VP), ScreenGuess(screen, 1.0), spec)


def ctx(opened: str | None = None) -> BotContext:
    return BotContext(career_id="c", turn=None, resume=None, opened=opened)


def no_reader(name: str) -> Callable[[Frame], object]:
    def read(frame: Frame) -> object:
        raise AssertionError(f"{name} read where the flow shouldn't read it")

    return read


def dx(
    tmp_path: Path,
    cfg: DailiesConfig | None = None,
    *,
    runner_name: Callable[[Frame], str] | None = None,
    mission: Callable[[Frame], str] | None = None,
    collect: Callable[[Frame], bool] | None = None,
    opened: str | None = None,
) -> DailyContext:
    return DailyContext(
        cfg=cfg or DailiesConfig(team_trials=True, daily_races=True, collect=True, runner="Kitasan Black"),
        has=lambda f, n: LIB.find(f.image, n) is not None,
        count=lambda f, n: len(LIB.find_all(f.image, n)),
        runner_name=runner_name or no_reader("runner_name"),  # type: ignore[arg-type]
        mission_tab=mission or (lambda f: mission_tab(f, LIB)),
        collect_enabled=collect or (lambda f: collect_all_enabled(f, LIB)),
        run_dir=tmp_path,
        log=lambda s: None,
        ctx=ctx(opened),
    )
