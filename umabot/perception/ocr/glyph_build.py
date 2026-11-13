"""Cut a `glyphs.Font` from labelled dev frames: the '+' and digit variants, their layout and thresholds.

Input: samples of one font, each a crop with the '+' found at (`CROP_LEFT`, `CROP_TOP`) and its label ("+12").
Samples in one *group* render identically (same screen column, same '+' position: the same sub-pixel placement), so
the median over a group cleans out what differs between frames (the background behind the number).

1. Per group, the glyph shapes come from the white rim the game draws around every glyph: non-white pixels enclosed
   by white are glyph insides (fill and outline). Components left to right are the '+' and the digits; a digit's
   counter (the hole of 0, 6, 8, 9) is merged into the digit around it. A group whose shapes don't split into exactly
   one component per character is skipped.
2. A glyph's mask is its inside, the ring around it, and the white rim one pixel further out. The variant is the
   group median under that mask, cut to its bounding box.
3. Digits sit on a fixed pitch after the '+'. Each variant stores its offset from its slot, so any variant can be
   tried in any slot.
4. Variants: per character, the candidate (one per group) that scores >= COVER on the most samples, then the next one
   for the samples not yet covered, up to MAX_VARIANTS.
5. Thresholds from the dev samples themselves (font.toml records them with the scores they came from).

A boosted gain's sample is labelled "^+37" (the cutter tells it by its gold '+'): its group must split into the
chevron, the '+' and the digits, and the chevron is cut like the '+' (placed relative to the '+' hit). Its
`prefix_absent` is the highest chevron score before the gains that have none, plus the `absent` gap; the build fails
if that reaches the chevron's accept. A plain gain's shapes are split on a crop whose part beyond PLAIN_LEFT is
filled black, so they split as they did on the narrower crop used before chevrons.

Solid fonts (`build_solid_font`, turn-screen numbers on white panels): the samples are the field boxes; the glyphs
are the ink blobs inside (`glyphs.ink_parts`), one per char of the label, left to right; a glyph's mask is its ink plus
a one-pixel ring of the panel around it. Variants and thresholds as above (no empty slots: the blobs say where the
number ends). A light font (white text on a colour) is cut from `glyphs.light_text` crops, as it is read; a "whole"
font takes all the ink in a sample as one glyph whose char is the whole label (a word: the training banner's "Speed").

Golden frames never feed this: `dev_image` refuses them (plan Review Focus 5).
"""

from __future__ import annotations

import re
import statistics
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

import cv2
import numpy as np

from umabot.perception.dataset import Dataset
from umabot.perception.ocr.glyphs import (
    DIGITS,
    PLUS,
    PREFIX,
    Font,
    Glyph,
    best_at,
    char_at,
    find_plus,
    find_prefix,
    fits,
    ink_parts,
    part_scores,
    pixel_diff,
    read_plus_number,
    read_solid_number,
    residual_ink,
    slot_scores,
    union_box,
)
from umabot.perception.readers.base import Unsure

# The '+' hit sits at (CROP_LEFT, CROP_TOP) in a sample crop. A boosted gain's chevron ends ~6 px before the hit and
# is ~22 px wide with its rim (golden-c), so the crop reaches 36 px left of the hit.
CROP_LEFT, CROP_TOP, CROP_W, CROP_H = 36, 14, 128, 46
PLAIN_LEFT = 12  # a gain without a chevron reaches at most this far left of the hit: when its shapes are split, what
# lies further left (a performance row's icon, the column to the left) is filled with black, so it and whatever
# touches it join the crop's border (outside, as at the crop edge before chevrons widened it)
WHITE_MAX_S, WHITE_MIN_V = 70, 200  # the white rim (HSV)
MIN_PART_AREA, MIN_GLYPH_AREA, MIN_GLYPH_H = 6, 40, 10
COVER = 0.95  # a variant "covers" a sample it scores at least this on
MAX_VARIANTS = 4
SLACK, PLUS_SLACK, SOLID_SLACK = 1, 3, 1
# Threshold rules (each is checked on the dev samples and recorded in font.toml):
# Accept is not lowered below 0.90: a digit half blended with another one (alpha 0.5) still scores 0.85-0.88 as
# itself with a 0.12-0.16 lead and pixel differences of 17-21, so only the score separates it from a clean glyph.
# The cost (held-out check, cut from dev-a only and read on golden-b): true scores on placements dev-a never showed
# fell to 0.88-0.89 for the performance gains, which then read Unsure until those placements are cut too.
ACCEPT_BELOW_MIN = 0.05  # a char's accept = its lowest true score on dev minus this ...
ACCEPT_RANGE = (0.90, 0.90)  # ... kept within this range: never below 0.90 (above), so accept is 0.90
MARGIN_MAX = 0.12  # margin = min(this, the smallest true lead on dev minus MARGIN_BELOW_MIN)
MARGIN_BELOW_MIN = 0.03
ABSENT_ABOVE_MAX = 0.05  # absent = the highest score in an empty slot on dev plus this
DIFF_ABOVE_MAX = 2.0  # max_diff = the largest pixel difference of a true glyph on dev times this (held-out: 1.6x)
RESIDUAL_ABOVE_MAX = 20.0  # light fonts: residual = the most stray ink beside a true glyph on dev plus this (dev
# failure %: 80; a digit blended at 50 % over another one leaves >= 128)
DIFF_FLOOR = 12.0  # ... but never below this: glyphs that render identically on every dev frame (diff ~0) would
# otherwise refuse the next sub-pixel placement (a 4-digit skill point total shifts the centred digits)
SOLID_MARGIN = 3  # px kept around a solid sample's box, so glyphs at the box edge can still be slid over
_K3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))


def dev_image(ds: Dataset, fid: str) -> np.ndarray:
    """A frame to cut glyphs from. Only dev frames: a golden frame must never shape what is measured on it."""
    rec = next((r for r in ds.frames() if r.id == fid), None)
    if rec is None:
        raise KeyError(fid)
    if rec.split != "dev":
        raise ValueError(f"frame {fid} is {rec.split}: glyphs are cut from dev frames only")
    return ds.image(fid)


@dataclass(frozen=True)
class Sample:
    fid: str
    crop: np.ndarray  # CROP_H x CROP_W BGR, the '+' hit at (CROP_LEFT, CROP_TOP)
    text: str  # "+12"
    group: str  # samples that render identically (column and '+' position)
    part: tuple[int, int, int, int] | None = None  # solid fonts: the glyph's box in the crop when the sample says where
    # it is (the training banner: crop = the whole banner text, part = one word); None: the ink blobs of the inner box


def crop_at(img: np.ndarray, plus: tuple[int, int]) -> np.ndarray | None:
    """The sample crop around a '+' hit at `plus` (reference px), or None at the frame edge."""
    x, y = plus[0] - CROP_LEFT, plus[1] - CROP_TOP
    if x < 0 or y < 0 or x + CROP_W > img.shape[1] or y + CROP_H > img.shape[0]:
        return None
    return img[y : y + CROP_H, x : x + CROP_W].copy()


def _slot(text: str, k: int) -> int:
    """The slot of char `k` of a sample's text ("+12", "^+37"): digits 0, 1, ... after the '+'; the '+' and a chevron
    before it are negative (both placed relative to the '+' hit)."""
    return k - 1 - text.index(PLUS)


@dataclass
class _Cut:
    char: str
    slot: int  # digits 0, 1, ...; the '+' -1, a chevron -2
    image: np.ndarray
    mask: np.ndarray
    x: int  # top-left in crop coordinates
    y: int
    group: str
    fids: tuple[str, ...]
    covers: set[tuple[int, int]] = field(default_factory=set)  # (sample index, slot) it scores >= COVER on


def _insides(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    white = (hsv[..., 1] < WHITE_MAX_S) & (hsv[..., 2] > WHITE_MIN_V)
    free = (~white).astype(np.uint8)
    _, lab = cv2.connectedComponents(free, connectivity=4)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    return (free > 0) & ~np.isin(lab, border), white


def _footprint(inside: np.ndarray, white: np.ndarray) -> np.ndarray:
    r1 = cv2.dilate(inside.astype(np.uint8), _K3).astype(bool)
    r2 = cv2.dilate(r1.astype(np.uint8), _K3).astype(bool)
    out: np.ndarray = r1 | (r2 & white)
    return out


@dataclass
class _Part:
    x0: int
    x1: int
    ids: list[int]


def _parts(med: np.ndarray, n: int) -> tuple[list[np.ndarray], np.ndarray] | None:
    """`n` glyph insides, left to right, or None when the shapes don't split that way."""
    inside, white = _insides(med)
    count, lab, stats, _ = cv2.connectedComponentsWithStats(inside.astype(np.uint8), connectivity=8)
    parts = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= MIN_PART_AREA]
    glyphs: list[_Part] = []
    for i in sorted(parts, key=lambda i: -int(stats[i, cv2.CC_STAT_AREA])):
        x0, x1 = int(stats[i, 0]), int(stats[i, 0] + stats[i, 2])
        host = next((g for g in glyphs if g.x0 - 1 <= x0 and x1 <= g.x1 + 1), None)
        if host is not None:
            host.ids.append(i)  # a counter inside its digit, or a speck on it
        elif stats[i, cv2.CC_STAT_AREA] >= MIN_GLYPH_AREA and stats[i, cv2.CC_STAT_HEIGHT] >= MIN_GLYPH_H:
            glyphs.append(_Part(x0, x1, [i]))
    if len(glyphs) != n:
        return None
    glyphs.sort(key=lambda g: g.x0)
    return [np.isin(lab, g.ids) for g in glyphs], white


def _cuts(samples: Sequence[Sample]) -> tuple[list[_Cut], list[str]]:
    by_group: dict[str, list[Sample]] = defaultdict(list)
    for s in samples:
        by_group[s.group].append(s)
    cuts: list[_Cut] = []
    skipped: list[str] = []
    for group, members in sorted(by_group.items()):
        texts = {m.text for m in members}
        if len(texts) != 1:
            raise ValueError(f"group {group} mixes labels {sorted(texts)}")
        text = texts.pop()
        med = np.median(np.stack([m.crop for m in members]).astype(np.float32), axis=0).astype(np.uint8)
        shapes = med
        if not text.startswith(PREFIX):
            shapes = med.copy()
            shapes[:, : CROP_LEFT - PLAIN_LEFT] = 0
        split = _parts(shapes, len(text))
        if split is None:
            skipped.append(f"{group} {text} ({len(members)} samples)")
            continue
        insides, white = split
        for k, (ch, own) in enumerate(zip(text, insides, strict=True)):
            others = np.logical_or.reduce([o for j, o in enumerate(insides) if j != k])
            foot = _footprint(own, white) & ~others
            ys, xs = np.nonzero(foot)
            y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
            cuts.append(
                _Cut(
                    char=ch,
                    slot=_slot(text, k),
                    image=med[y0:y1, x0:x1].copy(),
                    mask=foot[y0:y1, x0:x1].astype(np.uint8),
                    x=x0,
                    y=y0,
                    group=group,
                    fids=tuple(m.fid for m in members),
                )
            )
    return cuts, skipped


def _layout(cuts: Sequence[_Cut]) -> tuple[int, int]:
    """(first, pitch): where digit slot 0 starts after the '+' hit, and the step between slots."""
    by_group: dict[str, dict[int, _Cut]] = defaultdict(dict)
    for c in cuts:
        by_group[c.group][c.slot] = c
    same = [g[1].x - g[0].x for g in by_group.values() if 1 in g and g[0].char == g[1].char]
    pairs = [g[1].x - g[0].x for g in by_group.values() if 1 in g]
    pitch = round(statistics.median(same or pairs))
    first = round(statistics.median(c.x - CROP_LEFT for c in cuts if c.slot == 0))
    return first, pitch


def _glyph(c: _Cut, first: int, pitch: int, dx: int | None = None) -> Glyph:
    if c.slot < 0:
        ox, oy = CROP_LEFT, CROP_TOP
    else:
        ox, oy = CROP_LEFT + first + pitch * c.slot, CROP_TOP
    return Glyph(c.char, c.image, c.mask, c.x - ox if dx is None else dx, c.y - oy, c.fids)


def build_font(name: str, samples: Sequence[Sample], max_digits: int) -> tuple[Font, dict[str, object]]:
    """The font and a report (thresholds, the dev scores they came from, skipped groups, misreads)."""
    cuts, skipped = _cuts(samples)
    first, pitch = _layout(cuts)
    chars = sorted({c.char for c in cuts})
    missing = [c for c in (PLUS, *DIGITS) if c not in chars]
    # Every candidate as a one-variant font, scored on every sample position of its char.
    occurrences: dict[str, list[tuple[int, int]]] = defaultdict(list)  # char -> (sample index, slot)
    for i, s in enumerate(samples):
        for k, ch in enumerate(s.text):
            occurrences[ch].append((i, _slot(s.text, k)))
    variants: dict[str, list[Glyph]] = {}
    for ch in chars:
        cands = [c for c in cuts if c.char == ch]
        for c in cands:
            g = _glyph(c, first, pitch)
            for i, slot in occurrences[ch]:
                ox = CROP_LEFT + (0 if slot < 0 else first + pitch * slot)
                sc = best_at(samples[i].crop, g, ox + g.dx, CROP_TOP + g.dy, PLUS_SLACK if slot < 0 else SLACK)
                if sc.score >= COVER:
                    c.covers.add((i, slot))
        variants[ch] = [_glyph(c, first, pitch) for c in _choose(cands)]
    font = Font(
        name=name,
        glyphs={c: tuple(v) for c, v in variants.items()},
        pitch=pitch,
        first=first,
        slack=SLACK,
        plus_slack=PLUS_SLACK,
        accept=dict.fromkeys(variants, 0.0),
        margin=0.0,
        absent=0.0,
        max_diff=255.0,
        max_digits=max_digits,
    )
    font, report = _thresholds(font, samples)
    report.update(skipped=skipped, missing=missing, first=first, pitch=pitch)
    return font, report


def _choose(cands: Sequence[_Cut], most: int = MAX_VARIANTS) -> list[_Cut]:
    """Greedy cover: the candidate covering the most samples, then the most of those left, up to `most`."""
    chosen: list[_Cut] = []
    left: set[tuple[int, int]] = set().union(*(c.covers for c in cands))
    while left and len(chosen) < most:
        best = max(cands, key=lambda c: len(c.covers & left))
        if not best.covers & left:
            break
        chosen.append(best)
        left -= best.covers
    return chosen or [max(cands, key=lambda c: len(c.fids))]


def _thresholds(font: Font, samples: Sequence[Sample]) -> tuple[Font, dict[str, object]]:
    """Accept, margin and absent from the true and empty-slot scores on the dev samples; for a font with a chevron,
    prefix_absent from the chevron's scores before the gains that have none."""
    true: dict[str, list[float]] = defaultdict(list)
    diffs: list[float] = []
    leads: list[float] = []
    empty: list[float] = []
    no_chevron: list[float] = []
    near = (CROP_LEFT, CROP_TOP)
    for s in samples:
        p = find_plus(s.crop, font, near)
        true[PLUS].append(p.score)
        diffs.append(pixel_diff(s.crop, p))
        plus = (p.x - p.glyph.dx, p.y - p.glyph.dy)
        if (c := find_prefix(s.crop, font, plus)) is not None:
            if s.text.startswith(PREFIX):
                true[PREFIX].append(c.score)
                diffs.append(pixel_diff(s.crop, c))
            else:
                no_chevron.append(c.score)
        digits = s.text[s.text.index(PLUS) + 1 :]
        for k in range(len(digits) + 1):
            if k > font.max_digits:
                break
            ranked = slot_scores(s.crop, font, plus, k)
            if k == len(digits):
                empty.append(ranked[0].score)
                continue
            mine = next(r for r in ranked if r.char == digits[k])
            rival = next(r for r in ranked if r.char != digits[k])
            true[digits[k]].append(mine.score)
            diffs.append(pixel_diff(s.crop, mine))
            leads.append(mine.score - rival.score)
    lo, hi = ACCEPT_RANGE
    accept = {c: round(min(hi, max(lo, min(v) - ACCEPT_BELOW_MIN)), 3) for c, v in true.items()}
    margin = round(min(MARGIN_MAX, min(leads) - MARGIN_BELOW_MIN), 3)
    absent = round(max(empty) + ABSENT_ABOVE_MAX, 3)
    max_diff = round(max(DIFF_FLOOR, max(diffs) * DIFF_ABOVE_MAX), 1)
    prefix_absent = round(max(no_chevron) + ABSENT_ABOVE_MAX, 3) if no_chevron else 0.0
    if PREFIX in font.glyphs and prefix_absent >= accept.get(PREFIX, 0.0):
        raise ValueError(f"{font.name}: a chevron scores {max(no_chevron):.3f} where dev shows none: can't tell")
    font = replace(font, accept=accept, margin=margin, absent=absent, max_diff=max_diff, prefix_absent=prefix_absent)
    misreads = []
    for s in samples:
        try:
            r = read_plus_number(s.crop, font, near, "sample")
            got = (PREFIX if r.prefix else "") + r.text
        except Unsure as e:
            got = f"unsure ({e})"
        if got != s.text:
            misreads.append(f"{s.fid} {s.group} {s.text}: {got}")
    report: dict[str, object] = {
        "samples": len(samples),
        "true_min": {c: round(min(v), 3) for c, v in sorted(true.items())},
        "lead_min": round(min(leads), 3),
        "empty_max": round(max(empty), 3),
        "diff_max": round(max(diffs), 1),
        "misreads": misreads,
        "chevron_absent_max": round(max(no_chevron), 3) if no_chevron else "-",
    }
    return font, report


def _sample_parts(
    crop: np.ndarray, ink: int, whole: bool, part: tuple[int, int, int, int] | None = None
) -> list[tuple[int, int, int, int]]:
    """The glyph boxes of a sample crop: `part` when given, else its ink blobs, or (whole) one box around all of them.
    Empty if a glyph is cut by the box."""
    if part is not None:
        return [part]
    try:
        parts = ink_parts(crop, _inner(crop), ink)
    except ValueError:
        return []
    return [union_box(parts)] if whole and parts else parts


def build_solid_font(
    name: str,
    samples: Sequence[Sample],
    ink: int,
    max_chars: int,
    light: bool = False,
    whole: bool = False,
    max_variants: int = MAX_VARIANTS,
    flat: bool | None = None,
    fit: bool = False,
) -> tuple[Font, dict[str, object]]:
    """A solid font from field-box samples (crop = the box plus SOLID_MARGIN on every side, text = its label; for a
    light font, `light_text` of that). `whole`: each sample is one glyph, its char the whole label. `flat`: the glyphs
    sit on a flat background, so the font gets a residual check (default: light fonts do). `fit`: only chars whose ink
    fits a blob's size compete for it (`Font.fit`; leads and margin are measured so). Report as `build_font`'s."""

    def chars(text: str) -> list[str]:
        return [text] if whole else list(text)

    by_group: dict[str, list[Sample]] = defaultdict(list)
    for smp in samples:
        by_group[smp.group].append(smp)
    cuts: list[_Cut] = []
    skipped: list[str] = []
    for group, members in sorted(by_group.items()):
        text = members[0].text
        med = np.median(np.stack([m.crop for m in members]).astype(np.float32), axis=0).astype(np.uint8)
        h, w = med.shape[:2]
        if len({m.part for m in members}) != 1:
            skipped.append(f"{group} ({len(members)} samples, glyph boxes differ)")
            continue
        parts = _sample_parts(med, ink, whole, members[0].part)
        if len(parts) != len(chars(text)):
            skipped.append(f"{group} ({len(members)} samples, {len(parts)} blobs)")
            continue
        inked = ((255 - med.min(axis=2).astype(np.int16)) > ink).astype(np.uint8)
        _, lab = cv2.connectedComponents(inked, connectivity=8)
        for ch, (x, y, pw, ph) in zip(chars(text), parts, strict=True):
            ids = np.unique(lab[y : y + ph, x : x + pw])
            own = np.zeros_like(inked, bool)
            for i in ids[ids > 0]:
                comp = lab == i
                ys, xs = np.nonzero(comp)
                if xs.min() >= x and xs.max() < x + pw and ys.min() >= y and ys.max() < y + ph:
                    own |= comp
            others = (inked > 0) & ~own
            x0, y0, x1, y1 = max(0, x - 1), max(0, y - 1), min(w, x + pw + 1), min(h, y + ph + 1)
            foot = cv2.dilate(own.astype(np.uint8), _K3).astype(bool) & ~others
            cuts.append(
                _Cut(
                    char=ch,
                    slot=0,
                    image=med[y0:y1, x0:x1].copy(),
                    mask=foot[y0:y1, x0:x1].astype(np.uint8),
                    x=x0 - x,  # offset from the blob's top-left
                    y=y0 - y,
                    group=group,
                    fids=tuple(m.fid for m in members),
                )
            )
    occurrences: dict[str, list[tuple[int, int, tuple[int, int, int, int]]]] = defaultdict(list)
    for i, smp in enumerate(samples):
        parts = _sample_parts(smp.crop, ink, whole, smp.part)
        if len(parts) == len(chars(smp.text)):
            for k, (ch, part) in enumerate(zip(chars(smp.text), parts, strict=True)):
                occurrences[ch].append((i, k, part))
    variants: dict[str, list[Glyph]] = {}
    for ch in sorted({c.char for c in cuts}):
        cands = [c for c in cuts if c.char == ch]
        for c in cands:
            g = Glyph(c.char, c.image, c.mask, c.x, c.y, c.fids)
            for i, k, (px, py, _, _) in occurrences[ch]:
                if best_at(samples[i].crop, g, px + g.dx, py + g.dy, SOLID_SLACK).score >= COVER:
                    c.covers.add((i, k))
        variants[ch] = [Glyph(c.char, c.image, c.mask, c.x, c.y, c.fids) for c in _choose(cands, max_variants)]
    font = Font(
        name=name,
        glyphs={c: tuple(v) for c, v in variants.items()},
        pitch=0,
        first=0,
        slack=SOLID_SLACK,
        plus_slack=0,
        accept=dict.fromkeys(variants, 0.0),
        margin=0.0,
        absent=0.0,
        max_diff=255.0,
        max_digits=max_chars,
        kind="solid",
        ink=ink,
        fit=fit,
    )
    true: dict[str, list[float]] = defaultdict(list)
    diffs: list[float] = []
    leads: list[float] = []
    residuals: list[float] = []
    every = replace(font, fit=False)  # the true char's score even where its ink would not fit the blob
    for ch, occ in occurrences.items():
        for i, _, part in occ:
            ranked = part_scores(samples[i].crop, every, part)
            if fit:  # as char_at reads a `fit` font: only chars whose ink fits the blob compete
                ranked = [r for r in ranked if r.char == ch or fits(r.glyph, part, ink)]
            mine = next(r for r in ranked if r.char == ch)
            rival = next((r for r in ranked if r.char != ch), None)  # a one-char font has none (char_at: -1)
            true[ch].append(mine.score)
            diffs.append(pixel_diff(samples[i].crop, mine))
            residuals.append(residual_ink(samples[i].crop, mine))
            leads.append(mine.score - (rival.score if rival is not None else -1.0))
    lo, hi = ACCEPT_RANGE
    checked = light if flat is None else flat
    font = replace(
        font,
        accept={c: round(min(hi, max(lo, min(v) - ACCEPT_BELOW_MIN)), 3) for c, v in true.items()},
        margin=round(min(MARGIN_MAX, min(leads) - MARGIN_BELOW_MIN), 3),
        max_diff=round(max(DIFF_FLOOR, max(diffs) * DIFF_ABOVE_MAX), 1),
        residual=round(min(255.0, max(residuals) + RESIDUAL_ABOVE_MAX), 1) if checked else 255.0,
    )
    misreads = []
    for smp in samples:  # read as the reader will (the crops are already light_text for a light font)
        try:
            if smp.part is not None or whole:
                parts = _sample_parts(smp.crop, ink, whole, smp.part)
                if not parts:
                    raise Unsure("sample", "a glyph cut by the box")
                got = char_at(smp.crop, font, parts[0], "sample", "glyph")[0].char
            else:
                got = read_solid_number(smp.crop, font, _inner(smp.crop), "sample").text
        except Unsure as e:
            got = f"unsure ({e})"
        if got != smp.text:
            misreads.append(f"{smp.fid} {smp.group}: {got}")
    report: dict[str, object] = {
        "samples": len(samples),
        "true_min": {c: round(min(v), 3) for c, v in sorted(true.items())},
        "lead_min": round(min(leads), 3),
        "empty_max": "-",
        "diff_max": round(max(diffs), 1),
        "misreads": misreads,
        "skipped": skipped,
        "missing": [] if whole else [c for c in DIGITS if c not in variants],
        "residual_max": round(max(residuals), 1),
    }
    return replace(font, light=light), report


def _inner(crop: np.ndarray) -> tuple[int, int, int, int]:
    h, w = crop.shape[:2]
    m = SOLID_MARGIN
    return m, m, w - 2 * m, h - 2 * m


def write_font(font: Font, directory: Path, report: dict[str, object], note: str) -> None:
    """Glyph PNGs (BGRA, alpha = mask) and font.toml with layout, thresholds and every variant's source frames."""
    directory.mkdir(parents=True, exist_ok=True)
    for old in directory.glob("*.png"):
        old.unlink()
    if font.kind == "solid":
        layout = [
            f"ink = {font.ink}  # a pixel is ink when 255 minus its darkest channel is above this",
            f"slack = {font.slack}  # px searched around each blob's top-left",
            f"max_digits = {font.max_digits}  # chars, '/' included",
        ]
        if font.light:
            layout.append("light = true  # white text on a colour: read and cut on glyphs.light_text")
        if font.fit:
            layout.append("fit = true  # only chars whose ink fits a blob's size compete for it")
    else:
        layout = [
            f"first = {font.first}  # px from the '+' hit to the first digit slot",
            f"pitch = {font.pitch}  # px between digit slots (tabular figures)",
            f"slack = {font.slack}  # px searched around each expected glyph position",
            f"plus_slack = {font.plus_slack}",
            f"max_digits = {font.max_digits}",
        ]
    lines = [
        f"# {note}",
        f'name = "{font.name}"',
        f'kind = "{font.kind}"',
        "",
        "[layout]",
        *layout,
        "",
        "[thresholds]",
        f"# from {report['samples']} dev samples: lowest true score per char {report['true_min']},",
        f"# smallest lead of a true digit over the runner-up {report['lead_min']},",
        f"# highest best score in an empty slot {report['empty_max']},",
        f"# largest pixel difference of a true glyph {report['diff_max']}",
        f"margin = {font.margin}",
        f"absent = {font.absent}",
        f"max_diff = {font.max_diff}",
        *(
            [
                f"prefix_absent = {font.prefix_absent}  # highest chevron score before a gain with none on dev"
                f" {report['chevron_absent_max']}, plus {ABSENT_ABOVE_MAX}"
            ]
            if PREFIX in font.glyphs
            else []
        ),
        *(
            [
                f"residual = {font.residual}  # most stray ink beside a true glyph on dev"
                f" {report['residual_max']}, plus {RESIDUAL_ABOVE_MAX:.0f}"
            ]
            if font.residual < 255
            else []
        ),
        "accept = { " + ", ".join(f'"{c}" = {v}' for c, v in sorted(font.accept.items())) + " }",
    ]
    known = (PREFIX, PLUS, *DIGITS, "/", "%")
    for ch in (*known, *sorted(c for c in font.glyphs if c not in known)):
        for i, g in enumerate(font.glyphs.get(ch, ())):
            stem = {PREFIX: "chevron", PLUS: "plus", "/": "slash", "%": "percent", "?": "question"}.get(ch, ch)
            fname = f"{re.sub(r'[^A-Za-z0-9]+', '_', stem).strip('_')}_{i}.png"  # "turn(s)" -> turn_s_0.png
            rgba = np.dstack([g.image, g.mask * 255]).astype(np.uint8)
            cv2.imwrite(str(directory / fname), rgba)
            sources = ", ".join(f'"{s}"' for s in g.sources)
            lines += [
                "",
                "[[glyph]]",
                f'char = "{ch}"',
                f'file = "{fname}"',
                f"dx = {g.dx}",
                f"dy = {g.dy}",
                f"sources = [{sources}]",
            ]
    (directory / "font.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
