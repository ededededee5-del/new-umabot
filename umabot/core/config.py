"""Bot configuration from `config/umabot.yaml`, validated by pydantic (ADR 0011).

A missing file means defaults. Unknown keys and bad values are errors: a typo in a safety setting must never be ignored.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "config" / "umabot.yaml"


class ConfigError(Exception):
    """The config file can't be read or doesn't validate."""


class _Section(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


FKey = Literal["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12"]


class SafetyConfig(_Section):
    dry_run: bool = True  # true = never click; live needs dry_run false AND --live
    pause_key: FKey = "F8"  # an unknown key would crash the hotkey thread and silently disable stop
    stop_key: FKey = "F9"
    failsafe_corner_px: int = Field(5, ge=0)  # mouse in a screen corner (px) stops the bot
    owner_move_px: int = Field(8, ge=1)  # cursor moved this far (px) since the bot's last click = the owner is using it
    daily_cap_hours: float = Field(10.0, gt=0)  # play time per day (hours); soak tests turn it off explicitly

    @model_validator(mode="after")
    def _distinct_keys(self) -> SafetyConfig:
        if self.pause_key == self.stop_key:
            raise ValueError("pause_key and stop_key must be different keys")
        return self


class InputConfig(_Section):
    jitter_px: int = Field(4, ge=0)  # random offset per click, reference pixels
    min_delay_s: float = Field(0.25, ge=0)  # pause after a click, seconds (lower bound)
    max_delay_s: float = Field(0.6, ge=0)  # pause after a click, seconds (upper bound)
    focus_settle_s: float = Field(0.2, ge=0)  # wait after bringing the game to the front, seconds
    post_click_settle_s: float = Field(0.3, ge=0)  # a frame counts as "after the last click" only this much later, s
    frame_wait_s: float = Field(3.0, gt=0)  # longest wait for such a frame before giving up, seconds

    @model_validator(mode="after")
    def _ordered_delays(self) -> InputConfig:
        if self.min_delay_s > self.max_delay_s:
            raise ValueError("min_delay_s must not be larger than max_delay_s")
        return self


class CaptureConfig(_Section):
    backend: Literal["wgc", "printwindow"] = "wgc"  # Windows Graphics Capture, or PrintWindow
    stale_after_ms: int = Field(1500, gt=0)  # a frame older than this (ms) is not handed out as new
    min_fps: float = Field(10.0, gt=0)  # M1 exit target, frames per second


class GameConfig(_Section):
    window_title: str = "Umamusume"
    exe_name: str = "UmamusumePrettyDerby.exe"
    ref_width: int = Field(1920, gt=0)  # reference frame width the fixtures use, pixels
    ref_height: int = Field(1080, gt=0)  # reference frame height, pixels
    steam_app_id: int = Field(3224770, gt=0)  # the game is started only via steam://rungameid/<this>
    launch_timeout_s: float = Field(180.0, gt=0)  # longest wait from launch to the game window, seconds
    close_timeout_s: float = Field(10.0, gt=0)  # wait per close stage (WM_CLOSE, then taskkill), seconds


class PathsConfig(_Section):
    runs_dir: Path = Path("runs")  # logs and saved frames, one folder per run
    templates_dir: Path = Path("assets/templates")


class UmabotConfig(_Section):
    safety: SafetyConfig = SafetyConfig()
    input: InputConfig = InputConfig()
    capture: CaptureConfig = CaptureConfig()
    game: GameConfig = GameConfig()
    paths: PathsConfig = PathsConfig()


def load_config(path: Path = DEFAULT_PATH) -> UmabotConfig:
    if not path.exists():
        return UmabotConfig()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise ConfigError(f"{path}: not valid YAML: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: expected a mapping at the top level")
    try:
        return UmabotConfig.model_validate(data)
    except ValidationError as e:
        raise ConfigError(f"{path}: {e}") from e
