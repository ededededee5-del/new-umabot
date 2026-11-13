"""Template matching in the 1920x1080 reference frame. Ported from the first build (umabot/vision/templates.py).

Each template is a PNG in assets/templates/ plus an entry in templates.toml (asset metadata, kept as TOML):
    [name]
    box = [x, y, w, h]        # where it was cut from (reference pixels)
    threshold = 0.85          # minimum TM_CCOEFF_NORMED score
    search = [x, y, w, h]     # only this part of the frame is searched
Frames of any size are scaled to the reference frame first.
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


class TemplateLibrary:
    def __init__(self, directory: Path) -> None:
        self.dir = Path(directory)
        meta_path = self.dir / "templates.toml"
        self.meta: dict[str, Any] = tomllib.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        self._images: dict[str, np.ndarray] = {}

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

    def find(self, frame: np.ndarray, name: str, search: tuple[int, int, int, int] | None = None) -> Match | None:
        """Best match above the template's threshold, inside `search` (reference pixels) or its own search box."""
        scores, sx, sy = self._scores(frame, name, search)
        if scores.size == 0:
            return None
        _, best, _, (x, y) = cv2.minMaxLoc(scores)
        if best < self.meta[name]["threshold"]:
            return None
        h, w = self._image(name).shape
        return Match(name, float(best), (sx + x, sy + y, w, h))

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
            if all(_iou(box, m.box) <= DUPLICATE_IOU for m in hits):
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
