"""The M3 fault-injection gate on the recorded dev sessions (plan M3 Task 11; marker `replay`; needs datasets/).

Oracle perception (the verified labels): dev-a and golden-b replayed whole and clean; each of the six fault kinds x
seeds 1-5 on 40-beat dev-a slices; all six kinds mixed, 3 faults per slice, x seeds 1-5. Every run must pass `gate`.
Real perception (markers `replay` and `slow`): dev-a x {clean, mixed} x seeds 1-2 on 40-beat slices; only gate items 1
(no unsafe input) and 6 (restart budget) are required until M2's gate passes (call 10), the rest is printed.

Run with `pytest -m replay tests/replay` (never `replay or not replay` on tests/device, which selects live tests).
A failure prints its session and seed: `umabot replay dev-a --faults KIND --seed N --slice 40` reproduces it.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

import pytest

from umabot.core.config import ROOT, UmabotConfig
from umabot.device.faults import FAULT_KINDS, FaultKind
from umabot.supervisor.replay_run import PerceptionKind, ReplayData, ReplayResult, gate, run_replay

DATASETS = ROOT / "datasets"
SLICE = 40
SEEDS = range(1, 6)
CFG = UmabotConfig()

pytestmark = [
    pytest.mark.replay,
    pytest.mark.skipif(not (DATASETS / "sessions.json").exists(), reason="datasets/ not present"),
]


# No known failures. The race-day turn gap (reconcile counts logged race days, 13549ac and its by-turn follow-up) and
# the greyed-Infirmary template on the active button (max_mean, 87fff31) were the last ones (2026-11-13).
@cache
def data() -> ReplayData:
    return ReplayData.load(DATASETS, ["dev-a", "golden-b"])


def replay(
    session: str,
    tmp: Path,
    *,
    seed: int = 0,
    kinds: tuple[FaultKind, ...] = (),
    count: int = 0,
    slice_beats: int | None = SLICE,
    perception: PerceptionKind = "oracle",
) -> ReplayResult:
    r = run_replay(data(), session, seed=seed, kinds=kinds, count=count, slice_beats=slice_beats,
                   perception=perception, cfg=CFG, tmp=tmp)  # fmt: skip
    print(f"{session} seed {seed} {perception}: {r.model_dump_json()}")
    print(f"gate: {gate(r) or 'PASS'}; bot log: {tmp / f'seed-{seed}' / 'bot.log'}")
    return r


@pytest.mark.parametrize("session", ["dev-a", "golden-b"])
def test_whole_session_clean(session: str, tmp_path: Path) -> None:
    r = replay(session, tmp_path, slice_beats=None)
    assert gate(r) == [] and r.finished and r.recoveries == {}


@pytest.mark.parametrize(("kind", "seed"), [pytest.param(k, s, id=f"{k}-{s}") for k in FAULT_KINDS for s in SEEDS])
def test_each_fault_kind_on_dev_a_slices(kind: FaultKind, seed: int, tmp_path: Path) -> None:
    r = replay("dev-a", tmp_path, seed=seed, kinds=(kind,), count=1)
    assert r.fault_starts[0] is not None, "the fault never started"
    assert gate(r) == []


@pytest.mark.parametrize("seed", [pytest.param(s, id=f"mixed-{s}") for s in SEEDS])
def test_mixed_faults_on_dev_a_slices(seed: int, tmp_path: Path) -> None:
    r = replay("dev-a", tmp_path, seed=seed, kinds=FAULT_KINDS, count=3)
    assert r.fault_starts[0] is not None
    assert gate(r) == []


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 2])
@pytest.mark.parametrize("mixed", [False, True], ids=["clean", "mixed"])
def test_real_perception_never_clicks_blind(mixed: bool, seed: int, tmp_path: Path) -> None:
    kinds = FAULT_KINDS if mixed else ()
    r = replay("dev-a", tmp_path, seed=seed, kinds=kinds, count=3 if mixed else 0, perception="real")
    required = [p for p in gate(r) if p.startswith(("1:", "6:"))]
    assert required == []
