"""Needs the real game window: run with `-m live`."""

import time

import pytest

from umabot.core.config import load_config
from umabot.device.steam.capture import Capturer, PrintWindowSource, WgcSource
from umabot.device.steam.window import GameWindow


@pytest.mark.live
def test_wgc_fps_on_the_game() -> None:
    cfg = load_config()
    w = GameWindow.find(cfg.game)
    assert w is not None, "start the game first"
    wgc = WgcSource(w)
    try:
        cap = Capturer(w, wgc, PrintWindowSource(w), cfg.capture, log=lambda s: None)
        time.sleep(0.5)
        seen: set[float] = set()
        end = time.monotonic() + 5.0
        while time.monotonic() < end:
            seen.add(cap.frame().t)
            time.sleep(0.01)
        fps = len(seen) / 5.0
        print(f"WGC distinct frames per second: {fps:.1f}")
        assert fps >= cfg.capture.min_fps
    finally:
        wgc.close()
