"""One live bot at a time: an OS lock on a file (live 2026-11-15: two driver loops started two bots on one game and
they fought over the training screen). The OS drops the lock when the holder exits or dies, so a crash never leaves a
stale lock behind."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path


class AlreadyRunning(RuntimeError):
    """Another bot holds the lock."""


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
