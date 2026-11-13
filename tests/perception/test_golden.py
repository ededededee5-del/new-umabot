"""The accuracy gate: the real classifier and readers on the held-out golden split meet every plan target.

Run with `.venv/Scripts/python -B -m pytest -m golden -q` (left out of the normal gate: it loads OCR and needs
datasets/). Skipped when datasets/ has no golden session.
"""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATASETS = ROOT / "datasets"

pytestmark = pytest.mark.golden


def _has_golden_session() -> bool:
    sp = DATASETS / "sessions.json"
    return sp.exists() and "golden" in json.loads(sp.read_text(encoding="utf-8")).values()


@pytest.mark.skipif(not _has_golden_session(), reason="datasets/ has no golden session")
def test_golden_split_meets_every_target() -> None:
    from umabot.perception.bench import Targets, bench, format_report, misses_targets, real_setup
    from umabot.perception.dataset import Dataset

    classify_fn, readers = real_setup(ROOT / "assets" / "templates", ROOT / "config" / "screens.yaml")
    report = bench(Dataset(DATASETS), "golden", classify_fn, readers)
    missed = misses_targets(report, Targets())
    assert missed == [], "\n" + format_report(report, missed)
