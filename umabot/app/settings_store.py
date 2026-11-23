"""The app's own settings (appearance, safety switches, window), saved as JSON.

Hand-edited or corrupt files never stop the app: unknown keys are dropped and bad values fall back or are clamped.
"""
from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

THEMES = (
    "Midnight", "Graphite", "Navy", "Forest",  # the first app's themes (old settings files keep them)
    "Turf", "Dirt", "Sakura", "Trophy Blue", "Gold Ship", "Grand Live", "Light", "Custom",  # restyle 2026-11-17
)
BACKGROUNDS = ("none", "picture", "gif", "trainee", "track")
ANIM_STYLES = ("smooth", "snappy", "minimal")
BUTTON_SOUNDS = ("none", "click", "soft")
FONTS = ("Segoe UI", "Bahnschrift", "Consolas", "Georgia", "Trebuchet MS", "Verdana")
COLOR_KEYS = ("bg", "surface", "surface2", "border", "text", "muted", "accent", "glow", "danger", "warning", "success")
# the bot config keys the app's Bot page may override (umabot/app/botcfg.py writes them into the app's own configs)
BOT_OVERRIDE_KEYS = (
    "career.packet_facilities", "career.skip_empty_lessons", "career.skill_visit_points",
    "nav.reuse_obs_s", "nav.still_s", "career.guest_legacy", "packets.enabled", "packets.read_state",
    "career.buy_skills", "career.use_alarm_clocks", "safety.owner_idle_resume_min", "telemetry.timing", "nav.poll_s", "career.select_deck",
)
DENSITIES = ("comfortable", "compact")
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


@dataclass(frozen=True)
class AppSettings:
    theme: str = "Midnight"
    accent: str = "#4ade80"
    background: str = "none"
    background_file: str | None = None
    dim: int = 45
    blur: int = 2
    glass: bool = True
    density: str = "comfortable"
    hide_names: bool = False
    sound_on_stop: bool = True
    keep_over_side_panel: bool = False
    icon: str | None = None
    active_profile: str = "maruzensky-mile"
    window: dict | None = None
    # --- the Real-style customisation (restyle 2026-11-17; docs/superpowers/specs/2026-11-17-app-restyle-design.md)
    custom_colors: dict = field(default_factory=dict)  # COLOR_KEYS -> #rrggbb, for the Custom theme
    grid: bool = False
    colorful_icons: bool = False
    font: str = "Segoe UI"
    radius: int = 8  # px, 0-20
    border: int = 1  # px, 0-4
    rainbow_border: bool = False
    opacity: int = 100  # percent, 40-100
    solid_when_focused: bool = True
    watermark: bool = False
    pause_unfocused: bool = False
    animations: bool = True
    anim_speed: float = 1.0  # x, 0.5-2.0
    anim_style: str = "smooth"
    button_sound: str = "none"
    fanfare: bool = True
    show_version: bool = False
    nav_arrows: bool = True
    mac_buttons: bool = False
    always_on_top: bool = False
    start_with_windows: bool = False
    toast: bool = True
    bot: dict = field(default_factory=dict)  # BOT_OVERRIDE_KEYS -> value (bool, int or float)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> AppSettings:
        base = cls()
        known = {f.name for f in fields(cls)}
        v = {k: d[k] for k in d if k in known}

        def pick(key, ok):
            return v[key] if key in v and ok(v[key]) else getattr(base, key)

        def within(key, lo, hi, kind=int):
            """A new field (restyle): in range or its default (no clamping)."""
            x = v.get(key)
            ok = isinstance(x, (int, float)) and not isinstance(x, bool) and lo <= x <= hi
            return kind(x) if ok else getattr(base, key)

        def flag(key):
            return pick(key, lambda x: isinstance(x, bool))

        colors = v.get("custom_colors")
        colors = (
            {k: c for k, c in colors.items() if k in COLOR_KEYS and isinstance(c, str) and _HEX.match(c)}
            if isinstance(colors, dict)
            else {}
        )
        bot = v.get("bot")
        bot = (
            {k: x for k, x in bot.items() if k in BOT_OVERRIDE_KEYS and isinstance(x, (bool, int, float))}
            if isinstance(bot, dict)
            else {}
        )

        def clamp(key, lo, hi):
            try:
                return max(lo, min(hi, int(v[key]))) if key in v else getattr(base, key)
            except (TypeError, ValueError):
                return getattr(base, key)

        window = v.get("window")
        if not (isinstance(window, dict) and all(isinstance(window.get(k), int) for k in ("x", "y", "w", "h"))):
            window = None
        return cls(
            theme=pick("theme", lambda x: x in THEMES),
            accent=pick("accent", lambda x: isinstance(x, str) and bool(_HEX.match(x))),
            background=pick("background", lambda x: x in BACKGROUNDS),
            background_file=pick("background_file", lambda x: x is None or isinstance(x, str)),
            dim=clamp("dim", 0, 85),
            blur=clamp("blur", 0, 20),
            glass=pick("glass", lambda x: isinstance(x, bool)),
            density=pick("density", lambda x: x in DENSITIES),
            hide_names=pick("hide_names", lambda x: isinstance(x, bool)),
            sound_on_stop=pick("sound_on_stop", lambda x: isinstance(x, bool)),
            keep_over_side_panel=pick("keep_over_side_panel", lambda x: isinstance(x, bool)),
            icon=pick("icon", lambda x: x is None or isinstance(x, str)),
            active_profile=pick("active_profile", lambda x: isinstance(x, str) and bool(x)),
            window=window,
            custom_colors=colors,
            grid=flag("grid"),
            colorful_icons=flag("colorful_icons"),
            font=pick("font", lambda x: x in FONTS),
            radius=within("radius", 0, 20),
            border=within("border", 0, 4),
            rainbow_border=flag("rainbow_border"),
            opacity=within("opacity", 40, 100),
            solid_when_focused=flag("solid_when_focused"),
            watermark=flag("watermark"),
            pause_unfocused=flag("pause_unfocused"),
            animations=flag("animations"),
            anim_speed=within("anim_speed", 0.5, 2.0, float),
            anim_style=pick("anim_style", lambda x: x in ANIM_STYLES),
            button_sound=pick("button_sound", lambda x: x in BUTTON_SOUNDS),
            fanfare=flag("fanfare"),
            show_version=flag("show_version"),
            nav_arrows=flag("nav_arrows"),
            mac_buttons=flag("mac_buttons"),
            always_on_top=flag("always_on_top"),
            start_with_windows=flag("start_with_windows"),
            toast=flag("toast"),
            bot=bot,
        )


class SettingsStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()  # the UI and the window events update from different threads

    def load(self) -> AppSettings:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return AppSettings.from_dict(data if isinstance(data, dict) else {})
        except (OSError, ValueError):
            return AppSettings()

    def save(self, s: AppSettings) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(f".{threading.get_ident()}.tmp")
            tmp.write_text(json.dumps(s.to_dict(), indent=2), encoding="utf-8")
            os.replace(tmp, self.path)

    def update(self, changes: dict) -> AppSettings:
        with self._lock:
            merged = {**self.load().to_dict(), **changes}
            s = AppSettings.from_dict(merged)
            self.save(s)
            return s
