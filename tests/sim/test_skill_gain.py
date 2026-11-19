"""M5 Task 5: uma-skill-tools' gain.ts behind a Python wrapper with a SQLite cache."""

from __future__ import annotations

import json
import subprocess
from dataclasses import replace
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


# --- HP model (docs/milestones/r-hp-skills-2026-11-19.md) ------------------------------------------------------------
# gain.ts raced both umas with NoopHpPolicy: HP never ran out and a heal's recover() did nothing, so every recovery
# skill simulated at exactly 0 whatever the stamina.

KIKUKA = 10810  # Kyoto 3000 (Kikuka Sho), uma-skill-tools course id
JAPAN_CUP = 10606  # Tokyo 2400
CORNER_RECOVERY = 200352  # Corner Recovery ○: a white heal (1.5 % of max HP) on a mid-race corner
STRAIGHT_SKILL = KNOWN  # a speed skill, no recovery


class UmaFileRunner(FakeRunner):
    """A fake that also keeps the uma file gain.ts would read (the last argument)."""

    def __init__(self, out: str) -> None:
        super().__init__(out)
        self.umas: list[dict[str, object]] = []

    def __call__(self, argv: list[str]) -> str:
        self.umas.append(json.loads(Path(argv[-1]).read_text(encoding="utf-8")))
        return super().__call__(argv)


def test_without_the_hp_model_the_tool_runs_as_before(tmp_path: Path) -> None:
    run = UmaFileRunner(MEAN.format(0.5))
    SkillGainSim(cache=tmp_path / "g.sqlite", runner=run).gain(KIKUKA, UMA, KNOWN)
    assert "--hp" not in run.calls[0]
    assert run.umas[0]["stamina"] == 800


def test_the_hp_model_passes_the_hp_flag_and_the_career_stamina_bonus(tmp_path: Path) -> None:
    run = UmaFileRunner(MEAN.format(0.5))
    SkillGainSim(cache=tmp_path / "g.sqlite", runner=run, hp=True, stamina_bonus=400).gain(KIKUKA, UMA, KNOWN)
    assert "--hp" in run.calls[0]
    assert run.umas[0]["stamina"] == 1200  # bucketed 800 + career races' hidden ~400 (05_race_mechanics.md)


def test_gains_with_and_without_the_hp_model_are_cached_apart(tmp_path: Path) -> None:
    cache = tmp_path / "g.sqlite"
    assert SkillGainSim(cache=cache, runner=FakeRunner(MEAN.format(0.0))).gain(KIKUKA, UMA, CORNER_RECOVERY) == 0.0
    hp = SkillGainSim(cache=cache, runner=FakeRunner(MEAN.format(1.5)), hp=True, stamina_bonus=400)
    assert hp.gain(KIKUKA, UMA, CORNER_RECOVERY) == 1.5
    other_bonus = SkillGainSim(cache=cache, runner=FakeRunner(MEAN.format(0.7)), hp=True, stamina_bonus=0)
    assert other_bonus.gain(KIKUKA, UMA, CORNER_RECOVERY) == 0.7


def _real(tmp_path: Path, hp: bool, stamina_bonus: int = 400) -> SkillGainSim:
    """The real tool as the bot runs it with kb.hp_skills on (the career races' hidden ~400 stamina added)."""
    return SkillGainSim(
        cache=tmp_path / f"real-{hp}-{stamina_bonus}.sqlite",
        nsamples=100,
        hp=hp,
        stamina_bonus=stamina_bonus,
        timeout_s=60.0,
    )


needs_tool = pytest.mark.skipif(not (ROOT_DIR / "node_modules").exists(), reason="uma-skill-tools not installed")


@pytest.mark.slow
@needs_tool
def test_a_recovery_skill_is_worth_more_at_stamina_500_than_1100_on_3000_m(tmp_path: Path) -> None:
    sim_hp = _real(tmp_path, hp=True)
    short = sim_hp.gain(KIKUKA, replace(UMA, stamina=500), CORNER_RECOVERY)
    plenty = sim_hp.gain(KIKUKA, replace(UMA, stamina=1100), CORNER_RECOVERY)
    assert short is not None and plenty is not None, sim_hp.last_error
    assert short > plenty + 1.0  # measured 2026-11-19: 6.47 against 3.30 バ身 (100 samples, seed 1)


@pytest.mark.slow
@needs_tool
def test_a_recovery_skill_stays_near_zero_when_stamina_is_plenty(tmp_path: Path) -> None:
    g = _real(tmp_path, hp=True).gain(JAPAN_CUP, replace(UMA, stamina=1100), CORNER_RECOVERY)
    assert g is not None and g < 0.1  # 2400 m at 1100 (+400): no HP shortfall to cover


@pytest.mark.slow
@needs_tool
def test_without_the_hp_model_a_recovery_skill_is_worth_nothing(tmp_path: Path) -> None:
    # the bug, kept as the switch-off behaviour: no HP model, no value, even 300 stamina short on 3000 m
    assert _real(tmp_path, hp=False).gain(KIKUKA, replace(UMA, stamina=500), CORNER_RECOVERY) == 0.0


@pytest.mark.slow
@needs_tool
def test_the_hp_model_leaves_a_speed_skill_unchanged_when_stamina_is_plenty(tmp_path: Path) -> None:
    plenty = replace(UMA, stamina=1200)
    with_hp = _real(tmp_path, hp=True, stamina_bonus=0).gain(JAPAN_CUP, plenty, STRAIGHT_SKILL)
    without = _real(tmp_path, hp=False, stamina_bonus=0).gain(JAPAN_CUP, plenty, STRAIGHT_SKILL)
    assert with_hp is not None and without is not None
    assert with_hp == without and with_hp > 0
