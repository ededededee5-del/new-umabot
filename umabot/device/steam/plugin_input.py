"""Taps through Umabot's own Hachimi plugin instead of the mouse (docs/research/umabot-speedups/12-click-plugin.md).

The plugin (plugins/umabot_input) listens on 127.0.0.1 and taps a point through Unity's UI event system, so no cursor
moves and the game needn't be in front. This module is the bot's side:

- `PluginLink`: finds the plugin through its info file (port + token, written at game start), connects, authenticates
  by pinging, and sends line-delimited JSON requests.
- `PluginTapper`: the same `click / drag / press` interface as `SendInputMouse`. A click runs the non-mouse checks
  (stop and pause keys, dry run), then sends one `tap`. The cursor checks (failsafe corner, owner moved the mouse)
  and the game-in-front check do not apply: no cursor is moved. Escape (`press`) is a `back` (the plugin makes the
  game's input polling see Escape for one frame) and a drag is a `scroll` (the plugin moves the list under the start
  point); both check the stop keys and dry run first. When the plugin can't be reached, or a back wasn't read or
  there is no list to scroll, they fall back to the real keyboard / mouse backend (which keeps all its own checks)
  if the config allows it. A click falls back to the mouse the same way, else raises `GameUnavailable`.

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
from umabot.device.port import GameHung, GameUnavailable, InputDropped, InputUncertain, StopRequested

EXPECTED_PLUGIN_API = 3  # Hachimi Edge 0.33.1's plugin API; the plugin refuses to run on any other
MAX_REPLY_BYTES = 65536
HOST = "127.0.0.1"  # never read from the info file: the token only ever goes to this machine


IDLE_REOPEN_S = 90.0  # reopen a link idle this long (the plugin drops idle connections at 120 s)
REF_W, REF_H = 1920, 1080  # the reference client size the game area is measured in


class PluginUnavailable(Exception):
    """No usable plugin: no info file, nothing listening, wrong token, a failed ping, a dropped connection."""


class PluginDelivered(PluginUnavailable):
    """The request went out whole (the plugin runs complete lines only: server.rs read_line) but no good reply came
    back: the plugin may still run it (mainthread.rs runs a started tap to its end). Never re-sent another way
    (overnight review 2026-11-26): the caller looks again instead (`InputUncertain`)."""


class PluginRefused(Exception):
    """The plugin answered, but with ok=false (outside the screen, no main thread, ...)."""


def local_appdata() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))


def _pid_alive(pid: int) -> bool:
    from umabot.supervisor.watchdog import pid_alive

    return pid_alive(pid)


def find_info_path(base: Path | None = None, alive: Callable[[int], bool] = _pid_alive) -> Path:
    """The info file of the game that is running now.

    A packaged app (the Claude desktop app is one) gives the processes it starts their own copy of %LOCALAPPDATA%
    (`Packages\\<app>\\LocalCache\\Local`), read before the real folder. So a game started from inside the app writes
    its info file there, and a game started through Steam writes the real one, which a bot inside the app can't see
    while the app's copy exists (11-20 soak: every tap went to the mouse on an 11-18 copy). This picks the file whose
    game process is alive; when none is, a stale app copy is renamed to `.stale` so the real file shows through.
    """
    base = base or local_appdata()
    main = base / "umabot" / "input_plugin.json"
    copies = sorted(base.glob("Packages/*/LocalCache/Local/umabot/input_plugin.json"))
    for path in [main, *copies]:
        with contextlib.suppress(PluginUnavailable):
            if alive(read_info(path)["pid"]):
                return path
    for path in copies:
        with contextlib.suppress(OSError):
            path.replace(path.with_name(path.name + ".stale"))
    return main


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
        self._info_path = info_path  # None: find the running game's file at each use (find_info_path)
        self.timeout_s = timeout_s
        self._connect = connect
        self._conn: Connection | None = None
        self._buf = b""
        self._token = ""
        self._next_id = 0
        self.screen: tuple[int, int] | None = None  # the game's Unity screen size, from the last ping or tap
        self.pid: int | None = None  # the game process the link was opened to
        self.vmouse = False  # from the last ping: the plugin can click through a virtual mouse (vtap)
        self._last_use = 0.0  # monotonic time of the last request on this link

    @property
    def info_path(self) -> Path:
        return self._info_path or find_info_path()

    @property
    def connected(self) -> bool:
        return self._conn is not None

    def open(self) -> dict[str, Any]:
        """Connect and ping. Returns the ping reply; raises `PluginUnavailable` if anything about it is off."""
        self.close()
        info = read_info(self.info_path)
        self._token = info["token"]
        self.pid = info["pid"]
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
        self.vmouse = bool(reply.get("vmouse"))  # the virtual mouse is installed (vtap)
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

    def call(
        self, cmd: str, wait_s: float = 30.0, sleep: Callable[[float], None] = time.sleep, **fields: Any
    ) -> dict[str, Any]:
        """`request`, opening the link first if needed. When the link breaks and the game has since been restarted
        (the info file names another process: live 2026-11-15, recovery restarted the game under the bot), reopen to
        the new process (waiting up to `wait_s` for its plugin) and send once more: the old process can't have
        received it. A break with the same process is raised, never retried (the command may have reached it)."""
        # The plugin closes a connection idle for 120 s (live 2026-11-15: a long recovery left the link idle and the
        # next tap hit a reset connection). Reopen first instead: nothing is sent twice.
        if self.connected and time.monotonic() - self._last_use > IDLE_REOPEN_S:
            self.close()
        if not self.connected:
            self.open()
        try:
            return self.request(cmd, **fields)
        except PluginDelivered:  # never re-sent, even to a restarted game: the old one may have run it first
            raise
        except PluginUnavailable as first:
            old = self.pid
            deadline = time.monotonic() + wait_s
            while True:
                try:
                    info = read_info(self.info_path)
                    if info["pid"] != old:
                        self.open()
                        return self.request(cmd, **fields)
                except PluginUnavailable:
                    pass
                if time.monotonic() >= deadline:
                    raise first
                sleep(1.0)

    def request(self, cmd: str, **fields: Any) -> dict[str, Any]:
        """Send one command and return its reply. `PluginUnavailable` = the link broke (closed; call `open` again);
        `PluginRefused` = the plugin said no."""
        if self._conn is None:
            raise PluginUnavailable("not connected to the plugin")
        assert self._conn is not None
        self._next_id += 1
        self._last_use = time.monotonic()
        payload = {"token": self._token, "cmd": cmd, "id": self._next_id, **fields}
        try:
            self._conn.sendall(json.dumps(payload).encode("utf-8") + b"\n")
        except OSError as e:  # not sent whole: the plugin never runs a partial line, so nothing happened
            self.close()
            raise PluginUnavailable(f"lost the plugin connection: {e}") from e
        try:
            raw = self._read_line()
        except (OSError, PluginUnavailable) as e:  # sent: the plugin may still run it
            self.close()
            raise PluginDelivered(f"{cmd} was sent but no reply came back: {e}") from e
        try:
            reply = json.loads(raw)
        except ValueError as e:
            self.close()
            raise PluginDelivered("the plugin sent something that isn't JSON") from e
        if not isinstance(reply, dict) or reply.get("id") != self._next_id:
            self.close()
            raise PluginDelivered("the plugin's reply did not match the request")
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
    def is_hung(self) -> bool: ...  # Windows' "(Not Responding)" (IsHungAppWindow)


class StopChecks(Protocol):
    def check(self) -> object: ...  # Controls.check returns whether it waited out a pause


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
        self.backs: list[tuple[str, str]] = []  # (label, "key" | "mouse"): backs the game read through the plugin
        self.scrolls: list[tuple[tuple[int, int], tuple[int, int], str, float]] = []  # (start, end, label, UI dy)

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
        if self.controls.check():  # waited out a pause: the screen may have changed since the decision
            raise InputDropped(f"{label!r} was decided before a pause: look again")
        x, y = screen_xy
        if self._gate is not None and not self._gate():
            self.log(f"tap {label} dropped: switched to dry run")
            return
        try:
            if not self.link.connected:
                self.link.open()
            game = self._to_game_pixels(x, y)
            if self.link.vmouse:
                # The virtual mouse (live 2026-11-15): the game's own input sees a press at the window point, so the
                # PC training tiles (which read the mouse themselves) and the side panel work like a real click.
                r = self.window.client_rect()
                sw, sh = self.link.screen or (REF_W, REF_H)
                wx, wy = (x - r.left) * sw / r.width, (y - r.top) * sh / r.height
                gx, gy = game if game is not None else (0.0, 0.0)
                reply = self.link.call("vtap", wx=round(wx, 1), wy=round(wy, 1), x=round(gx, 1), y=round(gy, 1))
                if not reply.get("tapped"):
                    raise GameUnavailable(f"the virtual click {label!r} was not picked up by the game: {reply}")
            elif game is None:
                if self.fallback_to_mouse and self.mouse is not None:
                    self.log(f"{label} at {x},{y} is outside the game area (side panel): clicking with the mouse")
                    self.mouse.click(screen_xy, label)
                    return
                raise GameUnavailable(f"the tap {label!r} at {x},{y} is outside the plugin's game area")
            else:
                gx, gy = game
                reply = self.link.call("tap", x=round(gx, 1), y=round(gy, 1))
        except PluginDelivered as e:
            raise InputUncertain(f"tap {label!r} may or may not have happened ({e}): look again") from e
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
        self._raise_if_hung(label, err)
        if self.fallback_to_mouse and self.mouse is not None:
            self.log(f"plugin not available ({err}); clicking {label} with the mouse instead")
            self.mouse.click(screen_xy, label)
            return
        raise GameUnavailable(f"the input plugin is not available ({err}) and the mouse fallback is off") from err

    def _can_fall_back(self) -> bool:
        return self.fallback_to_mouse and self.mouse is not None

    def drag(self, start_xy: tuple[int, int], end_xy: tuple[int, int], label: str) -> None:
        """A drag is a `scroll`: the plugin moves the content of the list under the start point by the drag's
        vertical distance (a finger moving up scrolls the list down). With no list there, no plugin, or a start
        point off the game area, it falls back to the real mouse drag when allowed, else `GameUnavailable`."""
        if self.controls.check():  # waited out a pause: the screen may have changed since the decision
            raise InputDropped(f"{label!r} was decided before a pause: look again")
        if self._gate is not None and not self._gate():
            self.log(f"scroll {label} dropped: switched to dry run")
            return
        try:
            if not self.link.connected:
                self.link.open()
            game = self._to_game_pixels(*start_xy)
            if game is None:
                self._drag_fallback(start_xy, end_xy, label, "the drag starts outside the game area (side panel)")
                return
            dy = self._drag_to_ui_dy(start_xy[1], end_xy[1])
            reply = self.link.call("scroll", x=round(game[0], 1), y=round(game[1], 1), dy=round(dy, 1))
        except PluginDelivered as e:
            raise InputUncertain(f"scroll {label!r} may or may not have happened ({e}): look again") from e
        except (PluginUnavailable, PluginRefused) as e:
            self._drag_fallback(start_xy, end_xy, label, f"plugin scroll failed: {e}")
            return
        if not reply.get("scrolled"):
            self._drag_fallback(start_xy, end_xy, label, str(reply.get("message") or "no ScrollRect under point"))
            return
        moved = f"{reply.get('before')} -> {reply.get('after')}"
        self.log(f"scroll {label} by {dy:.0f} UI px -> {reply.get('scroll_rect')} ({moved})")
        self.scrolls.append((start_xy, end_xy, label, dy))
        self.sleep(self.rng.uniform(self.input_cfg.min_delay_s, self.input_cfg.max_delay_s))

    def _drag_to_ui_dy(self, y0: int, y1: int) -> float:
        """A vertical screen distance (start y minus end y: an upward drag is positive) in UI-surface pixels, the
        same mapping as `_to_game_pixels` (window client -> 1920x1080 reference -> game area -> UI surface)."""
        r = self.window.client_rect()
        _, _, _, ah = self.input_cfg.plugin_game_area
        _, uh = self.input_cfg.plugin_ui_size
        return float((y0 - y1) * (REF_H / r.height) * (uh / ah))

    def _raise_if_hung(self, label: str, err: object) -> None:
        """The plugin went quiet because the game hung (live 2026-11-17 18:53): a mouse click on a frozen window does
        nothing (and met the parked cursor's failsafe corner). GameHung instead: recovery restarts the game."""
        if self.window.is_hung():
            raise GameHung(f"the game is not responding (the plugin: {err}); {label!r} was not clicked")

    def _drag_fallback(self, start_xy: tuple[int, int], end_xy: tuple[int, int], label: str, why: str) -> None:
        self._raise_if_hung(label, why)
        if self._can_fall_back():
            assert self.mouse is not None
            self.log(f"{why}; dragging {label} with the mouse instead")
            self.mouse.drag(start_xy, end_xy, label)
            return
        raise GameUnavailable(f"can't scroll {label!r} through the plugin ({why}) and the mouse fallback is off")

    def press(self, key: str, label: str) -> None:
        """Escape goes through the plugin's `back`: it makes the game's own input polling see Escape (or the right
        mouse button) for one frame, so no key reaches the keyboard and the game needn't be in front. If nothing
        consumed it, or the plugin is unavailable or refused, the keyboard presses Escape instead when allowed.
        Other keys always use the keyboard backend."""
        if key != "escape":
            if self.mouse is None:
                raise GameUnavailable("pressing a key needs the keyboard backend, which is not set up")
            self.mouse.press(key, label)
            return
        if self.controls.check():  # waited out a pause: the screen may have changed since the decision
            raise InputDropped(f"{label!r} was decided before a pause: look again")
        if self._gate is not None and not self._gate():
            self.log(f"key {key} ({label}) dropped: switched to dry run")
            return
        try:
            if not self.link.connected:
                self.link.open()
            reply = self.link.call("back")
        except PluginDelivered as e:
            raise InputUncertain(f"back {label!r} may or may not have happened ({e}): look again") from e
        except (PluginUnavailable, PluginRefused) as e:
            self._key_fallback(key, label, f"plugin back failed: {e}")
            return
        if not reply.get("consumed"):
            self._key_fallback(key, label, "the game did not read the back press")
            return
        self.log(f"back {label} via {reply.get('via')}")
        self.backs.append((label, str(reply.get("via"))))
        self.sleep(self.rng.uniform(self.input_cfg.min_delay_s, self.input_cfg.max_delay_s))

    def _key_fallback(self, key: str, label: str, why: str) -> None:
        if self._can_fall_back():
            assert self.mouse is not None
            self.log(f"{why}; pressing {key} ({label}) on the keyboard instead")
            self.mouse.press(key, label)
            return
        raise GameUnavailable(f"can't press {key} ({label}) via the plugin ({why}) and the keyboard fallback is off")


def make_tapper(
    window: ClientWindow,
    input_cfg: InputConfig,
    controls: StopChecks,
    mouse: ScreenMouse,
    log: Callable[[str], None] = print,
    link: PluginLink | None = None,
    start_wait_s: float = 60.0,
    sleep: Callable[[float], None] = time.sleep,
) -> ScreenMouse:
    """The input for `input.backend: plugin`: always a `PluginTapper`. The plugin may not be up yet (the game is
    still booting: live 2026-11-15, the whole run then went to the mouse and restarted the game): wait up to
    `start_wait_s` for it; if it still isn't there, each tap connects on demand and falls back per tap."""
    link = link or PluginLink(input_cfg.plugin_info_path, input_cfg.plugin_timeout_s)
    deadline = time.monotonic() + start_wait_s
    while True:
        try:
            link.open()
            log(f"input plugin connected (screen {link.screen})")
            break
        except PluginUnavailable as e:
            if time.monotonic() >= deadline:
                if not input_cfg.plugin_fallback_to_mouse:
                    msg = f"the input plugin is not available ({e}) and the mouse fallback is off"
                    raise GameUnavailable(msg) from e
                log(f"input plugin not available yet ({e}); taps connect on demand, falling back to the mouse per tap")
                break
            sleep(2.0)
    return PluginTapper(
        window, input_cfg, controls, link, mouse=mouse, fallback_to_mouse=input_cfg.plugin_fallback_to_mouse, log=log
    )
