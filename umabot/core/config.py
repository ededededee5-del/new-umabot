"""Bot configuration from `config/umabot.yaml`, validated by pydantic (ADR 0011).

A missing file means defaults. Unknown keys and bad values are errors: a typo in a safety setting must never be ignored.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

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
    daily_cap_hours: float = Field(10.0, gt=0)  # bot play per day (h): `umabot loop` starts no new career past it
    # after an owner stop (mouse moved, focus taken), `umabot loop` resumes once the PC has had no keyboard or mouse
    # input for this many minutes; 0 = the loop stops and waits for a person (owner, 2026-11-20). The stop key always
    # stops.
    owner_idle_resume_min: float = Field(0.0, ge=0)
    # E5 (question O2, the owner rules): a policy stop for a misread on a screen with no dialog gets ONE more look on
    # a fresh frame after misread_settle_s; the same misread again stops as before. Never a confirm, never near carats.
    misread_retry_once: bool = False
    misread_settle_s: float = Field(1.0, ge=0)

    @model_validator(mode="after")
    def _distinct_keys(self) -> SafetyConfig:
        if self.pause_key == self.stop_key:
            raise ValueError("pause_key and stop_key must be different keys")
        return self


class InputConfig(_Section):
    jitter_px: int = Field(4, ge=0)  # random offset per click, reference pixels
    min_delay_s: float = Field(0.05, ge=0)  # pause after a click, seconds (lower bound)
    max_delay_s: float = Field(0.15, ge=0)  # pause after a click, seconds (upper bound)
    focus_settle_s: float = Field(0.2, ge=0)  # wait after bringing the game to the front, seconds
    post_click_settle_s: float = Field(0.3, ge=0)  # a frame counts as "after the last click" only this much later, s
    frame_wait_s: float = Field(3.0, gt=0)  # longest wait for such a frame before giving up, seconds
    # Where taps go: the real mouse (SendInput), or the project's own Hachimi plugin (umabot_input.dll), which taps
    # through the game's UI event system without moving the mouse. Escape and drags stay on the keyboard/mouse.
    backend: Literal["mouse", "plugin"] = "mouse"
    plugin_fallback_to_mouse: bool = True  # plugin not answering: tap with the mouse (true) or stop (false)
    plugin_info_path: Path | None = None  # the plugin's port/token file; None = the umabot folder in %LOCALAPPDATA%
    plugin_timeout_s: float = Field(5.0, gt=0)  # longest wait for one plugin reply, seconds
    # Steam layout (live 2026-11-14): the game's UI surface is 1440x1920 (portrait), drawn into the game area of the
    # window (reference 1920x1080 client px: x 148, y 0, 810 x 1080). Taps outside it (the side panel) use the mouse.
    plugin_ui_size: tuple[int, int] = (1440, 1920)
    plugin_game_area: tuple[int, int, int, int] = (148, 0, 810, 1080)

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


class NavConfig(_Section):
    """The navigator (plan M3 Task 7, call 14). Thumbnail differences are mean absolute grey levels (0..255) of
    64x36 thumbnails."""

    poll_s: float = Field(0.1, gt=0)  # seconds between frames while waiting
    still_s: float = Field(0.4, gt=0)  # a screen counts as still after this long without change, seconds
    still_diff: float = Field(1.5, gt=0)  # consecutive thumbnails this close count as no change (0..255)
    # speed: an input may go out on the observation its decision was made on when that is at most this old, seconds
    # (0 = always wait for a fresh still screen); the screen is still compared with it just before the input
    reuse_obs_s: float = Field(0.0, ge=0, le=5)
    # An edge's change_region counts as changed above this (mean grey difference, 0..255). Measured live 2026-11-13 on
    # the event text box: still noise <= 1.34, new text pages 5.9-14.3.
    region_change_diff: float = Field(3.0, gt=0)
    min_confidence: float = Field(0.3, ge=0, le=1)  # a classifier guess below this is unsure: never acted on
    unknown_still_s: float = Field(5.0, gt=0)  # an unknown or black screen still this long starts recovery, seconds
    stuck_after_s: float = Field(30.0, gt=0)  # longest wait for a still known screen when nothing else is set, s
    frozen_after_s: float = Field(20.0, gt=0)  # pixels unchanged this long while waiting = frozen game, seconds
    frozen_diff: float = Field(0.5, ge=0)  # thumbnails this close count as unchanged for the frozen check (0..255)
    # A non-commit edge's input whose screen hasn't changed at all for this long is sent again (if the edge allows it),
    # without waiting out a longer timeout: below frozen_after_s, or a dropped tap is taken for a frozen game and the
    # game restarted (replay golden-b since 588cb1b raised result_next to 25 s). A screen still moving keeps waiting.
    no_effect_s: float = Field(15.0, gt=0)
    max_edges_per_go: int = Field(12, ge=1)  # edges one go() may run before giving up
    dialog_timeout_s: float = Field(10.0, gt=0)  # a dialog unchanged this long after its input gets it once more, s

    @model_validator(mode="after")
    def _ordered_times(self) -> NavConfig:
        if not self.poll_s < self.still_s:
            raise ValueError("poll_s must be shorter than still_s (a still screen needs two frames)")
        if not self.still_s < self.unknown_still_s <= self.stuck_after_s:
            raise ValueError("need still_s < unknown_still_s <= stuck_after_s")
        if not self.no_effect_s < self.frozen_after_s:
            raise ValueError("no_effect_s must be shorter than frozen_after_s (a dropped input is re-sent first)")
        return self


class RecoveryConfig(_Section):
    """The recovery ladder (plan M3 Task 8, call 5): BACK x2 -> HOME -> RESTART -> BACKOFF + RESTART -> PAUSE."""

    back_tries: int = Field(2, ge=0, le=2)  # Escapes on an unsure screen (call 2: at most twice, never on turn/Home)
    home: Literal["career_turn", "home"] = "career_turn"  # the screen HOME goes to and a restart boots back to
    max_restarts: int = Field(3, ge=0)  # game restarts per restart_window_s (run DB events, kept across bot restarts)
    restart_window_s: float = Field(3600.0, gt=0)  # seconds
    backoff_s: tuple[Annotated[float, Field(gt=0)], ...] = (120.0, 240.0, 480.0)  # waits before further restarts, s
    escalate_after_s: float = Field(180.0, gt=0)  # one recovery this long -> a "still recovering" warning, seconds
    boot_timeout_s: float = Field(300.0, gt=0)  # from the relaunched game's window to `home`, seconds
    beat_every_s: float = Field(5.0, gt=0)  # longest wait without a heartbeat while recovering, seconds
    repeat_window_s: float = Field(300.0, ge=0)  # a recovery this soon after the last, same first rung: a rung up, s
    changed_diff: float = Field(1.5, gt=0)  # thumbnails differing more than this = the game responded (0..255)
    # E2 (the 11-24 boot loop): a window gone this long while booting, then back, is the same game (Unity re-creates it
    # going full screen); after this many boots in a row that closed, the next backoff also settles the PC (a stuck
    # game exe ended, memory room) for up to settle_timeout_s
    boot_gone_grace_s: float = Field(5.0, ge=0)
    settle_after_boot_deaths: int = Field(2, ge=1)
    settle_timeout_s: float = Field(600.0, ge=0)
    settle_min_free_commit_mb: int = Field(2048, ge=0)
    settle_min_free_ram_mb: int = Field(1024, ge=0)


class PathsConfig(_Section):
    runs_dir: Path = Path("runs")  # logs and saved frames, one folder per run
    templates_dir: Path = Path("assets/templates")
    run_db: Path = Path("runs/umabot.sqlite")  # careers, per-turn records and events, shared by every run


class CareerConfig(_Section):
    """The career policy (M4, plan Task 5)."""

    # which scenario plugin plays the career (M8: ura, unity, trackblazer; G4: grand_masters; their screens are
    # unverified: they pause)
    scenario: Literal["grand_concert", "ura", "unity", "trackblazer", "grand_masters"] = "grand_concert"
    confirm_commits: bool = False  # true = pause before every commit, the decision in the reason (a watch-it mode)
    use_alarm_clocks: bool = True  # alarm clocks may be spent on a retry (carats never are)
    buy_skills: bool = True  # spend skill points (M4.3, GC-SKILL-01); false = the skill list is only backed out of
    use_tp_items: bool = True  # a TP-short Home drinks a Toughness 30 (never carats)
    guest_legacy: bool = False  # Auto-Select with "Include guests" at every start: a followed trainer's legacy (monies)
    sim_skills: bool = True  # value skills by simulated length gain too (M5, uma-skill-tools); false = rating only
    # speed (owner 2026-11-17: shorten a career; each switch can be turned off alone)
    skip_empty_lessons: bool = False  # skip a Lessons visit the last empty visit's shop says can't buy anything
    skill_visit_points: int = Field(600, ge=100, le=9999)  # skill points that open the list after the last Inspiration
    # the other four facilities from the packets when they agree with the one on screen (needs packets.read_state)
    packet_facilities: bool = False
    # each trainee's own deck (data/trainee_decks.json, docs/reference/trainee-runs.md): the career starter pages to it
    # by name on Support Formation. Off until the owner has set the decks up and named them (owner 2026-11-22)
    select_deck: bool = False
    # CM-mode career (CM23 C4, umabot/meta/cm/mode.py): a CM plan (config/cm/cm<N>.yaml) makes every career a CM one:
    # the slot's stat targets and skill list, target value all career. `cm_slot` is 1-based (None: the first slot that
    # names the trainee). None = rating careers, as before
    cm_plan: Path | None = None
    cm_slot: int | None = Field(None, ge=1, le=3)


class PacketsConfig(_Section):
    """Packet recording from the CarrotBlender plugin (owner-approved 2026-11-14); redacted, never raw."""

    enabled: bool = False  # true = `umabot run` records packets.jsonl in the run folder alongside the bot
    port: int = Field(17229, ge=1, le=65535)  # UDP port on 127.0.0.1 the plugin sends to
    read_state: bool = False  # true = also log each turn state read from the packets (decides nothing yet)


class TelemetryConfig(_Section):
    """What a run records about itself."""

    # speed roadmap S0: per-step phase times (capture, classify, read, decide, guard, input, wait) in the run folder's
    # timing.jsonl; `umabot timing` reports them. It reads and decides nothing (proved on the replay set)
    timing: bool = False


class DailiesConfig(_Section):
    """Between careers, once a game day (M7 dailies, plan 2026-11-21-m7-dailies): every switch off until the owner
    turns it on. Nothing is ever bought: RP restore, ticket purchase and the post-race sale are always declined."""

    team_trials: bool = (
        False  # play the day's Team Trials runs until the RP is gone (Race Again, then "restore RP?" No)
    )
    banner: int = Field(2, ge=1, le=3)  # which of the three opponent banners (owner 2026-11-21: the middle one)
    daily_races: bool = False  # spend the free daily race tickets on Moonlight Sho (Monies), the topmost unlocked row
    # the veteran the game has selected for the daily race must be this one (the bot never changes the pick; a
    # different name pauses). None = the daily races pause at Runner Selection until it is set
    runner: str | None = None
    collect: bool = False  # the gift box's Collect All, then every mission tab's (receive only; carats included)


class UmabotConfig(_Section):
    safety: SafetyConfig = SafetyConfig()
    input: InputConfig = InputConfig()
    capture: CaptureConfig = CaptureConfig()
    game: GameConfig = GameConfig()
    paths: PathsConfig = PathsConfig()
    notify: NotifyConfig = NotifyConfig()
    watchdog: WatchdogConfig = WatchdogConfig()
    nav: NavConfig = NavConfig()
    recovery: RecoveryConfig = RecoveryConfig()
    career: CareerConfig = CareerConfig()
    packets: PacketsConfig = PacketsConfig()
    telemetry: TelemetryConfig = TelemetryConfig()
    dailies: DailiesConfig = DailiesConfig()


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
