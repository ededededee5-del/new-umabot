"""SimUma with a running style gain.ts has no name for (D3, M5 review minor).

`SimUma.to_json` looked the style up in STRATEGY and raised a bare KeyError for anything outside Front/Pace/Late/End.
A style the simulator can't run is no answer, like any other simulator failure: `gain` returns None with the reason in
`last_error`, and never starts node.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from umabot.sim.skill_gain import SimUma, SkillGainSim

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
KNOWN = 200362  # Straightaway Adept, in the copy's skill_data.json (tests/sim/test_skill_gain.py)


def test_to_json_names_the_style_it_cannot_map() -> None:
    with pytest.raises(ValueError, match="Runaway"):
        replace(UMA, style="Runaway").to_json()


def test_a_style_the_simulator_has_no_name_for_is_no_gain(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def runner(argv: list[str]) -> str:
        calls.append(argv)
        return "mean:\t1.0\n"

    s = SkillGainSim(cache=tmp_path / "gain.sqlite", runner=runner)
    assert s.known(KNOWN)
    assert s.gain(10606, replace(UMA, style="Runaway"), KNOWN) is None
    assert "Runaway" in s.last_error and calls == []
