"""Capture the game's client area as a 1920x1080 reference-frame BGR image.

Primary method: PrintWindow with PW_RENDERFULLCONTENT, which copies the game's own
pixels even when another window (e.g. the Claude app) overlaps it. Fallback: a
screen grab of the client rect (only correct when nothing covers the game).
"""
from __future__ import annotations

import ctypes

import cv2
import numpy as np

from umabot.platform.geometry import REF_H, REF_W

_PW_CLIENTONLY_RENDERFULLCONTENT = 0x1 | 0x2


def printwindow_grab(window) -> np.ndarray:
    import win32gui
    import win32ui

    hwnd = window.hwnd
    w, h = window.api.client_size(hwnd)
    hdc = win32gui.GetDC(hwnd)
    mfc = win32ui.CreateDCFromHandle(hdc)
    sdc = mfc.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    try:
        bmp.CreateCompatibleBitmap(mfc, w, h)
        sdc.SelectObject(bmp)
        ctypes.windll.user32.PrintWindow(hwnd, sdc.GetSafeHdc(), _PW_CLIENTONLY_RENDERFULLCONTENT)
        arr = np.frombuffer(bmp.GetBitmapBits(True), np.uint8).reshape(h, w, 4)
        return np.ascontiguousarray(arr[:, :, :3])
    finally:
        win32gui.DeleteObject(bmp.GetHandle())
        sdc.DeleteDC()
        mfc.DeleteDC()
        win32gui.ReleaseDC(hwnd, hdc)


class MssGrabber:
    def __init__(self) -> None:
        import mss

        self._sct = mss.MSS() if hasattr(mss, "MSS") else mss.mss()

    def __call__(self, window) -> np.ndarray:
        r = window.client_rect()
        shot = self._sct.grab({"left": r.left, "top": r.top, "width": r.width, "height": r.height})
        return np.ascontiguousarray(np.asarray(shot)[:, :, :3])  # BGRA -> BGR


_DEFAULT = object()


class Capturer:
    def __init__(self, window, grab=None, fallback=_DEFAULT):
        self.window = window
        self.grab = grab or printwindow_grab
        self.fallback = MssGrabber() if fallback is _DEFAULT else fallback

    def frame(self) -> np.ndarray:
        img = self.grab(self.window)
        if self.fallback is not None and img.max() == 0:
            img = self.fallback(self.window)
        if img.shape[1] != REF_W or img.shape[0] != REF_H:
            interp = cv2.INTER_AREA if img.shape[1] > REF_W else cv2.INTER_LINEAR
            img = cv2.resize(img, (REF_W, REF_H), interpolation=interp)
        return img
