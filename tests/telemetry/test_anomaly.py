"""Saved anomaly frames (plan M3 Task 7)."""

import re
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.telemetry.anomaly import save_anomaly

VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def frame(v: int = 90) -> Frame:
    img = np.full((54, 96, 3), v, np.uint8)
    img[:5, :5] = (0, 0, 255)
    return Frame(image=img, t=1.0, viewport=VP)


def test_saves_png_named_by_time_and_kind(tmp_path: Path) -> None:
    p = save_anomaly(tmp_path, frame(), "unknown")
    assert p is not None and p.parent == tmp_path / "anomalies"
    assert re.fullmatch(r"\d{6}-\d{3}-unknown\.png", p.name)
    back = cv2.imread(str(p))
    assert back is not None and np.array_equal(back, frame().image)


def test_name_uses_the_wall_clock(tmp_path: Path) -> None:
    p = save_anomaly(tmp_path, frame(), "carat", now=lambda: datetime(2026, 11, 13, 9, 5, 7, 42_000))
    assert p is not None and p.name == "090507-042-carat.png"


def test_same_moment_does_not_overwrite(tmp_path: Path) -> None:
    t = datetime(2026, 11, 13, 9, 5, 7, 42_000)
    a = save_anomaly(tmp_path, frame(10), "unknown", now=lambda: t)
    b = save_anomaly(tmp_path, frame(20), "unknown", now=lambda: t)
    assert a is not None and b is not None and a != b and a.exists() and b.exists()


def test_kind_is_made_safe_for_a_file_name(tmp_path: Path) -> None:
    p = save_anomaly(tmp_path, frame(), "dialog ../x:y")
    assert p is not None and p.parent == tmp_path / "anomalies" and "/" not in p.name and ":" not in p.name


def test_anomaly_cap(tmp_path: Path) -> None:
    saved = [save_anomaly(tmp_path, frame(i), "unknown", max_files=3) for i in range(5)]
    assert [p is not None for p in saved] == [True, True, True, False, False]
    assert len(list((tmp_path / "anomalies").glob("*.png"))) == 3


def test_write_failure_returns_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(self: Path, data: bytes) -> int:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_bytes", boom)
    assert save_anomaly(tmp_path, frame(), "unknown") is None


def test_a_kind_repeated_within_the_gap_is_not_saved_again(tmp_path: Path) -> None:
    # live 2026-11-16: no_target every 1.5 s for 20 minutes filled the run's 500 frames (721 MB)
    t = [datetime(2026, 11, 16, 10, 45, 0)]
    now = lambda: t[0]  # noqa: E731
    assert save_anomaly(tmp_path, frame(), "no_target", min_gap_s=30, now=now) is not None
    t[0] = datetime(2026, 11, 16, 10, 45, 10)
    assert save_anomaly(tmp_path, frame(), "no_target", min_gap_s=30, now=now) is None
    assert save_anomaly(tmp_path, frame(), "timeout", min_gap_s=30, now=now) is not None  # another kind: saved
    t[0] = datetime(2026, 11, 16, 10, 45, 31)
    assert save_anomaly(tmp_path, frame(), "no_target", min_gap_s=30, now=now) is not None
    assert save_anomaly(tmp_path, frame(), "pause", now=now) is not None  # no gap asked: always saved
