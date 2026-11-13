"""Runs the bot on a background thread for the app and turns its output into events the UI polls."""
from __future__ import annotations

import queue
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from umabot.app.settings_toml import read_dry_run
from umabot.platform.hotkeys import Controls
from umabot.platform.input import DryRunMouse, SwitchableMouse

_SCREEN = re.compile(r"^\d\d:\d\d:\d\d (\w+)$")
_SAVED = re.compile(r"^saved (\w+) frame: .+$")


@dataclass(frozen=True)
class Event:
    kind: str  # log | screen | stopped | error
    text: str
    t: float


class BotBridge:
    def __init__(self, make_runner: Callable, settings_toml: Path, hide_names: Callable[[], bool],
                 make_live_mouse: Callable, make_controls: Callable[[], Controls] = Controls):
        self.make_runner = make_runner
        self.settings_toml = Path(settings_toml)
        self.hide_names = hide_names
        self.make_live_mouse = make_live_mouse
        self.make_controls = make_controls
        self._events: queue.Queue[Event] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._controls: Controls | None = None
        self._mouse: SwitchableMouse | None = None
        self._lock = threading.Lock()  # pywebview calls each JS function on its own thread
        self.live_session = False

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _emit(self, kind: str, text: str) -> None:
        self._events.put(Event(kind, text, time.time()))

    def _log(self, line: str) -> None:
        line = str(line).rstrip()
        m = _SCREEN.match(line)
        if m:
            self._emit("screen", m.group(1))
        elif _SAVED.match(line) and self.hide_names():
            self._emit("log", "screenshot saved")
        else:
            self._emit("log", line)

    def start(self) -> bool:
        with self._lock:
            if self.running:
                return False
            return self._start_locked()

    def _start_locked(self) -> bool:
        self.live_session = False  # every run starts dry
        controls = self.make_controls()
        live_mouse = None if read_dry_run(self.settings_toml) else self.make_live_mouse(controls)
        mouse = SwitchableMouse(live_mouse, DryRunMouse())
        self._mouse = mouse
        self._controls = controls
        runner = self.make_runner(self._log, controls, mouse)
        if hasattr(controls, "start_listener"):
            controls.start_listener()

        def body() -> None:
            reason = "error"
            try:
                reason = runner.run()
            except Exception as e:  # noqa: BLE001 - the UI must always learn the run ended
                self._emit("error", repr(e))
            finally:
                if hasattr(controls, "stop_listener"):
                    controls.stop_listener()
                self.live_session = False
                self._emit("stopped", str(reason))

        self._thread = threading.Thread(target=body, name="umabot-run", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        if self._controls is not None:
            self._controls.stopped = True

    def go_live(self) -> tuple[bool, str]:
        with self._lock:
            return self._go_live_locked()

    def _go_live_locked(self) -> tuple[bool, str]:
        if not self.running or self._mouse is None:
            return False, "Start a run first."
        if read_dry_run(self.settings_toml):
            return False, "Live is off in Settings › Safety (dry_run = true)."
        if self._mouse._live_mouse is None:
            return False, "Live was allowed after this run started. Stop and start the run again."
        self._mouse.set_live(True)
        self.live_session = True
        self._emit("log", "LIVE: the bot is now using your mouse")
        return True, "Live"

    def go_dry(self) -> None:
        if self._mouse is not None:
            self._mouse.set_live(False)
        if self.live_session:
            self._emit("log", "Dry run: the bot stopped clicking")
        self.live_session = False

    def poll(self, max_n: int = 200) -> list[Event]:
        out: list[Event] = []
        while len(out) < max_n:
            try:
                out.append(self._events.get_nowait())
            except queue.Empty:
                break
        return out

    def peek(self) -> list[Event]:
        with self._events.mutex:
            return list(self._events.queue)
