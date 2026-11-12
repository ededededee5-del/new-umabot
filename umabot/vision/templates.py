"""Template matching against the 1920x1080 reference frame.

Each template is a PNG in assets/templates/ plus an entry in templates.toml:
    [name]
    box = [x, y, w, h]        # where it was cut from
    threshold = 0.85          # minimum TM_CCOEFF_NORMED score
    search = [x, y, w, h]     # only this part of the frame is searched
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass(frozen=True)
class Match:
    name: str
    score: float
    box: tuple[int, int, int, int]

    @property
    def center(self) -> tuple[int, int]:
        x, y, w, h = self.box
        return x + w // 2, y + h // 2


def _gray(img: np.ndarray) -> np.ndarray:
    return img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


class TemplateLibrary:
    def __init__(self, directory: Path):
        self.dir = Path(directory)
        meta_path = self.dir / "templates.toml"
        self.meta = tomllib.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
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

    def _scores(self, frame: np.ndarray, name: str) -> tuple[np.ndarray, int, int]:
        tpl = self._image(name)
        sx, sy, sw, sh = self.meta[name]["search"]
        region = _gray(frame)[sy:sy + sh, sx:sx + sw]
        if region.shape[0] < tpl.shape[0] or region.shape[1] < tpl.shape[1]:
            return np.zeros((0, 0), np.float32), sx, sy
        return cv2.matchTemplate(region, tpl, cv2.TM_CCOEFF_NORMED), sx, sy

    def find(self, frame: np.ndarray, name: str) -> Match | None:
        scores, sx, sy = self._scores(frame, name)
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
            if all(_iou(box, m.box) <= 0.3 for m in hits):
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
