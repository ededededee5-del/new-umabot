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


def test_rss_reading_is_real() -> None:
    assert 10 < cli._rss_mb() < 4096  # this Python process uses tens of MB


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
