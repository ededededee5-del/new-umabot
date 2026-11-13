"""The dialog registry (plan M3, Task 5): which dialog or popup is on screen, and what the bot does about it.

`config/dialogs.yaml` lists every known dialog in priority order. `DialogRegistry.identify` names the one on a frame:

1. `carat` (always the first entry) when the classifier says `carat_dialog` or a carat icon is visible, and also when
   any text read below contains "carat". A carat dialog is never tapped: Escape, save the frame, notify, pause (call 3).
2. Entries with a `template`, for specs whose `screens` include the classifier's guess.
3. The other entries for that screen: the title in the green title band (`title_band`) against `title`, and the text
   line just above the button row (`prompt_box`) against `text`; `rapidfuzz.fuzz.ratio` on lower case >= MATCH_MIN.
   Single-line OCR only (~40 ms a line; multi-line takes 6-7 s, call 18).
Exactly one match is the dialog; none or several is None (logged with the text read), and the navigator falls back to
BACK, then pause.

Kinds and actions (plan Interfaces; checked at load, `RegistryError` names the entry):
- carat: pause. stop (update, data download, session error): pause (design §7 call 3).
- error (connection, network, date change, maintenance): restart, or pause.
- commit (rest, race entry, lesson, ...): `back` when the bot didn't open it in this run (call 7); its `button` is
  what a policy's explicit confirm taps, after `ensure_unticked` when `checkbox: untick`.
- info (popups, Race Recommendations, the Inspiration GO!): back, tap `button`, or wait.
Entries without a real frame (`verified: false`) may only pause or restart (call 8): a click on an unseen dialog is a
guess.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import cv2
import numpy as np
import yaml
from pydantic import BaseModel, ConfigDict, ValidationError
from rapidfuzz import fuzz

from umabot.core.geometry import ref_to_norm
from umabot.device.port import Frame
from umabot.navigation.actor import Actor
from umabot.navigation.carat_guard import TextReader, carat_visible
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary, to_reference

DialogKind = Literal["carat", "stop", "error", "commit", "info"]
DialogAction = Literal["back", "tap", "wait", "pause", "restart"]

MATCH_MIN = 80  # rapidfuzz ratio (0..100) of the lower-cased OCR text against a registered title or text
CARAT_WORD = "carat"  # in any text read: the dialog is a carat dialog

# --- title band -----------------------------------------------------------------------------------------------------
# Every dialog and titled popup has a green title band across x 255-855 (reference px); the title is centred in it at
# x 555, so the band is found from the rows where >= BAND_SHARE of the pixels in BAND_X (right of the longest title)
# are green, not from the plan's single column x = 555, which crosses the title's white letters (measured: the
# column found a band on 11 of 125 labelled dialog frames). Measured on every labelled dev frame (dev-a, golden-b,
# golden-c, dev-d, golden-d; 2026-11-13): a band on 122/125 dialog frames, its first run at y 27-79 (tall: lessons,
# skills, Race Recommendations), 250-301 (race entry, concert, Predictions, Active Concert Bonuses) or 321-372 (Rest,
# Recreation, Infirmary, Skills Learned, Session Error), 50-52 px tall; 31-52 px on frames fading in. The 3 misses: two
# fading frames and one with the "Connecting" badge over the band's right end. No band on any turn, race-day, race-list,
# skill-list, lessons or Home frame; some training, event and result frames have one (green buttons), but the registry
# only reads frames the classifier calls dialog, popup or unknown.
GREEN_HUE = (35, 85)  # OpenCV hue (0..179), inclusive
BAND_SAT_MIN = 120
BAND_VAL_MIN = 150
BAND_X = (690, 830)  # reference px; the band's right part, clear of every title's letters
BAND_SHARE = 0.9  # share of BAND_X that must be green for a row to count as band
BAND_MIN_H = 30  # px
BAND_MAX_H = 70  # px; a taller green run is not a title band (a big button, a green screen)
TITLE_X = (340, 770)  # reference px: the title text box read by OCR (inside the band, clear of its left pattern)

# --- prompt line ----------------------------------------------------------------------------------------------------
# The prompt is the lowest text line above the button row. Its distance from the buttons is not fixed (the body text
# is centred in its space): measured from the Cancel match's top, "Enter race?" sits at -56..-40, "Ready to start the
# concert?" at -73..-56, the lessons' red "Your trainee won't be able to learn the other 2 options." at -54..-40,
# "Learn the above skills?" at -72..-54; from the Close match's top, "Concert bonuses updated!" at -46..-30 and "Your
# trainee learned new skills!" at -40..-26. So the line is found by its ink, scanning up from the button row.
# Button-row anchors and where their button's top border is, relative to the match's top (reference px):
BUTTON_ROW = (("cancel_button", -16), ("close_button", 0), ("ok_button", -16))
PROMPT_GAP = 2  # px left out above the button's top border before scanning
PROMPT_SCAN = 120  # px scanned upward
PROMPT_X = (300, 810)  # reference px: where ink is counted (the dialog body, clear of its edges)
INK_MIN_PX = 4  # a row with at least this many ink pixels is part of a text line
PROMPT_MIN_H = 8  # px: a shorter ink run is a rule, an icon edge or noise, not a line of text
PROMPT_PAD = 4  # px added above and below the line for OCR
INK_VAL_MAX = 150  # dark brown body text
INK_SAT_MIN = 120  # ... or red/orange notes ("This will take up the entire turn.", the lessons' warning)

# --- "Do not show again" checkbox (fact D1) -------------------------------------------------------------------------
TICK_GREEN = 0.05  # share of the box's pixels that are green when ticked
TICK_SAT_MIN = 100


class RegistryError(ValueError):
    """The registry file is wrong; the message names the entry."""


class DialogSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    kind: DialogKind
    screens: tuple[Screen, ...]
    title: tuple[str, ...] = ()
    text: tuple[str, ...] = ()
    template: str | None = None
    action: DialogAction
    button: str | None = None  # template tapped by `tap` and by a commit's confirm
    checkbox: Literal["untick"] | None = None
    then: tuple[Screen, ...] = ()  # screens the action may lead to; empty = whatever was under the dialog
    verified: bool


def _check(spec: DialogSpec, first: bool, templates: Collection[str]) -> None:
    def fail(msg: str) -> RegistryError:
        return RegistryError(f"dialog {spec.id}: {msg}")

    if first:
        if spec.id != "carat" or spec.kind != "carat" or spec.action != "pause":
            raise fail("the first entry must be `carat` (kind carat, action pause): the carat guard depends on it")
        if spec.button is not None or spec.checkbox is not None or spec.template is not None:
            raise fail("the carat entry can't name a button, template or checkbox: a carat dialog is never tapped")
        return
    if spec.kind == "carat":
        raise fail("only the first entry may be kind carat")
    if not spec.screens:
        raise fail("`screens` is empty")
    if Screen.TRANSITION in spec.screens or Screen.CARAT_DIALOG in spec.screens:
        raise fail("transition and carat_dialog frames are never identified as this dialog")
    if not (spec.title or spec.text or spec.template):
        raise fail("needs a title, a text or a template to be recognised by")
    if not spec.verified and spec.action not in ("pause", "restart"):
        raise fail(f"unverified (no real frame yet): may only pause or restart, not {spec.action}")
    if spec.action == "tap" and spec.button is None:
        raise fail("action tap needs a button")
    if spec.kind == "commit":
        if spec.button is None:
            raise fail("a commit dialog needs its confirm button")
        if spec.action != "back":
            raise fail("a commit dialog met as an interrupt is cancelled (action back); only a policy confirms it")
    elif spec.checkbox is not None:
        raise fail("only a commit dialog has a checkbox to untick (before its confirm)")
    if spec.kind == "stop" and spec.action != "pause":
        raise fail("a stop dialog (update, data download, session) pauses")
    if Screen.CARAT_DIALOG in spec.then or Screen.TRANSITION in spec.then:
        raise fail("`then` can't hold carat_dialog or transition")
    needed = [n for n in (spec.template, spec.button) if n is not None]
    if spec.checkbox is not None:
        needed.append("checkbox")
    for name in needed:
        if name not in templates:
            raise fail(f"template {name!r} is not in the template library")


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def _fuzzy(text: str, options: tuple[str, ...]) -> bool:
    t = _norm(text)
    return bool(t) and any(fuzz.ratio(t, _norm(o)) >= MATCH_MIN for o in options)


def _green(hsv: np.ndarray, sat_min: int, val_min: int = 0) -> np.ndarray:
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    return (h >= GREEN_HUE[0]) & (h <= GREEN_HUE[1]) & (s >= sat_min) & (v >= val_min)


def _runs(rows: np.ndarray) -> list[tuple[int, int]]:
    """Runs of True in a 1-D bool array, as (start, end) with end exclusive."""
    padded = np.concatenate(([False], rows, [False])).astype(np.int8)
    edges = np.flatnonzero(np.diff(padded))
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2], strict=True)]


def title_band(img: np.ndarray) -> tuple[int, int, int, int] | None:
    """The title text box (reference px) inside the first green title band from the top, or None."""
    ref = to_reference(img)
    hsv = cv2.cvtColor(ref[:, BAND_X[0] : BAND_X[1]], cv2.COLOR_BGR2HSV)
    rows = _green(hsv, BAND_SAT_MIN, BAND_VAL_MIN).mean(axis=1) >= BAND_SHARE
    for y0, y1 in _runs(rows):
        if BAND_MIN_H <= y1 - y0 <= BAND_MAX_H:
            return TITLE_X[0], y0, TITLE_X[1] - TITLE_X[0], y1 - y0
    return None


def _button_top(img: np.ndarray, lib: TemplateLibrary) -> int | None:
    for name, offset in BUTTON_ROW:
        m = lib.find(img, name)
        if m is not None:
            return m.box[1] + offset
    return None


def prompt_box(img: np.ndarray, lib: TemplateLibrary) -> tuple[int, int, int, int] | None:
    """The text line just above the dialog's button row (reference px), or None (no button row, no text)."""
    ref = to_reference(img)
    top = _button_top(ref, lib)
    if top is None:
        return None
    y1 = top - PROMPT_GAP
    y0 = max(0, y1 - PROMPT_SCAN)
    hsv = cv2.cvtColor(ref[y0:y1, PROMPT_X[0] : PROMPT_X[1]], cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0].astype(np.int16), hsv[..., 1], hsv[..., 2]
    ink = (v < INK_VAL_MAX) | ((s >= INK_SAT_MIN) & ((h < 30) | (h > 160)))
    rows = ink.sum(axis=1) >= INK_MIN_PX
    for a, b in reversed(_runs(rows)):  # the lowest line first
        if b - a >= PROMPT_MIN_H:
            top_y = max(0, y0 + a - PROMPT_PAD)
            return PROMPT_X[0], top_y, PROMPT_X[1] - PROMPT_X[0], y0 + b + PROMPT_PAD - top_y
    return None


@dataclass
class _Texts:
    """The title and prompt of one frame, each read at most once."""

    img: np.ndarray
    read: TextReader
    lib: TemplateLibrary
    seen: dict[str, str] = field(default_factory=dict)

    def get(self, which: Literal["title", "prompt"]) -> str:
        if which not in self.seen:
            box = title_band(self.img) if which == "title" else prompt_box(self.img, self.lib)
            self.seen[which] = "" if box is None else (self.read.read_text(self.img, box) or "")
        return self.seen[which]

    def mentions_carats(self) -> bool:
        return any(CARAT_WORD in t.lower().replace(" ", "") for t in self.seen.values())


class DialogRegistry:
    def __init__(self, specs: list[DialogSpec], log: Callable[[str], None] = print) -> None:
        self.specs = list(specs)
        self.log = log
        self._by_id = {s.id: s for s in self.specs}

    @classmethod
    def load(cls, path: Path, templates: Collection[str], log: Callable[[str], None] = print) -> DialogRegistry:
        try:
            data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as e:
            raise RegistryError(f"{path}: can't read the registry: {e}") from e
        if not isinstance(data, dict) or set(data) != {"dialogs"} or not isinstance(data["dialogs"], list):
            raise RegistryError(f"{path}: expected a mapping with one key, `dialogs` (a list)")
        specs: list[DialogSpec] = []
        for i, raw in enumerate(data["dialogs"]):
            spec = _spec(raw)
            if spec.id in {s.id for s in specs}:
                raise RegistryError(f"duplicate dialog id {spec.id}")
            _check(spec, i == 0, templates)
            specs.append(spec)
        if not specs:
            raise RegistryError(f"{path}: no dialogs")
        return cls(specs, log)

    def get(self, dialog_id: str) -> DialogSpec:
        return self._by_id[dialog_id]

    def identify(self, frame: Frame, guess: ScreenGuess, read: TextReader, lib: TemplateLibrary) -> DialogSpec | None:
        carat = self.specs[0]
        if guess.screen is Screen.CARAT_DIALOG or carat_visible(frame, lib):
            return carat
        candidates = [s for s in self.specs[1:] if guess.screen in s.screens]
        if not candidates:
            return None
        img = frame.image
        texts = _Texts(img, read, lib)

        def matches(spec: DialogSpec) -> bool:
            if spec.template is not None and lib.find(img, spec.template) is None:
                return False
            if spec.title and not _fuzzy(texts.get("title"), spec.title):
                return False
            return not spec.text or _fuzzy(texts.get("prompt"), spec.text)

        found = [s for s in candidates if s.template is not None and matches(s)]
        if not found:
            found = [s for s in candidates if s.template is None and matches(s)]
        if texts.mentions_carats():
            self.log(f"dialog: the text read mentions carats ({texts.seen}); treating it as a carat dialog")
            return carat
        if len(found) == 1:
            return found[0]
        self.log(
            f"dialog: unidentified on {guess.screen.value} "
            f"(read {texts.seen}, matches {[s.id for s in found] or 'none'})"
        )
        return None


def _spec(raw: Any) -> DialogSpec:
    if not isinstance(raw, dict) or "id" not in raw:
        raise RegistryError(f"every dialog needs to be a mapping with an id, got {raw!r}")
    try:
        return DialogSpec.model_validate(raw)
    except ValidationError as e:
        err = e.errors()[0]
        where = ".".join(str(p) for p in err["loc"])
        raise RegistryError(f"dialog {raw['id']}: {where}: {err['msg']}") from e


def checkbox_ticked(frame: Frame, lib: TemplateLibrary) -> bool | None:
    """The "Do not show again" box: True ticked (green tick), False unticked (grey tick), None when no box is found."""
    m = lib.find(frame.image, "checkbox")
    if m is None:
        return None
    x, y, w, h = m.box
    hsv = cv2.cvtColor(to_reference(frame.image)[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    return bool(_green(hsv, TICK_SAT_MIN).mean() >= TICK_GREEN)


def ensure_unticked(
    actor: Actor,
    frame_fn: Callable[[], Frame],
    lib: TemplateLibrary,
    label: str = "dialog:checkbox",
    tries: int = 2,
) -> bool:
    """Tap the checkbox while it is ticked, at most `tries` times, reading a fresh frame after each tap. True once it
    reads unticked; False when it stays ticked or no box is found (unsure: the caller cancels the dialog). Every tap
    goes through `Actor.tap`, so a carat on screen refuses it (CaratBlocked)."""
    for attempt in range(tries + 1):
        f = frame_fn()
        state = checkbox_ticked(f, lib)
        if state is None:
            return False
        if not state:
            return True
        if attempt == tries:
            break
        m = lib.find(f.image, "checkbox")
        if m is None:
            return False
        actor.tap(ref_to_norm(*m.center), label)
    return False
