"""Capture the game's client area as a 1920x1080 reference-frame BGR image."""
from __future__ import annotations

import cv2
import numpy as np

from umabot.platform.geometry import REF_H, REF_W, Rect


class MssGrabber:
    def __init__(self) -> None:
        import mss

        self._sct = mss.MSS() if hasattr(mss, "MSS") else mss.mss()

    def __call__(self, rect: Rect) -> np.ndarray:
        shot = self._sct.grab({"left": rect.left, "top": rect.top, "width": rect.width, "height": rect.height})
        return np.ascontiguousarray(np.asarray(shot)[:, :, :3])  # BGRA -> BGR


class Capturer:
    def __init__(self, window, grab=None):
        self.window = window
        self.grab = grab or MssGrabber()

    def frame(self) -> np.ndarray:
        rect = self.window.client_rect()
        img = self.grab(rect)
        if img.shape[1] != REF_W or img.shape[0] != REF_H:
            interp = cv2.INTER_AREA if img.shape[1] > REF_W else cv2.INTER_LINEAR
            img = cv2.resize(img, (REF_W, REF_H), interpolation=interp)
        return img
