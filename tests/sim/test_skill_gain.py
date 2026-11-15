"""M5 Task 5: uma-skill-tools' gain.ts behind a Python wrapper with a SQLite cache."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from umabot.sim.skill_gain import ROOT_DIR, SimUma, SkillGainSim, bucket

UMA = SimUma(
    speed=1234,
    stamina=800,
    power=900,
    guts=400,
    wit=650,
    style="Pace",
    distance_apt="A",
    surface_apt="A",
    style_apt="A",
)
KNOWN = 200362  # Straightaway Adept, in the copy's skill_data.json


class FakeRunner:
    def __init__(self, out: str | Exception) -> None:
        self.out = out
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str]) -> str:
        self.calls.append(argv)
        if isinstance(self.out, Exception):
            raise self.out
        return self.out


def sim(tmp_path: Path, runner: FakeRunner) -> SkillGainSim:
    return SkillGainSim(cache=tmp_path / "gain.sqlite", runner=runner)


def test_the_mean_gain_is_read_and_cached(tmp_path: Path) -> None:
    run = FakeRunner("min:\t0.00\nmax:\t1.20\nmedian:\t0.80\nmean:\t0.84\n")
    s = sim(tmp_path, run)
    assert s.gain(10606, UMA, KNOWN) == 0.84
    assert s.gain(10606, UMA, KNOWN) == 0.84 and len(run.calls) == 1
    again = sim(tmp_path, FakeRunner("mean:\t9.99\n"))  # a new process reads the same cache file
    assert again.gain(10606, UMA, KNOWN) == 0.84
    argv = run.calls[0]
    assert argv[argv.index("-c") + 1] == "10606" and argv[argv.index("-s") + 1] == str(KNOWN)
    assert argv[argv.index("--nsamples") + 1] == "200" and argv[argv.index("--seed") + 1] == "1"


def test_a_timeout_is_no_gain(tmp_path: Path) -> None:
    s = sim(tmp_path, FakeRunner(subprocess.TimeoutExpired("node", 20.0)))
    assert s.gain(10606, UMA, KNOWN) is None and "timeout" in s.last_error


def test_output_without_a_mean_is_no_gain_and_not_cached(tmp_path: Path) -> None:
    s = sim(tmp_path, FakeRunner("CONSISTENCY ERROR\n"))
    assert s.gain(10606, UMA, KNOWN) is None and "mean" in s.last_error
    assert sim(tmp_path, FakeRunner("mean:\t0.5\n")).gain(10606, UMA, KNOWN) == 0.5


def test_a_failing_tool_is_no_gain(tmp_path: Path) -> None:
    s = sim(tmp_path, FakeRunner(subprocess.CalledProcessError(1, "node", stderr="boom")))
    assert s.gain(10606, UMA, KNOWN) is None and s.last_error


def test_an_unknown_skill_is_not_simulated(tmp_path: Path) -> None:
    run = FakeRunner("mean:\t1.0\n")
    s = sim(tmp_path, run)
    assert not s.known(99999999)
    assert s.gain(10606, UMA, 99999999) is None and run.calls == []


def test_bucket_rounds_stats_down() -> None:
    b = bucket(UMA)
    assert (b.speed, b.stamina, b.power, b.guts, b.wit) == (1200, 800, 900, 400, 600)
    assert b.style == "Pace"


def test_the_uma_file_format() -> None:
    d = UMA.to_json()
    assert d["strategy"] == "Senkou" and d["wisdom"] == 650 and d["skills"] == []
    assert (d["distanceAptitude"], d["surfaceAptitude"], d["strategyAptitude"]) == ("A", "A", "A")


@pytest.mark.slow
@pytest.mark.skipif(not (ROOT_DIR / "node_modules").exists(), reason="uma-skill-tools not installed")
def test_the_real_tool_gives_a_number(tmp_path: Path) -> None:
    g = SkillGainSim(cache=tmp_path / "gain.sqlite", nsamples=50).gain(10606, UMA, KNOWN)
    assert isinstance(g, float) and g > 0


# --- final review fixes ----------------------------------------------------------------------------------------------

MEAN = "mean:\t{}\n"


def test_a_broken_cache_still_simulates(tmp_path: Path) -> None:
    s = SkillGainSim(cache=tmp_path, runner=FakeRunner(MEAN.format(0.84)))  # a folder: sqlite can't open it
    assert s.gain(10606, UMA, KNOWN) == 0.84


def test_undecodable_output_is_no_gain(tmp_path: Path) -> None:
    s = sim(tmp_path, FakeRunner(UnicodeDecodeError("utf-8", bytes([255]), 0, 1, "invalid start byte")))
    assert s.gain(10606, UMA, KNOWN) is None and s.last_error


def test_a_temp_folder_cleanup_error_is_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Windows: an antivirus scan can hold the temp uma file; its cleanup must not raise into the skill shop
    import tempfile

    real = tempfile.TemporaryDirectory
    kwargs: list[dict[str, object]] = []

    def recording(*a: object, **kw: object) -> tempfile.TemporaryDirectory[str]:
        kwargs.append(kw)
        return real(*a, **kw)  # type: ignore[call-overload,no-any-return]

    monkeypatch.setattr(tempfile, "TemporaryDirectory", recording)
    assert sim(tmp_path, FakeRunner(MEAN.format(0.3))).gain(10606, UMA, KNOWN) == 0.3
    assert kwargs == [{"ignore_cleanup_errors": True}]


def test_node_runs_without_a_console_window_and_decodes_leniently(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, object] = {}

    def run(argv: list[str], **kw: object) -> subprocess.CompletedProcess[str]:
        seen.update(kw)
        return subprocess.CompletedProcess(argv, 0, MEAN.format(0.1), "")

    monkeypatch.setattr(subprocess, "run", run)
    assert SkillGainSim(cache=tmp_path / "g.sqlite").gain(10606, UMA, KNOWN) == 0.1
    assert seen["creationflags"] == subprocess.CREATE_NO_WINDOW and seen["errors"] == "replace"
