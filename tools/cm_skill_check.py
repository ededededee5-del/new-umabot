"""Champions Meeting skill check: simulated length gain per skill, and where the owner can get each skill.

Advice tool only (docs/research/cm22-advice.md). It never touches the game or the bot: it reads the repo's data files
and runs the vendored uma-skill-tools `tools/gain.ts` (GPL-3.0, alpha123/uma-skill-tools tools/gain.ts) once per
skill, with the track condition passed through (`-g soft`).

    python tools/cm_skill_check.py --course 10611 --ground soft --style Pace --stats 1600,700,1200,600,1000 \
        --apt A,A,A --trainee 101401 --skills "Victoria por plancha ☆;Mile Maven;Forward, March!"

Prints a Markdown table: skill, id, mean/median/max gain in バ身 (lengths), and its sources: the trainee's own kit
(potential level it unlocks at, 0 = from the start) and which owned support cards hint it. For a debuff the gain is
how much the debuff slows a runner with the given stats (gain.ts applies negative effects to the copy it races).

What gain.ts does not model (say so with any number): other runners (position conditions such as order_rate are
assumed met), HP (no stamina death, so snow's extra HP use and stamina debuffs are invisible), weather and season
conditions, and wit checks (every skill fires unless --wit-checks).

    python tools/cm_skill_check.py --plan config/cm/cm22.yaml --out data/cm/cm22_gains.json

re-runs every skill of a CM plan (umabot/meta/cm) at each slot's style, and writes the mean gains as
`{"slots": [{skill: gain}, ...]}`; `umabot cm-team --gains` reads it over the plan's numbers. Stats, samples and the
HP model come from the plan's `sim:` block (CM23 on; CM22 has none and keeps the old defaults); --stats and
--nsamples override it. `--hp` (or `sim: {hp: true}`) races with the game's HP model (gain.ts --hp), so recoveries
and stamina debuffs get a number and a stamina shortfall costs lengths.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT / "tools" / "sim" / "uma-skill-tools"
TS_NODE = SIM / "node_modules" / "ts-node" / "dist" / "bin.js"
SETUP_HINT = "cd tools/sim/uma-skill-tools && npm ci --ignore-scripts   # once; node_modules is git-ignored"
STRATEGY = {"Front": "Nige", "Pace": "Senkou", "Late": "Sasi", "End": "Oikomi"}
_LINE = re.compile(r"^(min|max|median|mean):\s*(-?\d+(?:\.\d+)?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Gain:
    mean: float
    median: float
    min: float
    max: float


@dataclass
class Sources:
    kit: list[tuple[int, int]] = field(default_factory=list)  # (trainee card id, potential level it unlocks at)
    supports: list[str] = field(default_factory=list)  # owned support card names that hint it

    def describe(self, trainee_names: dict[int, str]) -> str:
        parts = [f"kit {trainee_names.get(c, c)} (lv {lv})" for c, lv in self.kit]
        parts += [f"hint {s}" for s in self.supports]
        return "; ".join(parts) or "none owned (inherit or GC shop)"


def latest_catalog(root: Path = ROOT) -> Path:
    dirs = sorted(p for p in (root / "data" / "catalog").iterdir() if (p / "catalog.json").is_file())
    if not dirs:
        raise FileNotFoundError("no data/catalog/*/catalog.json")
    return dirs[-1] / "catalog.json"


def skill_names(catalog: dict) -> dict[int, str]:
    return {int(k): v for k, v in catalog["skills"].items()}


def find_skill(name: str, names: dict[int, str], prefer_inherited: bool = False) -> int:
    """The skill id whose Global name is `name` (case-insensitive). A unique has two ids, 1xxxxx (the trainee's own)
    and 9xxxxx (inherited); `prefer_inherited` picks the 9xxxxx one. Raises KeyError if none or ambiguous."""
    want = name.strip().casefold()
    hits = sorted(i for i, n in names.items() if n.strip().casefold() == want)
    if not hits:
        raise KeyError(f"no skill named {name!r}")
    uniques = [i for i in hits if 100000 <= i < 200000 or 900000 <= i < 1000000]
    if len(uniques) == len(hits) and len(hits) > 1:
        inherited = [i for i in hits if i >= 900000]
        own = [i for i in hits if i < 900000]
        pick = inherited if prefer_inherited else own
        if len(pick) == 1:
            return pick[0]
    if len(hits) > 1:
        raise KeyError(f"{name!r} is ambiguous: {hits}")
    return hits[0]


def sources(
    skill_id: int,
    trainee_ids: Iterable[int],
    trainee_skills: dict[str, list[list[int]]],
    owned_support_ids: Iterable[int],
    supports: list[dict],
) -> Sources:
    out = Sources()
    for cid in trainee_ids:
        for sid, level in trainee_skills.get(str(cid), []):
            if sid == skill_id:
                out.kit.append((cid, level))
    owned = set(owned_support_ids)
    for card in supports:
        if card["id"] in owned and skill_id in (card.get("hint_skills") or []):
            out.supports.append(card["name"])
    return out


def parse_gain(text: str) -> Gain | None:
    vals = {k: float(v) for k, v in _LINE.findall(text)}
    if not {"mean", "median", "min", "max"} <= vals.keys():
        return None
    return Gain(mean=vals["mean"], median=vals["median"], min=vals["min"], max=vals["max"])


def uma_json(stats: list[int], style: str, apt: list[str]) -> dict:
    speed, stamina, power, guts, wit = stats
    distance, surface, style_apt = apt
    return {
        "speed": speed,
        "stamina": stamina,
        "power": power,
        "guts": guts,
        "wisdom": wit,
        "strategy": STRATEGY[style],
        "distanceAptitude": distance,
        "surfaceAptitude": surface,
        "strategyAptitude": style_apt,
        "skills": [],
    }


def gain_argv(
    course: int, ground: str, skill_id: int, nsamples: int, seed: int, horse: Path, wit: bool, hp: bool = False
) -> list[str]:
    argv = [
        "node",
        str(TS_NODE),
        "--transpile-only",
        "tools/gain.ts",
        "-c",
        str(course),
        "-g",
        ground,
        "-s",
        str(skill_id),
        "--nsamples",
        str(nsamples),
        "--seed",
        str(seed),
    ]
    if wit:
        argv.append("--enable-wisdom-checks")
    if hp:
        argv.append("--hp")
    return [*argv, str(horse)]


def _run(argv: list[str]) -> str:
    return subprocess.run(
        argv, cwd=SIM, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=True
    ).stdout


def simulate(
    course: int,
    ground: str,
    uma: dict,
    skill_id: int,
    nsamples: int = 300,
    seed: int = 1,
    wit: bool = False,
    runner: Callable[[list[str]], str] = _run,
    hp: bool = False,
) -> Gain | None:
    with tempfile.TemporaryDirectory() as tmp:
        horse = Path(tmp) / "uma.json"
        horse.write_text(json.dumps(uma), encoding="utf-8")
        try:
            out = runner(gain_argv(course, ground, skill_id, nsamples, seed, horse, wit, hp))
        except (OSError, subprocess.SubprocessError):
            return None
    return parse_gain(out)


DEFAULT_STATS = [1600, 700, 1200, 600, 1000]


def plan_gains(
    plan_path: Path,
    names: dict[int, str],
    stats: list[int] | None,
    nsamples: int | None = None,
    sim: Callable[..., Gain | None] | None = None,
) -> dict[str, list[dict[str, float]]]:
    """Mean gain of every skill in a CM plan, per slot. A slot's own unique (`unique: true`) uses the trainee's
    id (1xxxxx), any other unique the inherited one (9xxxxx). A skill gain.ts can't give is left out (the plan's
    number stays). Stats, samples and the HP model come from the plan's `sim:` block (umabot/meta/cm/plan.py
    SimSettings); `stats`/`nsamples` given here win; without either, DEFAULT_STATS, 300 samples and no HP model."""
    import yaml

    plan = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    course, ground = int(plan["course"]["course_id"]), str(plan["course"]["ground"])
    block = plan.get("sim") or {}
    if stats is None:
        s = block.get("stats")
        stats = [int(s[k]) for k in ("speed", "stamina", "power", "guts", "wit")] if s else DEFAULT_STATS
    n = nsamples if nsamples is not None else int(block.get("nsamples", 300))
    extra = {"hp": True} if block.get("hp") else {}
    run = sim if sim is not None else (lambda c, g, u, sk, k, **kw: simulate(c, g, u, sk, k, **kw))
    out: list[dict[str, float]] = []
    for slot in plan["slots"]:
        uma = uma_json(stats, slot["style"], ["A", "A", "A"])
        gains: dict[str, float] = {}
        for k in slot["skills"]:
            sid = find_skill(k["name"], names, prefer_inherited=not k.get("unique", False))
            g = run(course, ground, uma, sid, n, **extra)
            if g is not None:
                gains[k["name"]] = g.mean
        out.append(gains)
    return {"slots": out}


def missing_prereqs() -> list[str]:
    """What gain.ts needs and isn't there: Node on PATH and the vendored tool's node_modules (ts-node)."""
    out = []
    if shutil.which("node") is None:
        out.append("node is not on PATH")
    if not TS_NODE.is_file():
        out.append(f"{TS_NODE.relative_to(ROOT)} is missing ({SETUP_HINT})")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", type=Path, help="CM plan YAML: simulate every slot's skills (then --out)")
    ap.add_argument("--out", type=Path, help="with --plan: where to write the gains JSON")
    ap.add_argument("--course", type=int, help="uma-skill-tools course id (Tokyo dirt 1600 = 10611)")
    ap.add_argument("--ground", default="good", choices=["good", "yielding", "soft", "heavy"])
    ap.add_argument("--style", choices=list(STRATEGY))
    ap.add_argument(
        "--stats", help="speed,stamina,power,guts,wit (default: the plan's sim block, else 1600,700,1200,600,1000)"
    )
    ap.add_argument("--apt", default="A,A,A", help="distance,surface,style aptitude letters")
    ap.add_argument("--skills", help="Global skill names separated by ';'")
    ap.add_argument("--trainee", type=int, action="append", default=[], help="card id whose kit counts as own")
    ap.add_argument("--inherited", action="store_true", help="use the inherited (9xxxxx) id of unique skills")
    ap.add_argument("--nsamples", type=int, help="default: the plan's sim block, else 300")
    ap.add_argument("--wit-checks", action="store_true")
    ap.add_argument("--hp", action="store_true", help="gain.ts --hp: the game's HP model (single-skill mode)")
    a = ap.parse_args(argv)
    if a.plan is None and (a.course is None or a.style is None or a.skills is None):
        ap.error("--course, --style and --skills are needed (or --plan)")
    if a.plan is not None and a.out is None:
        ap.error("--plan needs --out")
    if missing := missing_prereqs():
        print("cm_skill_check: cannot run gain.ts: " + "; ".join(missing), file=sys.stderr)
        return 2

    catalog = json.loads(latest_catalog().read_text(encoding="utf-8"))
    names = skill_names(catalog)
    stats = [int(x) for x in a.stats.split(",")] if a.stats else None
    if a.plan is not None:
        result = plan_gains(a.plan, names, stats, a.nsamples)
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        n = sum(len(s) for s in result["slots"])
        print(f"cm_skill_check: {n} gains written to {a.out}")
        import yaml

        slots = yaml.safe_load(a.plan.read_text(encoding="utf-8"))["slots"]
        lost = [
            f"slot {i} {k['name']}"
            for i, (slot, got) in enumerate(zip(slots, result["slots"], strict=True), 1)
            for k in slot["skills"]
            if k["name"] not in got
        ]
        if lost:  # a gap keeps the plan's own number: say so instead of passing it off as a full refresh
            print(f"cm_skill_check: no gain for {len(lost)} skill(s): {'; '.join(lost)}", file=sys.stderr)
            return 1
        return 0
    tskills = json.loads((ROOT / "data" / "sim" / "trainee_skills.json").read_text(encoding="utf-8"))["values"]
    supports = json.loads((ROOT / "data" / "sim" / "support_cards.json").read_text(encoding="utf-8"))["values"]
    owned = [c["card_id"] for c in json.loads((ROOT / "data" / "owned_supports.json").read_text("utf-8"))["cards"]]
    tnames = {int(k): v for k, v in catalog["trainees"].items()}
    uma = uma_json(stats or DEFAULT_STATS, a.style, a.apt.split(","))

    print("| Skill | id | mean | median | max | owner's sources |")
    print("|---|---|---|---|---|---|")
    failed: list[str] = []
    for name in filter(None, (s.strip() for s in a.skills.split(";"))):
        try:
            sid = find_skill(name, names, prefer_inherited=a.inherited)
        except KeyError as e:
            print(f"| {name} | ? | | | | {e} |")
            failed.append(name)
            continue
        g = simulate(a.course, a.ground, uma, sid, a.nsamples or 300, wit=a.wit_checks, hp=a.hp)
        if g is None:
            failed.append(name)
        src = sources(sid, a.trainee, tskills, owned, supports).describe(tnames)
        cells = f"{g.mean:.2f} | {g.median:.2f} | {g.max:.2f}" if g else "n/a | | "
        print(f"| {names[sid]} | {sid} | {cells} | {src} |")
        sys.stdout.flush()
    if failed:
        print(f"cm_skill_check: no gain for {len(failed)} skill(s): {'; '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
