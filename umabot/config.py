"""Bot settings, loaded from config/settings.toml (missing file or keys -> defaults)."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config" / "settings.toml"


@dataclass(frozen=True)
class Settings:
    dry_run: bool = True
    pause_key: str = "F8"
    stop_key: str = "F9"
    click_jitter_px: int = 4
    min_delay_s: float = 0.25
    max_delay_s: float = 0.6
    stall_seconds: float = 60.0
    unknown_seconds: float = 30.0
    failsafe_corner_px: int = 5
    captures_dir: str = "captures"


def load_settings(path: Path | None = None) -> Settings:
    path = path or DEFAULT_PATH
    if not path.exists():
        return Settings()
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    known = {f.name for f in fields(Settings)}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"Unknown settings in {path}: {sorted(unknown)}")
    return Settings(**data)
