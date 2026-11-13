"""The watchdog: a parent process that runs the bot and restarts it when it hangs, bloats or crashes (plan M3, call 13).

Every `check_s`:
- the bot exited with OK, PAUSED, OWNER or STOPPED → the watchdog returns that code (a pause is never undone here);
- any other exit (a crash) → restart;
- the bot made no main-loop progress for `hang_s` (after `startup_grace_s`) and isn't paused by the owner → kill and
  restart. A pause flag only counts while the heartbeat thread is still writing (`alive_t` fresher than `hang_s`): a
  frozen process can't vouch for itself;
- its RAM is over `max_rss_mb` → kill and restart.
A restart passes `--resume` and sends a warning; more than `max_restarts` in `window_s` → a pause notification, and the
watchdog returns PAUSED. Only the watchdog's own child is ever killed, with its process tree: a venv's python.exe is a
launcher that runs the real interpreter as its child, so killing the launcher alone would leave the bot running. For the
same reason a heartbeat counts as the child's when its pid or its parent pid is the child's pid.
"""

from __future__ import annotations

import contextlib
import subprocess
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Protocol

from umabot.core.config import WatchdogConfig
from umabot.supervisor.codes import NO_RESTART, ExitCode
from umabot.supervisor.heartbeat import HeartbeatRecord, read_heartbeat
from umabot.supervisor.notify import Notifier

KILL_WAIT_S = 5.0  # how long to wait for a killed child to be gone, seconds


class Child(Protocol):
    pid: int

    def poll(self) -> int | None: ...

    def kill(self) -> None: ...


def _run_quietly(argv: list[str]) -> None:
    subprocess.run(argv, check=False, capture_output=True, timeout=30)


class ProcessChild:
    """A started bot process. `kill()` ends its whole tree (`taskkill /F /T`), then the process itself."""

    def __init__(self, proc: Any, run: Callable[[list[str]], object] = _run_quietly) -> None:
        self.proc = proc  # subprocess.Popen, or anything with pid/poll/kill
        self.pid: int = proc.pid
        self.run = run

    def poll(self) -> int | None:
        code = self.proc.poll()
        return None if code is None else int(code)

    def kill(self) -> None:
        with contextlib.suppress(Exception):  # taskkill missing or timed out: the plain kill still ends the child
            self.run(["taskkill", "/F", "/T", "/PID", str(self.pid)])
        self.proc.kill()


def spawn_process(argv: Sequence[str], cwd: Path | None = None) -> ProcessChild:
    return ProcessChild(subprocess.Popen(list(argv), cwd=cwd))


class Watchdog:
    def __init__(
        self,
        spawn: Callable[[bool], Child],
        heartbeat: Path,
        cfg: WatchdogConfig,
        notifier: Notifier,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        log: Callable[[str], None] = print,
    ) -> None:
        self.spawn = spawn
        self.heartbeat = heartbeat
        self.cfg = cfg
        self.notifier = notifier
        self.clock = clock
        self.sleep = sleep
        self.log = log

    def _start(self, resume: bool) -> tuple[Child, float]:
        child = self.spawn(resume)
        self.log(f"started the bot (pid {child.pid}{', resuming' if resume else ''})")
        return child, self.clock()

    def _problem(self, child: Child, started: float, now: float) -> str | None:
        """Why the running child must be killed, or None."""
        rec = read_heartbeat(self.heartbeat)
        mine: HeartbeatRecord | None = rec if rec is not None and child.pid in (rec.pid, rec.ppid) else None
        if mine is not None and mine.rss_mb > self.cfg.max_rss_mb:
            return f"the bot used {mine.rss_mb:.0f} MB of RAM (limit {self.cfg.max_rss_mb:.0f} MB)"
        if now - started < self.cfg.startup_grace_s:
            return None
        progress_t = mine.progress_t if mine is not None else started
        paused = mine is not None and mine.paused and now - mine.alive_t <= self.cfg.hang_s
        if not paused and now - progress_t > self.cfg.hang_s:
            return f"the bot made no progress for {now - progress_t:.0f} s"
        return None

    def _kill(self, child: Child) -> None:
        child.kill()
        waited = 0.0
        while child.poll() is None and waited < KILL_WAIT_S:
            self.sleep(0.1)
            waited += 0.1

    def run(self) -> int:
        restarts: list[float] = []
        child, started = self._start(False)
        try:
            while True:
                self.sleep(self.cfg.check_s)
                now = self.clock()
                code = child.poll()
                if code is not None:
                    if code in NO_RESTART:
                        self.log(f"the bot exited with {ExitCode(code).name} ({code}); not restarting")
                        return code
                    reason = f"the bot exited with code {code}"
                else:
                    problem = self._problem(child, started, now)
                    if problem is None:
                        continue
                    reason = problem
                    self.log(f"{reason}; killing pid {child.pid}")
                    self._kill(child)
                restarts = [t for t in restarts if now - t < self.cfg.window_s]
                if len(restarts) >= self.cfg.max_restarts:
                    body = f"{reason}. It was restarted {len(restarts)} times in the last hour, so it stays stopped."
                    self.log(body)
                    self.notifier.notify("Umabot paused", body, "pause")
                    return ExitCode.PAUSED
                restarts.append(now)
                self.notifier.notify("Umabot restarted", f"{reason}; restarting it with --resume", "warning")
                child, started = self._start(True)
        except KeyboardInterrupt:
            self.log("watchdog interrupted; stopping the bot")
            if child.poll() is None:
                self._kill(child)
            return ExitCode.STOPPED
