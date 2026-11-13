"""The app's own settings (appearance, safety switches, window), saved as JSON.

Hand-edited or corrupt files never stop the app: unknown keys are dropped and bad values fall back or are clamped.
"""
from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import asdict, dataclass, fields
from pathlib import Path

THEMES = ("Midnight", "Graphite", "Navy", "Forest")
BACKGROUNDS = ("none", "picture", "gif")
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

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> AppSettings:
        base = cls()
        known = {f.name for f in fields(cls)}
        v = {k: d[k] for k in d if k in known}

        def pick(key, ok):
            return v[key] if key in v and ok(v[key]) else getattr(base, key)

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
