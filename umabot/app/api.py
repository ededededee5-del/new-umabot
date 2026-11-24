"""The Python side of the app, called from JavaScript (pywebview js_api). Every method returns JSON-safe data."""
from __future__ import annotations

import json
import re
import sys
import time

import yaml
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from umabot.app import assets, history as _history, live as _live, roster as _roster
from umabot.app import botcfg as _botcfg
from umabot.app.builds import BuildsPage
from umabot.app.media import GifCache, SupportPictures
from umabot.app.pictures import PictureCache
from umabot.app.profiles import get_profile
from umabot.app.settings_store import SettingsStore
from umabot.app.settings_toml import read_dry_run, set_dry_run

ROOT = Path(__file__).resolve().parents[2]
# Keys the page may change. Files, the window and the profile are set by Python only.
# what the page may change through save_settings; the bot overrides, window placement, icon, profile and the
# start-with-Windows flag each have their own call (save_bot_settings, the window code, choose_icon, ...)
JS_SETTABLE = {"theme", "accent", "background", "dim", "blur", "glass", "density", "hide_names", "sound_on_stop",
               "keep_over_side_panel",
               # the Real-style look (restyle 2026-11-17)
               "custom_colors", "grid", "colorful_icons", "font", "radius", "border", "rainbow_border", "opacity",
               "solid_when_focused", "watermark", "pause_unfocused", "animations", "anim_speed", "anim_style",
               "button_sound", "fanfare", "show_version", "nav_arrows", "mac_buttons", "always_on_top", "toast"}
PLAYING_QUIET_S = 60.0  # a playing career with no new row this long, and no bot of the app's running: idle
_HEADING = re.compile(r"^##\s+(\S+)\s+[—-]\s+(\S+)\s*$")


def parse_changelog(text: str) -> list[dict]:
    out: list[dict] = []
    for line in text.splitlines():
        m = _HEADING.match(line)
        if m:
            out.append({"version": m.group(1), "date": m.group(2), "items": []})
        elif line.startswith("- ") and out:
            out[-1]["items"].append(line[2:].strip())
    return out


class PywebviewDialogs:
    def open_file(self, title: str, patterns: tuple[str, ...]) -> str | None:
        import webview

        result = webview.windows[0].create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False,
                                                       file_types=patterns)
        return result[0] if result else None


def _screen_size() -> tuple[int, int]:
    import ctypes

    u = ctypes.windll.user32
    return u.GetSystemMetrics(0), u.GetSystemMetrics(1)


def _beep() -> None:
    try:
        import winsound

        winsound.MessageBeep(winsound.MB_ICONASTERISK)
    except Exception:  # noqa: BLE001 - sound is a nicety
        pass


def _open_in_explorer(path: Path) -> None:
    import os

    os.startfile(str(path))  # type: ignore[attr-defined]  # noqa: S606 (a folder or picture under runs/ only)


def _find_window():
    from umabot.platform.window import GameWindow

    return GameWindow.find()


class AppApi:
    def __init__(self, store: SettingsStore, profiles_dir: Path, bridge, settings_toml: Path = ROOT / "config" / "settings.toml",
                 changelog: Path = ROOT / "CHANGELOG.md", find_window: Callable = _find_window,
                 screen_size: Callable = _screen_size, dialogs=None, version: str = "0.2.1",
                 bot_config: Path | None = None, live_config: Path | None = None, dry_config: Path | None = None,
                 run_db: Path = ROOT / "runs" / "umabot.sqlite"):
        self._store = store
        self._profiles_dir = Path(profiles_dir)
        self._bridge = bridge
        self._settings_toml = Path(settings_toml)
        self._changelog = Path(changelog)
        self._find_window = find_window
        self._screen_size = screen_size
        self._dialogs = dialogs or PywebviewDialogs()
        self._version = version
        # M10 (the new bot): live play is allowed while `live_config` exists, a copy of `bot_config` with live clicks
        # (umabot/app/loop_bridge.py live_config); None = the first build's settings.toml flag
        self._bot_config = Path(bot_config) if bot_config is not None else None
        self._live_config = Path(live_config) if live_config is not None else None
        self._dry_config = Path(dry_config) if dry_config is not None else None  # Start's config (Settings > Bot)
        self._run_db = Path(run_db)
        self._live: dict | None = None  # the last Dashboard snapshot (given back, stale, when the DB can't be read)
        self._now: Callable[[], float] = time.time
        self._owned = ROOT / "data" / "owned_trainees.json"
        self._plans = ROOT / "data" / "trainee_plans.json"
        # Set up build (docs/superpowers/specs/2026-11-22-set-up-build-design.md): reads the legacy store, writes builds
        self._builds = BuildsPage(ROOT / "data" / "legacies.local.json", ROOT / "config" / "builds.json",
                                  ROOT / "data" / "roster.json", self._owned)
        self._pictures = PictureCache(assets.user_web_dir() / "pictures")
        self._supports = SupportPictures(assets.user_web_dir() / "supports")
        self._gifs = GifCache(assets.user_web_dir() / "gifs")
        self._builds.pictures, self._builds.supports, self._builds.gifs = self._pictures, self._supports, self._gifs
        self._open: Callable[[Path], None] = _open_in_explorer
        self.on_icon_changed: Callable[[Path], None] | None = None
        self._beep: Callable[[], None] = _beep

    # --- state -------------------------------------------------------------
    def _game(self) -> dict:
        try:
            w = self._find_window()
        except Exception:  # noqa: BLE001 - status display only
            w = None
        if w is None:
            return {"found": False, "width": 0, "height": 0, "fullscreen": False}
        r = w.client_rect()
        sw, sh = self._screen_size()
        return {"found": True, "width": r.width, "height": r.height, "fullscreen": (r.width, r.height) == (sw, sh)}

    def get_state(self) -> dict:
        s = self._store.load()
        p = get_profile(self._profiles_dir, s.active_profile)
        profile = asdict(p) if p else None
        if profile and s.hide_names:
            profile["trainee_name"] = "Trainee hidden"
            profile["name"] = "Profile"
            profile["rotation"] = ["Trainee hidden"] * len(profile.get("rotation") or ())  # card names too
        try:
            changelog = parse_changelog(self._changelog.read_text(encoding="utf-8"))
        except OSError:
            changelog = []
        preview = assets.user_web_dir() / "icon.png"
        icon_url = f"user/icon.png?v={preview.stat().st_mtime_ns}" if s.icon and preview.exists() else "icon.ico"
        return {
            "settings": s.to_dict(),
            "background_url": assets.background_url(s.background_file),
            "icon_url": icon_url,
            "keys": self._keys(),
            "profile": profile,
            "game": self._game(),
            "safety": self._safety(),
            "running": bool(self._bridge.running),
            "version": self._version,
            "changelog": changelog,
        }

    def _cap_hours(self) -> float | None:
        """safety.daily_cap_hours from the bot's config (what `umabot loop` stops new careers at), or None."""
        if self._bot_config is None:
            return None
        from umabot.core.config import ConfigError, load_config

        try:
            return float(load_config(self._bot_config).safety.daily_cap_hours)
        except (ConfigError, OSError):
            return None

    def _keys(self) -> dict:
        if self._bot_config is not None:  # the new bot's own hotkeys (config/umabot.yaml safety.pause_key/stop_key)
            from umabot.core.config import ConfigError, load_config

            try:
                safety = load_config(self._bot_config).safety
                return {"pause": safety.pause_key, "stop": safety.stop_key}
            except (ConfigError, OSError):
                return {"pause": "F8", "stop": "F9"}
        from umabot.config import Settings, load_settings

        try:
            st = load_settings(self._settings_toml)
        except (OSError, ValueError, TypeError):
            st = Settings()
        return {"pause": st.pause_key, "stop": st.stop_key}

    def _safety(self) -> dict:
        if self._live_config is not None:
            return {"dry_run_setting": not self._live_config.exists(), "live_session": bool(self._bridge.live_session)}
        return {"dry_run_setting": read_dry_run(self._settings_toml), "live_session": bool(self._bridge.live_session)}

    # --- run control -------------------------------------------------------
    def poll_events(self) -> list[dict]:
        events = self._bridge.poll()
        if any(e.kind == "stopped" for e in events) and self._store.load().sound_on_stop:
            self._beep()
        return [{"kind": e.kind, "text": e.text, "t": e.t} for e in events]

    def _refresh_configs(self) -> str | None:
        """Rewrite the app's bot configs from the current config/umabot.yaml (the owner may have edited it since the
        app opened). An error message when it can't be read."""
        try:
            self.write_bot_configs()
        except (yaml.YAMLError, OSError, ValueError) as e:
            return f"config/umabot.yaml could not be read: {e}"
        return None

    def start_run(self) -> dict:
        error = self._refresh_configs()
        if error:
            return {"started": False, "running": bool(self._bridge.running), "error": error}
        started = bool(self._bridge.start())
        return {"started": started, "running": bool(self._bridge.running)}

    def stop_run(self) -> dict:
        self._bridge.stop()
        return {"running": bool(self._bridge.running)}

    def go_live(self) -> dict:
        error = self._refresh_configs()
        if error:
            return {"ok": False, "message": error}
        ok, message = self._bridge.go_live()
        return {"ok": ok, "message": message}

    def go_dry(self) -> dict:
        self._bridge.go_dry()
        return self._safety()

    def set_dry_run_permission(self, allow_live: bool) -> dict:
        if not allow_live:
            self._bridge.go_dry()
        if self._live_config is not None and self._bot_config is not None:
            if allow_live:
                _botcfg.write_bot_config(self._bot_config, self._live_config, self._store.load().bot, live=True)
            else:
                self._live_config.unlink(missing_ok=True)
            return self._safety()
        set_dry_run(self._settings_toml, not allow_live)
        return self._safety()

    # --- Settings > Bot: the app's own dry and live configs ------------------
    def write_bot_configs(self) -> None:
        """Rewrite app_dry.yaml (always) and app_live.yaml (only while live play is allowed) from the overrides."""
        if self._bot_config is None:
            return
        overrides = self._store.load().bot
        if self._dry_config is not None:
            _botcfg.write_bot_config(self._bot_config, self._dry_config, overrides, live=False)
        if self._live_config is not None and self._live_config.exists():
            _botcfg.write_bot_config(self._bot_config, self._live_config, overrides, live=True)

    def bot_settings(self) -> dict:
        if self._bot_config is None:
            return {}
        base = _botcfg.current_values(self._bot_config)
        mine = self._store.load().bot
        return {
            key: {"label": label, "type": kind.__name__, "on": on, "value": mine.get(key, base[key]), "default": base[key]}
            for key, (label, kind, on) in _botcfg.BOT_KEYS.items()
        }

    def save_bot_settings(self, changes: dict) -> dict:
        if not isinstance(changes, dict):
            return {"ok": False, "applies": "now"}
        merged = {**self._store.load().bot, **_botcfg.clean(changes)}
        self._store.update({"bot": merged})
        self.write_bot_configs()
        return {"ok": True, "applies": "next career" if self._bridge.running else "now", "settings": self.bot_settings()}

    # --- history (read-only on the run DB) ---------------------------------
    def history(self) -> list[dict]:
        rows = _history.history(self._run_db)
        if self._store.load().hide_names:
            for r in rows:
                r["trainee"] = "Trainee hidden" if r["trainee"] else None
        return rows

    def live(self) -> dict:
        """The Dashboard snapshot (umabot/app/live.py), read-only; the JS polls it at most once a second."""
        now = self._now()
        snap = _live.live_snapshot(self._run_db, last=self._live, now=now)
        snap["cap_hours"] = self._cap_hours()
        self._live = snap
        if not self._bridge.running and not snap.get("stale"):
            # the app's Stop kills the bot, which leaves its career row open: no bot of the app's = not watching, and
            # a career (a loop started elsewhere) with no new row for a minute is not playing
            quiet = snap.get("updated") is None or now - snap["updated"] > PLAYING_QUIET_S
            if snap["mode"] == "watching" or (snap["mode"] == "playing" and quiet):
                snap = {**snap, "mode": "idle"}
        if self._store.load().hide_names:
            snap = dict(snap)
            if snap.get("trainee"):
                snap["trainee"] = "Trainee hidden"
            if snap.get("last_career") and snap["last_career"].get("trainee"):
                snap["last_career"] = {**snap["last_career"], "trainee": "Trainee hidden"}
        return snap

    def roster(self) -> list[dict]:
        rows = _roster.roster(self._run_db, self._owned, self._plans)
        builds = self._builds.builds.all()
        for r in rows:  # the trainee's Set up build, shown on her card
            b = builds.get(r["card"])
            r["build"] = list(b.sparks) if b else None
        if self._store.load().hide_names:
            for r in rows:
                r.update(card="Trainee hidden", name="Trainee hidden", outfit="", card_id=None, chara_id=None)
        return rows

    # --- Set up build ------------------------------------------------------
    # The page names a trainee by her card id: with hide_names on, the roster's cards are masked, so the page never
    # holds the card text (umabot/app/builds.py keys builds by the card; this maps the id back).
    def _owned_cards(self) -> dict[int, str]:
        try:
            data = json.loads(self._owned.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        rows = data.get("trainees") if isinstance(data, dict) else data
        return {int(r["card_id"]): str(r["card"]) for r in rows or []
                if isinstance(r, dict) and isinstance(r.get("card_id"), int) and r.get("card")}

    def _card(self, trainee) -> str:
        if isinstance(trainee, int) and not isinstance(trainee, bool):
            return self._owned_cards().get(trainee, f"card {trainee}")
        return str(trainee)

    def build_trainees(self) -> list[dict]:
        hide = self._store.load().hide_names
        return [{"id": cid, "label": "Trainee hidden" if hide else card} for cid, card in self._owned_cards().items()]

    def build_page(self, trainee) -> dict:
        page = self._builds.page(self._card(trainee), hide=self._store.load().hide_names)
        page["card"] = trainee
        return page

    def build_candidates(self, trainee, sparks: list) -> dict:
        return self._builds.candidates(self._card(trainee), [str(s) for s in sparks or []],
                                       hide=self._store.load().hide_names)

    def save_build(self, trainee, purpose: str, style: str | None = None, distance: str | None = None,
                   surface: str | None = None, gif_url: str | None = None, pin_own: str | None = None,
                   pin_guest: str | None = None) -> dict:
        return self._builds.save(self._card(trainee), purpose, style, distance, surface, gif_url, pin_own, pin_guest)

    def clear_build(self, trainee) -> dict:
        return self._builds.clear(self._card(trainee))

    def picture(self, card_id) -> str | None:
        """The trainee picture's page path, or None while it downloads (or when GameTora has none)."""
        if not isinstance(card_id, int) or isinstance(card_id, bool) or card_id <= 0:
            return None
        return self._pictures.url_for(card_id)

    def open_path(self, what: str) -> dict:
        """Open the runs folder ("runs") or a saved frame inside it in Explorer; nothing outside runs/ is opened."""
        runs = self._run_db.parent.resolve()
        try:
            target = runs if what == "runs" else Path(str(what)).resolve()
        except (OSError, ValueError):
            return {"ok": False, "error": "not a path"}
        picture = target.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
        inside = target == runs or runs in target.parents
        if not inside or not (target.is_dir() or (picture and target.is_file())):
            return {"ok": False, "error": "only the runs folder and its frames can be opened"}
        try:
            self._open(target)
        except OSError as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True}

    def reset_look(self) -> dict:
        """Settings > Appearance > Reset all: every look setting back to its default. The profile, the window placement,
        the icon, the background file and the Bot overrides are kept."""
        from umabot.app.settings_store import AppSettings

        s = self._store.load()
        keep = {
            k: getattr(s, k)
            for k in (
                "active_profile", "window", "icon", "background_file", "bot",
                # window behaviour, privacy and notices are not "look"
                "start_with_windows", "keep_over_side_panel", "always_on_top", "hide_names", "toast", "sound_on_stop",
            )
        }
        self._store.save(AppSettings(**keep))
        return {"ok": True, "settings": self._store.load().to_dict()}

    def clear_pictures(self) -> dict:
        return {"ok": True, "removed": self._pictures.clear()}

    def rating_trend(self, trainee: str | None = None) -> dict:
        hide = self._store.load().hide_names
        rows = _history.history(self._run_db)  # filter on the real name, then hide
        out = _history.rating_trend(rows, trainee)
        if hide:
            for p in out["points"]:
                p["trainee"] = "Trainee hidden"
            out["summary"] = [dict(s, trainee="Trainee hidden") for s in out["summary"]]
            out["trainees"] = []
        return out

    # --- settings and files ------------------------------------------------
    def save_settings(self, changes: dict) -> dict:
        allowed = {k: v for k, v in dict(changes or {}).items() if k in JS_SETTABLE}
        return self._store.update(allowed).to_dict()

    def choose_background(self, kind: str) -> dict:
        patterns = ("Pictures (*.png;*.jpg;*.jpeg;*.webp)",) if kind == "picture" else \
            ("Animated (*.gif;*.webp;*.mp4;*.webm)",)
        path = self._dialogs.open_file("Choose a background", patterns)
        if not path:
            return {"ok": False, "error": "No file chosen"}
        try:
            out = assets.import_background(Path(path), kind)
        except assets.AssetError as e:
            return {"ok": False, "error": str(e)}
        self._store.update({"background": kind, "background_file": str(out)})
        return {"ok": True, "url": assets.background_url(out)}

    def choose_icon(self) -> dict:
        path = self._dialogs.open_file("Choose an app icon", ("Images (*.png;*.jpg;*.jpeg;*.ico)",))
        if not path:
            return {"ok": False, "error": "No file chosen"}
        try:
            out = assets.import_icon(Path(path))
        except assets.AssetError as e:
            return {"ok": False, "error": str(e)}
        self._store.update({"icon": str(out)})
        if self.on_icon_changed:
            self.on_icon_changed(out)
        return {"ok": True}

    def reset_icon(self) -> dict:
        self._store.update({"icon": None})
        if self.on_icon_changed:
            self.on_icon_changed(assets.default_icon_path())
        return {"ok": True}

    def create_shortcut(self) -> dict:
        s = self._store.load()
        icon = Path(s.icon) if s.icon and Path(s.icon).exists() else assets.default_icon_path()
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        try:
            lnk = assets.create_shortcut(str(pythonw if pythonw.exists() else sys.executable), "-m umabot app",
                                         icon, str(ROOT))
        except Exception as e:  # noqa: BLE001 - report to the UI
            return {"ok": False, "error": str(e)}
        return {"ok": True, "path": str(lnk)}
