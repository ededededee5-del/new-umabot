# Regression (overnight review 2026-11-26): the pause key (F8) pressed while an input is on its way. The Actor checked
# a fresh frame for carats, then called the input backend; the backend's first line is `controls.check()`, which
# BLOCKS while paused and then RETURNS on resume, so the input decided before the pause is sent on whatever screen is
# up after it (the owner may have used the game meanwhile). That screen was never looked at, carat guard included.
# Safe behaviour: an input whose check had to wait for a resume is dropped, and the caller is told to look again.
# (Controls.check itself keeps blocking and returning: tests/device/steam/test_hotkeys.py pins that.)
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from umabot.core.config import InputConfig, SafetyConfig
from umabot.core.geometry import Rect
from umabot.device.steam.hotkeys import Controls
from umabot.device.steam.input import SendInputMouse
from umabot.device.steam.plugin_input import PluginLink, PluginTapper

NO_DELAY = InputConfig(jitter_px=0, min_delay_s=0.0, max_delay_s=0.0, focus_settle_s=0.0)
TOKEN, PID = "t" * 64, 4242


def paused_controls(log: list[str]) -> Controls:
    """Controls that are paused now; the first wait inside check() is the owner pressing F8 again (resume)."""
    c = Controls(key_state=lambda k: False, log=log.append)

    def sleep(s: float) -> None:
        log.append("owner resumes (the screen may have changed meanwhile)")
        c.paused = False

    c.sleep = sleep
    c.paused = True
    return c


def attempt(fn: Any) -> BaseException | None:
    try:
        fn()
    except Exception as e:
        return e
    return None


# ---- the plugin backend


class Conn:
    def __init__(self, sent: list[dict[str, Any]]) -> None:
        self.sent, self.out = sent, b""

    def sendall(self, data: bytes) -> None:
        req = json.loads(data)
        self.sent.append(req)
        reply: dict[str, Any] = {"ok": True, "id": req["id"], "screen": [1920, 1080]}
        if req["cmd"] == "ping":
            reply.update(plugin="umabot_input", plugin_api=3, pid=PID, vmouse=False)
        else:
            reply.update(hit="Btn", path="Root/Btn", consumed=True, via="key", scrolled=True)
        self.out += json.dumps(reply).encode() + b"\n"

    def recv(self, n: int) -> bytes:
        chunk, self.out = self.out[:n], self.out[n:]
        return chunk

    def close(self) -> None:
        pass


class Window:
    def client_rect(self) -> Rect:
        return Rect(left=100, top=50, width=1920, height=1080)

    def is_hung(self) -> bool:
        return False


def test_a_tap_held_by_the_pause_key_is_dropped_after_resume(tmp_path: Path) -> None:
    info = tmp_path / "input_plugin.json"
    info.write_text(json.dumps({"port": 5555, "token": TOKEN, "pid": PID}), encoding="utf-8")
    sent: list[dict[str, Any]] = []
    link = PluginLink(info, timeout_s=2.0, connect=lambda port, t: Conn(sent))
    link.open()
    log: list[str] = []
    t = PluginTapper(Window(), NO_DELAY, paused_controls(log), link, sleep=lambda s: None, log=log.append)
    raised = attempt(lambda: t.click((500, 500), "choose_2"))
    assert "owner resumes (the screen may have changed meanwhile)" in log  # the pause really held the tap
    assert [r for r in sent if r["cmd"] == "tap"] == [], "the tap decided before the pause was sent after the resume"
    assert raised is not None, "the caller must be told to look at the screen again"


# ---- the mouse backend (SendInputMouse._check_before_input, input.py:204)


class MouseWindow:
    def client_rect(self) -> object:
        return object()

    def focus(self, settle_s: float = 0.0) -> bool:
        return True

    def owns_point(self, x: int, y: int) -> bool:
        return True

    def is_foreground(self) -> bool:
        return True

    def foreground_owner(self) -> str:
        return "game"


class Sender:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []

    def now_ms(self) -> int:
        return 1000

    def last_input_ms(self) -> int:
        return 10**9

    def cursor_pos(self) -> tuple[int, int]:
        return (900, 500)

    def screen_size(self) -> tuple[int, int]:
        return (1920, 1080)

    def click(self, x: int, y: int) -> None:
        self.clicks.append((x, y))


def test_a_mouse_click_held_by_the_pause_key_is_dropped_after_resume() -> None:
    log: list[str] = []
    sender = Sender()
    m = SendInputMouse(
        MouseWindow(),
        SafetyConfig(),
        NO_DELAY,
        paused_controls(log),
        sender=sender,
        sleep=lambda s: None,
        log=log.append,
    )
    raised = attempt(lambda: m.click((555, 840), "training"))
    assert "owner resumes (the screen may have changed meanwhile)" in log
    assert sender.clicks == [], "the click decided before the pause was sent after the resume"
    assert raised is not None, "the caller must be told to look at the screen again"
