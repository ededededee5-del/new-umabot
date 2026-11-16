"""One live bot at a time (live 2026-11-15: two loops ran two bots on one game; they fought over the training
screen). The lock is an OS file lock, released by the OS when the holder exits or dies."""

from __future__ import annotations

from pathlib import Path

import pytest

from umabot.supervisor.instance import AlreadyRunning, single_instance


def test_a_second_bot_is_refused_while_the_first_holds_the_lock(tmp_path: Path) -> None:
    lock = tmp_path / "bot.lock"
    with single_instance(lock), pytest.raises(AlreadyRunning), single_instance(lock):
        pass


def test_the_lock_is_free_again_after_the_first_bot_ends(tmp_path: Path) -> None:
    lock = tmp_path / "bot.lock"
    with single_instance(lock):
        pass
    with single_instance(lock):
        pass
