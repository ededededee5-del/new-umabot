# Regression (overnight review 2026-11-26): a plugin request that was SENT and then timed out (or the reply broke) may
# still run in the game: the plugin runs the tap on the game's main thread (mainthread.rs: up to 4 s to start, the
# press, 90 ms, then the release as a second job with its own 4 s; a vtap adds up to 3 s of virtual-mouse wait), and
# nothing there cancels a started tap when the bot's socket gives up after plugin_timeout_s (5 s). Falling back to the
# real mouse then makes two inputs for one decision, the second on whatever screen the first one opened, never seen by
# the Actor's carat check. Only a request that never reached the plugin (not connected, connect refused, the send
# itself failed: the plugin only runs complete "\n"-terminated lines, server.rs read_line) may fall back.
from __future__ import annotations

import json
import socket
import types
from pathlib import Path
from typing import Any

import pytest

from umabot.core.config import InputConfig
from umabot.core.geometry import Rect
from umabot.device.steam import plugin_input
from umabot.device.steam.plugin_input import PluginLink, PluginTapper

TOKEN = "t" * 64
PID = 4242
NO_DELAY = InputConfig(jitter_px=0, min_delay_s=0.0, max_delay_s=0.0, focus_settle_s=0.0)


class StallingConn:
    """A plugin connection that answers ping, and for `stall` commands takes the request (it reached the plugin,
    which will act on it) but never answers in time: recv times out, like a busy main thread past 5 s."""

    def __init__(self, delivered: list[dict[str, Any]], stall: set[str], fail_send: bool = False) -> None:
        self.delivered, self.stall, self.fail_send = delivered, stall, fail_send
        self.out = b""

    def sendall(self, data: bytes) -> None:
        req = json.loads(data)
        if self.fail_send and req["cmd"] != "ping":
            raise ConnectionResetError("reset before the request went out")
        self.delivered.append(req)
        if req["cmd"] == "ping":
            reply = {
                "ok": True,
                "id": req["id"],
                "plugin": "umabot_input",
                "plugin_api": 3,
                "pid": PID,
                "screen": [1920, 1080],
                "vmouse": req.get("vmouse", False),
            }
            self.out += json.dumps(reply).encode() + b"\n"
        elif req["cmd"] not in self.stall:
            self.out += (
                json.dumps(
                    {"ok": True, "id": req["id"], "consumed": True, "via": "key", "scrolled": True, "hit": "Btn"}
                ).encode()
                + b"\n"
            )

    def recv(self, n: int) -> bytes:
        if not self.out:
            raise TimeoutError("timed out")  # socket.timeout is TimeoutError (an OSError) since Python 3.10
        chunk, self.out = self.out[:n], self.out[n:]
        return chunk

    def close(self) -> None:
        pass


class Window:
    def client_rect(self) -> Rect:
        return Rect(left=100, top=50, width=1920, height=1080)

    def is_hung(self) -> bool:
        return False


class NoKeys:
    def check(self) -> None:
        pass


class Mouse:
    def __init__(self) -> None:
        self.inputs: list[tuple[str, Any]] = []

    def click(self, xy: tuple[int, int], label: str) -> None:
        self.inputs.append(("click", xy))

    def drag(self, a: tuple[int, int], b: tuple[int, int], label: str) -> None:
        self.inputs.append(("drag", (a, b)))

    def press(self, key: str, label: str) -> None:
        self.inputs.append(("press", key))


@pytest.fixture
def fast_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    # PluginLink.call waits up to 30 s (wall clock) for a restarted game after a broken request. Jump the clock so the
    # test doesn't: the behaviour under test is what happens after that wait, not the wait.
    t = [0.0]

    def monotonic() -> float:
        t[0] += 31.0
        return t[0]

    monkeypatch.setattr(plugin_input, "time", types.SimpleNamespace(monotonic=monotonic, sleep=lambda s: None))


def make(tmp_path: Path, stall: set[str], fail_send: bool = False) -> tuple[PluginTapper, list[dict[str, Any]], Mouse]:
    info = tmp_path / "input_plugin.json"
    info.write_text(json.dumps({"port": 5555, "token": TOKEN, "pid": PID}), encoding="utf-8")
    delivered: list[dict[str, Any]] = []
    link = PluginLink(info, timeout_s=5.0, connect=lambda port, t: StallingConn(delivered, stall, fail_send))
    link.open()
    mouse = Mouse()
    tapper = PluginTapper(
        Window(),
        NO_DELAY,
        NoKeys(),
        link,
        mouse=mouse,
        fallback_to_mouse=True,
        sleep=lambda s: None,
        log=lambda s: None,
    )
    return tapper, delivered, mouse


def attempt(fn: Any) -> BaseException | None:
    """Run one input; the exception it raised (the fix picks which), or None."""
    try:
        fn()
    except Exception as e:
        return e
    return None


def sent(delivered: list[dict[str, Any]], cmd: str) -> int:
    return sum(1 for r in delivered if r["cmd"] == cmd)


@pytest.mark.usefixtures("fast_clock")
def test_a_tap_that_reached_the_plugin_and_timed_out_is_not_clicked_again_with_the_mouse(tmp_path: Path) -> None:
    t, delivered, mouse = make(tmp_path, stall={"tap"})
    raised = attempt(lambda: t.click((500, 500), "choose_2"))
    assert sent(delivered, "tap") == 1  # the plugin has the tap: it may still land
    assert mouse.inputs == [], "a tap the plugin may still run was clicked a second time with the real mouse"
    assert raised is not None, "the caller must be told the input may not have happened (re-read, never guess)"


@pytest.mark.usefixtures("fast_clock")
def test_a_scroll_that_reached_the_plugin_and_timed_out_is_not_dragged_again_with_the_mouse(tmp_path: Path) -> None:
    t, delivered, mouse = make(tmp_path, stall={"scroll"})
    raised = attempt(lambda: t.drag((500, 700), (500, 400), "skills"))
    assert sent(delivered, "scroll") == 1
    assert mouse.inputs == [], "a scroll the plugin may still run was dragged a second time with the real mouse"
    assert raised is not None, "the caller must be told the input may not have happened (re-read, never guess)"


@pytest.mark.usefixtures("fast_clock")
def test_a_back_that_reached_the_plugin_and_timed_out_is_not_pressed_again_on_the_keyboard(tmp_path: Path) -> None:
    t, delivered, mouse = make(tmp_path, stall={"back"})
    raised = attempt(lambda: t.press("escape", "cancel"))
    assert sent(delivered, "back") == 1
    assert mouse.inputs == [], "a back the plugin may still run was pressed a second time on the keyboard"
    assert raised is not None, "the caller must be told the input may not have happened (re-read, never guess)"


# ---- controls: a request that never reached the plugin still falls back (must stay green before and after the fix)


@pytest.mark.usefixtures("fast_clock")
def test_a_tap_whose_send_failed_still_falls_back_to_the_mouse(tmp_path: Path) -> None:
    t, delivered, mouse = make(tmp_path, stall=set(), fail_send=True)
    t.click((500, 500), "choose_2")
    assert sent(delivered, "tap") == 0
    assert mouse.inputs == [("click", (500, 500))]


def test_socket_timeout_is_an_oserror_so_request_turns_it_into_plugin_unavailable() -> None:
    # The mechanism: PluginLink.request catches OSError around sendall + _read_line as one block.
    assert issubclass(socket.timeout, OSError)
