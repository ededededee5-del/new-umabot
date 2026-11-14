"""Grand Concert facts: the committed data files load and pass every cross-check."""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml

from umabot.policy.scenarios.grand_concert.facts import DATA_DIR, FactsError, load_facts


def copy_with(tmp_path: Path, name: str, **edit: Any) -> Path:
    """Copy the data dir to tmp_path and edit one file in the copy."""
    dst = tmp_path / "data"
    shutil.copytree(DATA_DIR, dst)
    if name == "concerts.json":
        rows = json.loads((dst / name).read_text(encoding="utf-8"))
        for r in rows:
            if r["turn"] == 24:
                r["turn"] = edit["turn_24_to"]
        (dst / name).write_text(json.dumps(rows), encoding="utf-8")
    elif name == "playbook.yaml":
        pb = yaml.safe_load((dst / name).read_text(encoding="utf-8"))
        for song_id in edit["drop_periods"]:
            del pb["song_periods"]["values"][song_id]
        (dst / name).write_text(yaml.safe_dump(pb), encoding="utf-8")
    return dst


def test_committed_facts_load() -> None:
    f = load_facts()
    assert f.concert_turns() == (24, 36, 48, 60, 72) and f.lessons_from() == 5
    assert f.finale_race_turns() == (74, 76, 78)
    assert [t.turn for t in f.turns if t.camp] == [37, 38, 39, 40, 61, 62, 63, 64]
    assert f.next_concert(25) == 36 and f.next_concert(73) is None
    assert f.next_concert(24) == 24
    assert f.turn(1).year == "junior" and f.turn(78).year == "finale"
    assert f.turn(5).lessons and not f.turn(4).lessons
    assert f.stat_caps == {"speed": 1600, "stamina": 1300, "power": 1300, "guts": 1500, "wit": 1300}
    assert f.token_caps == (200, 250, 300, 350, 400)
    assert [m.turn for m in f.fan_milestones] == [51, 55, 71]


def test_song_costs_sum_to_the_published_totals() -> None:
    totals = Counter[str]()
    for s in load_facts().songs:
        totals.update(s.cost)
    assert dict(totals) == {"da": 252, "pa": 201, "vo": 150, "vi": 275, "co": 196}


def test_global_names_win() -> None:  # findings section 2.4
    names = {s.name for s in load_facts().songs}
    assert {"Grow Up and Shine!", "Sky-Blue Spring", "Fanfare for the Future!"} <= names


def test_energy_techniques_are_20_30_40() -> None:
    lessons = load_facts().lessons
    energy = [x for x in lessons if x.kind == "energy"]
    assert len(energy) == 15 and {x.energy for x in energy} == {20, 30, 40}
    assert all(x.energy is None for x in lessons if x.kind != "energy")


def test_every_song_has_a_period() -> None:
    songs = load_facts().songs
    assert len(songs) == 21 and all(s.period in (1, 2, 3, 4) for s in songs)


def test_bad_concert_turn_is_a_facts_error(tmp_path: Path) -> None:
    with pytest.raises(FactsError, match="concert"):
        load_facts(copy_with(tmp_path, "concerts.json", turn_24_to=25))


def test_period_missing_is_a_facts_error(tmp_path: Path) -> None:
    with pytest.raises(FactsError, match="period"):
        load_facts(copy_with(tmp_path, "playbook.yaml", drop_periods=[40003]))
