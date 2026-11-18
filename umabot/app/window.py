"""Opens the Umabot desktop window (pywebview / WebView2) and wires it to the bot."""
from __future__ import annotations

from pathlib import Path

from umabot.app import assets
from umabot.app.api import ROOT, AppApi
from umabot.app.loop_bridge import LoopBridge
from umabot.app.profiles import get_profile
from umabot.app.settings_store import SettingsStore
from umabot.platform.geometry import REF_W, Rect

WEB_INDEX = Path(__file__).resolve().parent / "web" / "index.html"
SIDE_PANEL_REF_X = 1000  # the game's side panel starts here in the 1920-wide reference frame; the bot clicks left of 960


MIN_W, MIN_H = 880, 600


def side_panel_rect(game_client: Rect, scale: float = 1.0) -> Rect:
    """The game's side panel in the app window's logical pixels (pywebview multiplies move/resize by the DPI scale)."""
    offset = round(SIDE_PANEL_REF_X * game_client.width / REF_W)
    s = scale if scale > 0 else 1.0
    return Rect(round((game_client.left + offset) / s), round(game_client.top / s),
                round((game_client.width - offset) / s), round(game_client.height / s))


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

    def window_close(self) -> None:
        self._win and self._win.destroy()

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
                self._win.on_top = True
        return out

    def poll_events(self) -> list[dict]:
        events = super().poll_events()
        if self._win and any(e["kind"] == "stopped" for e in events):
            self._win.on_top = False
            if self._normal_geometry:
                x, y, w, h = self._normal_geometry
                self._win.resize(w, h)
                self._win.move(x, y)
                self._normal_geometry = None
        return events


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
    api.write_bot_configs()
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
    webview.start(private_mode=False, storage_path=str(assets.data_dir() / "webview"))
