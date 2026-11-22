"""The career policy (M4 spec 4.1): dispatch each look to the flow for its screen or dialog.

It holds no game logic. The scenario plugin decides what a turn needs; the flows turn that into steps; this class
opens the memory, starts a fresh scratch for each turn, counts recoveries, and (when asked) stops before every commit.
Anything it cannot place pauses with the frame saved: there is no default flow.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from umabot.core.config import CareerConfig
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.policy.decisions import DecisionLog
from umabot.policy.flows.base import Flow, FlowContext, TurnScratch, pause_at
from umabot.policy.flows.concert import ConcertFlow, ResultFlow
from umabot.policy.flows.end import EndFlow
from umabot.policy.flows.event import EventFlow
from umabot.policy.flows.lessons import LessonsFlow
from umabot.policy.flows.nav import NavFlow, OpeningFlow
from umabot.policy.flows.race import DeclineFlow, RaceFlow
from umabot.policy.flows.recreation import RecreationFlow
from umabot.policy.flows.skills import SkillsFlow
from umabot.policy.flows.train_scan import TrainScanFlow
from umabot.policy.flows.turn import DIALOG_ACTION, ConfirmFlow, TurnFlow
from umabot.policy.memory import MemoryMismatch, MemoryStore
from umabot.policy.readers import CareerReaders
from umabot.policy.scenarios.base import ScenarioPolicy
from umabot.policy.trainees.plan import TraineePlan
from umabot.sim.skill_gain import GainSim
from umabot.supervisor.bot import BotContext, Confirm, Do, Step
from umabot.telemetry.rundb import RunDb

# A turn that takes more steps than this is stuck (live 2026-11-14: a menu event looped for 5 hours, 6,378 taps on
# one turn, and nothing paused). A normal turn takes tens of steps; the career's opening scenes a few hundred at most.
MAX_STEPS_PER_TURN = 600
# a race day reached from these is the same race day: its list, and the skill list it can open and back out of
# (cloud review 2026-11-17: a skills visit from a race day would otherwise reset the turn's scratch)
RACE_DAY_SCREENS = (Screen.RACE_DAY, Screen.RACE_LIST, Screen.SKILL_LIST)
MAX_RECOVERIES_PER_EDGE = 1  # the same edge recovered more often than this in one turn pauses


def default_flows(skill_sim: GainSim | None = None) -> dict[Screen, Flow]:
    nav = NavFlow()
    race = RaceFlow()
    event = EventFlow()
    concert = ConcertFlow()
    lessons = LessonsFlow()
    end = EndFlow()
    return {
        Screen.OPENING: OpeningFlow(),  # a resume after a game restart can land on it (audit 2026-11-18)
        Screen.CONCERT: concert,
        Screen.CONCERT_LIVE: concert,
        Screen.ON_STAGE: concert,
        Screen.GRAND_LIVE: concert,
        Screen.CAREER_COMPLETE: end,
        Screen.SPARKS: end,
        Screen.REWARDS: end,
        Screen.CAREER_TURN: TurnFlow(),
        Screen.TRAINING_PREVIEW: TrainScanFlow(),
        Screen.RACE_DAY: race,
        Screen.RACE_LIST: race,
        Screen.PADDOCK: race,
        Screen.RACE_LINEUP: race,
        Screen.RACE_VIEW: race,
        Screen.RACE_PLACING: race,
        Screen.RESULT: ResultFlow(end, fallback=race),  # the race flow's Next step for any other result
        Screen.EVENT_DIALOGUE: event,
        Screen.EVENT_CHOICE: event,
        Screen.TITLE: nav,
        Screen.HOME: end,  # Done once the career is finished; otherwise the nav flow's way to the turn screen
        Screen.CONTINUE_CAREER: nav,
        Screen.LOADING: nav,
        Screen.SKILL_LIST: SkillsFlow(skill_sim),  # M4.3 (was BackFlow: no skills bought); M5: simulated gains
        Screen.LESSONS: lessons,
        Screen.RECREATION_PICKER: RecreationFlow(),
    }


def default_dialog_flows() -> dict[str, Flow]:
    confirm = ConfirmFlow()
    return {
        **dict.fromkeys(DIALOG_ACTION, confirm),
        "race_entry": RaceFlow(),
        "goal_failed": RaceFlow(),  # the Try Again offer after a lost goal race (live 2026-11-16)
        "race_playback": RaceFlow(),
        "consecutive_races": DeclineFlow(),  # the 3-races-in-a-row warning open_races opens (live 2026-11-20)
        "concert_start": ConcertFlow(),
        "grand_concert_confirm": ConcertFlow(),  # the finale's confirm (cutscene skip ticked)
        "concert_playback": ConcertFlow(),  # the Grand Concert's Confirm Playback, opened by its Start
        "complete_career_confirm": EndFlow(),
        "sparks_keep": EndFlow(),
        "career_summary": EndFlow(),  # the Sparks confirm's arrival: held, so the navigator's next look closes it
        "skip_scene_confirm": OpeningFlow(),  # its "skip this scene?" (only Confirm: the counter isn't used)
        "lesson_confirm": LessonsFlow(),
        "skill_confirm": SkillsFlow(),
        "skills_learned": SkillsFlow(),  # the Learn's arrival: held, so the navigator's next look closes it
    }


class CareerPolicy:
    def __init__(
        self,
        scenario: ScenarioPolicy,
        plan: TraineePlan,
        readers: CareerReaders,
        db: RunDb,
        cfg: CareerConfig,
        graph: ScreenGraph,
        run_dir: Path,
        *,
        shadow: bool = False,
        flows: Mapping[Screen, Flow] | None = None,
        dialog_flows: Mapping[str, Flow] | None = None,
        config_hash: str = "unknown",
        playbook_commit: str = "unknown",
        approved_commits: int = 0,
        log: Callable[[str], None] = print,
        skill_sim: GainSim | None = None,
    ) -> None:
        self.scenario = scenario
        self.plan = plan
        self.readers = readers
        self.db = db
        self.cfg = cfg
        self.graph = graph
        self.run_dir = Path(run_dir)
        self.shadow = shadow
        self.flows: Mapping[Screen, Flow] = default_flows(skill_sim) if flows is None else flows
        self.dialog_flows: Mapping[str, Flow] = default_dialog_flows() if dialog_flows is None else dialog_flows
        self.config_hash = config_hash
        self.playbook_commit = playbook_commit
        self.log = log
        # confirm_commits: commits allowed through without a pause. `--resume` after a confirm_commits pause is the
        # owner's approval of the commit the run stopped at (live 2026-11-14: without it a resume re-paused forever).
        self._approved = approved_commits
        self._store: MemoryStore | None = None
        self._decisions: DecisionLog | None = None
        self._scratch: TurnScratch | None = None
        self._last_plain: Screen | None = None  # the last screen seen with no dialog over it

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        store = self._open(obs, ctx)
        assert self._decisions is not None
        scratch = self._scratch_for(ctx, obs)
        fx = FlowContext(
            ctx=ctx,
            store=store,
            scratch=scratch,
            readers=self.readers,
            decisions=self._decisions,
            plan=self.plan,
            scenario=self.scenario,
            cfg=self.cfg,
            graph=self.graph,
            run_dir=self.run_dir,
            log=self.log,
        )
        self._count_recovery(obs, ctx, scratch)
        scratch.steps += 1
        if scratch.steps > MAX_STEPS_PER_TURN:
            pause_at(self.run_dir, obs, f"no new turn after {MAX_STEPS_PER_TURN} steps on turn {ctx.turn}: stuck")
        if obs.dialog is not None:
            flow = self.dialog_flows.get(obs.dialog.id)
            if flow is None:
                pause_at(self.run_dir, obs, f"no flow for dialog {obs.dialog.id}")
        else:
            flow = self.flows.get(obs.screen)
            if flow is None:
                pause_at(self.run_dir, obs, f"no flow for {obs.screen.value}")
        step = flow.step(obs, fx)
        self._check_commit(step, obs, fx)
        return step

    # --- the pieces --------------------------------------------------------------------------------------------------

    def _open(self, obs: Observation, ctx: BotContext) -> MemoryStore:
        """The first call opens the career's memory: another trainee or scenario in it pauses before any input."""
        if self._store is None:
            store = MemoryStore(self.db, ctx.career_id)
            try:
                store.open(self.plan.card, self.scenario.name)
            except MemoryMismatch as e:
                pause_at(self.run_dir, obs, f"career memory is for another trainee or scenario: {e}")
            self._store = store
            self._decisions = DecisionLog(self.db, ctx.career_id, self.config_hash, self.playbook_commit, self.shadow)
            self.log(f"career: {self.plan.card} / {self.scenario.name}, career {ctx.career_id}")
        return self._store

    def _scratch_for(self, ctx: BotContext, obs: Observation) -> TurnScratch:
        """A new scratch when the turn changes, or on a race day (or race list) not reached from the race day, its list
        or the turn screen: a race-day turn shows no turn screen, so the turn read stays the last one (live 2026-11-16:
        turn 41's race, then turn 42's race day; turn 43's rest and event, then turn 44's race day, where turn 43's
        fan check still stood; soak 2026-11-18: an event, then turn 42's race list with no race day screen)."""
        turn = ctx.turn if ctx.turn is not None else 0
        last, plain = self._last_plain, obs.dialog is None
        if plain:
            self._last_plain = obs.screen
        # soak 2026-11-18 turn 41: an event can lead straight to the next turn's goal race list, with no race day
        # screen either; a list the bot opens itself always comes from the turn screen
        new_race_day = (
            plain
            and last is not None
            and (
                (obs.screen is Screen.RACE_DAY and last not in RACE_DAY_SCREENS)
                or (obs.screen is Screen.RACE_LIST and last not in (*RACE_DAY_SCREENS, Screen.CAREER_TURN))
            )
        )
        if self._scratch is None or self._scratch.turn != turn or new_race_day:
            self._scratch = TurnScratch(turn=turn)
        return self._scratch

    def _count_recovery(self, obs: Observation, ctx: BotContext, scratch: TurnScratch) -> None:
        if ctx.recovered is None:
            return
        edge = ctx.recovered.split(":", 1)[1] if ":" in ctx.recovered else ctx.recovered
        scratch.failures[edge] += 1
        if scratch.failures[edge] > MAX_RECOVERIES_PER_EDGE:
            pause_at(
                self.run_dir,
                obs,
                f"{edge} ended in recovery {scratch.failures[edge]} times on turn {ctx.turn} ({ctx.recovered})",
            )

    def _check_commit(self, step: Step, obs: Observation, fx: FlowContext) -> None:
        """`confirm_commits`: stop before every commit, with the last decision in the reason."""
        if not self.cfg.confirm_commits:
            return
        if isinstance(step, Confirm):
            what = "confirm"
        elif isinstance(step, Do) and self.graph.edge(step.edge_id).commit:
            what = step.edge_id
        else:
            return
        if self._approved > 0:
            self._approved -= 1
            self.log(f"confirm_commits: {what} approved (the run was resumed)")
            return
        last = fx.decisions.last
        decided = "no decision yet" if last is None else f"{last.chosen} ({last.layer}, rules {', '.join(last.rules)})"
        pause_at(self.run_dir, obs, f"confirm_commits: about to {what} on turn {fx.ctx.turn}; last decision: {decided}")
