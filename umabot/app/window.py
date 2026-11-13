"""Opens the Umabot desktop window (pywebview / WebView2) and wires it to the bot."""
from __future__ import annotations

from pathlib import Path

from umabot.app import assets
from umabot.app.api import ROOT, AppApi
from umabot.app.bot_bridge import BotBridge
from umabot.app.settings_store import SettingsStore
from umabot.platform.geometry import REF_W, Rect

WEB_INDEX = Path(__file__).resolve().parent / "web" / "index.html"
SIDE_PANEL_REF_X = 1000  # the game's side panel starts here in the 1920-wide reference frame; the bot clicks left of 960


def side_panel_rect(game_client: Rect) -> Rect:
    offset = round(SIDE_PANEL_REF_X * game_client.width / REF_W)
    return Rect(game_client.left + offset, game_client.top, game_client.width - offset, game_client.height)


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
        if self._win and self._store.load().keep_over_side_panel:
            from umabot.platform.window import GameWindow

            game = GameWindow.find()
            if game is not None:
                r = side_panel_rect(game.client_rect())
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
    bridge = BotBridge(_make_runner, ROOT / "config" / "settings.toml", hide_names=lambda: store.load().hide_names,
                       make_live_mouse=_make_live_mouse)
    api = DesktopApi(store, ROOT / "config" / "profiles", bridge)
    s = store.load()
    geo = s.window or {"x": None, "y": None, "w": 1200, "h": 760}
    assets.default_icon_path()
    win = webview.create_window("Umabot", url=str(WEB_INDEX), js_api=api, width=geo["w"], height=geo["h"],
                                x=geo["x"], y=geo["y"], min_size=(880, 600), frameless=True, easy_drag=False,
                                background_color="#0b0b0c")
    api.attach(win)

    def set_icon(path: Path) -> None:
        h = _hwnd(win)
        if h:
            assets.apply_window_icon(h, path)

    api.on_icon_changed = set_icon

    def on_shown() -> None:
        cur = store.load()
        set_icon(Path(cur.icon) if cur.icon and Path(cur.icon).exists() else assets.default_icon_path())

    def on_closing() -> None:
        bridge.stop()
        if api._normal_geometry is None:
            store.update({"window": {"x": int(win.x), "y": int(win.y), "w": int(win.width), "h": int(win.height)}})

    win.events.shown += on_shown
    win.events.closing += on_closing
    webview.start(private_mode=False, storage_path=str(assets.data_dir() / "webview"))
