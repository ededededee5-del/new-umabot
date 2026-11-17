"""data/sim/races.json (tools/export_sim_data.py, master.mdb) against GameTora's career race data (race_instances,
checked 2026-11-17): the graded races agree on turn, name, grade, distance, surface and entry fans, once the JBC
venue variants that aren't on the career calendar are left out."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from umabot.core.config import ROOT

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from export_sim_data import OFF_CALENDAR_RACES

RACES = json.loads((ROOT / "data" / "sim" / "races.json").read_text(encoding="utf-8"))["values"]


def rows(turn: int, name: str) -> list[tuple[str, int, str, int]]:
    return sorted(
        (r["grade"], r["distance"], r["surface"], r["fans_needed"])
        for r in RACES
        if (r["turn"], r["name"]) == (turn, name)
    )


@pytest.mark.parametrize("turn", [45, 69])  # Classic and Senior early November
def test_jbc_is_ohis_only(turn: int) -> None:
    # Was: JBC Classic 1800/2000/2100, Sprint 1000/1200/1400, Ladies' Classic 1600/1800 (every venue's program group)
    assert rows(turn, "JBC Classic") == [("G1", 2000, "dirt", 12000)]
    assert rows(turn, "JBC Sprint") == [("G1", 1200, "dirt", 12000)]
    assert rows(turn, "JBC Ladies\u2019 Classic") == [("G1", 1800, "dirt", 12000)]


def test_the_exporter_leaves_the_venue_variants_out() -> None:
    assert frozenset(range(1111, 1120)) == OFF_CALENDAR_RACES  # Kawasaki, Funabashi, Morioka JBC races
    assert not {1103, 1104, 1105} & OFF_CALENDAR_RACES  # Ohi's stay


@pytest.mark.parametrize(
    ("turn", "name", "row"),
    [
        (24, "Hopeful Stakes", ("G1", 2000, "turf", 1000)),
        (31, "Satsuki Sho", ("G1", 2000, "turf", 4500)),
        (34, "Tokyo Yushun (Japanese Derby)", ("G1", 2400, "turf", 6000)),
        (44, "Kikuka Sho", ("G1", 3000, "turf", 7500)),
        (46, "Japan Cup", ("G1", 2400, "turf", 25000)),
        (48, "Arima Kinen", ("G1", 2500, "turf", 25000)),
        (52, "February Stakes", ("G1", 1600, "dirt", 12000)),
        (56, "Tenno Sho (Spring)", ("G1", 3200, "turf", 20000)),
        (72, "Arima Kinen", ("G1", 2500, "turf", 25000)),
    ],
)
def test_graded_races_match_gametora(turn: int, name: str, row: tuple[str, int, str, int]) -> None:
    assert rows(turn, name) == [row]


def test_one_row_per_graded_program() -> None:
    graded = [r for r in RACES if r["grade"] not in ("Maiden", "Debut") and r["turn"] < 73]
    # GameTora lists 404 career programs; ours has 402: not the overseas Prix Niel and Prix Foy (a JP scenario's).
    # GameTora's "M.C. Nambu Hai" is "Mile Championship Nambu Hai" here (Global text_data 32), same race otherwise.
    assert len(graded) == 402
    assert len({(r["turn"], r["name"], r["distance"]) for r in graded}) == 402
