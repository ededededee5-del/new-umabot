"""Frames saved when the bot is unsure or stops (prompt §13): `<run>/anomalies/<HHMMSS-mmm>-<kind>.png`.

Saving never raises: a frame that can't be written is reported as None and the bot carries on with what it was doing
(pausing, recovering). At most `max_files` frames per run, so a recovery loop can't fill the disk.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import cv2

from umabot.device.port import Frame

_UNSAFE = re.compile(r"[^A-Za-z0-9_-]+")


def save_anomaly(
    run_dir: Path,
    frame: Frame,
    kind: str,
    max_files: int = 500,
    now: Callable[[], datetime] = datetime.now,
) -> Path | None:
    """Write the frame as a PNG; None once the run has `max_files` anomaly frames or the write failed."""
    folder = Path(run_dir) / "anomalies"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if sum(1 for _ in folder.glob("*.png")) >= max_files:
            return None
        t = now()
        stem = f"{t:%H%M%S}-{t.microsecond // 1000:03d}-{_UNSAFE.sub('_', kind).strip('_') or 'frame'}"
        path = folder / f"{stem}.png"
        n = 2
        while path.exists():
            path = folder / f"{stem}-{n}.png"
            n += 1
        ok, buf = cv2.imencode(".png", frame.image)
        if not ok:
            return None
        path.write_bytes(buf.tobytes())  # not cv2.imwrite: it fails silently on some Windows paths
        return path
    except OSError:
        return None
