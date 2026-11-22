"""Step timing (speed roadmap S0): where each step's seconds go.

A step runs from one input to the next and ends when that input has been sent; it carries the input's label (the graph
edge id, or a dialog's `<id>:<button>` / `cancel <id>`). Its seconds are split by phase:

- capture: `device.frame()`
- classify: the screen classifier and the dialog identifier
- read: the turn, facility and turn-state readers
- decide: the policy's step (with the reads its flows make on the frame they were given)
- guard: the Actor's checks before an input (carat icons, the fresh-frame wait), less the capture inside them
- input: the click, key or drag itself
- wait: the navigator's and the Actor's sleeps (poll gaps while a screen settles)
- other: the rest (stillness thumbnails, the run DB, logging, the bot's own bookkeeping)

Nested calls count once, in the innermost phase. Only the thread that made the timer is timed; calls from other
threads pass straight through. The wrappers return what they wrap returns and change no argument, so a timed run reads
and decides exactly what an untimed one does (CLAUDE.md, speed standards).
"""

from __future__ import annotations

import contextlib
import copy
import json
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any, TypeVar

PHASES: tuple[str, ...] = ("capture", "classify", "read", "decide", "guard", "input", "wait")
FILE_NAME = "timing.jsonl"

F = TypeVar("F", bound=Callable[..., Any])


class StepTimer:
    def __init__(
        self,
        write: Callable[[dict[str, Any]], None],
        clock: Callable[[], float] = time.perf_counter,
        wall: Callable[[], float] = time.time,
    ) -> None:
        self._write = write
        self._clock = clock
        self._wall = wall
        self._thread = threading.get_ident()
        self._stack: list[str] = []
        self._acc: dict[str, float] = dict.fromkeys((*PHASES, "other"), 0.0)
        self._mark = clock()
        self._start = self._mark

    def _charge(self) -> float:
        now = self._clock()
        self._acc[self._stack[-1] if self._stack else "other"] += now - self._mark
        self._mark = now
        return now

    def timed(self, phase: str, fn: F) -> F:
        """`fn`, with its time counted as `phase` (less whatever timed calls it makes itself)."""
        if phase not in PHASES:
            raise ValueError(f"unknown phase {phase!r}")

        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if threading.get_ident() != self._thread:
                return fn(*args, **kwargs)
            self._charge()
            self._stack.append(phase)
            try:
                return fn(*args, **kwargs)
            finally:
                self._charge()
                self._stack.pop()

        return wrapped  # type: ignore[return-value]

    def step(self, label: str) -> None:
        """End the step: write its row and start the next one."""
        if threading.get_ident() != self._thread:
            return
        now = self._charge()
        row: dict[str, Any] = {
            "ts": datetime.fromtimestamp(self._wall()).isoformat(timespec="milliseconds"),
            "label": label,
            "s": now - self._start,
        }
        row.update(self._acc)
        self._acc = dict.fromkeys(self._acc, 0.0)
        self._start = now
        with contextlib.suppress(OSError):  # timing is never worth stopping the bot for
            self._write(row)


def jsonl_writer(path: Path) -> Callable[[dict[str, Any]], None]:
    """One JSON line per step, appended (like the run log, so a crash loses at most the line being written)."""

    def write(row: dict[str, Any]) -> None:
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()}) + "\n")

    return write


class TimedDevice:
    """A device whose frames count as capture and whose inputs count as input and end the step. Everything else
    (`last_click_t`, `is_foreground`, ...) is the inner device's."""

    def __init__(self, inner: Any, timer: StepTimer) -> None:
        self._inner = inner
        self._timer = timer
        self.frame = timer.timed("capture", inner.frame)
        self._click = timer.timed("input", inner.click)
        self._key = timer.timed("input", inner.key)
        self._drag = timer.timed("input", inner.drag)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    def click(self, p: Any, label: str) -> None:
        self._click(p, label)
        self._timer.step(label)

    def key(self, key: Any, label: str) -> None:
        self._key(key, label)
        self._timer.step(label)

    def drag(self, start: Any, end: Any, label: str) -> None:
        self._drag(start, end, label)
        self._timer.step(label)


def timed_perception(p: Any, timer: StepTimer) -> Any:
    """The navigator's `Perception` with each reader timed (same readers, same results)."""
    return replace(
        p,
        classify=timer.timed("classify", p.classify),
        identify=timer.timed("classify", p.identify),
        busy=timer.timed("classify", p.busy),
        selected=timer.timed("read", p.selected),
        turn=timer.timed("read", p.turn),
        turn_state=None if p.turn_state is None else timer.timed("read", p.turn_state),
    )


def timed_actor(actor: Any, device: TimedDevice, timer: StepTimer) -> Any:
    """A copy of `actor` on the timed device, its input checks counted as guard and its sleeps as wait. The original
    actor is left as it was."""
    a = copy.copy(actor)
    a.device = device
    for name in ("tap", "confirm", "drag", "back"):
        setattr(a, name, timer.timed("guard", getattr(a, name)))
    if hasattr(a, "sleep"):
        a.sleep = timer.timed("wait", a.sleep)
    return a


class TimedPolicy:
    """A policy whose `next` counts as decide; everything else is the inner policy's."""

    def __init__(self, inner: Any, timer: StepTimer) -> None:
        self._inner = inner
        self.next = timer.timed("decide", inner.next)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def instrument(
    run_dir: Path,
    device: Any,
    actor: Any,
    perception: Any,
    sleep: Callable[[float], None],
) -> tuple[StepTimer, TimedDevice, Any, Any, Callable[[float], None]]:
    """Timed stand-ins for the navigator's device, actor, perception and sleep, writing `<run_dir>/timing.jsonl`.
    Wrap the policy with `TimedPolicy(policy, timer)`."""
    timer = StepTimer(jsonl_writer(Path(run_dir) / FILE_NAME))
    dev = TimedDevice(device, timer)
    return timer, dev, timed_actor(actor, dev, timer), timed_perception(perception, timer), timer.timed("wait", sleep)
