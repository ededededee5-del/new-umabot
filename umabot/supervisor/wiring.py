"""Wiring the bot to the real game (plan M3 Task 10): the readers, the screen graph, the dialog registry, the
navigator, the recovery ladder, the run DB, the heartbeat and the notifiers around a session's device.

One clock for everything that waits (`time.monotonic`: the Actor, the navigator, recovery and the bot), wall time for
the run DB and the heartbeat file. The navigator's tick is the bot's `on_tick` (stop key, heartbeat, recovery's
warning clock, the live fault); recovery beats the heartbeat itself while it waits ("recovering").
"""

from __future__ import annotations

import dataclasses
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from umabot.core.config import DEFAULT_PATH, ROOT, UmabotConfig
from umabot.core.state import TurnState
from umabot.device.packets.turn import PacketTurn
from umabot.device.port import Frame, GameUnavailable
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import Navigator, Perception
from umabot.perception.classify.screens import ScreenGuess, classify, load_feature_thresholds, load_rules
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.training import read_selected
from umabot.perception.readers.turn import read_turn
from umabot.policy.career import CareerPolicy
from umabot.policy.decisions import config_hash, playbook_commit
from umabot.policy.readers import (
    for_scenario,
    reads_as_grand_concert,
    real_readers,
    scenario_turn_reader,
    scenario_turn_state,
)
from umabot.policy.scenarios import SCENARIOS_DIR, load_scenario
from umabot.policy.scenarios.kb import KbConfig
from umabot.policy.trainees.plan import TraineePlan
from umabot.sim.skill_gain import ROOT_DIR as SIM_ROOT
from umabot.sim.skill_gain import SkillGainSim
from umabot.supervisor.bot import Beats, Bot, LiveFault, Policy
from umabot.supervisor.heartbeat import Heartbeat
from umabot.supervisor.notify import build_notifiers
from umabot.supervisor.recovery import Recovery
from umabot.supervisor.settle import PcSettle
from umabot.telemetry.log import RunContext
from umabot.telemetry.rundb import RunDb
from umabot.telemetry.timing import TimedPolicy, instrument

if TYPE_CHECKING:
    from umabot.cli.main import Session

SCREENS_YAML = ROOT / "config" / "screens.yaml"
GRAPH_YAML = ROOT / "config" / "graph.yaml"
DIALOGS_YAML = ROOT / "config" / "dialogs.yaml"


def real_perception(cfg: UmabotConfig, lib: TemplateLibrary, registry: DialogRegistry, ocr: Ocr) -> Perception:
    """The M2 readers behind the navigator's `Perception`. `selected` and `turn` raise `Unsure`, never guess: a turn
    screen read that fails its own checks (a stat over its cap, a turn outside 1..78) is Unsure too."""
    rules = load_rules(SCREENS_YAML)
    features = load_feature_thresholds(SCREENS_YAML)

    def classify_fn(frame: Frame) -> ScreenGuess:
        return classify(frame, lib, rules, features)

    def identify(frame: Frame, guess: ScreenGuess) -> DialogSpec | None:
        return registry.identify(frame, guess, ocr, lib)

    def selected(frame: Frame) -> str:
        return read_selected(frame, ocr)[0]

    def gc_turn_state(frame: Frame) -> TurnState:
        try:
            return read_turn(frame, ocr, lib)
        except ValueError as e:  # pydantic's ValidationError: the read values are impossible together
            raise Unsure("turn", f"the turn screen read failed its checks: {e}") from e

    scenario = load_scenario(cfg.career.scenario)
    turn_state: Callable[[Frame], TurnState] = gc_turn_state
    if not reads_as_grand_concert(scenario):  # M8: no concert box; Unsure (a pause) while the screen is unverified
        turn_state = scenario_turn_state(scenario, scenario_turn_reader(lib, ocr))

    def turn(frame: Frame) -> int:
        return turn_state(frame).turn

    def busy(frame: Frame) -> bool:  # R17: the "Connecting" badge is up
        return "connecting" in lib.meta and lib.find(frame.image, "connecting") is not None

    return Perception(
        classify=classify_fn, identify=identify, selected=selected, turn=turn, turn_state=turn_state, busy=busy
    )


def _no_reconnect() -> None:
    raise GameUnavailable("this session can't reconnect to a relaunched game")


def pc_settle(cfg: UmabotConfig, lifecycle: object, log: Callable[[str], None] = print) -> PcSettle:
    """E2: the PC-settle step for a boot loop, ending windowless game processes through the lifecycle when it can."""
    end_stuck = getattr(lifecycle, "end_stuck", None)
    r = cfg.recovery
    return PcSettle(
        end_stuck=end_stuck if callable(end_stuck) else list,
        min_free_commit_mb=r.settle_min_free_commit_mb,
        min_free_ram_mb=r.settle_min_free_ram_mb,
        timeout_s=r.settle_timeout_s,
        log=log,
    )


def build_bot(
    cfg: UmabotConfig,
    session: Session,
    policy: Policy | None,
    run: RunContext,
    resume: bool,
    fault: LiveFault | None,
    *,
    heartbeat: Beats | None = None,
    db_path: Path | None = None,
    log: Callable[[str], None] = print,
    note: str = "",
    policy_for: Callable[[RunDb], Policy] | None = None,
    career_run: bool = True,
) -> Bot:
    """The bot for one command run. A live fault is not injected again on `--resume`: the watchdog restarts a bot with
    its original options plus `--resume`, and the fault that made it restart must not fire a second time. The caller
    closes `bot.db` when the run ends. A policy that needs the run DB (the career policy) comes as `policy_for`, built
    once the DB is open; then `policy` may be None."""
    if session.lifecycle is None:
        raise ValueError("a bot session needs the game lifecycle")
    lib = session.actor.lib
    ocr = session.actor.ocr if isinstance(session.actor.ocr, Ocr) else Ocr()
    registry = DialogRegistry.load(DIALOGS_YAML, lib.names(), log=log)
    graph = ScreenGraph.load(GRAPH_YAML, lib.names())
    perception = real_perception(cfg, lib, registry, ocr)
    db = RunDb(db_path if db_path is not None else _run_db(cfg))
    hb: Beats = heartbeat if heartbeat is not None else Heartbeat(run.dir / "heartbeat.json", paused=session.paused)
    notifier = build_notifiers(cfg.notify, run.dir, log=log)
    device, actor, timer = session.device, session.actor, None
    sleep: Callable[[float], None] = time.sleep
    if cfg.telemetry.timing:  # S0: time every step (timing.jsonl); the same reads and the same decisions
        timer, device, actor, perception, sleep = instrument(run.dir, session.device, session.actor, perception, sleep)
    nav = Navigator(device, actor, lib, perception, graph, registry, cfg.nav, run.dir, sleep=sleep, log=log)
    recovery = Recovery(
        nav,
        session.lifecycle,
        session.reconnect if session.reconnect is not None else _no_reconnect,
        notifier,
        db,
        run.run_id,
        run.dir,
        cfg.recovery,
        launch_timeout_s=cfg.game.launch_timeout_s,
        log=log,
        in_front=session.device.is_foreground,
        policy_screens=graph.needs_policy,
        settle=pc_settle(cfg, session.lifecycle, log).settle,
    )
    if policy_for is not None:
        policy = policy_for(db)
    if policy is None:
        raise ValueError("build_bot needs a policy or a policy_for")
    if timer is not None:
        policy = TimedPolicy(policy, timer)
    if fault is not None and resume:
        log(f"bot: --fault {fault.kind} is not injected on --resume (it must not repeat after a watchdog restart)")
        fault = None
    bot = Bot(
        nav,
        recovery,
        perception,
        db,
        hb,
        notifier,
        policy,
        session.lifecycle,
        run.run_id,
        run.dir,
        log=log,
        fault=fault,
        stopped=session.stopped,
        paused=session.paused,
        note=note,
        sleep=sleep,
        career_run=career_run,
    )
    nav.on_tick = bot.on_tick
    recovery.beat = bot.recovery_beat
    bot.misread_retry = cfg.safety.misread_retry_once  # E5 (O2): off unless the owner turns it on
    bot.misread_settle_s = cfg.safety.misread_settle_s  # the stop key works through a backoff too
    return bot


def _run_db(cfg: UmabotConfig) -> Path:
    p = cfg.paths.run_db
    return p if p.is_absolute() else ROOT / p


def skill_sim(sim_skills: bool, kb: KbConfig, root: Path = SIM_ROOT) -> SkillGainSim | None:
    """The skill shop's simulator: none when `career.sim_skills` is off or uma-skill-tools isn't installed; with the
    game's HP model when the scenario's `kb.hp_skills` says so (r-hp-skills 2026-11-19)."""
    if not sim_skills or not (root / "node_modules").exists():
        return None
    hp = kb.hp_skills
    return SkillGainSim(root=root, hp=hp.enabled, stamina_bonus=hp.stamina_bonus)


def career_policy(
    cfg: UmabotConfig,
    db: RunDb,
    run: RunContext,
    trainee: TraineePlan,
    lib: TemplateLibrary,
    ocr: Ocr,
    *,
    shadow: bool,
    approved_commits: int = 0,
    log: Callable[[str], None] = print,
    config_file: Path = DEFAULT_PATH,
    packet_turn: Callable[[], PacketTurn | None] | None = None,
) -> CareerPolicy:
    """The career policy for `trainee` (M4): the scenario plugin the config names, the real readers, the graph. Every
    decision row it writes carries the hash of `config_file` plus the scenario's own config and playbook files, and
    the playbook's git commit."""
    cm_plan = cfg.career.cm_plan
    if cm_plan is not None:
        from umabot.meta.cm.mode import CM_SCORER

        cm_plan = cm_plan if cm_plan.is_absolute() else ROOT / cm_plan
    scenario = load_scenario(
        cfg.career.scenario, distance=trainee.distance, overrides=CM_SCORER if cm_plan is not None else None
    )
    scenario_dir = SCENARIOS_DIR / scenario.name
    stamped = [
        *([cm_plan] if cm_plan is not None else []),  # a CM-mode career's decisions carry its plan's hash too
        config_file,
        scenario_dir / "config.yaml",
        scenario_dir / "groups.yaml",
        scenario_dir / "events.yaml",
        scenario_dir / "data" / "playbook.yaml",
    ]
    readers = for_scenario(real_readers(lib, ocr), scenario, scenario_turn_reader(lib, ocr))  # M8: other scenarios
    if packet_turn is not None:  # speed: the facilities the screen doesn't show come from the packets
        readers = dataclasses.replace(readers, packet_turn=packet_turn)
    return CareerPolicy(
        scenario,
        trainee,
        readers,
        db,
        cfg.career,
        ScreenGraph.load(GRAPH_YAML, lib.names()),
        run.dir,
        shadow=shadow,
        config_hash=config_hash([p for p in stamped if p.exists()]),
        playbook_commit=playbook_commit(),
        approved_commits=approved_commits,
        log=log,
        skill_sim=skill_sim(cfg.career.sim_skills, scenario.kb()),
    )
