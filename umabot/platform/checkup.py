"""The machine checkup (speed and rank roadmap S18): what on this PC slows the game's frames down, read-only.

It reads (never changes): mains or battery and Battery saver (GetSystemPowerStatus), the active power plan
(`powercfg /getactivescheme`), Game Mode (HKCU\\Software\\Microsoft\\GameBar AutoGameModeEnabled; missing = on, the
Windows 11 default), the game's process priority and its Hachimi Edge speed options (S16). Every reading that fails is None and is no finding: the checkup
never stops the bot. `umabot checkup` prints it; `umabot loop` logs the findings at its start.
"""

from __future__ import annotations

import ctypes
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Callable
from typing import Any, TypeVar

T = TypeVar("T")

PRIORITY = {
    0x40: "idle",
    0x4000: "below normal",
    0x20: "normal",
    0x8000: "above normal",
    0x80: "high",
    0x100: "realtime",
}


@dataclass(frozen=True)
class MachineStatus:
    on_battery: bool | None
    battery_saver: bool | None
    power_plan: str | None  # the plan's name as powercfg prints it
    game_mode: bool | None
    game_priority: str | None  # PRIORITY's names; None when the game isn't running
    hachimi: dict[str, Any] | None = None  # the game's hachimi/config.json (S16); None when it can't be read


def findings(s: MachineStatus) -> list[str]:
    """What to change, one line each (the owner changes it; the bot doesn't)."""
    out = []
    if s.on_battery:
        out.append("on battery: plug the PC in (Windows slows the CPU and GPU on battery)")
    if s.battery_saver:
        out.append("Battery saver is on: turn it off for runs")
    plan = (s.power_plan or "").lower()
    if "saver" in plan:
        out.append(f"power plan is {s.power_plan}: pick High performance (or Balanced) for runs")
    elif "balanced" in plan:
        out.append(f"power plan is {s.power_plan}: High performance or Ultimate performance may settle frames faster")
    if s.game_mode is False:
        out.append("Game Mode is off: turn it on (Settings > Gaming > Game Mode)")
    if s.game_priority in ("idle", "below normal"):
        out.append(f"the game runs at {s.game_priority} priority: set it back to normal")
    if s.hachimi is not None:  # S16: Hachimi Edge's speed options; each one is tried live alone (runbook)
        if s.hachimi.get("vsync_count") not in (None, -1, 0) and s.hachimi.get("target_fps") is not None:
            out.append("Hachimi: vsync_count is set, so target_fps has no effect (Hachimi docs)")
        if s.hachimi.get("target_fps") is None:  # missing or null: Hachimi leaves the frame rate alone
            out.append("Hachimi: target_fps not set (the game's own 30): 60 may settle frames sooner (runbook, S16)")
        if float(s.hachimi.get("ui_animation_scale", 1.0)) <= 1.0:
            out.append("Hachimi: ui_animation_scale is 1.0: a higher value speeds UI animations (runbook, S16)")
    return out


def read_hachimi(exe: Path) -> dict[str, Any] | None:
    """The Hachimi Edge config next to the game's exe (`<game folder>/hachimi/config.json`), or None."""
    path = Path(exe).parent / "hachimi" / "config.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _power() -> tuple[bool | None, bool | None]:
    class Status(ctypes.Structure):
        _fields_ = [
            ("ACLineStatus", ctypes.c_ubyte),
            ("BatteryFlag", ctypes.c_ubyte),
            ("BatteryLifePercent", ctypes.c_ubyte),
            ("SystemStatusFlag", ctypes.c_ubyte),
            ("BatteryLifeTime", ctypes.c_ulong),
            ("BatteryFullLifeTime", ctypes.c_ulong),
        ]

    st = Status()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
        return None, None
    battery = None if st.ACLineStatus == 255 else st.ACLineStatus == 0
    return battery, bool(st.SystemStatusFlag & 1)


def _plan() -> str | None:
    out = subprocess.run(
        ["powercfg", "/getactivescheme"], capture_output=True, text=True, timeout=10, check=False
    ).stdout
    if "(" in out and ")" in out:
        return out[out.rindex("(") + 1 : out.rindex(")")].strip() or None
    return None


def _game_mode() -> bool | None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar") as k:
            value, _ = winreg.QueryValueEx(k, "AutoGameModeEnabled")
            return bool(value)
    except FileNotFoundError:
        return True  # not set: on (the Windows 11 default)


def _game(window_title: str) -> tuple[str | None, Path | None]:
    """The game's priority class name and its exe path, from its window (None, None when it isn't running)."""
    import win32gui
    import win32process

    hwnd = win32gui.FindWindow(None, window_title)
    if not hwnd:
        return None, None
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None, None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = ctypes.c_ulong(len(buf))
        exe = Path(buf.value) if k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)) else None
        return PRIORITY.get(k32.GetPriorityClass(handle)), exe
    finally:
        k32.CloseHandle(handle)


def _safe(fn: Callable[..., T], *args: Any) -> T | None:
    try:
        return fn(*args)
    except Exception:  # noqa: BLE001 - a reading that fails is unknown, never a stop
        return None


def probe(window_title: str = "Umamusume") -> MachineStatus:
    if sys.platform != "win32":
        return MachineStatus(None, None, None, None, None)
    power = _safe(_power) or (None, None)
    priority, exe = _safe(_game, window_title) or (None, None)
    return MachineStatus(
        on_battery=power[0],
        battery_saver=power[1],
        power_plan=_safe(_plan),
        game_mode=_safe(_game_mode),
        game_priority=priority,
        hachimi=read_hachimi(exe) if exe is not None else None,
    )


def _own_class(new: int | None = None) -> int:
    """This process's priority class, after setting it to `new` when given (0 when Windows refuses)."""
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.GetPriorityClass.argtypes = [wintypes.HANDLE]
    k32.GetPriorityClass.restype = wintypes.DWORD
    k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.SetPriorityClass.restype = wintypes.BOOL
    me = k32.GetCurrentProcess()
    if new is not None and not k32.SetPriorityClass(me, new):
        return 0
    return int(k32.GetPriorityClass(me))


def raise_own_priority() -> str | None:
    """Set this (the bot's) process to above normal priority (the fix prompt's Windows tuning: the bot sets its own,
    it only reports the game's). Returns the new class name, or None when it couldn't; it never raises."""
    if sys.platform != "win32":
        return None
    try:
        return PRIORITY.get(_own_class(0x8000))  # ABOVE_NORMAL_PRIORITY_CLASS
    except Exception:  # noqa: BLE001 - a priority is never worth stopping the bot for
        return None
