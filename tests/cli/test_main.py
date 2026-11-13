from pathlib import Path

import cv2
import numpy as np
import pytest
from typer.testing import CliRunner

import umabot
from umabot.cli import main as cli
from umabot.cli.main import Session, app
from umabot.core.geometry import Rect, Viewport
from umabot.device.fake import FakeDevice
from umabot.navigation.actor import Actor
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
TURN = cv2.imread(str(sorted((ROOT / "tests" / "fixtures" / "screens" / "career_turn").glob("fs-*.png"))[0]))
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


class NoOcr:
    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        return ""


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


def test_watch_command_passes_heartbeat_and_resume(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import sys

    argvs: list[list[str]] = []
    codes = [1, 0]  # the first bot crashes, the restarted one finishes

    def spawn_bot(argv: list[str]) -> ScriptedChild:
        argvs.append(argv)
        return ScriptedChild(codes.pop(0))

    monkeypatch.setattr(cli, "spawn_bot", spawn_bot)
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("watchdog:\n  check_s: 0.01\nnotify:\n  windows: false\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["watch", "--config", str(cfg), "--", "tour", "--rounds", "2", "--live"])
    assert result.exit_code == 0, result.output
    (run_dir,) = (tmp_path / "runs").iterdir()
    hb = str(run_dir / "heartbeat.json")
    first = [sys.executable, "-m", "umabot.cli", "tour", "--rounds", "2", "--live", "--heartbeat", hb]
    assert argvs == [first, [*first, "--resume"]]
    assert (run_dir / "watchdog.jsonl").read_text(encoding="utf-8").count("\n") >= 2
    assert "code 1" in (run_dir / "notifications.jsonl").read_text(encoding="utf-8")


def test_watch_returns_the_bots_pause(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cli, "spawn_bot", lambda argv: ScriptedChild(3))
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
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
