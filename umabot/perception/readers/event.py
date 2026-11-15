"""Read an event choice screen (R-event, M4 Task 10): the title, each choice's label and its effect lines.

Boxes are reference pixels (1920x1080), measured on the dev event frames (51 `event_choice` frames, 5 sessions).

The game view shows the event banner (title in white on pink, blue or green; a small card icon may precede it) and the
choice rows (white boxes, the `choice_row` template at each one's left end). The side panel, when it shows its Choices
view (the `choices_title` header), lists the same choices: a green bar with the label, then a white box with one line
per effect. Each text is found by an ink-row scan and read by single-line OCR in one batch (plan ruling 14).

Refusals (`Unsure`, never a guess): no Choices header (`panel`), the panel still sliding in (the first bar not at its
rest height: `moving`), a different number of bars and rows, a bar whose label isn't the row's text (`choices`).
A choice whose effect lines aren't all understood is returned with `parsed=False`; the chooser then takes the default.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

import cv2
import numpy as np
from rapidfuzz import fuzz

from umabot.core.state import STATS, Effect, EventChoice, EventRead, SkipQuick
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure

Box = tuple[int, int, int, int]
Span = tuple[int, int]  # first and last row (or column) of a run, inclusive

# --- the game view -----------------------------------------------------------------------------------------------
TITLE_X: Span = (246, 650)  # the title's text, right of the banner's left edge; the label above sits higher
TITLE_Y: Span = (197, 258)
TITLE_ICON_X = 286  # the title starts here instead when a card icon precedes it
TITLE_MIN_SCORE = 0.9
WHITE_MIN = 235  # a title/label pixel: every channel at least this (white on a coloured band)
ROW_TEXT_X: Span = (322, 772)  # a choice row's text; the row's right end is a gradient
ROW_ABOVE, ROW_BELOW = 16, 68  # the scan region around the matched icon's top
ROW_INK_MAX = 110  # dark text on the row's light box: value below this
PAD_X = 6  # a text crop keeps this many columns either side of its ink
MIN_LINE_H = 8  # a text line is at least this tall (rows)
LINE_GAP = 3  # runs closer than this belong to one line

# --- the side panel ----------------------------------------------------------------------------------------------
BAR_X: Span = (1088, 1596)  # the green bars' text area (the slash at the right end is left out)
BAR_FROM_Y = 250  # below the "Choices" header
FIRST_BAR_TOP = 291  # the first bar's top once the panel has settled (every settled dev frame)
BAR_TOP_SLACK = 3
BAR_FILL_MIN = 0.35  # share of a row's pixels that are bar green for the row to count as the bar
BAR_MIN_H = 40
BAR_MERGE_GAP = 8  # text rows inside a bar can drop under the share; runs this close are one bar
PANEL_BOTTOM = 935  # the list's viewport ends here
TRUNCATED_BELOW = 922  # an effect line this low is probably cut by the viewport
BOX_GAP = 6  # the effect scan starts this far under a bar and stops this far above the next
SHARED_MATCH = 90  # rapidfuzz ratio: an unknown effect line every other choice also shows (M5 Task 2)
LABEL_MATCH = 80  # rapidfuzz ratio of a bar's label to its row's text
EFFECT_MIN_SCORE = 0.85  # a line read below this is not trusted (the choice is left unparsed)
EFFECT_INK_VAL = 130  # dark text: value below this; amounts are orange (+) or blue (-)
EFFECT_X: Span = (BAR_X[0], BAR_X[1] + 30)
HINT_CARD_H = 30  # an effect "line" this tall is a skill-hint card (its tag, card and the hint text)
HINT_TEXT_X = 1368  # "hint lvl +N" starts right of the card (card 1088..1360 on every dev frame)
MIN_CHOICES, MAX_CHOICES = 2, 5

_STAT_WORDS = {s: s for s in STATS}
_PERF_WORDS = {"dance": "da", "passion": "pa", "vocal": "vo", "visual": "vi", "composure": "co"}
_MINUSES = "\u2212\u2013-"  # minus sign, en dash, hyphen (hyphen last: it sits in a character class)
_SIGNED = rf"(?P<sign>[+{_MINUSES}])\s*(?P<n>\d+)"
_STAT = re.compile(rf"^(?P<word>[A-Za-z]+)\s*{_SIGNED}$")
_SP = re.compile(rf"^skill\s*(?:pts?|points?)\s*{_SIGNED}$", re.IGNORECASE)
_L = r"[lI1|]"  # OCR reads the l of "lvl" as I or 1
_HINT = re.compile(rf"^(?P<name>.*?)\s*hint\s*[lIv1|]*s?\s*{_SIGNED}$", re.IGNORECASE)
_BOND = re.compile(rf"^friendship\s+with\s+(?P<name>.+?)\s*{_SIGNED}$", re.IGNORECASE)
_RANDOM = re.compile(r"^randomly\b|\bor\b", re.IGNORECASE)
# "Branch 1", "Branch 2" (one random outcome each, equally likely: the post-race Victory! panel, live 2026-11-15); OCR
# reads the 1 as l, I or |, and may drop the space
BRANCH_HEADER = re.compile(r"^branch\s*(?P<n>[1-9lI|])$", re.IGNORECASE)
_NUMBERS = re.compile(rf"[+{_MINUSES}]?\d+")  # the amounts in a line: shared lines must agree on them exactly
# lines that are not effects: the "No Hint Lvls" tag of a skill card, and a note like "(Prevented by Migraine)"
_NOISE = re.compile(rf"^(no\s*hint\s*{_L}[vlI]*s?|\(.*\))$", re.IGNORECASE)


def _amount(m: re.Match[str]) -> int:
    n = int(m["n"])
    return -n if m["sign"] in _MINUSES else n


def parse_effect(line: str) -> Effect | None:
    """One effect line of the panel as an Effect. A line of random outcomes ("Randomly ...", "... or ...") is
    Effect("other", "random"); anything else that isn't an effect line is None."""
    text = " ".join((line or "").split())
    if not text:
        return None
    if _RANDOM.search(text):
        return Effect(kind="other", key="random", amount=0)
    if m := _SP.match(text):
        return Effect(kind="sp", key="sp", amount=_amount(m))
    if m := _HINT.match(text):
        return Effect(kind="hint", key=m["name"].strip() or "hint", amount=_amount(m))
    if m := _BOND.match(text):
        return Effect(kind="bond", key=m["name"].strip(), amount=_amount(m))
    if m := _STAT.match(text):
        word = m["word"].lower()
        if word in _STAT_WORDS:
            return Effect(kind="stat", key=word, amount=_amount(m))
        if word == "energy":
            return Effect(kind="energy", key="energy", amount=_amount(m))
        if word == "mood":
            return Effect(kind="mood", key="mood", amount=_amount(m))
        if word in _PERF_WORDS:
            return Effect(kind="perf", key=_PERF_WORDS[word], amount=_amount(m))
    return None


def effects_label(ev: EventRead) -> str:
    """The dataset label of the effects: `1:speed+20|2:energy+10,guts+10`; an unparsed choice is `?`."""
    parts = []
    for c in ev.choices:
        if not c.parsed:
            parts.append(f"{c.index}:?")
            continue
        toks = [
            f"{e.kind if e.kind in ('bond', 'hint') else e.key}{e.amount:+d}"
            + (f"@{e.chance:g}" if e.chance != 1 else "")
            for e in c.effects
        ]
        parts.append(f"{c.index}:{','.join(toks)}")
    return "|".join(parts)


# --- finding text ------------------------------------------------------------------------------------------------


def _runs(mask: np.ndarray) -> list[Span]:
    out: list[Span] = []
    start: int | None = None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def _lines(ink: np.ndarray, min_px: int = 2) -> list[Span]:
    """Row runs of a 2D ink mask, close runs merged, thin ones dropped: one span per text line."""
    runs = _runs(ink.sum(axis=1) >= min_px)
    merged: list[Span] = []
    for a, b in runs:
        if merged and a - merged[-1][1] <= LINE_GAP:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return [(a, b) for a, b in merged if b - a + 1 >= MIN_LINE_H]


def _crops(ref: np.ndarray, ink: np.ndarray, x0: int, y0: int, spans: list[Span], min_col: int = 0) -> list[np.ndarray]:
    """One crop per text line (`spans` are rows of `ink`, a mask whose top left is (x0, y0) in `ref`), trimmed to the
    line's ink columns from `min_col` on: recognition time grows with the crop's width."""
    out = []
    for a, b in spans:
        cols = np.flatnonzero(ink[a : b + 1, min_col:].any(axis=0))
        if cols.size == 0:
            continue
        lo = max(0, min_col + int(cols[0]) - PAD_X)
        hi = min(ink.shape[1], min_col + int(cols[-1]) + PAD_X + 1)
        out.append(ref[max(0, y0 + a - 3) : y0 + b + 4, x0 + lo : x0 + hi])
    return out


def _effect_crops(ref: np.ndarray, ink: np.ndarray, y0: int, spans: list[Span]) -> list[np.ndarray]:
    """One crop per effect line. A skill-hint card (a tall run: the card, its "No Hint Lvls" tag above, the skill's
    name inside) is read from its right-hand text only, "hint lvl +N"."""
    out: list[np.ndarray] = []
    for span in spans:
        if span[1] - span[0] + 1 >= HINT_CARD_H:  # not trimmed: "hint lvl +N" reads at 0.94 whole, 0.85 trimmed
            out.append(ref[max(0, y0 + span[0] - 3) : y0 + span[1] + 4, HINT_TEXT_X : EFFECT_X[1]])
        else:
            out += _crops(ref, ink, EFFECT_X[0], y0, [span])
    return out


def _white(img: np.ndarray) -> np.ndarray:
    return img.min(axis=2) >= WHITE_MIN


def _dark_or_amount(img: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    dark = v < EFFECT_INK_VAL
    orange = (h >= 3) & (h <= 20) & (s >= 120) & (v >= 150)
    blue = (h >= 100) & (h <= 120) & (s >= 120) & (v >= 120)
    return dark | orange | blue


def _bars(ref: np.ndarray) -> list[Span]:
    """The panel's green label bars (rows), top to bottom, below the header."""
    hsv = cv2.cvtColor(ref[:, BAR_X[0] : BAR_X[1]], cv2.COLOR_BGR2HSV)
    green = (hsv[..., 0] >= 30) & (hsv[..., 0] <= 50) & (hsv[..., 1] >= 150) & (hsv[..., 2] >= 150)
    share = green.mean(axis=1)
    share[:BAR_FROM_Y] = 0
    merged: list[Span] = []
    for a, b in _runs(share >= BAR_FILL_MIN):
        if merged and a - merged[-1][1] <= BAR_MERGE_GAP:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return [(a, b) for a, b in merged if b - a + 1 >= BAR_MIN_H]


def _clean(text: str) -> str:
    return " ".join(text.split())


def _title_crops(ref: np.ndarray) -> list[np.ndarray]:
    region = ref[TITLE_Y[0] : TITLE_Y[1], TITLE_X[0] : TITLE_X[1]]
    ink = _white(region)
    first = TITLE_ICON_X - TITLE_X[0] if _has_icon(ref) else 0
    return _crops(ref, ink, TITLE_X[0], TITLE_Y[0], _lines(ink, min_px=3), first)


def _has_icon(ref: np.ndarray) -> bool:
    """A card icon before the title: a tall, mostly non-banner patch at the banner's left end."""
    patch = ref[TITLE_Y[0] : TITLE_Y[1], 248:274]
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
    # the banner is pink, blue or green with saturation; the icon's frame and art are beige, brown and white
    odd = (hsv[..., 1] < 90) & (hsv[..., 2] > 120)
    rows = odd.sum(axis=1) >= 12
    return int(rows.sum()) >= 22


def read_title(frame: Frame, ocr: Ocr, lib: TemplateLibrary) -> str:
    """The event's title (the banner's text), or Unsure("title")."""
    ref = to_reference(frame.image)
    crops = _title_crops(ref)
    if not crops:
        raise Unsure("title", "no text on the banner")
    return _title_text(ocr.read_lines_scored(crops))


def _title_text(reads: list[tuple[str, float]]) -> str:
    if any(score < TITLE_MIN_SCORE for _, score in reads):
        raise Unsure("title", f"read {reads}")
    text = _clean("".join(ch for ch in " ".join(t for t, _ in reads) if unicodedata.category(ch) != "So"))
    if not text:
        raise Unsure("title", "empty")
    return text


def _row_crops(ref: np.ndarray, rows: list[int]) -> list[list[np.ndarray]]:
    out = []
    for y in rows:
        top = y - ROW_ABOVE
        region = ref[top : y + ROW_BELOW, ROW_TEXT_X[0] : ROW_TEXT_X[1]]
        dark = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY) < ROW_INK_MAX
        out.append(_crops(ref, dark, ROW_TEXT_X[0], top, _lines(dark)))
    return out


def read_event(frame: Frame, ocr: Ocr, lib: TemplateLibrary) -> EventRead:
    """The event's title and every choice with its label and effects, or Unsure (see the module doc)."""
    ref = to_reference(frame.image)
    if lib.find(ref, "choices_title") is None:
        raise Unsure("panel", "the Choices view is not shown")
    bars = _bars(ref)
    if not bars or abs(bars[0][0] - FIRST_BAR_TOP) > BAR_TOP_SLACK:
        raise Unsure("moving", f"the first bar is at {bars[0][0] if bars else None}")
    row_ys = sorted(m.box[1] for m in lib.find_all(ref, "choice_row"))
    if not MIN_CHOICES <= len(row_ys) <= MAX_CHOICES or len(bars) != len(row_ys):
        raise Unsure("choices", f"{len(bars)} panel bars against {len(row_ys)} rows")

    crops: list[np.ndarray] = []

    def add(parts: list[np.ndarray]) -> slice:
        s = slice(len(crops), len(crops) + len(parts))
        crops.extend(parts)
        return s

    title_s = add(_title_crops(ref))
    row_s = [add(p) for p in _row_crops(ref, row_ys)]
    label_s: list[slice] = []
    effect_s: list[slice] = []
    last_y: list[int] = []
    for i, (top, bottom) in enumerate(bars):
        lab = ref[top + 4 : bottom - 3, BAR_X[0] : BAR_X[1]]
        white = _white(lab)
        label_s.append(add(_crops(ref, white, BAR_X[0], top + 4, _lines(white, min_px=3))))
        y0 = bottom + BOX_GAP
        y1 = (bars[i + 1][0] - BOX_GAP) if i + 1 < len(bars) else PANEL_BOTTOM
        ink = _dark_or_amount(ref[y0:y1, EFFECT_X[0] : EFFECT_X[1]])
        spans = _lines(ink)
        effect_s.append(add(_effect_crops(ref, ink, y0, spans)))
        last_y.append(y0 + spans[-1][1] if spans else 0)

    reads = ocr.read_lines_scored(crops)
    title = _title_text(reads[title_s])
    choices = []
    for i in range(len(bars)):
        label = _clean(" ".join(t for t, _ in reads[label_s[i]]))
        row_text = _clean(" ".join(t for t, _ in reads[row_s[i]]))
        if not label or fuzz.ratio(label.lower(), row_text.lower()) < LABEL_MATCH:
            raise Unsure("choices", f"panel choice {i + 1} {label!r} is not row {i + 1} {row_text!r}")
        choices.append(_choice(i + 1, label, reads[effect_s[i]], last_y[i]))
    # A line no choice can be told apart by (the post-race "Stat gains based on race grade") doesn't block a choice
    lines = [reads[effect_s[i]] for i in range(len(bars))]
    for i in shared_unknown([_unknown_lines(ls) for ls in lines]):
        c = choices[i]
        if not c.parsed and c.effects and last_y[i] < TRUNCATED_BELOW and not _weak(lines[i]):
            choices[i] = c.model_copy(update={"parsed": True})
    return EventRead(title=title, choices=tuple(choices))


def _effect_lines(lines: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """The effect lines proper: cleaned, without noise tags and branch headers."""
    out = [(_clean(t), sc) for t, sc in lines]
    return [(t, sc) for t, sc in out if not _NOISE.match(t) and not BRANCH_HEADER.match(t)]


def _unknown_lines(lines: list[tuple[str, float]]) -> tuple[str, ...]:
    """The well-read lines `_choice` doesn't understand (random outcomes included)."""
    out = []
    for text, score in _effect_lines(lines):
        e = parse_effect(text)
        if score >= EFFECT_MIN_SCORE and (e is None or e.kind == "other"):
            out.append(text)
    return tuple(out)


def _weak(lines: list[tuple[str, float]]) -> bool:
    """A line read below EFFECT_MIN_SCORE: it might be a real effect, so it is never taken for a shared one."""
    return any(score < EFFECT_MIN_SCORE for _, score in _effect_lines(lines))


def shared_unknown(unknown: Sequence[Sequence[str]]) -> set[int]:
    """The choices (0-based) whose unknown lines are all shared: each has a match (rapidfuzz ratio >= SHARED_MATCH) in
    every other choice. A choice without unknown lines isn't listed, nor one with a random-outcome line."""

    def found(line: str, other: Sequence[str]) -> bool:
        nums = _NUMBERS.findall(line)  # "All stats +10" is not "All stats +20", however close the text
        return any(_NUMBERS.findall(o) == nums and fuzz.ratio(line.lower(), o.lower()) >= SHARED_MATCH for o in other)

    out = set()
    for i, mine in enumerate(unknown):
        if not mine or any(_RANDOM.search(line) for line in mine):
            continue
        others = [u for j, u in enumerate(unknown) if j != i]
        if others and all(found(line, o) for line in mine for o in others):
            out.add(i)
    return out


def _choice(index: int, label: str, lines: list[tuple[str, float]], last_y: int) -> EventChoice:
    effects: list[Effect] = []
    ok = bool(lines) and last_y < TRUNCATED_BELOW
    headers = [m["n"] for text, _ in lines if (m := BRANCH_HEADER.match(_clean(text)))]
    branches = len(headers)
    # numbered 1..n in order, and never just one: a lone "Branch 1" means the rest is cut off (final review, M5)
    if headers and ([1 if h in "lI|" else int(h) for h in headers] != list(range(1, branches + 1)) or branches < 2):
        ok = False
    chance = 1.0  # effects before any branch header are certain; under one, 1 / the number of branches
    for text, score in lines:
        text = _clean(text)
        if _NOISE.match(text):
            continue
        if BRANCH_HEADER.match(text):
            chance = 1.0 / branches
            continue
        e = parse_effect(text) if score >= EFFECT_MIN_SCORE else None
        if e is None or e.kind == "other":
            ok = False
        if e is not None:
            effects.append(e.model_copy(update={"chance": chance}) if chance != 1.0 else e)
    return EventChoice(index=index, label=label, effects=tuple(effects), parsed=ok and bool(effects))


# --- Skip and Quick ----------------------------------------------------------------------------------------------


def read_skip(frame: Frame, lib: TemplateLibrary) -> bool:
    """Skip: the green "Skip >>" is on, the white "Skip Off" off; neither (or both) is Unsure("skip")."""
    ref = to_reference(frame.image)
    on = lib.find(ref, "skip_on") is not None
    off = lib.find(ref, "skip_off") is not None
    if on == off:
        raise Unsure("skip", f"on={on} off={off}")
    return on


# Skip's second arrow: white only at x2. From the owner's old UmaBot (uma_bot/game/reader.py, SKIP_ARROW2 and
# skip_mode): the share of white pixels (saturation < 70, value > 190) in the arrow is > 0.25 at x2 (0.43 measured on
# dev-a/golden-b frames), 0.0 at x1.
SKIP_ARROW2 = (595, 1044, 10, 20)  # x, y, w, h in reference pixels


def read_skip_x2(frame: Frame) -> bool:
    x, y, w, h = SKIP_ARROW2
    hsv = cv2.cvtColor(to_reference(frame.image)[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    return bool(((hsv[:, :, 1] < 70) & (hsv[:, :, 2] > 190)).mean() > 0.25)


def read_quick(frame: Frame, lib: TemplateLibrary) -> bool:
    """Quick: only its off state (dark green, greyed word) has been recorded, so that is all that can be told;
    anything else is Unsure("quick") (including an on state nobody has seen)."""
    if lib.find(to_reference(frame.image), "quick_off") is None:
        raise Unsure("quick", "not in its recorded off state")
    return False


def read_skip_quick(frame: Frame, lib: TemplateLibrary) -> SkipQuick:
    """Both toggles under the event text; Unsure("skip_quick") when either can't be told."""
    try:
        skip = read_skip(frame, lib)
        return SkipQuick(skip=skip, quick=read_quick(frame, lib), skip_x2=skip and read_skip_x2(frame))
    except Unsure as e:
        raise Unsure("skip_quick", str(e)) from e


# The text of each choice row, read from the rows themselves (live 2026-11-14): a main-scenario event such as the Grand
# Concert tutorial has no Effects panel, so its choices can only be told apart by their words. The text starts right of
# the row's icon (`choice_row`) and fits in one line.
LABEL_DX, LABEL_W = 46, 470  # from the choice_row match's left edge, reference pixels


def read_choice_labels(frame: Frame, ocr: Ocr, lib: TemplateLibrary) -> tuple[str, ...]:
    """The label of every choice row, top to bottom (empty when no row is on screen)."""
    rows = sorted(lib.find_all(frame.image, "choice_row"), key=lambda m: m.box[1])
    boxes = [(m.box[0] + LABEL_DX, m.box[1], LABEL_W, m.box[3]) for m in rows]
    return tuple(_clean(t) for t in ocr.read_texts(frame.image, boxes))
