"""Add a training-gain glyph variant (a gold boosted digit the font lacks) from one frame, as done by hand on
2026-11-15/16: the best existing variant of that digit is matched at its slot, and the new variant is the frame's
pixels there under that variant's mask (same dx/dy). The frame joins the dev dataset (session dev-live) so the font
can name it as a source, and the training reader must then read the whole frame.

Usage: .venv/Scripts/python tools/add_gain_glyph.py FRAME.png CHAR [--slot N] [--column X]
  CHAR: the digit the reader refused (the Unsure message names it: "digit 1 after '+': 4 0.89 vs 1 0.45" -> 4)
  --slot: the digit's position after the '+' (0 = first; default 0)
  --column: the reference x of the gain's '+' when the frame has several (default: the lowest-scoring digit's)
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from umabot.perception.dataset import Dataset  # noqa: E402
from umabot.perception.match.templates import TemplateLibrary  # noqa: E402
from umabot.perception.ocr.glyphs import GLYPHS_DIR, find_plus, load_font, slot_scores  # noqa: E402

FONT = "gain"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("frame", type=Path)
    ap.add_argument("char")
    ap.add_argument("--slot", type=int, default=0)
    ap.add_argument("--column", type=int, default=None)
    a = ap.parse_args()
    img = cv2.imread(str(a.frame))
    if img is None or img.shape[:2] != (1080, 1920):
        print("the frame must be a 1920x1080 reference frame")
        return 2
    font = load_font(GLYPHS_DIR / FONT)
    lib = TemplateLibrary(ROOT / "assets" / "templates")
    candidates = []
    for h in lib.find_all(img, "gain_plus"):
        p = find_plus(img, font, (h.box[0], h.box[1]))
        plus = (p.x - p.glyph.dx, p.y - p.glyph.dy)
        ranked = slot_scores(img, font, plus, a.slot)
        best_here = ranked[0]
        refused = best_here.char == a.char and best_here.score < font.accept[a.char]  # the refused digit, best guess
        if refused and (a.column is None or abs(h.box[0] - a.column) <= 10):
            candidates.append((best_here.score, h.box[0], best_here))
    if not candidates:
        print(f"no '+' whose best guess at slot {a.slot} is a '{a.char}' below the accept score")
        return 1
    score, column, best = max(candidates, key=lambda c: c[0])  # the refused one (close to accept)
    ref = best.glyph
    h, w = ref.mask.shape
    crop = img[best.y : best.y + h, best.x : best.x + w]
    if crop.shape[:2] != (h, w):
        print("the match runs off the frame")
        return 1
    ds = Dataset(ROOT / "datasets")
    rec = ds.add(img, "dev-live", "dev", time.time(), screen_pred="training_preview")
    fid = (
        rec.id
        if rec is not None
        else next(r.id for r in ds.frames(session="dev-live") if np.array_equal(ds.image(r.id), img))
    )
    n = 0
    while (GLYPHS_DIR / FONT / f"{a.char}_{n}.png").exists():
        n += 1
    name = f"{a.char}_{n}.png"
    cv2.imwrite(str(GLYPHS_DIR / FONT / name), np.dstack([crop, ref.mask * 255]))
    with (GLYPHS_DIR / FONT / "font.toml").open("a", encoding="utf-8") as f:
        f.write(
            f"\n# added by tools/add_gain_glyph.py {time.strftime('%Y-%m-%d')}: '{a.char}' at the '+' near x {column} "
            f"scored {score:.3f} on the existing variants (gold boosted digit).\n"
            f'[[glyph]]\nchar = "{a.char}"\nfile = "{name}"\ndx = {ref.dx}\ndy = {ref.dy}\nsources = ["{fid}"]\n'
        )
    print(f"added {name} from {fid} (was {score:.3f}); now run the training reader on the frame and the glyph tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
