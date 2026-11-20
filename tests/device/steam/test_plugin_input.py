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
from umabot.device.port import GameHung, GameUnavailable, StopRequested
from umabot.device.steam.plugin_input import (
    PluginLink,
    PluginTapper,
    PluginUnavailable,
    find_info_path,
    make_tapper,
    read_info,
)

TOKEN = "t" * 64
NO_DELAY = InputConfig(jitter_px=0, min_delay_s=0.0, max_delay_s=0.0, focus_settle_s=0.0)


class FakePlugin:
    """Speaks the plugin's protocol on a real localhost socket."""

    def __init__(self, token: str = TOKEN, screen: tuple[int, int] = (1920, 1080), pid: int = 4242) -> None:
        self.token, self.screen, self.pid = token, screen, pid
        self.vmouse = False
        self.requests: list[dict[str, Any]] = []
        self.tap_reply: dict[str, Any] = {"hit": "Btn", "path": "Root/Btn", "pressed": "Btn"}
        self.fail_tap: str | None = None
        self.back_reply: dict[str, Any] = {"consumed": True, "via": "key"}
        self.fail_back: str | None = None
        self.scroll_reply: dict[str, Any] = {"scrolled": True, "scroll_rect": "Root/List", "before": 0.0, "after": 1.0}
        self.fail_scroll: str | None = None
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
                        reply.update(
                            plugin="umabot_input",
                            plugin_api=3,
                            pid=plugin.pid,
                            screen=list(plugin.screen),
                            vmouse=plugin.vmouse,
                        )
                    elif cmd == "hit":
                        reply.update(hit="Btn", path="Root/Btn", screen=list(plugin.screen))
                    elif cmd == "tap":
                        if plugin.fail_tap:
                            reply = {"ok": False, "error": plugin.fail_tap, "id": req.get("id")}
                        else:
                            reply.update(plugin.tap_reply, screen=list(plugin.screen))
                    elif cmd == "back":
                        if plugin.fail_back:
                            reply = {"ok": False, "error": plugin.fail_back, "id": req.get("id")}
                        else:
                            reply.update(plugin.back_reply)
                    elif cmd == "vtap":
                        reply.update(hit="Btn", path="Root/Btn", tapped=True, virtual=True)
                    elif cmd == "scroll":
                        if plugin.fail_scroll:
                            reply = {"ok": False, "error": plugin.fail_scroll, "id": req.get("id")}
                        else:
                            reply.update(plugin.scroll_reply, screen=list(plugin.screen))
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

    def sent(self, cmd: str) -> list[dict[str, Any]]:
        return [r for r in self.requests if r["cmd"] == cmd]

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
    def __init__(self, rect: Rect | None = None, hung: bool = False) -> None:
        self.rect = rect or Rect(left=100, top=50, width=1920, height=1080)
        self.hung = hung

    def client_rect(self) -> Rect:
        return self.rect

    def is_hung(self) -> bool:
        return self.hung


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


def _info(path: Path, pid: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"port": 17230, "token": TOKEN, "pid": pid}), encoding="utf-8")
    return path


def _shadow(base: Path) -> Path:
    return base / "Packages" / "Claude_x" / "LocalCache" / "Local" / "umabot" / "input_plugin.json"


def test_the_info_file_of_the_running_game_is_used(tmp_path: Path) -> None:
    main = _info(tmp_path / "umabot" / "input_plugin.json", pid=7)
    shadow = _info(_shadow(tmp_path), pid=8)
    assert find_info_path(tmp_path, alive=lambda pid: pid == 7) == main
    assert shadow.exists()


def test_a_packaged_apps_copy_is_used_when_it_belongs_to_the_running_game(tmp_path: Path) -> None:
    # A game started from inside a packaged app (the Claude desktop app) writes its info file into that app's own
    # copy of %LOCALAPPDATA%; a bot outside the app only finds it there.
    _info(tmp_path / "umabot" / "input_plugin.json", pid=7)
    shadow = _info(_shadow(tmp_path), pid=8)
    assert find_info_path(tmp_path, alive=lambda pid: pid == 8) == shadow


def test_a_stale_packaged_copy_is_moved_aside_so_the_real_file_shows(tmp_path: Path) -> None:
    # Inside a packaged app the app's copy hides the real file: a game started through Steam wrote the real one, so
    # the bot only sees it once the stale copy (11-20 soak: pid of an earlier game) is out of the way.
    main = _info(tmp_path / "umabot" / "input_plugin.json", pid=7)
    shadow = _info(_shadow(tmp_path), pid=8)
    assert find_info_path(tmp_path, alive=lambda pid: False) == main
    assert not shadow.exists()
    assert shadow.with_name("input_plugin.json.stale").exists()
    assert main.exists()


def test_no_info_file_anywhere_gives_the_main_path(tmp_path: Path) -> None:
    assert find_info_path(tmp_path, alive=lambda pid: True) == tmp_path / "umabot" / "input_plugin.json"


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


def test_a_hung_game_is_not_clicked_with_the_mouse(plugin: FakePlugin, tmp_path: Path) -> None:
    # live 2026-11-17 18:53: the game hung, the plugin timed out, and the mouse fallback clicked a frozen window (and
    # met the parked cursor's failsafe corner). A hung game is GameHung: recovery restarts it instead.
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse, window=FakeWindow(hung=True))
    plugin.stop()
    t.link.close()
    with pytest.raises(GameHung, match="not responding"):
        t.click((500, 500), "choose_2")
    assert mouse.clicks == []


def test_a_responding_game_still_falls_back_to_the_mouse(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse)
    plugin.stop()
    t.link.close()
    t.click((500, 500), "choose_2")
    assert mouse.clicks == [((500, 500), "choose_2")]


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


# ---- back (Escape) goes through the plugin


def test_escape_is_a_back_through_the_plugin_and_the_keyboard_stays_untouched(
    plugin: FakePlugin, tmp_path: Path
) -> None:
    mouse, lines = FakeMouse(), []
    t = tapper(plugin, tmp_path, mouse=mouse, lines=lines)
    t.press("escape", "back")
    assert len(plugin.sent("back")) == 1 and mouse.presses == []
    assert t.backs == [("back", "key")]
    assert any("back" in ln and "via key" in ln for ln in lines)


def test_back_not_consumed_falls_back_to_the_keyboard(plugin: FakePlugin, tmp_path: Path) -> None:
    plugin.back_reply = {"consumed": False, "via": None}
    mouse, lines = FakeMouse(), []
    t = tapper(plugin, tmp_path, mouse=mouse, lines=lines)
    t.press("escape", "back")
    assert len(plugin.sent("back")) == 1 and mouse.presses == [("escape", "back")]
    assert any("keyboard instead" in ln for ln in lines)


def test_back_not_consumed_without_fallback_raises(plugin: FakePlugin, tmp_path: Path) -> None:
    plugin.back_reply = {"consumed": False, "via": None}
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse, fallback=False)
    with pytest.raises(GameUnavailable, match="fallback is off"):
        t.press("escape", "back")
    assert mouse.presses == []


def test_back_refused_falls_back_to_the_keyboard(plugin: FakePlugin, tmp_path: Path) -> None:
    plugin.fail_back = "back is unavailable: no Unity input hook could be installed"
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse)
    t.press("escape", "back")
    assert mouse.presses == [("escape", "back")]


def test_back_with_the_plugin_gone_falls_back_to_the_keyboard(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse)
    plugin.stop()
    t.link.close()
    t.press("escape", "back")
    assert mouse.presses == [("escape", "back")]


def test_back_with_the_plugin_gone_and_no_fallback_raises(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse, fallback=False)
    plugin.stop()
    t.link.close()
    with pytest.raises(GameUnavailable, match="fallback is off"):
        t.press("escape", "back")
    assert mouse.presses == []


def test_back_checks_the_stop_key_and_dry_run_first(plugin: FakePlugin, tmp_path: Path) -> None:
    keys, mouse, lines = NoKeys(), FakeMouse(), []
    t = tapper(plugin, tmp_path, mouse=mouse, keys=keys, lines=lines)
    keys.stop = True
    with pytest.raises(StopRequested):
        t.press("escape", "back")
    keys.stop = False
    t.gate = lambda: False
    t.press("escape", "back")
    assert plugin.sent("back") == [] and mouse.presses == []
    assert any("dry run" in ln for ln in lines)


def test_other_keys_use_the_keyboard_backend(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse = FakeMouse()
    tapper(plugin, tmp_path, mouse=mouse).press("space", "x")
    assert mouse.presses == [("space", "x")] and plugin.sent("back") == []


def test_press_of_another_key_without_a_keyboard_backend_is_unavailable(plugin: FakePlugin, tmp_path: Path) -> None:
    with pytest.raises(GameUnavailable):
        tapper(plugin, tmp_path, mouse=None).press("space", "x")


def test_an_unconsumed_back_without_a_keyboard_backend_raises(plugin: FakePlugin, tmp_path: Path) -> None:
    plugin.back_reply = {"consumed": False, "via": None}
    with pytest.raises(GameUnavailable):
        tapper(plugin, tmp_path, mouse=None).press("escape", "back")


# ---- drag is a scroll


def test_a_drag_up_is_a_positive_scroll_mapped_to_ui_pixels(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse, lines = FakeMouse(), []
    t = tapper(plugin, tmp_path, mouse=mouse, lines=lines)
    # client starts at (100, 50), 1920x1080 reference: the game area is 810x1080, the UI surface 1440x1920
    t.drag((100 + 500, 50 + 800), (100 + 500, 50 + 500), "skills")
    (req,) = plugin.sent("scroll")
    assert mouse.drags == []
    assert req["dy"] == pytest.approx(300 * 1920 / 1080, abs=0.1)  # 300 screen px up = 533 UI px, content moves up
    assert req["x"] == pytest.approx((500 - 148) * 1440 / 810, abs=0.1)
    assert any("skills" in ln and "Root/List" in ln for ln in lines)
    assert t.scrolls[0][3] == pytest.approx(300 * 1920 / 1080)


def test_a_drag_down_is_a_negative_scroll(plugin: FakePlugin, tmp_path: Path) -> None:
    t = tapper(plugin, tmp_path, mouse=FakeMouse())
    t.drag((400, 300), (400, 400), "up")
    assert plugin.sent("scroll")[0]["dy"] < 0


def test_the_scroll_mapping_follows_the_window_size(plugin: FakePlugin, tmp_path: Path) -> None:
    t = tapper(plugin, tmp_path, mouse=FakeMouse(), window=FakeWindow(Rect(left=0, top=0, width=960, height=540)))
    t.drag((300, 300), (300, 200), "half")  # 100 px in a half-size window = 200 reference px = 355.6 UI px
    assert plugin.sent("scroll")[0]["dy"] == pytest.approx(355.6, abs=0.1)


def test_no_scroll_rect_falls_back_to_the_mouse_drag(plugin: FakePlugin, tmp_path: Path) -> None:
    plugin.scroll_reply = {"scrolled": False, "message": "no ScrollRect under point"}
    mouse, lines = FakeMouse(), []
    t = tapper(plugin, tmp_path, mouse=mouse, lines=lines)
    t.drag((500, 700), (500, 300), "skills")
    assert mouse.drags == [((500, 700), (500, 300), "skills")]
    assert any("no ScrollRect" in ln and "mouse instead" in ln for ln in lines)


def test_no_scroll_rect_without_fallback_raises(plugin: FakePlugin, tmp_path: Path) -> None:
    plugin.scroll_reply = {"scrolled": False, "message": "no ScrollRect under point"}
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse, fallback=False)
    with pytest.raises(GameUnavailable, match="fallback is off"):
        t.drag((500, 700), (500, 300), "skills")
    assert mouse.drags == []


def test_a_refused_scroll_falls_back_to_the_mouse_drag(plugin: FakePlugin, tmp_path: Path) -> None:
    plugin.fail_scroll = "scrolling is not available: ScrollRect not found"
    mouse = FakeMouse()
    tapper(plugin, tmp_path, mouse=mouse).drag((500, 700), (500, 300), "skills")
    assert mouse.drags == [((500, 700), (500, 300), "skills")]


def test_a_drag_starting_on_the_side_panel_uses_the_mouse(plugin: FakePlugin, tmp_path: Path) -> None:
    mouse = FakeMouse()
    t = tapper(plugin, tmp_path, mouse=mouse)
    t.drag((100 + 1226, 50 + 600), (100 + 1226, 50 + 300), "log")
    assert plugin.sent("scroll") == [] and len(mouse.drags) == 1


def test_scroll_checks_the_stop_key_and_dry_run_first(plugin: FakePlugin, tmp_path: Path) -> None:
    keys, mouse, lines = NoKeys(), FakeMouse(), []
    t = tapper(plugin, tmp_path, mouse=mouse, keys=keys, lines=lines)
    keys.stop = True
    with pytest.raises(StopRequested):
        t.drag((500, 700), (500, 300), "skills")
    keys.stop = False
    t.gate = lambda: False
    t.drag((500, 700), (500, 300), "skills")
    assert plugin.sent("scroll") == [] and mouse.drags == []
    assert any("dry run" in ln for ln in lines)


def test_a_failed_scroll_without_a_mouse_backend_raises(plugin: FakePlugin, tmp_path: Path) -> None:
    plugin.scroll_reply = {"scrolled": False, "message": "no ScrollRect under point"}
    with pytest.raises(GameUnavailable):
        tapper(plugin, tmp_path, mouse=None).drag((500, 700), (500, 300), "skills")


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


def test_make_tapper_without_a_plugin_yet_taps_with_the_mouse_per_tap(tmp_path: Path) -> None:
    # live 2026-11-15: the game was still booting; the plugin may come up later, so the run isn't handed to the mouse
    cfg = InputConfig(backend="plugin", plugin_info_path=tmp_path / "missing.json")
    mouse = FakeMouse()
    got = make_tapper(FakeWindow(), cfg, NoKeys(), mouse, log=lambda s: None, start_wait_s=0, sleep=lambda s: None)
    assert isinstance(got, PluginTapper)
    got.click((500, 500), "x")
    assert mouse.clicks == [((500, 500), "x")]


def test_make_tapper_without_fallback_raises(tmp_path: Path) -> None:
    cfg = InputConfig(backend="plugin", plugin_info_path=tmp_path / "missing.json", plugin_fallback_to_mouse=False)
    with pytest.raises(GameUnavailable, match="fallback is off"):
        make_tapper(FakeWindow(), cfg, NoKeys(), FakeMouse(), log=lambda s: None, start_wait_s=0, sleep=lambda s: None)


def test_make_tapper_connects_when_the_plugin_is_there(plugin: FakePlugin, tmp_path: Path) -> None:
    cfg = InputConfig(backend="plugin", plugin_info_path=plugin.info_file(tmp_path / "i.json"))
    got = make_tapper(FakeWindow(), cfg, NoKeys(), FakeMouse(), log=lambda s: None)
    assert isinstance(got, PluginTapper)


# ---- config


def test_the_default_backend_is_the_mouse() -> None:
    cfg = UmabotConfig()
    assert cfg.input.backend == "mouse" and cfg.input.plugin_fallback_to_mouse is True
    assert cfg.safety.dry_run is True


def test_a_link_broken_by_a_game_restart_reconnects_to_the_new_process(tmp_path: Path) -> None:
    # live 2026-11-15: recovery restarted the game under the bot; the old connection died (10054)
    old = FakePlugin(pid=1)
    info = old.info_file(tmp_path / "input_plugin.json")
    link = PluginLink(info, timeout_s=2.0)
    link.open()
    old.stop()
    link._conn.close()  # type: ignore[union-attr]  # the old process is gone: its socket is dead
    new = FakePlugin(pid=2)
    new.info_file(info)
    try:
        reply = link.call("ping", sleep=lambda s: None, wait_s=2.0)
        assert reply.get("pid") == 2 and link.pid == 2
    finally:
        new.stop()


def test_a_broken_link_to_the_same_process_is_not_retried(tmp_path: Path) -> None:
    p = FakePlugin(pid=7)
    info = p.info_file(tmp_path / "input_plugin.json")
    link = PluginLink(info, timeout_s=2.0)
    link.open()
    p.stop()
    link._conn.close()  # type: ignore[union-attr]
    with pytest.raises(PluginUnavailable):
        link.call("tap", x=1.0, y=1.0, sleep=lambda s: None, wait_s=0.0)


def test_an_idle_link_is_reopened_before_a_command(plugin: FakePlugin, tmp_path: Path) -> None:
    # live 2026-11-15: the plugin drops connections idle for 120 s; reopen first so nothing is resent
    link = PluginLink(plugin.info_file(tmp_path / "i.json"), timeout_s=2.0)
    link.open()
    link._last_use -= 1000  # long idle
    pings = len(plugin.sent("ping"))
    link.call("hit", x=1.0, y=1.0)
    assert len(plugin.sent("ping")) == pings + 1 and len(plugin.sent("hit")) == 1


def test_with_the_virtual_mouse_a_tap_sends_window_coordinates(plugin: FakePlugin, tmp_path: Path) -> None:
    # live 2026-11-15: the PC training tiles read the mouse themselves; the virtual mouse clicks at the window point,
    # side panel included. The window client starts at (100, 50).
    plugin.vmouse = True
    t = tapper(plugin, tmp_path)
    t.click((100 + 712, 50 + 931), "training")
    t.click((100 + 1226, 50 + 240), "titles")  # the side panel: also through the virtual mouse
    got = [(r["wx"], r["wy"], round(r["x"]), round(r["y"])) for r in plugin.sent("vtap")]
    assert got == [(712.0, 931.0, 1003, 815), (1226.0, 240.0, 0, 0)] and plugin.taps() == []
