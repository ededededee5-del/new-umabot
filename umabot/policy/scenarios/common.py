"""The scenarios without concerts or lessons (M8): URA Finale, Unity Cup and Trackblazer share this base.

Their turn is the Grand Concert turn without its concert countdown, performance tokens and lessons: the same 78-turn
calendar (master.mdb single_mode_turn sets 1, 2 and 4 match set 3 in camp, finale and race turns), the same gates
(ported from the owner's old UmaBot, uma_bot/game/decide/home.py `decide_turn`, commit 68f5fb9) and the same scorer.
Each plugin's folder holds its config.yaml (validated here), events.yaml and data/ (tools/export_scenarios.py).

Grand Concert keeps its own plugin (grand_concert/): this base is a copy of its gates minus the concert rules, so its
behaviour cannot change through here.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from umabot.core.state import STATS, FacilityRead, TurnState
from umabot.perception.readers.base import Unsure
from umabot.policy.events.chooser import EventOverride, EventWeights
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios.base import ScenarioState
from umabot.policy.scenarios.grand_concert.config import EventsConfig, GatesConfig, RacesConfig, ScorerConfig
from umabot.policy.scenarios.kb import KbConfig
from umabot.policy.types import ActionKind, Candidate, Removed, TurnDecision
from umabot.policy.value.old_bot import FINALE_FROM, failure_cutoff, rainbow_cards, rest_points

SCENARIOS_DIR = Path(__file__).parent
FINAL_TURN = 78
EXPECTED_CAMP = (37, 38, 39, 40, 61, 62, 63, 64)
EXPECTED_FINALE_RACES = (74, 76, 78)
DEBUT_TURN = 12  # Make Debut: training before it is Pre-Debut (master.mdb: the first race_entry turn)
# phases: the half-years (the same boundaries as Grand Concert's concert periods, so weak_turn keys match)
PHASE_ENDS = ((24, "junior"), (36, "classic_1"), (48, "classic_2"), (60, "senior_1"), (72, "senior_2"))
# gate rule ids (the Grand Concert plugin's, so decision rows read the same across scenarios)
REST_FLOOR_RULE = "M4-REST-FLOOR"
PRE_CAMP_REST_RULE = "M4-PRE-CAMP-REST"
PRE_CAMP_MOOD_RULE = "M4-PRE-CAMP-MOOD"
PRE_GOAL_MOOD_RULE = "M4-PRE-GOAL-MOOD"
FAIL_CUTOFF_RULE = "M4-FAIL-CUTOFF"
# MQA career_bot/scenarios/mant_free_bonus.py: a free mood bonus next turn makes a Recreation this turn a waste
FREE_MOOD_RULE = "M8-FREE-MOOD-NEXT"


class FactsError(ValueError):
    """A fact file is missing, malformed or fails a cross-check."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TurnInfo(_Frozen):
    turn: int
    year: Literal["junior", "classic", "senior", "finale"]
    month: int | None
    half: Literal["early", "late"] | None
    camp: bool
    race: bool


class ScenarioFacts(_Frozen):
    id: int  # master.mdb single_mode_scenario.id
    name: str  # its Global name
    turns: tuple[TurnInfo, ...]
    stat_caps: dict[str, int]

    def turn(self, n: int) -> TurnInfo:
        return self.turns[n - 1]

    def camp_turns(self) -> tuple[int, ...]:
        return tuple(t.turn for t in self.turns if t.camp)

    def finale_race_turns(self) -> tuple[int, ...]:
        return tuple(t.turn for t in self.turns if t.year == "finale" and t.race)


def load_scenario_facts(plugin: str, data_dir: Path | None = None) -> ScenarioFacts:
    data_dir = data_dir or SCENARIOS_DIR / plugin / "data"
    try:
        scenario = json.loads((data_dir / "scenario.json").read_text(encoding="utf-8"))
        turns = json.loads((data_dir / "turns.json").read_text(encoding="utf-8"))
        facts = ScenarioFacts(
            id=scenario["id"],
            name=scenario["name"],
            turns=tuple(TurnInfo(**t) for t in turns),
            stat_caps=dict(scenario["stat_caps"]),
        )
    except (OSError, ValueError, KeyError, TypeError) as e:  # ValidationError is a ValueError
        raise FactsError(f"{plugin}: fact files unreadable or not matching their models: {e}") from e
    if [t.turn for t in facts.turns] != list(range(1, FINAL_TURN + 1)):
        raise FactsError(f"{plugin}: turns need exactly 1..{FINAL_TURN}")
    if facts.camp_turns() != EXPECTED_CAMP:
        raise FactsError(f"{plugin}: camp turns {facts.camp_turns()}, expected {EXPECTED_CAMP}")
    if facts.finale_race_turns() != EXPECTED_FINALE_RACES:
        raise FactsError(f"{plugin}: finale races {facts.finale_race_turns()}, expected {EXPECTED_FINALE_RACES}")
    if set(facts.stat_caps) != set(STATS):
        raise FactsError(f"{plugin}: stat caps need exactly {STATS}")
    return facts


class CommonGates(GatesConfig):
    # turns with a free mood step (the turn before, a mood gate waits for it); Trackblazer only so far
    mood_event_turns: tuple[int, ...] = ()


class CommonConfig(_Frozen):
    scorer: ScorerConfig
    gates: CommonGates
    races: RacesConfig
    events: EventsConfig
    # stat points the turn screen's caps may read above the scenario's (Grand Concert reads +4..+24, live 2026-11-12);
    # more, or any below, is another scenario's screen
    cap_slack: int = Field(ge=0, le=300)
    # screens with no real frame yet: their reader pauses (the PC session captures them, then empties this list)
    unverified_screens: tuple[str, ...]
    kb: KbConfig = KbConfig()  # knowledge-base upgrade switches (umabot/policy/scenarios/kb.py)

    @classmethod
    def load(cls, path: Path) -> Self:
        try:
            return cls.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        except (OSError, yaml.YAMLError, ValidationError) as e:
            raise FactsError(f"{path}: {e}") from e


def _gate(kind: ActionKind, rule: str) -> TurnDecision:
    c = Candidate(kind=kind, rules=(rule,))
    return TurnDecision(chosen=c, layer="gate", candidates=(c,), rules=c.rules)


class CommonScenario:
    """A scenario plugin without concerts or lessons. Subclasses set `name` and may add scenario checks."""

    name = "common"
    config_class: type[CommonConfig] = CommonConfig

    def __init__(self, facts: ScenarioFacts | None = None, cfg: CommonConfig | None = None) -> None:
        folder = SCENARIOS_DIR / self.name
        self.facts = facts or load_scenario_facts(self.name)
        self.cfg = cfg or self.config_class.load(folder / "config.yaml")
        self.events_yaml = folder / "events.yaml"
        self.scorer = self.cfg.scorer
        self.races = self.cfg.races
        self.unverified_screens = self.cfg.unverified_screens

    def phase(self, turn: int) -> str:
        if turn < DEBUT_TURN:
            return "pre_debut"
        return next((p for end, p in PHASE_ENDS if turn <= end), "finale")

    def concert_turns(self) -> tuple[int, ...]:
        return ()

    def scenario_state(self, state: TurnState) -> ScenarioState:
        """The turn map's facts. Unsure when the screen shows another scenario: a concert box, or caps unlike ours."""
        if state.concert_in is not None or state.performance is not None:
            raise Unsure("concert_in", f"{self.name} has no concerts, but the screen shows a concert box")
        caps = self.facts.stat_caps
        off = {s: state.caps[s] for s in STATS if not caps[s] <= state.caps[s] <= caps[s] + self.cfg.cap_slack}
        if off:
            raise Unsure("caps", f"{self.name} caps are {caps}; the screen shows {off}: another scenario?")
        info = self.facts.turn(state.turn)
        return ScenarioState(
            turn=state.turn,
            phase=self.phase(state.turn),
            camp=info.camp,
            concert_turn=False,
            finale=info.year == "finale",
            lessons_open=False,
        )

    def gates(self, state: TurnState, st: ScenarioState, memory: CareerMemory) -> TurnDecision | None:
        """Grand Concert's gates in the old UmaBot's order (grand_concert/__init__.py `gates`), plus the free mood
        turns: a mood gate waits for a free mood step next turn (MQA mant_free_bonus.py `_free_mood_bonus`)."""
        g = self.cfg.gates
        turn = state.turn
        if state.infirmary_active and memory.infirmary_turn != turn:
            return _gate("infirmary", "M4-INFIRMARY")
        if st.finale:
            return None
        floor = g.camp_rest_floor_energy if st.camp else g.rest_floor_energy
        if state.energy < floor and turn + 1 not in g.energy_event_turns:
            return _gate("rest_recreation" if st.camp else "rest", REST_FLOOR_RULE)
        free_mood = turn + 1 in g.mood_event_turns
        if state.mood <= g.recreation_mood_max and not free_mood:
            return _gate("rest_recreation", "GC-ENERGY-04") if st.camp else _gate("recreation", "GC-ENERGY-06")
        if self._camp_next(turn) and not st.camp:
            ob = self.cfg.scorer.old_bot
            if state.energy < (ob.pre_summer_energy if ob.enabled else g.pre_camp_energy_min):
                return _gate("rest", PRE_CAMP_REST_RULE)
            if state.mood <= g.pre_camp_mood_max and not free_mood:
                return _gate("recreation", PRE_CAMP_MOOD_RULE)
        race_next = memory.goal is not None and memory.goal.kind == "race" and state.goal_turns_left == 1
        if race_next and state.mood <= g.pre_goal_mood_max and not free_mood:
            return _gate("rest_recreation" if st.camp else "recreation", PRE_GOAL_MOOD_RULE)
        return None

    def _camp_next(self, turn: int) -> bool:
        return turn < FINAL_TURN and self.facts.turn(turn + 1).camp

    def train_filter(self, c: Candidate, read: FacilityRead, st: ScenarioState) -> Removed | None:
        """Grand Concert's failure rules (GC-TRAIN-10, the old cutoff); its Power rule (GC-TRAIN-09) is about
        performance tokens, which these scenarios don't have."""
        g = self.cfg.gates
        gain = sum(v for k, v in read.gains.items() if k != "sp")
        if read.failure >= g.failure_max or gain < g.failure_ratio * read.failure:
            return Removed(key=c.key, rule="GC-TRAIN-10", why=f"failure {read.failure}% against {gain} stat gain")
        ob = self.cfg.scorer.old_bot
        if ob.enabled:
            cut = failure_cutoff(st.turn, rainbow_cards(read), ob)
            if read.failure > cut:
                return Removed(key=c.key, rule=FAIL_CUTOFF_RULE, why=f"failure {read.failure}% over the {cut}% cutoff")
        return None

    def recovery(self, state: TurnState, st: ScenarioState, reads: Mapping[str, FacilityRead]) -> TurnDecision:
        wit = reads.get("wit")
        if wit is not None and len(wit.bonds) >= 1:
            c = Candidate(kind="train", facility="wit", rules=("GC-ENERGY-01",))
            if self.train_filter(c, wit, st) is None:
                return TurnDecision(chosen=c, layer="gate", candidates=(c,), rules=c.rules)
        c = Candidate(
            kind="rest_recreation" if st.camp else "rest", rules=("GC-ENERGY-04" if st.camp else "GC-ENERGY-01",)
        )
        return TurnDecision(chosen=c, layer="gate", candidates=(c,), rules=c.rules)

    def weak_turn(self, st: ScenarioState) -> float:
        return self.cfg.scorer.weak_turn[st.phase]

    def camp_prep(self, state: TurnState, st: ScenarioState) -> bool:
        g = self.cfg.gates
        return state.turn in g.camp_prep_turns and state.energy < g.camp_energy_min

    def rest_value(self, state: TurnState, st: ScenarioState) -> float | None:
        ob = self.cfg.scorer.old_bot
        if not ob.enabled or st.camp or st.turn >= FINALE_FROM or st.turn + 1 in self.cfg.gates.energy_event_turns:
            return None
        return rest_points(state.energy, ob) * ob.points_to_rating

    def kb(self) -> KbConfig:
        return self.cfg.kb

    def event_weights(self) -> EventWeights:
        e, sc = self.cfg.events, self.cfg.scorer
        return EventWeights(
            energy_value=e.energy_value,
            mood_value=e.mood_value,
            token_value=e.token_value,
            hint_value=e.hint_value,
            sp_rating=sc.sp_rating,
            halve_above=sc.halve_above,
            bond_value=e.bond_value,
            low_energy_below=e.low_energy_below,
            low_energy_mult=e.low_energy_mult,
        )

    def event_overrides(self) -> tuple[EventOverride, ...]:
        raw = yaml.safe_load(self.events_yaml.read_text(encoding="utf-8")) or {}
        return tuple(EventOverride.model_validate(o) for o in raw.get("overrides") or ())
