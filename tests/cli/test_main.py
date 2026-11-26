import json
import os
import sqlite3
import sys
import time
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np
import pytest
from typer.testing import CliRunner

import umabot
from tests.navigation.script_device import ScriptDevice
from umabot.cli import main as cli
from umabot.cli.main import Session, app
from umabot.core.config import UmabotConfig
from umabot.core.geometry import Rect, Viewport
from umabot.device.fake import FakeDevice, FakeLifecycle
from umabot.device.port import Frame, GameUnavailable
from umabot.navigation.actor import Actor
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.navigator import Perception
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.supervisor import notify as notify_mod
from umabot.supervisor import wiring
from umabot.supervisor.heartbeat import read_heartbeat

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
TEMPLATES = ROOT / "assets" / "templates"
TURN = cv2.imread(str(sorted((ROOT / "tests" / "fixtures" / "screens" / "career_turn").glob("fs-*.png"))[0]))
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


class NoOcr:
    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        return ""


@pytest.fixture(autouse=True)
def no_real_game(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """CLI tests never reach the real game window, the real game lifecycle, a real toast or the real run folder and
    run DB: a test that needs a session or a lifecycle installs a fake one."""

    def no_session(cfg: object, live: bool) -> Session:
        raise AssertionError("a CLI test reached the real game window")

    def no_lifecycle(cfg: object, live: bool) -> object:
        raise AssertionError("a CLI test reached the real game lifecycle")

    monkeypatch.setattr(cli, "open_session", no_session)
    monkeypatch.setattr(cli, "game_lifecycle", no_lifecycle)
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    monkeypatch.setattr(notify_mod.WindowsToast, "notify", lambda self, title, body, level: None)


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, object]:
    made: dict[str, object] = {}

    def open_session(cfg: object, live: bool) -> Session:
        dev = FakeDevice([TURN], VP)
        made["device"], made["live"] = dev, live
        actor = Actor(dev, TemplateLibrary(ROOT / "assets" / "templates"), NoOcr(), log=lambda s: None)
        return Session(device=dev, actor=actor, close=lambda: None)

    monkeypatch.setattr(cli, "open_session", open_session)
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    return made


def cfg_file(tmp_path: Path, dry_run: bool) -> str:
    p = tmp_path / "umabot.yaml"
    p.write_text(f"safety:\n  dry_run: {'true' if dry_run else 'false'}\n", encoding="utf-8")
    return str(p)


def test_cli_version() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0 and umabot.__version__ in result.output


def test_calibrate_prints_rects_and_saves_the_frame(fake: dict[str, object], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["calibrate", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 0, result.output
    assert "game 0,0 1920x1080" in result.output and "scale 1.000" in result.output
    assert list((tmp_path / "runs").glob("*/calibrate.png"))


def test_tap_is_dry_without_live(fake: dict[str, object], tmp_path: Path) -> None:
    args = ["tap", "--ref", "1838", "380", "--label", "Log tab", "--config", cfg_file(tmp_path, True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert fake["live"] is False and len(fake["device"].clicks) == 1  # type: ignore[attr-defined]
    assert "dry run" in result.output


def test_tap_live_refused_while_dry_run_is_on(fake: dict[str, object], tmp_path: Path) -> None:
    args = ["tap", "--ref", "1838", "380", "--label", "Log tab", "--live", "--config", cfg_file(tmp_path, True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert "Live clicks are off (safety.dry_run is true in config/umabot.yaml)." in result.output
    assert "device" not in fake  # nothing was opened, nothing clicked


def test_tap_live_allowed_when_config_allows(fake: dict[str, object], tmp_path: Path) -> None:
    args = ["tap", "--ref", "1838", "380", "--label", "Log tab", "--live", "--config", cfg_file(tmp_path, False)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert fake["live"] is True


def test_bench_capture_reports_fps(fake: dict[str, object], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["bench-capture", "--seconds", "0.2", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 0, result.output
    assert "fps" in result.output and "p95" in result.output and "RAM" in result.output


def test_capture_saves_frames(fake: dict[str, object], tmp_path: Path) -> None:
    out = tmp_path / "caps"
    args = ["capture", "turn", "--count", "2", "--every", "0", "--out", str(out), "--config", cfg_file(tmp_path, True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert len(list((out / "turn").glob("*.png"))) == 2


def test_game_not_found_is_a_clear_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def no_game(cfg: object, live: bool) -> Session:
        raise cli.GameNotFound("Umamusume window not found. Start the game first.")

    monkeypatch.setattr(cli, "open_session", no_game)
    result = CliRunner().invoke(app, ["calibrate", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 1 and "Start the game first" in result.output


class ScriptedChild:
    """A bot process that exits with `code` on its first poll."""

    def __init__(self, code: int) -> None:
        self.pid = 4000 + code
        self.code = code

    def poll(self) -> int | None:
        return self.code

    def kill(self) -> None:
        pass


def test_watch_command_passes_heartbeat_config_and_resume(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    argvs: list[list[str]] = []
    codes = [1, 0]  # the first bot crashes, the restarted one finishes

    def spawn_bot(argv: list[str]) -> ScriptedChild:
        argvs.append(argv)
        return ScriptedChild(codes.pop(0))

    monkeypatch.setattr(cli, "spawn_bot", spawn_bot)
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("safety:\n  dry_run: false\nwatchdog:\n  check_s: 0.01\nnotify:\n  windows: false\n", "utf-8")
    result = CliRunner().invoke(app, ["watch", "--config", str(cfg), "--", "tour", "--rounds", "2", "--live"])
    assert result.exit_code == 0, result.output
    (run_dir,) = (tmp_path / "runs").iterdir()
    hb = str(run_dir / "heartbeat.json")
    first = [sys.executable, "-m", "umabot.cli", "tour", "--rounds", "2", "--live", "--heartbeat", hb]
    first += ["--config", str(cfg)]  # the bot reads the watchdog's config
    assert argvs == [first, [*first, "--resume"]]
    assert (run_dir / "watchdog.jsonl").read_text(encoding="utf-8").count("\n") >= 2
    assert "code 1" in (run_dir / "notifications.jsonl").read_text(encoding="utf-8")


def test_watch_keeps_the_bots_own_config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    argvs: list[list[str]] = []
    monkeypatch.setattr(cli, "spawn_bot", lambda argv: argvs.append(argv) or ScriptedChild(0))
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("watchdog:\n  check_s: 0.01\nnotify:\n  windows: false\n", encoding="utf-8")
    other = tmp_path / "other.yaml"
    other.write_text("notify:\n  windows: false\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["watch", "--config", str(cfg), "--", "run", "--config", str(other)])
    assert result.exit_code == 0, result.output
    assert argvs[0].count("--config") == 1 and argvs[0][argvs[0].index("--config") + 1] == str(other)


def test_watch_refuses_live_when_dry_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    spawned: list[list[str]] = []
    monkeypatch.setattr(cli, "spawn_bot", lambda argv: spawned.append(argv) or ScriptedChild(0))
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("watchdog:\n  check_s: 0.01\nnotify:\n  windows: false\n", encoding="utf-8")  # dry_run: true
    result = CliRunner().invoke(app, ["watch", "--config", str(cfg), "--", "tour", "--live"])
    assert result.exit_code == 1 and cli.LIVE_REFUSED in result.output
    assert spawned == []  # refused before any bot started: nothing for the watchdog to restart


def test_watch_refuses_a_closed_fault_without_live(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    spawned: list[list[str]] = []
    monkeypatch.setattr(cli, "spawn_bot", lambda argv: spawned.append(argv) or ScriptedChild(0))
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("safety:\n  dry_run: false\nnotify:\n  windows: false\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["watch", "--config", str(cfg), "--", "tour", "--fault", "closed@40"])
    assert result.exit_code == 1 and "--fault closed needs --live" in result.output and spawned == []


def test_watch_returns_the_bots_pause(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "spawn_bot", lambda argv: ScriptedChild(3))
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("watchdog:\n  check_s: 0.01\nnotify:\n  windows: false\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["watch", "--config", str(cfg), "--", "run", "--resume"])
    assert result.exit_code == 3, result.output


def test_notify_command_sends_one_info(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import json

    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("notify:\n  windows: false\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["notify", "Umabot M3 test", "--config", str(cfg)])
    assert result.exit_code == 0, result.output
    (log,) = (tmp_path / "runs").glob("*/notifications.jsonl")
    row = json.loads(log.read_text(encoding="utf-8"))
    assert row["level"] == "info" and row["body"] == "Umabot M3 test"


def test_record_saves_frames_to_the_dataset(
    fake: dict[str, object], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", tmp_path / "ds")
    args = ["record", "dev-x", "--split", "dev", "--minutes", "0.01", "--config", cfg_file(tmp_path, True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    from umabot.perception.dataset import Dataset

    recs = Dataset(tmp_path / "ds").frames(session="dev-x")
    assert len(recs) == 1 and recs[0].screen_pred == "career_turn"
    assert "saved 1 frame" in result.output


def _bench_ds(tmp_path: Path, labelled: bool) -> Path:
    from umabot.perception.dataset import Dataset

    ds = Dataset(tmp_path / "ds")
    for i, screen in enumerate(("career_turn", "home")):
        rec = ds.add(np.full((18, 32, 3), i, np.uint8), "gold-x", "golden", t=float(i))
        assert rec is not None
        if labelled:
            ds.label(rec.id, screen=screen, fields={"speed": 1} if screen == "career_turn" else None)
    return tmp_path / "ds"


def _fake_bench_setup(cfg: object) -> tuple[object, list[object]]:
    from umabot.device.port import Frame
    from umabot.perception.bench import BenchReader
    from umabot.perception.classify.screens import Screen, ScreenGuess

    def classify(frame: Frame) -> ScreenGuess:
        return ScreenGuess(Screen.CAREER_TURN if frame.image[0, 0, 0] == 0 else Screen.HOME, 0.9)

    return classify, [BenchReader("turn", "career_turn", ("speed", "stamina"), lambda f: {"speed": 1})]


def _no_bench_setup(cfg: object) -> tuple[object, list[object]]:
    raise AssertionError("readers must not be loaded when there is nothing to bench")


def test_bench_perception_prints_and_writes_the_report(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", _bench_ds(tmp_path, labelled=True))
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    monkeypatch.setattr(cli, "bench_setup", _fake_bench_setup)
    result = CliRunner().invoke(app, ["bench-perception", "--split", "golden", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 0, result.output
    assert "screens: 2/2 right" in result.output and "latency" in result.output
    assert "turn.stamina: no labelled frames" in result.output  # a target failure is printed
    from umabot.perception.bench import BenchReport

    [path] = (tmp_path / "runs").glob("*/bench.json")
    report = BenchReport.model_validate_json(path.read_text(encoding="utf-8"))
    assert report.split == "golden" and report.readers["turn"].fields["speed"].exact == 1


def test_bench_perception_with_no_frames_fails_cleanly(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", _bench_ds(tmp_path, labelled=True))
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    monkeypatch.setattr(cli, "bench_setup", _no_bench_setup)
    result = CliRunner().invoke(app, ["bench-perception", "--split", "dev", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 1
    assert "no frames in split dev" in result.output
    result = CliRunner().invoke(app, ["bench-perception", "--session", "nope", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 1 and "no frames in split golden, session nope" in result.output
    assert not (tmp_path / "runs").exists()


def test_bench_perception_with_unlabelled_frames_fails_cleanly(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", _bench_ds(tmp_path, labelled=False))
    monkeypatch.setattr(cli, "bench_setup", _no_bench_setup)
    result = CliRunner().invoke(app, ["bench-perception", "--split", "golden", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 1 and "2 frames in split golden, none labelled yet" in result.output


def test_bench_perception_rejects_an_unknown_split(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "bench_setup", _no_bench_setup)
    result = CliRunner().invoke(app, ["bench-perception", "--split", "test", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 1 and "split must be dev or golden" in result.output


# --- the bot commands: run, nav, tour (plan M3 Task 10) ---------------------------------------------------------------

FAST = (  # real time in these tests: a quick navigator, so no test waits more than a moment
    "notify:\n  windows: false\n"
    "nav:\n  poll_s: 0.02\n  still_s: 0.06\n  unknown_still_s: 1.0\n  stuck_after_s: 3.0\n"
    "input:\n  post_click_settle_s: 0.03\n  frame_wait_s: 1.0\n"
)


def bot_cfg(tmp_path: Path, dry_run: bool) -> str:
    p = tmp_path / "bot.yaml"
    p.write_text(f"safety:\n  dry_run: {'true' if dry_run else 'false'}\n" + FAST, encoding="utf-8")
    return str(p)


class RealClock:
    """ScriptDevice's clock on real time: the CLI wires the navigator to time.monotonic."""

    def now(self) -> float:
        return time.monotonic()

    def sleep(self, s: float) -> None:
        time.sleep(max(0.0, s))


def _img(rel: str) -> np.ndarray:
    out = cv2.imread(str(FIX / rel))
    assert out is not None, rel
    return out


CLI_STATES = {
    "turn": _img("screens/career_turn/fs-20261112-195119-792.png"),
    "training": _img("screens/training_preview/fs-20261112-195143-760.png"),
}
CLI_SCREENS = {"turn": Screen.CAREER_TURN, "training": Screen.TRAINING_PREVIEW}
CLI_MOVES = {("turn", "open_training"): "training", ("training", "back_training"): "turn"}


STOP_WHEN_LIMIT_S = 30.0


@pytest.fixture
def bot_session(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """A scripted game on real time (the real graph and templates, lookup perception) and a fake lifecycle. The bot
    stops itself (the stop key) `stop_after` seconds after the session opens, and once `stop_when()` holds when a test
    sets one (a test that needs something to have happened first: under CPU load 0.4 s of wall time isn't always
    enough, soak 2026-11-18), with STOP_WHEN_LIMIT_S as the safety limit."""
    made: dict[str, object] = {
        "events": [],
        "lifecycle": FakeLifecycle(),
        "stop_after": 0.4,
        "lc_live": [],
        "stop_when": lambda: True,
    }

    def game_lifecycle(cfg: UmabotConfig, live: bool) -> FakeLifecycle:
        made["lc_live"].append(live)  # type: ignore[attr-defined]
        return made["lifecycle"]  # type: ignore[return-value]

    def open_session(cfg: UmabotConfig, live: bool) -> Session:
        made["events"].append("session")  # type: ignore[attr-defined]
        dev = ScriptDevice(CLI_STATES, "turn", CLI_MOVES, clock=RealClock())  # type: ignore[arg-type]
        made["device"], made["live"] = dev, live
        actor = Actor(dev, TemplateLibrary(TEMPLATES), NoOcr(), log=lambda s: None, settle_s=0.03, max_wait_s=1.0)
        until = time.monotonic() + float(made["stop_after"])  # type: ignore[arg-type]
        limit = until + STOP_WHEN_LIMIT_S
        stop_when: Callable[[], bool] = made["stop_when"]  # type: ignore[assignment]
        return Session(
            device=dev,
            actor=actor,
            close=lambda: made.__setitem__("closed", True),
            stopped=lambda: time.monotonic() >= limit or (time.monotonic() >= until and stop_when()),
            lifecycle=made["lifecycle"],  # type: ignore[arg-type]
            reconnect=lambda: None,
        )

    def perception(cfg: UmabotConfig, lib: TemplateLibrary, registry: DialogRegistry, ocr: object) -> Perception:
        dev: ScriptDevice = made["device"]  # type: ignore[assignment]

        def classify(f: Frame) -> ScreenGuess:
            st = dev.state_of(f.image)
            return ScreenGuess(CLI_SCREENS[st], 1.0) if st in CLI_SCREENS else ScreenGuess(Screen.UNKNOWN, 0.0)

        def identify(f: Frame, g: ScreenGuess) -> DialogSpec | None:
            return None

        def turn(f: Frame) -> int:
            if dev.state_of(f.image) != "turn":
                raise Unsure("turn", "not a turn screen")
            return 8

        def selected(f: Frame) -> str:
            raise Unsure("selected", "not read here")

        return Perception(classify=classify, identify=identify, selected=selected, turn=turn)

    monkeypatch.setattr(cli, "game_lifecycle", game_lifecycle)
    monkeypatch.setattr(cli, "open_session", open_session)
    monkeypatch.setattr(wiring, "real_perception", perception)
    return made


def run_logs(tmp_path: Path) -> list[str]:
    out: list[str] = []
    for p in sorted((tmp_path / "runs").glob("*/log.jsonl")):
        out += [json.loads(line)["msg"] for line in p.read_text(encoding="utf-8").splitlines()]
    return out


def test_run_refuses_live_when_dry_run(bot_session: dict[str, object], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["run", "--live", "--config", bot_cfg(tmp_path, dry_run=True)])
    assert result.exit_code == 1 and cli.LIVE_REFUSED in result.output
    assert "device" not in bot_session and bot_session["lc_live"] == []  # nothing opened, nothing built


def test_run_is_dry_without_live(bot_session: dict[str, object], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["run", "--config", bot_cfg(tmp_path, dry_run=False)])
    assert result.exit_code == 5, result.output  # stopped by the (scripted) stop key
    assert bot_session["live"] is False and set(bot_session["lc_live"]) == {False}  # type: ignore[arg-type]


def test_run_is_live_only_with_the_flag_and_the_config(bot_session: dict[str, object], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["run", "--live", "--config", bot_cfg(tmp_path, dry_run=False)])
    assert result.exit_code == 5, result.output
    assert bot_session["live"] is True and set(bot_session["lc_live"]) == {True}  # type: ignore[arg-type]


def test_run_trainee_refuses_ambiguous_card(bot_session: dict[str, object], tmp_path: Path) -> None:
    args = ["run", "--trainee", "Kitasan Black", "--live", "--config", bot_cfg(tmp_path, dry_run=False)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1 and "ambiguous" in result.output
    assert "device" not in bot_session and bot_session["lc_live"] == []  # nothing opened, nothing built


def test_run_trainee_refuses_an_unknown_card(bot_session: dict[str, object], tmp_path: Path) -> None:
    args = ["run", "--trainee", "No Such Uma", "--live", "--config", bot_cfg(tmp_path, dry_run=False)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1 and "no trainee matches" in result.output and "device" not in bot_session


def _shadow_readers(monkeypatch: pytest.MonkeyPatch) -> None:
    """The career policy's readers read a fixed Career turn (turn 8) instead of the turn screen's pixels."""
    from tests.policy.states import turn_state
    from umabot.policy.readers import CareerReaders

    def real_readers(lib: object, ocr: object) -> CareerReaders:
        def facility(f: Frame, expect: str | None) -> object:
            raise Unsure("facility", "unused")

        return CareerReaders(turn_state=lambda f: turn_state(turn=8), facility=facility, has=lambda f, n: False)  # type: ignore[arg-type]

    monkeypatch.setattr(wiring, "real_readers", real_readers)


def test_run_trainee_without_live_is_shadow(
    bot_session: dict[str, object], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.policy.states import turn_state

    _shadow_readers(monkeypatch)
    plain = wiring.real_perception

    def with_state(cfg: object, lib: object, registry: object, ocr: object) -> Perception:
        p = plain(cfg, lib, registry, ocr)  # type: ignore[arg-type]
        return Perception(p.classify, p.identify, p.selected, p.turn, turn_state=lambda f: turn_state(turn=8))

    def no_bot(*a: object, **k: object) -> object:
        raise AssertionError("shadow mode built a Bot")

    monkeypatch.setattr(wiring, "build_bot", no_bot)
    monkeypatch.setattr(wiring, "real_perception", with_state)
    bot_session["stop_after"] = 1.0
    bot_session["stop_when"] = lambda: any("shadow: do open_training" in s for s in run_logs(tmp_path))
    args = ["run", "--trainee", "Crane's Ambition", "--config", bot_cfg(tmp_path, dry_run=False)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert "shadow: do open_training on career_turn" in result.output
    dev = bot_session["device"]
    assert dev.clicks == [] and dev.keys == []  # type: ignore[attr-defined]
    assert bot_session["live"] is False
    con = sqlite3.connect(tmp_path / "runs" / "umabot.sqlite")
    try:
        ((chosen, shadow),) = con.execute("SELECT chosen, shadow FROM decisions").fetchall()
        ((note, ended),) = con.execute("SELECT note, ended FROM careers").fetchall()
    finally:
        con.close()
    assert (chosen, shadow, note) == ("scan", 1, "shadow") and ended is not None  # ended: a later --resume skips it


def _shadow_dataset(root: Path, split: str = "dev") -> Path:
    from umabot.perception.dataset import FrameRecord

    (root / "sh").mkdir(parents=True)
    (root / "sessions.json").write_text(json.dumps({"sh": split}), encoding="utf-8")
    cv2.imwrite(str(root / "sh" / "aaaaaaaaaaaa.webp"), np.full((108, 192, 3), 60, np.uint8))
    rec = FrameRecord(id="aaaaaaaaaaaa", session="sh", split="dev", t=0.0, screen="career_turn", verified=True,
                      fields={"turn": 8})  # fmt: skip
    (root / "sh" / "labels.jsonl").write_text(rec.model_dump_json() + "\n", encoding="utf-8")
    return root


def test_shadow_cli_writes_its_own_db(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _shadow_readers(monkeypatch)
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", _shadow_dataset(tmp_path / "ds"))
    args = ["shadow", "sh", "--trainee", "Crane's Ambition", "--config", bot_cfg(tmp_path, dry_run=True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert "turn beats 1, decided 1, refused 0" in result.output and "do open_training" in result.output
    (db_path,) = (tmp_path / "runs").glob("*/shadow.sqlite")
    con = sqlite3.connect(db_path)
    try:
        rows = con.execute("SELECT shadow FROM decisions").fetchall()
    finally:
        con.close()
    assert rows == [(1,)]
    assert not (tmp_path / "runs" / "umabot.sqlite").exists()  # the main run DB is never touched


def test_shadow_cli_exits_1_when_a_turn_beat_has_no_decision(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from umabot.policy.readers import CareerReaders

    def real_readers(lib: object, ocr: object) -> CareerReaders:
        def unreadable(f: Frame) -> object:
            raise Unsure("turn", "unreadable")

        def facility(f: Frame, expect: str | None) -> object:
            raise Unsure("facility", "unused")

        return CareerReaders(turn_state=unreadable, facility=facility, has=lambda f, n: False)  # type: ignore[arg-type]

    monkeypatch.setattr(wiring, "real_readers", real_readers)
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", _shadow_dataset(tmp_path / "ds"))
    args = ["shadow", "sh", "--trainee", "Crane's Ambition", "--config", bot_cfg(tmp_path, dry_run=True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1 and "turn beats 1, decided 0, refused 1" in result.output


def test_shadow_cli_refuses_a_golden_session(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", _shadow_dataset(tmp_path / "ds", split="golden"))
    args = ["shadow", "sh", "--trainee", "Crane's Ambition", "--config", bot_cfg(tmp_path, dry_run=True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1 and "not dev" in result.output


def test_shadow_cli_refuses_an_ambiguous_card(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", _shadow_dataset(tmp_path / "ds"))
    args = ["shadow", "sh", "--trainee", "Kitasan Black", "--config", bot_cfg(tmp_path, dry_run=True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1 and "ambiguous" in result.output


def test_run_trainee_plays_the_career_policy(bot_session: dict[str, object], tmp_path: Path) -> None:
    # The scripted perception reads no turn state, so the career policy pauses on the first turn screen: the wiring
    # (plan, scenario, run DB, flows) is all there is to see.
    bot_session["stop_after"] = 60.0  # the pause ends the run; the stop key is only a backstop
    args = ["run", "--trainee", "Crane's Ambition", "--live", "--config", bot_cfg(tmp_path, dry_run=False)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 3, result.output
    assert "no turn state" in " ".join(run_logs(tmp_path))
    con = sqlite3.connect(tmp_path / "runs" / "umabot.sqlite")
    try:
        (data,) = con.execute("SELECT data_json FROM events WHERE kind = 'start'").fetchone()
        (memory,) = con.execute("SELECT data_json FROM memory").fetchone()
    finally:
        con.close()
    assert json.loads(data)["policy"] == "CareerPolicy" and "Crane's Ambition" in memory


@pytest.mark.parametrize(
    "args",
    [["--new-career", "--trainee", "Crane's Ambition"], ["--new-career", "--live"]],
    ids=["without-live", "without-trainee"],
)
def test_run_new_career_needs_live_and_a_trainee(
    bot_session: dict[str, object], tmp_path: Path, args: list[str]
) -> None:
    result = CliRunner().invoke(app, ["run", *args, "--config", bot_cfg(tmp_path, dry_run=False)])
    assert result.exit_code == 1 and cli.NEW_CAREER_NEEDS in result.output
    assert "device" not in bot_session  # nothing opened


def test_run_new_career_wraps_the_career_policy(bot_session: dict[str, object], tmp_path: Path) -> None:
    # The scripted game is on a Career turn screen: a career is already running, so the starter pauses (it never plays
    # a career it didn't start, and never starts a second one) and nothing is sent.
    bot_session["stop_after"] = 60.0
    args = ["run", "--trainee", "Crane's Ambition", "--live", "--new-career"]
    result = CliRunner().invoke(app, [*args, "--config", bot_cfg(tmp_path, dry_run=False)])
    assert result.exit_code == 3, result.output
    assert "a career is already running" in " ".join(run_logs(tmp_path))
    con = sqlite3.connect(tmp_path / "runs" / "umabot.sqlite")
    try:
        (data,) = con.execute("SELECT data_json FROM events WHERE kind = 'start'").fetchone()
    finally:
        con.close()
    assert json.loads(data)["policy"] == "StartPolicy"


def test_run_without_trainee_keeps_hold_policy(bot_session: dict[str, object], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["run", "--config", bot_cfg(tmp_path, dry_run=False)])
    assert result.exit_code == 5, result.output
    con = sqlite3.connect(tmp_path / "runs" / "umabot.sqlite")
    try:
        (data,) = con.execute("SELECT data_json FROM events WHERE kind = 'start'").fetchone()
    finally:
        con.close()
    assert json.loads(data)["policy"] == "HoldPolicy"


def test_fault_closed_needs_live(bot_session: dict[str, object], tmp_path: Path) -> None:
    args = ["tour", "--fault", "closed@40", "--config", bot_cfg(tmp_path, dry_run=False)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1 and "--fault closed needs --live" in result.output
    assert "device" not in bot_session and bot_session["lc_live"] == []


def test_fault_syntax_is_refused(bot_session: dict[str, object], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["run", "--fault", "boom@3", "--config", bot_cfg(tmp_path, dry_run=True)])
    assert result.exit_code == 1 and "--fault" in result.output and "device" not in bot_session


def test_nav_goes_to_screen(bot_session: dict[str, object], tmp_path: Path) -> None:
    bot_session["stop_after"] = 30.0
    result = CliRunner().invoke(app, ["nav", "training_preview", "--config", bot_cfg(tmp_path, dry_run=True)])
    assert result.exit_code == 0, result.output
    dev: ScriptDevice = bot_session["device"]  # type: ignore[assignment]
    assert dev.labels == ["open_training"] and dev.state == "training"
    assert bot_session.get("closed") is True
    logs = run_logs(tmp_path)
    assert any("open_training" in s for s in logs) and any("exit OK" in s for s in logs)


def test_nav_leaves_an_open_career_alone(bot_session: dict[str, object], tmp_path: Path) -> None:
    # live 2026-11-26: a dry `umabot nav home` between runs ended the owner's career in progress (42 turns) as a
    # "stale open career", and left its own row open for `--resume` to find. nav is no career.
    from umabot.telemetry.rundb import RunDb

    (tmp_path / "runs").mkdir(parents=True, exist_ok=True)
    db = RunDb(tmp_path / "runs" / "umabot.sqlite")
    career = db.open_career("run")
    db.close()
    bot_session["stop_after"] = 30.0
    result = CliRunner().invoke(app, ["nav", "training_preview", "--config", bot_cfg(tmp_path, dry_run=True)])
    assert result.exit_code == 0, result.output
    db = RunDb(tmp_path / "runs" / "umabot.sqlite")
    try:
        assert db.current_career() == career
    finally:
        db.close()


@pytest.mark.parametrize("screen", ["nowhere", "dialog", "unknown"])
def test_nav_refuses_a_screen_it_cannot_go_to(bot_session: dict[str, object], tmp_path: Path, screen: str) -> None:
    result = CliRunner().invoke(app, ["nav", screen, "--config", bot_cfg(tmp_path, dry_run=True)])
    assert result.exit_code == 1 and "career_turn" in result.output and "device" not in bot_session


def test_live_run_launches_missing_game(bot_session: dict[str, object], tmp_path: Path) -> None:
    events: list[str] = bot_session["events"]  # type: ignore[assignment]

    class Missing(FakeLifecycle):  # no game window: a watchdog restart after the game crashed
        def launch(self) -> None:
            events.append("launch")
            super().launch()

    lc = Missing(running=False)
    bot_session["lifecycle"] = lc
    result = CliRunner().invoke(app, ["run", "--live", "--config", bot_cfg(tmp_path, dry_run=False)])
    assert result.exit_code == 5, result.output
    assert lc.launches == 1 and events == ["launch", "session"]


def test_cold_launch_waits_out_blank_boot_frames(
    bot_session: dict[str, object], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Live session 2026-11-13: the game the bot had just launched showed a blank (black) frame while booting; the
    # first frame raised GameUnavailable and recovery closed and relaunched the game. A cold start must wait for a
    # usable frame (up to recovery.boot_timeout_s), like the restart rung's boot does, before the bot starts.
    lc = FakeLifecycle(running=False)
    bot_session["lifecycle"] = lc
    bot_session["stop_after"] = 1.5
    opened = cli.open_session
    blank = {"left": 5}

    def booting_session(cfg: UmabotConfig, live: bool) -> Session:
        s = opened(cfg, live)
        real_frame = s.device.frame

        def frame() -> Frame:
            if blank["left"] > 0:
                blank["left"] -= 1
                raise GameUnavailable("no usable frame: the frame is blank (no game content)")
            return real_frame()

        s.device.frame = frame  # type: ignore[method-assign]
        return s

    monkeypatch.setattr(cli, "open_session", booting_session)
    result = CliRunner().invoke(app, ["run", "--live", "--config", bot_cfg(tmp_path, dry_run=False)])
    assert result.exit_code == 5, result.output
    assert lc.launches == 1 and lc.closes == 0, result.output
    assert "restart" not in result.output and blank["left"] == 0
    assert "the game is drawing" in result.output


def test_missing_game_without_live_is_a_clear_error(bot_session: dict[str, object], tmp_path: Path) -> None:
    lc = FakeLifecycle(running=False)
    bot_session["lifecycle"] = lc
    result = CliRunner().invoke(app, ["run", "--config", bot_cfg(tmp_path, dry_run=False)])
    assert result.exit_code == 1 and "Start the game first" in result.output
    assert lc.launches == 0 and "device" not in bot_session


def test_live_run_gives_up_when_the_game_never_opens(bot_session: dict[str, object], tmp_path: Path) -> None:
    lc = FakeLifecycle(running=False, launch_ok=False)
    bot_session["lifecycle"] = lc
    cfg = tmp_path / "bot.yaml"
    cfg.write_text("safety:\n  dry_run: false\ngame:\n  launch_timeout_s: 0.2\n" + FAST, encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "--live", "--config", str(cfg)])
    assert result.exit_code == 1 and "no game window" in result.output
    assert lc.launches == 1 and "device" not in bot_session


def test_bot_commands_use_the_tmp_run_db(bot_session: dict[str, object], tmp_path: Path) -> None:
    real = ROOT / "runs" / "umabot.sqlite"
    before = real.stat().st_mtime_ns if real.exists() else None
    result = CliRunner().invoke(app, ["run", "--config", bot_cfg(tmp_path, dry_run=True)])
    assert result.exit_code == 5, result.output
    assert (tmp_path / "runs" / "umabot.sqlite").exists()
    assert (real.stat().st_mtime_ns if real.exists() else None) == before


def test_resume_option_continues_the_career(bot_session: dict[str, object], tmp_path: Path) -> None:
    # 0.4 s of real time was too little on a busy machine (live bot and sims running, 2026-11-16): the resumed run
    # sometimes stopped before it read turn 8 and the test failed every other try
    bot_session["stop_after"] = 2.0
    cfg = bot_cfg(tmp_path, dry_run=True)
    assert CliRunner().invoke(app, ["run", "--config", cfg]).exit_code == 5
    result = CliRunner().invoke(app, ["run", "--resume", "--config", cfg])
    assert result.exit_code == 5, result.output
    assert "resume continue turn 8" in run_logs(tmp_path)
    con = sqlite3.connect(tmp_path / "runs" / "umabot.sqlite")
    try:
        assert con.execute("SELECT COUNT(*) FROM careers").fetchone()[0] == 1
    finally:
        con.close()


def test_heartbeat_option_writes_there(bot_session: dict[str, object], tmp_path: Path) -> None:
    hb = tmp_path / "watch" / "heartbeat.json"
    bot_session["stop_when"] = hb.exists
    args = ["tour", "--rounds", "0", "--heartbeat", str(hb), "--config", bot_cfg(tmp_path, dry_run=True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 5, result.output
    rec = read_heartbeat(hb)
    assert rec is not None and rec.pid == os.getpid()  # the watchdog reads this file
    assert not list((tmp_path / "runs").glob("*/heartbeat.json"))


def test_fault_is_not_injected_again_on_resume(bot_session: dict[str, object], tmp_path: Path) -> None:
    # A watchdog restart passes the same --fault plus --resume: the restarted bot must not hang (or close) again.
    args = ["run", "--resume", "--fault", "hang@0", "--config", bot_cfg(tmp_path, dry_run=True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 5, result.output
    logs = run_logs(tmp_path)
    assert any("not injected" in s for s in logs) and not any(s.startswith("fault:") for s in logs)


@pytest.mark.parametrize("command", ["run", "nav", "tour", "watch", "record", "notify", "bench-perception", "replay"])
def test_every_command_help_renders(command: str) -> None:
    # Live session 2026-11-13: `umabot run --help` crashed because rich read "[/R]" in the --fault help as markup.
    result = CliRunner().invoke(app, [command, "--help"])
    assert result.exit_code == 0, result.output
    assert "Usage" in result.output


# --- replay (plan M3 Task 11) ---------------------------------------------------------------------------------------

MINI = [  # (fixture frame, screen, turn): turn -> Training -> turn -> Skills -> turn, on the real graph
    ("screens/career_turn/fs-20261112-195119-792.png", "career_turn", 10),
    ("screens/training_preview/fs-20261112-195143-760.png", "training_preview", None),
    ("screens/career_turn/20261112-163350-423.png", "career_turn", 10),
    ("screens/skill_list/fs-20261112-195157-368.png", "skill_list", None),
    ("screens/career_turn/20261112-163351-090.png", "career_turn", 10),
]


@pytest.fixture(scope="module")
def mini_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A one-session dataset ("mini") made of fixture frames, laid out as datasets/ is (written once per module; lossy
    WebP, because lossless takes ~4 s a frame: the frame ids are only names here)."""
    from umabot.perception.dataset import FrameRecord, pixel_id

    root = tmp_path_factory.mktemp("datasets")
    (root / "mini").mkdir()
    (root / "sessions.json").write_text(json.dumps({"mini": "dev"}), encoding="utf-8")
    lines = []
    for i, (rel, screen, turn) in enumerate(MINI):
        img = cv2.imread(str(FIX / rel))
        fid = pixel_id(img)
        cv2.imwrite(str(root / "mini" / f"{fid}.webp"), img, [cv2.IMWRITE_WEBP_QUALITY, 95])
        fields: dict[str, int | str | None] = {"turn": turn} if turn is not None else {}
        rec = FrameRecord(id=fid, session="mini", split="dev", t=3.0 * i, screen=screen, fields=fields, verified=True)
        lines.append(rec.model_dump_json())
    (root / "mini" / "labels.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return root


def mini_dataset(base: Path, root: Path, split: str = "dev") -> Path:
    """A copy of the mini dataset with its session marked `split`."""
    import shutil

    shutil.copytree(base, root)
    (root / "sessions.json").write_text(json.dumps({"mini": split}), encoding="utf-8")
    return root


def test_replay_command_writes_report(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mini_root: Path) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", mini_dataset(mini_root, tmp_path / "datasets"))
    result = CliRunner().invoke(app, ["replay", "mini", "--runs", "2", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 0, result.output
    assert "gate: PASS (2/2)" in result.output
    (report,) = (tmp_path / "runs").glob("*/replay.json")
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["verdict"] == "PASS" and [r["gate"] for r in data["runs"]] == [[], []]
    assert [r["result"]["seed"] for r in data["runs"]] == [1, 2] and data["runs"][0]["result"]["finished"]


def test_replay_command_fails_when_a_run_fails_the_gate(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mini_root: Path
) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", mini_dataset(mini_root, tmp_path / "datasets"))
    monkeypatch.setattr("umabot.supervisor.replay_run.gate", lambda r: ["7: made up"])
    result = CliRunner().invoke(app, ["replay", "mini", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 1 and "gate: FAIL (0/1)" in result.output


def test_replay_command_refuses_a_golden_session(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mini_root: Path
) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", mini_dataset(mini_root, tmp_path / "datasets", split="golden"))
    result = CliRunner().invoke(app, ["replay", "mini", "--config", cfg_file(tmp_path, True)])
    assert result.exit_code == 1 and "not dev" in result.output and not (tmp_path / "runs").exists()


def test_replay_command_refuses_an_unknown_fault_kind(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "DATASETS_DIR_OVERRIDE", tmp_path / "no-datasets")  # refused before any is read
    args = ["replay", "mini", "--faults", "frozen,meteor", "--config", cfg_file(tmp_path, True)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1 and "meteor" in result.output


def packets_cfg(tmp_path: Path, enabled: bool, port: int) -> str:
    p = tmp_path / "bot.yaml"
    p.write_text(
        "safety:\n  dry_run: true\npackets:\n  enabled: "
        + ("true" if enabled else "false")
        + f"\n  port: {port}\n"
        + FAST,
        encoding="utf-8",
    )
    return str(p)


def _free_udp_port() -> int:
    import socket

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port: int = s.getsockname()[1]
    s.close()
    return port


def test_run_records_packets_when_enabled(bot_session: dict[str, object], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["run", "--config", packets_cfg(tmp_path, True, _free_udp_port())])
    assert result.exit_code == 5, result.output
    assert len(list((tmp_path / "runs").glob("*/packets.jsonl"))) == 1
    assert any(m.startswith("packets: recording to") for m in run_logs(tmp_path))


def test_run_does_not_listen_by_default(bot_session: dict[str, object], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["run", "--config", packets_cfg(tmp_path, False, _free_udp_port())])
    assert result.exit_code == 5, result.output
    assert list((tmp_path / "runs").glob("*/packets.jsonl")) == []


def test_run_goes_on_when_the_packet_port_is_taken(bot_session: dict[str, object], tmp_path: Path) -> None:
    from umabot.device.packets import PacketListener

    held = PacketListener(0)
    held.start()
    try:
        result = CliRunner().invoke(app, ["run", "--config", packets_cfg(tmp_path, True, held.port)])
    finally:
        held.stop()
    assert result.exit_code == 5, result.output
    assert any("not recording" in m for m in run_logs(tmp_path))


def test_run_without_a_trainee_says_it_only_holds(bot_session: dict[str, object], tmp_path: Path) -> None:
    # shortcuts audit: `umabot run` with no --trainee held on the turn screen forever with no word of why
    result = CliRunner().invoke(app, ["run", "--config", bot_cfg(tmp_path, dry_run=True)])
    assert "no --trainee" in result.output and "won't play" in result.output


def test_timing_reports_a_run_folder_and_writes_the_table(tmp_path: Path) -> None:
    import json as _json

    run = tmp_path / "20261121-002018-5a72c43d"
    run.mkdir()
    lines = [
        {"ts": "2026-11-21T00:20:18.000", "run_id": "5a72c43d", "msg": "bot: start"},
        {"ts": "2026-11-21T00:20:20.000", "run_id": "5a72c43d", "msg": "nav: open_training: tap"},
        {"ts": "2026-11-21T00:20:23.000", "run_id": "5a72c43d", "msg": "nav: back_training: Escape"},
    ]
    (run / "log.jsonl").write_text("".join(_json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    out = tmp_path / "timing.md"
    db = tmp_path / "none.sqlite"
    result = CliRunner().invoke(app, ["timing", "--run", str(run), "--db", str(db), "--out", str(out)])
    assert result.exit_code == 0, result.output
    text = out.read_text(encoding="utf-8")
    assert "| career_turn | 1 |" in text and "log.jsonl" in text
    assert "No careers" in text


def test_timing_without_runs_says_so(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["timing", "--run", str(tmp_path / "nope-*")])
    assert result.exit_code == 1 and "no run folders" in result.output


def test_career_report_prints_the_last_finished_career(tmp_path: Path) -> None:
    from tests.telemetry.test_career_report import _career

    db, cid = _career(tmp_path)
    result = CliRunner().invoke(app, ["career-report", "--db", str(db)])
    assert result.exit_code == 0, result.output
    assert f"career {cid}: S+ 16,149" in result.output and "| end of Junior (24) |" in result.output


def test_career_report_without_careers_says_so(tmp_path: Path) -> None:
    from umabot.telemetry.rundb import RunDb

    RunDb(tmp_path / "db.sqlite").close()
    result = CliRunner().invoke(app, ["career-report", "--db", str(tmp_path / "db.sqlite")])
    assert result.exit_code == 0 and "no finished careers" in result.output


def test_checkup_prints_findings_and_never_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    from umabot.platform import checkup

    monkeypatch.setattr(checkup, "probe", lambda window_title="": checkup.MachineStatus(True, False, "Power saver",
                                                                                       True, "normal"))  # fmt: skip
    result = CliRunner().invoke(app, ["checkup"])
    assert result.exit_code == 0 and "on battery" in result.output and "Power saver" in result.output
    monkeypatch.setattr(
        checkup, "probe", lambda window_title="": checkup.MachineStatus(False, False, "High", True, None)
    )
    result = CliRunner().invoke(app, ["checkup"])
    assert result.exit_code == 0 and "nothing to change" in result.output


# --- M7 dailies (plan Task 9): `umabot dailies` ----------------------------------------------------------------------


def dailies_cfg(tmp_path: Path, dry_run: bool, on: bool = True) -> str:
    p = tmp_path / "umabot.yaml"
    switches = "dailies:\n  collect: true\n" if on else ""
    p.write_text(f"safety:\n  dry_run: {'true' if dry_run else 'false'}\n{switches}", encoding="utf-8")
    return str(p)


def test_dailies_with_every_switch_off_does_nothing(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["dailies", "--config", dailies_cfg(tmp_path, dry_run=True, on=False)])
    assert result.exit_code == 0 and "every switch is off" in result.output  # no session: the autouse fixture


@pytest.mark.parametrize(
    ("live", "code", "marked"),
    [(True, 0, True), (True, 3, False), (False, 0, False)],  # only a live run that ended OK marks the game day
)
def test_dailies_marks_the_game_day_only_after_a_live_run_that_ends_ok(
    fake: dict[str, object], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, live: bool, code: int, marked: bool
) -> None:
    import typer

    from umabot.meta.dailies.policy import DailyPolicy
    from umabot.supervisor.dailies_day import game_day
    from umabot.telemetry.rundb import RunDb

    def fake_bot(make_policy: object, *, cfg: UmabotConfig, make_policy_for: Callable[..., object], **kw: object):  # type: ignore[no-untyped-def]
        # dailies run outside a career: recovery's home is Home, whatever the config says (app_live: career_turn)
        assert cfg.recovery.home == "home" and kw["career_run"] is False
        session = cli.open_session(cfg, live)
        policy = make_policy_for(cli.new_run(tmp_path / "runs"), session, lambda s: None)
        assert isinstance(policy, DailyPolicy) and [f.name for f in policy.flows] == ["collect"]
        raise typer.Exit(code)

    monkeypatch.setattr(cli, "_bot_command", fake_bot)
    args = ["dailies", "--config", dailies_cfg(tmp_path, dry_run=not live)] + (["--live"] if live else [])
    result = CliRunner().invoke(app, args)
    assert result.exit_code == code, result.output
    db = RunDb(tmp_path / "runs" / "umabot.sqlite")
    try:
        assert db.dailies_done(game_day(time.time())) is marked
    finally:
        db.close()
