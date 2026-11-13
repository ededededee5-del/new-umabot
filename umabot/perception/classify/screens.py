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
    RACE_PLACING = "race_placing"  # the big 1st/2nd splash; tap when TAP shows
    RESULT = "result"  # any screen whose way on is a big "Next" button (race results, goals, concert results)
    DIALOG = "dialog"  # a modal with Cancel (Rest, Recreation, Race Details, Lessons and concert confirmations)
    CONCERT = "concert"
    CONCERT_LIVE = "concert_live"
    HOME = "home"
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


# Named colour features usable in rules like templates: name -> scoring function (0..1).
FEATURES = {"dialogue_box": dialogue_box_score, "inspiration_bg": inspiration_bg_score}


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
