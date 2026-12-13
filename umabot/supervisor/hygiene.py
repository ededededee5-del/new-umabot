"""Locked-PC and long-run hygiene (E12): what on this PC stops a night run, read-only.

A locked session stops the game rendering (research note 13), so the PC must stay unlocked and the game unminimised.
`umabot checkup` prints these findings and `umabot loop` logs them at its start, beside the speed checkup
(platform/checkup.py):
- the session is locked now; it would sleep, hibernate, start a locking screen saver or hit a machine inactivity lock;
- Windows Update's active hours leave night hours open (a restart for updates may come then), or a restart is pending;
- little free disk for `runs/`, or `runs/` itself has grown big (4.1 GB in November);
- Discord in front or open over the game (the owner's 11-13 rule: minimise it, never close it);
- the game minimised.
Every reading that fails is None and no finding; nothing here changes a setting (the owner does).
"""

from __future__ import annotations

import ctypes
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GB = 1024**3
MIN_FREE_GB = 10.0
RUNS_WARN_GB = 4.0
NIGHT = range(0, 8)  # the hours a night run covers: 00:00 to 08:00
DISCORD_EXES = frozenset({"discord.exe", "discordptb.exe", "discordcanary.exe"})


@dataclass(frozen=True)
class HygieneStatus:
    locked: bool | None = None  # the session is locked now (the input desktop is the secure one)
    sleep_after_s: int | None = None  # on mains; 0 = never
    hibernate_after_s: int | None = None  # on mains; 0 = never
    lock_on_wake: bool | None = None  # a password is asked on wake (matters only if it sleeps)
    screensaver_lock_s: int | None = None  # a screen saver that locks, after this many seconds; None = none
    inactivity_lock_s: int | None = None  # the machine inactivity limit policy; None or 0 = none
    active_hours: tuple[int, int] | None = None  # Windows Update active hours (start, end)
    reboot_pending: bool | None = None  # Windows Update waits for a restart
    disk_free_bytes: int | None = None  # on the drive that holds runs/
    runs_bytes: int | None = None  # size of runs/
    discord_front: bool | None = None  # Discord is the foreground window
    discord_open: bool | None = None  # a visible, not minimised Discord window
    game_minimised: bool | None = None


def night_uncovered(start: int, end: int) -> list[int]:
    """Night hours (00-08) outside Windows Update's active hours [start, end), which may wrap past midnight."""
    if start == end:
        return []
    covered = set(range(start, end)) if start < end else set(range(start, 24)) | set(range(0, end))
    return [h for h in NIGHT if h not in covered]


def _min(seconds: int) -> str:
    return f"{seconds / 60:.0f} min"


def findings(s: HygieneStatus, min_free_gb: float = MIN_FREE_GB, runs_warn_gb: float = RUNS_WARN_GB) -> list[str]:
    """What to change before a long run, one line each (the owner changes it; the bot doesn't)."""
    out: list[str] = []
    if s.locked:
        out.append("the PC is locked: the game stops rendering while it is; unlock it (and leave it unlocked)")
    if s.sleep_after_s:
        out.append(f"the PC sleeps after {_min(s.sleep_after_s)} on mains: set Sleep to Never for runs")
    if s.hibernate_after_s:
        out.append(f"the PC hibernates after {_min(s.hibernate_after_s)} on mains: set Hibernate to Never for runs")
    if s.screensaver_lock_s:
        out.append(
            f"a screen saver locks the PC after {_min(s.screensaver_lock_s)}: turn it off or untick "
            "'On resume, display logon screen'"
        )
    if s.inactivity_lock_s:
        out.append(f"a machine inactivity limit locks the PC after {_min(s.inactivity_lock_s)} (a policy)")
    if s.active_hours is not None:
        start, end = s.active_hours
        if night_uncovered(start, end):
            out.append(
                f"Windows Update active hours {start}-{end} leave the night open: a restart for updates may come "
                "during a night run; widen them (Settings > Windows Update > Advanced) or pause updates"
            )
    if s.reboot_pending:
        out.append("Windows Update is waiting to restart the PC: restart it before a long run")
    if s.disk_free_bytes is not None and s.disk_free_bytes < min_free_gb * GB:
        out.append(f"{s.disk_free_bytes / GB:.1f} GB free on the runs/ drive: free some space (frames are saved there)")
    if s.runs_bytes is not None and s.runs_bytes > runs_warn_gb * GB:
        out.append(f"runs/ holds {s.runs_bytes / GB:.1f} GB: move or delete old run folders")
    if s.discord_front or s.discord_open:
        where = "in front" if s.discord_front else "open over the desktop"
        out.append(f"Discord is {where}: minimise it (never close it); it pauses the bot when it comes to the front")
    if s.game_minimised:
        out.append("the game is minimised: restore it (a minimised game isn't drawn)")
    return out


def parse_powercfg_ac(text: str) -> int | None:
    """The AC index of one `powercfg /q` setting (seconds for the idle timers, 0/1 for CONSOLELOCK)."""
    m = re.search(r"Current AC Power Setting Index:\s*0x([0-9a-fA-F]+)", text)
    return int(m.group(1), 16) if m else None


def _powercfg(sub: str, setting: str) -> int | None:
    no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    done = subprocess.run(
        ["powercfg", "/q", "SCHEME_CURRENT", sub, setting],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
        creationflags=no_window,
    )
    return parse_powercfg_ac(done.stdout or "")


def dir_bytes(path: Path) -> int | None:
    """Total size of the files under `path`; None when it doesn't exist."""
    if not path.is_dir():
        return None
    total = 0
    stack = [path]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            stack.append(Path(e.path))
                        elif e.is_file(follow_symlinks=False):
                            total += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def _reg(root: str, key: str, name: str) -> Any:
    import winreg

    hive = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}[root]
    with winreg.OpenKey(hive, key) as k:
        return winreg.QueryValueEx(k, name)[0]


def _reg_or_none(root: str, key: str, name: str) -> Any:
    try:
        return _reg(root, key, name)
    except FileNotFoundError:
        return None


def _locked() -> bool:
    desk = ctypes.windll.user32.OpenInputDesktop(0, False, 0x0100)  # type: ignore[attr-defined,unused-ignore]
    if not desk:
        return True  # the input desktop is the secure one (lock screen, UAC): not ours
    ctypes.windll.user32.CloseDesktop(desk)  # type: ignore[attr-defined,unused-ignore]
    return False


def _screensaver_lock() -> int | None:
    desktop = r"Control Panel\Desktop"
    active = str(_reg_or_none("HKCU", desktop, "ScreenSaveActive") or "0")
    secure = str(_reg_or_none("HKCU", desktop, "ScreenSaverIsSecure") or "0")
    timeout = int(str(_reg_or_none("HKCU", desktop, "ScreenSaveTimeOut") or "0"))
    return timeout if active == "1" and secure == "1" and timeout > 0 else None


def _inactivity() -> int | None:
    v = _reg_or_none("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "InactivityTimeoutSecs")
    return int(v) if v else None


def _active_hours() -> tuple[int, int] | None:
    key = r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"
    start, end = _reg_or_none("HKLM", key, "ActiveHoursStart"), _reg_or_none("HKLM", key, "ActiveHoursEnd")
    return (int(start), int(end)) if start is not None and end is not None else None


def _reboot_pending() -> bool:
    import winreg

    key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired"
    try:
        winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key).Close()
    except FileNotFoundError:
        return False
    return True


def _windows(window_title: str) -> tuple[bool, bool, bool | None]:
    """(Discord in front, Discord open and not minimised, game minimised or None when no game window)."""
    from umabot.device.steam.window import Win32Api

    api = Win32Api()
    front_hwnd = api.get_foreground()
    front = open_ = False
    game_min: bool | None = None
    for hwnd in api.enum_windows():
        try:
            if not api.is_visible(hwnd):
                continue
            exe = api.process_exe(hwnd).lower()
            if exe in DISCORD_EXES:
                front = front or hwnd == front_hwnd
                open_ = open_ or not api.is_iconic(hwnd)
            elif api.window_text(hwnd).casefold() == window_title.casefold():
                game_min = api.is_iconic(hwnd)
        except Exception:  # pywintypes.error: the window went away while we looked
            continue
    return front, open_, game_min


def _disk_free(runs_dir: Path) -> int:
    p = runs_dir
    while not p.exists() and p.parent != p:
        p = p.parent
    return shutil.disk_usage(p).free


def probe(
    runs_dir: Path, window_title: str = "Umamusume", read: Callable[[str], object] | None = None
) -> HygieneStatus:
    """Read everything once. `read(name)` replaces every reading (tests); a reading that raises is None."""
    if sys.platform != "win32" and read is None:
        return HygieneStatus(disk_free_bytes=_safe(lambda: _disk_free(runs_dir)), runs_bytes=dir_bytes(runs_dir))
    readers: dict[str, Callable[[], object]] = {
        "locked": _locked,
        "sleep": lambda: _powercfg("SUB_SLEEP", "STANDBYIDLE"),
        "hibernate": lambda: _powercfg("SUB_SLEEP", "HIBERNATEIDLE"),
        "lock_on_wake": lambda: _powercfg("SUB_NONE", "CONSOLELOCK"),
        "screensaver": _screensaver_lock,
        "inactivity": _inactivity,
        "active_hours": _active_hours,
        "reboot": _reboot_pending,
        "disk": lambda: _disk_free(runs_dir),
        "runs": lambda: dir_bytes(runs_dir),
        "windows": lambda: _windows(window_title),
    }
    got: dict[str, Any] = {}
    for name, fn in readers.items():
        got[name] = _safe((lambda n=name: read(n)) if read is not None else fn)  # type: ignore[misc]
    windows = got["windows"] if isinstance(got["windows"], tuple) else (None, None, None)
    wake = got["lock_on_wake"]
    return HygieneStatus(
        locked=got["locked"] if isinstance(got["locked"], bool) else None,
        sleep_after_s=got["sleep"] if isinstance(got["sleep"], int) else None,
        hibernate_after_s=got["hibernate"] if isinstance(got["hibernate"], int) else None,
        lock_on_wake=bool(wake) if isinstance(wake, int) else None,
        screensaver_lock_s=got["screensaver"] if isinstance(got["screensaver"], int) else None,
        inactivity_lock_s=got["inactivity"] if isinstance(got["inactivity"], int) else None,
        active_hours=got["active_hours"] if isinstance(got["active_hours"], tuple) else None,
        reboot_pending=got["reboot"] if isinstance(got["reboot"], bool) else None,
        disk_free_bytes=got["disk"] if isinstance(got["disk"], int) else None,
        runs_bytes=got["runs"] if isinstance(got["runs"], int) else None,
        discord_front=windows[0],
        discord_open=windows[1],
        game_minimised=windows[2],
    )


def _safe(fn: Callable[[], Any]) -> Any:
    try:
        return fn()
    except Exception:  # a reading that fails is unknown, never a stop
        return None
