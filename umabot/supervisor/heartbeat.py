"""The bot's heartbeat file, read by the watchdog process (plan M3, call 13).

Two writers, one file: the main loop calls `beat()` (that is progress: `progress_t` moves), and a background thread
calls `alive()` every `watchdog.beat_s` (alive, paused, RAM; never progress). So a hung main loop still looks alive but
makes no progress, and the watchdog catches it. Every write is a temp file + `os.replace`, so a reader never sees half
a record; a write that fails (the reader had the file open) is retried briefly and then skipped, never raised.
"""

from __future__ import annotations

import contextlib
import ctypes
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

_REPLACE_TRIES = 5
_REPLACE_WAIT_S = 0.01


def rss_mb() -> float:
    """This process's working set (resident memory), MB."""

    class _PMC(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    pmc = _PMC()
    pmc.cb = ctypes.sizeof(pmc)
    k32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    k32.GetCurrentProcess.restype = ctypes.c_void_p  # a 64-bit pseudo-handle; the default int would truncate it
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PMC), ctypes.c_ulong]
    psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
    return float(pmc.WorkingSetSize) / (1024 * 1024)


class HeartbeatRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    pid: int
    ppid: int  # the parent: when the bot runs through a venv's python.exe launcher, the watchdog's child is the parent
    progress_t: float  # wall-clock s of the main loop's last progress
    alive_t: float  # wall-clock s of the last write by anyone
    screen: str
    turn: int | None
    paused: bool  # the owner's pause key (F8): no progress expected
    rss_mb: float
    note: str


def read_heartbeat(path: Path) -> HeartbeatRecord | None:
    """The last complete record, or None when the file is missing or unreadable."""
    try:
        return HeartbeatRecord.model_validate_json(path.read_bytes())
    except (OSError, ValidationError, ValueError):
        return None


class Heartbeat:
    def __init__(
        self,
        path: Path,
        clock: Callable[[], float] = time.time,
        paused: Callable[[], bool] = lambda: False,
        rss: Callable[[], float] = rss_mb,
        sleep: Callable[[float], None] = time.sleep,
        log: Callable[[str], None] = print,
    ) -> None:
        self.path = path
        self.clock = clock
        self.paused = paused
        self.rss = rss
        self.sleep = sleep
        self.log = log
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        now = clock()
        self._rec = HeartbeatRecord(
            pid=os.getpid(),
            ppid=os.getppid(),
            progress_t=now,
            alive_t=now,
            screen="",
            turn=None,
            paused=False,
            rss_mb=0.0,
            note="",
        )

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def beat(self, screen: str, turn: int | None, note: str = "") -> None:
        """Main-loop progress."""
        now = self.clock()
        self._write(progress_t=now, alive_t=now, screen=screen, turn=turn, note=note)

    def alive(self) -> None:
        """What the background thread writes: alive, paused and RAM; never progress."""
        self._write(alive_t=self.clock())

    def _write(self, **changes: object) -> None:
        with self._lock:
            self._rec = self._rec.model_copy(update={**changes, "paused": self.paused(), "rss_mb": self.rss()})
            tmp = self.path.with_name(self.path.name + ".tmp")
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp.write_text(self._rec.model_dump_json(), encoding="utf-8")
                for i in range(_REPLACE_TRIES):
                    try:
                        os.replace(tmp, self.path)
                        return
                    except PermissionError:  # the watchdog has the file open for a moment (Windows)
                        if i + 1 < _REPLACE_TRIES:
                            self.sleep(_REPLACE_WAIT_S)
            except OSError as e:
                self.log(f"heartbeat: could not write {self.path}: {e}")
            with contextlib.suppress(OSError):
                tmp.unlink()
            self.log(f"heartbeat: could not replace {self.path}; skipped this write")

    def start(self, every_s: float) -> None:
        self._stop.clear()

        def loop() -> None:
            while not self._stop.wait(every_s):
                try:
                    self.alive()
                except Exception as e:  # the thread must outlive a bad write
                    self.log(f"heartbeat thread: {e}")

        self._thread = threading.Thread(target=loop, name="umabot-heartbeat", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
