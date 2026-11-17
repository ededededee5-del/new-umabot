"""cm_skill_check: name lookup, sources, gain.ts output parsing and argv, without running Node."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import cm_skill_check as cm  # noqa: E402

NAMES = {
    100141: "Victoria por plancha ☆",
    900141: "Victoria por plancha ☆",
    200681: "Mile Maven",
    201682: "Forward, March!",
    300001: "Twin",
    300002: "Twin",
}

GAIN_OUT = """min:\t0.12
max:\t1.80
median:\t0.95
mean:\t0.91

≥0.50 | 80.00%

seed: 1
"""


def test_find_skill_is_case_insensitive():
    assert cm.find_skill("mile maven", NAMES) == 200681


def test_find_skill_picks_own_or_inherited_unique():
    assert cm.find_skill("Victoria por plancha ☆", NAMES) == 100141
    assert cm.find_skill("Victoria por plancha ☆", NAMES, prefer_inherited=True) == 900141


def test_find_skill_refuses_unknown_and_ambiguous():
    with pytest.raises(KeyError):
        cm.find_skill("No Such Skill", NAMES)
    with pytest.raises(KeyError):
        cm.find_skill("Twin", NAMES)


def test_sources_lists_kit_level_and_owned_hint_cards_only():
    tskills = {"101401": [[200681, 0], [201682, 3]], "101101": [[201682, 5]]}
    supports = [
        {"id": 30014, "name": "[Run(my)way] Gold City", "hint_skills": [201682]},
        {"id": 30999, "name": "[Not Owned] Someone", "hint_skills": [201682]},
    ]
    s = cm.sources(201682, [101401], tskills, [30014], supports)
    assert s.kit == [(101401, 3)]
    assert s.supports == ["[Run(my)way] Gold City"]
    assert s.describe({101401: "Pasa"}) == "kit Pasa (lv 3); hint [Run(my)way] Gold City"
    assert cm.sources(999999, [101401], tskills, [30014], supports).describe({}) == "none owned (inherit or GC shop)"


def test_parse_gain_reads_all_four_lines():
    assert cm.parse_gain(GAIN_OUT) == cm.Gain(mean=0.91, median=0.95, min=0.12, max=1.80)


def test_parse_gain_without_mean_is_none():
    assert cm.parse_gain("min:\t1\nmax:\t2\n") is None


def test_uma_json_maps_style_and_wit():
    u = cm.uma_json([1600, 700, 1200, 600, 1000], "Pace", ["A", "B", "A"])
    assert u["strategy"] == "Senkou" and u["wisdom"] == 1000 and u["surfaceAptitude"] == "B"


def test_simulate_passes_ground_and_parses(tmp_path):
    seen: list[list[str]] = []

    def runner(argv: list[str]) -> str:
        seen.append(argv)
        return GAIN_OUT

    g = cm.simulate(10611, "soft", cm.uma_json([1, 2, 3, 4, 5], "Front", ["A", "A", "A"]), 200681, runner=runner)
    assert g is not None and g.mean == 0.91
    argv = seen[0]
    assert argv[argv.index("-c") + 1] == "10611"
    assert argv[argv.index("-g") + 1] == "soft"
    assert argv[argv.index("-s") + 1] == "200681"
    assert "--enable-wisdom-checks" not in argv


def test_simulate_failure_is_none():
    def boom(argv: list[str]) -> str:
        raise OSError("node missing")

    assert cm.simulate(10611, "soft", cm.uma_json([1, 2, 3, 4, 5], "Late", ["A", "A", "A"]), 1, runner=boom) is None


ARGS = ["--course", "10611", "--style", "Pace", "--stats", "1600,700,1200,600,1000", "--skills", "Mile Maven"]


def test_main_fails_clearly_without_node_modules(monkeypatch, capsys):
    monkeypatch.setattr(cm, "TS_NODE", cm.ROOT / "tools" / "sim" / "uma-skill-tools" / "no" / "bin.js")
    assert cm.main(ARGS) == 2
    err = capsys.readouterr().err
    assert "cannot run gain.ts" in err and "npm ci" in err


def test_main_exits_nonzero_when_a_gain_is_missing(monkeypatch, capsys):
    monkeypatch.setattr(cm, "missing_prereqs", lambda: [])
    monkeypatch.setattr(cm, "simulate", lambda *a, **k: None)
    assert cm.main(ARGS) == 1
    out = capsys.readouterr()
    assert "| Mile Maven | 200681 | n/a" in out.out and "no gain for 1 skill(s): Mile Maven" in out.err
