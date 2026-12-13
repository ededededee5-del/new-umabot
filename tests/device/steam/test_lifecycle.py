"""Closing and launching the game, all on fakes: no test here touches a real window or process."""

from __future__ import annotations

import os
import subprocess
from typing import Any

import pytest

from umabot.core.config import GameConfig
from umabot.device.port import GameLifecycle
from umabot.device.steam import lifecycle as lifecycle_mod
from umabot.device.steam.lifecycle import SteamLifecycle, taskkill_pid

HWND = 77
GAME_EXE = "UmamusumePrettyDerby.exe"


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s


class FakeWin32:
    """Only what SteamLifecycle needs: windows by hwnd as (title, exe), their pids, and WM_CLOSE."""

    def __init__(self, game: bool = True, obeys_close: bool = True) -> None:
        self.windows: dict[int, tuple[str, str]] = {HWND: ("Umamusume", GAME_EXE)} if game else {}
        self.pids = {HWND: 4242}
        self.obeys_close = obeys_close
        self.hidden: set[int] = set()  # Windows hides a hung window behind a "(Not Responding)" ghost
        self.close_posted: list[int] = []

    def enum_windows(self) -> list[int]:
        return list(self.windows)

    def window_text(self, hwnd: int) -> str:
        return self.windows[hwnd][0]

    def process_exe(self, hwnd: int) -> str:
        return self.windows[hwnd][1]

    def is_visible(self, hwnd: int) -> bool:
        return hwnd in self.windows and hwnd not in self.hidden

    def pid(self, hwnd: int) -> int:
        return self.pids[hwnd]

    def post_close(self, hwnd: int) -> None:
        self.close_posted.append(hwnd)
        if self.obeys_close:
            self.windows.pop(hwnd, None)


def make(api: FakeWin32, killed: list[int], kill_works: bool = True) -> tuple[SteamLifecycle, FakeClock]:
    clk = FakeClock()

    def kill(pid: int) -> None:
        killed.append(pid)
        if kill_works:
            api.windows.pop(HWND, None)

    lc = SteamLifecycle(
        GameConfig(),
        api=api,  # type: ignore[arg-type]
        kill=kill,
        clock=clk.now,
        sleep=clk.sleep,
        log=lambda s: None,
        live=True,
    )
    return lc, clk


def test_launch_opens_the_steam_url() -> None:
    opened: list[str] = []
    SteamLifecycle(GameConfig(), api=FakeWin32(), opener=opened.append, log=lambda s: None, live=True).launch()  # type: ignore[arg-type]
    assert opened == ["steam://rungameid/3224770"]


def test_dry_run_never_closes_or_launches() -> None:  # the default: a dry run must not touch the owner's game
    api = FakeWin32(obeys_close=False)
    killed: list[int] = []
    opened: list[str] = []
    lc = SteamLifecycle(GameConfig(), api=api, opener=opened.append, kill=killed.append, log=lambda s: None)  # type: ignore[arg-type]
    assert lc.running() is True
    assert lc.close() is False and api.close_posted == [] and killed == []
    lc.launch()
    assert opened == []


def test_running_counts_a_hidden_hung_game() -> None:
    api = FakeWin32()
    api.hidden.add(HWND)
    assert make(api, [])[0].running() is True


def test_close_kills_a_hung_hidden_game() -> None:  # the frozen game RESTART exists for
    api = FakeWin32(obeys_close=False)
    api.hidden.add(HWND)
    killed: list[int] = []
    lc, _ = make(api, killed)
    assert lc.close() is True and api.close_posted == [HWND] and killed == [4242]


def test_wait_window_needs_a_visible_game_window() -> None:  # a hidden leftover isn't a started game
    api = FakeWin32()
    api.hidden.add(HWND)
    lc, clk = make(api, [])
    assert lc.wait_window(5.0) is False and clk.now() >= 5.0


def test_running_follows_the_game_window() -> None:
    killed: list[int] = []
    assert make(FakeWin32(), killed)[0].running() is True
    assert make(FakeWin32(game=False), killed)[0].running() is False


def test_close_without_a_window_is_done() -> None:
    api = FakeWin32(game=False)
    killed: list[int] = []
    lc, _ = make(api, killed)
    assert lc.close() is True and api.close_posted == [] and killed == []


def test_close_posts_wm_close_first() -> None:  # the game closes politely: nothing is killed
    api = FakeWin32()
    killed: list[int] = []
    lc, _ = make(api, killed)
    assert lc.close() is True and api.close_posted == [HWND] and killed == []


def test_close_kills_only_the_game_pid() -> None:  # the window ignores WM_CLOSE
    api = FakeWin32(obeys_close=False)
    killed: list[int] = []
    lc, clk = make(api, killed)
    assert lc.close() is True and api.close_posted == [HWND] and killed == [4242]
    assert clk.now() >= GameConfig().close_timeout_s  # WM_CLOSE got its whole stage first


def test_close_never_kills_another_exe() -> None:  # the pid now belongs to notepad.exe
    api = FakeWin32(obeys_close=False)
    killed: list[int] = []
    lc, _ = make(api, killed)

    def swap(hwnd: int) -> None:
        api.close_posted.append(hwnd)
        api.windows[hwnd] = ("Umamusume", "notepad.exe")

    api.post_close = swap  # type: ignore[method-assign]
    assert lc.close() is False and killed == []


def test_close_never_kills_a_reused_pid() -> None:  # same exe name, but the window's process changed
    api = FakeWin32(obeys_close=False)
    killed: list[int] = []
    lc, _ = make(api, killed)

    def respawn(hwnd: int) -> None:
        api.close_posted.append(hwnd)
        api.pids[hwnd] = 5555

    api.post_close = respawn  # type: ignore[method-assign]
    assert lc.close() is False and killed == []


def test_close_reports_a_process_that_survives_the_kill() -> None:
    api = FakeWin32(obeys_close=False)
    killed: list[int] = []
    lc, clk = make(api, killed, kill_works=False)  # e.g. anti-cheat refuses termination
    assert lc.close() is False and killed == [4242]
    assert clk.now() >= 2 * GameConfig().close_timeout_s


def test_wait_window_times_out() -> None:
    lc, clk = make(FakeWin32(game=False), [])
    assert lc.wait_window(180.0) is False and clk.now() >= 180.0


def test_wait_window_true_once_the_window_appears() -> None:
    api = FakeWin32(game=False)
    lc, clk = make(api, [])
    real_sleep = clk.sleep

    def sleep(s: float) -> None:
        real_sleep(s)
        if clk.now() >= 30.0:
            api.windows[HWND] = ("Umamusume", GAME_EXE)

    lc.sleep = sleep
    assert lc.wait_window(180.0) is True and 30.0 <= clk.now() < 32.0


def test_steam_lifecycle_satisfies_the_protocol() -> None:
    lc: GameLifecycle = make(FakeWin32(), [])[0]
    assert lc.running() is True


def test_taskkill_targets_one_pid(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def run(argv: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(lifecycle_mod.subprocess, "run", run)
    taskkill_pid(4242)
    assert calls == [["taskkill", "/F", "/PID", "4242"]]


@pytest.mark.parametrize("pid", [0, 4, -1, os.getpid()])
def test_taskkill_refuses_system_pids(monkeypatch: pytest.MonkeyPatch, pid: int) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(lifecycle_mod.subprocess, "run", lambda argv, **kw: calls.append(argv))
    with pytest.raises(ValueError):
        taskkill_pid(pid)
    assert calls == []


def test_running_finds_the_full_screen_window_titled_in_lower_case() -> None:
    """Full screen with Hachimi's target_fps the window is "umamusume" (live 2026-11-22, laptop)."""
    api = FakeWin32()
    api.windows = {h: ("umamusume", exe, *rest) for h, (_, exe, *rest) in api.windows.items()}
    assert make(api, [])[0].running() is True


# --- E2: a game process left without a window (a stuck boot) -------------------------------------------------------


def make_stuck(api: FakeWin32, pids: list[int], killed: list[int], live: bool = True) -> SteamLifecycle:
    clk = FakeClock()
    return SteamLifecycle(
        GameConfig(),
        api=api,  # type: ignore[arg-type]
        kill=killed.append,
        clock=clk.now,
        sleep=clk.sleep,
        log=lambda s: None,
        live=live,
        game_pids=lambda exe: list(pids) if exe.lower() == GAME_EXE.lower() else [],
    )


def test_end_stuck_ends_a_game_process_that_has_no_window() -> None:
    # 2026-11-24: three boots "closed again while booting"; a game exe left behind without a window blocks the next
    # start. Only the game's own exe, only a pid with no game window.
    killed: list[int] = []
    lc = make_stuck(FakeWin32(game=False), [5151], killed)
    assert lc.end_stuck() == [5151] and killed == [5151]


def test_end_stuck_leaves_a_game_that_has_its_window() -> None:
    killed: list[int] = []
    lc = make_stuck(FakeWin32(), [4242], killed)  # pid 4242 owns the game window HWND
    assert lc.end_stuck() == [] and killed == []


def test_end_stuck_ends_nothing_in_a_dry_run() -> None:
    killed: list[int] = []
    lc = make_stuck(FakeWin32(game=False), [5151], killed, live=False)
    assert lc.end_stuck() == [] and killed == []


def test_game_pids_parses_tasklist_csv(monkeypatch: pytest.MonkeyPatch) -> None:
    out = (
        '"UmamusumePrettyDerby.exe","5151","Console","1","812,004 K"\r\n'
        '"UmamusumePrettyDerby.exe","6262","Console","1","10,004 K"\r\n'
    )
    calls: list[list[str]] = []

    def run(argv: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, out, "")

    monkeypatch.setattr(lifecycle_mod.subprocess, "run", run)
    assert lifecycle_mod.tasklist_pids(GAME_EXE) == [5151, 6262]
    assert calls[0][:3] == ["tasklist", "/FI", f"IMAGENAME eq {GAME_EXE}"]


def test_game_pids_is_empty_when_none_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    info = "INFO: No tasks are running which match the specified criteria.\r\n"
    monkeypatch.setattr(
        lifecycle_mod.subprocess, "run", lambda argv, **kw: subprocess.CompletedProcess(argv, 0, info, "")
    )
    assert lifecycle_mod.tasklist_pids(GAME_EXE) == []
