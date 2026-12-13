"""Waiting for the PC to settle before another game start (E2, the 2026-11-24 boot loop).

On 11-24 the game window vanished mid-career, three restarts each "closed again while booting" within 7.8 min, the
restart budget ran out, and the next `umabot run` died at start with 0xC0000142 (STATUS_DLL_INIT_FAILED). The Windows
logs of 11-24 went with the wipe, but this 12 GB PC logs "Your system is low on virtual memory" popups (Application
log, event 26) on 11-25, 11-26, 11-28 and 12-07, and a process that can't commit memory while loading its DLLs fails
with exactly 0xC0000142. So before a start that follows a boot that died: end any game process left without a window,
then wait, up to `timeout_s`, until free commit and free RAM are back above their floors. It never closes anything but
the game exe (through the lifecycle) and never raises: the restart budget still bounds what follows.
"""

from __future__ import annotations

import ctypes
import time
from collections.abc import Callable
from dataclasses import dataclass

MB = 1024 * 1024


@dataclass(frozen=True)
class Memory:
    free_commit: int  # bytes the system can still commit (page file + RAM): what a starting process needs
    free_ram: int  # bytes of physical memory available


class _MemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def read_memory() -> Memory:
    """The system's free commit and free RAM (GlobalMemoryStatusEx; read-only). Raises OSError when it fails."""
    st = _MemoryStatusEx()
    st.dwLength = ctypes.sizeof(_MemoryStatusEx)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):  # type: ignore[attr-defined,unused-ignore]
        raise OSError("GlobalMemoryStatusEx failed")
    return Memory(free_commit=int(st.ullAvailPageFile), free_ram=int(st.ullAvailPhys))


def _mb(n: int) -> str:
    return f"{n // MB} MB"


class PcSettle:
    def __init__(
        self,
        *,
        memory: Callable[[], Memory] = read_memory,
        end_stuck: Callable[[], list[int]] = list,  # the lifecycle's end_stuck(): pids of windowless game processes
        min_free_commit_mb: int = 2048,
        min_free_ram_mb: int = 1024,
        timeout_s: float = 600.0,
        poll_s: float = 10.0,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        beat: Callable[[], None] = lambda: None,
        log: Callable[[str], None] = print,
    ) -> None:
        self.memory = memory
        self.end_stuck = end_stuck
        self.min_commit = min_free_commit_mb * MB
        self.min_ram = min_free_ram_mb * MB
        self.timeout_s = timeout_s
        self.poll_s = poll_s
        self.clock = clock
        self.sleep = sleep
        self.beat = beat
        self.log = log

    def _read(self) -> Memory | None:
        try:
            return self.memory()
        except OSError as e:
            self.log(f"settle: memory could not be read: {e}")
            return None

    def _ok(self, m: Memory | None) -> bool:
        return m is not None and m.free_commit >= self.min_commit and m.free_ram >= self.min_ram

    def settle(self, beat: Callable[[], None] | None = None) -> str:
        """End windowless game processes, then wait until memory has room (or timeout_s), beating `beat` (default: the
        one given at construction) between polls. Returns what it did."""
        beat = beat if beat is not None else self.beat
        parts: list[str] = []
        try:
            ended = self.end_stuck()
        except Exception as e:  # never let the check itself stop a recovery
            self.log(f"settle: looking for a stuck game process failed: {e!r}")
            ended = []
        if ended:
            parts.append(f"ended game process(es) with no window: {', '.join(map(str, ended))}")
            self.log(f"settle: {parts[-1]}")
        t0 = self.clock()
        m = self._read()
        logged = False
        while not self._ok(m):
            waited = self.clock() - t0
            if waited >= self.timeout_s:
                if m is None:
                    parts.append(f"memory unknown after {waited:.0f} s")
                else:
                    free = f"{_mb(m.free_commit)} commit, {_mb(m.free_ram)} RAM free"
                    parts.append(f"memory still low after {waited:.0f} s: {free}")
                return "; ".join(parts)
            if not logged and m is not None:
                self.log(
                    f"settle: memory low ({_mb(m.free_commit)} commit, {_mb(m.free_ram)} RAM free; want "
                    f"{_mb(self.min_commit)} and {_mb(self.min_ram)}): waiting up to {self.timeout_s:g} s"
                )
                logged = True
            self.sleep(min(self.poll_s, self.timeout_s - waited))
            beat()
            m = self._read()
        assert m is not None
        parts.append(
            f"settled after {self.clock() - t0:.0f} s: {_mb(m.free_commit)} commit, {_mb(m.free_ram)} RAM free"
        )
        return "; ".join(parts)
