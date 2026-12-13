"""The `umabot` command line (typer)."""

from __future__ import annotations

import json
import os
import sqlite3
import statistics
import sys
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal, NoReturn

import cv2
import typer

import umabot
from umabot.core.config import ROOT, ConfigError, UmabotConfig, load_config
from umabot.core.geometry import NormPoint, ref_to_norm
from umabot.device.calibrate import CalibrationError
from umabot.device.port import Device, Frame, GameLifecycle, GameUnavailable, Key, StopRequested
from umabot.navigation.actor import Actor
from umabot.navigation.graph import LABEL_ONLY, REGISTRY_SCREENS
from umabot.perception.classify.screens import Screen
from umabot.perception.dataset import Dataset
from umabot.perception.ocr.rapid import Ocr
from umabot.policy.trainees.plan import TraineeError, TraineePlan, find_plan, load_plans
from umabot.supervisor import wiring
from umabot.supervisor.bot import GoPolicy, HoldPolicy, LiveFault, Policy, TourPolicy
from umabot.supervisor.heartbeat import Heartbeat, rss_mb
from umabot.supervisor.instance import LOCK_OWNER_ENV, AlreadyRunning, held_for_me, single_instance
from umabot.telemetry.log import RunContext, new_run
from umabot.telemetry.rundb import RunDb, read_only_uri

if TYPE_CHECKING:
    from umabot.device.packets import PacketCapture
    from umabot.device.steam.device import SteamDevice
    from umabot.perception.bench import BenchReader
    from umabot.perception.classify.screens import ScreenGuess
    from umabot.supervisor.replay_run import ReplayResult
    from umabot.supervisor.watchdog import Child

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Umabot: Umamusume Career bot (Steam).")

ConfigOpt = Annotated[Path, typer.Option("--config", help="Path to umabot.yaml")]
CmOpt = Annotated[
    Path | None,
    typer.Option("--cm", help="CM-mode careers for this Champions Meeting plan (config/cm/cm<N>.yaml; CM23 C4)"),
]
CmSlotOpt = Annotated[
    int | None, typer.Option("--cm-slot", min=1, max=3, help="The plan slot (1-3; default: the first naming her)")
]


LiveOpt = Annotated[bool, typer.Option("--live", help="Really click (needs safety.dry_run: false)")]
ResumeOpt = Annotated[bool, typer.Option("--resume", help="Continue the career in the run DB (watchdog restarts)")]
HeartbeatOpt = Annotated[Path | None, typer.Option("--heartbeat", help="Heartbeat file (the watchdog sets it)")]
FaultOpt = Annotated[
    str | None,
    typer.Option(
        "--fault",
        help="Live test fault KIND@S\\[/R]: closed@40 closes the game at 40 s (needs --live), "
        "closed@1800/1800 every 30 min, hang@30 stops the main loop at 30 s. Not injected with --resume.",
    ),
]
DEFAULT_CONFIG = ROOT / "config" / "umabot.yaml"
RUNS_DIR_OVERRIDE: Path | None = None  # tests point run folders (and the run DB) somewhere temporary
DATASETS_DIR_OVERRIDE: Path | None = None  # and the frame dataset
BOT_LOCK = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "umabot" / "bot.lock"
APPROVAL_TOKEN = ROOT / "config" / "live_approval.json"  # E9: the owner's one-run approval (git-ignored)
APPROVAL_KEYS: Path | None = None  # the approval key's folder; None = %LOCALAPPDATA%\umabot (tests use a temp one)
LIVE_REFUSED = "Live clicks are off (safety.dry_run is true in config/umabot.yaml)."
CLOSED_NEEDS_LIVE = "--fault closed needs --live (it closes the real game)."
NEW_CAREER_NEEDS = "--new-career needs --trainee CARD and --live (starting a career spends 30 TP)."
NO_GAME = "Umamusume window not found. Start the game first (with --live the bot starts it through Steam)."
NAVIGABLE = tuple(s for s in Screen if s not in LABEL_ONLY and s not in REGISTRY_SCREENS)


class GameNotFound(Exception):
    """The Umamusume window isn't open."""


@dataclass
class Session:
    device: Device
    actor: Actor
    close: Callable[[], None]
    stopped: Callable[[], bool] = lambda: False  # the stop key was pressed
    paused: Callable[[], bool] = lambda: False  # the pause key holds the bot (the heartbeat reports it)
    lifecycle: GameLifecycle | None = None  # closing and starting the game (the bot commands' recovery)
    reconnect: Callable[[], None] | None = None  # opens capture and input again on a relaunched game


class _GuardedDevice:
    """A SteamDevice whose capture errors on a window that is going or coming (a destroyed handle, a frame that can't
    be calibrated yet) are `GameUnavailable`, so recovery retries instead of the bot crashing."""

    def __init__(self, dev: SteamDevice, errors: tuple[type[BaseException], ...]) -> None:
        self.dev = dev
        self.errors = errors

    @property
    def last_click_t(self) -> float | None:
        return self.dev.last_click_t

    @last_click_t.setter
    def last_click_t(self, t: float | None) -> None:
        self.dev.last_click_t = t

    def frame(self) -> Frame:
        try:
            return self.dev.frame()
        except GameUnavailable:
            raise
        except self.errors as e:
            raise GameUnavailable(f"no usable frame: {e}") from e

    def click(self, p: NormPoint, label: str) -> None:
        self.dev.click(p, label)

    def drag(self, start: NormPoint, end: NormPoint, label: str) -> None:
        self.dev.drag(start, end, label)

    def key(self, key: Key, label: str) -> None:
        self.dev.key(key, label)

    def is_foreground(self) -> bool:
        return self.dev.is_foreground()


def game_lifecycle(cfg: UmabotConfig, live: bool) -> GameLifecycle:
    """Closing and starting the game through Steam; a dry run (`live` False) only logs it (tests replace this)."""
    from umabot.device.steam.lifecycle import SteamLifecycle

    return SteamLifecycle(cfg.game, live=live, log=typer.echo)


def open_session(cfg: UmabotConfig, live: bool) -> Session:
    """Wire the real Steam device behind a `DeviceHandle`: a relaunched game is a new window, so `reconnect` opens
    capture and input again. The pause/stop key listener stays outside the handle (a reconnect never resets the keys).
    `live` is only honoured when the config allows it (checked by the caller too); the lifecycle is live only then."""
    import win32gui

    from umabot.device.handle import DeviceHandle
    from umabot.device.steam.capture import Capturer, FrameSource, PrintWindowSource, WgcSource
    from umabot.device.steam.device import ScreenMouse, SteamDevice
    from umabot.device.steam.hotkeys import Controls
    from umabot.device.steam.input import DryRunMouse, SendInputMouse
    from umabot.device.steam.plugin_input import make_tapper
    from umabot.device.steam.window import GameWindow
    from umabot.perception.match.templates import TemplateLibrary
    from umabot.perception.ocr.rapid import Ocr

    if GameWindow.find(cfg.game) is None:
        raise GameNotFound(NO_GAME)
    live_ok = live and not cfg.safety.dry_run
    # A window that is going or coming: a destroyed handle (pywintypes.error), a frame that can't be calibrated yet.
    errors: tuple[type[BaseException], ...] = (CalibrationError, OSError, win32gui.error)
    setup_errors: tuple[type[BaseException], ...] = (*errors, RuntimeError)  # + WGC refusing a window
    controls = Controls(cfg.safety.pause_key, cfg.safety.stop_key, log=typer.echo)

    def open_device() -> tuple[Device, Callable[[], None]]:
        window = GameWindow.find(cfg.game)
        if window is None:
            raise GameUnavailable("no game window yet")
        try:
            fallback = PrintWindowSource(window)
            wgc = WgcSource(window) if cfg.capture.backend == "wgc" else None
        except setup_errors as e:
            raise GameUnavailable(f"can't capture the game window yet: {e}") from e
        primary: FrameSource = wgc if wgc is not None else fallback
        capturer = Capturer(window, primary, fallback, cfg.capture, log=typer.echo)
        mouse: ScreenMouse
        if live_ok:
            mouse = SendInputMouse(window, cfg.safety, cfg.input, controls, log=typer.echo)
            if cfg.input.backend == "plugin":
                # Taps go through the Hachimi plugin; the mouse object stays for Escape, drags and the fallback.
                mouse = make_tapper(window, cfg.input, controls, mouse, log=typer.echo)
        else:
            mouse = DryRunMouse(log=lambda s: typer.echo(f"{s} (dry run)"))
        device = SteamDevice(window, capturer, mouse, cfg.input, ref_width=cfg.game.ref_width)
        if wgc is not None:
            time.sleep(0.3)  # let the first WGC frame arrive
        return _GuardedDevice(device, errors), (wgc.close if wgc is not None else lambda: None)

    controls.start_listener()
    try:
        handle = DeviceHandle(open_device)
    except BaseException:
        controls.stop_listener()
        raise
    templates = cfg.paths.templates_dir if cfg.paths.templates_dir.is_absolute() else ROOT / cfg.paths.templates_dir
    actor = Actor(
        handle,
        TemplateLibrary(templates),
        Ocr(),
        log=typer.echo,
        settle_s=cfg.input.post_click_settle_s,
        max_wait_s=cfg.input.frame_wait_s,
    )

    def close() -> None:
        controls.stop_listener()
        handle.close()

    return Session(
        device=handle,
        actor=actor,
        close=close,
        stopped=lambda: controls.stopped,
        paused=lambda: controls.paused,
        lifecycle=game_lifecycle(cfg, live_ok),
        reconnect=handle.reconnect,
    )


def _load(path: Path) -> UmabotConfig:
    try:
        return load_config(path)
    except ConfigError as e:
        typer.echo(str(e))
        raise typer.Exit(1) from e


def _runs_dir(cfg: UmabotConfig) -> Path:
    if RUNS_DIR_OVERRIDE is not None:
        return RUNS_DIR_OVERRIDE
    return cfg.paths.runs_dir if cfg.paths.runs_dir.is_absolute() else ROOT / cfg.paths.runs_dir


def _session(cfg: UmabotConfig, live: bool) -> Session:
    try:
        return open_session(cfg, live)
    except (GameNotFound, GameUnavailable) as e:
        typer.echo(str(e))
        raise typer.Exit(1) from e


def _run_db(cfg: UmabotConfig) -> Path:
    """The run DB; inside the overridden runs folder when tests set one (never the real runs/umabot.sqlite)."""
    if RUNS_DIR_OVERRIDE is not None:
        return RUNS_DIR_OVERRIDE / cfg.paths.run_db.name
    p = cfg.paths.run_db
    return p if p.is_absolute() else ROOT / p


def _run_log(run: RunContext, name: str = "log.jsonl", echo_prefix: str = "") -> Callable[[str], None]:
    """One JSON line per message in the run folder (`ts`, `run_id`, `msg`), echoed to the console."""
    path = run.dir / name

    def log(msg: str) -> None:
        line = json.dumps({"ts": datetime.now().isoformat(timespec="milliseconds"), "run_id": run.run_id, "msg": msg})
        try:
            with path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError as e:
            typer.echo(f"(log write failed: {e})")
        typer.echo(echo_prefix + msg)

    return log


def _fault(text: str | None, live: bool) -> LiveFault | None:
    """The --fault option, or the refusal message as `ValueError`."""
    if text is None:
        return None
    try:
        fault = LiveFault.parse(text)
    except ValueError as e:
        raise ValueError(f"--fault: {e}") from e
    if fault.kind == "closed" and not live:
        raise ValueError(CLOSED_NEEDS_LIVE)
    return fault


def _ensure_game(cfg: UmabotConfig, live_ok: bool, heartbeat: Heartbeat, log: Callable[[str], None]) -> bool:
    """No game window: a live run starts the game through Steam and waits up to launch_timeout_s for its window,
    beating the heartbeat (a watchdog restart after a game crash must not die on a missing window); a dry run stops.
    True when this call launched the game."""
    lc = game_lifecycle(cfg, live_ok)
    if lc.running():
        return False
    if not live_ok:
        typer.echo(NO_GAME)
        raise typer.Exit(1)
    log(f"no game window: starting the game through Steam (waiting up to {cfg.game.launch_timeout_s:g} s)")
    lc.launch()
    deadline = time.monotonic() + cfg.game.launch_timeout_s
    while True:
        t = time.monotonic()
        step = min(cfg.recovery.beat_every_s, max(0.0, deadline - t))
        if lc.wait_window(step):
            log("the game window is there")
            return True
        rest = step - (time.monotonic() - t)
        if rest > 0:  # it said no before its timeout: don't spin
            time.sleep(rest)
        heartbeat.beat("launching", None)
        if time.monotonic() >= deadline:
            typer.echo(f"no game window within {cfg.game.launch_timeout_s:g} s of starting the game")
            raise typer.Exit(1)


def _wait_until_drawing(session: Session, cfg: UmabotConfig, heartbeat: Heartbeat, log: Callable[[str], None]) -> None:
    """A game this command just launched draws blank frames while it boots (live 2026-11-13: the first blank frame
    sent recovery to RESTART, closing the game it had just started). Wait for a usable frame up to
    recovery.boot_timeout_s, beating the heartbeat, as the restart rung's boot does; after that the bot starts anyway,
    so a game stuck blank still gets recovery's restart. The stop key ends the wait."""
    deadline = time.monotonic() + cfg.recovery.boot_timeout_s
    last = "no frame tried"
    while not session.stopped():
        try:
            session.device.frame()
            log("the game is drawing")
            return
        except GameUnavailable as e:
            last = str(e)
        heartbeat.beat("launching", None)
        if time.monotonic() >= deadline:
            log(f"no usable frame {cfg.recovery.boot_timeout_s:g} s after the launch ({last}); starting the bot anyway")
            return
        time.sleep(cfg.nav.poll_s)


def _bot_command(
    make_policy: Callable[[Callable[[str], None]], Policy] | None,
    *,
    cfg: UmabotConfig,
    live: bool,
    resume: bool,
    heartbeat: Path | None,
    fault: LiveFault | None,
    note: str,
    trainee: TraineePlan | None = None,
    config_file: Path | None = None,
    new_career: bool = False,
    make_policy_for: Callable[[RunContext, Session, Callable[[str], None]], Policy] | None = None,
    career_run: bool = True,
) -> NoReturn:
    """Run one bot command and exit with its `ExitCode` (call 6: the watchdog restarts none of OK, PAUSED, OWNER,
    STOPPED). Refusals happen before this (exit 1, nothing opened). Everything is logged to `<run>/log.jsonl`.
    `new_career`: the career starter (umabot/policy/start.py) walks Home to Start Career! first.
    `make_policy_for`: a policy that needs this run's folder and the session's templates and OCR (the dailies)."""
    from umabot.platform.checkup import raise_own_priority

    run = new_run(_runs_dir(cfg))
    log = _run_log(run)
    live_ok = live and not cfg.safety.dry_run
    log(f"umabot {note}: run {run.run_id} ({'LIVE' if live_ok else 'dry run'}{', resuming' if resume else ''})")
    log(f"umabot {note}: bot priority {raise_own_priority() or 'unchanged'}")  # the fix prompt's Windows tuning
    hb = Heartbeat(heartbeat if heartbeat is not None else run.dir / "heartbeat.json", log=log)
    hb.start(cfg.watchdog.beat_s)
    packets = _start_packets(cfg, run, log, resume=resume)
    try:
        launched = _ensure_game(cfg, live_ok, hb, log)
        session = _session(cfg, live)
        hb.paused = session.paused
        if launched:
            _wait_until_drawing(session, cfg, hb, log)
        try:
            policy = make_policy(log) if make_policy is not None else None
            if make_policy_for is not None:
                policy = make_policy_for(run, session, log)
            policy_for = (
                None
                if trainee is None
                else _career_policy_for(cfg, run, trainee, session, live_ok, log, config_file, resume, new_career)
            )

            bot = wiring.build_bot(
                cfg, session, policy, run, resume, fault, heartbeat=hb, db_path=_run_db(cfg), log=log, note=note,
                policy_for=policy_for, career_run=career_run,
            )  # fmt: skip
            try:
                code = bot.run(resume)
            finally:
                bot.db.close()
        finally:
            session.close()
    finally:
        if packets is not None:
            packets.stop()
        hb.stop()
    raise typer.Exit(int(code))


_PACKET_TURNS: list[Any] = [None]  # this run's PacketTurnReader once packets are read (packets.read_state)


def _packet_turn() -> Any:
    """The newest turn state the packets carried this run, or None."""
    reader = _PACKET_TURNS[0]
    return None if reader is None else reader.latest


def _with_legacy_store(
    on_record: Callable[[dict[str, Any]], None] | None, path: Path, log: Callable[[str], None]
) -> Callable[[dict[str, Any]], None]:
    """`on_record`, and every record that carries legacies (own veterans, followed trainers' shared ones) into the
    local legacy store (Set up build); a store failure never reaches the capture."""
    from umabot.legacy.store import LegacyStore, legacies_from_record

    stores: list[LegacyStore] = []

    def both(rec: dict[str, Any]) -> None:
        if on_record is not None:
            on_record(rec)
        try:
            if not stores:
                stores.append(LegacyStore(path))
            store = stores[0]
            legs = legacies_from_record(rec)
            if legs:
                store.update(legs)
                log(f"packets: legacy store: {len(legs)} {'own' if legs[0].own else 'guest'} legacies")
        except Exception as e:  # the capture must go on, whatever the store does
            log(f"packets: legacy store update failed ({e})")

    return both


def _start_packets(
    cfg: UmabotConfig, run: RunContext, log: Callable[[str], None], resume: bool = False
) -> PacketCapture | None:
    """With `packets.enabled`, record the plugin's packets to `<run>/packets.jsonl` beside the bot. Never fatal: a
    taken port only means no recording. With `packets.read_state` each turn state read is logged too; no decision
    uses the packets yet (the screen readers stay the source)."""
    if not cfg.packets.enabled:
        return None
    from umabot.device.packets import FILE_NAME, PacketCapture
    from umabot.device.packets.turn import PacketTurnReader, describe

    on_record = None
    if cfg.packets.read_state:
        reader = PacketTurnReader(log=lambda s: log(f"packets: {s}"))
        _PACKET_TURNS[0] = reader  # the career policy reads `latest` (career.packet_facilities)
        if resume:  # in the middle of a turn the game sends nothing until its next server call (live 2026-11-22)
            from umabot.device.packets.turn import seed_from_previous

            seeded = seed_from_previous(reader, run.dir.parent, run.dir)
            if seeded is not None and reader.latest is not None:
                log(f"packets: seeded from {seeded.parent.name}: turn {reader.latest.turn}")

        def on_record(rec: dict[str, Any]) -> None:
            pt = reader.feed(rec)
            if pt is not None:
                log(f"packets: {describe(pt)}")

    feed = _with_legacy_store(on_record, ROOT / "data" / "legacies.local.json", log)
    cap = PacketCapture(run.dir / FILE_NAME, cfg.packets.port, on_record=feed, log=lambda s: log(f"packets: {s}"))
    try:
        cap.start()
    except OSError as e:
        log(f"packets: can't listen on 127.0.0.1:{cfg.packets.port} ({e}); not recording")
        return None
    log(f"packets: recording to {cap.recorder.path}")
    return cap


def _career_policy_for(
    cfg: UmabotConfig,
    run: RunContext,
    trainee: TraineePlan,
    session: Session,
    live_ok: bool,
    log: Callable[[str], None],
    config_file: Path | None,
    resume: bool = False,
    new_career: bool = False,
) -> Callable[[RunDb], Policy]:
    """The career policy for `build_bot`, which builds it once the run DB is open. Without live input it is shadow.
    On `--resume` the first commit goes through `career.confirm_commits` without a pause: resuming is the approval.
    `new_career`: the career starter wraps it (a watchdog restart adds --resume: the career it started plays on)."""
    ocr = session.actor.ocr if isinstance(session.actor.ocr, Ocr) else Ocr()

    def build(db: RunDb) -> Policy:
        career = _career(db)
        if not new_career:
            return career
        from umabot.legacy.builds import build_plan_for
        from umabot.policy.start import StartPolicy, real_start_readers, trainee_deck
        from umabot.supervisor.notify import build_notifiers

        readers = real_start_readers(session.actor.lib, ocr)
        notifier = build_notifiers(cfg.notify, run.dir, log=log)
        return StartPolicy(
            career,
            trainee,
            readers,
            run.dir,
            scenario=cfg.career.scenario,
            resumed=resume,
            use_tp_items=cfg.career.use_tp_items,
            guest_legacy=cfg.career.guest_legacy,
            log=log,
            deck=trainee_deck(trainee.card) if cfg.career.select_deck else None,
            record_deck=db.set_deck,  # careers.deck: reports and calibration split by deck (master prompt R-1)
            # Set up build (config/builds.json, written by the app): ranked from the legacy store at Legacy Select
            build_targets=lambda: build_plan_for(trainee.card),
            notify=lambda text: notifier.notify("Umabot", text, "warning"),
        )

    def _career(db: RunDb) -> Policy:
        extra = {} if config_file is None else {"config_file": config_file}
        return wiring.career_policy(
            cfg,
            db,
            run,
            trainee,
            session.actor.lib,
            ocr,
            shadow=not live_ok,
            approved_commits=int(resume),
            log=log,
            # packets: facilities only with career.packet_facilities; the legacy record (CM23 C3) with read_state
            packet_turn=_packet_turn if cfg.packets.read_state else None,
            **extra,
        )

    return build


def _refuse(msg: str) -> NoReturn:
    typer.echo(msg)
    raise typer.Exit(1)


def _take_live_lock() -> None:
    """One live bot at a time, for every command that sends input (live 2026-11-15: two bots on one game fought over
    the training screen). Held until this process ends (the OS frees it then, crash or not); tests keep their own
    beside their runs. A `run --live` / `dailies --live` child of `umabot loop` goes on without it: the loop holds it
    for them (supervisor/instance.py held_for_me)."""
    if held_for_me():
        return
    lock = single_instance(RUNS_DIR_OVERRIDE / "bot.lock" if RUNS_DIR_OVERRIDE is not None else BOT_LOCK)
    try:
        lock.__enter__()
    except AlreadyRunning as e:
        _refuse(f"{e}: one live bot at a time")
    require_live_approval()


def require_live_approval() -> None:
    """E9: a live command goes on only with the owner's one-run approval token, used up here (supervisor/approval.py),
    or as the child of a loop or watchdog that used one. Refuses (exit 1) before anything reaches the game. Having
    used it, this process names itself for its own children (UMABOT_APPROVAL_OWNER)."""
    from umabot.supervisor import approval

    if not approval.approved_by_parent():
        keys = APPROVAL_KEYS if APPROVAL_KEYS is not None else approval.default_key_dir()
        try:
            got = approval.consume(APPROVAL_TOKEN, keys, now=approval.now())
        except approval.ApprovalRefused as e:
            _refuse(
                f"live run refused: {e}. The owner approves one live run with `umabot approve-live` in a terminal "
                "(or the app's Go Live)."
            )
        left = (float(got["expires"]) - approval.now()) / 3600
        typer.echo(f"live approval used (it had {left:.1f} h left); the next live run needs a new one")
    os.environ[approval.APPROVAL_OWNER_ENV] = str(os.getpid())


def _stdin_is_terminal() -> bool:
    return sys.stdin is not None and sys.stdin.isatty()


@app.command("approve-live")
def approve_live(
    hours: Annotated[float, typer.Option(help="Hours the approval stays good (the first live run uses it up)")] = 12.0,
) -> None:
    """The owner's yes for ONE live run (E9): writes config/live_approval.json, signed with this PC's key. Run it
    yourself in a terminal; it asks you to type yes. The next `--live` command, `umabot loop` or `umabot watch` uses
    it up (a loop keeps it for all its careers)."""
    from umabot.supervisor import approval

    if not _stdin_is_terminal():
        _refuse("approve-live needs a person at a terminal (stdin is not a terminal): run it yourself")
    typer.echo(f"This allows ONE live run of the bot on your game (the approval expires in {hours:g} h).")
    answer = typer.prompt("Type yes to approve", default="", show_default=False)
    if answer.strip().lower() != "yes":
        _refuse("not approved (nothing written)")
    keys = APPROVAL_KEYS if APPROVAL_KEYS is not None else approval.default_key_dir()
    try:
        data = approval.issue(APPROVAL_TOKEN, keys, hours=hours, now=approval.now())
    except ValueError as e:
        _refuse(str(e))
    until = datetime.fromtimestamp(float(data["expires"])).strftime("%Y-%m-%d %H:%M")
    typer.echo(f"approved: one live run, until {until} ({APPROVAL_TOKEN})")


def _bot_options(config: Path, live: bool, fault: str | None) -> tuple[UmabotConfig, LiveFault | None]:
    cfg = _load(config)
    if live and cfg.safety.dry_run:
        _refuse(LIVE_REFUSED)
    try:
        return cfg, _fault(fault, live)
    except ValueError as e:
        _refuse(str(e))


def spawn_bot(argv: list[str]) -> Child:
    """Start one bot process for the watchdog (tests replace this)."""
    from umabot.supervisor.watchdog import spawn_process

    return spawn_process(argv)


def utf8_console(stream: object) -> None:
    """Make a console stream take any text: a piped stdout on Windows is cp1252, and skill and trainee names carry
    ○ ☆ ♪ (live 2026-11-16 the loop's child run died echoing "Sunny Days ○"). The log file is the record; the
    console copy is UTF-8, with anything unwritable replaced."""
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="replace")


@app.callback()
def main() -> None:
    """Umabot: Umamusume Career bot (Steam)."""
    utf8_console(sys.stdout)
    utf8_console(sys.stderr)


@app.command()
def version() -> None:
    """Print the bot's version."""
    typer.echo(f"umabot {umabot.__version__}")


@app.command()
def calibrate(config: ConfigOpt = DEFAULT_CONFIG) -> None:
    """Find the game window, detect the game area and save the frame used."""
    cfg = _load(config)
    s = _session(cfg, live=False)
    try:
        f = s.device.frame()
    except (CalibrationError, GameUnavailable) as e:
        typer.echo(f"calibration failed: {e}")
        raise typer.Exit(1) from e
    finally:
        s.close()
    c, g = f.viewport.client, f.viewport.game
    typer.echo(f"client {c.left},{c.top} {c.width}x{c.height}")
    typer.echo(f"game {g.left},{g.top} {g.width}x{g.height}")
    typer.echo(f"scale {g.width / cfg.game.ref_width:.3f}")
    run = new_run(_runs_dir(cfg))
    cv2.imwrite(str(run.dir / "calibrate.png"), f.image)
    typer.echo(f"frame saved: {run.dir / 'calibrate.png'}")


@app.command("bench-capture")
def bench_capture(seconds: float = 5.0, config: ConfigOpt = DEFAULT_CONFIG) -> None:
    """Measure capture speed: distinct frames per second, frame age at hand-out, RAM."""
    cfg = _load(config)
    s = _session(cfg, live=False)
    seen: set[float] = set()
    ages: list[float] = []
    try:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            f = s.device.frame()
            ages.append(max(0.0, (time.monotonic() - f.t) * 1000))
            seen.add(f.t)
            time.sleep(0.005)
    except (CalibrationError, GameUnavailable) as e:
        typer.echo(f"capture failed: {e}")
        raise typer.Exit(1) from e
    finally:
        s.close()
    p95 = statistics.quantiles(ages, n=20)[-1] if len(ages) >= 2 else ages[0]
    typer.echo(f"fps {len(seen) / seconds:.1f} (target {cfg.capture.min_fps:.0f})")
    typer.echo(f"frame age p50 {statistics.median(ages):.0f} ms, p95 {p95:.0f} ms")
    typer.echo(f"RAM {rss_mb():.0f} MB")


@app.command(context_settings={"ignore_unknown_options": True})
def watch(
    args: Annotated[list[str], typer.Argument(help="The bot command and its options, after --")],
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Run a bot command under the watchdog: `umabot watch -- tour --live`. Restarts it (with --resume) when it
    crashes, hangs or uses too much RAM; never after a pause, an owner stop or the stop key. The bot gets this
    command's --config unless it names its own. A command the bot would refuse at once (--live while dry_run is on,
    a bad --fault) is refused here, before any bot starts: a restart can't fix it."""
    from umabot.supervisor.notify import build_notifiers
    from umabot.supervisor.watchdog import Watchdog

    cfg = _load(config)
    refused = _preflight(args, config)
    if refused is not None:
        _refuse(refused)
    if _has_option(args, "--live") or (args and args[0] == "loop"):
        require_live_approval()  # E9: the watchdog uses the approval up for its whole run; its children go on under it
    run = new_run(_runs_dir(cfg))
    heartbeat = run.dir / "heartbeat.json"
    log = _run_log(run, "watchdog.jsonl", echo_prefix="watchdog: ")
    base = [sys.executable, "-m", "umabot.cli", *args, "--heartbeat", str(heartbeat)]
    if not _has_option(args, "--config"):
        base += ["--config", str(config)]  # the bot reads the config the watchdog read

    def spawn(resume: bool) -> Child:
        return spawn_bot([*base, "--resume"] if resume and "--resume" not in args else base)

    log(f"watching: {' '.join(args)} (run folder {run.dir})")
    notifier = build_notifiers(cfg.notify, run.dir, log=log)
    code = Watchdog(spawn, heartbeat, cfg.watchdog, notifier, log=log).run()
    raise typer.Exit(int(code))


def _has_option(args: list[str], name: str) -> bool:
    return any(a == name or a.startswith(name + "=") for a in args)


def _option_value(args: list[str], name: str) -> str | None:
    for i, a in enumerate(args):
        if a == name and i + 1 < len(args):
            return args[i + 1]
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return None


def _preflight(args: list[str], config: Path) -> str | None:
    """The refusal a watched bot command would hit at once, or None."""
    own = _option_value(args, "--config")
    try:
        cfg = load_config(Path(own) if own is not None else config)
    except ConfigError as e:
        return str(e)
    live = _has_option(args, "--live")
    if live and cfg.safety.dry_run:
        return LIVE_REFUSED
    try:
        _fault(_option_value(args, "--fault"), live)
    except ValueError as e:
        return str(e)
    return None


@app.command()
def digest(
    hours: Annotated[float, typer.Option(help="How far back to look")] = 12.0,
    send: Annotated[bool, typer.Option(help="Also send it through the notifiers (toast, phone)")] = False,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """E10: the morning digest of the last N hours (careers, pauses, restarts, blind event picks), from the run DB."""
    from umabot.supervisor.digest import night_digest
    from umabot.supervisor.notify import build_notifiers

    cfg = _load(config)
    db = _run_db(cfg)
    if not db.exists():
        _refuse(f"no run DB at {db}")
    now = time.time()
    text = night_digest(db, since_t=now - hours * 3600, now=now)
    typer.echo(text)
    if send:
        run = new_run(_runs_dir(cfg))
        build_notifiers(cfg.notify, run.dir, log=typer.echo).notify("Umabot morning digest", text, "info")


@app.command()
def notify(text: str, config: ConfigOpt = DEFAULT_CONFIG) -> None:
    """Send one notification through the configured notifiers (Windows toast, the run log, Discord if set)."""
    from umabot.supervisor.notify import build_notifiers

    cfg = _load(config)
    run = new_run(_runs_dir(cfg))
    build_notifiers(cfg.notify, run.dir, log=typer.echo).notify("Umabot", text, "info")
    typer.echo(f"sent; logged in {run.dir / 'notifications.jsonl'}")


@app.command("loop")
def loop_cmd(
    trainee: Annotated[
        list[str],
        typer.Option("--trainee", help="A trainee card; give it several times and new careers take them in turn"),
    ],
    careers: Annotated[int, typer.Option("--careers", min=1, help="Stop after this many finished careers")] = 1000,
    resume: Annotated[bool, typer.Option("--resume", help="Start by resuming the career in progress")] = False,
    config: ConfigOpt = DEFAULT_CONFIG,
    heartbeat: HeartbeatOpt = None,
    cm: CmOpt = None,
    cm_slot: CmSlotOpt = None,
) -> None:
    """Back-to-back careers: `umabot run --live` again and again (a new career after each finished one), resuming
    after routine stops (the restart budget, TP short, focus), waiting for the owner to close a carat Rewards popup
    after a career, and stopping with a notification for anything else (umabot/supervisor/career_loop.py). Needs
    safety.dry_run: false in the config, like `umabot run --live`; the loop never edits a config."""
    import subprocess
    import sys

    from umabot.supervisor.career_loop import CareerLoop, RunResult, exit_line, keep_output
    from umabot.supervisor.notify import build_notifiers

    cfg = _load(config)
    if cfg.safety.dry_run:
        _refuse(LIVE_REFUSED)
    _take_live_lock()  # for the whole loop; its own children go on under it (child_env)
    child_env = {**os.environ, LOCK_OWNER_ENV: str(os.getpid())}
    run = new_run(_runs_dir(cfg))
    log = _run_log(run, "loop.jsonl", echo_prefix="")
    notifier = build_notifiers(cfg.notify, run.dir, log=log)
    # Under `umabot watch -- loop ...` (overnight review 2026-11-26): the watchdog's heartbeat file. Each bot run the
    # loop starts writes it (its own progress); between runs and while the loop waits, the loop itself beats it, so a
    # long wait (TP, the restart budget) never looks like a hang.
    hb = Heartbeat(heartbeat, log=log) if heartbeat is not None else None
    if hb is not None:
        hb.start(cfg.watchdog.beat_s)
        hb.beat("loop", None)

    def loop_sleep(seconds: float) -> None:
        left = seconds
        while left > 0:
            if hb is not None:
                hb.beat("loop_wait", None)
            step = min(30.0, left)
            time.sleep(step)
            left -= step

    from umabot.supervisor.career_loop import (
        Rotation,
        career_in_progress,
        choose_start,
        in_progress_trainee,
        last_trainee,
    )
    from umabot.telemetry.rundb import RunDb

    def from_db[T](read: Callable[[RunDb], T]) -> T:
        db = RunDb(_run_db(cfg))
        try:
            return read(db)
        finally:
            db.close()

    rotation = Rotation(trainee)
    played: list[str | None] = [from_db(last_trainee)]  # the last trainee played, this loop or before it

    def card_for(new: bool) -> tuple[str | None, bool]:
        """(card, new?): a resume plays the career in progress's trainee, a new career the next in the rotation, and a
        resume with no career open in the run DB starts a new one (career_loop.choose_start)."""
        in_progress = None if new else from_db(in_progress_trainee)
        open_career = False if new else bool(from_db(career_in_progress))
        card, new = choose_start(rotation, played[0], new=new, in_progress=in_progress, open_career=open_career)
        if card is not None:
            played[0] = card
        return card, new

    from umabot.platform import checkup as ck

    for finding in ck.findings(ck.probe(cfg.game.window_title)) + _hygiene_findings(cfg):  # S18, E12: read-only
        log(f"loop: checkup: {finding}")
    runs_done = [0]  # bot runs this loop started (their outputs are kept as run-NN.out)

    def one(new: bool) -> RunResult:
        was_new = new
        card, new = card_for(new)
        if new and not was_new:
            log("loop: no career open in the run DB: starting a new one (Home pauses if the game has one in progress)")
        if card is None:
            text = "loop: a career is in progress but the run DB doesn't say whose; several cards rotate: not guessing"
            log(text)
            return RunResult(3, text)
        log(f"loop: {'a new career' if new else 'resuming'} with {card}")
        argv = [sys.executable, "-m", "umabot.cli", "run", "--live", "--trainee", card, "--config", str(config)]
        argv.append("--new-career" if new else "--resume")
        if heartbeat is not None:
            argv += ["--heartbeat", str(heartbeat)]
        argv += [*(["--cm", str(cm)] if cm is not None else []), *(["--cm-slot", str(cm_slot)] if cm_slot else [])]
        p = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", env=child_env)
        text = (p.stdout or "") + (p.stderr or "")
        runs_done[0] += 1
        kept = keep_output(run.dir, text, runs_done[0])
        log(f"loop: run exited {p.returncode}: {exit_line(p.stdout or '', p.stderr or '')} (output: {kept.name})")
        return RunResult(p.returncode, text)

    def carat_popup() -> bool:
        """Is the carat popup still up? Read-only (no input). Can't see the game (no window, no frame yet): keep
        waiting, never a click and never the end of the loop."""
        from umabot.navigation.carat_guard import carat_visible
        from umabot.perception.match.templates import TemplateLibrary

        try:
            s = open_session(cfg, False)
        except (GameNotFound, GameUnavailable) as e:
            log(f"loop: can't see the game while the carat popup is up ({e}): waiting")
            return True
        try:
            return carat_visible(s.device.frame(), TemplateLibrary(_templates_dir(cfg)))
        except GameUnavailable:
            return True  # can't see the game: keep waiting
        finally:
            s.close()

    def played_hours() -> float:
        """The bot's play time since local midnight, every run in the run DB (safety.daily_cap_hours)."""
        from datetime import datetime

        midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        db = RunDb(_run_db(cfg))
        try:
            return db.play_seconds_since(midnight) / 3600.0
        finally:
            db.close()

    def idle_seconds() -> float:
        """Seconds since the last keyboard or mouse input on this PC (GetLastInputInfo; the tick count wraps)."""
        from umabot.device.steam.input import SendInputSender

        s = SendInputSender()
        return ((s.now_ms() - s.last_input_ms()) & 0xFFFFFFFF) / 1000.0

    def run_dailies() -> int:
        """`umabot dailies --live` as a child, like a career's `run` (M7 dailies, plan Task 9)."""
        argv = [sys.executable, "-m", "umabot.cli", "dailies", "--live", "--config", str(config)]
        p = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", env=child_env)
        runs_done[0] += 1
        kept = keep_output(run.dir, (p.stdout or "") + (p.stderr or ""), runs_done[0])
        log(f"loop: dailies exited {p.returncode}: {exit_line(p.stdout or '', p.stderr or '')} (output: {kept.name})")
        return p.returncode

    from umabot.supervisor.dailies_day import game_day

    d = cfg.dailies
    dailies_on = d.team_trials or d.daily_races or d.collect
    out = CareerLoop(
        one,
        dailies=run_dailies if dailies_on else None,
        dailies_done=lambda day: from_db(lambda db: db.dailies_done(day)),
        game_day=lambda: game_day(time.time()),
        carat_popup=carat_popup,
        played_hours=played_hours,
        cap_hours=cfg.safety.daily_cap_hours,
        owner_idle_s=cfg.safety.owner_idle_resume_min * 60.0,
        idle_seconds=idle_seconds,
        summary=lambda: _last_summary(_run_db(cfg)),
        sleep=loop_sleep,
        notify=lambda text: notifier.notify("Umabot", text, "warning"),
        log=log,
        careers=careers,
        new=not resume,
        settle=lambda: _loop_settle(cfg, log),
        report=lambda line: notifier.notify("Umabot: career finished", line, "info"),
    ).run()
    typer.echo(f"loop: {out.finished} careers finished" + (f"; stopped: {out.stopped}" if out.stopped else ""))
    raise typer.Exit(0 if out.stopped is None else 3)


def _loop_settle(cfg: UmabotConfig, log: Callable[[str], None]) -> str:
    """E2: before the loop retries a child that never started: end a windowless game exe, wait for memory room."""
    try:
        lifecycle: object = game_lifecycle(cfg, not cfg.safety.dry_run)
    except Exception as e:  # no lifecycle (dry config, ...): memory only
        log(f"loop: no game lifecycle to look for a stuck game process: {e!r}")
        lifecycle = None
    return wiring.pc_settle(cfg, lifecycle, log).settle()


def _last_summary(db: Path) -> str | None:
    """The newest finished career's summary line (roadmap R0), for the loop's log and the phone (E10), with its blind
    event picks named (E7: an event the policy couldn't read, choice 1)."""
    from umabot.supervisor import digest
    from umabot.telemetry import career_report

    ids = career_report.finished_careers(db)
    if not ids:
        return None
    line = career_report.summary_line(career_report.career_summary(db, ids[0]))
    blind = digest.blind_picks(db, career=ids[0])
    return line + (f"; {blind} blind event pick{'' if blind == 1 else 's'}" if blind else "")


def _with_cm(cfg: UmabotConfig, cm: Path | None, slot: int | None) -> UmabotConfig:
    """The config with `--cm` / `--cm-slot` over `career.cm_plan` / `career.cm_slot`."""
    if cm is None and slot is None:
        return cfg
    plan = cm if cm is not None else cfg.career.cm_plan
    career = cfg.career.model_copy(
        update={"cm_plan": plan, "cm_slot": slot if slot is not None else cfg.career.cm_slot}
    )
    return cfg.model_copy(update={"career": career})


def _cm_plan(cfg: UmabotConfig, plan: TraineePlan) -> TraineePlan:
    """The trainee plan, made a CM-mode one when the config names a CM plan (umabot/meta/cm/mode.py)."""
    if cfg.career.cm_plan is None:
        return plan
    from umabot.meta.cm.mode import cm_career

    path = cfg.career.cm_plan if cfg.career.cm_plan.is_absolute() else ROOT / cfg.career.cm_plan
    cm = cm_career(plan, path, cfg.career.cm_slot)
    typer.echo(f"CM-mode career: {plan.card} for {path.name} (targets {cm.targets}; {len(cm.cm_skills)} CM skills)")
    return cm


@app.command("run")
def run_cmd(
    trainee: Annotated[
        str | None, typer.Option("--trainee", help="Play the career policy for this trainee card (default: hold)")
    ] = None,
    live: LiveOpt = False,
    resume: ResumeOpt = False,
    heartbeat: HeartbeatOpt = None,
    fault: FaultOpt = None,
    config: ConfigOpt = DEFAULT_CONFIG,
    new_career: Annotated[
        bool,
        typer.Option(
            "--new-career",
            help="Start a new career for --trainee first (Home, no career in progress, TP >= 30; needs --live)",
        ),
    ] = False,
    cm: CmOpt = None,
    cm_slot: CmSlotOpt = None,
) -> None:
    """Play. Without --trainee (M3): go to the Career turn screen and hold there, recording the turn. With --trainee
    CARD: the career policy plays that trainee's career (--live); without --live it is shadow mode: the policy decides
    on the live window and logs what it would do (decisions with shadow = 1), and sends no input at all. With
    --new-career (and --live) the bot starts that career itself from Home: the plan's scenario, the game's selected
    trainee (it must be CARD), legacies, the selected deck and the plan's borrowed card, then plays it (pauses where
    unsure: umabot/policy/start.py). An unknown, unused or ambiguous card is refused before anything opens. Exit
    codes: 0 done (shadow: stopped with the stop key), 3 paused (the owner is notified; continue with --resume), 4 the
    owner moved the mouse, 5 the stop key, 1 refused or crashed."""
    cfg, lf = _bot_options(config, live, fault)
    cfg = _with_cm(cfg, cm, cm_slot)
    if new_career and (trainee is None or not live):
        _refuse(NEW_CAREER_NEEDS)
    if live:
        _take_live_lock()
    if trainee is None:
        # shortcuts audit: this used to hold on the turn screen in silence, looking like a hang
        typer.echo(
            "no --trainee: the bot goes to the Career turn screen and holds there; it won't play. "
            'Give --trainee "<card>" to play a career.'
        )
        _bot_command(
            lambda log: HoldPolicy(), cfg=cfg, live=live, resume=resume, heartbeat=heartbeat, fault=lf, note="run"
        )
    try:
        plan = find_plan(load_plans(), trainee)
        plan = _cm_plan(cfg, plan)
    except (TraineeError, OSError, ValueError) as e:  # CMModeError is a ValueError
        _refuse(f"can't play {trainee!r}: {e}")
    if not live:
        _shadow_live(cfg, plan, config)
    _bot_command(
        None, cfg=cfg, live=live, resume=resume, heartbeat=heartbeat, fault=lf, note="run", trainee=plan,
        config_file=config, new_career=new_career,
    )  # fmt: skip


def _templates_dir(cfg: UmabotConfig) -> Path:
    return cfg.paths.templates_dir if cfg.paths.templates_dir.is_absolute() else ROOT / cfg.paths.templates_dir


def _shadow_live(cfg: UmabotConfig, plan: TraineePlan, config_file: Path) -> NoReturn:
    """`run --trainee CARD` without --live: the career policy decides on the live window and sends nothing (the
    session is opened without input; the loop only reads frames). Its decisions go to the main run DB with shadow = 1,
    on a career row noted `shadow` that is ended when the run stops, so a later `--resume` never picks it up."""
    from umabot.navigation.dialogs import DialogRegistry
    from umabot.policy.shadow import ShadowLoop

    run = new_run(_runs_dir(cfg))
    log = _run_log(run)
    log(f"umabot run: run {run.run_id} (SHADOW: no input is sent) for {plan.card}")
    _ensure_game(cfg, False, Heartbeat(run.dir / "heartbeat.json", log=log), log)  # a shadow run never launches it
    session = _session(cfg, live=False)
    try:
        lib = session.actor.lib
        ocr = session.actor.ocr if isinstance(session.actor.ocr, Ocr) else Ocr()
        registry = DialogRegistry.load(wiring.DIALOGS_YAML, lib.names(), log=log)
        perception = wiring.real_perception(cfg, lib, registry, ocr)
        db = RunDb(_run_db(cfg))
        try:
            career = db.open_career("shadow")
            try:
                policy = wiring.career_policy(
                    cfg, db, run, plan, lib, ocr, shadow=True, log=log, config_file=config_file
                )
                loop = ShadowLoop(
                    session.device,
                    perception,
                    policy,
                    career,
                    cfg.nav,
                    time.monotonic,
                    time.sleep,
                    session.stopped,
                    log,
                )
                n = loop.run()
            finally:
                db.end_career(career)
        finally:
            db.close()
    finally:
        session.close()
    log(f"shadow: {n} decision{'s' if n != 1 else ''} logged; stopped")
    raise typer.Exit(0)


@app.command()
def shadow(
    session: Annotated[str, typer.Argument(help="A dev session in datasets/ (golden sessions are refused)")],
    trainee: Annotated[str, typer.Option("--trainee", help="The trainee card the career policy plays")],
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Run the career policy over a recorded session, in shadow mode: one decision per beat, on the verified labels
    and the real turn reader, nothing sent. Decisions go to <run>/shadow.sqlite, never the main run DB. Prints one
    line per beat and `turn beats N, decided N, refused N` (Career turn beats only). Exits 0 only when every Career
    turn beat has a decision row."""
    from umabot.navigation.beats import read_dev_sessions
    from umabot.navigation.dialogs import DialogRegistry
    from umabot.navigation.oracle import dev_images
    from umabot.perception.match.templates import TemplateLibrary
    from umabot.policy.shadow import shadow_session

    cfg = _load(config)
    try:
        plan = find_plan(load_plans(), trainee)
    except (TraineeError, OSError, ValueError) as e:
        _refuse(f"can't play {trainee!r}: {e}")
    root = DATASETS_DIR_OVERRIDE or ROOT / "datasets"
    try:  # both refuse a session that isn't dev, before any label or frame is read
        records = read_dev_sessions(root, [session])
        image = dev_images(root, [session])
    except (OSError, ValueError) as e:
        _refuse(f"can't shadow {session}: {e}")
    lib = TemplateLibrary(_templates_dir(cfg))
    ocr = Ocr()
    registry = DialogRegistry.load(wiring.DIALOGS_YAML, lib.names(), log=typer.echo)
    run = new_run(_runs_dir(cfg))
    log = _run_log(run)
    db = RunDb(run.dir / "shadow.sqlite")
    try:
        career = db.open_career("shadow")
        policy = wiring.career_policy(cfg, db, run, plan, lib, ocr, shadow=True, log=log, config_file=config)
        steps = shadow_session(records, session, image, policy, policy.readers, registry, career)
    finally:
        db.close()
    for s in steps:
        where = s.screen if s.dialog is None else f"{s.screen}/{s.dialog}"
        what = s.step if s.refused is None else f"refused: {s.refused}"
        typer.echo(f"{s.frame} {where} turn {s.turn}: {what}")
    turn_beats = [s for s in steps if s.screen == Screen.CAREER_TURN.value and s.dialog is None]
    decided = sum(s.decision_seq is not None for s in turn_beats)
    refused = sum(s.refused is not None for s in turn_beats)
    typer.echo(f"{session}: turn beats {len(turn_beats)}, decided {decided}, refused {refused}; db {db.path}")
    raise typer.Exit(0 if decided == len(turn_beats) else 1)


@app.command()
def nav(
    screen: Annotated[str, typer.Argument(help="Where to go, e.g. career_turn, training_preview, skill_list")],
    live: LiveOpt = False,
    resume: ResumeOpt = False,
    heartbeat: HeartbeatOpt = None,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Go to one screen by the screen graph (never a commit), then stop. Exit codes as for `run`."""
    target = next((s for s in NAVIGABLE if s.value == screen), None)
    if target is None:
        _refuse(f"can't go to {screen!r}; screens: {', '.join(s.value for s in NAVIGABLE)}")
    cfg, _ = _bot_options(config, live, None)
    if live:
        _take_live_lock()
    go = GoPolicy(target)
    _bot_command(
        lambda log: go, cfg=cfg, live=live, resume=resume, heartbeat=heartbeat, fault=None, note="nav", career_run=False
    )


@app.command()
def dailies(
    live: LiveOpt = False,
    resume: ResumeOpt = False,
    heartbeat: HeartbeatOpt = None,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """The day's dailies (M7): Team Trials until the RP is spent, the free daily-race tickets on the monies race, then
    the gift box and every mission tab, each only when its `dailies:` switch is on. Nothing is ever bought. Exit codes
    as for `run`; a live run that ends OK marks the game day in the run DB, so `umabot loop` doesn't run it again."""
    from umabot.supervisor.dailies_day import game_day

    cfg, _ = _bot_options(config, live, None)
    if live:
        _take_live_lock()
    # outside a career: recovery goes Home and a game restart boots back to Home, never to the career turn screen
    cfg = cfg.model_copy(update={"recovery": cfg.recovery.model_copy(update={"home": "home"})})
    d = cfg.dailies
    if not (d.team_trials or d.daily_races or d.collect):
        typer.echo("dailies: every switch is off (dailies.team_trials, daily_races, collect): nothing to do")
        raise typer.Exit(0)
    day = game_day(time.time())  # the day they started on: a run across the 10:00 reset still counts for it
    built: list[Any] = []

    def make(run: RunContext, session: Session, log: Callable[[str], None]) -> Policy:
        p = _daily_policy(cfg, run, session, log)
        built.append(p)
        return p

    try:
        _bot_command(
            None, cfg=cfg, live=live, resume=resume, heartbeat=heartbeat, fault=None, note="dailies",
            make_policy_for=make, career_run=False,
        )  # fmt: skip
    except typer.Exit as e:
        if e.exit_code == 0 and built and live and not cfg.safety.dry_run:
            try:
                _mark_dailies(_run_db(cfg), day, built[0].summary())
            except (OSError, sqlite3.Error) as err:  # the dailies did finish: the exit stays OK (review nit)
                typer.echo(
                    f"dailies: game day {day} finished but couldn't be recorded ({err}); the loop may run them again"
                )
        raise


def _daily_policy(cfg: UmabotConfig, run: RunContext, session: Session, log: Callable[[str], None]) -> Policy:
    """The dailies policy on this session's templates and OCR, saving its pauses' frames in this run's folder."""
    from umabot.meta.dailies.base import DailyContext
    from umabot.meta.dailies.policy import DailyPolicy, flows_for
    from umabot.perception.readers.missions import collect_all_enabled, mission_tab
    from umabot.perception.readers.runner import read_runner_name

    lib = session.actor.lib
    ocr = session.actor.ocr if isinstance(session.actor.ocr, Ocr) else Ocr()
    dx = DailyContext(
        cfg=cfg.dailies,
        has=lambda f, name: lib.find(f.image, name) is not None,
        count=lambda f, name: len(lib.find_all(f.image, name)),
        runner_name=lambda f: read_runner_name(f, ocr, lib),
        mission_tab=lambda f: mission_tab(f, lib),
        collect_enabled=lambda f: collect_all_enabled(f, lib),
        run_dir=run.dir,
        log=log,
    )
    return DailyPolicy(flows_for(cfg.dailies), dx)


def _mark_dailies(db_path: Path, day: str, summary: dict[str, object]) -> None:
    """Record that the dailies of `day` finished (umabot loop reads it). Only after a live run that ended OK."""
    db = RunDb(db_path)
    try:
        db.mark_dailies(day, summary)
    finally:
        db.close()
    typer.echo(f"dailies: game day {day} done: {json.dumps(summary)}")


@app.command()
def tour(
    live: LiveOpt = False,
    rounds: Annotated[int, typer.Option(min=0, help="Rounds of the tour; 0 = until stopped")] = 1,
    resume: ResumeOpt = False,
    heartbeat: HeartbeatOpt = None,
    fault: FaultOpt = None,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Exercise navigation without spending a turn: training, skills, races and lessons and back, then open Rest and
    Recreation (their "Do not show again" box is read and unticked) and cancel them. Exit codes as for `run`."""
    cfg, lf = _bot_options(config, live, fault)
    if live:
        _take_live_lock()
    _bot_command(
        lambda log: TourPolicy(rounds=rounds, log=log),
        cfg=cfg,
        live=live,
        resume=resume,
        heartbeat=heartbeat,
        fault=lf,
        note="tour",
        career_run=False,
    )


@app.command()
def replay(
    session: Annotated[str, typer.Argument(help="A dev session in datasets/ (golden sessions are refused)")],
    faults: Annotated[
        str, typer.Option("--faults", help="Fault kinds, comma-separated: frozen,unknown,closed,popup,slow,carat")
    ] = "",
    seed: Annotated[int, typer.Option(help="Seed of the first run; run k uses seed + k")] = 1,
    runs: Annotated[int, typer.Option(min=1, help="Runs, one seed each")] = 1,
    slice_beats: Annotated[
        int | None, typer.Option("--slice", min=2, help="Beats per run, from a seeded Career turn (default: all)")
    ] = None,
    count: Annotated[
        int | None, typer.Option(min=0, help="Faults per run (default: 1 for one kind, 3 for several)")
    ] = None,
    real: Annotated[bool, typer.Option("--real", help="Real perception instead of the verified labels")] = False,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Replay a recorded dev session through the bot on a simulated clock, with injected faults, and grade every run
    against the M3 gate. Writes replay.json to a new run folder; exits 0 only when every run passes. Never touches
    the game."""
    from umabot.device.faults import FAULT_KINDS, FaultKind
    from umabot.supervisor.replay_run import BOOT_SESSION, ReplayData, gate, run_replay

    cfg = _load(config)
    kinds: list[FaultKind] = []
    for k in (s.strip() for s in faults.split(",") if s.strip()):
        kind = next((x for x in FAULT_KINDS if x == k), None)
        if kind is None:
            _refuse(f"unknown fault kind {k!r}; kinds: {', '.join(FAULT_KINDS)}")
        kinds.append(kind)
    n = count if count is not None else (0 if not kinds else 1 if len(kinds) == 1 else 3)
    root = DATASETS_DIR_OVERRIDE or ROOT / "datasets"
    try:
        splits = json.loads((root / "sessions.json").read_text(encoding="utf-8"))
        boot = [BOOT_SESSION] if splits.get(BOOT_SESSION) == "dev" and session != BOOT_SESSION else []
        data = ReplayData.load(root, [session, *boot])
    except (OSError, ValueError) as e:
        _refuse(f"can't replay {session}: {e}")
    run = new_run(_runs_dir(cfg))
    perception: Literal["oracle", "real"] = "real" if real else "oracle"
    typer.echo(f"replay {session}: {runs} run(s), faults {','.join(kinds) or 'none'} x{n}, "
               f"slice {slice_beats or 'whole'}, {perception} perception; run folder {run.dir}")  # fmt: skip
    results = []
    passed = 0
    for i in range(runs):
        run_seed = seed + i
        try:
            r = run_replay(data, session, seed=run_seed, kinds=kinds, count=n, slice_beats=slice_beats,
                           perception=perception, cfg=cfg, tmp=run.dir / f"seed-{run_seed}")  # fmt: skip
        except ValueError as e:
            _refuse(f"can't replay {session}: {e}")
        problems = gate(r)
        passed += not problems
        results.append({"result": r.model_dump(mode="json"), "gate": problems})
        typer.echo(_replay_line(r, problems))
    verdict = "PASS" if passed == runs else "FAIL"
    path = run.dir / "replay.json"
    path.write_text(
        json.dumps({"session": session, "verdict": verdict, "passed": passed, "runs": results}, indent=2),
        encoding="utf-8",
    )
    typer.echo(f"gate: {verdict} ({passed}/{runs}); wrote {path}")
    raise typer.Exit(0 if passed == runs else 1)


def _replay_line(r: ReplayResult, problems: list[str]) -> str:
    def secs(xs: list[float | None]) -> str:
        return "/".join("-" if x is None else f"{x:.1f}" for x in xs) or "-"

    faults = ",".join(f"{f.kind}@{f.at_s:.0f}" for f in r.faults) or "none"
    why = f" ({r.pause_reason})" if r.pause_reason else ""
    head = (
        f"seed {r.seed} beats {r.start_beat}+{r.beats} faults {faults}: exit {r.exit_code}{why}, "
        f"detect {secs(r.detect_s)} s, recover {secs(r.recover_s)} s, recoveries {r.recoveries or '{}'}, "
        f"restarts {r.restarts}, sim {r.sim_s:.0f} s"
    )
    return f"{head} -> {'PASS' if not problems else 'FAIL: ' + '; '.join(problems)}"


@app.command()
def tap(
    ref: Annotated[tuple[int, int], typer.Option(help="Point in the 1920x1080 reference frame: X Y")],
    label: Annotated[str, typer.Option(help="What the tap is for (logged)")],
    live: Annotated[bool, typer.Option("--live", help="Really click (needs safety.dry_run: false)")] = False,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """One tap through the Actor (carat guard included). Dry unless --live and the config allows it."""
    cfg = _load(config)
    if live and cfg.safety.dry_run:
        typer.echo(LIVE_REFUSED)
        raise typer.Exit(1)
    if live:
        _take_live_lock()
    s = _session(cfg, live=live)
    try:
        s.actor.tap(ref_to_norm(*ref, cfg.game.ref_width, cfg.game.ref_height), label)
    except StopRequested as e:
        typer.echo(f"stopped: {e}")
        raise typer.Exit(1) from e
    finally:
        s.close()
    typer.echo(f"tapped {label} at ref {ref[0]},{ref[1]}" + ("" if live else " (dry run)"))


@app.command()
def capture(
    label: str,
    count: int = 1,
    every: float = 1.0,
    out: Annotated[Path, typer.Option(help="Folder for the frames")] = ROOT / "captures",
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Save game frames (the game area only) for fixtures."""
    cfg = _load(config)
    s = _session(cfg, live=False)
    folder = out / label
    folder.mkdir(parents=True, exist_ok=True)
    try:
        for i in range(count):
            f = s.device.frame()
            path = folder / f"{datetime.now():%Y%m%d-%H%M%S-%f}"[:-3]
            cv2.imwrite(f"{path}.png", f.image)
            typer.echo(f"saved {path}.png")
            if i + 1 < count:
                time.sleep(every)
    finally:
        s.close()


@app.command()
def record(
    session: str,
    split: Annotated[str, typer.Option(help="dev or golden (fixed per session)")] = "dev",
    minutes: float = 60.0,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Save a frame to the dataset whenever the screen changes, with the classifier's guess. Never clicks."""
    from umabot.perception.classify.screens import classify, load_rules
    from umabot.perception.dataset import Dataset
    from umabot.perception.match.templates import TemplateLibrary
    from umabot.perception.recorder import Recorder

    cfg = _load(config)
    templates = cfg.paths.templates_dir if cfg.paths.templates_dir.is_absolute() else ROOT / cfg.paths.templates_dir
    lib = TemplateLibrary(templates)
    rules = load_rules(ROOT / "config" / "screens.yaml")
    ds = Dataset(DATASETS_DIR_OVERRIDE or ROOT / "datasets")
    s = _session(cfg, live=False)
    try:
        rec = Recorder(
            s.device, ds, session, split, lambda f: classify(f, lib, rules), log=typer.echo, reconnect=s.reconnect
        )
        n = rec.run(minutes, stop=s.stopped)
    except ValueError as e:
        typer.echo(str(e))
        raise typer.Exit(1) from e
    finally:
        s.close()
    typer.echo(f"saved {n} frame{'s' if n != 1 else ''} to session {session} ({split})")


def bench_setup(cfg: UmabotConfig) -> tuple[Callable[[Frame], ScreenGuess], list[BenchReader]]:
    """The real screen classifier and the turn and training readers (tests replace this)."""
    from umabot.perception.bench import real_setup

    templates = cfg.paths.templates_dir if cfg.paths.templates_dir.is_absolute() else ROOT / cfg.paths.templates_dir
    return real_setup(templates, ROOT / "config" / "screens.yaml")


@app.command("bench-perception")
def bench_perception(
    split: Annotated[str, typer.Option(help="dev or golden (the targets are for golden)")] = "golden",
    session: Annotated[str | None, typer.Option(help="Only this recording session")] = None,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Score screen identification and the readers on a dataset split; print the table and write bench.json."""
    from umabot.perception.bench import Targets, bench, format_report, misses_targets

    cfg = _load(config)
    if split not in ("dev", "golden"):
        typer.echo(f"split must be dev or golden, not {split!r}")
        raise typer.Exit(1)
    ds = _dataset()
    recs = ds.frames(split=split, session=session)
    where = f"split {split}" + (f", session {session}" if session else "")
    if not recs:
        typer.echo(f"no frames in {where}")
        raise typer.Exit(1)
    if all(r.screen is None for r in recs):
        typer.echo(f"{len(recs)} frames in {where}, none labelled yet (umabot label sheet / accept / set)")
        raise typer.Exit(1)
    classify_fn, readers = bench_setup(cfg)
    report = bench(ds, split, classify_fn, readers, session=session)
    typer.echo(format_report(report, misses_targets(report, Targets())))
    if split != "golden":
        typer.echo("(the targets are measured on the golden split; on dev they are only a guide)")
    run = new_run(_runs_dir(cfg))
    path = run.dir / "bench.json"
    path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    typer.echo(f"wrote {path}")


def _sim_deck(deck: str, lb: int, card: str) -> list[tuple[int | str, int]]:
    """`plan` / `budget` (the trainee plan's decks, every card at --lb), `live` (config/sim_live_deck.txt) or six
    `id-or-name[:lb]` separated by `;`."""
    from umabot.sim.data import plan_deck, trainee

    if deck == "live":  # the owner's deck as recorded (M6 calibration)
        deck = (ROOT / "config" / "sim_live_deck.txt").read_text(encoding="utf-8").strip().splitlines()[-1]
    if deck in ("plan", "main", "budget"):
        names = plan_deck(trainee(card).plan.card, "budget" if deck == "budget" else "main")
        return [(n, lb) for n in names]
    out: list[tuple[int | str, int]] = []
    for item in (x.strip() for x in deck.split(";")):
        key, sep, tail = item.rpartition(":")
        level = ""
        if sep and "@" in tail:  # name:lb@level (the card's actual level)
            tail, level = tail.split("@", 1)
        if not (sep and tail.isdigit()):
            key, tail = item, str(lb)
        if level.isdigit():
            key = f"{key}@{level}"
        out.append((int(key) if key.isdigit() else key, int(tail)))
    return out


@app.command()
def timing(
    run: Annotated[
        list[str], typer.Option(help="Run folder(s); a glob is expanded, e.g. 'runs/20261121-*' (repeat for more)")
    ],
    db: Annotated[Path | None, typer.Option(help="Run DB (default: the config's); read-only")] = None,
    out: Annotated[Path | None, typer.Option(help="Also write the Markdown report here")] = None,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Speed roadmap S0: minutes per career and seconds per step, by screen kind and by phase (timing.jsonl; older
    runs fall back to the gaps between input lines in log.jsonl). Sends nothing to the game."""
    import glob

    from umabot.telemetry.timing_report import career_times, edge_screens, load_steps, render, summarize

    folders: list[Path] = []
    for pattern in run:
        hits = sorted(glob.glob(pattern)) if any(c in pattern for c in "*?[") else [pattern]
        folders += [Path(h) for h in hits if Path(h).is_dir()]
    if not folders:
        typer.echo(f"no run folders match {', '.join(run)}")
        raise typer.Exit(1)
    steps, sources = [], set()
    for f in folders:
        s, source = load_steps(f)
        steps += s
        if source != "none":
            sources.add(source)
    summary = summarize(steps, edge_screens(wiring.GRAPH_YAML))
    careers = []
    db_path = db if db is not None else _run_db(_load(config))
    if steps and db_path.exists():
        since = min(st.ts for st in steps).timestamp() - 60.0  # the run folder exists before its first input
        careers = career_times(db_path, since, max(st.ts for st in steps).timestamp())
    text = render(summary, careers, [f.name for f in folders], " + ".join(sorted(sources)) or "nothing")
    typer.echo(text)
    if out is not None:
        out.write_text(text, encoding="utf-8")


def _hygiene_findings(cfg: UmabotConfig) -> list[str]:
    """E12: the long-run hygiene findings (supervisor/hygiene.py); never raises."""
    from umabot.supervisor import hygiene

    try:
        return hygiene.findings(hygiene.probe(_runs_dir(cfg), cfg.game.window_title))
    except Exception as e:  # a report: it never stops a run
        return [f"the hygiene check failed: {e!r}"]


@app.command()
def checkup(config: ConfigOpt = DEFAULT_CONFIG) -> None:
    """Roadmap S18: what on this PC slows the game down (battery, power plan, Game Mode, the game's priority), and E12:
    what stops a long run (a locked PC, sleep, Windows Update, disk for runs/, Discord in front). Reads only: it
    changes no setting."""
    from umabot.platform import checkup as ck

    cfg = _load(config)
    found = ck.findings(ck.probe(cfg.game.window_title)) + _hygiene_findings(cfg)
    for line in [f"checkup: {f}" for f in found] or ["checkup: nothing to change"]:
        typer.echo(line)


@app.command("career-report")
def career_report(
    career: Annotated[str | None, typer.Option(help="One career id (default: the last finished ones)")] = None,
    last: Annotated[int, typer.Option(help="How many finished careers, newest first")] = 1,
    db: Annotated[Path | None, typer.Option(help="Run DB (default: the config's); read-only")] = None,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Roadmap R0: each career's rating split, SP left at Finish, turns by action, and the first Grand Concert
    checkpoint a stat fell short of. Reads the run DB only."""
    from umabot.telemetry.career_report import career_summary, finished_careers, render

    path = db if db is not None else _run_db(_load(config))
    ids = [career] if career is not None else finished_careers(path)[:last]
    if not ids:
        typer.echo("no finished careers")
        return
    for cid in ids:
        typer.echo(render(career_summary(path, cid)))


@app.command("event-report")
def event_report(
    career: Annotated[str | None, typer.Option(help="One career id (default: every career, newest first)")] = None,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Each career's unknown-event rate (M5 exit: < 2 %): event choices that fell to the top-choice default."""
    from umabot.telemetry.event_report import TARGET, event_stats

    cfg = _load(config)
    stats = event_stats(_run_db(cfg), career)
    if not stats:
        typer.echo("no event decisions")
        return
    typer.echo(f"career        total  default    rate  (target < {TARGET:.0%})")
    for s in stats:
        typer.echo(f"{s.career_id[:12]:<12} {s.total:>6} {s.default:>8} {s.rate:>7.1%}")
        for why, n in Counter(s.defaults).most_common(5):
            typer.echo(f"    {n:>4} x {why}")


@app.command("cm-team")
def cm_team(
    plan: Annotated[Path, typer.Option(help="CM plan (config/cm/cm<N>.yaml)")] = ROOT / "config" / "cm" / "cm22.yaml",
    db: Annotated[Path | None, typer.Option(help="Run DB (default: the config's); read from a copy")] = None,
    gains: Annotated[Path | None, typer.Option(help="Skill gains from tools/cm_skill_check.py --plan --out")] = None,
    legacies: Annotated[
        Path, typer.Option(help="Legacy store (packets) that names each career's recorded legacies")
    ] = ROOT / "data" / "legacies.local.json",
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Champions Meeting team from finished careers (M9): the best veteran per plan slot, scored in lengths, and
    what each slot lacks, with each pick's recorded legacy (CM23 C3). Reads a copy of the run DB; sends nothing to the
    game."""
    from umabot.meta.cm.plan import PlanError, load_plan
    from umabot.meta.cm.team import Roster, pick_team, render_report
    from umabot.meta.cm.veterans import load_veterans

    try:
        p = load_plan(plan)
        if gains is not None:
            p = p.with_gains(gains)
    except PlanError as e:
        typer.echo(str(e))
        raise typer.Exit(1) from e
    path = db if db is not None else _run_db(_load(config))
    try:
        vets = load_veterans(path)
    except FileNotFoundError as e:
        typer.echo(f"no run DB at {path}")
        raise typer.Exit(1) from e
    from umabot.legacy.store import LegacyStore

    roster = Roster.load(ROOT / "data" / "roster.json")
    own = {int(leg.key.split(":")[1]): leg for leg in LegacyStore(legacies).all() if leg.own}
    typer.echo(render_report(pick_team(vets, p, roster), p, own, roster), nl=False)


@app.command("sim-calibrate")
def sim_calibrate(
    career: Annotated[list[str], typer.Option(help="Live career id (a prefix is enough); repeat for several")],
    trainee: Annotated[str, typer.Option(help="Trainee card (a unique part of the name is enough)")],
    careers: Annotated[int, typer.Option(help="Simulated careers")] = 100,
    seed: Annotated[int, typer.Option(help="First seed")] = 1,
    deck: Annotated[str, typer.Option(help="plan | 'id-or-name:lb;...' (six cards)")] = "plan",
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Live careers (the run DB's turn reads) against simulated ones at checkpoint turns (M6): live / simulated
    median per stat, skill points and energy, and the fit score (mean |log ratio|, 0 = a perfect match)."""
    import sqlite3

    from umabot.sim.calibrate import KEYS, compare, fit_score, live_curve, sim_curve

    cfg = _load(config)
    db = _run_db(cfg)
    con = sqlite3.connect(read_only_uri(db), uri=True)
    ids = []
    for prefix in career:
        row = con.execute("SELECT career_id FROM careers WHERE career_id LIKE ?", (prefix + "%",)).fetchone()
        if row is None:
            con.close()
            raise typer.BadParameter(f"no career {prefix!r} in {db}")
        ids.append(row[0])
    con.close()
    lives = [live_curve(db, cid) for cid in ids]
    sim, ended = sim_curve(trainee, careers, seed, None if deck == "plan" else _sim_deck(deck, 4, trainee))
    rows = compare(lives, sim, checkpoints=range(1, 79))  # every turn both have; the table shows one in six
    typer.echo(
        f"{len(ids)} live careers, {careers} simulated ({ended} ended early); live / simulated p50 (in p10-p90: *)"
    )
    typer.echo("turn  " + "  ".join(f"{k[:7]:>14}" for k in KEYS))
    shown = sorted({r.turn for r in rows})
    for t in [t for i, t in enumerate(shown) if i % 6 == 0 or t == shown[-1]]:
        cells = []
        for k in KEYS:
            rs = [r for r in rows if r.turn == t and r.key == k]
            cells.append(
                " ".join(f"{r.ratio:4.2f}{'*' if r.inside else ' '}" for r in rs)
                + (f" ({int(rs[0].sim.p50)})" if rs else "")
            )
        typer.echo(f"{t:>4}  " + "  ".join(f"{c:>14}" for c in cells))
    typer.echo(f"fit score {fit_score(rows):.3f} (mean |log live/sim p50|; 0 = a perfect match)")


@app.command("sim")
def sim_cmd(
    trainee: Annotated[str, typer.Option("--trainee", help="Trainee card (a unique part of the name is enough)")],
    careers: Annotated[int, typer.Option("--careers", help="Careers to simulate")] = 100,
    seed: Annotated[int, typer.Option("--seed", help="First seed; careers use seed .. seed+N-1")] = 1,
    config: Annotated[Path | None, typer.Option("--config", help="YAML overrides on the GC config.yaml")] = None,
    set_: Annotated[
        list[str] | None, typer.Option("--set", help="key=value override (dotted; sim.* = simulator)")
    ] = None,
    no_skills: Annotated[bool, typer.Option("--no-skills", help="Never buy skills (career.buy_skills false)")] = False,
    compare_config: Annotated[Path | None, typer.Option("--compare-config", help="Config B (compare mode)")] = None,
    compare_set: Annotated[list[str] | None, typer.Option("--compare-set", help="key=value for config B")] = None,
    compare_no_skills: Annotated[bool, typer.Option("--compare-no-skills", help="Config B buys no skills")] = False,
    deck: Annotated[str, typer.Option("--deck", help="plan | budget | 'id-or-name:lb;...' (six cards)")] = "plan",
    lb: Annotated[int, typer.Option("--lb", help="Limit break for --deck plan/budget")] = 4,
    json_out: Annotated[Path | None, typer.Option("--json", help="Write every career result here")] = None,
    jobs: Annotated[int, typer.Option("--jobs", min=1, help="Careers run in this many processes")] = 1,
) -> None:
    """Simulate Grand Concert careers with the new policy (offline, no game) and print the summary.

    With --compare-config / --compare-set / --compare-no-skills, config B is run on the same seeds and the paired
    difference is printed."""
    from umabot.sim.runner import build_config, compare, format_compare, format_summary, run_many, summarize

    try:
        cards = _sim_deck(deck, lb, trainee)
        a = build_config("A", config, set_ or [], buy_skills=not no_skills)
        b = None
        if compare_config is not None or compare_set or compare_no_skills:
            b = build_config("B", compare_config, compare_set or [], buy_skills=not compare_no_skills)
    except (ValueError, TraineeError) as e:
        typer.echo(f"sim: {e}")
        raise typer.Exit(1) from e
    seeds = range(seed, seed + careers)
    ra = run_many(trainee, seeds, a, cards, jobs)
    typer.echo(format_summary(summarize(ra), f"A {trainee}"))
    out: dict[str, object] = {"A": ra}
    if b is not None:
        rb = run_many(trainee, seeds, b, cards, jobs)
        typer.echo(format_summary(summarize(rb), f"B {trainee}"))
        typer.echo(format_compare(compare(ra, rb), "A", "B"))
        out["B"] = rb
    if json_out is not None:
        json_out.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        typer.echo(f"wrote {json_out}")


packets_app = typer.Typer(no_args_is_help=True, help="Record and inspect CarrotBlender packets (redacted).")
app.add_typer(packets_app, name="packets")


@packets_app.command("listen")
def packets_listen(
    seconds: Annotated[
        float | None, typer.Option("--seconds", help="Stop after this long (default: until Ctrl-C)")
    ] = None,
    out: Annotated[
        Path | None, typer.Option("--out", help="Folder for packets.jsonl (default: a new run folder)")
    ] = None,
    port: Annotated[int | None, typer.Option("--port", help="UDP port (default: packets.port in the config)")] = None,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Listen on 127.0.0.1 for the plugin's packets, print one line per message and record them redacted."""
    from umabot.device.packets import FILE_NAME, PacketCapture, summarize

    cfg = _load(config)
    folder = out if out is not None else new_run(_runs_dir(cfg)).dir
    cap = PacketCapture(
        folder / FILE_NAME,
        port if port is not None else cfg.packets.port,
        on_record=lambda rec: typer.echo(summarize(rec)),
        log=lambda s: typer.echo(f"warning: {s}"),
    )
    try:
        cap.start()
    except OSError as e:
        cap.recorder.close()
        _refuse(f"can't listen on 127.0.0.1:{cap.port}: {e}")
    typer.echo(f"listening on 127.0.0.1:{cap.port}, recording to {cap.recorder.path}")
    try:
        deadline = None if seconds is None else time.monotonic() + seconds
        while deadline is None or time.monotonic() < deadline:
            time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    finally:
        cap.stop()
    typer.echo(f"{cap.recorder.count} messages recorded, {cap.decoder.dropped} dropped")


@packets_app.command("show")
def packets_show(
    file: Annotated[Path, typer.Argument(help="A packets.jsonl recording")],
    index: Annotated[int | None, typer.Option("--index", help="Print the full body of this message")] = None,
) -> None:
    """One summary line per recorded message (or one full message with --index)."""
    from umabot.device.packets import read_records, summarize

    if not file.is_file():
        _refuse(f"no such file: {file}")
    try:
        records = list(read_records(file))
    except (OSError, ValueError) as e:
        _refuse(f"can't read {file}: {e}")
    if index is not None:
        found = [r for r in records if r.get("i") == index]
        if not found:
            _refuse(f"no message #{index} in {file}")
        typer.echo(json.dumps(found[0], ensure_ascii=False, indent=1))
        return
    for rec in records:
        typer.echo(summarize(rec))
    typer.echo(f"{len(records)} messages")


@packets_app.command("turns")
def packets_turns(file: Annotated[Path, typer.Argument(help="A packets.jsonl recording")]) -> None:
    """One line per turn state the recording carries (stats, energy, mood, trainings, events)."""
    from umabot.device.packets import PacketTurnReader, describe

    if not file.is_file():
        _refuse(f"no such file: {file}")
    try:
        turns = list(PacketTurnReader.read_file(file, log=lambda s: typer.echo(f"warning: {s}")))
    except (OSError, ValueError) as e:
        _refuse(f"can't read {file}: {e}")
    for pt in turns:
        typer.echo(describe(pt))
    typer.echo(f"{len(turns)} turn states")


label_app = typer.Typer(no_args_is_help=True, help="Check and correct dataset labels.")
app.add_typer(label_app, name="label")


def _dataset() -> Dataset:
    return Dataset(DATASETS_DIR_OVERRIDE or ROOT / "datasets")


def _parse_value(v: str) -> int | str | None:
    if v.lower() == "none":
        return None
    return int(v) if v.lstrip("-").isdigit() else v


@label_app.command("sheet")
def label_sheet(
    session: str,
    screen: Annotated[str | None, typer.Option(help="Only frames predicted or labelled as this screen")] = None,
    field: Annotated[str | None, typer.Option(help="Make crop sheets of this field instead")] = None,
    box: Annotated[tuple[int, int, int, int] | None, typer.Option(help="Field box X Y W H (reference px)")] = None,
    config: ConfigOpt = DEFAULT_CONFIG,
) -> None:
    """Write contact sheets (60 thumbnails each) or crop sheets (100 crops each) to a new run folder."""
    from umabot.perception.labelling import contact_sheet, crop_sheet

    cfg = _load(config)
    ds = _dataset()
    recs = [r for r in ds.frames(session=session) if screen is None or (r.screen or r.screen_pred) == screen]
    if not recs:
        typer.echo("no frames match")
        raise typer.Exit(1)
    if field is not None and box is None:
        typer.echo("--field needs --box X Y W H")
        raise typer.Exit(1)
    run = new_run(_runs_dir(cfg))
    per = 100 if field else 60
    for i in range(0, len(recs), per):
        chunk = recs[i : i + per]
        img = crop_sheet(ds, chunk, field, box) if field and box else contact_sheet(ds, chunk)
        path = run.dir / f"sheet-{i // per + 1:02d}.png"
        cv2.imwrite(str(path), img)
        typer.echo(f"wrote {path}")


@label_app.command("set")
def label_set(
    fid: str,
    values: Annotated[list[str] | None, typer.Argument(help="FIELD=VALUE pairs")] = None,
    screen: Annotated[str | None, typer.Option()] = None,
) -> None:
    """Set the verified label of one frame."""
    fields = {}
    for pair in values or []:
        k, _, v = pair.partition("=")
        if not k or not _:
            typer.echo(f"not FIELD=VALUE: {pair}")
            raise typer.Exit(1)
        fields[k] = _parse_value(v)
    rec = _dataset().label(fid, screen=screen, fields=fields or None)
    typer.echo(f"{rec.id}: screen={rec.screen} fields={rec.fields}")


@label_app.command("accept")
def label_accept(
    session: str,
    screen: Annotated[str, typer.Option(help="Accept frames predicted as this screen")],
    except_: Annotated[list[str] | None, typer.Option("--except", help="Frame ids to leave unverified")] = None,
) -> None:
    """Mark the predictions of a checked sheet as verified labels (screen and predicted fields)."""
    ds = _dataset()
    skip = set(except_ or [])
    n = 0
    for r in ds.frames(session=session):
        if r.screen_pred == screen and r.id not in skip and not r.verified:
            ds.label(r.id, screen=screen, fields=dict(r.pred))
            n += 1
    typer.echo(f"accepted {n} frame{'s' if n != 1 else ''} as {screen}")


@label_app.command("export-ls")
def label_export_ls(session: str, out: Path) -> None:
    """Export a session as Label Studio tasks (JSON)."""
    from umabot.perception.labelling import export_label_studio

    ds = _dataset()
    n = export_label_studio(ds, ds.frames(session=session), out)
    typer.echo(f"exported {n} tasks to {out}")
