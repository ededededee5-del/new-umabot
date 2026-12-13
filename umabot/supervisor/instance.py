"""One live bot at a time: an OS lock on a file (live 2026-11-15: two driver loops started two bots on one game and
they fought over the training screen). The OS drops the lock when the holder exits or dies, so a crash never leaves a
stale lock behind."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

LOCK_OWNER_ENV = "UMABOT_LOCK_OWNER"  # `umabot loop` sets it to its pid for the bot children it starts


class AlreadyRunning(RuntimeError):
    """Another bot holds the lock."""


def held_for_me() -> bool:
    """True when the process that started this one holds the lock for it: `umabot loop` keeps the lock for its whole
    run and names itself in UMABOT_LOCK_OWNER for its `run --live` / `dailies --live` children (the lock is per file
    handle, so a child can't share it). The value is believed only when it is this process's parent, or the parent of
    a venv launcher in between (a venv's python.exe starts the real interpreter as its own child, so the loop's child
    sees the launcher as its parent: checked 2026-11-26). Any other value, a stale or forged one, takes the lock."""
    return parent_named_in(LOCK_OWNER_ENV)


def parent_named_in(env: str) -> bool:
    """True when the environment variable `env` holds this process's parent's pid (or, on Windows, the pid of the
    process that started the venv launcher this process runs under). Any other value, stale or forged, is False."""
    raw = os.environ.get(env, "").strip()
    if not raw.isdigit():
        return False
    owner, parent = int(raw), os.getppid()
    if owner == parent:
        return True
    if sys.platform != "win32" or owner <= 4:
        return False
    from umabot.supervisor.watchdog import direct_children

    return parent in direct_children(owner)  # the launcher, started by the owner after it started


@contextmanager
def single_instance(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    f = open(path, "a+b")  # noqa: SIM115 - held open for the lock's lifetime
    try:
        try:
            _lock(f.fileno())
        except OSError as e:
            raise AlreadyRunning(f"another bot is running (lock {path})") from e
        try:
            f.seek(0)
            f.truncate()
            f.write(str(os.getpid()).encode())
            f.flush()
            yield
        finally:
            _unlock(f.fileno())
    finally:
        f.close()


if sys.platform == "win32":  # mypy narrows on sys.platform, not os.name
    import msvcrt

    def _lock(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)

    def _unlock(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        with suppress(OSError):
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _lock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)
