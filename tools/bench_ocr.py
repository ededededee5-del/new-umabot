"""Time RapidOCR single reads against one batch on dev frames (plan Task 10 step 3).

Usage: .venv/Scripts/python tools/bench_ocr.py [--frames N] [--repeat R]

For each of N dev career_turn frames, the turn reader's boxes are read one `read_scored` call per box and then in one
`read_texts_scored` batch, R times each, and checked to give the same strings. Prints p50/p95 per frame for both,
plus the raw recognition-model time for one 48x320 line, so a runtime (CPU, OpenVINO) can be compared on its own.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from umabot.perception.dataset import Dataset  # noqa: E402
from umabot.perception.ocr.rapid import Ocr  # noqa: E402
from umabot.perception.readers.turn import TURN_BOXES  # noqa: E402


def pct(xs: list[float], p: int) -> float:
    s = sorted(xs)
    return s[max(0, -(-p * len(s) // 100) - 1)]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=20)
    ap.add_argument("--repeat", type=int, default=2)
    args = ap.parse_args(argv)
    ds = Dataset(ROOT / "datasets")
    recs = [r for r in ds.frames(split="dev", screen="career_turn")][: args.frames]
    if not recs:
        print("no dev career_turn frames in datasets/")
        return 1
    ocr = Ocr()
    boxes = list(TURN_BOXES.values())
    imgs = [ds.image(r.id) for r in recs]
    ocr.read_texts_scored(imgs[0], boxes)  # load the model
    single: list[float] = []
    batch: list[float] = []
    same = True
    for img in imgs:
        for _ in range(args.repeat):
            t0 = time.perf_counter()
            a = [ocr.read_scored(img, b)[0] for b in boxes]
            single.append((time.perf_counter() - t0) * 1000)
            t0 = time.perf_counter()
            b = [t for t, _ in ocr.read_texts_scored(img, boxes)]
            batch.append((time.perf_counter() - t0) * 1000)
            same &= a == b
    rec = ocr._eng()._load_rec_model()  # the recognition session, for the raw model time
    x = np.zeros((1, 3, 48, 320), np.float32)
    raw = []
    for _ in range(20):
        t0 = time.perf_counter()
        rec.session(x)
        raw.append((time.perf_counter() - t0) * 1000)
    print(f"{len(imgs)} dev turn frames x {args.repeat}, {len(boxes)} boxes each")
    print(f"single calls: p50 {statistics.median(single):.0f} ms, p95 {pct(single, 95):.0f} ms per frame")
    print(f"one batch:    p50 {statistics.median(batch):.0f} ms, p95 {pct(batch, 95):.0f} ms per frame")
    print(f"same strings: {same}")
    print(f"recognition model, one 48x320 line: p50 {statistics.median(raw):.1f} ms, p95 {pct(raw, 95):.1f} ms")
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
