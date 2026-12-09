"""A skill's simulated length gain (バ身) from uma-skill-tools' gain.ts (ADR 0009, M5 Task 5).

gain.ts (tools/sim/uma-skill-tools, GPL-3.0, alpha123/uma-skill-tools tools/gain.ts) races one uma on a course with and
without the skill and prints min/max/median/mean gain. It runs as a separate Node process, about 4 s a call at 200
samples, so answers are cached in SQLite by (course, stat bucket, skill, samples). Any failure (Node missing, a crash, a
timeout, no `mean:` line, a skill the tool doesn't know) is no answer (None, the reason in `last_error`): the caller
values the skill without it. A value is not a perception read, so this never pauses the bot.

HP (r-hp-skills, 2026-11-19): upstream gain.ts races with unlimited HP (NoopHpPolicy), so a recovery skill is worth
exactly 0 and a stamina shortfall costs nothing. `hp=True` passes our `--hp` (the tool's GameHpPolicy: the max-HP,
HP-per-second and slower-spurt formulas of docs/reference/game-knowledge/05_race_mechanics.md) and adds
`stamina_bonus` to the uma's Stamina: career races' hidden ~400 (05_race_mechanics.md, under the required-stamina
chart). The switch is `kb.hp_skills` (umabot/policy/scenarios/kb.py).
"""

from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from functools import cached_property
from pathlib import Path
from typing import Protocol

from umabot.core.config import ROOT

ROOT_DIR = ROOT / "tools" / "sim" / "uma-skill-tools"
CACHE = ROOT / "runs" / "skill_gain.sqlite"
STRATEGY = {
    "Front": "Nige",
    "Pace": "Senkou",
    "Late": "Sasi",
    "End": "Oikomi",
}  # the trainee plan's style -> the tool's
_MEAN = re.compile(r"^mean:\s*(-?\d+(?:\.\d+)?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class SimUma:
    speed: int
    stamina: int
    power: int
    guts: int
    wit: int
    style: str  # Front | Pace | Late | End
    distance_apt: str  # S..G
    surface_apt: str
    style_apt: str

    def to_json(self) -> dict[str, object]:
        """The uma definition file gain.ts reads (tools/senkou.json), with no skills of its own. A style outside
        STRATEGY raises ValueError (D3: was a bare KeyError); `SkillGainSim.gain` checks first and answers None."""
        if self.style not in STRATEGY:
            raise ValueError(f"no simulator strategy for running style {self.style!r} (known: {', '.join(STRATEGY)})")
        return {
            "speed": self.speed,
            "stamina": self.stamina,
            "power": self.power,
            "guts": self.guts,
            "wisdom": self.wit,
            "strategy": STRATEGY[self.style],
            "distanceAptitude": self.distance_apt,
            "surfaceAptitude": self.surface_apt,
            "strategyAptitude": self.style_apt,
            "skills": [],
        }

    def key(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)


class GainSim(Protocol):
    """What the skill shop needs from a simulator (SkillGainSim, or a test fake)."""

    last_error: str

    def known(self, skill_id: int) -> bool: ...

    def gain(self, course_id: int, uma: SimUma, skill_id: int) -> float | None: ...


def bucket(uma: SimUma, step: int = 100) -> SimUma:
    """Stats rounded down to `step`: the cache key (a few points don't change a skill's gain much)."""
    return replace(
        uma,
        **{k: getattr(uma, k) // step * step for k in ("speed", "stamina", "power", "guts", "wit")},
    )


class SkillGainSim:
    def __init__(
        self,
        root: Path = ROOT_DIR,
        cache: Path = CACHE,
        nsamples: int = 200,
        timeout_s: float = 20.0,
        runner: Callable[[list[str]], str] | None = None,
        hp: bool = False,
        stamina_bonus: int = 0,
    ) -> None:
        self.root = root
        self.cache = cache
        self.nsamples = nsamples
        self.timeout_s = timeout_s
        self.runner = runner or self._run
        self.hp = hp
        self.stamina_bonus = stamina_bonus if hp else 0
        self.last_error = ""

    @cached_property
    def _skills(self) -> frozenset[int]:
        try:
            data = json.loads((self.root / "data" / "skill_data.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return frozenset()
        return frozenset(int(k) for k in data)

    def known(self, skill_id: int) -> bool:
        return skill_id in self._skills

    def gain(self, course_id: int, uma: SimUma, skill_id: int) -> float | None:
        """The mean バ身 gain of `skill_id` for `uma` (bucketed) on `course_id`, or None (see the module doc)."""
        if not self.known(skill_id):
            self.last_error = f"skill {skill_id} is not in the simulator's data"
            return None
        if uma.style not in STRATEGY:  # D3: no answer rather than a KeyError out of to_json
            self.last_error = f"running style {uma.style!r} has no simulator strategy"
            return None
        uma = bucket(uma)
        # the HP model is part of the key; without it the key is the old one, so the old cache rows stay valid
        model = f"|hp+{self.stamina_bonus}" if self.hp else ""
        key = (course_id, uma.key() + model, skill_id, self.nsamples)
        try:
            con = self._db()
        except sqlite3.Error:  # a broken or locked cache file: simulate without it (final review, M5)
            return self._simulate(course_id, uma, skill_id)
        try:
            row = con.execute(
                "SELECT mean FROM gains WHERE course_id=? AND uma_key=? AND skill_id=? AND nsamples=?", key
            ).fetchone()
            if row is not None:
                return float(row[0])
            mean = self._simulate(course_id, uma, skill_id)
            if mean is not None:
                con.execute("INSERT OR REPLACE INTO gains VALUES (?, ?, ?, ?, ?)", (*key, mean))
                con.commit()
            return mean
        except sqlite3.Error:
            return self._simulate(course_id, uma, skill_id)
        finally:
            con.close()

    def _db(self) -> sqlite3.Connection:
        self.cache.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.cache)
        con.execute(
            "CREATE TABLE IF NOT EXISTS gains (course_id INTEGER, uma_key TEXT, skill_id INTEGER, nsamples INTEGER,"
            " mean REAL, PRIMARY KEY (course_id, uma_key, skill_id, nsamples))"
        )
        return con

    def _simulate(self, course_id: int, uma: SimUma, skill_id: int) -> float | None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            horse = Path(tmp) / "uma.json"
            horse.write_text(
                json.dumps({**uma.to_json(), "stamina": uma.stamina + self.stamina_bonus}), encoding="utf-8"
            )
            argv = [
                "node",
                str(self.root / "node_modules" / "ts-node" / "dist" / "bin.js"),
                "--transpile-only",
                "tools/gain.ts",
                "-c",
                str(course_id),
                "-s",
                str(skill_id),
                "--nsamples",
                str(self.nsamples),
                "--seed",
                "1",
                *(["--hp"] if self.hp else []),
                str(horse),
            ]
            try:
                out = self.runner(argv)
            except subprocess.TimeoutExpired:
                self.last_error = f"timeout after {self.timeout_s:g} s"
                return None
            except (OSError, ValueError, subprocess.CalledProcessError) as e:  # ValueError: undecodable output
                self.last_error = f"simulator failed: {e}"
                return None
        m = _MEAN.search(out)
        if m is None:
            self.last_error = "no mean: line in the simulator's output"
            return None
        return float(m.group(1))

    def _run(self, argv: list[str]) -> str:
        done = subprocess.run(
            argv,
            cwd=self.root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=self.timeout_s,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),  # no console window over the game (notify.py)
        )
        return done.stdout
