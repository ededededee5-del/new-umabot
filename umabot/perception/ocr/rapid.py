"""OCR on reference-frame crops (RapidOCR: PaddleOCR models on ONNX Runtime, ADR 0007).
Ported from the first build (umabot/vision/ocr.py).

- single line (default): recognition only, ~30-40 ms per crop. For numbers and labels in known boxes.
- batch (`read_texts`, `read_texts_scored`): the same single-line reads for many boxes with one recognition call
  (`RapidOCR.recognize_txt`) per padded width. RapidOCR pads every line to 48 x 320 at least, and a batch to its
  widest line; a narrow crop batched with a wide one would be padded differently than when read alone, which moves
  its score (seen: 0.95 -> 0.996). So all crops padded to 320 go in one call and each wider width gets its own;
  the result is the same strings and scores as one `read_scored` per box (test_batch_matches_single). Batching saves
  the per-call overhead, not the model time, which grows with the number of crops (~30 ms per crop on this laptop).
- multiline: text detection + recognition, seconds per crop. For panels with several lines.

Numbers are checked against a range; anything unreadable or out of range is None, never a guess.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from typing import Any

import cv2
import numpy as np

from umabot.perception.match.templates import to_reference
from umabot.perception.readers.base import Read, Unsure

Box = tuple[int, int, int, int]

# Single-line crops are upscaled by this factor before recognition (small UI digits read better).
SINGLE_LINE_UPSCALE = 2
# RapidOCR's recognition input (config.yaml Rec.rec_img_shape): lines are scaled to this height and padded to at
# least this width.
REC_HEIGHT, REC_MIN_WIDTH = 48, 320


def digits_in_range(text: str, lo: int, hi: int) -> int | None:
    digits = re.sub(r"[^0-9]", "", text or "")
    if not digits:
        return None
    value = int(digits)
    return value if lo <= value <= hi else None


_NUMBER = re.compile(r"^[+/]?\s*(\d{1,3}(?:,\d{3})+|\d+)\s*%?$")
# A recognition below this score (0..1, RapidOCR's own) is not trusted for a number.
MIN_NUMBER_SCORE = 0.9


def parse_number(text: str, lo: int, hi: int) -> int | None:
    """Strict: only digits with an optional leading + or /, thousands commas and a trailing %. Letters = misread."""
    m = _NUMBER.match((text or "").strip())
    if not m:
        return None
    value = int(m.group(1).replace(",", ""))
    return value if lo <= value <= hi else None


def number_from(
    text: str, score: float, lo: int, hi: int, field: str, min_score: float = MIN_NUMBER_SCORE
) -> Read[int]:
    """A scored single-line read as a number in lo..hi, or Unsure(field). Never a guess."""
    if score < min_score:
        raise Unsure(field, f"read {text!r} with score {score:.2f}")
    value = parse_number(text, lo, hi)
    if value is None:
        raise Unsure(field, f"{text!r} is not a number in {lo}..{hi}")
    return Read(value, score)


def _crop(img: np.ndarray, box: Box | None) -> np.ndarray:
    if box is None:
        return img
    x, y, w, h = box
    return to_reference(img)[y : y + h, x : x + w]


def _line_image(crop: np.ndarray) -> np.ndarray:
    """What single-line recognition sees: the crop upscaled, in grey (as 3 channels)."""
    k = SINGLE_LINE_UPSCALE
    big = cv2.resize(crop, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY) if big.ndim == 3 else big
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def _padded_width(line: np.ndarray) -> int:
    """The width RapidOCR pads `line` to when it is recognised alone (ch_ppocr_rec resize_norm_img)."""
    h, w = line.shape[:2]
    return int(REC_HEIGHT * max(REC_MIN_WIDTH / REC_HEIGHT, w / h))


def _text_score(txts: Sequence[str], scores: Sequence[float]) -> tuple[str, float]:
    text = " ".join(t.strip() for t in txts if t and t.strip())
    return text, float(min(scores)) if scores and text else 0.0


def _no_spinning(rec: Any) -> None:
    """Swap RapidOCR's recognition session (`rec`, its OrtInferSession) for the same model with ONNX Runtime's
    intra-op spinning off; every other option as RapidOCR sets them. By default the pool's threads spin between runs,
    and with the game holding the cores that stole the CPU from everything around them (ADR 0007, golden round 2:
    the turn screen's text boxes p95 547-693 ms spinning, 259-277 ms not; same strings)."""
    import onnxruntime as ort  # type: ignore[import-untyped]

    old = rec.session
    opts = ort.SessionOptions()
    opts.log_severity_level = 4
    opts.enable_cpu_mem_arena = False
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    rec.session = ort.InferenceSession(old._model_path, sess_options=opts, providers=old.get_providers())


class Ocr:
    def __init__(self) -> None:
        self._engine: Any = None

    def _eng(self) -> Any:
        if self._engine is None:
            from rapidocr import RapidOCR

            logging.getLogger("RapidOCR").setLevel(logging.WARNING)
            engine: Any = RapidOCR()
            _no_spinning(engine._load_rec_model().session)
            self._engine = engine
        return self._engine

    def read_scored(self, img: np.ndarray, box: Box | None) -> tuple[str, float]:
        """Single-line recognition: the text and RapidOCR's score (0 when nothing was read)."""
        crop = _crop(img, box)
        if crop.size == 0:
            return "", 0.0
        result = self._eng()(_line_image(crop), use_det=False, use_cls=False)
        return _text_score(getattr(result, "txts", None) or (), getattr(result, "scores", None) or ())

    def read_texts_scored(self, img: np.ndarray, boxes: Sequence[Box]) -> list[tuple[str, float]]:
        """`read_scored` for every box, in order, with one recognition call per padded width."""
        ref = to_reference(img)
        return self.read_lines_scored([ref[y : y + h, x : x + w] for x, y, w, h in boxes])

    def read_lines_scored(self, crops: Sequence[np.ndarray]) -> list[tuple[str, float]]:
        """`read_scored` of each crop (one line of reference-frame pixels, e.g. a box's crop or several crops put side
        by side), in order, with one recognition call per padded width."""
        out: list[tuple[str, float]] = [("", 0.0)] * len(crops)
        live = [(i, c) for i, c in enumerate(crops) if c.size]
        if not live:
            return out
        eng = self._eng()
        # What RapidOCR.__call__ does for an ndarray with use_det/use_cls off: preprocess_img, then recognition.
        groups: dict[int, list[tuple[int, np.ndarray]]] = {}
        for i, c in live:
            line = eng.preprocess_img(_line_image(c))[0]
            groups.setdefault(_padded_width(line), []).append((i, line))
        for group in groups.values():
            result = eng.recognize_txt([line for _, line in group])
            for (i, _), txt, score in zip(group, result.txts, result.scores, strict=True):
                out[i] = _text_score((txt,), (score,))
        return out

    def read_texts(self, img: np.ndarray, boxes: Sequence[Box]) -> list[str]:
        """Single-line text of every box, in order, with one recognition call."""
        return [t for t, _ in self.read_texts_scored(img, boxes)]

    def read_number(
        self, img: np.ndarray, box: Box, lo: int, hi: int, field: str, min_score: float = MIN_NUMBER_SCORE
    ) -> Read[int]:
        """A number in a known box, or Unsure(field). Never a guess."""
        return number_from(*self.read_scored(img, box), lo, hi, field, min_score)

    def read_text(self, img: np.ndarray, box: Box | None = None, multiline: bool = False) -> str:
        crop = _crop(img, box)
        if crop.size == 0:
            return ""
        if multiline:
            # Flags must be explicit: RapidOCR keeps use_det/use_cls from the previous call.
            result = self._eng()(crop, use_det=True, use_cls=True, use_rec=True)
        else:
            result = self._eng()(_line_image(crop), use_det=False, use_cls=False)
        txts = getattr(result, "txts", None) or ()
        return " ".join(t.strip() for t in txts if t and t.strip())

    def read_int(self, img: np.ndarray, box: Box | None, lo: int, hi: int) -> int | None:
        return digits_in_range(self.read_text(img, box), lo, hi)
