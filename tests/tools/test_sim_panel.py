"""The knowledge-base acceptance rule (docs/superpowers/specs/2026-11-17-knowledge-base-upgrades-design.md):
a pooled paired gain over 2 SE, no trainee worse by over 2 SE, no trainee's completion down by over 1 %."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("sim_panel", ROOT / "tools" / "sim_panel.py")
assert _spec is not None and _spec.loader is not None
sim_panel = importlib.util.module_from_spec(_spec)
sys.modules["sim_panel"] = sim_panel
_spec.loader.exec_module(sim_panel)


def _c(diff: float, se: float = 40.0, complete: float = 0.0, n: int = 400) -> dict[str, float]:
    return {"n": n, "rating_diff": diff, "rating_diff_se": se, "complete_diff": complete}


def test_keep_when_pooled_gain_clears_two_se_and_nobody_loses() -> None:
    v = sim_panel.verdict({"a": _c(120), "b": _c(90), "c": _c(60)})
    assert v.keep is True
    assert v.pooled == 90.0
    assert abs(v.pooled_se - (3 * (400 * 40) ** 2) ** 0.5 / 1200) < 1e-9


def test_reject_when_one_trainee_is_worse_by_two_se() -> None:
    v = sim_panel.verdict({"a": _c(300), "b": _c(300), "c": _c(-90)})
    assert v.keep is False
    assert any("c" in r for r in v.reasons)


def test_reject_when_completion_drops_over_one_percent() -> None:
    v = sim_panel.verdict({"a": _c(300), "b": _c(300, complete=-0.015), "c": _c(300)})
    assert v.keep is False
    assert any("b" in r and "complet" in r for r in v.reasons)


def test_reject_when_pooled_gain_is_noise() -> None:
    v = sim_panel.verdict({"a": _c(30), "b": _c(20), "c": _c(10)})
    assert v.keep is False
