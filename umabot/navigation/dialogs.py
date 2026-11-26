"""The dialog registry (plan M3, Task 5): which dialog or popup is on screen, and what the bot does about it.

`config/dialogs.yaml` lists every known dialog in priority order. `DialogRegistry.identify` names the one on a frame:

0. A `reward` entry (TROPHY WON!: it GIVES carats, so its reward row shows the carat icon), only when every check of
   `is_reward` holds: the classifier did not say carat_dialog (its first rule forbids the reward's lettering), the
   entry's template (the lettering) is found, no other button (Cancel, OK) is, and every carat icon on the frame lies
   inside the reward icon's small area placed from the lettering (`reward_area`). Anything less falls through to step
   1. The only input a reward entry allows is a tap on `close_button` through `Actor.tap`, whose carat check still
   covers the whole frame but that area, and which refuses a tap inside it.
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
- error (connection, network, date change, maintenance): restart, pause, or tap its `button` (Connection Error's
  Retry, at most `navigator.ERROR_RETRIES` times in one wait, then restart).
- commit (rest, race entry, lesson, ...): `back` when the bot didn't open it in this run (call 7); its `button` is
  what a policy's explicit confirm taps, after `ensure_unticked` when `checkbox: untick`.
- info (popups, Race Recommendations, the Inspiration GO!): back, tap `button`, or wait.
- reward (TROPHY WON!): tap `close_button` and nothing else, identified by a template, verified (step 0 above).
A commit dialog may also name an `option`: a radio option (template of its icon and label; the radio sits RADIO_DX to
its left) that must read selected before its confirm (Race Playback: Portrait), and `opens`: the commit dialog its
confirm opens over it (the Grand Concert's Start opens Confirm Playback), which is then the run's own to confirm.
An info dialog that taps its button may name `checkbox: untick` (the Epithet dialog after a career): the box is
unticked before the tap, the same way as before a commit's confirm.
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

DialogKind = Literal["carat", "stop", "error", "commit", "info", "reward", "item"]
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
# A dialog over the landscape title screen is centred on the whole window (x 665-1255, centre 960) instead of the
# portrait game view (centre 555): live 2026-11-17, "Data Download". Its band, title and prompt sit this far right.
LANDSCAPE_SHIFT = 405  # reference px
# Told apart by the band's left end (measured: 256 portrait, 664 landscape; its right end can run on into the side
# panel's green Log bar) and the button row's left button (Cancel at x 370 or OK at 658 portrait; Cancel at 778).
LANDSCAPE_BAND_LEFT = 560  # px: a band starting right of this is a landscape dialog's
LANDSCAPE_BUTTON_X = 740  # px: a button-row match starting right of this is a landscape dialog's

# --- prompt line ----------------------------------------------------------------------------------------------------
# The prompt is the lowest text line above the button row. Its distance from the buttons is not fixed (the body text
# is centred in its space): measured from the Cancel match's top, "Enter race?" sits at -56..-40, "Ready to start the
# concert?" at -73..-56, the lessons' red "Your trainee won't be able to learn the other 2 options." at -54..-40,
# "Learn the above skills?" at -72..-54; from the Close match's top, "Concert bonuses updated!" at -46..-30 and "Your
# trainee learned new skills!" at -40..-26. So the line is found by its ink, scanning up from the button row.
# Button-row anchors and where their button's top border is, relative to the match's top (reference px):
BUTTON_ROW = (("cancel_button", -16), ("close_button", 0), ("ok_button", -16))
PROMPT_GAP = 2  # px left out above the button's top border before scanning
PROMPT_SCAN = 180  # px scanned upward (live 2026-11-15: "Exit without learning skills?" sits at -164..-140)
PROMPT_X = (300, 810)  # reference px: where ink is counted (the dialog body, clear of its edges)
INK_MIN_PX = 4  # a row with at least this many ink pixels is part of a text line
PROMPT_MIN_H = 8  # px: a shorter ink run is a rule, an icon edge or noise, not a line of text
PROMPT_PAD = 4  # px added above and below the line for OCR
INK_VAL_MAX = 150  # dark brown body text
INK_SAT_MIN = 120  # ... or red/orange notes ("This will take up the entire turn.", the lessons' warning)

# --- "Do not show again" checkbox (fact D1) -------------------------------------------------------------------------
TICK_GREEN = 0.05  # share of the box's pixels that are green when ticked
TICK_SAT_MIN = 100

# --- radio options (Race Playback: Landscape / Portrait) -------------------------------------------------------------
# The radio is a circle left of the option's icon and label (the template). Measured on the 5 Race Playback frames
# (dev-m4a 3253e1, 986718, 6cb91f, dd25db; golden-e 689e89): the 40x40 box RADIO_DX left of the template is 0.34-0.35
# green when selected (a green dot), 0.0 when not (grey).
RADIO_DX = -50  # px from the template's left edge to the radio box's left edge
RADIO_DY = 5  # px from the template's top
RADIO_SIZE = 40
RADIO_GREEN = 0.15

# --- reward popups (TROPHY WON!) -------------------------------------------------------------------------------------
REWARD_BUTTONS = frozenset({"close_button"})  # the only button a reward entry may name: Close can't spend anything
OTHER_BUTTONS = ("cancel_button", "ok_button")  # a reward popup has neither: with one, it is something else
# The reward icon's area relative to the lettering's match (dx, dy from its top left; w, h), reference px. TROPHY WON!
# (dev-m4a cbaa83e63e45, 75e1a1947b35): lettering at (470, 236-238), the carat icon's match at (291, 604-607) 72x72,
# so the icon sits at dx -179, dy 368-369; the area gives it 20-40 px either way and ends left of "Carats Amount 30".
REWARD_ICON = (-220, 340, 200, 120)
# Rewards Collected (live 2026-11-17, an event's 300 carats): lettering at (452, 334), the carat icon's match at
# (294, 450), so dx -158, dy 116; 30 px either way, ending left of "Carats Amount 300".
# The gift box's "You collected the above presents!" (M7 dailies, live 2026-11-21 046eebf1bdb5, e82dda8ec034): lettering
# at (410, 924-926) under a full-height list whose first row is Carats 530; the icon's match at (293-294, 112-118), so
# dx -117..-116, dy -814..-806 (the list settles by 8 px); 30 px either way, ending above the second row's icon (y 230).
# Its tall form (Missions' Collect All, live 2026-11-21 4ce65425cbeb, 9f85abeafb9c: Carats 75 / 100 first): lettering
# at (452, 40), the icon at (294, 118), so dy 78. One area covers both: dy 48-218, so the icon's top 48-146; the second
# row's icon starts at dy 234 (short) and 195 (tall), outside it either way.
REWARD_ICONS = {
    "trophy_won": REWARD_ICON,
    "rewards_collected_title": (-188, 48, 132, 170),
    "presents_collected_text": (-147, -844, 132, 140),
}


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
    # untick: "Do not show again" left unticked (ticked only on a policy's Confirm(tick=True)); tick: always ticked
    # before the confirm (the Grand Concert's "Skip the Grand Concert cutscene", owner 2026-11-22)
    checkbox: Literal["untick", "tick"] | None = None
    option: str | None = None  # a commit dialog's radio option (template) that must be selected before its confirm
    # A template that stands in for the checkbox when the dialog shows none: Final Confirmation's green "Normal Career"
    # tab (live 2026-11-23: the "TP Usage x2" box became Normal Career / Independent Training tabs). Without the box,
    # the confirm goes on only when this template is found; otherwise it is unsure and pauses as before.
    no_checkbox_needs: str | None = None
    then: tuple[Screen, ...] = ()  # screens the action may lead to; empty = whatever was under the dialog
    # A commit dialog whose confirm opens another commit dialog over it (the Grand Concert's Start opens Confirm
    # Playback): that one is then this run's own, confirmed by the policy like any dialog an edge opened.
    opens: str | None = None
    # `item` only (the Recover TP list, owner rule: TP items may be spent, carats never): the one area, relative to the
    # template's top left (dx, dy, w, h), where a carat icon may show (the Carats row's), and the tap, relative to the
    # same corner (dx, dy): the item row's own Use, never a matched Use button (both rows have one)
    item_area: tuple[int, int, int, int] | None = None
    tap_offset: tuple[int, int] | None = None
    anchors: tuple[str, ...] = ()  # `item`: more templates that must all be on screen (its list's title)
    tap_check: str | None = None  # `item`: a template that must be where the tap lands (its row's Use)
    # Acted on only while this graph edge runs (the bot opened it: Recover TP, `open_recover_tp`); met any other time
    # (the owner's, or a surprise) it pauses
    during: str | None = None
    ocr_confirm: bool = False  # the tap goes through Actor.confirm: the whole view is read for "carat" first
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
    if spec.action == "tap" and spec.button is None and spec.kind != "item":  # an item taps at tap_offset
        raise fail("action tap needs a button")
    if spec.kind == "commit":
        if spec.button is None:
            raise fail("a commit dialog needs its confirm button")
        if spec.action not in ("back", "pause"):
            # back: Escape cancels it. pause: where Escape costs (the lost-goal-race retry: it gives the career up)
            raise fail(
                "a commit dialog met as an interrupt is cancelled (back) or paused on; only a policy confirms it"
            )
    elif spec.checkbox is not None and not (spec.kind == "info" and spec.action == "tap"):
        # The Epithet dialog after a career: an info dialog whose only button is tapped once its box is unticked.
        raise fail("only a commit dialog, or an info dialog that taps its button, has a checkbox to untick")
    elif spec.option is not None:
        raise fail("only a commit dialog has an option to select (before its confirm)")
    if spec.opens is not None and (spec.kind != "commit" or spec.opens == spec.id):
        raise fail("only a commit dialog's confirm may open another (commit) dialog")
    if spec.kind == "reward":
        # Recognised before the carat check (a reward shows the carat icon): so it may do one thing only.
        if spec.action != "tap" or spec.button not in REWARD_BUTTONS:
            raise fail(f"a reward popup is closed by a tap on {sorted(REWARD_BUTTONS)} and nothing else")
        if spec.template is None or spec.title or spec.text:
            raise fail("a reward popup is identified by its template only (text read by OCR can't vouch for it)")
        if spec.template not in REWARD_ICONS:
            raise fail(f"no measured reward icon area for {spec.template!r} (REWARD_ICONS)")
        if Screen.POPUP not in spec.screens or not set(spec.screens) <= {Screen.POPUP, Screen.UNKNOWN}:
            raise fail("a reward popup is a popup (it has a Close button; unknown while the Close is being pressed)")
        if not spec.verified:
            raise fail("a reward popup needs a real frame (tests/fixtures/dialogs/<id>/)")
    if spec.kind == "item":
        # Recognised before the carat check (its list shows the carat icon in the Carats row): one tap, row-relative
        if spec.action != "tap":
            raise fail("an item dialog taps its item row's Use and nothing else")
        if spec.template is None or spec.title or spec.text:
            raise fail("an item dialog is identified by its template only (text read by OCR can't vouch for it)")
        if spec.button is not None:
            raise fail(
                "an item dialog taps at tap_offset from its template, never a button template (both rows have Use)"
            )
        if spec.item_area is None or spec.tap_offset is None:
            raise fail("an item dialog needs item_area (where the carat icon may be) and tap_offset (its Use)")
        ax, ay, aw, ah = spec.item_area
        tx, ty = spec.tap_offset
        if ax <= tx <= ax + aw and ay <= ty <= ay + ah:
            raise fail("an item dialog's tap_offset lands inside its item_area (where a carat icon may be)")
        if not set(spec.screens) <= {Screen.POPUP, Screen.UNKNOWN}:
            raise fail("an item dialog is a popup (Close, no Cancel or OK)")
        if not spec.verified:
            raise fail("an item dialog needs a real frame (tests/fixtures/dialogs/<id>/)")
        if not spec.anchors or spec.tap_check is None or spec.during is None:
            raise fail("an item dialog needs anchors, a tap_check and the edge it belongs to (during)")
    elif spec.item_area is not None or spec.tap_offset is not None or spec.anchors or spec.tap_check is not None:
        raise fail("only an item dialog has item_area / tap_offset / anchors / tap_check")
    if spec.during is not None and spec.kind not in ("item", "info"):
        raise fail("only item and info dialogs belong to an edge (during)")
    if spec.ocr_confirm and spec.action != "tap":
        raise fail("ocr_confirm is for a tapped button")
    if spec.kind == "error" and spec.action not in ("restart", "pause", "tap"):
        raise fail("an error dialog restarts the game, pauses, or taps its Retry (then restarts)")
    if spec.kind == "stop" and spec.action != "pause":
        raise fail("a stop dialog (update, data download, session) pauses")
    if Screen.CARAT_DIALOG in spec.then or Screen.TRANSITION in spec.then:
        raise fail("`then` can't hold carat_dialog or transition")
    if spec.no_checkbox_needs is not None and spec.checkbox is None:
        raise fail("no_checkbox_needs stands in for a checkbox: name the checkbox too")
    needed = [n for n in (spec.template, spec.button, spec.option, spec.no_checkbox_needs) if n is not None]
    if spec.checkbox is not None:
        needed.append("checkbox")
    if spec.kind in ("reward", "item"):
        needed.extend((*OTHER_BUTTONS, "carat_icon"))  # what is_reward / is_item look for
    needed.extend(spec.anchors)
    if spec.tap_check is not None:
        needed.append(spec.tap_check)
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


def title_band(img: np.ndarray, lib: TemplateLibrary | None = None) -> tuple[int, int, int, int] | None:
    """The title text box (reference px) inside the dialog's green title band, or None. With `lib` and a button row,
    the lowest band above the buttons: a dialog over another (the Recreation confirm over its partner picker, live
    2026-11-15) has the one behind it dimmed above its own; otherwise the first band from the top."""
    ref = to_reference(img)
    hsv = cv2.cvtColor(ref[:, BAND_X[0] : BAND_X[1]], cv2.COLOR_BGR2HSV)
    rows = _green(hsv, BAND_SAT_MIN, BAND_VAL_MIN).mean(axis=1) >= BAND_SHARE
    bands = [(y0, y1) for y0, y1 in _runs(rows) if BAND_MIN_H <= y1 - y0 <= BAND_MAX_H]
    if not bands:
        return None
    y0, y1 = bands[0]
    top = _button_top(ref, lib) if lib is not None and len(bands) > 1 else None
    if top is not None:
        above = [b for b in bands if b[1] < top]
        if above:
            y0, y1 = above[-1]
    shift = LANDSCAPE_SHIFT if _band_left(ref, (y0 + y1) // 2) > LANDSCAPE_BAND_LEFT else 0
    return TITLE_X[0] + shift, y0, TITLE_X[1] - TITLE_X[0], y1 - y0


def _band_left(ref: np.ndarray, y: int) -> int:
    """The leftmost band-green pixel on row `y` left of BAND_X (reference px): the band's left end. Not the start of
    the run through BAND_X: the white title letters break that run."""
    hsv = cv2.cvtColor(ref[y : y + 1, : BAND_X[0]], cv2.COLOR_BGR2HSV)
    on = np.flatnonzero(_green(hsv, BAND_SAT_MIN, BAND_VAL_MIN)[0])
    return int(on[0]) if on.size else BAND_X[0]


def _button_row(img: np.ndarray, lib: TemplateLibrary) -> tuple[int, int] | None:
    """(left x, top y) of the button row: its first button's match and the button's top border, or None."""
    for name, offset in BUTTON_ROW:
        m = lib.find(img, name)
        if m is not None:
            return m.box[0], m.box[1] + offset
    return None


def _button_top(img: np.ndarray, lib: TemplateLibrary) -> int | None:
    row = _button_row(img, lib)
    return None if row is None else row[1]


def prompt_box(img: np.ndarray, lib: TemplateLibrary) -> tuple[int, int, int, int] | None:
    """The text line just above the dialog's button row (reference px), or None (no button row, no text)."""
    ref = to_reference(img)
    row = _button_row(ref, lib)
    if row is None:
        return None
    left, top = row
    shift = LANDSCAPE_SHIFT if left > LANDSCAPE_BUTTON_X else 0
    x0, x1 = PROMPT_X[0] + shift, PROMPT_X[1] + shift
    y1 = top - PROMPT_GAP
    y0 = max(0, y1 - PROMPT_SCAN)
    hsv = cv2.cvtColor(ref[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0].astype(np.int16), hsv[..., 1], hsv[..., 2]
    ink = (v < INK_VAL_MAX) | ((s >= INK_SAT_MIN) & ((h < 30) | (h > 160)))
    rows = ink.sum(axis=1) >= INK_MIN_PX
    for a, b in reversed(_runs(rows)):  # the lowest line first
        if b - a >= PROMPT_MIN_H:
            top_y = max(0, y0 + a - PROMPT_PAD)
            return x0, top_y, x1 - x0, y0 + b + PROMPT_PAD - top_y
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
            box = title_band(self.img, self.lib) if which == "title" else prompt_box(self.img, self.lib)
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
        kinds = {s.id: s.kind for s in specs}
        for spec in specs:
            if spec.opens is not None and kinds.get(spec.opens) != "commit":
                raise RegistryError(f"dialog {spec.id}: opens {spec.opens!r}, which is not a commit dialog here")
        return cls(specs, log)

    def get(self, dialog_id: str) -> DialogSpec:
        return self._by_id[dialog_id]

    def identify(self, frame: Frame, guess: ScreenGuess, read: TextReader, lib: TemplateLibrary) -> DialogSpec | None:
        carat = self.specs[0]
        for spec in self.specs[1:]:
            # step 0: an item list (Recover TP) shows a carat icon, so the classifier calls it carat_dialog; it is named
            # only by is_item's checks (its item row, no Cancel/OK, every carat icon in the Carats row's icon)
            ok_guess = guess.screen in spec.screens or guess.screen is Screen.CARAT_DIALOG
            if spec.kind == "item" and ok_guess and is_item(frame, spec, lib):
                return spec
        if guess.screen is not Screen.CARAT_DIALOG:
            for spec in self.specs[1:]:
                if spec.kind == "reward" and guess.screen in spec.screens and is_reward(frame, spec, lib):
                    return spec
        if guess.screen is Screen.CARAT_DIALOG or carat_visible(frame, lib):
            return carat
        candidates = [s for s in self.specs[1:] if guess.screen in s.screens and s.kind not in ("reward", "item")]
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


def reward_area(img: np.ndarray, spec: DialogSpec, lib: TemplateLibrary) -> tuple[int, int, int, int] | None:
    """A reward popup's reward icon (reference px): where the first reward's icon (the carat icon, for a first win) is
    drawn, placed from the popup's lettering (`template`). None when the lettering isn't found."""
    if spec.kind != "reward" or spec.template is None:
        return None
    top = lib.find(img, spec.template)
    if top is None:
        return None
    dx, dy, w, h = REWARD_ICONS[spec.template]
    return top.box[0] + dx, top.box[1] + dy, w, h


def is_reward(frame: Frame, spec: DialogSpec, lib: TemplateLibrary) -> bool:
    """The reward popup `spec` names, and nothing that could cost carats (module docstring, step 0): its lettering, no
    Cancel or OK, and every carat icon inside the reward icon's area (none anywhere else). Its Close is looked for when
    it is tapped (the navigator): while being pressed, sparkles hide it."""
    img = frame.image
    area = reward_area(img, spec, lib)
    if area is None:
        return False
    if any(lib.find(img, b) is not None for b in OTHER_BUTTONS):
        return False
    return not carat_visible(frame, lib, allowed=area)


def item_target(
    img: np.ndarray, spec: DialogSpec, lib: TemplateLibrary
) -> tuple[tuple[int, int], tuple[int, int, int, int]] | None:
    """An item dialog's tap point and the area where a carat icon may show (reference px), both placed from its
    template (the item row's label); None when the template isn't found."""
    if spec.kind != "item" or spec.template is None or spec.item_area is None or spec.tap_offset is None:
        return None
    m = lib.find(img, spec.template)
    if m is None:
        return None
    x, y = m.box[0], m.box[1]
    ax, ay, aw, ah = spec.item_area
    return (x + spec.tap_offset[0], y + spec.tap_offset[1]), (x + ax, y + ay, aw, ah)


TAP_CHECK_PAD = (60, 35)  # px either side of the tap point the tap_check template's match must sit in


def is_item(frame: Frame, spec: DialogSpec, lib: TemplateLibrary) -> bool:
    """The item dialog `spec` names, and nothing that could cost carats: its item row and every anchor (its list's
    title), the carat icon inside its item_area (the Carats row's, as on every capture) and none anywhere else, its
    row's Use where the tap lands, and no Cancel or OK."""
    img = frame.image
    target = item_target(img, spec, lib)
    if target is None or not all(lib.find(img, a) is not None for a in spec.anchors):
        return False
    (x, y), area = target
    if lib.find(img, "carat_icon", search=area) is None:  # positive: the list's own Carats row is where it belongs
        return False
    if spec.tap_check is not None:
        px, py = TAP_CHECK_PAD
        if lib.find(img, spec.tap_check, search=(x - px, y - py, 2 * px, 2 * py)) is None:
            return False
    if any(lib.find(img, b) is not None for b in OTHER_BUTTONS):
        return False
    return not carat_visible(frame, lib, allowed=area)


def option_selected(frame: Frame, lib: TemplateLibrary, option: str) -> bool | None:
    """A radio option (its icon-and-label template): True selected (green dot), False not, None when not found."""
    m = lib.find(frame.image, option)
    if m is None:
        return None
    x, y = m.box[0] + RADIO_DX, m.box[1] + RADIO_DY
    if x < 0 or y < 0:
        return None
    hsv = cv2.cvtColor(to_reference(frame.image)[y : y + RADIO_SIZE, x : x + RADIO_SIZE], cv2.COLOR_BGR2HSV)
    return bool(_green(hsv, TICK_SAT_MIN).mean() >= RADIO_GREEN)


def radio_point(frame: Frame, lib: TemplateLibrary, option: str) -> tuple[int, int] | None:
    """The centre of an option's radio (reference px), or None when the option isn't found."""
    m = lib.find(frame.image, option)
    if m is None:
        return None
    return m.box[0] + RADIO_DX + RADIO_SIZE // 2, m.box[1] + RADIO_DY + RADIO_SIZE // 2


def ensure_option(
    actor: Actor,
    frame_fn: Callable[[], Frame],
    lib: TemplateLibrary,
    option: str,
    label: str = "dialog:option",
    tries: int = 2,
) -> bool:
    """Tap the option's radio while it reads unselected, at most `tries` times, reading a fresh frame after each tap.
    True once it reads selected; False when it stays unselected or isn't found (unsure: the caller cancels). Every tap
    goes through `Actor.tap`, so a carat on screen refuses it (CaratBlocked)."""
    for attempt in range(tries + 1):
        f = frame_fn()
        state = option_selected(f, lib, option)
        if state is None:
            return False
        if state:
            return True
        if attempt == tries:
            break
        p = radio_point(f, lib, option)
        if p is None:
            return False
        actor.tap(ref_to_norm(*p), label)
    return False


def checkbox_ticked(frame: Frame, lib: TemplateLibrary) -> bool | None:
    """The "Do not show again" box: True ticked (green tick), False unticked (grey tick), None when no box is found."""
    m = lib.find(frame.image, "checkbox")
    if m is None:
        return None
    x, y, w, h = m.box
    hsv = cv2.cvtColor(to_reference(frame.image)[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    return bool(_green(hsv, TICK_SAT_MIN).mean() >= TICK_GREEN)


def no_checkbox_ok(frame: Frame, lib: TemplateLibrary, spec: DialogSpec) -> bool:
    """True when the dialog shows no checkbox and its `no_checkbox_needs` template is found (the box isn't needed)."""
    if spec.no_checkbox_needs is None or checkbox_ticked(frame, lib) is not None:
        return False
    return lib.find(frame.image, spec.no_checkbox_needs) is not None


def ensure_unticked(
    actor: Actor,
    frame_fn: Callable[[], Frame],
    lib: TemplateLibrary,
    label: str = "dialog:checkbox",
    tries: int = 2,
) -> bool:
    """`ensure_checkbox(want=False)`: the "Do not show again" box unticked."""
    return ensure_checkbox(actor, frame_fn, lib, want=False, label=label, tries=tries)


def ensure_checkbox(
    actor: Actor,
    frame_fn: Callable[[], Frame],
    lib: TemplateLibrary,
    want: bool,
    label: str = "dialog:checkbox",
    tries: int = 2,
) -> bool:
    """Tap the checkbox while it isn't `want` (ticked or not), at most `tries` times, reading a fresh frame after each
    tap. True once it reads `want`; False when it stays wrong or no box is found (unsure: the caller cancels the
    dialog). Every tap goes through `Actor.tap`, so a carat on screen refuses it (CaratBlocked)."""
    for attempt in range(tries + 1):
        f = frame_fn()
        state = checkbox_ticked(f, lib)
        if state is None:
            return False
        if state == want:
            return True
        if attempt == tries:
            break
        m = lib.find(f.image, "checkbox")
        if m is None:
            return False
        actor.tap(ref_to_norm(*m.center), label)
    return False
