"""A scripted game for the navigator's tests (plan M3 Task 7), on a fake clock.

`ScriptDevice` shows named states as images (fixture frames, or a list of images it cycles through: an animation).
An input moves the game to another state when `moves` has `(state, input label)` for it (a key also matches
`(state, "escape")`); otherwise it changes nothing. `ignore` makes the game drop an input label a number of times.
`lead_in` shows changing frames for some seconds before a state appears; `after` moves a state on by itself after
some seconds (loading), `after_frames` after it has shown some frames (a panel sliding in right after a look).
Every input is recorded: `clicks`, `keys`, `labels` (every label in order) and `input_times` (label -> clock time of
its latest input).

Lifecycle hooks (plan M3 Task 10): `close_game()` takes the game away (every frame and input raises
`GameUnavailable`) until `open_game(state)`; `ScriptLifecycle` is a `GameLifecycle` over that, with the `reconnect`
the recovery ladder calls after a relaunch (the new game shows `boot`).

`ScriptLib` is the real template library plus made-up templates placed on chosen states, for buttons that have no
template yet (Task 6 cuts them).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import cache
from pathlib import Path

import numpy as np

from umabot.core.geometry import NormPoint, Rect, Viewport
from umabot.device.port import Frame, GameUnavailable, Key
from umabot.perception.match.templates import Match, TemplateLibrary

VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
_LEVELS = (60, 110, 160, 210, 85, 135, 185)  # neighbours differ by >= 25 grey levels: a frame that keeps changing


class FakeClock:
    def __init__(self, t: float = 0.0) -> None:
        self.t = t

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += max(0.0, s)


@cache
def changing_frames() -> tuple[np.ndarray, ...]:
    """Frames that differ from one to the next (an animation, a transition); no state owns them."""
    return tuple(np.full((108, 192, 3), v, np.uint8) for v in _LEVELS)


class ScriptDevice:
    def __init__(
        self,
        states: Mapping[str, np.ndarray | Sequence[np.ndarray]],
        start: str,
        moves: Mapping[tuple[str, str], str] | None = None,
        *,
        clock: FakeClock | None = None,
        lead_in: Mapping[str, float] | None = None,
        start_lead_in_s: float = 0.0,
        ignore: Mapping[str, int] | None = None,
        after: Mapping[str, tuple[float, str]] | None = None,
        after_frames: Mapping[str, tuple[int, str]] | None = None,
        viewport: Viewport = VP,
    ) -> None:
        self.states = {k: [v] if isinstance(v, np.ndarray) else list(v) for k, v in states.items()}
        self.moves = dict(moves or {})
        self.clock = clock or FakeClock()
        self.lead_in = dict(lead_in or {})
        self.ignore = dict(ignore or {})
        self.after = dict(after or {})
        self.after_frames = dict(after_frames or {})
        self.viewport = viewport
        self.clicks: list[tuple[NormPoint, str]] = []
        self.drags: list[tuple[NormPoint, NormPoint, str]] = []
        self.keys: list[tuple[str, str]] = []
        self.labels: list[str] = []
        self.input_times: dict[str, float] = {}
        self.last_click_t: float | None = None
        self.state = start
        self.closed = False  # the game is gone: frames and inputs raise GameUnavailable
        self._entered = self.clock.now()
        self._lead_until = self._entered + start_lead_in_s
        self._i = 0
        self._served = 0  # frames shown since the current state was entered
        self.frames_served = 0  # frames shown in all
        self._ids = {id(img): name for name, imgs in self.states.items() for img in imgs}

    def frame(self) -> Frame:
        if self.closed:
            raise GameUnavailable("the scripted game is closed")
        now = self.clock.now()
        if self.state in self.after:
            secs, nxt = self.after[self.state]
            if now >= self._entered + secs:
                self._go(nxt, self._entered + secs)
        if self.state in self.after_frames:
            count, nxt = self.after_frames[self.state]
            if self._served >= count:
                self._go(nxt, now)
        if now < self._lead_until:
            pool: Sequence[np.ndarray] = changing_frames()
        else:
            pool = self.states[self.state]
        img = pool[self._i % len(pool)]
        self._i += 1
        self._served += 1
        self.frames_served += 1
        return Frame(image=img, t=now, viewport=self.viewport)

    def _go(self, state: str, t: float) -> None:
        self.state = state
        self._entered = t
        self._served = 0
        self._lead_until = t + self.lead_in.get(state, 0.0)

    def force(self, state: str) -> None:
        """The game moves to `state` on its own (a test's way to change the screen)."""
        self._go(state, self.clock.now())

    def close_game(self) -> None:
        """The game is gone (closed or crashed): frames and inputs raise GameUnavailable until `open_game`."""
        self.closed = True

    def open_game(self, state: str) -> None:
        """A new game window shows `state`."""
        self.closed = False
        self._go(state, self.clock.now())

    def _input(self, label: str, key: bool) -> None:
        if self.closed:
            raise GameUnavailable("the scripted game is closed")
        now = self.clock.now()
        self.labels.append(label)
        self.input_times[label] = now
        self.last_click_t = now
        if self.ignore.get(label, 0) > 0:
            self.ignore[label] -= 1
            return
        nxt = self.moves.get((self.state, label))
        if nxt is None and key:
            nxt = self.moves.get((self.state, "escape"))
        if nxt is not None:
            self._go(nxt, now)

    def click(self, p: NormPoint, label: str) -> None:
        self.clicks.append((p, label))
        self._input(label, key=False)

    def drag(self, start: NormPoint, end: NormPoint, label: str) -> None:
        self.drags.append((start, end, label))
        self._input(label, key=False)

    def key(self, key: Key, label: str) -> None:
        self.keys.append((key, label))
        self._input(label, key=True)

    def is_foreground(self) -> bool:
        return True

    def state_of(self, img: np.ndarray) -> str | None:
        """The state an image belongs to; None for lead-in frames."""
        return self._ids.get(id(img))


class ScriptLifecycle:
    """A `GameLifecycle` over a ScriptDevice: `close()` takes the game away; after `launch()` the window is there at
    once (unless `launch_ok` is False: then `wait_window` waits out its timeout and says no) and `reconnect()` shows
    the relaunched game at `boot`. Every close is recorded with its clock time."""

    def __init__(self, dev: ScriptDevice, boot: str = "title", launch_ok: bool = True) -> None:
        self.dev = dev
        self.boot = boot
        self.launch_ok = launch_ok
        self.launches = 0
        self.close_times: list[float] = []
        self._launched = False

    @property
    def closes(self) -> int:
        return len(self.close_times)

    def running(self) -> bool:
        return not self.dev.closed or self._launched

    def close(self) -> bool:
        self.close_times.append(self.dev.clock.now())
        self.dev.close_game()
        self._launched = False
        return True

    def launch(self) -> None:
        self.launches += 1
        self._launched = self.launch_ok

    def wait_window(self, timeout_s: float) -> bool:
        if not self._launched:
            self.dev.clock.sleep(timeout_s)
        return self._launched

    def reconnect(self) -> None:
        if not self._launched:
            raise GameUnavailable("no relaunched game to connect to")
        self._launched = False
        self.dev.open_game(self.boot)


class ScriptLib(TemplateLibrary):
    """The real templates, plus `placed`: made-up template name -> {state: point or points (reference px)}."""

    def __init__(
        self,
        directory: Path,
        device: ScriptDevice,
        placed: Mapping[str, Mapping[str, tuple[int, int] | Sequence[tuple[int, int]]]],
    ) -> None:
        super().__init__(directory)
        self.device = device
        self.placed = placed

    def names(self) -> list[str]:
        return sorted(set(super().names()) | set(self.placed))

    def _hits(self, frame: np.ndarray, name: str) -> list[Match]:
        state = self.device.state_of(frame)
        where = self.placed[name].get(state) if state is not None else None
        if where is None:
            return []
        points = [where] if isinstance(where[0], int) else list(where)
        return [Match(name, 0.99, (int(x) - 20, int(y) - 10, 40, 20)) for x, y in points]  # type: ignore[misc]

    def find(
        self,
        frame: np.ndarray,
        name: str,
        search: tuple[int, int, int, int] | None = None,
        exclude: tuple[int, int, int, int] | None = None,
    ) -> Match | None:
        if name not in self.placed:
            return super().find(frame, name, search, exclude)
        hits = self._hits(frame, name)
        return hits[0] if hits else None

    def find_all(self, frame: np.ndarray, name: str, max_hits: int = 10) -> list[Match]:
        if name not in self.placed:
            return super().find_all(frame, name, max_hits)
        return self._hits(frame, name)[:max_hits]
