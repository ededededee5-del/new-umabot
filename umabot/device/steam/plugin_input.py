"""Taps through Umabot's own Hachimi plugin instead of the mouse (docs/research/umabot-speedups/12-click-plugin.md).

The plugin (plugins/umabot_input) listens on 127.0.0.1 and taps a point through Unity's UI event system, so no cursor
moves and the game needn't be in front. This module is the bot's side:

- `PluginLink`: finds the plugin through its info file (port + token, written at game start), connects, authenticates
  by pinging, and sends line-delimited JSON requests.
- `PluginTapper`: the same `click / drag / press` interface as `SendInputMouse`. A click runs the non-mouse checks
  (stop and pause keys, dry run), then sends one `tap`. The cursor checks (failsafe corner, owner moved the mouse)
  and the game-in-front check do not apply: no cursor is moved. Escape (`press`) and drags stay on the real mouse and
  keyboard backend, which keeps all its own checks. When the plugin can't be reached, a click falls back to that
  mouse if the config allows it, else raises `GameUnavailable`.

All decisions stay in the bot: the carat guard in `Actor` runs before any of this, exactly as for the mouse.
"""

from __future__ import annotations

import contextlib
import json
import os
import random
import socket
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from umabot.core.config import InputConfig
from umabot.device.port import GameUnavailable, StopRequested

EXPECTED_PLUGIN_API = 3  # Hachimi Edge 0.33.1's plugin API; the plugin refuses to run on any other
MAX_REPLY_BYTES = 65536
HOST = "127.0.0.1"  # never read from the info file: the token only ever goes to this machine


REF_W, REF_H = 1920, 1080  # the reference client size the game area is measured in


class PluginUnavailable(Exception):
    """No usable plugin: no info file, nothing listening, wrong token, a failed ping, a dropped connection."""


class PluginRefused(Exception):
    """The plugin answered, but with ok=false (outside the screen, no main thread, ...)."""


def default_info_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "umabot" / "input_plugin.json"


def read_info(path: Path) -> dict[str, Any]:
    """The plugin's info file, validated. `PluginUnavailable` when it is missing or unusable."""
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise PluginUnavailable(f"no plugin info file at {path} (is the game running with umabot_input.dll?)") from e
    except (OSError, ValueError) as e:
        raise PluginUnavailable(f"can't read the plugin info file {path}: {e}") from e
    port, token, pid = (info.get("port"), info.get("token"), info.get("pid")) if isinstance(info, dict) else (0, 0, 0)
    if not (isinstance(port, int) and 0 < port < 65536 and isinstance(token, str) and token and isinstance(pid, int)):
        raise PluginUnavailable(f"the plugin info file {path} is not valid")
    return dict(info)


class Connection(Protocol):
    def sendall(self, data: bytes, /) -> None: ...
    def recv(self, bufsize: int, /) -> bytes: ...
    def close(self) -> None: ...


def tcp_connect(port: int, timeout_s: float) -> Connection:
    s = socket.create_connection((HOST, port), timeout=timeout_s)
    s.settimeout(timeout_s)
    return s


class PluginLink:
    """One authenticated connection to the plugin. Requests are never retried on their own: a tap that may have been
    sent is not sent twice."""

    def __init__(
        self,
        info_path: Path | None = None,
        timeout_s: float = 5.0,
        connect: Callable[[int, float], Connection] = tcp_connect,
    ) -> None:
        self.info_path = info_path or default_info_path()
        self.timeout_s = timeout_s
        self._connect = connect
        self._conn: Connection | None = None
        self._buf = b""
        self._token = ""
        self._next_id = 0
        self.screen: tuple[int, int] | None = None  # the game's Unity screen size, from the last ping or tap

    @property
    def connected(self) -> bool:
        return self._conn is not None

    def open(self) -> dict[str, Any]:
        """Connect and ping. Returns the ping reply; raises `PluginUnavailable` if anything about it is off."""
        self.close()
        info = read_info(self.info_path)
        self._token = info["token"]
        try:
            self._conn = self._connect(info["port"], self.timeout_s)
        except OSError as e:
            raise PluginUnavailable(f"nothing is listening on {HOST}:{info['port']} ({e})") from e
        try:
            reply = self.request("ping")
        except PluginRefused as e:
            self.close()
            raise PluginUnavailable(f"the plugin's ping failed: {e}") from e
        problems = []
        if reply.get("plugin") != "umabot_input":
            problems.append(f"not umabot_input ({reply.get('plugin')!r})")
        if reply.get("plugin_api") != EXPECTED_PLUGIN_API:
            problems.append(f"plugin API {reply.get('plugin_api')!r}, wanted {EXPECTED_PLUGIN_API}")
        if reply.get("pid") != info["pid"]:
            problems.append("the info file is from another game process")
        if self.screen is None:
            problems.append("no screen size in the ping")
        if problems:
            self.close()
            raise PluginUnavailable("the plugin's ping was not right: " + "; ".join(problems))
        return reply

    def close(self) -> None:
        if self._conn is not None:
            with contextlib.suppress(OSError):
                self._conn.close()
        self._conn = None
        self._buf = b""

    def _read_line(self) -> bytes:
        assert self._conn is not None
        while b"\n" not in self._buf:
            if len(self._buf) > MAX_REPLY_BYTES:
                raise PluginUnavailable("the plugin's reply was too long")
            chunk = self._conn.recv(4096)
            if not chunk:
                raise PluginUnavailable("the plugin closed the connection (wrong token, or the game quit)")
            self._buf += chunk
        line, _, self._buf = self._buf.partition(b"\n")
        return line

    def request(self, cmd: str, **fields: Any) -> dict[str, Any]:
        """Send one command and return its reply. `PluginUnavailable` = the link broke (closed; call `open` again);
        `PluginRefused` = the plugin said no."""
        if self._conn is None:
            raise PluginUnavailable("not connected to the plugin")
        assert self._conn is not None
        self._next_id += 1
        payload = {"token": self._token, "cmd": cmd, "id": self._next_id, **fields}
        try:
            self._conn.sendall(json.dumps(payload).encode("utf-8") + b"\n")
            raw = self._read_line()
        except (OSError, PluginUnavailable) as e:
            self.close()
            if isinstance(e, PluginUnavailable):
                raise
            raise PluginUnavailable(f"lost the plugin connection: {e}") from e
        try:
            reply = json.loads(raw)
        except ValueError as e:
            self.close()
            raise PluginUnavailable("the plugin sent something that isn't JSON") from e
        if not isinstance(reply, dict) or reply.get("id") != self._next_id:
            self.close()
            raise PluginUnavailable("the plugin's reply did not match the request")
        if not reply.get("ok"):
            raise PluginRefused(str(reply.get("error", "refused")))
        screen = reply.get("screen")
        if (
            isinstance(screen, list)
            and len(screen) == 2
            and all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in screen)
        ):
            self.screen = (screen[0], screen[1])
        return reply


class ClientWindow(Protocol):
    def client_rect(self) -> Any: ...  # a Rect: left, top, width, height in screen pixels


class StopChecks(Protocol):
    def check(self) -> None: ...


class ScreenMouse(Protocol):
    def click(self, screen_xy: tuple[int, int], label: str) -> None: ...
    def drag(self, start_xy: tuple[int, int], end_xy: tuple[int, int], label: str) -> None: ...
    def press(self, key: str, label: str) -> None: ...


class PluginTapper:
    def __init__(
        self,
        window: ClientWindow,
        input_cfg: InputConfig,
        controls: StopChecks,
        link: PluginLink,
        mouse: ScreenMouse | None = None,
        fallback_to_mouse: bool = True,
        rng: random.Random | None = None,
        sleep: Callable[[float], None] = time.sleep,
        log: Callable[[str], None] = print,
    ) -> None:
        self.window = window
        self.input_cfg = input_cfg
        self.controls = controls
        self.link = link
        self.mouse = mouse  # the real mouse/keyboard: Escape, drags and (if allowed) the fallback for taps
        self.fallback_to_mouse = fallback_to_mouse
        self.rng = rng or random.Random()
        self.sleep = sleep
        self.log = log
        self._gate: Callable[[], bool] | None = None  # False = drop the tap (e.g. the app switched to dry run)
        self.taps: list[tuple[tuple[int, int], str, str]] = []  # (screen xy, label, what the plugin hit)

    @property
    def gate(self) -> Callable[[], bool] | None:
        return self._gate

    @gate.setter
    def gate(self, fn: Callable[[], bool] | None) -> None:
        self._gate = fn
        if self.mouse is not None and hasattr(self.mouse, "gate"):
            self.mouse.gate = fn

    def reset_owner_reference(self) -> None:
        reset = getattr(self.mouse, "reset_owner_reference", None)
        if reset is not None:
            reset()

    def _to_game_pixels(self, x: int, y: int) -> tuple[float, float] | None:
        """Screen pixels to the plugin's client pixels (origin top-left; the plugin flips y with Unity's Screen
        height). On Steam the UI is a 1440x1920 surface drawn into the window's game area (live 2026-11-14, mapped
        by hit-testing the gift, Career and footer buttons), so the point goes through that area onto the surface.
        None: the point is outside the game area (the side panel), which the plugin can't reach."""
        r = self.window.client_rect()
        cx, cy = x - r.left, y - r.top
        if not (0 <= cx < r.width and 0 <= cy < r.height):
            raise StopRequested(f"the tap point {x},{y} is outside the game window")
        rx, ry = cx * REF_W / r.width, cy * REF_H / r.height  # reference 1920x1080 client pixels
        ax, ay, aw, ah = self.input_cfg.plugin_game_area
        if not (ax <= rx < ax + aw and ay <= ry < ay + ah):
            return None
        uw, uh = self.input_cfg.plugin_ui_size
        ux, from_top = (rx - ax) * uw / aw, (ry - ay) * uh / ah
        sh = (self.link.screen or (REF_W, REF_H))[1]
        return ux, sh - (uh - from_top)  # the plugin computes uy = sh - y

    def click(self, screen_xy: tuple[int, int], label: str) -> None:
        self.controls.check()
        x, y = screen_xy
        if self._gate is not None and not self._gate():
            self.log(f"tap {label} dropped: switched to dry run")
            return
        try:
            if not self.link.connected:
                self.link.open()
            game = self._to_game_pixels(x, y)
            if game is None:
                if self.fallback_to_mouse and self.mouse is not None:
                    self.log(f"{label} at {x},{y} is outside the game area (side panel): clicking with the mouse")
                    self.mouse.click(screen_xy, label)
                    return
                raise GameUnavailable(f"the tap {label!r} at {x},{y} is outside the plugin's game area")
            gx, gy = game
            reply = self.link.request("tap", x=round(gx, 1), y=round(gy, 1))
        except (PluginUnavailable, PluginRefused) as e:
            self._unavailable(e, screen_xy, label)
            return
        hit = reply.get("path") or reply.get("hit")
        what = hit if hit else "nothing under point"
        pressed = f" (pressed {reply['pressed']})" if reply.get("pressed") else ""
        self.log(f"tap {label} at {x},{y} -> {what}{pressed}")
        self.taps.append(((x, y), label, str(what)))
        self.sleep(self.rng.uniform(self.input_cfg.min_delay_s, self.input_cfg.max_delay_s))

    def _unavailable(self, err: Exception, screen_xy: tuple[int, int], label: str) -> None:
        if isinstance(err, PluginRefused):
            # The plugin is there and said no (point outside the screen, main thread stalled): the tap was not made.
            # The mouse is not a substitute for a refusal.
            raise GameUnavailable(f"the plugin refused the tap {label!r}: {err}") from err
        if self.fallback_to_mouse and self.mouse is not None:
            self.log(f"plugin not available ({err}); clicking {label} with the mouse instead")
            self.mouse.click(screen_xy, label)
            return
        raise GameUnavailable(f"the input plugin is not available ({err}) and the mouse fallback is off") from err

    def drag(self, start_xy: tuple[int, int], end_xy: tuple[int, int], label: str) -> None:
        """The plugin has no drag: scrolling uses the real mouse (and its checks)."""
        if self.mouse is None:
            raise GameUnavailable("dragging needs the mouse backend, which is not set up")
        self.mouse.drag(start_xy, end_xy, label)

    def press(self, key: str, label: str) -> None:
        """Escape stays on the keyboard path."""
        if self.mouse is None:
            raise GameUnavailable("pressing a key needs the keyboard backend, which is not set up")
        self.mouse.press(key, label)


def make_tapper(
    window: ClientWindow,
    input_cfg: InputConfig,
    controls: StopChecks,
    mouse: ScreenMouse,
    log: Callable[[str], None] = print,
    link: PluginLink | None = None,
) -> ScreenMouse:
    """The input for `input.backend: plugin`: a connected `PluginTapper`, or `mouse` itself when the plugin isn't
    reachable and falling back is allowed (checked once, here; later failures fall back per tap)."""
    link = link or PluginLink(input_cfg.plugin_info_path, input_cfg.plugin_timeout_s)
    try:
        link.open()
    except PluginUnavailable as e:
        if input_cfg.plugin_fallback_to_mouse:
            log(f"input plugin not available ({e}); using the mouse")
            return mouse
        raise GameUnavailable(f"the input plugin is not available ({e}) and the mouse fallback is off") from e
    log(f"input plugin connected (screen {link.screen})")
    return PluginTapper(
        window, input_cfg, controls, link, mouse=mouse, fallback_to_mouse=input_cfg.plugin_fallback_to_mouse, log=log
    )
