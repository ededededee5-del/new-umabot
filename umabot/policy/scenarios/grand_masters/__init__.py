"""The Grandmasters scenario plugin (Phase G4): Legacies Immortal, master.mdb 'venus' (single_mode_scenario 5).

Live on Global since 2026-12-01. Caps 1500 / 1400 / 1500 / 1300 / 1300 (+300 / +200 / +300 / +100 / +100). The
calendar is the common one up to the Senior year, with three year-end races (Growth Race, WBC, SWBC on turns 24, 48,
72; master.mdb single_mode_venus_sprace_data), then five training turns (73-77) and the Grandmasters final on 78 (no
URA finale on 74 and 76). Facts: data/*.json (tools/export_grand_masters.py); the effect types the goddess and
fragment rows use are mapped against GameTora in docs/notes/grandmasters-data-2026-12-07.md.

No screen of the scenario has a frame yet: every one is in `unverified_screens`, and the year-end race turns are
Unsure while `year_end_race` is, so the bot pauses and saves the frame instead of guessing. The Insight Tree terms
(policy.py) need the fragments read; until then the turn is the common base's, the same gates and scorer, except that
turns 73-77 keep the gates (they are ordinary training turns here, not finale race turns).
"""

from __future__ import annotations

import json
from pathlib import Path

from umabot.core.state import STATS, TurnState
from umabot.perception.readers.base import Unsure
from umabot.policy.scenarios.base import ScenarioState
from umabot.policy.scenarios.common import (
    EXPECTED_CAMP,
    FINAL_TURN,
    SCENARIOS_DIR,
    CommonConfig,
    CommonScenario,
    FactsError,
    ScenarioFacts,
    TurnInfo,
)
from umabot.policy.scenarios.grand_masters.policy import GMWeights

__all__ = ["GrandMasters", "GrandMastersConfig", "load_gm_facts"]

NAME = "grand_masters"
DATA_DIR = SCENARIOS_DIR / NAME / "data"
EXPECTED_FINAL_RACES = (78,)


class GrandMastersConfig(CommonConfig):
    gm: GMWeights


def load_gm_facts(data_dir: Path | None = None) -> ScenarioFacts:
    """The common facts with Grandmasters' own finale check (one race, on 78; common.load_scenario_facts expects the
    URA finale's 74 / 76 / 78)."""
    data_dir = data_dir or DATA_DIR
    try:
        scenario = json.loads((data_dir / "scenario.json").read_text(encoding="utf-8"))
        turns = json.loads((data_dir / "turns.json").read_text(encoding="utf-8"))
        facts = ScenarioFacts(
            id=scenario["id"],
            name=scenario["name"],
            turns=tuple(TurnInfo(**t) for t in turns),
            stat_caps=dict(scenario["stat_caps"]),
        )
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise FactsError(f"{NAME}: fact files unreadable or not matching their models: {e}") from e
    if [t.turn for t in facts.turns] != list(range(1, FINAL_TURN + 1)):
        raise FactsError(f"{NAME}: turns need exactly 1..{FINAL_TURN}")
    if facts.camp_turns() != EXPECTED_CAMP:
        raise FactsError(f"{NAME}: camp turns {facts.camp_turns()}, expected {EXPECTED_CAMP}")
    if facts.finale_race_turns() != EXPECTED_FINAL_RACES:
        raise FactsError(f"{NAME}: final races {facts.finale_race_turns()}, expected {EXPECTED_FINAL_RACES}")
    if set(facts.stat_caps) != set(STATS):
        raise FactsError(f"{NAME}: stat caps need exactly {STATS}")
    return facts


class GrandMasters(CommonScenario):
    name = NAME
    config_class = GrandMastersConfig

    def __init__(self, facts: ScenarioFacts | None = None, cfg: CommonConfig | None = None) -> None:
        super().__init__(facts=facts or load_gm_facts(), cfg=cfg)
        assert isinstance(self.cfg, GrandMastersConfig)
        self.gm = self.cfg.gm

    def race_turns(self) -> tuple[int, ...]:
        return (*self.gm.year_end_turns, self.gm.final_turn)

    def scenario_state(self, state: TurnState) -> ScenarioState:
        if state.turn in self.race_turns() and "year_end_race" in self.unverified_screens:
            raise Unsure("year_end_race", f"turn {state.turn} is a Grandmasters year-end race: no frame yet")
        st = super().scenario_state(state)
        # turns 73-77 are training turns: only the final itself is a finale turn (the gates skip finale turns)
        return st.model_copy(update={"finale": state.turn == self.gm.final_turn})
