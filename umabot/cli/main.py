"""The `umabot` command line (typer)."""

from __future__ import annotations

import json
import statistics
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import cv2
import typer

import umabot
from umabot.core.config import ROOT, ConfigError, UmabotConfig, load_config
from umabot.core.geometry import ref_to_norm
from umabot.device.calibrate import CalibrationError
from umabot.device.port import Device, GameUnavailable, StopRequested
from umabot.navigation.actor import Actor
from umabot.perception.dataset import Dataset
from umabot.supervisor.heartbeat import rss_mb
from umabot.telemetry.log import new_run

if TYPE_CHECKING:
    from umabot.device.port import Frame
    from umabot.perception.bench import BenchReader
    from umabot.perception.classify.screens import ScreenGuess
    from umabot.supervisor.watchdog import Child

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Umabot: Umamusume Career bot (Steam).")

ConfigOpt = Annotated[Path, typer.Option("--config", help="Path to umabot.yaml")]
DEFAULT_CONFIG = ROOT / "config" / "umabot.yaml"
RUNS_DIR_OVERRIDE: Path | None = None  # tests point run folders somewhere temporary
DATASETS_DIR_OVERRIDE: Path | None = None  # and the frame dataset
LIVE_REFUSED = "Live clicks are off (safety.dry_run is true in config/umabot.yaml)."


class GameNotFound(Exception):
    """The Umamusume window isn't open."""


@dataclass
class Session:
    device: Device
    actor: Actor
    close: Callable[[], None]
    stopped: Callable[[], bool] = lambda: False  # the stop key was pressed


def open_session(cfg: UmabotConfig, live: bool) -> Session:
    """Wire the real Steam device. `live` is only honoured when the config allows it (checked by the caller too)."""
    from umabot.device.steam.capture import Capturer, FrameSource, PrintWindowSource, WgcSource
    from umabot.device.steam.device import ScreenMouse, SteamDevice
    from umabot.device.steam.hotkeys import Controls
    from umabot.device.steam.input import DryRunMouse, SendInputMouse
    from umabot.device.steam.window import GameWindow
    from umabot.perception.match.templates import TemplateLibrary
    from umabot.perception.ocr.rapid import Ocr

    window = GameWindow.find(cfg.game)
    if window is None:
        raise GameNotFound("Umamusume window not found. Start the game first.")
    fallback = PrintWindowSource(window)
    wgc = WgcSource(window) if cfg.capture.backend == "wgc" else None
    primary: FrameSource = wgc if wgc is not None else fallback
    capturer = Capturer(window, primary, fallback, cfg.capture, log=typer.echo)
    controls = Controls(cfg.safety.pause_key, cfg.safety.stop_key, log=typer.echo)
    controls.start_listener()
    mouse: ScreenMouse
    if live and not cfg.safety.dry_run:
        mouse = SendInputMouse(window, cfg.safety, cfg.input, controls, log=typer.echo)
    else:
        mouse = DryRunMouse(log=lambda s: typer.echo(f"{s} (dry run)"))
    device = SteamDevice(window, capturer, mouse, cfg.input, ref_width=cfg.game.ref_width)
    templates = cfg.paths.templates_dir if cfg.paths.templates_dir.is_absolute() else ROOT / cfg.paths.templates_dir
    actor = Actor(
        device,
        TemplateLibrary(templates),
        Ocr(),
        log=typer.echo,
        settle_s=cfg.input.post_click_settle_s,
        max_wait_s=cfg.input.frame_wait_s,
    )

    def close() -> None:
        controls.stop_listener()
        if wgc is not None:
            wgc.close()

    if wgc is not None:
        time.sleep(0.3)  # let the first WGC frame arrive
    return Session(device=device, actor=actor, close=close, stopped=lambda: controls.stopped)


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
    except GameNotFound as e:
        typer.echo(str(e))
        raise typer.Exit(1) from e


def spawn_bot(argv: list[str]) -> Child:
    """Start one bot process for the watchdog (tests replace this)."""
    from umabot.supervisor.watchdog import spawn_process

    return spawn_process(argv)


@app.callback()
def main() -> None:
    """Umabot: Umamusume Career bot (Steam)."""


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
    crashes, hangs or uses too much RAM; never after a pause, an owner stop or the stop key."""
    from umabot.supervisor.notify import build_notifiers
    from umabot.supervisor.watchdog import Watchdog

    cfg = _load(config)
    run = new_run(_runs_dir(cfg))
    heartbeat = run.dir / "heartbeat.json"
    log_path = run.dir / "watchdog.jsonl"

    def log(msg: str) -> None:
        line = json.dumps({"ts": datetime.now().isoformat(timespec="milliseconds"), "run_id": run.run_id, "msg": msg})
        with log_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        typer.echo(f"watchdog: {msg}")

    base = [sys.executable, "-m", "umabot.cli", *args, "--heartbeat", str(heartbeat)]

    def spawn(resume: bool) -> Child:
        return spawn_bot([*base, "--resume"] if resume and "--resume" not in args else base)

    log(f"watching: {' '.join(args)} (run folder {run.dir})")
    notifier = build_notifiers(cfg.notify, run.dir, log=log)
    code = Watchdog(spawn, heartbeat, cfg.watchdog, notifier, log=log).run()
    raise typer.Exit(int(code))


@app.command()
def notify(text: str, config: ConfigOpt = DEFAULT_CONFIG) -> None:
    """Send one notification through the configured notifiers (Windows toast, the run log, Discord if set)."""
    from umabot.supervisor.notify import build_notifiers

    cfg = _load(config)
    run = new_run(_runs_dir(cfg))
    build_notifiers(cfg.notify, run.dir, log=typer.echo).notify("Umabot", text, "info")
    typer.echo(f"sent; logged in {run.dir / 'notifications.jsonl'}")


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
        rec = Recorder(s.device, ds, session, split, lambda f: classify(f, lib, rules), log=typer.echo)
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
