"""Template matching in the 1920x1080 reference frame. Ported from the first build (umabot/vision/templates.py).

Each template is a PNG in assets/templates/ plus an entry in templates.toml (asset metadata, kept as TOML):
    [name]
    box = [x, y, w, h]        # where it was cut from (reference pixels)
    threshold = 0.85          # minimum TM_CCOEFF_NORMED score
    search = [x, y, w, h]     # only this part of the frame is searched
    coarse = {factor = 2, accept = 0.4}  # optional: `find_fast` searches it coarse-to-fine (below)
Frames of any size are scaled to the reference frame first.

Coarse-to-fine (`find_fast`, used by the screen classifier): the dialog anchors searched over the whole game view
(carat_icon, close_button, cancel_button) cost ~35 ms each with `find`. For a template with a `coarse` entry, the
search region and the template are shrunk by `factor` (the mean of each factor x factor block), the shrunk template is
matched over the shrunk region, and every coarse position scoring at least `accept` is checked at full resolution over
the fine positions it stands for (factor px either way, which covers every fine position). The best fine score then
decides against the usual threshold, so a hit is the exact search's hit: same box, same score. What could differ is a
true match whose coarse score falls below `accept`; `accept` is set so that every position scoring >= 0.55 at full
resolution on every dev frame and fixture scores above it coarse (tests/perception/test_templates.py compares
`find_fast` with `find` on all of them, and on synthetic pastes at the edges of the search area). When the positions to
check would cover more than FALLBACK_SHARE of the region, `find_fast` runs the exact search instead.
`find` and `find_all` stay exact: the carat guard and the readers use them.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from umabot.core.geometry import REF_H, REF_W

# Two matches overlapping more than this (intersection over union) count as the same hit.
DUPLICATE_IOU = 0.3
# find_fast: when the fine positions left to check exceed this share of the region's, the exact search is cheaper.
FALLBACK_SHARE = 0.25


def to_reference(img: np.ndarray, ref_w: int = REF_W, ref_h: int = REF_H) -> np.ndarray:
    if img.shape[1] == ref_w and img.shape[0] == ref_h:
        return img
    interp = cv2.INTER_AREA if img.shape[1] > ref_w else cv2.INTER_LINEAR
    return cv2.resize(img, (ref_w, ref_h), interpolation=interp)


@dataclass(frozen=True)
class Match:
    name: str
    score: float
    box: tuple[int, int, int, int]  # reference pixels

    @property
    def center(self) -> tuple[int, int]:
        x, y, w, h = self.box
        return x + w // 2, y + h // 2


def _gray(img: np.ndarray) -> np.ndarray:
    return img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def reference_gray(img: np.ndarray) -> np.ndarray:
    """The frame as `find` sees it: scaled to the reference frame, in grey. Passing this instead of the frame gives
    the same matches (the conversion is per pixel) and saves converting it again for every template."""
    return _gray(to_reference(img))


def shrink(img: np.ndarray, factor: int) -> np.ndarray:
    """The mean of each factor x factor block (the image cut to a multiple of `factor` first)."""
    h, w = img.shape[:2]
    h, w = h - h % factor, w - w % factor
    return cv2.resize(img[:h, :w], (w // factor, h // factor), interpolation=cv2.INTER_AREA)


class TemplateLibrary:
    def __init__(self, directory: Path) -> None:
        self.dir = Path(directory)
        meta_path = self.dir / "templates.toml"
        self.meta: dict[str, Any] = tomllib.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        self._images: dict[str, np.ndarray] = {}
        self._coarse: dict[str, np.ndarray] = {}

    def names(self) -> list[str]:
        return sorted(self.meta)

    def _image(self, name: str) -> np.ndarray:
        if name not in self.meta:
            raise KeyError(name)
        if name not in self._images:
            img = cv2.imread(str(self.dir / f"{name}.png"))
            if img is None:
                raise FileNotFoundError(self.dir / f"{name}.png")
            self._images[name] = _gray(img)
        return self._images[name]

    def _scores(
        self, frame: np.ndarray, name: str, search: tuple[int, int, int, int] | None = None
    ) -> tuple[np.ndarray, int, int]:
        tpl = self._image(name)
        sx, sy, sw, sh = search if search is not None else self.meta[name]["search"]
        region = _gray(to_reference(frame)[sy : sy + sh, sx : sx + sw])
        if region.shape[0] < tpl.shape[0] or region.shape[1] < tpl.shape[1]:
            return np.zeros((0, 0), np.float32), sx, sy
        return cv2.matchTemplate(region, tpl, cv2.TM_CCOEFF_NORMED), sx, sy

    def find(
        self,
        frame: np.ndarray,
        name: str,
        search: tuple[int, int, int, int] | None = None,
        exclude: tuple[int, int, int, int] | None = None,
    ) -> Match | None:
        """Best match above the template's threshold, inside `search` (reference pixels) or its own search box.
        With `exclude` (reference pixels x, y, w, h), a match whose box lies wholly inside that area doesn't count;
        one that only overlaps it does."""
        scores, sx, sy = self._scores(frame, name, search)
        if scores.size == 0:
            return None
        if exclude is not None:
            h, w = self._image(name).shape
            ex, ey, ew, eh = exclude
            # score (x, y) is the box (sx + x, sy + y, w, h): wholly inside when ex <= sx + x <= ex + ew - w, same for y
            x0, x1 = max(0, ex - sx), min(scores.shape[1], ex + ew - w - sx + 1)
            y0, y1 = max(0, ey - sy), min(scores.shape[0], ey + eh - h - sy + 1)
            if x0 < x1 and y0 < y1:
                scores = scores.copy()
                scores[y0:y1, x0:x1] = -1.0
        _, best, _, (x, y) = cv2.minMaxLoc(scores)
        if best < self.meta[name]["threshold"]:
            return None
        h, w = self._image(name).shape
        box = (sx + x, sy + y, w, h)
        return Match(name, float(best), box) if self._bright_ok(frame, name, box) else None

    def _bright_ok(self, frame: np.ndarray, name: str, box: tuple[int, int, int, int]) -> bool:
        """A template's optional `max_mean` / `min_mean`: the matched box's mean grey level (0..255) must not be above
        / below it. Matching is brightness-normalised, so a greyed button and its active twin both score ~0.99 (the
        Infirmary button, replay gate 2026-11-13; the skill list's dimmed '+'); brightness tells them apart."""
        cap, floor = self.meta[name].get("max_mean"), self.meta[name].get("min_mean")
        if cap is None and floor is None:
            return True
        x, y, w, h = box
        mean = float(_gray(to_reference(frame))[y : y + h, x : x + w].mean())
        return (cap is None or mean <= float(cap)) and (floor is None or mean >= float(floor))

    def find_fast(self, frame: np.ndarray, name: str) -> Match | None:
        """`find` in the template's own search box; coarse-to-fine for a template with a `coarse` entry (module
        docstring), which gives the same match."""
        spec = self.meta[name].get("coarse")
        if spec is None:
            return self.find(frame, name)
        tpl = self._image(name)
        h, w = tpl.shape
        f = int(spec["factor"])
        sx, sy, sw, sh = self.meta[name]["search"]
        region = _gray(to_reference(frame)[sy : sy + sh, sx : sx + sw])
        fh, fw = region.shape[0] - h + 1, region.shape[1] - w + 1  # fine positions
        if name not in self._coarse:
            self._coarse[name] = shrink(tpl, f)
        small, ctpl = shrink(region, f), self._coarse[name]
        if fh <= 0 or fw <= 0 or small.shape[0] < ctpl.shape[0] or small.shape[1] < ctpl.shape[1]:
            return self.find(frame, name)
        hot = (cv2.matchTemplate(small, ctpl, cv2.TM_CCOEFF_NORMED) >= float(spec["accept"])).astype(np.uint8)
        if not hot.any():
            return None
        n, _, stats, _ = cv2.connectedComponentsWithStats(hot, connectivity=8)
        # Fine positions each group of coarse positions stands for: factor px either way (end exclusive).
        boxes = [
            (max(0, f * (x - 1)), max(0, f * (y - 1)), min(fw, f * (x + cw) + 1), min(fh, f * (y + ch) + 1))
            for x, y, cw, ch in (stats[i, :4] for i in range(1, n))
        ]
        if sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in boxes) > FALLBACK_SHARE * fw * fh:
            return self.find(frame, name)
        best: tuple[float, int, int] | None = None
        for x0, y0, x1, y1 in boxes:
            scores = cv2.matchTemplate(region[y0 : y1 - 1 + h, x0 : x1 - 1 + w], tpl, cv2.TM_CCOEFF_NORMED)
            _, s, _, (x, y) = cv2.minMaxLoc(scores)
            hit = (float(s), -(y0 + y), -(x0 + x))  # ties go to the first in raster order, as minMaxLoc's do
            if best is None or hit > best:
                best = hit
        assert best is not None
        score, ny, nx = best
        if score < self.meta[name]["threshold"]:
            return None
        box = (sx - nx, sy - ny, w, h)
        return Match(name, score, box) if self._bright_ok(frame, name, box) else None

    def find_all(self, frame: np.ndarray, name: str, max_hits: int = 10) -> list[Match]:
        scores, sx, sy = self._scores(frame, name)
        if scores.size == 0:
            return []
        h, w = self._image(name).shape
        ys, xs = np.where(scores >= self.meta[name]["threshold"])
        order = np.argsort(-scores[ys, xs])
        hits: list[Match] = []
        for i in order:
            box = (sx + int(xs[i]), sy + int(ys[i]), w, h)
            if all(_iou(box, m.box) <= DUPLICATE_IOU for m in hits) and self._bright_ok(frame, name, box):
                hits.append(Match(name, float(scores[ys[i], xs[i]]), box))
                if len(hits) >= max_hits:
                    break
        return hits


def _iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    inter = ix * iy
    return inter / float(aw * ah + bw * bh - inter)
