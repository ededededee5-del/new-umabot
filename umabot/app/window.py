"""Opens the Umabot desktop window (pywebview / WebView2) and wires it to the bot."""
from __future__ import annotations

import sys
from pathlib import Path

from umabot.app import assets
from umabot.app.api import ROOT, AppApi
from umabot.app.loop_bridge import LoopBridge
from umabot.app.profiles import get_profile
from umabot.app.settings_store import SettingsStore
from umabot.platform.geometry import REF_W, Rect

WEB_INDEX = Path(__file__).resolve().parent / "web" / "index.html"
SIDE_PANEL_REF_X = 1000  # the game's side panel starts here in the 1920-wide reference frame; the bot clicks left of 960


# small enough to sit over a windowed game's side panel (619 px at a 1291 px client); the sidebar collapses below this
MIN_W, MIN_H = 560, 440


def side_panel_rect(game_client: Rect, scale: float = 1.0) -> Rect:
    """The game's side panel in the app window's logical pixels (pywebview multiplies move/resize by the DPI scale)."""
    offset = round(SIDE_PANEL_REF_X * game_client.width / REF_W)
    s = scale if scale > 0 else 1.0
    return Rect(round((game_client.left + offset) / s), round(game_client.top / s),
                round((game_client.width - offset) / s), round(game_client.height / s))


EDGES = frozenset({"n", "s", "e", "w", "ne", "nw", "se", "sw"})


def resize_rect(edge: str, start: Rect, dx: int, dy: int, min_w: int, min_h: int) -> Rect:
    """The window after dragging `edge` ("n", "se", ...) by (dx, dy) from `start`. A drag past the minimum size stops
    there, with the opposite side where it was."""
    if edge not in EDGES:
        return start
    left, top, right, bottom = start.left, start.top, start.left + start.width, start.top + start.height
    if "w" in edge:
        left = min(left + dx, right - min_w)
    if "e" in edge:
        right = max(right + dx, left + min_w)
    if "n" in edge:
        top = min(top + dy, bottom - min_h)
    if "s" in edge:
        bottom = max(bottom + dy, top + min_h)
    return Rect(left, top, right - left, bottom - top)


def sane_geometry(geo: dict | None, screen: Rect, min_w: int = MIN_W, min_h: int = MIN_H) -> dict | None:
    """A saved window position that is on the screen, or None (minimised windows report -32000)."""
    if not geo or any(not isinstance(geo.get(k), int) for k in ("x", "y", "w", "h")):
        return None
    if geo["x"] <= -30000 or geo["y"] <= -30000:
        return None
    w = max(min_w, min(geo["w"], screen.width))
    h = max(min_h, min(geo["h"], screen.height))
    x = max(screen.left, min(geo["x"], screen.left + screen.width - w))
    y = max(screen.top, min(geo["y"], screen.top + screen.height - h))
    return {"x": x, "y": y, "w": w, "h": h}


def _virtual_screen() -> Rect:
    import ctypes

    u = ctypes.windll.user32
    return Rect(u.GetSystemMetrics(76), u.GetSystemMetrics(77), u.GetSystemMetrics(78), u.GetSystemMetrics(79))


def _dpi_scale(win) -> float:
    import ctypes

    h = _hwnd(win)
    try:
        return ctypes.windll.user32.GetDpiForWindow(h) / 96.0 if h else 1.0
    except Exception:  # noqa: BLE001 - placement falls back to 100 %
        return 1.0


class _NotFoundRunner:
    def __init__(self, log):
        self.log = log

    def run(self, max_steps=None):
        self.log("Umamusume window not found. Start the game first.")
        return "game_not_found"


def _make_runner(log, controls, mouse):
    from umabot.config import load_settings
    from umabot.platform.capture import Capturer
    from umabot.platform.window import GameWindow
    from umabot.runner import Runner
    from umabot.vision.ocr import Ocr
    from umabot.vision.templates import TemplateLibrary

    w = GameWindow.find()
    if w is None:
        return _NotFoundRunner(log)
    return Runner(Capturer(w, log=log), TemplateLibrary(ROOT / "assets" / "templates"), Ocr(), mouse, controls,
                  load_settings(), log=log)


def _make_controls():
    from umabot.config import Settings, load_settings
    from umabot.platform.hotkeys import Controls

    try:
        s = load_settings()
    except (OSError, ValueError, TypeError):
        s = Settings()
    return Controls(s.pause_key, s.stop_key)


def _make_live_mouse(controls):
    from umabot.config import load_settings
    from umabot.platform.input import Mouse
    from umabot.platform.window import GameWindow

    w = GameWindow.find()
    return None if w is None else Mouse(w, load_settings(), controls)


class DesktopApi(AppApi):
    """AppApi plus the window buttons and the side-panel placement."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._win = None
        self._normal_geometry = None

    def attach(self, win) -> None:
        self._win = win

    def window_minimize(self) -> None:
        self._win and self._win.minimize()

    def window_toggle_maximize(self) -> None:
        if not self._win:
            return
        if getattr(self, "_maximized", False):
            self._win.restore()
            self._maximized = False
        else:
            self._win.maximize()
            self._maximized = True

    def window_resize_begin(self) -> bool:
        """A drag on one of the page's resize edges starts: remember where the window is (physical pixels)."""
        hwnd = _hwnd(self._win) if self._win else None
        if not hwnd or getattr(self, "_maximized", False):
            self._resize_start = None
            return False
        import ctypes
        from ctypes import wintypes

        r = wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
        self._resize_start = (Rect(r.left, r.top, r.right - r.left, r.bottom - r.top), _dpi_scale(self._win))
        return True

    def window_resize_to(self, edge: str, dx: float, dy: float) -> None:
        """The drag moved (dx, dy) page pixels from where it started. The frameless window has no edges of its own
        (pywebview sets FormBorderStyle None), so the page draws them and this sizes the window."""
        start = getattr(self, "_resize_start", None)
        hwnd = _hwnd(self._win) if self._win else None
        if not start or not hwnd:
            return
        rect, scale = start
        r = resize_rect(str(edge), rect, round(float(dx) * scale), round(float(dy) * scale),
                        round(MIN_W * scale), round(MIN_H * scale))
        import ctypes
        from ctypes import wintypes

        set_pos = ctypes.windll.user32.SetWindowPos
        set_pos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                            ctypes.c_uint]
        SWP_NOZORDER, SWP_NOACTIVATE, SWP_ASYNCWINDOWPOS = 0x4, 0x10, 0x4000  # async: see set_on_top
        set_pos(hwnd, None, r.left, r.top, r.width, r.height, SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS)

    def window_close(self) -> None:
        self._win and self._win.destroy()

    # --- Settings > Appearance / Window -----------------------------------
    def set_opacity(self, percent: int) -> None:
        hwnd = _hwnd(self._win) if self._win else None
        if not hwnd:
            return
        import ctypes

        u = ctypes.windll.user32
        GWL_EXSTYLE, WS_EX_LAYERED, LWA_ALPHA = -20, 0x80000, 0x2
        style = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        set_style, alpha = opacity_plan(percent, bool(style & WS_EX_LAYERED))
        if set_style:
            u.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED)
        if alpha is not None:
            u.SetLayeredWindowAttributes(hwnd, 0, alpha, LWA_ALPHA)

    def set_on_top(self, on: bool) -> None:
        """Win32 SetWindowPos: pywebview's on_top sets WinForms TopMost from this (non-UI) thread, which doesn't
        take."""
        if not self._win:
            return
        hwnd = _hwnd(self._win)
        if hwnd:
            import ctypes
            from ctypes import wintypes

            set_pos = ctypes.windll.user32.SetWindowPos
            set_pos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_uint]
            HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
            # ASYNCWINDOWPOS posts the change to the window's own thread: a plain SetWindowPos from this API thread
            # waits on the UI thread, which can be waiting on this call (the app froze at start, 2026-11-18)
            SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_ASYNCWINDOWPOS = 0x1, 0x2, 0x10, 0x4000
            set_pos(hwnd, HWND_TOPMOST if on else HWND_NOTOPMOST, 0, 0, 0, 0,
                    SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS)

    def set_start_with_windows(self, on: bool) -> dict:
        """Only when the owner flips the toggle: write or delete HKCU Run "Umabot" (no admin rights needed)."""
        import sys
        import winreg

        pythonw = Path(sys.executable).with_name("pythonw.exe")
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
                if on:
                    cmd = run_key_command(str(pythonw if pythonw.exists() else sys.executable), ROOT)
                    winreg.SetValueEx(k, "Umabot", 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(k, "Umabot")
                    except FileNotFoundError:
                        pass
        except OSError as e:
            return {"ok": False, "error": str(e)}
        self._store.update({"start_with_windows": bool(on)})
        return {"ok": True, "error": None}

    def start_run(self) -> dict:
        out = super().start_run()
        if out["started"] and self._win and self._store.load().keep_over_side_panel:
            from umabot.platform.window import GameWindow

            game = GameWindow.find()
            if game is not None:
                r = side_panel_rect(game.client_rect(), _dpi_scale(self._win))
                self._normal_geometry = (self._win.x, self._win.y, self._win.width, self._win.height)
                self._win.resize(r.width, r.height)
                self._win.move(r.left, r.top)
                self.set_on_top(True)
        return out

    def poll_events(self) -> list[dict]:
        events = super().poll_events()
        if self._win and any(e["kind"] == "stopped" for e in events):
            self.set_on_top(self._store.load().always_on_top)
            if self._normal_geometry:
                x, y, w, h = self._normal_geometry
                self._win.resize(w, h)
                self._win.move(x, y)
                self._normal_geometry = None
        return events


def opacity_alpha(percent: int) -> int:
    """Window opacity percent (clamped to 40-100, so the window never disappears) as a layered-window alpha."""
    return round(max(40, min(100, int(percent))) * 255 / 100)


def opacity_plan(percent: int, layered: bool) -> tuple[bool, int | None]:
    """(set the layered style?, alpha to set or None). A plain window at 100 % needs no Win32 call at all: changing the
    style from the API thread sends messages to the UI thread, so it is done only when opacity is really used."""
    if not layered and percent >= 100:
        return False, None
    return (not layered), opacity_alpha(percent)


def run_key_command(python: str, root: Path) -> str:
    """The HKCU Run value that starts the app at sign-in: the same command as the desktop shortcut. `root` is the
    working folder the shortcut uses; a Run value has none, so `-m umabot` must be importable from the interpreter
    (the project's own venv, which has the package installed in editable mode)."""
    del root
    return f'"{python}" -m umabot app'


def clear_http_cache(storage: Path) -> list[Path]:
    """Delete WebView2's HTTP and script caches under the app's profile (stored settings and Local Storage stay), so a
    new version's index.html/app.js/app.css is loaded instead of the cached old page."""
    import shutil

    removed = []
    root = Path(storage) / "EBWebView"
    if not root.is_dir():
        return removed
    for profile in root.iterdir():
        for name in ("Cache", "Code Cache"):
            d = profile / name
            if d.is_dir():
                shutil.rmtree(d, ignore_errors=True)
                removed.append(d)
    return removed


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _hwnd(win) -> int | None:
    try:
        return int(win.native.Handle.ToInt64())
    except Exception:  # noqa: BLE001 - icon is cosmetic
        return None


def run_app() -> None:
    import webview

    store = SettingsStore(ROOT / "config" / "app_settings.json")
    # M10: the app drives the new bot (umabot run / umabot loop) through LoopBridge; live play needs the owner's
    # permission in Safety, which writes config/app_live.yaml (config/umabot.yaml is never edited)
    profiles = ROOT / "config" / "profiles"
    bot_cfg, live_cfg = ROOT / "config" / "umabot.yaml", ROOT / "config" / "app_live.yaml"
    dry_cfg = ROOT / "config" / "app_dry.yaml"  # Start's config: umabot.yaml + Settings > Bot, dry_run always true

    def trainee() -> list[str]:
        p = get_profile(profiles, store.load().active_profile)
        if p is None:
            raise RuntimeError("no active profile: pick one in the app")
        return p.cards()  # the profile's rotation, else its own trainee

    bridge = LoopBridge(trainee, bot_cfg, live_cfg, dry=dry_cfg)
    api = DesktopApi(store, profiles, bridge, bot_config=bot_cfg, live_config=live_cfg, dry_config=dry_cfg)
    try:
        api.write_bot_configs()
    except Exception as e:  # noqa: BLE001 - a broken umabot.yaml must not stop the app opening; Start reports it
        print(f"app: could not write the bot configs: {e}", file=sys.stderr)
    s = store.load()
    geo = sane_geometry(s.window, _virtual_screen()) or {"x": None, "y": None, "w": 1200, "h": 760}
    assets.default_icon_path()
    win = webview.create_window("Umabot", url=str(WEB_INDEX), js_api=api, width=geo["w"], height=geo["h"],
                                x=geo["x"], y=geo["y"], min_size=(MIN_W, MIN_H), frameless=True, easy_drag=False,
                                background_color="#0b0b0c")
    api.attach(win)

    def set_icon(path: Path) -> None:
        h = _hwnd(win)
        if h:
            assets.apply_window_icon(h, path)

    api.on_icon_changed = set_icon

    size_delta = [0, 0]  # pywebview reports a smaller size than it was created with; add it back when saving

    def on_shown() -> None:
        size_delta[:] = [geo["w"] - int(win.width), geo["h"] - int(win.height)]
        cur = store.load()
        set_icon(Path(cur.icon) if cur.icon and Path(cur.icon).exists() else assets.default_icon_path())

    def on_closing() -> None:
        bridge.stop()
        if api._normal_geometry is None and not getattr(api, "_maximized", False):
            now = sane_geometry({"x": int(win.x), "y": int(win.y), "w": int(win.width) + size_delta[0],
                                 "h": int(win.height) + size_delta[1]}, _virtual_screen())
            if now:  # a minimised window reports -32000 and is not saved
                store.update({"window": now})

    win.events.shown += on_shown
    win.events.closing += on_closing
    clear_http_cache(assets.data_dir() / "webview")  # a new version's page, not the cached old one
    webview.start(private_mode=False, storage_path=str(assets.data_dir() / "webview"))
