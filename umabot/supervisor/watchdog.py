"""The watchdog: a parent process that runs the bot and restarts it when it hangs, bloats or crashes (plan M3, call 13).

Every `check_s`:
- the bot exited with OK, PAUSED, OWNER or STOPPED → the watchdog returns that code (a pause is never undone here);
- any other exit (a crash) → restart;
- the bot made no main-loop progress for `hang_s` (after `startup_grace_s`) and isn't paused by the owner → kill and
  restart. A pause flag only counts while the heartbeat thread is still writing (`alive_t` fresher than `hang_s`): a
  frozen process can't vouch for itself. A heartbeat that can't be read for a moment (Windows: the file was being
  replaced) changes nothing: the last record read from this child stands;
- its RAM is over `max_rss_mb` → kill and restart.
A restart passes `--resume` and sends a warning; more than `max_restarts` in `window_s` → a pause notification, and the
watchdog returns PAUSED.

What gets killed: only the watchdog's own child. A venv's python.exe is a launcher that runs the real interpreter as
its child, so the interpreter (a direct child named python*, started after the launcher) is ended first, then the
launcher. Never a whole tree: the bot may have started Steam, and Steam the game. For the same reason a heartbeat counts
as the child's when its pid or its parent pid is the child's pid. If the bot's own pid is still running after the kill,
the watchdog pauses instead of starting a second bot.
"""

from __future__ import annotations

import contextlib
import ctypes
import os
import subprocess
import time
from collections.abc import Callable, Sequence
from ctypes import wintypes
from pathlib import Path
from typing import Any, Protocol

from umabot.core.config import WatchdogConfig
from umabot.supervisor.codes import NO_RESTART, ExitCode
from umabot.supervisor.heartbeat import HeartbeatRecord, read_heartbeat
from umabot.supervisor.notify import Notifier

KILL_WAIT_S = 5.0  # how long to wait for a killed bot to be gone, seconds
_TH32CS_SNAPPROCESS = 0x2
_PROCESS_TERMINATE, _PROCESS_QUERY_LIMITED, _SYNCHRONIZE = 0x0001, 0x1000, 0x00100000
_WAIT_TIMEOUT = 0x102
_INVALID_HANDLE = ctypes.c_void_p(-1).value


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


def _kernel32() -> Any:
    """A private kernel32 handle, so the signatures set here don't change other modules' ctypes calls."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    k32.GetProcessTimes.argtypes = [ctypes.c_void_p, *[ctypes.POINTER(ctypes.c_ulonglong)] * 4]
    k32.TerminateProcess.argtypes = [ctypes.c_void_p, wintypes.UINT]
    k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    return k32


def _created(k32: Any, pid: int) -> int | None:
    """When process `pid` started (FILETIME ticks), or None when it can't be opened (gone)."""
    h = k32.OpenProcess(_PROCESS_QUERY_LIMITED, False, pid)
    if not h:
        return None
    try:
        times = [ctypes.c_ulonglong() for _ in range(4)]
        if not k32.GetProcessTimes(h, *[ctypes.byref(t) for t in times]):
            return None
        return int(times[0].value)
    finally:
        k32.CloseHandle(h)


def direct_children(pid: int, name_prefix: str = "python") -> list[int]:
    """Running processes that `pid` started itself (one level), named `<name_prefix>*.exe` and created after it.
    The creation-time check skips an older process whose recorded parent pid merely has the same number."""
    k32 = _kernel32()
    snap = k32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if not snap or snap == _INVALID_HANDLE:
        return []
    found: list[int] = []
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            mine = entry.th32ParentProcessID == pid and entry.th32ProcessID != pid
            if mine and entry.szExeFile.lower().startswith(name_prefix):
                found.append(int(entry.th32ProcessID))
            ok = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    born = _created(k32, pid)
    if born is None:
        return []  # the parent is gone: its number may already belong to someone else
    return [c for c in found if (t := _created(k32, c)) is not None and t >= born]


def end_pid(pid: int) -> None:
    """TerminateProcess one pid. Refuses the System pids and this process itself."""
    if pid <= 4 or pid == os.getpid():
        raise ValueError(f"refusing to end pid {pid}")
    k32 = _kernel32()
    h = k32.OpenProcess(_PROCESS_TERMINATE, False, pid)
    if not h:
        return  # already gone
    try:
        k32.TerminateProcess(h, 1)
    finally:
        k32.CloseHandle(h)


def pid_alive(pid: int) -> bool:
    k32 = _kernel32()
    h = k32.OpenProcess(_SYNCHRONIZE, False, pid)
    if not h:
        return False
    try:
        return int(k32.WaitForSingleObject(h, 0)) == _WAIT_TIMEOUT
    finally:
        k32.CloseHandle(h)


class Child(Protocol):
    pid: int

    def poll(self) -> int | None: ...

    def kill(self) -> None: ...


class ProcessChild:
    """A started bot process. `kill()` ends the interpreter a venv launcher runs (if any), then the process itself."""

    def __init__(
        self,
        proc: Any,
        end_pid: Callable[[int], None] = end_pid,
        children: Callable[[int], list[int]] = direct_children,
    ) -> None:
        self.proc = proc  # subprocess.Popen, or anything with pid/poll/kill
        self.pid: int = proc.pid
        self.end_pid = end_pid
        self.children = children

    def poll(self) -> int | None:
        code = self.proc.poll()
        return None if code is None else int(code)

    def kill(self) -> None:
        if self.proc.poll() is None:  # only while the launcher lives can its children's parent pid be trusted
            for pid in self.children(self.pid):
                with contextlib.suppress(Exception):
                    self.end_pid(pid)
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
        alive: Callable[[int], bool] = pid_alive,
    ) -> None:
        self.spawn = spawn
        self.heartbeat = heartbeat
        self.cfg = cfg
        self.notifier = notifier
        self.clock = clock
        self.sleep = sleep
        self.log = log
        self.alive = alive
        self._mine: HeartbeatRecord | None = None  # the last heartbeat read from the current child

    def _start(self, resume: bool) -> tuple[Child, float]:
        child = self.spawn(resume)
        self._mine = None
        self.log(f"started the bot (pid {child.pid}{', resuming' if resume else ''})")
        return child, self.clock()

    def _problem(self, child: Child, started: float, now: float) -> str | None:
        """Why the running child must be killed, or None."""
        rec = read_heartbeat(self.heartbeat)
        if rec is not None and child.pid in (rec.pid, rec.ppid):
            self._mine = rec
        mine = self._mine
        if mine is not None and mine.rss_mb > self.cfg.max_rss_mb:
            return f"the bot used {mine.rss_mb:.0f} MB of RAM (limit {self.cfg.max_rss_mb:.0f} MB)"
        if now - started < self.cfg.startup_grace_s:
            return None
        progress_t = mine.progress_t if mine is not None else started
        paused = mine is not None and mine.paused and now - mine.alive_t <= self.cfg.hang_s
        if not paused and now - progress_t > self.cfg.hang_s:
            return f"the bot made no progress for {now - progress_t:.0f} s"
        return None

    def _wait(self, done: Callable[[], bool]) -> bool:
        waited = 0.0
        while not done():
            if waited >= KILL_WAIT_S:
                return False
            self.sleep(0.1)
            waited += 0.1
        return True

    def _kill(self, child: Child) -> int | None:
        """Kill the child; the pid of a bot process still running afterwards, or None when all are gone."""
        child.kill()
        if not self._wait(lambda: child.poll() is not None):
            return child.pid
        bot = self._mine.pid if self._mine is not None and self._mine.pid != child.pid else None
        if bot is not None and not self._wait(lambda: not self.alive(bot)):
            return bot
        return None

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
                    survivor = self._kill(child)
                    if survivor is not None:
                        body = f"{reason}, and the bot (pid {survivor}) could not be stopped: no second one started."
                        self.log(body)
                        self.notifier.notify("Umabot paused", body, "pause")
                        return ExitCode.PAUSED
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
