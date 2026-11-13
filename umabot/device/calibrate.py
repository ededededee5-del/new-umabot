"""Find the game's area inside a captured client image (letterbox/pillarbox bars are near-black)."""

from __future__ import annotations

import numpy as np

from umabot.core.geometry import Rect, Viewport

# Mean grey level (0..255) above which a row or column counts as game content. Black bars are ~0.
CONTENT_LEVEL = 8.0
# Allowed relative difference between the found area's aspect ratio and the game's.
ASPECT_TOLERANCE = 0.01
# The game must fill at least this share of the client in each direction.
MIN_FILL = 0.5


class CalibrationError(Exception):
    """The frame doesn't show the game, so no viewport can be trusted."""


def detect_viewport(frame: np.ndarray, client: Rect, aspect: float = 16 / 9) -> Viewport:
    h, w = frame.shape[:2]
    if (w, h) != (client.width, client.height):
        raise CalibrationError(f"frame is {w}x{h} but the client area is {client.width}x{client.height}")
    grey = frame.mean(axis=2) if frame.ndim == 3 else frame.astype(float)
    rows = np.flatnonzero(grey.mean(axis=1) > CONTENT_LEVEL)
    cols = np.flatnonzero(grey.mean(axis=0) > CONTENT_LEVEL)
    if rows.size == 0 or cols.size == 0:
        raise CalibrationError("the frame is blank (no game content)")
    top, bottom = int(rows[0]), int(rows[-1]) + 1
    left, right = int(cols[0]), int(cols[-1]) + 1
    gw, gh = right - left, bottom - top
    if abs((gw / gh) / aspect - 1.0) > ASPECT_TOLERANCE:
        raise CalibrationError(f"content area {gw}x{gh} isn't the game's {aspect:.3f} aspect ratio")
    if gw < MIN_FILL * w or gh < MIN_FILL * h:
        raise CalibrationError(f"content area {gw}x{gh} is too small for the {w}x{h} client")
    return Viewport(client=client, game=Rect(left=left, top=top, width=gw, height=gh))
