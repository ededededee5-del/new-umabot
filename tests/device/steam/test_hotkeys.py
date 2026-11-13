# Ported from the first build (tests/platform/test_input_capture_hotkeys.py).
import time

import pytest

from umabot.device.port import StopRequested
from umabot.device.steam.hotkeys import Controls


def quiet() -> dict[str, object]:
    return {"sleep": lambda s: None, "log": lambda s: None}


def test_pause_toggle_and_stop() -> None:
    state = {"F8": False, "F9": False}
    c = Controls(key_state=lambda k: state[k], **quiet())  # type: ignore[arg-type]
    for down in (True, False):
        state["F8"] = down
        c.poll()
    assert c.paused
    for down in (True, False):
        state["F8"] = down
        c.poll()
    assert not c.paused
    state["F9"] = True
    with pytest.raises(StopRequested):
        c.check()
    assert c.stopped


def test_check_blocks_while_paused_until_resumed() -> None:
    seq = iter([True, False, False, False, True, False])
    c = Controls(key_state=lambda k: next(seq, False) if k == "F8" else False, **quiet())  # type: ignore[arg-type]
    c.poll()
    c.poll()
    assert c.paused
    c.check()
    assert not c.paused


def test_short_stop_tap_is_caught_by_listener() -> None:
    down_until = time.monotonic() + 0.15
    c = Controls(key_state=lambda k: k == "F9" and time.monotonic() < down_until, log=lambda s: None)
    c.start_listener(interval=0.02)
    try:
        time.sleep(0.4)
        with pytest.raises(StopRequested):
            c.check()
    finally:
        c.stop_listener()
