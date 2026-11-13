"""Screen identification by ordered anchor rules, with a confidence (ADR 0006).

Rules live in `config/screens.yaml`. Confidence of a match = the weakest needed anchor's margin over its threshold,
scaled to 0..1. If another, unrelated rule matches the same frame too, confidence is halved: the frame looks like two
screens, so callers that need certainty treat it as unsure.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import yaml

from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary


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
    RACE_LIST = "race_list"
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


@dataclass(frozen=True)
class ScreenGuess:
    screen: Screen
    confidence: float
    scores: dict[str, float] = field(default_factory=dict)  # anchor -> score, plus "ambiguous_with:<screen>" entries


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


def classify(frame: Frame, lib: TemplateLibrary, rules: list[ScreenRule]) -> ScreenGuess:
    scores: dict[str, float | None] = {}

    def score(name: str) -> float | None:
        if name not in scores:
            m = lib.find(frame.image, name)
            scores[name] = None if m is None else m.score
        return scores[name]

    def matches(rule: ScreenRule) -> bool:
        return all(score(n) is not None for n in rule.need) and not any(score(n) is not None for n in rule.forbid)

    for i, rule in enumerate(rules):
        if not matches(rule):
            continue
        margins = []
        for n in rule.need:
            thr = float(lib.meta[n]["threshold"])
            s = score(n)
            assert s is not None
            margins.append((s - thr) / (1.0 - thr))
        conf = max(0.01, min(1.0, min(margins)))
        found = {n: s for n, s in scores.items() if s is not None}
        for other in rules[i + 1 :]:
            if other.screen not in rule.overlaps and matches(other):
                conf /= 2
                found[f"ambiguous_with:{other.screen.value}"] = 1.0
                break
        return ScreenGuess(rule.screen, conf, found)
    return ScreenGuess(Screen.UNKNOWN, 0.0, {n: s for n, s in scores.items() if s is not None})
