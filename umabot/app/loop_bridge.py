"""The desktop app's bot control on the new core (M10): the same surface as the first build's BotBridge (start, stop,
running, live_session, go_live, go_dry, poll), driving the bot's own commands as a child process:

- Start: `umabot run --trainee CARD` without --live: shadow mode. The policy decides on the live window and logs
  what it would do; it sends no input at all.
- Go Live: only with the owner's permission (the app's Safety setting writes `config/app_live.yaml`, a copy of the
  owner's config with `safety.dry_run: false` and the plugin input; the owner's own config is never edited). The
  shadow run stops and `umabot loop --trainee CARD --config app_live.yaml` plays careers back to back (the loop's own
  rules: umabot/supervisor/career_loop.py; one live bot at a time: the bot's lock).
- Stop / Go Dry: the child process (and its children) ends.

Every line the child prints is an event ("log"); "bot: do X (on SCREEN)" also gives the screen ("screen"); the end of
the child is "stopped".
"""

from __future__ import annotations

import queue
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import yaml

_ON_SCREEN = re.compile(r"\(on (?P<screen>[a-z_]+)\)\s*$")


@dataclass(frozen=True)
class Event:
    kind: str  # log | screen | stopped | error
    text: str
    t: float


class Proc(Protocol):
    def stdout_lines(self) -> Iterator[str]: ...
    def poll(self) -> int | None: ...
    def kill(self) -> None: ...


class _Popen:
    """A real child: its output line by line, killed with its own children (the bot starts more processes)."""

    def __init__(self, argv: list[str]) -> None:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.p = subprocess.Popen(
            argv,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=flags,
        )

    def stdout_lines(self) -> Iterator[str]:
        assert self.p.stdout is not None
        yield from self.p.stdout

    def poll(self) -> int | None:
        return self.p.poll()

    def kill(self) -> None:
        if self.p.poll() is not None:
            return
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(self.p.pid)],
                capture_output=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        else:
            self.p.kill()


def live_config(src: Path, out: Path) -> Path:
    """The owner's config with live clicks allowed and the plugin input, written to `out` (src is not touched)."""
    data: dict[str, Any] = yaml.safe_load(Path(src).read_text(encoding="utf-8")) or {}
    data.setdefault("safety", {})["dry_run"] = False
    data.setdefault("input", {})["backend"] = "plugin"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "# Written by the Umabot app when live play is allowed (Safety); deleted when it is turned off.\n"
        + yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return out


class LoopBridge:
    def __init__(
        self,
        trainee: Callable[[], str | Sequence[str]],
        config: Path,
        live: Path,
        spawn: Callable[[list[str]], Proc] = _Popen,
    ) -> None:
        self.trainee = trainee  # one card, or a rotation the career loop plays in turn
        self.config = Path(config)
        self.live = Path(live)
        self.spawn = spawn
        self._events: queue.Queue[Event] = queue.Queue()
        self._proc: Proc | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.live_session = False

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _emit(self, kind: str, text: str) -> None:
        self._events.put(Event(kind, text, time.time()))

    def _cards(self) -> list[str]:
        got = self.trainee()
        return [got] if isinstance(got, str) else list(got)

    def _argv(self, live: bool) -> list[str]:
        base = [sys.executable, "-m", "umabot.cli"]
        cards = self._cards()
        if live:  # the loop takes the cards in turn for new careers; a resume plays the career's own trainee
            picks = [a for c in cards for a in ("--trainee", c)]
            return [*base, "loop", *picks, "--resume", "--config", str(self.live)]
        # the shadow run watches with the first card (it decides on whatever career is on screen)
        return [*base, "run", "--trainee", cards[0], "--config", str(self.config)]

    def _launch(self, live: bool) -> None:
        proc = self.spawn(self._argv(live))
        self._proc = proc

        def body() -> None:
            try:
                for raw in proc.stdout_lines():
                    line = raw.rstrip()
                    if not line:
                        continue
                    m = _ON_SCREEN.search(line)
                    if m:
                        self._emit("screen", m.group("screen"))
                    self._emit("log", line)
            except Exception as e:  # noqa: BLE001 - the UI must always learn the run ended
                self._emit("error", repr(e))
            finally:
                if self._proc is proc:
                    self.live_session = False
                self._emit("stopped", f"exit {proc.poll()}")

        self._thread = threading.Thread(target=body, name="umabot-child", daemon=True)
        self._thread.start()

    def start(self) -> bool:
        with self._lock:
            if self.running:
                return False
            if not self._cards():
                self._emit("log", "app: no trainee to play: pick a profile with a trainee or a rotation")
                return False
            self.live_session = False  # every start is a shadow run
            self._launch(live=False)
            return True

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()

    def _stop_locked(self) -> None:
        if self._proc is not None:
            self._proc.kill()
        self.live_session = False

    def go_live(self) -> tuple[bool, str]:
        with self._lock:
            if not self.live.exists():
                return False, "Live is off in Settings › Safety."
            self._stop_locked()
            if self._thread is not None:
                self._thread.join(timeout=10)
            self._launch(live=True)
            self.live_session = True
            self._emit("log", "LIVE: the career loop plays (umabot loop)")
            return True, "Live"

    def go_dry(self) -> None:
        with self._lock:
            was = self.live_session
            self._stop_locked()
            if was:
                self._emit("log", "Dry: the career loop stopped")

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
