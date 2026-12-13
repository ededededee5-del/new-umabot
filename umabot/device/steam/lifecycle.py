"""Close and start the game on Steam (M3 recovery; plan call 4).

Closing: WM_CLOSE to the verified game window first. If the window is still there after `game.close_timeout_s`, the
process behind that window is ended with `taskkill /F /PID <pid>`, but only after checking again that the window still
belongs to the game's exe and to the same pid. Never `/IM`, never another program, never a shutdown (design §2
anti-goals). If the game survives even that (anti-cheat may block termination), `close()` says so and recovery pauses.

Starting: only through Steam, `steam://rungameid/<game.steam_app_id>`.

Finding the game for closing ignores visibility: Windows hides a hung window behind a "(Not Responding)" ghost owned by
another process, and a frozen game is exactly what a restart is for. Waiting for a (re)started game needs a visible
window. A game process left behind with no window at all (a boot that died half-way, 2026-11-24) is found by its exe
name (`tasklist`) and ended by pid by `end_stuck()`, only when no game window belongs to that pid. Nothing is closed or
started unless `live` is True (the default is a dry run that only logs), so a dry-run
session can never close the owner's game.
"""

from __future__ import annotations

import csv
import io
import os
import subprocess
import time
from collections.abc import Callable

from umabot.core.config import GameConfig
from umabot.device.steam.window import GameWindow, Win32, Win32Api

POLL_S = 0.5  # seconds between checks while waiting for the window to close or appear


def taskkill_pid(pid: int) -> None:
    """End one process by pid. Refuses the System pids and this process itself."""
    if pid <= 4 or pid == os.getpid():
        raise ValueError(f"refusing to end pid {pid}")
    subprocess.run(["taskkill", "/F", "/PID", str(pid)], check=False, capture_output=True, timeout=30)


def tasklist_pids(exe: str) -> list[int]:
    """The pids of every running process with this exe name (`tasklist`, CSV); [] when none runs or tasklist fails."""
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {exe}", "/FO", "CSV", "/NH"],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    pids: list[int] = []
    for row in csv.reader(io.StringIO(out or "")):
        if len(row) >= 2 and row[0].lower() == exe.lower() and row[1].isdigit():
            pids.append(int(row[1]))
    return pids


class SteamLifecycle:
    def __init__(
        self,
        cfg: GameConfig,
        api: Win32 | None = None,
        opener: Callable[[str], None] = os.startfile,
        kill: Callable[[int], None] = taskkill_pid,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        log: Callable[[str], None] = print,
        live: bool = False,
        game_pids: Callable[[str], list[int]] = tasklist_pids,
    ) -> None:
        self.cfg = cfg
        self.game_pids = game_pids
        self.live = live  # False: close() and launch() only log what they would do
        self.api: Win32 = api or Win32Api()
        self.opener = opener
        self.kill = kill
        self.clock = clock
        self.sleep = sleep
        self.log = log

    def _game_hwnd(self) -> int | None:
        """The game's top-level window, visible or not (a visible one first)."""
        hidden: int | None = None
        for hwnd in self.api.enum_windows():
            try:
                if self.api.window_text(hwnd).casefold() != self.cfg.window_title.casefold():
                    continue
                if self.api.process_exe(hwnd).lower() != self.cfg.exe_name.lower():
                    continue
                if self.api.is_visible(hwnd):
                    return hwnd
            except Exception:  # pywintypes.error: the window went away while we looked
                continue
            hidden = hwnd if hidden is None else hidden
        return hidden

    def running(self) -> bool:
        return self._game_hwnd() is not None

    def _gone(self, hwnd: int) -> bool:
        return hwnd not in self.api.enum_windows()

    def _wait_gone(self, hwnd: int) -> bool:
        deadline = self.clock() + self.cfg.close_timeout_s
        while not self._gone(hwnd):
            if self.clock() >= deadline:
                return False
            self.sleep(POLL_S)
        return True

    def close(self) -> bool:
        hwnd = self._game_hwnd()
        if hwnd is None:
            return True
        if not self.live:
            self.log("dry run: the game would be closed now (nothing was closed)")
            return False
        pid = self.api.pid(hwnd)  # the pid of the window just verified as the game's
        self.log(f"closing the game (window {hwnd}, pid {pid})")
        self.api.post_close(hwnd)
        if self._wait_gone(hwnd):
            return True
        try:
            exe, now_pid = self.api.process_exe(hwnd), self.api.pid(hwnd)
        except Exception:  # pywintypes.error: the window went away between the checks
            return self._gone(hwnd)
        if exe.lower() != self.cfg.exe_name.lower() or now_pid != pid:
            self.log(f"not ending anything: window {hwnd} now belongs to {exe or '?'} (pid {now_pid}), not the game")
            return self._gone(hwnd)
        self.log(f"the game ignored WM_CLOSE for {self.cfg.close_timeout_s:.0f} s; ending pid {pid}")
        try:
            self.kill(pid)
        except Exception as e:  # taskkill missing, timed out, or a refused pid
            self.log(f"could not end pid {pid}: {e}")
        if self._wait_gone(hwnd):
            return True
        self.log(f"the game (pid {pid}) is still running after taskkill")
        return False

    def launch(self) -> None:
        url = f"steam://rungameid/{self.cfg.steam_app_id}"
        if not self.live:
            self.log(f"dry run: the game would be started now through Steam ({url})")
            return
        self.log(f"starting the game through Steam ({url})")
        self.opener(url)

    def wait_window(self, timeout_s: float) -> bool:
        """Wait for a visible game window (one that can be captured and clicked)."""
        deadline = self.clock() + timeout_s
        while GameWindow.find(self.cfg, self.api) is None:
            if self.clock() >= deadline:
                return False
            self.sleep(POLL_S)
        return True

    def end_stuck(self) -> list[int]:
        """End game processes that own no game window (E2: a boot that died half-way can leave the exe running with
        nothing on screen, and the next start may fail on it). A pid that owns a game window, visible or hidden, is
        the game itself and is left to `close()`. Returns the pids ended; a dry run ends nothing."""
        owners: set[int] = set()
        for hwnd in self.api.enum_windows():
            try:
                if self.api.process_exe(hwnd).lower() == self.cfg.exe_name.lower():
                    owners.add(self.api.pid(hwnd))
            except Exception:  # pywintypes.error: the window went away while we looked
                continue
        stuck = [p for p in self.game_pids(self.cfg.exe_name) if p not in owners]
        if not stuck:
            return []
        if not self.live:
            self.log(f"dry run: game processes with no window would be ended now: {stuck} (nothing was ended)")
            return []
        ended: list[int] = []
        for pid in stuck:
            self.log(f"ending a game process with no window (pid {pid})")
            try:
                self.kill(pid)
            except Exception as e:  # taskkill missing, timed out, or a refused pid
                self.log(f"could not end pid {pid}: {e}")
                continue
            ended.append(pid)
        return ended
