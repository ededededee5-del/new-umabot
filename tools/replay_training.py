"""Replay the turn decider on the training scans of recorded sessions, with the old UmaBot's terms off and on.

`umabot shadow` looks once per beat, so on a recorded session it never completes a five-facility scan (the lesson gate
fires on every turn beat). This tool goes straight to the decision: for each Career turn of a session it takes the
turn screen's frame and the last training-preview frame of each facility scanned that turn (from the labels), reads
them with the real readers (turn reader, training reader), and runs the gates and `TurnDecider.decide` twice:
`scorer.old_bot.enabled` false (the rating model) and true. Turns where fewer than `--min` facilities were scanned
are skipped (the live flow decides on all five; a partial scan only shows how the terms rank what was read).

Usage: python tools/replay_training.py SESSION:TRAINEE [SESSION:TRAINEE ...] [--min N]
       e.g. "golden-c:[Hot☆Summer Night] Maruzensky"
Prints one line per turn and a summary; exit 0.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from umabot.core.config import ROOT
from umabot.core.geometry import Rect, Viewport
from umabot.core.state import FacilityRead, TurnState
from umabot.device.port import Frame
from umabot.navigation.beats import read_dev_sessions
from umabot.navigation.oracle import dev_images
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.turn import FACILITIES, TurnDecider
from umabot.policy.readers import CareerReaders, real_readers
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.scenarios.grand_concert.config import GCConfig
from umabot.policy.trainees.plan import TraineePlan, find_plan, load_plans
from umabot.policy.types import TurnDecision
from umabot.policy.value.rating import RatingTables

DATASETS = ROOT / "datasets"


@dataclass(frozen=True)
class TurnScan:
    turn: int
    turn_frame: str
    facilities: dict[str, str]  # facility -> the last settled training-preview frame of it this turn


def scans(session: str) -> list[TurnScan]:
    """Each Career turn's frame and the facilities scanned after it, in time order (verified labels)."""
    recs = sorted(read_dev_sessions(DATASETS, [session]).records, key=lambda r: r.t)
    out: dict[int, TurnScan] = {}
    turn: int | None = None
    for r in recs:
        f = r.fields
        if r.screen == "career_turn" and isinstance(f.get("turn"), int) and "speed" in f and "dialog" not in f:
            turn = int(f["turn"])  # type: ignore[arg-type]
            if turn not in out:
                out[turn] = TurnScan(turn, r.id, {})
        elif (
            r.screen == "training_preview"
            and turn is not None
            and isinstance(f.get("facility"), str)
            and f.get("settled", 1)
        ):
            out[turn].facilities[str(f["facility"])] = r.id
    return [out[t] for t in sorted(out)]


def _frame(img: object) -> Frame:
    h, w = img.shape[:2]  # type: ignore[attr-defined]
    full = Rect(left=0, top=0, width=w, height=h)
    return Frame(img, 0.0, Viewport(client=full, game=full))  # type: ignore[arg-type]


def decide(
    decider: TurnDecider, state: TurnState, reads: Mapping[str, FacilityRead], memory: CareerMemory
) -> TurnDecision:
    st = decider.scenario.scenario_state(state)
    gate = decider.before_scan(state, st, memory)
    return gate if gate is not None else decider.decide(state, st, memory, reads)


def describe(d: TurnDecision) -> str:
    c = d.chosen
    what = f"train:{c.facility}" if c.kind == "train" else c.kind
    return f"{what} [{','.join(d.rules) or d.layer}]"


def replay(session: str, plan: TraineePlan, readers: CareerReaders, min_read: int) -> list[tuple[int, int, str, str]]:
    image = dev_images(DATASETS, [session])
    rating = RatingTables.load()
    base = GCConfig.load()
    off_gc, on_gc = GrandConcert(cfg=base.with_old_bot(False)), GrandConcert(cfg=base.with_old_bot(True))
    off = TurnDecider(off_gc, rating, plan, off_gc.scorer)
    on = TurnDecider(on_gc, rating, plan, on_gc.scorer)
    memory = CareerMemory(career_id=session, trainee=plan.card, scenario="grand_concert")
    rows = []
    for scan in scans(session):
        if len(scan.facilities) < min_read:
            continue
        try:
            state = readers.turn_state(_frame(image(scan.turn_frame)))
        except Unsure as e:
            print(f"{session} turn {scan.turn}: turn screen unread: {e}")
            continue
        reads: dict[str, FacilityRead] = {}
        for fac, fid in scan.facilities.items():
            try:
                reads[fac] = readers.facility(_frame(image(fid)), fac)
            except Unsure as e:
                print(f"{session} turn {scan.turn}: {fac} unread: {e}")
        if len(reads) < min_read:
            continue
        try:
            a, b = describe(decide(off, state, reads, memory)), describe(decide(on, state, reads, memory))
        except Unsure as e:
            print(f"{session} turn {scan.turn}: scenario state unsure: {e}")
            continue
        n = len(reads)
        mark = "  " if a.split(" ")[0] == b.split(" ")[0] else "**"
        print(f"{mark} {session} turn {state.turn:2d} ({n}/5, energy {state.energy:3d}): off {a:<40} on {b}")
        rows.append((state.turn, n, a, b))
    return rows


def main(argv: list[str]) -> int:
    min_read = int(argv[argv.index("--min") + 1]) if "--min" in argv else 3
    pairs = [a for i, a in enumerate(argv) if ":" in a and (i == 0 or argv[i - 1] != "--min")]
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    readers = real_readers(TemplateLibrary(ROOT / "assets" / "templates"), Ocr())
    total = changed = full = full_changed = 0
    for pair in pairs:
        session, trainee = pair.split(":", 1)
        rows = replay(session, find_plan(load_plans(), trainee), readers, min_read)
        for _, n, a, b in rows:
            diff = a.split(" ")[0] != b.split(" ")[0]
            total += 1
            changed += diff
            full += n == len(FACILITIES)
            full_changed += diff and n == len(FACILITIES)
    print(f"turns {total}, pick changed {changed}; full scans {full}, changed {full_changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
