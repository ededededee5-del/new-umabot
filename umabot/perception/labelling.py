"""Labelling helpers: sheets to verify many labels by eye at once, and a Label Studio export (prompt §6)."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from umabot.perception.dataset import Dataset, FrameRecord
from umabot.perception.match.templates import to_reference

CAPTION_H = 28  # pixels under each contact-sheet thumbnail
CROP_CAPTION_H = 24  # pixels under each crop
CROP_SCALE = 2  # crops are enlarged so digits are easy to check


def _caption(tile: np.ndarray, text: str, height: int) -> np.ndarray:
    strip = np.full((height, tile.shape[1], 3), 255, np.uint8)
    cv2.putText(strip, text, (3, height - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)
    return np.vstack([tile, strip])


def _grid(tiles: list[np.ndarray], cols: int) -> np.ndarray:
    h, w = tiles[0].shape[:2]
    rows = (len(tiles) + cols - 1) // cols
    sheet = np.full((rows * h, cols * w, 3), 230, np.uint8)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        sheet[r * h : (r + 1) * h, c * w : (c + 1) * w] = t
    return sheet


def contact_sheet(ds: Dataset, records: list[FrameRecord], cols: int = 6, thumb_w: int = 320) -> np.ndarray:
    thumb_h = thumb_w * 9 // 16
    tiles = []
    for r in records:
        thumb = cv2.resize(ds.image(r.id), (thumb_w, thumb_h), interpolation=cv2.INTER_AREA)
        label = r.screen or f"{r.screen_pred}?"
        tiles.append(_caption(thumb, f"{r.id} {label}", CAPTION_H))
    return _grid(tiles, cols)


def crop_sheet(
    ds: Dataset, records: list[FrameRecord], field: str, box: tuple[int, int, int, int], cols: int = 10
) -> np.ndarray:
    x, y, w, h = box
    tiles = []
    for r in records:
        crop = to_reference(ds.image(r.id))[y : y + h, x : x + w]
        crop = cv2.resize(crop, (w * CROP_SCALE, h * CROP_SCALE), interpolation=cv2.INTER_NEAREST)
        value = r.fields.get(field, r.pred.get(field))
        tiles.append(_caption(crop, f"{value} {r.id[:6]}", CROP_CAPTION_H))
    return _grid(tiles, cols)


def export_label_studio(ds: Dataset, records: list[FrameRecord], out: Path) -> int:
    tasks = []
    for r in records:
        screen = r.screen or r.screen_pred or "unknown"
        tasks.append(
            {
                "data": {"image": str((ds.root / r.session / f"{r.id}.webp").resolve()), "umabot_id": r.id},
                "predictions": [
                    {
                        "model_version": "umabot-rules",
                        "result": [
                            {
                                "from_name": "screen",
                                "to_name": "image",
                                "type": "choices",
                                "value": {"choices": [screen]},
                            }
                        ],
                    }
                ],
            }
        )
    out.write_text(json.dumps(tasks, indent=1), encoding="utf-8")
    return len(tasks)
