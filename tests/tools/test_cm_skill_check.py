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


PLAN_YAML = """
course: {course_id: 10611, ground: soft}
slots:
  - style: Pace
    skills:
      - {name: "Victoria por plancha ☆", gain: 5.0, priority: 1, unique: true}
      - {name: "Mile Maven", gain: 0.8, priority: 3}
  - style: Late
    skills:
      - {name: "Victoria por plancha ☆", gain: 1.0, priority: 1}
"""


def test_plan_gains_simulates_each_slot_skill_with_its_style_and_unique_id(tmp_path):
    plan = tmp_path / "cm.yaml"
    plan.write_text(PLAN_YAML, encoding="utf-8")
    seen: list[tuple[int, str, int]] = []

    def sim(course, ground, uma, skill_id, nsamples):
        seen.append((course, uma["strategy"], skill_id))
        return cm.Gain(mean=1.25, median=1.0, min=0.0, max=2.0)

    out = cm.plan_gains(plan, NAMES, [1600, 700, 1200, 600, 1000], nsamples=10, sim=sim)
    assert out == {"slots": [{"Victoria por plancha ☆": 1.25, "Mile Maven": 1.25}, {"Victoria por plancha ☆": 1.25}]}
    # own unique id on the slot that owns it; the inherited (9xxxxx) id where it is a parent's unique
    assert seen == [(10611, "Senkou", 100141), (10611, "Senkou", 200681), (10611, "Sasi", 900141)]


def test_plan_gains_leaves_out_skills_without_a_gain(tmp_path):
    plan = tmp_path / "cm.yaml"
    plan.write_text(PLAN_YAML, encoding="utf-8")
    out = cm.plan_gains(plan, NAMES, [1600, 700, 1200, 600, 1000], nsamples=10, sim=lambda *a: None)
    assert out == {"slots": [{}, {}]}


def test_gain_argv_adds_hp_only_when_asked(tmp_path):
    horse = tmp_path / "u.json"
    assert "--hp" not in cm.gain_argv(10504, "good", 1, 10, 1, horse, False)
    argv = cm.gain_argv(10504, "good", 1, 10, 1, horse, False, hp=True)
    assert "--hp" in argv and argv[-1] == str(horse)


SIM_PLAN_YAML = """
course: {course_id: 10504, ground: good}
sim:
  stats: {speed: 1500, stamina: 750, power: 1200, guts: 800, wit: 1100}
  hp: true
  nsamples: 50
slots:
  - style: Front
    skills:
      - {name: "Mile Maven", gain: 0.8, priority: 3}
"""


def test_plan_gains_uses_the_plans_sim_block(tmp_path):
    plan = tmp_path / "cm.yaml"
    plan.write_text(SIM_PLAN_YAML, encoding="utf-8")
    seen: list[tuple] = []

    def sim(course, ground, uma, skill_id, nsamples, **kw):
        seen.append((course, ground, uma["speed"], uma["stamina"], uma["guts"], uma["wisdom"], nsamples, kw))
        return cm.Gain(mean=0.5, median=0.5, min=0.0, max=1.0)

    out = cm.plan_gains(plan, NAMES, None, sim=sim)
    assert out == {"slots": [{"Mile Maven": 0.5}]}
    assert seen == [(10504, "good", 1500, 750, 800, 1100, 50, {"hp": True})]


def test_plan_gains_stats_from_the_command_line_win_over_the_plan(tmp_path):
    plan = tmp_path / "cm.yaml"
    plan.write_text(SIM_PLAN_YAML, encoding="utf-8")
    seen: list[int] = []

    def sim(course, ground, uma, skill_id, nsamples, **kw):
        seen.append(uma["speed"])
        return cm.Gain(mean=0.5, median=0.5, min=0.0, max=1.0)

    cm.plan_gains(plan, NAMES, [1200, 700, 1000, 600, 900], sim=sim)
    assert seen == [1200]


def test_plan_gains_without_a_sim_block_keeps_the_old_defaults(tmp_path):
    plan = tmp_path / "cm.yaml"
    plan.write_text(PLAN_YAML, encoding="utf-8")
    seen: list[tuple] = []

    def sim(course, ground, uma, skill_id, nsamples, **kw):
        seen.append((uma["speed"], uma["stamina"], nsamples, kw))
        return None

    cm.plan_gains(plan, NAMES, None, sim=sim)
    assert seen[0] == (1600, 700, 300, {})


def test_main_plan_names_skills_left_without_a_gain(tmp_path, monkeypatch, capsys):
    plan = tmp_path / "cm.yaml"
    plan.write_text(SIM_PLAN_YAML, encoding="utf-8")
    out = tmp_path / "gains.json"
    monkeypatch.setattr(cm, "missing_prereqs", lambda: [])
    monkeypatch.setattr(cm, "simulate", lambda *a, **k: None)
    assert cm.main(["--plan", str(plan), "--out", str(out)]) == 1
    assert "no gain for 1 skill(s): slot 1 Mile Maven" in capsys.readouterr().err
    assert out.is_file()  # the gains that did come are still written
