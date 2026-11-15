"""tools/replay_training.py: the training scans of a recorded session, grouped by Career turn."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from replay_training import FACILITIES, scans  # noqa: E402


@pytest.mark.skipif(not (ROOT / "datasets" / "sessions.json").exists(), reason="datasets/ not present")
def test_golden_c_has_full_scans_after_their_turn_screen() -> None:
    turns = scans("golden-c")
    assert [t.turn for t in turns] == sorted(t.turn for t in turns)
    full = [t for t in turns if set(t.facilities) == set(FACILITIES)]
    assert len(full) >= 5
    assert all(t.turn_frame not in t.facilities.values() for t in full)
