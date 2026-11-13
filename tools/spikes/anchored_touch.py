"""Throwaway spike (restart M1, Task 9): does the game accept synthetic touch input (InjectSyntheticPointerInput,
MaaFramework's "AnchoredTouch") without moving the mouse cursor, in front and behind another window?

Not imported by the bot. Taps only the side panel's Log and Menu tabs (harmless, reversible).
Usage: .venv/Scripts/python tools/spikes/anchored_touch.py [--covered]
"""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))

from umabot.core.config import load_config
from umabot.device.steam.capture import Capturer, PrintWindowSource, WgcSource
from umabot.device.steam.window import GameWindow

PT_TOUCH = 2
POINTER_FEEDBACK_NONE = 3
F_DOWN = 0x2 | 0x4 | 0x10000  # INRANGE | INCONTACT | DOWN
F_UP = 0x40000  # UP

LOG_TAB, MENU_TAB = (1838, 75), (1838, 1000)  # Jukebox and Menu tabs (the only active ones on Home)
LOG_BOX, MENU_BOX = (1765, 10, 150, 135), (1765, 935, 150, 135)


class POINTER_INFO(ctypes.Structure):
    _fields_ = [
        ("pointerType", ctypes.c_uint32),
        ("pointerId", ctypes.c_uint32),
        ("frameId", ctypes.c_uint32),
        ("pointerFlags", ctypes.c_uint32),
        ("sourceDevice", wintypes.HANDLE),
        ("hwndTarget", wintypes.HWND),
        ("ptPixelLocation", wintypes.POINT),
        ("ptHimetricLocation", wintypes.POINT),
        ("ptPixelLocationRaw", wintypes.POINT),
        ("ptHimetricLocationRaw", wintypes.POINT),
        ("dwTime", wintypes.DWORD),
        ("historyCount", ctypes.c_uint32),
        ("InputData", ctypes.c_int32),
        ("dwKeyStates", wintypes.DWORD),
        ("PerformanceCount", ctypes.c_uint64),
        ("ButtonChangeType", ctypes.c_int),
    ]


class POINTER_TOUCH_INFO(ctypes.Structure):
    _fields_ = [
        ("pointerInfo", POINTER_INFO),
        ("touchFlags", ctypes.c_uint32),
        ("touchMask", ctypes.c_uint32),
        ("rcContact", wintypes.RECT),
        ("rcContactRaw", wintypes.RECT),
        ("orientation", ctypes.c_uint32),
        ("pressure", ctypes.c_uint32),
    ]


class POINTER_TYPE_INFO(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("touchInfo", POINTER_TOUCH_INFO), ("_pad", ctypes.c_byte * 256)]

    _anonymous_ = ("u",)
    _fields_ = [("type", ctypes.c_uint32), ("u", _U)]


user32 = ctypes.windll.user32
user32.CreateSyntheticPointerDevice.restype = wintypes.HANDLE
user32.InjectSyntheticPointerInput.argtypes = [wintypes.HANDLE, ctypes.POINTER(POINTER_TYPE_INFO), ctypes.c_uint32]


def touch(device: int, x: int, y: int, flags: int) -> bool:
    info = POINTER_TYPE_INFO(type=PT_TOUCH)
    t = info.touchInfo
    t.pointerInfo.pointerType = PT_TOUCH
    t.pointerInfo.pointerId = 0
    t.pointerInfo.pointerFlags = flags
    t.pointerInfo.ptPixelLocation = wintypes.POINT(x, y)
    t.touchMask = 0x1 | 0x4  # CONTACTAREA | PRESSURE
    t.rcContact = wintypes.RECT(x - 2, y - 2, x + 2, y + 2)
    t.pressure = 512
    return bool(user32.InjectSyntheticPointerInput(device, ctypes.byref(info), 1))


def tap(device: int, x: int, y: int) -> bool:
    ok = touch(device, x, y, F_DOWN)
    time.sleep(0.06)
    return touch(device, x, y, F_UP) and ok


def greenness(img: np.ndarray, box: tuple[int, int, int, int]) -> float:
    x, y, w, h = box
    region = img[y : y + h, x : x + w].astype(float)
    return float((region[:, :, 1] - region[:, :, 2]).mean())  # green minus red (BGR)


def cursor() -> tuple[int, int]:
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def main() -> None:
    covered = "--covered" in sys.argv
    cfg = load_config()
    w = GameWindow.find(cfg.game)
    assert w is not None, "start the game"
    if not covered:
        print("game in front:", w.focus(settle_s=0.3))
    wgc = WgcSource(w)
    cap = Capturer(w, wgc, PrintWindowSource(w), cfg.capture, log=lambda s: None)
    time.sleep(0.5)
    device = user32.CreateSyntheticPointerDevice(PT_TOUCH, 1, POINTER_FEEDBACK_NONE)
    assert device, f"CreateSyntheticPointerDevice failed ({ctypes.GetLastError()})"
    landed, injected, cursor_moved = 0, 0, 0
    try:
        for i in range(20):
            target, box = (LOG_TAB, LOG_BOX) if i % 2 == 0 else (MENU_TAB, MENU_BOX)
            before = cursor()
            injected += tap(device, *target)
            time.sleep(0.8)
            cursor_moved += cursor() != before
            g = greenness(cap.frame().image, box)
            landed += g > 20
            print(
                f"tap {i + 1:2d} {'Juke' if i % 2 == 0 else 'Menu'}: green {g:6.1f} -> {'landed' if g > 20 else 'MISSED'}"
            )
    finally:
        user32.DestroySyntheticPointerDevice(device)
        wgc.close()
    print(
        f"mode={'covered' if covered else 'front'} injected={injected}/20 landed={landed}/20 cursor_moved={cursor_moved}"
    )


if __name__ == "__main__":
    main()
