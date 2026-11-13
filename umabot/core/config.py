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


DISCORD_WEBHOOK_PREFIXES = ("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/")


class NotifyConfig(_Section):
    windows: bool = True  # Windows toast notifications
    discord_webhook: str = ""  # empty = off; only a Discord webhook URL the owner pasted (design §7 call 2)
    repeat_after_s: float = Field(600.0, gt=0)  # the same message at most once per this many seconds

    @model_validator(mode="after")
    def _webhook_url(self) -> NotifyConfig:
        if self.discord_webhook and not self.discord_webhook.startswith(DISCORD_WEBHOOK_PREFIXES):
            raise ValueError(f"discord_webhook must be empty or start with {' or '.join(DISCORD_WEBHOOK_PREFIXES)}")
        return self


class WatchdogConfig(_Section):
    hang_s: float = Field(90.0, gt=0)  # no main-loop progress this long (s) = hung: kill and restart
    startup_grace_s: float = Field(60.0, ge=0)  # no hang check this long after (re)starting the bot, seconds
    check_s: float = Field(5.0, gt=0)  # how often the watchdog looks, seconds
    beat_s: float = Field(5.0, gt=0)  # how often the bot's background thread reports alive/paused/RAM, seconds
    max_rss_mb: float = Field(1500.0, gt=0)  # RAM ceiling, MB (prompt §2): over it = kill and restart
    max_restarts: int = Field(3, ge=0)  # restarts allowed within window_s; one more failure = pause + notify
    window_s: float = Field(3600.0, gt=0)  # seconds

    @model_validator(mode="after")
    def _hang_outlasts_beat(self) -> WatchdogConfig:
        if self.hang_s <= self.beat_s:
            raise ValueError("hang_s must be longer than beat_s, or a paused bot would look hung")
        return self


class PathsConfig(_Section):
    runs_dir: Path = Path("runs")  # logs and saved frames, one folder per run
    templates_dir: Path = Path("assets/templates")
    run_db: Path = Path("runs/umabot.sqlite")  # careers, per-turn records and events, shared by every run


class UmabotConfig(_Section):
    safety: SafetyConfig = SafetyConfig()
    input: InputConfig = InputConfig()
    capture: CaptureConfig = CaptureConfig()
    game: GameConfig = GameConfig()
    paths: PathsConfig = PathsConfig()
    notify: NotifyConfig = NotifyConfig()
    watchdog: WatchdogConfig = WatchdogConfig()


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
