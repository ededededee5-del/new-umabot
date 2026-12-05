"""The device port: everything the bot needs from the game machine (ADR 0001)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np

from umabot.core.geometry import NormPoint, Viewport

Key = Literal["escape"]  # the only key the bot sends: the game's back/cancel (plan M3, call 2)


class StopRequested(Exception):
    """The bot must stop now (stop key, failsafe corner, owner activity, carat guard)."""


class OwnerActivity(StopRequested):
    """The owner moved the mouse: the bot pauses and clicks nothing."""


class GameUnavailable(Exception):
    """No usable frame: the game is closed, minimised, or capture stopped delivering."""


class GameHung(GameUnavailable):
    """The game window is hung (Windows' "(Not Responding)"): recovery restarts it even though the ghost window
    Windows shows in front of it makes the game look covered (live 2026-11-17)."""


class InputInterrupted(Exception):
    """An input the bot decided on did not go out as decided: look at the screen again before anything else (overnight
    review 2026-11-26). Not a `GameUnavailable` (recovery would restart the game) and not a `NavError` (recovery would
    send Escape): the bot's answer is a fresh look, and the next input passes the Actor's fresh-frame checks again.
    Never answered by sending the same input another way."""


class InputDropped(InputInterrupted):
    """Nothing was sent: the input waited out a pause (the pause key) and the screen may have changed meanwhile."""


class InputUncertain(InputInterrupted):
    """The input reached the game's input plugin but no reply came back: it may or may not have happened. Sending it
    again (or with the mouse) could make two inputs for one decision, the second on a screen nobody looked at."""


@dataclass(frozen=True)
class Frame:
    """One captured game image. A dataclass, not pydantic, because it holds a numpy array."""

    image: np.ndarray  # BGR, the game viewport only
    t: float  # monotonic seconds when it was captured
    viewport: Viewport  # where this image sits on screen


class Device(Protocol):
    # Monotonic time of the last click or key (same clock as Frame.t), None before any input.
    last_click_t: float | None

    def frame(self) -> Frame: ...

    def click(self, p: NormPoint, label: str) -> None: ...

    def drag(self, start: NormPoint, end: NormPoint, label: str) -> None:
        """Press at `start`, slide to `end`, release: scrolls a list (M4.3). Never a tap."""
        ...

    def key(self, key: Key, label: str) -> None: ...

    def is_foreground(self) -> bool: ...


class GameLifecycle(Protocol):
    """Closing and starting the game itself (M3 recovery). Steam: `device/steam/lifecycle.py`."""

    def running(self) -> bool: ...

    def close(self) -> bool:
        """Close the game; True when no game window is left."""
        ...

    def launch(self) -> None: ...

    def wait_window(self, timeout_s: float) -> bool:
        """Wait for the game window to appear; False after `timeout_s` seconds without one."""
        ...
