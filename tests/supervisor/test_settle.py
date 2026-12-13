"""E2: waiting for the PC to settle before another game start (2026-11-24 boot loop, 0xC0000142).

The 11-24 loop restarted a game that kept closing while booting three times in 7.8 min, then the next `umabot run`
died at start with 0xC0000142 (DLL init failed). This 12 GB PC logs "low on virtual memory" popups (Application log,
event 26, 11-25 to 12-07). `PcSettle` ends a game process left without a window and waits, up to a limit, until the
commit charge and RAM have room again. All on fakes: nothing real is ended or read here, except one read-only check
that the real memory reading returns numbers.
"""

from __future__ import annotations

import sys

import pytest

from umabot.supervisor.settle import Memory, PcSettle, read_memory

MB = 1024 * 1024


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s


def settle(
    mem: list[Memory], stuck: list[int] | None = None, timeout_s: float = 600.0
) -> tuple[PcSettle, Clock, list[str], list[float]]:
    clk = Clock()
    logs: list[str] = []
    beats: list[float] = []

    def memory() -> Memory:
        return mem.pop(0) if len(mem) > 1 else mem[0]

    s = PcSettle(
        memory=memory,
        end_stuck=lambda: list(stuck or []),
        min_free_commit_mb=2048,
        min_free_ram_mb=1024,
        timeout_s=timeout_s,
        poll_s=10.0,
        clock=clk.now,
        sleep=clk.sleep,
        beat=lambda: beats.append(clk.now()),
        log=logs.append,
    )
    return s, clk, logs, beats


LOW = Memory(free_commit=512 * MB, free_ram=300 * MB)
OK = Memory(free_commit=4096 * MB, free_ram=2048 * MB)


def test_a_settled_pc_goes_on_at_once() -> None:
    s, clk, _, _ = settle([OK])
    detail = s.settle()
    assert clk.t == 0.0 and "settled" in detail


def test_low_memory_waits_until_there_is_room() -> None:
    s, clk, logs, beats = settle([LOW, LOW, LOW, OK])
    detail = s.settle()
    assert clk.t == 30.0 and "settled" in detail and beats  # a heartbeat while it waits
    assert any("low" in line for line in logs)


def test_memory_that_never_frees_gives_up_after_the_timeout() -> None:
    s, clk, _, _ = settle([LOW], timeout_s=60.0)
    detail = s.settle()
    assert clk.t == 60.0 and "still low" in detail


def test_a_stuck_game_process_is_ended_first_and_named() -> None:
    s, _, logs, _ = settle([OK], stuck=[5151])
    detail = s.settle()
    assert "5151" in detail and any("5151" in line for line in logs)


def test_a_memory_read_that_fails_waits_the_timeout_and_says_so() -> None:
    clk = Clock()

    def broken() -> Memory:
        raise OSError("GlobalMemoryStatusEx failed")

    s = PcSettle(memory=broken, end_stuck=list, timeout_s=30.0, poll_s=10.0, clock=clk.now, sleep=clk.sleep)
    detail = s.settle()
    assert clk.t == 30.0 and "memory unknown" in detail


@pytest.mark.skipif(sys.platform != "win32", reason="GlobalMemoryStatusEx is Windows only")
def test_read_memory_returns_positive_numbers() -> None:
    m = read_memory()
    assert m.free_commit > 0 and m.free_ram > 0


def test_a_beat_given_to_settle_is_the_one_it_beats() -> None:
    s, _, _, beats = settle([LOW, OK])
    mine: list[int] = []
    s.settle(beat=lambda: mine.append(1))
    assert mine == [1] and beats == []
