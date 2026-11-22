"""Switches for the knowledge-base upgrades (docs/superpowers/specs/2026-11-17-knowledge-base-upgrades-design.md).

A scenario's `config.yaml` section `kb`. Every switch defaults to the behaviour before the upgrade. A switch is turned
on only when its paired simulator test passed the acceptance rule (docs/milestones/r-kb-report.md). Scenario-neutral:
every plugin offers `kb()`; scenarios without a `kb` section get these defaults.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

SkillFilter = Literal["strict", "multiplier", "multiplier_any", "multiplier_surface"]


class TokensConfig(BaseModel):
    """U1 (KB-A 8.3): Grand Concert performance tokens valued in training and events. A token is worth about 0.6 stat
    early and 0.3 late; x points_to_rating 4.0 gives the rating points below. Worth nothing after the last concert."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    early_value: float = 2.4  # rating points per token at turn 1 (KB-A 8.3: 0.6 stat x 4.0)
    late_value: float = 1.2  # rating points per token at the last concert (KB-A 8.3: 0.3 stat x 4.0)
    scarce_mult: float = 1.5  # Visual (no card earns it) and the wallet's lowest type count this many times


class SongsConfig(BaseModel):
    """U2: the Grand Concert song planner (planner/lessons.py). Off: the old greedy pick, unchanged."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    classic_song_cap: int = 4  # KB-A 6.4: about 4 songs per Classic concert period; more are banked
    classic_turns: tuple[int, int] = (25, 48)  # Classic year turns (inclusive)
    cap_exempt_rank: int = 4  # songs this high on GC_SONG_PRIORITY (the friendship and SP songs) ignore the cap
    waste_guard: bool = True  # KB-B Part C: technique progress resets at each concert
    # the waste guard's immediate value of a technique, rating points per unit (config.yaml's own numbers)
    stat_rating: float = 4.0  # per stat point (scorer.old_bot.points_to_rating)
    sp_rating: float = 2.6  # per skill point (scorer.sp_rating)
    energy_rating: float = 4.0  # per energy point (events.energy_value)
    hint_rating: float = 15.0  # per hint level (events.hint_value)


class EnergyLessonsConfig(BaseModel):
    """U4 (KB-B Part C, F.1): from Year 2 an energy lesson replaces a Rest. Energy techniques are held out of the
    before-scan purchase so one is left for it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    from_turn: int = 25  # Year 2 (KB-B Part C: "use them from Year 2")


class BondConfig(BaseModel):
    """U6 (KB-B F.2 #4: "3 bonds on one facility = take it"): extra bond value on a facility with at least
    multi_bond_min support cards still below the bond cap."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    multi_bond_min: int = 3
    multi_bond_value: float = 0.0  # old score points (x points_to_rating in the decider), searched


class FanMilestonesConfig(BaseModel):
    """U5 (KB-A 2.3): race for the unique-skill fan checks (60k by Senior early Feb, 70k by early Apr, 120k at the
    year end; the scenario's facts give turns and fans), paced like the goal races' entry fans (planner/entry.py)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    lookahead: int = 12  # turns before a check when its fans are looked at (planner/entry.py ENTRY_LOOKAHEAD)
    # The April check also needs Director Akikawa's bond green (KB-A 2.3): rating points per bond point she is short,
    # on a facility she's on, before `akikawa_until`. Her bond comes from the packets (partner id 102, UmaLauncher
    # helper_table.py) live and from the simulator; unknown means no term (it is independent of `enabled`).
    akikawa_weight: float = 0.0
    akikawa_green: int = 60  # sim/career.py AKIKAWA_GREEN
    akikawa_until: int = 55  # the April check's turn (playbook fan_milestones)


class HpSkillsConfig(BaseModel):
    """r-hp-skills (2026-11-19): the skill shop's simulator races with the game's HP model (uma-skill-tools
    GameHpPolicy, `gain.ts --hp`), so recovery skills are worth something when Stamina is short for the plan's course.
    Off: unlimited HP, every heal at 0 (M5 open gap). umabot/sim/skill_gain.py."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    # Stamina added to the trainee's for the simulated race: career races need about 400 less than the end-game
    # chart (docs/reference/game-knowledge/05_race_mechanics.md, "In career races, subtract ~400 (hidden bonus)")
    stamina_bonus: int = 400


class KbConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    # U8 (KB-A 2.4): which distance/style/surface conditions a skill may name and still be bought. "strict": A/S
    # only (before). "multiplier": B or better for style and distance, scored at the aptitude multiplier.
    # "multiplier_any": any grade for style and distance. "multiplier_surface": that, with the surface relaxed too.
    skill_filter: SkillFilter = "strict"
    # R1 (speed and rank roadmap): at the last skill visit (Career complete), the points the best set leaves go on the
    # trainee plan's skills_skip skills that still add rating (never a x skill). Off: the owner's guide skips them
    finish_leftovers: bool = False
    tokens: TokensConfig = TokensConfig()  # U1
    songs: SongsConfig = SongsConfig()  # U2
    energy_lessons: EnergyLessonsConfig = EnergyLessonsConfig()  # U4
    bond: BondConfig = BondConfig()  # U6
    fan_milestones: FanMilestonesConfig = FanMilestonesConfig()  # U5
    hp_skills: HpSkillsConfig = HpSkillsConfig()  # r-hp-skills
