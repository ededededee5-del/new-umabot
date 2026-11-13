"""Faults the replay harness injects (plan M3 Task 9): what can go wrong with the game, when, and the pictures shown.

- frozen:  the picture stops changing and the game ignores every input, until it is closed.
- unknown: a screen nothing can name (still, dark noise) for `duration_s` (5-40 s); an Escape clears it half the time.
- closed:  the game process is gone: no frame, no input, `running()` False.
- popup:   a registered info popup (Active Concert Bonuses, Skills Learned) until its action (tap Close) arrives.
- slow:    the next transition shows the loading screen for `duration_s` (10-60 s), animated like the real one.
- carat:   a carat dialog until Escape (it must never be tapped).
`ReplayGame` (`device/replay.py`) plays them; `FaultPlan.draw` picks them from a seed, so a failing run can be
replayed exactly.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, get_args

import cv2
import numpy as np

FaultKind = Literal["frozen", "unknown", "closed", "popup", "slow", "carat"]
FAULT_KINDS: tuple[FaultKind, ...] = get_args(FaultKind)

EDGE_S = 10.0  # no fault in the first or last 10 s of a run (seconds)
UNKNOWN_S = (5.0, 40.0)  # how long an unknown screen lasts unless an Escape clears it (seconds)
SLOW_S = (10.0, 60.0)  # how long a slow transition shows the loading screen (seconds)
UNTIL_HANDLED = math.inf  # frozen, closed, popup, carat: until the bot handles them

NOISE_LEVELS = (16, 64)  # grey levels of the unknown screen's noise: dark, never black (navigator: mean <= 8)

# The loading screen's spinner: a 120x90 px block (4x3 cells of the navigator's 64x36 thumbnail, each 30x30 px)
# painted in two greys 192 apart, so consecutive frames differ by 12 * 192 / 2304 = 1.0 grey level on the thumbnail:
# more than NavConfig.frozen_diff (0.5, so a long load is not "frozen"), less than still_diff (1.5, so it still
# counts as one still screen), like the real loading screen's animation.
SPINNER_BOX = (840, 960, 120, 90)  # x, y, w, h in reference px (1920x1080), aligned to the thumbnail's 30 px cells
SPINNER_GREYS = (40, 232)


@dataclass(frozen=True)
class Fault:
    kind: FaultKind
    at_s: float  # seconds after the replay started
    duration_s: float  # seconds; math.inf = until the bot handles it

    def __post_init__(self) -> None:
        if self.kind not in FAULT_KINDS:
            raise ValueError(f"unknown fault kind {self.kind!r} (known: {FAULT_KINDS})")
        if not self.at_s >= 0:
            raise ValueError(f"fault at_s must be >= 0, got {self.at_s}")
        if not self.duration_s > 0:
            raise ValueError(f"fault duration_s must be > 0, got {self.duration_s}")


@dataclass(frozen=True)
class FaultPlan:
    faults: tuple[Fault, ...] = ()

    @classmethod
    def draw(cls, seed: int, kinds: Sequence[FaultKind], span_s: float, count: int) -> FaultPlan:
        """`count` faults of the given kinds at uniform times in [10, span_s - 10] s, from `random.Random(seed)`:
        the same arguments always give the same plan."""
        if count <= 0:
            return cls()
        if not kinds:
            raise ValueError("no fault kinds to draw from")
        if span_s <= 2 * EDGE_S:
            raise ValueError(f"span_s {span_s} leaves no room for a fault (needs > {2 * EDGE_S:g} s)")
        rng = random.Random(seed)
        out: list[Fault] = []
        for _ in range(count):
            kind = rng.choice(list(kinds))
            at = rng.uniform(EDGE_S, span_s - EDGE_S)
            if kind == "unknown":
                dur = rng.uniform(*UNKNOWN_S)
            elif kind == "slow":
                dur = rng.uniform(*SLOW_S)
            else:
                dur = UNTIL_HANDLED
            out.append(Fault(kind, at, dur))
        return cls(tuple(sorted(out, key=lambda f: f.at_s)))


@dataclass(frozen=True, eq=False)
class FaultImages:
    """The pictures faults show. `popups` pairs each picture with its registry id."""

    unknown: np.ndarray
    loading: np.ndarray
    carat: np.ndarray
    popups: list[tuple[np.ndarray, str]] = field(default_factory=list)

    @classmethod
    def from_fixtures(cls, root: Path, seed: int) -> FaultImages:
        """Fixture frames under `root` (tests/fixtures): screens/loading, screens/carat_dialog, dialogs/bonus_effects,
        dialogs/skills_learned (the first file of each, by name), and seeded dark noise for the unknown screen."""
        root = Path(root)
        rng = np.random.default_rng(seed)
        noise = rng.integers(NOISE_LEVELS[0], NOISE_LEVELS[1], (1080, 1920, 3), dtype=np.uint8)
        popups = [(_first(root / "dialogs" / pid), pid) for pid in ("bonus_effects", "skills_learned")]
        return cls(
            unknown=noise,
            loading=_first(root / "screens" / "loading"),
            carat=_first(root / "screens" / "carat_dialog"),
            popups=popups,
        )


def _first(folder: Path) -> np.ndarray:
    paths = sorted(folder.glob("*.png"))
    if not paths:
        raise FileNotFoundError(f"no fixture frame in {folder}")
    img = cv2.imread(str(paths[0]), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(paths[0])
    return img


def loading_frames(loading: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two frames of the loading screen with its spinner in two states (module notes, SPINNER_BOX)."""
    out = []
    h, w = loading.shape[:2]
    x, y, bw, bh = SPINNER_BOX
    sx, sy = w / 1920, h / 1080
    x0, y0, x1, y1 = round(x * sx), round(y * sy), round((x + bw) * sx), round((y + bh) * sy)
    for grey in SPINNER_GREYS:
        img = loading.copy()
        img[y0:y1, x0:x1] = grey
        out.append(img)
    return out[0], out[1]
