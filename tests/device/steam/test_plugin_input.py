# The plugin input backend against a fake local plugin server (the real one needs the game).
from __future__ import annotations

import json
import socketserver
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from umabot.core.config import InputConfig, UmabotConfig
from umabot.core.geometry import Rect
from umabot.device.port import GameUnavailable, StopRequested
from umabot.device.steam.plugin_input import (
    PluginLink,
    PluginTapper,
    PluginUnavailable,
    make_tapper,
    read_info,
)

TOKEN = "t" * 64
NO_DELAY = InputConfig(jitter_px=0, min_delay_s=0.0, max_delay_s=0.0, focus_settle_s=0.0)


class FakePlugin:
    """Speaks the plugin's protocol on a real localhost socket."""

    def __init__(self, token: str = TOKEN, screen: tuple[int, int] = (1920, 1080), pid: int = 4242) -> None:
        self.token, self.screen, self.pid = token, screen, pid
        self.requests: list[dict[str, Any]] = []
        self.tap_reply: dict[str, Any] = {"hit": "Btn", "path": "Root/Btn", "pressed": "Btn"}
        self.fail_tap: str | None = None
        self.hold_connections = False
        plugin = self

        class Handler(socketserver.StreamRequestHandler):
            def handle(self) -> None:
                for raw in self.rfile:
                    try:
                        req = json.loads(raw)
                    except ValueError:
                        return
                    if req.get("token") != plugin.token:
                        return  # like the real one: close, say nothing
                    plugin.requests.append(req)
                    cmd = req.get("cmd")
                    reply: dict[str, Any] = {"ok": True, "id": req.get("id")}
                    if cmd == "ping":
                        reply.update(plugin="umabot_input", plugin_api=3, pid=plugin.pid, screen=list(plugin.screen))
                    elif cmd == "hit":
                        reply.update(hit="Btn", path="Root/Btn", screen=list(plugin.screen))
                    elif cmd == "tap":
                        if plugin.fail_tap:
                            reply = {"ok": False, "error": plugin.fail_tap, "id": req.get("id")}
                        else:
                            reply.update(plugin.tap_reply, screen=list(plugin.screen))
                    else:
                        reply = {"ok": False, "error": "unknown command", "id": req.get("id")}
                    self.wfile.write(json.dumps(reply).encode() + b"\n")

        class Server(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

        self.server = Server(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def taps(self) -> list[dict[str, Any]]:
        return [r for r in self.requests if r["cmd"] == "tap"]

    def info_file(self, path: Path, pid: int | None = None) -> Path:
        path.write_text(json.dumps({"port": self.port, "token": self.token, "pid": pid or self.pid}), encoding="utf-8")
        return path

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def plugin() -> Iterator[FakePlugin]:
    p = FakePlugin()
    yield p
    p.stop()


class FakeWindow:
    def __init__(self, rect: Rect | None = None) -> None:
        self.rect = rect or Rect(left=100, top=50, width=1920, height=1080)

    def client_rect(self) -> Rect:
        return self.rect


class NoKeys:
    def __init__(self) -> None:
        self.stop = False

    def check(self) -> None:
        if self.stop:
            raise StopRequested("stop key")


class FakeMouse:
    def __init__(self) -> None:
        self.clicks: list[tuple[tuple[int, int], str]] = []
        self.drags: list[tuple[tuple[int, int], tuple[int, int], str]] = []
        self.presses: list[tuple[str, str]] = []
        self.gate = None

    def click(self, screen_xy: tuple[int, int], label: str) -> None:
        self.clicks.append((screen_xy, label))

    def drag(self, start_xy: tuple[int, int], end_xy: tuple[int, int], label: str) -> None:
        self.drags.append((start_xy, end_xy, label))

    def press(self, key: str, label: str) -> None:
        self.presses.append((key, label))


def tapper(
    plugin: FakePlugin,
    tmp_path: Path,
    mouse: FakeMouse | None = None,
    fallback: bool = True,
    keys: NoKeys | None = None,
    window: FakeWindow | None = None,
    lines: list[str] | None = None,
) -> PluginTapper:
    link = PluginLink(plugin.info_file(tmp_path / "input_plugin.json"), timeout_s=2.0)
    link.open()
    return PluginTapper(
        window or FakeWindow(),
        NO_DELAY,
        keys or NoKeys(),
        link,
        mouse=mouse,
        fallback_to_mouse=fallback,
        sleep=lambda s: None,
        log=lines.append if lines is not None else (lambda s: None),
    )


# ---- the link: info file, auth, ping


def test_ping_over_the_link(plugin: FakePlugin, tmp_path: Path) -> None:
    link = PluginLink(plugin.info_file(tmp_path / "i.json"), timeout_s=2.0)
    reply = link.open()
    assert reply["plugin"] == "umabot_input" and link.screen == (1920, 1080)
    assert plugin.requests[0]["token"] == TOKEN  # every request carries the token


def test_hit_does_not_tap(plugin: FakePlugin, tmp_path: Path) -> None:
    link = PluginLink(plugin.info_file(tmp_path / "i.json"), timeout_s=2.0)
    link.open()
    reply = link.request("hit", x=10, y=20)
    assert reply["path"] == "Root/Btn"
    assert plugin.taps() == []


def test_wrong_token_is_unavailable(plugin: FakePlugin, tmp_path: Path) -> None:
    path = tmp_path / "i.json"
    path.write_text(json.dumps({"port": plugin.port, "token": "wrong", "pid": plugin.pid}), encoding="utf-8")
    with pytest.raises(PluginUnavailable, match="closed the connection"):
        PluginLink(path, timeout_s=2.0).open()
    assert plugin.requests == []


def test_missing_or_bad_info_file_is_unavailable(tmp_path: Path) -> None:
    with pytest.raises(PluginUnavailable, match="no plugin info file"):
        read_info(tmp_path / "nope.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(PluginUnavailable):
        read_info(bad)
    bad.write_text(json.dumps({"port": 99999, "token": "x", "pid": 1}), encoding="utf-8")
    with pytest.raises(PluginUnavailable, match="not valid"):
        read_info(bad)


def test_stale_info_file_from_another_process_is_rejected(plugin: FakePlugin, tmp_path: Path) -> None:
    link = PluginLink(plugin.info_file(tmp_path / "i.json", pid=1), timeout_s=2.0)
    with pytest.raises(PluginUnavailable, match="another game process"):
        link.open()


def test_nothing_listening_is_unavailable(tmp_path: Path) -> None:
    dead = FakePlugin()
    path = dead.info_file(tmp_path / "i.json")
    dead.stop()
    with pytest.raises(PluginUnavailable, match="listening"):
        PluginLink(path, timeout_s=1.0).open()


# ---- taps


def test_tap_maps_the_game_area_onto_the_ui_surface_and_logs_the_object(plugin: FakePlugin, tmp_path: Path) -> None:
    # live 2026-11-14 (Steam, 1920x1080 client): the gift icon at client (799, 767) is UI (1157, 524) in the
    # plugin's client pixels; the Career button at (712, 931) is (1003, 815). The window client starts at (100, 50).
    lines: list[str] = []
    t = tapper(plugin, tmp_path, lines=lines)
    t.click((100 + 799, 50 + 767), "gift")
    t.click((100 + 712, 50 + 931), "training")
    got = [(round(r["x"]), round(r["y"])) for r in plugin.taps()]
    assert got == [(1157, 524), (1003, 815)]
    assert any("training" in ln and "Root/Btn" in ln for ln in lines)


def test_a_point_on_the_side_panel_goes_to_the_mouse(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse, lines = FakeMouse(), []
    t = tapper(plugin, tmp_path, mouse=mouse, lines=lines)
    t.click((100 + 1226, 50 + 240), "titles")  # the Menu panel on the right is outside the UI surface
    assert plugin.taps() == [] and mouse.clicks == [((1326, 290), "titles")]


def test_tap_with_nothing_under_the_point_is_logged_and_not_retried_with_the_mouse(
    plugin: FakePlugin, tmp_path: Path
) -> None:
    plugin.tap_reply = {"hit": None, "tapped": False, "message": "nothing under point"}
    mouse, lines = FakeMouse(), []
    t = tapper(plugin, tmp_path, mouse=mouse, lines=lines)
    t.click((500, 500), "advance")
    assert mouse.clicks == [] and len(plugin.taps()) == 1
    assert any("nothing under point" in ln for ln in lines)


def test_tap_outside_the_game_window_stops(plugin: FakePlugin, tmp_path: Path) -> None:
    t = tapper(plugin, tmp_path)
    with pytest.raises(StopRequested, match="outside the game window"):
        t.click((50, 50), "x")
    assert plugin.taps() == []


def test_refused_tap_raises_and_does_not_fall_back_to_the_mouse(plugin: FakePlugin, tmp_path: Path) -> None:
    plugin.fail_tap = "the game's main thread did not pick the job up"
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse)
    with pytest.raises(GameUnavailable, match="main thread"):
        t.click((500, 500), "x")
    assert mouse.clicks == []


# ---- the checks that still apply


def test_stop_key_sends_nothing(plugin: FakePlugin, tmp_path: Path) -> None:
    keys = NoKeys()
    t = tapper(plugin, tmp_path, keys=keys)
    keys.stop = True
    with pytest.raises(StopRequested):
        t.click((500, 500), "x")
    assert plugin.taps() == []


def test_dry_run_gate_sends_nothing(plugin: FakePlugin, tmp_path: Path) -> None:
    lines: list[str] = []
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse, lines=lines)
    t.gate = lambda: False
    t.click((500, 500), "x")
    assert plugin.taps() == [] and mouse.clicks == []
    assert mouse.gate is not None and not mouse.gate()  # the mouse is gated too
    assert any("dry run" in ln for ln in lines)


# ---- Escape and drags stay on the mouse/keyboard backend


def test_escape_and_drag_go_to_the_real_input(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse)
    t.press("escape", "back")
    t.drag((1, 2), (3, 4), "scroll")
    assert mouse.presses == [("escape", "back")] and mouse.drags == [((1, 2), (3, 4), "scroll")]
    assert plugin.taps() == []


def test_press_without_a_keyboard_backend_is_unavailable(plugin: FakePlugin, tmp_path: Path) -> None:
    with pytest.raises(GameUnavailable):
        tapper(plugin, tmp_path, mouse=None).press("escape", "back")


# ---- fallback


def test_plugin_going_away_falls_back_to_the_mouse(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse, lines = FakeMouse(), []
    t = tapper(plugin, tmp_path, mouse=mouse, lines=lines)
    plugin.stop()
    t.link.close()
    t.click((500, 500), "x")
    assert mouse.clicks == [((500, 500), "x")]
    assert any("mouse instead" in ln for ln in lines)


def test_plugin_going_away_without_fallback_raises(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse, fallback=False)
    plugin.stop()
    t.link.close()
    with pytest.raises(GameUnavailable, match="fallback is off"):
        t.click((500, 500), "x")
    assert mouse.clicks == []


def test_make_tapper_falls_back_to_the_mouse_when_there_is_no_plugin(tmp_path: Path) -> None:
    cfg = InputConfig(backend="plugin", plugin_info_path=tmp_path / "missing.json")
    mouse = FakeMouse()
    got = make_tapper(FakeWindow(), cfg, NoKeys(), mouse, log=lambda s: None)
    assert got is mouse


def test_make_tapper_without_fallback_raises(tmp_path: Path) -> None:
    cfg = InputConfig(backend="plugin", plugin_info_path=tmp_path / "missing.json", plugin_fallback_to_mouse=False)
    with pytest.raises(GameUnavailable, match="fallback is off"):
        make_tapper(FakeWindow(), cfg, NoKeys(), FakeMouse(), log=lambda s: None)


def test_make_tapper_connects_when_the_plugin_is_there(plugin: FakePlugin, tmp_path: Path) -> None:
    cfg = InputConfig(backend="plugin", plugin_info_path=plugin.info_file(tmp_path / "i.json"))
    got = make_tapper(FakeWindow(), cfg, NoKeys(), FakeMouse(), log=lambda s: None)
    assert isinstance(got, PluginTapper)


# ---- config


def test_the_default_backend_is_the_mouse() -> None:
    cfg = UmabotConfig()
    assert cfg.input.backend == "mouse" and cfg.input.plugin_fallback_to_mouse is True
    assert cfg.safety.dry_run is True
