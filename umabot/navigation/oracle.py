"""Perception for replays (plan M3 Task 9, call 10).

Gate replays run on oracle perception: the verified labels of the recorded frames stand in for the classifier and the
readers, so a failure is a navigation bug, not a perception miss. The oracle reports a label the way the real
classifier would: `transition` and `unknown` frames are `ScreenGuess(UNKNOWN, 0.0)` (the navigator never acts on
them), every other screen is certain (1.0); `identify` names the frame's registered dialog, or None; `selected` and
`turn` read the frame's `facility` and `turn` labels and raise `Unsure` where the label has none.

Real-perception replays wrap `real_perception(...)` (Task 10) in `CachedPerception`: the recorded frames repeat a lot
(a held frame is grabbed every poll), so each answer is cached by the frame's pixel id.

Golden sessions are held out: `dev_images` loads frames only from sessions that sessions.json calls dev, and
`labels_from_dataset` is meant for `beats.read_dev_sessions(...)` records (`Dataset()` reads every session's labels,
golden ones included, so replay code never builds one over datasets/).
"""

from __future__ import annotations

import json
from collections import OrderedDict
from collections.abc import Callable, Sequence
from pathlib import Path

import cv2
import numpy as np

from umabot.core.state import TurnState
from umabot.device.port import Frame
from umabot.device.replay import FrameLabel, ReplayGame
from umabot.navigation.beats import Records
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.navigator import Perception
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.dataset import pixel_id
from umabot.perception.readers.base import Unsure

NOT_NAMED = frozenset({Screen.TRANSITION, Screen.UNKNOWN})


def _int(v: object) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _str(v: object) -> str | None:
    return v if isinstance(v, str) else None


def labels_from_dataset(ds: Records, session: str) -> dict[str, FrameLabel]:
    """frame id -> label, for the session's verified frames (screen, and fields dialog, turn, facility)."""
    out: dict[str, FrameLabel] = {}
    for rec in ds.frames(session=session):
        if not rec.verified or rec.screen is None:
            continue
        try:
            screen = Screen(rec.screen)
        except ValueError as e:
            raise ValueError(f"frame {rec.id} ({session}): unknown screen label {rec.screen!r}") from e
        f = rec.fields
        out[rec.id] = FrameLabel(screen, _str(f.get("dialog")), _int(f.get("turn")), _str(f.get("facility")))
    return out


def oracle_perception(
    game: ReplayGame,
    registry: DialogRegistry,
    turn_state: Callable[[Frame], TurnState] | None = None,
) -> Perception:
    """Perception that answers from the labels of the frames `game` shows (module notes). The labels hold no whole
    turn read: a replay that runs the career policy (M4) passes the real `turn_state` reader here, and the bot then
    hands the policy a `TurnState` as it does live. Left out, the bot reads the turn from the label as before."""
    specs = {s.id: s for s in registry.specs}

    def classify(f: Frame) -> ScreenGuess:
        lab = game.label_of(f.image)
        if lab.screen in NOT_NAMED:
            return ScreenGuess(Screen.UNKNOWN, 0.0)
        return ScreenGuess(lab.screen, 1.0)

    def identify(f: Frame, guess: ScreenGuess) -> DialogSpec | None:
        dialog = game.label_of(f.image).dialog
        return specs.get(dialog) if dialog is not None else None

    def selected(f: Frame) -> str:
        facility = game.label_of(f.image).facility
        if facility is None:
            raise Unsure("selected", "the frame's label names no facility")
        return facility

    def turn(f: Frame) -> int:
        t = game.label_of(f.image).turn
        if t is None:
            raise Unsure("turn", "the frame's label has no turn")
        return t

    return Perception(classify=classify, identify=identify, selected=selected, turn=turn, turn_state=turn_state)


class _Memo:
    """Answers by key, the newest `size` kept; an `Unsure` is an answer too (raised again from the cache)."""

    def __init__(self, size: int) -> None:
        self.size = size
        self._data: OrderedDict[object, tuple[bool, object]] = OrderedDict()

    def get[T](self, key: object, compute: Callable[[], T]) -> T:
        hit = self._data.get(key)
        if hit is None:
            try:
                hit = (True, compute())
            except Unsure as e:
                hit = (False, e)
            self._data[key] = hit
            while len(self._data) > self.size:
                self._data.popitem(last=False)
        else:
            self._data.move_to_end(key)
        ok, value = hit
        if not ok:
            assert isinstance(value, Unsure)
            raise value.with_traceback(None)
        return value  # type: ignore[return-value]


def CachedPerception(inner: Perception, size: int = 512) -> Perception:
    """`inner` with every answer cached by the frame's pixel id (identify by pixel id and the guessed screen), at most
    `size` frames per reader. For real-perception replays, where a held frame is grabbed on every poll. (Named like
    the `Perception` it returns, as the plan's interface does.)"""
    memos = {name: _Memo(size) for name in ("classify", "identify", "selected", "turn", "busy")}
    last: list[tuple[np.ndarray, str]] = []  # the last image hashed, so classify + identify hash it once

    def pid(img: np.ndarray) -> str:
        if last and last[0][0] is img:
            return last[0][1]
        p = pixel_id(img)
        last[:] = [(img, p)]
        return p

    def classify(f: Frame) -> ScreenGuess:
        return memos["classify"].get(pid(f.image), lambda: inner.classify(f))

    def identify(f: Frame, guess: ScreenGuess) -> DialogSpec | None:
        return memos["identify"].get((pid(f.image), guess.screen), lambda: inner.identify(f, guess))

    def selected(f: Frame) -> str:
        return memos["selected"].get(pid(f.image), lambda: inner.selected(f))

    def turn(f: Frame) -> int:
        return memos["turn"].get(pid(f.image), lambda: inner.turn(f))

    def busy(f: Frame) -> bool:
        return memos["busy"].get(pid(f.image), lambda: inner.busy(f))

    inner_state = inner.turn_state
    memos["turn_state"] = _Memo(size)

    def turn_state(f: Frame) -> TurnState:
        assert inner_state is not None
        return memos["turn_state"].get(pid(f.image), lambda: inner_state(f))

    return Perception(
        classify=classify,
        identify=identify,
        selected=selected,
        turn=turn,
        busy=busy,
        turn_state=turn_state if inner_state is not None else None,
    )


def dev_images(root: Path, sessions: Sequence[str], max_mb: float = 1024.0) -> Callable[[str], np.ndarray]:
    """A frame loader (frame id -> BGR image) over the named sessions' folders under `root` (datasets/), keeping the
    most recently used decoded frames up to `max_mb` MB. ValueError, before any frame is read, when a session isn't
    dev in sessions.json: golden sessions are never replayed. KeyError for a frame id of any other session."""
    root = Path(root)
    splits = json.loads((root / "sessions.json").read_text(encoding="utf-8"))
    for session in sessions:
        if splits.get(session) != "dev":
            raise ValueError(f"session {session} is {splits.get(session, 'not in sessions.json')}, not dev")
    paths: dict[str, Path] = {}
    for session in sessions:
        for p in (root / session).glob("*.webp"):
            paths[p.stem] = p
    cache: OrderedDict[str, np.ndarray] = OrderedDict()
    cap = max_mb * 2**20
    used = [0]

    def load(fid: str) -> np.ndarray:
        hit = cache.get(fid)
        if hit is not None:
            cache.move_to_end(fid)
            return hit
        path = paths.get(fid)
        if path is None:
            raise KeyError(f"frame {fid} is not in {list(sessions)}")
        img = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if img is None:
            raise FileNotFoundError(path)
        cache[fid] = img
        used[0] += img.nbytes
        while used[0] > cap and len(cache) > 1:
            _, old = cache.popitem(last=False)
            used[0] -= old.nbytes
        return img

    return load
