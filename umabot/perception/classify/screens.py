"""Screen identification by ordered anchor rules, with a confidence (ADR 0006).

Rules live in `config/screens.yaml`. Confidence of a match = the weakest needed anchor's margin over its threshold,
scaled to 0..1. If a later rule for another, unrelated screen matches the same frame too, confidence is halved: the
frame looks like two screens, so callers that need certainty treat it as unsure. (A later rule for the same screen is
just a second way to recognise it.)

Templates are matched with `TemplateLibrary.find_fast` on one grey reference frame: the dialog anchors searched over
the whole game view go coarse-to-fine (the same matches as `find`, tested on every dev frame and fixture); the carat
guard itself still runs the exact `find` before every click.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import cv2
import numpy as np
import yaml

from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, reference_gray, to_reference


class Screen(StrEnum):
    CARAT_DIALOG = "carat_dialog"
    CONTINUE_CAREER = "continue_career"
    POPUP = "popup"
    EVENT_CHOICE = "event_choice"
    EVENT_DIALOGUE = "event_dialogue"
    TRAINING_PREVIEW = "training_preview"
    SKILL_LIST = "skill_list"
    LESSONS = "lessons"
    CAREER_TURN = "career_turn"
    RACE_DAY = "race_day"
    RACE_LIST = "race_list"
    PADDOCK = "paddock"
    RACE_LINEUP = "race_lineup"  # the runner list before a watched race (View Results locked): green "Race!"
    RACE_VIEW = "race_view"  # the portrait race itself: Photo / skip / menu at the bottom right
    RACE_PLACING = "race_placing"  # the big 1st/2nd splash; tap when TAP shows
    RESULT = "result"  # any screen whose way on is a big "Next" button (race results, goals, concert results)
    DIALOG = "dialog"  # a modal with Cancel (Rest, Recreation, Race Details, Lessons and concert confirmations)
    RECREATION_PICKER = "recreation_picker"  # Recreation's partner list (a friend card in the deck): rows, Cancel
    CONCERT = "concert"
    CONCERT_LIVE = "concert_live"
    ON_STAGE = "on_stage"  # the big ON STAGE! button before the Grand Concert live (Back bottom left: never tapped)
    GRAND_LIVE = "grand_live"  # the Grand Concert live in portrait: Photo and the menu only, plays ~2 min by itself
    SPARKS = "sparks"  # after the Career Rank: the Sparks list, Reroll Sparks (costs TP: never) and Confirm
    REWARDS = "rewards"  # a REWARDS page after the career with no Next yet (its counters are still running)
    CAREER_COMPLETE = (
        "career_complete"  # the end of the career: Skills / Complete Career / Lessons over the Career Profile
    )
    HOME = "home"
    # Career setup (umabot run --new-career; frames: golden-d, the owner's Kitasan Black start). The pages carry the
    # Home tab bar and their own Back button (setup_back); Borrow Card is a full-height list over Support Formation.
    SCENARIO_SELECT = "scenario_select"
    TRAINEE_SELECT = "trainee_select"
    LEGACY_SELECT = "legacy_select"
    LEGACY_LIST = "legacy_list"  # a slot's legacy list (Set up build)
    SUPPORT_FORMATION = "support_formation"
    BORROW_CARD = "borrow_card"
    # M7 dailies (live 2026-11-21, datasets/dailies-20261121; plan docs/superpowers/plans/2026-11-21-m7-dailies.md)
    RACE_MENU = "race_menu"  # Home's Race tab: Team Trials, Race Events, Daily Program, Exhibition
    TT_TOP = "tt_top"  # Team Trials: Team Race / Edit Team (Edit Team is never tapped)
    TT_OPPONENTS = "tt_opponents"  # Select Opponent: three banners, a refresh button
    TT_MATCHUP = "tt_matchup"  # the two teams race by race: Back / Next
    TT_RACES = "tt_races"  # the team race list: See All Race Results, Quick Mode
    TT_CUTIN = "tt_cutin"  # a race's trainee cut-in: a skip button bottom right (TAP on some)
    TT_FINISHED = "tt_finished"  # RACE FINISHED: the five results, Next
    TT_HIGH_SCORE = "tt_high_score"  # NEW HIGH SCORE!: TAP
    TT_RESULT = "tt_result"  # the team result: Next (with a chibi), and Race Again once the rewards are shown
    TT_WINNINGS = "tt_winnings"  # WINNINGS: the run's rewards, Next
    TT_CLASS_PROMOTION = "tt_class_promotion"  # CLASS PROMOTION Lvl n > m (weekly): Next
    DAILY_PROGRAMS = "daily_programs"  # Daily Programs: Daily Races n/3, Daily Legend Races (never tapped)
    DAILY_RACES = "daily_races"  # Daily Races: Moonlight Sho (Monies), Jupiter Cup (Support Points)
    DAILY_DIFFICULTY = "daily_difficulty"  # one race's difficulty rows; a locked row shows its requirement over it
    RUNNER_SELECT = "runner_select"  # Runner Selection: the veteran grid, Confirm (the bot never changes the pick)
    DAILY_LINEUP = "daily_lineup"  # the daily race's runner list with Next (Items Selected comes next)
    DAILY_REWARDS = "daily_rewards"  # after a daily race: rewards, Race Again / Next (with the chibi)
    GIFT_BOX = "gift_box"  # Presents (Home's gift icon): Collect per row, Close / Collect All (greyed when empty)
    MISSIONS = "missions"  # Missions: Daily / Main / Titles / Special tabs, Back / Collect All / Event Missions
    EVENT_MISSIONS = "event_missions"  # the Story Event's missions: Daily / Titles / Limited-Time, Collect All
    # Event Exclusive Missions: one row per event (Story Event) and Close. A screen, not a dialog: the flow taps the row
    # on the way in and Close on the way out (Back from the event's missions returns here), like recreation_picker.
    EVENT_MISSIONS_LIST = "event_missions_list"
    OPENING = "opening"  # the new career's opening scene: a story line over the stage, a skip button bottom right
    TITLE = "title"
    LOADING = "loading"
    TRANSITION = "transition"  # label only: frames caught mid-animation
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ScreenRule:
    screen: Screen
    need: tuple[str, ...]
    forbid: tuple[str, ...] = ()
    overlaps: tuple[Screen, ...] = ()


def dialogue_box_score(img: np.ndarray) -> float:
    """Share of near-white pixels in a strip just inside the left edge of the event text box (0..1).
    Measured on dev-a fixtures: event text 0.76-0.77; every other Career-header screen <= 0.47."""
    strip = to_reference(img)[800:940, 272:300]
    return float((strip.min(axis=2) >= 225).mean())


INSPIRATION_BGR = np.array([215, 226, 232])  # the pastel backdrop of the Inspiration (legacy spark) screens


def inspiration_bg_score(img: np.ndarray) -> float:
    """Share of the top-left backdrop within 12 levels of the Inspiration screens' pastel colour (0..1).
    Measured on dev frames: Inspiration screens 0.85-0.99; every other frame <= 0.27. Those screens have no header
    or event banner, so this plus the text box is what identifies them."""
    region = to_reference(img)[40:200:2, 160:400:2].astype(np.int16)  # every other pixel: a flat backdrop
    return float((np.abs(region - INSPIRATION_BGR).max(axis=2) <= 12).mean())


ARROW_BOX = (735, 930, 70, 80)  # x, y, w, h around the advance arrow under the text box's right end (it bobs)
# The arrow's fill: (hue lo, hue hi, saturation min, value min). Its rim is darker than the fill, so a bright fill
# separates it from a background of the same hue (golden-e d7023a: green arrow over green grass).
ARROW_FILLS = ((40, 62, 110, 222), (0, 16, 110, 232))  # green (most events), orange (trainee and Inspiration lines)
_ARROW_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))


def advance_arrow_score(img: np.ndarray) -> float:
    """How much the bright green or orange blob under the text box's right end looks like the advance arrow (0..1).

    The arrow is the game's "tap to go on" mark: drawn once a line is fully shown. Score = overlap (IoU) of the blob
    with the downward triangle of its own bounding box; 0 if no blob of arrow size sits there. An opening drops the
    box's thin coloured border, which touches the arrow. Measured on dev (3,264 labelled frames): 0.68-0.84 on the
    arrows of 159 event_dialogue frames; 0 on every frame of every other screen but one Home frame (0.48)."""
    x0, y0, w0, h0 = ARROW_BOX
    hsv = cv2.cvtColor(to_reference(img)[y0 : y0 + h0, x0 : x0 + w0], cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    best = 0.0
    for lo, hi, smin, vmin in ARROW_FILLS:
        fill = ((h >= lo) & (h <= hi) & (s >= smin) & (v >= vmin)).astype(np.uint8)
        opened = cv2.morphologyEx(fill, cv2.MORPH_OPEN, _ARROW_KERNEL)
        n, lab, stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
        for i in range(1, n):
            x, y, w, hh, _ = stats[i]
            inside = x > 0 and y > 0 and x + w < w0 and y + hh < h0  # a blob cut by the box edge is something else
            if not (inside and 18 <= w <= 30 and 15 <= hh <= 27):
                continue
            ideal = np.zeros((hh, w), np.uint8)
            cv2.fillConvexPoly(ideal, np.array([[0, 0], [w - 1, 0], [(w - 1) // 2, hh - 1]], np.int32), 1)
            blob = (lab[y : y + hh, x : x + w] == i).astype(np.uint8)
            best = max(best, float((blob & ideal).sum() / max(1, (blob | ideal).sum())))
    return best


# Named colour features usable in rules like templates: name -> scoring function (0..1).
FEATURES = {
    "dialogue_box": dialogue_box_score,
    "inspiration_bg": inspiration_bg_score,
    "advance_arrow": advance_arrow_score,
}


@dataclass(frozen=True)
class ScreenGuess:
    screen: Screen
    confidence: float
    scores: dict[str, float] = field(default_factory=dict)  # anchor -> score, plus "ambiguous_with:<screen>" entries


def load_feature_thresholds(path: Path) -> dict[str, float]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {k: float(v) for k, v in (data.get("features") or {}).items()}


def load_rules(path: Path) -> list[ScreenRule]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    rules = [
        ScreenRule(
            screen=Screen(r["screen"]),
            need=tuple(r["need"]),
            forbid=tuple(r.get("forbid", ())),
            overlaps=tuple(Screen(s) for s in r.get("overlaps", ())),
        )
        for r in data.get("rules", [])
    ]
    if not rules or rules[0].screen is not Screen.CARAT_DIALOG:
        raise ValueError("the first screen rule must be carat_dialog (the carat guard depends on it)")
    return rules


def classify(
    frame: Frame, lib: TemplateLibrary, rules: list[ScreenRule], features: dict[str, float] | None = None
) -> ScreenGuess:
    """`features` maps a FEATURES name to its threshold (from screens.yaml); defaults to 0.65 each."""
    feats = features if features is not None else dict.fromkeys(FEATURES, 0.65)
    scores: dict[str, float | None] = {}
    gray = reference_gray(frame.image)  # every template is matched in grey: convert once, not per template

    def threshold(name: str) -> float:
        return feats[name] if name in FEATURES else float(lib.meta[name]["threshold"])

    def score(name: str) -> float | None:
        if name not in scores:
            if name in FEATURES:
                s = FEATURES[name](frame.image)
                scores[name] = s if s >= feats.get(name, 0.65) else None
            else:
                m = lib.find_fast(gray, name)  # coarse-to-fine for the full-view dialog anchors, same matches
                scores[name] = None if m is None else m.score
        return scores[name]

    def matches(rule: ScreenRule) -> bool:
        return all(score(n) is not None for n in rule.need) and not any(score(n) is not None for n in rule.forbid)

    for i, rule in enumerate(rules):
        if not matches(rule):
            continue
        margins = []
        for n in rule.need:
            thr = threshold(n)
            s = score(n)
            assert s is not None
            margins.append((s - thr) / (1.0 - thr))
        conf = max(0.01, min(1.0, min(margins)))
        found = {n: s for n, s in scores.items() if s is not None}
        for other in rules[i + 1 :]:
            if other.screen is not rule.screen and other.screen not in rule.overlaps and matches(other):
                conf /= 2
                found[f"ambiguous_with:{other.screen.value}"] = 1.0
                break
        return ScreenGuess(rule.screen, conf, found)
    return ScreenGuess(Screen.UNKNOWN, 0.0, {n: s for n, s in scores.items() if s is not None})
