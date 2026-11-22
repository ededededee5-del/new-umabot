"""Digit-glyph matcher (ADR 0007): reads numbers drawn in one fixed game font by masked template matching.

Two kinds of font:

- "plus": the orange outlined "+N" of the training screen (`read_plus_number`), described below.
- "solid": dark digits on a white panel (the turn screen's stats, caps "/1624", skill points, performance points;
  `read_solid_number`). The glyphs are found as ink blobs inside a known box (ink: 255 minus the darkest channel above
  `ink`); each blob is scored against every char like a slot below. A tall blob touching the box edge is a glyph cut
  by the box: Unsure. Thin edge blobs (a panel border, the rank icon's edge) are ignored.

A "plus" font (assets/glyphs/<font>/) is a '+' and the digits 0-9, each with one or more variants cut from dev frames by
`glyph_build` (sub-pixel placement differs between screen columns, so one glyph can render in a few ways). Each
variant is the glyph's pixels plus a mask: its fill, outline and white rim. Background never counts, so a glyph scores
the same over grass, sky or a uniform.

Layout: the digits sit on a fixed pitch after the '+' (the game uses tabular figures). A read finds the '+' near
where the caller expects it, then fills slots left to right. In each slot every digit is scored (best variant, best
position within `slack` pixels of where that glyph sits in a slot); the best digit is taken only when

- its score is at least its own `accept` threshold,
- it leads the runner-up digit by at least `margin`, and
- its pixels are close to the variant's: mean absolute difference under the mask at most `max_diff` (the score is a
  normalised correlation, blind to a glyph faded, dimmed or tinted as a whole).

A "light" solid font (`light = true` in font.toml: the failure percent in its bubble, the training banner) is white text
on a flat colour. It is read, and was cut, on `light_text` of the box and a margin: dark ink on white whatever the
colour behind (a blue or an orange bubble, a green or a blue banner), so one set of glyphs and thresholds serves all.

The '+' must pass `accept` and `max_diff` too. A slot whose best score is below `absent` is empty and ends the
number. Anything else (a weak best, a close runner-up, a score between `absent` and `accept`, a faded glyph, no digit
at all, too many digits, a leading zero) raises Unsure. Thresholds come from the dev frames the glyphs were cut from
(font.toml in each font's folder records them and the scores they came from).

A boosted gain (golden-c) is drawn in gold behind a chevron ("︽+37"). A "plus" font cut from such gains has a
chevron glyph (char `PREFIX`, placed relative to the '+' like the '+' itself) and gold variants of the '+' and the
digits it has seen. The chevron is part of the number: it is there when it passes `accept` and `max_diff`, absent when
it scores below `prefix_absent` (the most a chevron scored where dev shows none, plus a gap), and anything between is
Unsure. `GlyphRead.left` is where the number starts (the chevron when there is one), so a caller can check that the
whole number is centred where it should be.
"""

from __future__ import annotations

import functools
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from umabot.perception.readers.base import Unsure

DIGITS = "0123456789"
PLUS = "+"
PREFIX = "^"  # the chevron drawn before a boosted gain (module docstring)
GLYPHS_DIR = Path(__file__).resolve().parents[3] / "assets" / "glyphs"  # the shipped fonts


@dataclass(frozen=True)
class Glyph:
    char: str
    image: np.ndarray  # BGR uint8
    mask: np.ndarray  # uint8, 1 where the pixel belongs to the glyph
    dx: int  # top-left relative to the slot origin ('+': relative to the expected '+' position)
    dy: int
    sources: tuple[str, ...]  # dev frame ids the variant was cut from

    @functools.cached_property
    def _kernels(self) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, int]:
        """For the masked score: the template centred per channel on the mask and zero off it (h, w, 3), the mask
        as 3 channels and as 1 (float32), the centred template's norm, and the mask's pixel count."""
        on = self.mask.astype(bool)
        img = self.image.astype(np.float32)
        centred = np.where(on[..., None], img - img[on].mean(axis=0), 0.0).astype(np.float32)
        m1 = on.astype(np.float32)
        return centred, np.dstack([m1, m1, m1]), m1, float(np.sqrt((centred * centred).sum())), int(on.sum())


@dataclass(frozen=True)
class _Bank:
    """Several glyph variants zero-padded into one box (relative to a slot origin), so a slot scores all of them with
    one gather and two matrix products instead of a few correlations per variant."""

    glyphs: tuple[Glyph, ...]
    x0: int  # the box, relative to the slot origin
    y0: int
    h: int
    w: int
    tm: np.ndarray  # (3U, 4V): per variant, its pixels centred per channel on its mask (zero elsewhere), then three
    # columns that are 1 on one channel of its mask (channel-first flattening of the box)
    mpix: np.ndarray  # (3U, V) 1 on the variant's mask, every channel
    n: np.ndarray  # (V,) mask pixels
    t_norm: np.ndarray  # (V,)


def _bank(glyphs: tuple[Glyph, ...]) -> _Bank:
    x0 = min(g.dx for g in glyphs)
    y0 = min(g.dy for g in glyphs)
    w = max(g.dx + g.mask.shape[1] for g in glyphs) - x0
    h = max(g.dy + g.mask.shape[0] for g in glyphs) - y0
    v, u = len(glyphs), h * w
    t = np.zeros((v, 3, h, w), np.float32)
    m = np.zeros((v, 3, 3, h, w), np.float32)
    for i, g in enumerate(glyphs):
        centred, _, m1, _, _ = g._kernels
        gh, gw = g.mask.shape
        ys, xs = g.dy - y0, g.dx - x0
        t[i, :, ys : ys + gh, xs : xs + gw] = centred.transpose(2, 0, 1)
        for c in range(3):
            m[i, c, c, ys : ys + gh, xs : xs + gw] = m1
    tf = t.reshape(v, 3 * u)
    return _Bank(
        glyphs=glyphs,
        x0=x0,
        y0=y0,
        h=h,
        w=w,
        tm=np.ascontiguousarray(np.vstack([tf, m.reshape(3 * v, 3 * u)]).T),
        mpix=np.ascontiguousarray(m.sum(axis=1).reshape(v, 3 * u).T),
        n=np.array([g.mask.sum() for g in glyphs], np.float32),
        t_norm=np.sqrt((tf * tf).sum(axis=1)),
    )


def bank_scores(img: np.ndarray, bank: _Bank, ox: int, oy: int, slack: int) -> list[SlotScore]:
    """`best_at` for every variant in `bank` at slot origin (ox, oy), from one gather of the slot's pixels."""
    x, y = ox + bank.x0 - slack, oy + bank.y0 - slack
    side = 2 * slack + 1
    if x < 0 or y < 0 or x + bank.w + side - 1 > img.shape[1] or y + bank.h + side - 1 > img.shape[0]:
        return [SlotScore(g, -1.0, ox + g.dx, oy + g.dy) for g in bank.glyphs]
    region = img[y : y + bank.h + side - 1, x : x + bank.w + side - 1].transpose(2, 0, 1).astype(np.float32)
    windows = np.lib.stride_tricks.sliding_window_view(region, (bank.h, bank.w), axis=(1, 2))  # (3, sy, sx, h, w)
    p = windows.transpose(1, 2, 0, 3, 4).reshape(side * side, -1)  # (K, 3U)
    v = len(bank.glyphs)
    both = p @ bank.tm  # the variants are centred, so the patches needn't be
    num, s1 = both[:, :v], both[:, v:].reshape(len(p), v, 3)
    s2 = (p * p) @ bank.mpix
    den = np.sqrt(np.maximum(s2 - (s1 * s1).sum(axis=2) / bank.n, 0.0)) * bank.t_norm
    r = np.where(den > 1e-3, num / np.maximum(den, 1e-3), -1.0)  # a flat patch has no correlation
    k = r.argmax(axis=0)
    return [
        SlotScore(g, float(r[k[i], i]), ox + g.dx + int(k[i]) % side - slack, oy + g.dy + int(k[i]) // side - slack)
        for i, g in enumerate(bank.glyphs)
    ]


@dataclass(frozen=True)
class Font:
    name: str
    glyphs: Mapping[str, tuple[Glyph, ...]]  # char -> variants
    pitch: int  # px from one digit slot to the next
    first: int  # px from the '+' position to the first slot
    slack: int  # px searched around each expected position (x and y)
    plus_slack: int  # px searched around the expected '+' position
    accept: Mapping[str, float]  # minimum score per char
    margin: float  # minimum lead of the best digit over the runner-up in a slot
    absent: float  # a slot whose best digit scores below this is empty
    max_diff: float  # largest mean absolute pixel difference (0-255) under the mask of an accepted glyph
    max_digits: int
    kind: str = "plus"  # "plus" or "solid" (module docstring)
    ink: int = 0  # solid: a pixel is ink when 255 minus its darkest channel is above this
    light: bool = False  # solid: white text on a colour, read on `light_text` (module docstring)
    residual: float = 255.0  # solid: most ink (255 minus the darkest channel) allowed in an accepted glyph's box off
    # its mask; 255 = no check. Light fonts set it: their glyphs sit on a flat colour, so stray ink beside a glyph
    # (another digit half blended in, a sparkle) refuses it even when the glyph itself still matches
    prefix_absent: float = 0.0  # plus fonts with a chevron: a chevron scoring below this is not there
    fit: bool = False  # solid: only chars whose ink fits the blob's size compete (whole words of many lengths: "Jun"
    # matches the start of "Junior" at 0.97, but a 39 px blob can't be a 25 px word, so it is no runner-up)

    @functools.cached_property
    def digit_bank(self) -> _Bank:
        return _bank(tuple(g for c in DIGITS for g in self.glyphs.get(c, ())))

    @functools.cached_property
    def char_bank(self) -> _Bank:
        return _bank(tuple(g for v in self.glyphs.values() for g in v))

    @functools.cached_property
    def _fit_banks(self) -> dict[tuple[int, int], _Bank | None]:
        return {}

    def fit_bank(self, w: int, h: int) -> _Bank | None:
        """The variants whose own ink fits a w x h blob (`fits`), packed like `char_bank`; None when none does. A
        `fit` font scores only these on a blob: a whole-word font then scores a few words, not all of them."""
        if (w, h) not in self._fit_banks:
            near = tuple(g for v in self.glyphs.values() for g in v if fits(g, (0, 0, w, h), self.ink))
            self._fit_banks[(w, h)] = _bank(near) if near else None
        return self._fit_banks[(w, h)]


@dataclass(frozen=True)
class SlotScore:
    glyph: Glyph  # the variant that scored best
    score: float
    x: int  # where it matched (reference px, top-left)
    y: int

    @property
    def char(self) -> str:
        return self.glyph.char

    @property
    def right(self) -> int:
        return self.x + int(self.glyph.mask.shape[1])


@dataclass(frozen=True)
class GlyphRead:
    value: int
    text: str  # "+12"
    score: float  # lowest accepted glyph score
    margin: float  # smallest lead of a digit over its runner-up
    plus: tuple[int, int]  # where the '+' sits (reference px: the point its variants' dx/dy are measured from)
    right: int  # x just past the last digit's box
    left: int  # where the number starts, on the same footing as `plus[0]`: there, or further left by the chevron
    prefix: bool = False  # a chevron before the '+' (a boosted gain)
    # a digit passed its accept score but not the margin over its runner-up (read_plus_number's `ambiguous_ok`): the
    # caller must confirm the value another way (the training reader: OCR must read the same number)
    ambiguous: bool = False


def load_font(directory: Path) -> Font:
    """A font from `<directory>/font.toml` and its glyph PNGs (BGRA: alpha is the mask)."""
    meta = tomllib.loads((directory / "font.toml").read_text(encoding="utf-8"))
    glyphs: dict[str, list[Glyph]] = {}
    for g in meta["glyph"]:
        rgba = cv2.imread(str(directory / g["file"]), cv2.IMREAD_UNCHANGED)
        if rgba is None or rgba.ndim != 3 or rgba.shape[2] != 4:
            raise FileNotFoundError(directory / g["file"])
        glyphs.setdefault(g["char"], []).append(
            Glyph(
                char=g["char"],
                image=np.ascontiguousarray(rgba[..., :3]),
                mask=(rgba[..., 3] > 127).astype(np.uint8),
                dx=int(g["dx"]),
                dy=int(g["dy"]),
                sources=tuple(g["sources"]),
            )
        )
    lay = meta["layout"]
    th = meta["thresholds"]
    return Font(
        name=meta["name"],
        glyphs={c: tuple(v) for c, v in glyphs.items()},
        pitch=int(lay.get("pitch", 0)),
        first=int(lay.get("first", 0)),
        slack=int(lay["slack"]),
        plus_slack=int(lay.get("plus_slack", 0)),
        accept={c: float(v) for c, v in th["accept"].items()},
        margin=float(th["margin"]),
        absent=float(th.get("absent", 0.0)),
        max_diff=float(th["max_diff"]),
        max_digits=int(lay["max_digits"]),
        kind=str(meta.get("kind", "plus")),
        ink=int(lay.get("ink", 0)),
        light=bool(lay.get("light", False)),
        residual=float(th.get("residual", 255.0)),
        prefix_absent=float(th.get("prefix_absent", 0.0)),
        fit=bool(lay.get("fit", False)),
    )


@functools.cache
def shipped_font(name: str) -> Font:
    """A font from assets/glyphs, loaded once."""
    return load_font(GLYPHS_DIR / name)


def best_at(img: np.ndarray, glyph: Glyph, x: int, y: int, slack: int) -> SlotScore:
    """Best masked score of `glyph` with its top-left within `slack` px of (x, y). -1 when it doesn't fit.

    The score is OpenCV's TM_CCOEFF_NORMED with a mask (per-channel means over the mask, summed over channels; equal
    to the masked cv2.matchTemplate within 1e-5): 1 for the same pixels, blind to the background around the glyph.
    It is built from unmasked TM_CCORR sums (the template is centred and zero off the mask, so the patch needn't be;
    the patch's spread comes from its masked sums and sum of squares), since the masked matchTemplate path costs
    ~0.7 ms a call on this laptop. `bank_scores` does the same for many variants at once.
    """
    h, w = glyph.mask.shape
    x0, y0 = x - slack, y - slack
    if x0 < 0 or y0 < 0 or x0 + w + 2 * slack > img.shape[1] or y0 + h + 2 * slack > img.shape[0]:
        return SlotScore(glyph, -1.0, x, y)
    centred, m3, m1, t_norm, n = glyph._kernels
    region = img[y0 : y0 + h + 2 * slack, x0 : x0 + w + 2 * slack].astype(np.float32)
    num = cv2.matchTemplate(region, centred, cv2.TM_CCORR)
    sq: np.ndarray = cv2.matchTemplate(region * region, m3, cv2.TM_CCORR).astype(np.float64)
    for c in range(3):
        s1 = cv2.matchTemplate(np.ascontiguousarray(region[..., c]), m1, cv2.TM_CCORR)
        sq = sq - s1 * s1 / n
    den = np.sqrt(np.maximum(sq, 0.0)) * t_norm
    r = np.where(den > 1e-3, num / np.maximum(den, 1e-3), -1.0)  # a flat patch has no correlation
    _, best, _, (bx, by) = cv2.minMaxLoc(r)
    return SlotScore(glyph, float(best), x0 + bx, y0 + by)


def _best_variant(img: np.ndarray, variants: tuple[Glyph, ...], ox: int, oy: int, slack: int) -> SlotScore:
    return max((best_at(img, g, ox + g.dx, oy + g.dy, slack) for g in variants), key=lambda s: s.score)


def slot_scores(img: np.ndarray, font: Font, plus: tuple[int, int], slot: int) -> list[SlotScore]:
    """Every digit's best score in digit slot `slot` (0-based) after a '+' at `plus`, best first."""
    ox, oy = plus[0] + font.first + font.pitch * slot, plus[1]
    best: dict[str, SlotScore] = {}
    for sc in bank_scores(img, font.digit_bank, ox, oy, font.slack):
        if sc.char not in best or sc.score > best[sc.char].score:
            best[sc.char] = sc
    return sorted(best.values(), key=lambda s: -s.score)


def find_plus(img: np.ndarray, font: Font, near: tuple[int, int]) -> SlotScore:
    return _best_variant(img, font.glyphs[PLUS], near[0], near[1], font.plus_slack)


def find_prefix(img: np.ndarray, font: Font, plus: tuple[int, int]) -> SlotScore | None:
    """The best chevron variant before a '+' at `plus` (where its variants' dx/dy are measured from); None when the
    font has no chevron."""
    variants = font.glyphs.get(PREFIX)
    return None if not variants else _best_variant(img, variants, plus[0], plus[1], font.slack)


def _prefix(img: np.ndarray, font: Font, plus: tuple[int, int], field: str) -> SlotScore | None:
    """The chevron before a '+' at `plus`, or None when there is none; Unsure when it is neither clearly
    there (accept, max_diff) nor clearly absent (below prefix_absent)."""
    c = find_prefix(img, font, plus)
    if c is None or c.score < font.prefix_absent:
        return None
    if c.score < font.accept[PREFIX]:
        raise Unsure(field, f"chevron before '+' scores {c.score:.2f}: not absent (< {font.prefix_absent:.2f})")
    if (d := pixel_diff(img, c)) > font.max_diff:
        raise Unsure(field, f"chevron before '+' pixels differ by {d:.0f} > {font.max_diff:.0f} (faded or tinted)")
    return c


def residual_ink(img: np.ndarray, at: SlotScore) -> float:
    """The most ink (255 minus the darkest channel) in a match's box off its variant's mask: 0 on a clean background."""
    g = at.glyph
    h, w = g.mask.shape
    region = img[at.y : at.y + h, at.x : at.x + w]
    if region.shape[:2] != (h, w):
        return 255.0
    off = ~g.mask.astype(bool)
    return float(255 - int(region.min(axis=2)[off].min())) if off.any() else 0.0


def pixel_diff(img: np.ndarray, at: SlotScore) -> float:
    """Mean absolute difference (0-255, over the mask and the three channels) between a match and its variant."""
    g = at.glyph
    h, w = g.mask.shape
    region = img[at.y : at.y + h, at.x : at.x + w].astype(np.int16)
    if region.shape[:2] != (h, w):
        return 255.0
    on = g.mask.astype(bool)
    return float(np.abs(region[on] - g.image[on].astype(np.int16)).mean())


def read_plus_number(
    img: np.ndarray, font: Font, near: tuple[int, int], field: str, ambiguous_ok: bool = False
) -> GlyphRead:
    """The "+N" whose '+' is near `near` (reference px, where the '+' variants' dx/dy are measured from).

    `img` is the reference frame (BGR). Raises Unsure(field) unless every glyph matches clearly (module docstring).
    """
    p = find_plus(img, font, near)
    if p.score < font.accept[PLUS]:
        raise Unsure(field, f"'+' scores {p.score:.2f} < {font.accept[PLUS]:.2f}")
    if (d := pixel_diff(img, p)) > font.max_diff:
        raise Unsure(field, f"'+' pixels differ by {d:.0f} > {font.max_diff:.0f} (faded or tinted)")
    plus = (p.x - p.glyph.dx, p.y - p.glyph.dy)
    text, low, lead, right = "", p.score, 1.0, p.right
    ambiguous = ""  # the first digit that passed its accept score but not the margin (ambiguous_ok)
    chevron = _prefix(img, font, plus, field)
    left = plus[0] if chevron is None else plus[0] - (p.x - chevron.x)
    if chevron is not None:
        low = min(low, chevron.score)
    for slot in range(font.max_digits + 1):
        ranked = slot_scores(img, font, plus, slot)
        best, second = ranked[0], ranked[1]
        if best.score < font.absent:
            break
        where = f"digit {slot + 1} after '+{text}'"
        if slot == font.max_digits:
            raise Unsure(field, f"more than {font.max_digits} digits after '+' ({text}{best.char}?)")
        if best.score < font.accept[best.char]:
            raise Unsure(field, f"{where}: {best.char} {best.score:.2f} vs {second.char} {second.score:.2f}")
        if best.score - second.score < font.margin:
            if not ambiguous_ok:
                raise Unsure(field, f"{where}: {best.char} {best.score:.2f} vs {second.char} {second.score:.2f}")
            ambiguous = f"{where}: {best.char} {best.score:.2f} vs {second.char} {second.score:.2f}"
        if (d := pixel_diff(img, best)) > font.max_diff:
            raise Unsure(field, f"{where}: {best.char} pixels differ by {d:.0f} > {font.max_diff:.0f}")
        text += best.char
        low, lead, right = min(low, best.score), min(lead, best.score - second.score), best.right
    if not text:
        raise Unsure(field, f"'+' but no digit after it (best {ranked[0].char} {ranked[0].score:.2f})")
    if len(text) > 1 and text[0] == "0":
        raise Unsure(field, f"leading zero in +{text}")
    return GlyphRead(int(text), f"+{text}", low, lead, plus, right, left, chevron is not None, bool(ambiguous))


# --- solid fonts --------------------------------------------------------------------------------------------------

MIN_INK_AREA = 6  # ink blobs smaller than this are specks
BLOB_FIT = 2  # px a blob's width and height may differ from its char's ink: a wider blob is more than one glyph
EDGE_MAX_H = 9  # a blob touching the box edge may be this tall at most (a border or icon edge); taller is a cut glyph
LIGHT_MARGIN = 3  # px around a light font's box that `light_region` transforms too (glyph offsets and slack reach out)
MIN_LIGHT_BG = 60  # light_text: a background whose darkest channel is above 255 minus this is too light to read on


def union_box(parts: Sequence[tuple[int, int, int, int]]) -> tuple[int, int, int, int]:
    """The box around several blobs (x, y, w, h): a word read as one glyph."""
    x0, y0 = min(p[0] for p in parts), min(p[1] for p in parts)
    x1, y1 = max(p[0] + p[2] for p in parts), max(p[1] + p[3] for p in parts)
    return x0, y0, x1 - x0, y1 - y0


def light_text(region: np.ndarray, field: str) -> np.ndarray:
    """White text on a flat colour as dark ink on white (BGR, three equal channels): 255 minus each pixel's darkest
    channel (white text -> 0, a saturated colour -> high), scaled so that the background (the region's median) is
    255. The colour drops out; a faded glyph stays half way between ink and background. Unsure when the background is
    too light to tell white text on it."""
    t = 255.0 - region.min(axis=2).astype(np.float32)
    bg = float(np.median(t))
    if bg < MIN_LIGHT_BG:
        raise Unsure(field, f"no colour behind the text (background {bg:.0f} < {MIN_LIGHT_BG})")
    out = np.clip(t * (255.0 / bg) + 0.5, 0, 255).astype(np.uint8)
    return np.dstack([out, out, out])


def max_channel(region: np.ndarray) -> np.ndarray:
    """Dark text with a white rim on a light, translucent colour (the turn screen's date line) as grey: each pixel's
    brightest channel, in three equal channels. A brown letter stays dark (its red channel ~130); its white rim, a
    lavender pill and a saturated summer sky behind it all go bright (>= 200), so the colour behind drops out."""
    m = region.max(axis=2)
    return np.dstack([m, m, m])


def dark_region(
    img: np.ndarray, box: tuple[int, int, int, int], field: str
) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """`max_channel` of `box` plus LIGHT_MARGIN on every side, and the box inside it (as `light_region`)."""
    x, y, w, h = box
    m = LIGHT_MARGIN
    if x < m or y < m or x + w + m > img.shape[1] or y + h + m > img.shape[0]:
        raise Unsure(field, f"box {box} at the frame edge")
    return max_channel(img[y - m : y + h + m, x - m : x + w + m]), (m, m, w, h)


def light_region(
    img: np.ndarray, box: tuple[int, int, int, int], field: str
) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """`light_text` of `box` plus LIGHT_MARGIN on every side, and the box inside it."""
    x, y, w, h = box
    m = LIGHT_MARGIN
    if x < m or y < m or x + w + m > img.shape[1] or y + h + m > img.shape[0]:
        raise Unsure(field, f"box {box} at the frame edge")
    return light_text(img[y - m : y + h + m, x - m : x + w + m], field), (m, m, w, h)


def ink_parts(img: np.ndarray, box: tuple[int, int, int, int], ink: int) -> list[tuple[int, int, int, int]]:
    """Glyph blobs inside `box` (reference px), left to right, as (x, y, w, h) in reference px.

    Raises ValueError when a tall blob touches the box edge (a glyph cut by the box)."""
    bx, by, bw, bh = box
    region = img[by : by + bh, bx : bx + bw]
    mask = ((255 - region.min(axis=2).astype(np.int16)) > ink).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    parts = []
    for i in range(1, n):
        x, y, w, h, area = (int(v) for v in stats[i])
        if area < MIN_INK_AREA:
            continue
        if x == 0 or y == 0 or x + w == bw or y + h == bh:
            if h > EDGE_MAX_H:
                raise ValueError(f"a {w}x{h} blob touches the box edge at {bx + x},{by + y}")
            continue
        parts.append((bx + x, by + y, w, h))
    return sorted(parts)


@dataclass(frozen=True)
class SolidRead:
    text: str  # "233", "/1624"
    score: float  # lowest accepted glyph score
    margin: float  # smallest lead of a glyph over its runner-up


def part_scores(img: np.ndarray, font: Font, part: tuple[int, int, int, int]) -> list[SlotScore]:
    """Every char's best score on one ink blob (variants placed by their offset from the blob's top-left), best
    first. When the font's packed box sticks out of the image there (whole words of very different widths, such as
    "turn(s)" and "after this turn"), each variant is scored on its own (`best_at`), so those that fit still count.
    A `fit` font scores only the variants whose ink fits the blob's size (`Font.fit_bank`); none: no scores."""
    bank = font.fit_bank(part[2], part[3]) if font.fit else font.char_bank
    if bank is None:
        return []
    ox, oy, s = part[0], part[1], font.slack
    inside = (
        ox + bank.x0 - s >= 0
        and oy + bank.y0 - s >= 0
        and ox + bank.x0 + bank.w + s <= img.shape[1]
        and oy + bank.y0 + bank.h + s <= img.shape[0]
    )
    scores = (
        bank_scores(img, bank, ox, oy, s) if inside else [best_at(img, g, ox + g.dx, oy + g.dy, s) for g in bank.glyphs]
    )
    best: dict[str, SlotScore] = {}
    for sc in scores:
        if sc.char not in best or sc.score > best[sc.char].score:
            best[sc.char] = sc
    return sorted(best.values(), key=lambda s: -s.score)


def char_at(
    img: np.ndarray, font: Font, part: tuple[int, int, int, int], field: str, where: str
) -> tuple[SlotScore, float]:
    """The char of a solid font on one blob (`part`, reference px) and its lead over the runner-up. Raises
    Unsure(field) unless it matches clearly: accept, margin, max_diff, and the blob is the size of that char's ink."""
    ranked = part_scores(img, font, part)  # a `fit` font: only chars whose ink fits the blob
    if not ranked:
        raise Unsure(field, f"{where}: a {part[2]}x{part[3]} blob is the size of no char")
    best = ranked[0]
    second = ranked[1].score if len(ranked) > 1 else -1.0
    rival = f"{ranked[1].char} {second:.2f}" if len(ranked) > 1 else "no other char"
    if best.score < font.accept[best.char] or best.score - second < font.margin:
        raise Unsure(field, f"{where}: {best.char} {best.score:.2f} vs {rival}")
    if (d := pixel_diff(img, best)) > font.max_diff:
        raise Unsure(field, f"{where}: {best.char} pixels differ by {d:.0f} > {font.max_diff:.0f}")
    if font.residual < 255 and (r := residual_ink(img, best)) > font.residual:
        raise Unsure(field, f"{where}: stray ink {r:.0f} > {font.residual:.0f} beside the {best.char}")
    iw, ih = ink_size(best.glyph, font.ink)
    if abs(part[2] - iw) > BLOB_FIT or abs(part[3] - ih) > BLOB_FIT:
        raise Unsure(field, f"{where}: a {part[2]}x{part[3]} blob is not one {best.char} ({iw}x{ih})")
    return best, best.score - second


def read_solid_number(img: np.ndarray, font: Font, box: tuple[int, int, int, int], field: str) -> SolidRead:
    """The chars in `box` (reference px) of a solid font. Raises Unsure(field) unless every blob is one char that
    matches clearly (same rules as a "plus" slot: accept, margin, max_diff). A light font reads `light_region`."""
    if font.light:
        img, box = light_region(img, box, field)
    try:
        parts = ink_parts(img, box, font.ink)
    except ValueError as e:
        raise Unsure(field, str(e)) from e
    if not parts:
        raise Unsure(field, "no glyph in the box")
    if len(parts) > font.max_digits:
        raise Unsure(field, f"{len(parts)} blobs, at most {font.max_digits} chars")
    text, low, lead = "", 1.0, 1.0
    for part in parts:
        best, ahead = char_at(img, font, part, field, f"char {len(text) + 1} after {text!r}")
        text += best.char
        low, lead = min(low, best.score), min(lead, ahead)
    return SolidRead(text, low, lead)


def fits(glyph: Glyph, part: tuple[int, int, int, int], ink: int) -> bool:
    """Whether a blob (`part`) is the size of `glyph`'s own ink, within BLOB_FIT px each way."""
    iw, ih = ink_size(glyph, ink)
    return abs(part[2] - iw) <= BLOB_FIT and abs(part[3] - ih) <= BLOB_FIT


def ink_size(glyph: Glyph, ink: int) -> tuple[int, int]:
    """Width and height of a solid glyph variant's own ink (what its blob measures on screen)."""
    on = glyph.mask.astype(bool) & ((255 - glyph.image.min(axis=2).astype(np.int16)) > ink)
    ys, xs = np.nonzero(on)
    return int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
